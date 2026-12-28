"""Stage 10 · MCP Fundamentals: Tools / Resources / Prompts & JSON-RPC 2.0 Framing."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


class MiniMCPServer:
    def handle(self, raw_line: str) -> str:
        req = json.loads(raw_line)
        mid, method, params = req.get("id"), req.get("method"), req.get("params", {})
        if method == "initialize":
            res = {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}, "resources": {}, "prompts": {}}}
        elif method == "tools/list":
            res = {"tools": [{"name": "market_snapshot", "inputSchema": {"type": "object", "properties": {"symbol": {"type": "string"}}}}]}
        elif method == "tools/call":
            sym = params.get("arguments", {}).get("symbol", "XAUUSD")
            res = {"content": [{"type": "text", "text": f"{sym}: 2642.5"}], "isError": False}
        elif method == "resources/read":
            res = {"contents": [{"uri": params.get("uri"), "text": "Risk policy v2"}]}
        else:
            return json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found"}})
        return json.dumps({"jsonrpc": "2.0", "id": mid, "result": res})


def main() -> None:
    header(10, "MCP Fundamentals & JSON-RPC 2.0",
           official="Model Context Protocol (Tools / Resources / Prompts)",
           start="Verify JSON-RPC 2.0 initialize handshake, tool discovery/call, and resource read")

    srv = MiniMCPServer()
    r_init = json.loads(srv.handle(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"})))
    r_list = json.loads(srv.handle(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})))
    r_call = json.loads(srv.handle(json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "market_snapshot", "arguments": {"symbol": "XAUUSD"}}})))
    r_res = json.loads(srv.handle(json.dumps({"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": {"uri": "kb://policy/risk"}})))

    check("initialize negotiates protocolVersion & 3 primitives", set(r_init["result"]["capabilities"]) == {"tools", "resources", "prompts"})
    check("tools/list returns JSON Schema contract", r_list["result"]["tools"][0]["name"] == "market_snapshot")
    check("tools/call returns structured content block", "2642.5" in r_call["result"]["content"][0]["text"])
    check("resources/read resolves URI context", r_res["result"]["contents"][0]["uri"] == "kb://policy/risk")
    finish()


if __name__ == "__main__":
    main()
