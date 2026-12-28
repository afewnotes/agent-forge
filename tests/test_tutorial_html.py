"""校验 tutorial.html 内嵌全量 Markdown 与 48 张结构化闪卡完整性。"""
from __future__ import annotations

import json
import pathlib
import re
import unittest

from scripts.build_tutorial import LESSONS_DIR, collect_docs, verify_tutorial

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML_PATH = LESSONS_DIR / "tutorial.html"


class TestTutorialHTML(unittest.TestCase):
    def test_embedded_docs_and_js_valid(self):
        res = verify_tutorial(check_disk_sync=True)
        self.assertEqual(res["lesson_count"], 27)
        self.assertEqual(res["embedded_count"], len(collect_docs()))
        self.assertGreaterEqual(res["embedded_count"], 35)
        self.assertTrue(res["node_checked"])

    def test_flashcards_48_structured_and_categories_match(self):
        html = HTML_PATH.read_text(encoding="utf-8")
        # 提取 data-cat 按钮集合与 FLASHCARDS 中的 cat/kind/fields
        btn_cats = set(re.findall(r'data-cat="([^"]+)"', html)) - {"all"}
        m = re.search(r"const FLASHCARDS=\[(.*?)\];\s*\n\s*let fcMaster", html, re.S)
        self.assertIsNotNone(m)
        body = m.group(1)
        cats = re.findall(r'cat:"([^"]+)"', body)
        kinds = re.findall(r'kind:"([^"]+)"', body)
        lessons = re.findall(r'lesson:"([^"]+)"', body)
        concepts = re.findall(r'concept:"([^"]+)"', body)
        problems = re.findall(r'problem:"([^"]+)"', body)
        scenes = re.findall(r'scene:"([^"]+)"', body)
        tips = re.findall(r'tip:"([^"]+)"', body)

        self.assertGreaterEqual(len(cats), 48)
        self.assertEqual(len(cats), len(kinds))
        self.assertEqual(len(cats), len(lessons))
        self.assertEqual(len(cats), len(concepts))
        self.assertEqual(len(cats), len(problems))
        self.assertEqual(len(cats), len(scenes))
        self.assertEqual(len(cats), len(tips))

        self.assertEqual(set(cats), btn_cats)
        self.assertEqual(set(kinds), {"概念", "问题", "场景"})
        embedded = collect_docs()
        for lpath in lessons:
            self.assertIn(lpath, embedded, msg=f"闪卡引用讲义不存在: {lpath}")


if __name__ == "__main__":
    unittest.main()
