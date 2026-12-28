"""Stage 2 · Skills 原理及设计：SKILL.md、frontmatter、三级渐进式披露、Skill vs MCP。"""
from _bootstrap import header, check  # noqa: F401
from findesk.skills import SkillRegistry

header(8, "Skills 原理及设计（全新）",
       "Anthropic《Equipping agents for the real world with Agent Skills》；agentskills.io 开放标准；Claude Academy",
       "Hello-Agents Extra05（Skills vs MCP）、Extra08（如何写好 Skill）",
       "全新；但与你「把一次性劳动沉淀为平台能力」的经验同构：Skill 就是给新人写的入职手册")

reg = SkillRegistry()
print("\n① L1 启动时注入 system prompt 的只有元数据：")
print(reg.digest())
print(f"   共 {len(reg.skills)} 个 Skill，digest 仅 {len(reg.digest())} 字符")

print(f"\n② 命中判定（真实 Agent 由模型依据 description 判断）：")
for task in ("写一条快讯草稿", "做合规复核", "解释行情波动"):
    print(f"   {task:12s} -> {reg.match(task)}")

print("\n③ L2 命中才加载全文（写作规范节选）：")
full = reg.load_full("flash-news-writing")
print("   " + full[:180].replace("\n", "\n   "))

print("\n④ L3 更深层参考文件按需加载：")
ref = reg.load_reference("flash-news-writing", "references/style.md")
print("   " + ref[:150].replace("\n", "\n   "))
deep = reg.load_reference("compliance-redline", "references/forbidden.md")
print(f"   合规 HIGH 细则：{deep[:80].replace(chr(10),' ')}...")

print(f"\n⑤ 加载审计：{reg.audit()}")

print("\n⑥ Skill vs MCP（社区最常问的对比）：")
print("   MCP  = 给 Agent 接上手脚：暴露工具/资源/提示词，解决「能做什么」")
print("   Skill = 给 Agent 装上专业知识：指令 + 脚本 + 参考，解决「该怎么做」")
print("   MCP 是协议（跨进程、可发现）；Skill 是上下文（渐进披露、省 token）")
print("   两者可叠加：本教程的 Skill 里引用了 MCP 工具名。")

check("L1 只含 name+description", "硬性结构" not in reg.digest())
check("L2 全文确实被加载", "flash-news-writing" in reg.audit()["level2_full_loaded"])
check("L3 参考按需加载", any("references/" in x for x in reg.audit()["level3_references_loaded"]))
check("三个 Skill 均可被发现", len(reg.skills) == 3)
print("\n实操：照着 SKILL.md 规范新增一个「财经日历简报」Skill，并验证 L1 不需要改代码即可被发现。")
print("思考题：① 为什么渐进式披露能让 Skill 的上下文规模近乎无界？② 什么该写成脚本而不是指令？")
