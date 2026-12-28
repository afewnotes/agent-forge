"""V3 Lab: MCP Streamable HTTP (OAuth 2.1 Bearer + Mcp-Session-Id) & A2A Cross-Node Protocol.

Run: python3 labs/v3_03_mcp_http_a2a.py
Zero external dependencies (Python 3.11+ stdlib only).
"""
from __future__ import annotations

import http.client
import json
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header  # noqa: E402


def _make_mcp_handler(valid_token: str, sessions: set[str]):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _send_json(self, code: int, payload: dict[str, object], headers: dict[str, str] | None = None) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def _auth_ok(self) -> bool:
            return self.headers.get("Authorization") == f"Bearer {valid_token}"

        def do_POST(self) -> None:
            if self.path != "/mcp":
                self._send_json(404, {"error": "not_found"})
                return
            if not self._auth_ok():
                self._send_json(401, {"error": "unauthorized"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            method = body.get("method")
            req_id = body.get("id", 1)
            if method == "initialize":
                sid = f"mcpsess_{secrets.token_hex(6)}"
                sessions.add(sid)
                self._send_json(
                    200,
                    {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2025-03-26", "serverInfo": {"name": "agent-forge-mcp"}}},
                    {"Mcp-Session-Id": sid},
                )
                return
            sid = self.headers.get("Mcp-Session-Id", "")
            if sid not in sessions:
                self._send_json(400, {"error": "invalid_session"})
                return
            if method == "tools/list":
                self._send_json(200, {"jsonrpc": "2.0", "id": req_id, "result": {"tools": [{"name": "market_snapshot"}, {"name": "compliance_check"}]}})
                return
            if method == "tools/call":
                sse = (
                    "event: message\n"
                    + "data: "
                    + json.dumps({"jsonrpc": "2.0", "id": req_id, "result": {"isError": False, "content": [{"type": "text", "text": "XAUUSD=2681.4"}]}})
                    + "\n\n"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(sse)))
                self.end_headers()
                self.wfile.write(sse)
                return
            self._send_json(400, {"error": "unknown_method"})

        def do_DELETE(self) -> None:
            if not self._auth_ok():
                self._send_json(401, {"error": "unauthorized"})
                return
            sid = self.headers.get("Mcp-Session-Id", "")
            existed = sid in sessions
            sessions.discard(sid)
            self._send_json(200, {"terminated": existed, "session_id": sid})

    return Handler


class LocalA2ANode:
    """In-process A2A agent exposing AgentCard discovery and task state machine."""

    def __init__(self) -> None:
        self.tasks: dict[str, dict[str, object]] = {}

    def agent_card(self) -> dict[str, object]:
        return {
            "name": "Compliance-Review-Agent",
            "protocol": "a2a/0.2",
            "capabilities": {"streaming": True, "stateTransitionHistory": True},
            "skills": [{"id": "compliance-audit", "name": "Compliance Audit"}],
        }

    def send_task(self, task_id: str, text: str) -> dict[str, object]:
        history = ["submitted", "working"]
        if any(bad in text for bad in ("guaranteed return", "buy now", "翻倍")):
            status = "input-required"
            reason = "High-risk claim requires human editor sign-off."
        else:
            status = "completed"
            reason = "Passed automated compliance check."
        history.append(status)
        rec = {"task_id": task_id, "status": status, "history": history, "reason": reason}
        self.tasks[task_id] = rec
        return rec


def main() -> None:
    header("V3", "MCP Streamable HTTP (OAuth 2.1 + Session) & A2A Protocol",
           official="MCP 2025-03-26 Streamable HTTP; A2A AgentCard & task lifecycle",
           community="Bearer auth, Mcp-Session-Id lifecycle, cross-agent escalation")

    token = "oauth21-demo-token"
    sessions: set[str] = set()

    class _Srv(ThreadingHTTPServer):
        allow_reuse_address = True

    srv = _Srv(("127.0.0.1", 0), _make_mcp_handler(token, sessions))
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    try:
        # 1. Unauthorized call -> 401
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("POST", "/mcp", body=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
                         headers={"Content-Type": "application/json"})
            r_unauth = conn.getresponse()
            r_unauth.read()
            check("Missing OAuth 2.1 Bearer token rejected with 401", r_unauth.status == 401)
        finally:
            conn.close()

        # 2. Authorized initialize -> Mcp-Session-Id
        auth_headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("POST", "/mcp", body=json.dumps({"jsonrpc": "2.0", "id": 2, "method": "initialize"}),
                         headers=auth_headers)
            r_init = conn.getresponse()
            r_init.read()
            sid = r_init.getheader("Mcp-Session-Id") or ""
            check("Initialize handshake allocates Mcp-Session-Id", r_init.status == 200 and sid.startswith("mcpsess_"), sid)
        finally:
            conn.close()

        # 3. tools/list & tools/call over SSE
        sess_headers = {**auth_headers, "Mcp-Session-Id": sid}
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("POST", "/mcp", body=json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}),
                         headers=sess_headers)
            r_list = conn.getresponse()
            tools = [t["name"] for t in json.loads(r_list.read().decode("utf-8"))["result"]["tools"]]
        finally:
            conn.close()

        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("POST", "/mcp", body=json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "market_snapshot"}}),
                         headers=sess_headers)
            r_call = conn.getresponse()
            raw_sse = r_call.read().decode("utf-8")
            ctype = r_call.getheader("Content-Type") or ""
        finally:
            conn.close()
        check("Discovered tools and invoked market_snapshot over SSE stream",
              "market_snapshot" in tools and "text/event-stream" in ctype and '"isError": false' in raw_sse)

        # 4. DELETE /mcp terminates session
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("DELETE", "/mcp", headers={"Authorization": f"Bearer {token}", "Mcp-Session-Id": sid})
            r_del = conn.getresponse()
            del_body = json.loads(r_del.read().decode("utf-8"))
        finally:
            conn.close()
        check("DELETE /mcp explicitly terminates session", del_body.get("terminated") is True and sid not in sessions)
    finally:
        srv.shutdown()
        srv.server_close()

    # 5. A2A Discovery & State Machine
    node = LocalA2ANode()
    card = node.agent_card()
    t_ok = node.send_task("a2a-01", "XAUUSD rose 0.49% following CPI release.")
    t_esc = node.send_task("a2a-02", "Buy now for guaranteed return!")
    check("A2A AgentCard exposes remote agent identity and skills",
          card["name"] == "Compliance-Review-Agent" and len(card["skills"]) == 1)
    check("Normal A2A task transitions submitted -> working -> completed",
          t_ok["history"] == ["submitted", "working", "completed"])
    check("High-risk draft escalates to input-required",
          t_esc["status"] == "input-required")

    finish()


if __name__ == "__main__":
    main()
