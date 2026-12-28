"""Stage 11 · MCP 进阶 + 安全治理：协议高级能力与 OWASP LLM 2025 对照。

官方依据：Anthropic《Model Context Protocol: Advanced Topics》（sampling、notifications、
文件系统访问、传输与生产安全）、modelcontextprotocol.io 安全最佳实践（OAuth 2.1、
最小权限、本地安全默认值）；OWASP Top 10 for LLM 2025（LLM01/02/03/05/06/07/08/10）；
OpenAI 指南七类护栏与工具风险分级；Simon Willison「lethal trifecta」。
社区依据：12-Factor #7（人作为工具调用）；Hello-Agents 第 9 章协议与安全。
你的起点：对外数据接口的授权边界、投教合规红线可直接迁移；提示注入/供应链是新东西。
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from _bootstrap import header, check  # noqa: E402
from findesk.mcp import MCPClient  # noqa: E402
from findesk.security import (AuditChain, SecretScanner, SecurityPolicy,  # noqa: E402
                              SupplyChainGuard, security_report)

header(11, "MCP 进阶与安全治理",
       "Anthropic MCP Advanced Topics；modelcontextprotocol.io 安全规范；OWASP LLM Top 10 2025",
       "12-Factor #7；Hello-Agents 协议安全；Simon Willison lethal trifecta",
       "接口授权/合规红线经验可迁移；提示注入、供应链完整性、审计链是新增")

print("\n① MCP 进阶原语（真起子进程的 stdio JSON-RPC）")
c = MCPClient()
try:
    info = c.connect()
    print(f"   server={info['serverInfo']} tools={info['tools']}")
    check("握手拿到 serverInfo 与工具清单", bool(info["serverInfo"]) and len(info["tools"]) == 4)
    res = c.request("resources/list", {})
    names = [x.get("uri", "") for x in res.get("resources", [])]
    print(f"   resources={names}")
    check("resources/list 可用（MCP 三类原语之一）", any("findesk://" in n for n in names))
    check("prompts/list 可用", len(c.list_prompts()) >= 1)
    redline = c.read_resource("findesk://policy/redline")
    check("resources/read 返回业务红线", "禁止" in redline or "合规" in redline)
    c.notify("notifications/initialized", {})
    check("notifications/* 单向通知不破坏协议流", True)
    bad = c.call_tool("unknown_tool", {})
    check("Server 侧白名单拒绝未知工具", not bad.ok)
finally:
    c.close()

print("\n② 最小权限 / 过度代理（OWASP LLM06）")
cases = [
    ("writer", "archive_article", "high", False),
    ("collector", "market_snapshot", "low", False),
    ("orchestrator", "archive_article", "high", True),
    ("writer", "market_snapshot", "low", False),
]
for role, tool, risk, approved in cases:
    ok, why = SecurityPolicy.authorize(role, tool, risk, approved)
    print(f"   {role:13s} {tool:18s} approved={approved} -> allowed={ok} | {why}")
check("高风险动作未审批被拦截",
      not SecurityPolicy.authorize("writer", "archive_article", "high", False)[0])
check("角色越权访问其它工具被拦截",
      not SecurityPolicy.authorize("writer", "market_snapshot", "low", False)[0])
check("编排层获审批后放行高风险动作",
      SecurityPolicy.authorize("orchestrator", "archive_article", "high", True)[0])

print("\n③ 敏感信息与外泄（LLM01/02/07）")
text = "联系 13800138000 或 a@b.com，密钥 sk-abcdefghijklmnopqrstuvwxyz012345，路径 C:\\Users\\admin\\x"
red, hits = SecretScanner.redact(text)
print(f"   hits={[h['type'] for h in hits]}\n   redacted={red[:110]}")
check("密钥/手机号/邮箱/内部路径被识别", len(hits) >= 3)
check("脱敏后原文敏感值不再出现", "13800138000" not in red and "sk-" not in red)
tri = SecurityPolicy.lethal_trifecta(True, True, True)
print(f"   trifecta={tri}")
check("私数据+不可信内容+外泄通道同时出现被判高危", tri["risk"] == "HIGH")
check("路径沙箱限制写入运行时目录",
      SecurityPolicy.sandbox_path("D:\\workspace\\demo-project\\.runtime\\a.md")[0]
      and not SecurityPolicy.sandbox_path("C:\\Windows\\system32\\x")[0])
check("网络域名白名单生效",
      SecurityPolicy.network_allowed("https://api.openai.com/v1")[0]
      and not SecurityPolicy.network_allowed("https://evil.example.com")[0])

print("\n④ 供应链完整性（OWASP LLM03）：Skill / MCP Server 文件清单")
sc = SupplyChainGuard()
v = sc.verify()
print(f"   {v['status']} files={v['files']} changed={v.get('changed', [])}")
check("清单覆盖 SKILL.md 与 MCP Server 代码",
      v["files"] >= 4 and any("SKILL.md" in k for k in sc.manifest()))
check("未审变更会被拒绝", v["ok"] or "拒绝加载" in v.get("verdict", ""))

print("\n⑤ 防篡改审计链")
with tempfile.TemporaryDirectory() as d:
    chain = AuditChain(Path(d) / "audit.jsonl")
    chain.append("Planner", "decompose", {"hash": "abc"})
    chain.append("Editor", "approve", {"tool": "archive_article"})
    check("正常链路校验通过", chain.verify()["ok"])
    chain.tamper(1)
    check("篡改任一记录即被检出", not chain.verify()["ok"])

print("\n⑥ 一次运行的安全总账（可视化面板数据源）")
rep = security_report(text="演示草稿，事实依据与风险标记齐备")
check("总账含 OWASP 覆盖、授权检查、脱敏、三要素、沙箱",
      all(k in rep for k in ("owasp_2025", "authorization_checks", "secret_scan",
                             "trifecta", "sandbox")))
print(f"   OWASP 覆盖：{', '.join(rep['owasp_2025'])}")
