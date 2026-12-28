"""Stage 03b · Plan DAG, Topological Parallelism, ContextVar Propagation & Saga Rollback."""
from __future__ import annotations

import contextvars
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header

TRACE_ID: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="unset")


@dataclass
class DAGNode:
    node_id: str
    deps: tuple[str, ...] = ()
    fail: bool = False


def topo_layers(nodes: list[DAGNode]) -> list[list[DAGNode]]:
    done: set[str] = set()
    remaining = list(nodes)
    layers: list[list[DAGNode]] = []
    while remaining:
        ready = [n for n in remaining if all(d in done for d in n.deps)]
        if not ready:
            raise ValueError("Cycle detected in DAG")
        layers.append(ready)
        for n in ready:
            done.add(n.node_id)
        remaining = [n for n in remaining if n.node_id not in done]
    return layers


def execute_dag_with_saga(nodes: list[DAGNode], trace_id: str) -> tuple[dict[str, str], list[str], list[str]]:
    token = TRACE_ID.set(trace_id)
    results: dict[str, str] = {}
    observed_traces: list[str] = []
    compensations: list[str] = []
    rolled_back: list[str] = []
    try:
        for layer in topo_layers(nodes):
            with ThreadPoolExecutor(max_workers=len(layer)) as pool:
                futs = []
                for node in layer:
                    ctx = contextvars.copy_context()
                    futs.append((node, pool.submit(ctx.run, lambda n=node: (n.node_id, TRACE_ID.get(), n.fail))))
                for node, fut in futs:
                    nid, tid, should_fail = fut.result(timeout=5)
                    observed_traces.append(tid)
                    if should_fail:
                        for comp in reversed(compensations):
                            rolled_back.append(f"undo:{comp}")
                        raise RuntimeError(f"Node {nid} failed")
                    results[nid] = "ok"
                    compensations.append(nid)
    except RuntimeError:
        pass
    finally:
        TRACE_ID.reset(token)
    return results, observed_traces, rolled_back


def main() -> None:
    header("03b", "Plan DAG, Parallelism & Saga Compensation",
           official="LLMCompiler / Plan-and-Execute & Saga Pattern",
           start="Verify topological layers, ContextVar propagation across threads, and reverse Saga rollback")

    nodes = [
        DAGNode("fetch_rss"),
        DAGNode("fetch_rest"),
        DAGNode("analyze", deps=("fetch_rss", "fetch_rest")),
        DAGNode("publish", deps=("analyze",), fail=True),
    ]
    layers = topo_layers(nodes)
    results, traces, rolled_back = execute_dag_with_saga(nodes, "trace-xyz-99")

    check("Layer 1 schedules independent collectors in parallel", len(layers[0]) == 2)
    check("ContextVar propagates cleanly to every worker thread", all(t == "trace-xyz-99" for t in traces))
    check("Saga compensates completed nodes in reverse order on failure", rolled_back == ["undo:analyze", "undo:fetch_rest", "undo:fetch_rss"])
    check("Failed node is not marked complete", "publish" not in results)
    finish()


if __name__ == "__main__":
    main()
