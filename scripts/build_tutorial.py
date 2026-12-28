"""将仓库全部 35 份 Markdown 文档安全内嵌到 docs/lessons/tutorial.html 并做完整性校验。

用法：
    python3 scripts/build_tutorial.py           # 构建并同步内嵌文档 + 校验
    python3 scripts/build_tutorial.py --check   # 仅校验 tutorial.html 与磁盘文档一致性
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
LESSONS_DIR = ROOT / "docs" / "lessons"
HTML_PATH = LESSONS_DIR / "tutorial.html"

START_MARK = "<!-- EMBEDDED_DOCS_START -->"
END_MARK = "<!-- EMBEDDED_DOCS_END -->"


def collect_docs() -> dict[str, str]:
    """收集全仓库 35 份核心 Markdown，Key 为相对于 docs/lessons/ 的规范路径。"""
    docs: dict[str, str] = {}
    for p in sorted(LESSONS_DIR.glob("*.md")):
        docs[p.name] = p.read_text(encoding="utf-8")
    for p in sorted((ROOT / "docs").glob("*.md")):
        docs[f"../{p.name}"] = p.read_text(encoding="utf-8")
    for name in ("README.md",):
        p = ROOT / name
        if p.exists():
            docs[f"../../{name}"] = p.read_text(encoding="utf-8")
    return docs


def build_embedded_block(docs: dict[str, str]) -> str:
    # 将 </ 转义为 <\/（合法 JSON 字符串），防止 Markdown 内含 </script> 等字样提前闭合标签
    raw_json = json.dumps(docs, ensure_ascii=False).replace("</", "<\\/")
    return (
        f"{START_MARK}\n"
        f'<script id="embedded-docs" type="application/json">{raw_json}</script>\n'
        f"{END_MARK}"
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


def verify_tutorial(html_text: str | None = None, *, check_disk_sync: bool = True) -> dict:
    text = html_text if html_text is not None else HTML_PATH.read_text(encoding="utf-8")
    parser = _TagValidator()
    parser.feed(text)
    if parser.stack or parser.mismatch:
        raise AssertionError(f"HTML 标签不平衡: unclosed={parser.stack} mismatch={parser.mismatch}")

    # 校验 embedded-docs JSON
    embedded_raw = next(
        (body for attrs, body in parser.scripts if attrs.get("id") == "embedded-docs"),
        None,
    )
    if not embedded_raw:
        raise AssertionError("缺少 <script id='embedded-docs'> 内嵌文档块")
    embedded = json.loads(embedded_raw)

    disk_docs = collect_docs()
    if check_disk_sync:
        missing = sorted(set(disk_docs) - set(embedded))
        extra = sorted(set(embedded) - set(disk_docs))
        if missing or extra:
            raise AssertionError(f"内嵌文档与磁盘不一致: missing={missing}, extra={extra}")
        stale = [k for k, v in disk_docs.items() if embedded.get(k) != v]
        if stale:
            raise AssertionError(f"以下文档内容过期，请先运行 build_tutorial.py 同步: {stale}")

    # 校验全部 27 份讲义被 LESSONS 索引
    lesson_mds = sorted(p.name for p in LESSONS_DIR.glob("*.md") if p.name != "README.md")
    if len(lesson_mds) != 27:
        raise AssertionError(f"期望 27 份讲义，实际 {len(lesson_mds)}")
    for fn in lesson_mds:
        if fn not in text:
            raise AssertionError(f"tutorial.html 未引用讲义 {fn}")

    # 校验页面外壳（非内嵌原始 Markdown 区）不含“诚实边界”与 Prometheus /metrics 残留
    shell_text = re.sub(
        re.escape(START_MARK) + r".*?" + re.escape(END_MARK),
        "",
        text,
        flags=re.S,
    )
    for forbidden in ("诚实边界", "Prometheus", "/metrics"):
        if forbidden.lower() in shell_text.lower():
            raise AssertionError(f"tutorial.html 页面外壳仍存在禁止残留字段: {forbidden}")

    # 提取主 JS 脚本并用 node --check 验证语法（若环境有 node）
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
                raise AssertionError(f"JS 语法检查失败: {proc.stderr}")
            node_checked = True
        finally:
            pathlib.Path(tp).unlink(missing_ok=True)

    return {
        "embedded_count": len(embedded),
        "lesson_count": len(lesson_mds),
        "html_chars": len(text),
        "node_checked": node_checked,
    }


def sync_tutorial() -> dict:
    text = HTML_PATH.read_text(encoding="utf-8")
    if START_MARK not in text or END_MARK not in text:
        raise RuntimeError(f"tutorial.html 中未找到 {START_MARK} / {END_MARK} 占位标记")
    docs = collect_docs()
    block = build_embedded_block(docs)
    pattern = re.compile(
        re.escape(START_MARK) + r".*?" + re.escape(END_MARK),
        flags=re.S,
    )
    updated, count = pattern.subn(lambda _m: block, text, count=1)
    if count != 1:
        raise RuntimeError("替换内嵌文档块失败")
    HTML_PATH.write_text(updated, encoding="utf-8")
    return verify_tutorial(updated, check_disk_sync=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="构建并校验内嵌全量 Markdown 的 tutorial.html")
    ap.add_argument("--check", action="store_true", help="仅校验不写入")
    args = ap.parse_args()
    res = verify_tutorial() if args.check else sync_tutorial()
    print(f"tutorial.html 校验通过: docs={res['embedded_count']}, lessons={res['lesson_count']}, "
          f"chars={res['html_chars']:,}, node_checked={res['node_checked']}")


if __name__ == "__main__":
    main()
