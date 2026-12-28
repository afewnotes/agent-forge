"""Stage 10 · MCP 开发与调用：真跑 JSON-RPC over stdio，Server/Client 双端。"""
from _bootstrap import header, check  # noqa: F401
from findesk.mcp import MCPClient, mcp_tools
from findesk.tools import REGISTRY

header(7, "MCP 开发与调用（新协议，重点实操）",
       "modelcontextprotocol.io：tools/resources/prompts、Host-Client-Server、stdio、stdout 纪律、最小权限",
       "Hello-Agents 第 10 章（MCP/A2A/ANP）；MCP quickstart weather server；Extra05 Skills vs MCP",
       "你有四类对外数据接口经验，可迁移「暴露什么、谁有权调」的判断；协议本身是新的")

client = MCPClient()
info = client.connect()
print(f"\n① initialize 握手：{info['serverInfo']}")
print(f"   server instructions：{info['instructions'][:80]}")
print(f"② tools/list 运行时发现：{info['tools']}")
print(f"③ resources：{['findesk://data/market','findesk://policy/redline']}")
print(f"④ prompts/list：{[p['name'] for p in client.list_prompts()]}")

names = mcp_tools(client, REGISTRY)
print(f"⑤ 自动注册为本地工具：{names}")
r = REGISTRY.get("market_snapshot").run(symbol="XAUUSD")
print(f"⑥ tools/call（经 MCP 转发）：ok={r.ok} 前 120 字 = {r.as_content()[:120]}")
res = client.read_resource("findesk://policy/redline")
print(f"⑦ resources/read：{res[:80]}")

bad = client.call_tool("unknown_tool", {})
print(f"⑧ 白名单校验：ok={bad.ok} error={str(bad.error)[:100]}")

check("握手拿到 serverInfo", info["serverInfo"].get("name") == "findesk-finance-server")
check("工具是运行时发现而非硬编码", len(info["tools"]) == 4)
check("工具已注册进本地 Registry", all(REGISTRY.get(n) for n in names))
check("tools/call 真实返回数据", r.ok and "XAUUSD" in r.as_content())
check("Server 侧白名单拦截未授权工具", not bad.ok)
client.close()

print("\n铁律：stdio server 只能把协议 JSON 写 stdout，日志一律 stderr —— 否则破坏 JSON-RPC 帧。")
print("思考题：① MCP 与直接写 function_tool 的差别在哪？② resources 和 tools 谁决定入上下文？")
