"""Embed all Chinese and English Markdown docs into root tutorial.html and verify integrity.

Usage:
    python3 scripts/build_tutorial.py           # Build/sync embedded docs + verify
    python3 scripts/build_tutorial.py --check   # Verify disk sync & JS/HTML integrity only
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
LESSONS_DIR = ROOT / "docs" / "lessons"
EN_DIR = ROOT / "docs" / "en"
EN_LESSONS_DIR = EN_DIR / "lessons"
HTML_PATH = ROOT / "tutorial.html"

START_MARK = "<!-- EMBEDDED_DOCS_START -->"
END_MARK = "<!-- EMBEDDED_DOCS_END -->"
START_MARK_EN = "<!-- EMBEDDED_DOCS_EN_START -->"
END_MARK_EN = "<!-- EMBEDDED_DOCS_EN_END -->"

# Canonical doc key (ZH relative key) -> English file path relative to repo root
EN_DOC_MAP: dict[str, str] = {
    "README.md": "docs/en/lessons/README.md",
    "00-LLM基础原理与模型接入.md": "docs/en/lessons/00-llm-fundamentals.md",
    "01-概念与最小闭环.md": "docs/en/lessons/01-concepts-and-minimal-loop.md",
    "02-Skills原理及设计.md": "docs/en/lessons/02-skills-architecture.md",
    "03a-Subagents角色分工与上下文隔离.md": "docs/en/lessons/03a-subagents-and-context-isolation.md",
    "03b-任务拆解与DAG编排.md": "docs/en/lessons/03b-task-decomposition-and-dag-orchestration.md",
    "04-成本控制与模型分层.md": "docs/en/lessons/04-cost-control-and-model-tiering.md",
    "05-提示词质量评估与回归门禁.md": "docs/en/lessons/05-prompt-evals-and-regression-gates.md",
    "06-工具调用与结构化输出.md": "docs/en/lessons/06-tool-use-and-structured-output.md",
    "07-企业知识库RAG向量库与知识图谱.md": "docs/en/lessons/07-enterprise-rag-vector-db-and-kg.md",
    "08-手写Agent-Loop.md": "docs/en/lessons/08-hand-rolled-agent-loop.md",
    "09-记忆系统.md": "docs/en/lessons/09-memory-systems.md",
    "10-MCP基础.md": "docs/en/lessons/10-mcp-fundamentals.md",
    "11-MCP进阶与安全治理.md": "docs/en/lessons/11-mcp-advanced-and-security-governance.md",
    "12-Workflow五模式与Agent判据.md": "docs/en/lessons/12-workflow-patterns-and-agent-criteria.md",
    "13-上下文工程.md": "docs/en/lessons/13-context-engineering.md",
    "14-评估链路追踪与可视化.md": "docs/en/lessons/14-evals-tracing-and-observability.md",
    "15-人机交互HITL.md": "docs/en/lessons/15-human-in-the-loop.md",
    "16-企业级整合.md": "docs/en/lessons/16-enterprise-integration.md",
    "S1-缓存Token节省与上下文压缩.md": "docs/en/lessons/S1-caching-token-savings-and-compression.md",
    "S2-大模型微调与数据飞轮.md": "docs/en/lessons/S2-fine-tuning-and-data-flywheel.md",
    "S3-FewShot与CoT推理策略.md": "docs/en/lessons/S3-few-shot-and-cot-reasoning.md",
    "V1-AI网关流式AGUI与代码沙箱.md": "docs/en/lessons/V1-ai-gateway-ag-ui-and-code-sandbox.md",
    "V2-AgenticRAG可演化记忆与增量索引.md": "docs/en/lessons/V2-agentic-rag-evolving-memory-and-incremental-indexing.md",
    "V3-MCP流式HTTP与A2A跨节点协议.md": "docs/en/lessons/V3-mcp-streamable-http-and-a2a.md",
    "V4-OWASP红队Ragas评估与多模态Voice.md": "docs/en/lessons/V4-owasp-redteam-ragas-and-voice.md",
    "V5-国内外主流Agent框架实战对照与选型.md": "docs/en/lessons/V5-agent-framework-comparison.md",
    "V6-企业级系统设计与AI-Agent面试实战手册.md": "docs/en/lessons/V6-system-design-and-interview-guide.md",
    "../00-教程总纲.md": "docs/en/00-syllabus.md",
    "../01-调研与来源清单.md": "docs/en/01-references-and-sources.md",
    "../02-能力矩阵与验收.md": "docs/en/02-capability-matrix-and-verification.md",
    "../03-难度评估与简历映射.md": "docs/en/03-difficulty-and-career-mapping.md",
    "../04-企业级Agent能力全景.md": "docs/en/04-enterprise-agent-capability-landscape.md",
    "../05-实战项目一步步构建指南.md": "docs/en/05-step-by-step-build-guide.md",
    "../../README.md": "README.md",
}


def collect_docs() -> dict[str, str]:
    """Collect all 35 Chinese Markdown docs keyed by canonical relative path."""
    docs: dict[str, str] = {}
    for p in sorted(LESSONS_DIR.glob("*.md")):
        docs[p.name] = p.read_text(encoding="utf-8")
    for p in sorted((ROOT / "docs").glob("*.md")):
        docs[f"../{p.name}"] = p.read_text(encoding="utf-8")
    readme_cn = ROOT / "README_CN.md"
    readme_default = ROOT / "README.md"
    if readme_cn.exists():
        docs["../../README.md"] = readme_cn.read_text(encoding="utf-8")
    elif readme_default.exists():
        docs["../../README.md"] = readme_default.read_text(encoding="utf-8")
    return docs


def collect_docs_en() -> dict[str, str]:
    """Collect all 35 English Markdown docs keyed by canonical doc key."""
    docs: dict[str, str] = {}
    for key, rel_path in EN_DOC_MAP.items():
        p = ROOT / rel_path
        if not p.exists():
            raise FileNotFoundError(f"Missing English doc for key {key}: {rel_path}")
        docs[key] = p.read_text(encoding="utf-8")
    return docs


def build_embedded_block(docs: dict[str, str], *, script_id: str, start_mark: str, end_mark: str) -> str:
    raw_json = json.dumps(docs, ensure_ascii=False).replace("</", "<\\/")
    return (
        f"{start_mark}\n"
        f'<script id="{script_id}" type="application/json">{raw_json}</script>\n'
        f"{end_mark}"
    )


class _TagValidator(HTMLParser):
    VOID = {"meta", "link", "input", "br", "hr", "img"}

    def __init__(self):
        super().__init__()
        self.stack: list[str] = []
        self.mismatch: list[tuple[str, list[str]]] = []
        self.scripts: list[tuple[dict[str, str | None], str]] = []
        self._in_script = False
        self._cur_attrs: dict[str, str | None] = {}
        self._cur_buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self._in_script = True
            self._cur_attrs = dict(attrs)
            self._cur_buf = []
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "script" and self._in_script:
            self._in_script = False
            self.scripts.append((self._cur_attrs, "".join(self._cur_buf)))
        if tag in self.VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        else:
            self.mismatch.append((tag, list(self.stack[-3:])))

    def handle_data(self, data):
        if self._in_script:
            self._cur_buf.append(data)


def _check_embedded_sync(embedded: dict[str, str], disk_docs: dict[str, str], label: str) -> None:
    missing = sorted(set(disk_docs) - set(embedded))
    extra = sorted(set(embedded) - set(disk_docs))
    if missing or extra:
        raise AssertionError(f"{label} embedded docs mismatch: missing={missing}, extra={extra}")
    stale = [k for k, v in disk_docs.items() if embedded.get(k) != v]
    if stale:
        raise AssertionError(f"{label} embedded docs stale (run build_tutorial.py): {stale}")


def verify_tutorial(html_text: str | None = None, *, check_disk_sync: bool = True) -> dict:
    text = html_text if html_text is not None else HTML_PATH.read_text(encoding="utf-8")
    parser = _TagValidator()
    parser.feed(text)
    if parser.stack or parser.mismatch:
        raise AssertionError(f"Unbalanced HTML tags: unclosed={parser.stack} mismatch={parser.mismatch}")

    embedded_raw = next(
        (body for attrs, body in parser.scripts if attrs.get("id") == "embedded-docs"),
        None,
    )
    if not embedded_raw:
        raise AssertionError("Missing <script id='embedded-docs'> block")
    embedded = json.loads(embedded_raw)

    embedded_en_raw = next(
        (body for attrs, body in parser.scripts if attrs.get("id") == "embedded-docs-en"),
        None,
    )
    if not embedded_en_raw:
        raise AssertionError("Missing <script id='embedded-docs-en'> block")
    embedded_en = json.loads(embedded_en_raw)

    disk_docs = collect_docs()
    disk_docs_en = collect_docs_en()
    if check_disk_sync:
        _check_embedded_sync(embedded, disk_docs, "ZH")
        _check_embedded_sync(embedded_en, disk_docs_en, "EN")

    lesson_mds = sorted(p.name for p in LESSONS_DIR.glob("*.md") if p.name != "README.md")
    if len(lesson_mds) != 27:
        raise AssertionError(f"Expected 27 lessons, got {len(lesson_mds)}")
    for fn in lesson_mds:
        if fn not in text:
            raise AssertionError(f"tutorial.html does not reference lesson {fn}")

    shell_text = re.sub(re.escape(START_MARK) + r".*?" + re.escape(END_MARK), "", text, flags=re.S)
    shell_text = re.sub(re.escape(START_MARK_EN) + r".*?" + re.escape(END_MARK_EN), "", shell_text, flags=re.S)
    for forbidden in ("诚实边界", "Prometheus", "/metrics"):
        if forbidden.lower() in shell_text.lower():
            raise AssertionError(f"Forbidden residual term in tutorial.html shell: {forbidden}")

    main_js = "\n".join(
        body for attrs, body in parser.scripts
        if attrs.get("type") != "application/json"
    )
    node = shutil.which("node")
    node_checked = False
    if node:
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(main_js)
            tp = tf.name
        try:
            proc = subprocess.run([node, "--check", tp], capture_output=True, text=True)
            if proc.returncode != 0:
                raise AssertionError(f"JS syntax check failed: {proc.stderr}")
            node_checked = True
        finally:
            pathlib.Path(tp).unlink(missing_ok=True)

    return {
        "embedded_count": len(embedded),
        "embedded_en_count": len(embedded_en),
        "lesson_count": len(lesson_mds),
        "html_chars": len(text),
        "node_checked": node_checked,
    }


def sync_tutorial() -> dict:
    text = HTML_PATH.read_text(encoding="utf-8")
    if START_MARK not in text or END_MARK not in text:
        raise RuntimeError(f"Missing {START_MARK} / {END_MARK} markers in tutorial.html")
    if START_MARK_EN not in text or END_MARK_EN not in text:
        raise RuntimeError(f"Missing {START_MARK_EN} / {END_MARK_EN} markers in tutorial.html")

    block_zh = build_embedded_block(
        collect_docs(), script_id="embedded-docs", start_mark=START_MARK, end_mark=END_MARK
    )
    block_en = build_embedded_block(
        collect_docs_en(), script_id="embedded-docs-en", start_mark=START_MARK_EN, end_mark=END_MARK_EN
    )

    updated, c1 = re.subn(
        re.escape(START_MARK) + r".*?" + re.escape(END_MARK),
        lambda _m: block_zh,
        text,
        count=1,
        flags=re.S,
    )
    updated, c2 = re.subn(
        re.escape(START_MARK_EN) + r".*?" + re.escape(END_MARK_EN),
        lambda _m: block_en,
        updated,
        count=1,
        flags=re.S,
    )
    if c1 != 1 or c2 != 1:
        raise RuntimeError("Failed to replace embedded docs blocks")
    HTML_PATH.write_text(updated, encoding="utf-8")
    return verify_tutorial(updated, check_disk_sync=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Build and verify bilingual embedded docs in tutorial.html")
    ap.add_argument("--check", action="store_true", help="Verify only without writing")
    args = ap.parse_args()
    res = verify_tutorial() if args.check else sync_tutorial()
    print(
        f"tutorial.html verified: zh_docs={res['embedded_count']}, en_docs={res['embedded_en_count']}, "
        f"lessons={res['lesson_count']}, chars={res['html_chars']:,}, node_checked={res['node_checked']}"
    )


if __name__ == "__main__":
    main()
