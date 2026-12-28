"""Verify bilingual embedded Markdown docs and 48 structured flashcards in tutorial.html."""
from __future__ import annotations

import pathlib
import re
import unittest

from scripts.build_tutorial import HTML_PATH, collect_docs, collect_docs_en, verify_tutorial

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestTutorialHTML(unittest.TestCase):
    def test_embedded_docs_and_js_valid(self):
        res = verify_tutorial(check_disk_sync=True)
        self.assertEqual(res["lesson_count"], 27)
        self.assertEqual(res["embedded_count"], len(collect_docs()))
        self.assertEqual(res["embedded_en_count"], len(collect_docs_en()))
        self.assertGreaterEqual(res["embedded_count"], 35)
        self.assertGreaterEqual(res["embedded_en_count"], 35)
        self.assertTrue(res["node_checked"])

    def test_flashcards_48_structured_and_categories_match(self):
        html = HTML_PATH.read_text(encoding="utf-8")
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

        btn_kinds = set(re.findall(r'data-kind="([^"]+)"', html)) - {"all"}
        self.assertEqual(set(cats), btn_cats)
        self.assertEqual(set(kinds), {"概念", "问题", "场景", "对比选型", "用量评估"})
        self.assertEqual(set(kinds), btn_kinds)
        embedded = collect_docs()
        embedded_en = collect_docs_en()
        for lpath in lessons:
            self.assertIn(lpath, embedded, msg=f"Missing ZH lesson for flashcard: {lpath}")
            self.assertIn(lpath, embedded_en, msg=f"Missing EN lesson for flashcard: {lpath}")

        # Verify all 48 English flashcards are present and complete
        import json
        m_en = re.search(r"^const FLASHCARDS_EN\s*=\s*(\[.*\]);$", html, re.M)
        self.assertIsNotNone(m_en, "Missing FLASHCARDS_EN array in tutorial.html")
        en_cards = json.loads(m_en.group(1))
        self.assertEqual(len(en_cards), len(cats))
        for card in en_cards:
            for field in ("q", "concept", "problem", "scene", "tip"):
                self.assertTrue(card.get(field), msg=f"Empty {field} in EN flashcard")


if __name__ == "__main__":
    unittest.main()
