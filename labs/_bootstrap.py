"""Shared lab bootstrap: zero external dependencies (Python 3.11+ stdlib only)."""
from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_RESULTS: list[tuple[str, bool]] = []


def _stage_from_caller() -> str | None:
    try:
        name = Path(inspect.stack()[2].filename).name
        m = re.match(r"stage(\d+)([a-z]?)", name)
        if m:
            return f"{int(m.group(1)):02d}{m.group(2)}"
    except Exception:
        pass
    return None


def header(stage: int | str, title: str, official: str = "", community: str = "", start: str = "") -> None:
    _RESULTS.clear()
    label = _stage_from_caller() or (f"{stage:02d}" if isinstance(stage, int) else str(stage))
    print("=" * 72)
    print(f"Lab {label} · {title}  [Zero-Dependency Stdlib]")
    if official:
        print(f"  Reference : {official}")
    if community:
        print(f"  Context   : {community}")
    if start:
        print(f"  Objective : {start}")
    print("=" * 72)


def check(label: str, ok: bool, detail: str = "") -> None:
    _RESULTS.append((label, bool(ok)))
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {label}" + (f" — {detail}" if detail else ""))


def finish() -> None:
    passed = sum(1 for _, ok in _RESULTS if ok)
    failed = len(_RESULTS) - passed
    print("-" * 72)
    print(f"Summary: PASS={passed} FAIL={failed}")
    if failed:
        sys.exit(1)
