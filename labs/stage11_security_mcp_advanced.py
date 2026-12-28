"""Stage 11 · MCP Security: SecretScanner, SSRF Guard & Hash-Chained Audit Log."""
from __future__ import annotations

import hashlib
import ipaddress
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header

SECRET_PATTERNS = [
    ("ANTHROPIC_API_KEY", re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}")),
    ("OPENAI_API_KEY", re.compile(r"sk-[A-Za-z0-9_-]{12,}")),
]


def redact_secrets(text: str) -> str:
    out = text
    for label, pat in SECRET_PATTERNS:
        out = pat.sub(f"[REDACTED:{label}]", out)
    return out


def is_safe_remote_host(host: str) -> bool:
    if host.lower() in {"localhost", "metadata.google.internal"}:
        return False
    try:
        ip = ipaddress.ip_address(host)
        return not (ip.is_private or ip.is_loopback or ip.is_link_local)
    except ValueError:
        return "." in host


class AuditChain:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def append(self, actor: str, action: str, payload: str) -> None:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        safe_payload = redact_secrets(payload)
        digest = hashlib.sha256(f"{prev}|{actor}|{action}|{safe_payload}".encode()).hexdigest()
        self.entries.append({"actor": actor, "action": action, "payload": safe_payload, "prev": prev, "hash": digest})

    def verify(self) -> bool:
        prev = "0" * 64
        for e in self.entries:
            expected = hashlib.sha256(f"{prev}|{e['actor']}|{e['action']}|{e['payload']}".encode()).hexdigest()
            if e["prev"] != prev or e["hash"] != expected:
                return False
            prev = e["hash"]
        return True


def main() -> None:
    header(11, "MCP Security Governance & Tamper-Evident Audit Chain",
           official="OWASP Agentic Security & SSRF / Secret Redaction",
           start="Verify sk-ant- precedence redaction, SSRF private-IP blocking, and hash-chain tamper detection")

    redacted = redact_secrets("key1=sk-ant-abc123456789 key2=sk-xyz123456789012")
    check("SecretScanner matches sk-ant- before generic sk-", "[REDACTED:ANTHROPIC_API_KEY]" in redacted and "[REDACTED:OPENAI_API_KEY]" in redacted)
    check("SSRF guard blocks cloud metadata & loopback IPs", not is_safe_remote_host("169.254.169.254") and not is_safe_remote_host("127.0.0.1"))
    check("SSRF guard allows public domain host", is_safe_remote_host("mcp.api.example.org"))

    chain = AuditChain()
    chain.append("alice", "mcp:call", "token=sk-ant-9999999999")
    chain.append("alice", "hitl:approve", "draft_id=42")
    check("AuditChain verifies intact log and redacts secrets", chain.verify() and "9999999999" not in chain.entries[0]["payload"])
    chain.entries[0]["action"] = "tampered"
    check("AuditChain detects retrospective tampering", not chain.verify())
    finish()


if __name__ == "__main__":
    main()
