from __future__ import annotations

import unittest
from pathlib import Path

from optimizer.card_database import CardDatabase
from optimizer.pool_parser import parse_pool_text
from optimizer.smart_builder import SmartBuilder
from optimizer.ui_helpers import (
    confidence_label,
    curve_counts,
    decklist_text,
    land_rows,
    mana_rows,
    score_rows,
    spell_rows,
)

ROOT = Path(__file__).resolve().parents[1]
DB = CardDatabase(ROOT / "hobbit_cards.json")


class Phase7InterfaceHelperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parsed = parse_pool_text((ROOT / "sample_pool.txt").read_text(encoding="utf-8"), DB)
        valid = [r for r in SmartBuilder(DB).build_all(parsed.counts) if r.valid]
        cls.builds = valid[:3]

    def test_confidence_labels(self):
        self.assertEqual(confidence_label(0.1), "Essentially tied")
        self.assertEqual(confidence_label(0.8), "Slight preference")
        self.assertEqual(confidence_label(1.7), "Clear preference")
        self.assertEqual(confidence_label(3.0), "Strong preference")

    def test_ui_rows_cover_full_deck(self):
        for build in self.builds:
            self.assertEqual(sum(row["Qty"] for row in spell_rows(build)), build.spell_count)
            self.assertEqual(sum(row["Qty"] for row in land_rows(build)), build.land_count)
            self.assertEqual(sum(curve_counts(build).values()), build.spell_count)
            self.assertEqual(len(score_rows(build)), 6)
            self.assertEqual(len(mana_rows(build)), len(build.colors))

    def test_copyable_decklist_has_40_cards(self):
        for build in self.builds:
            total = 0
            for line in decklist_text(build).splitlines():
                if not line.strip():
                    continue
                qty, _ = line.split(" ", 1)
                total += int(qty)
            self.assertEqual(total, 40)

    def test_setup_and_launcher_exist(self):
        self.assertTrue((ROOT / "setup_app.bat").exists())
        self.assertTrue((ROOT / "run_app.bat").exists())
        setup = (ROOT / "setup_app.bat").read_text(encoding="utf-8").lower()
        run = (ROOT / "run_app.bat").read_text(encoding="utf-8").lower()
        self.assertIn("pip install", setup)
        self.assertIn("streamlit run app.py", run)

    def test_streamlit_app_is_present_and_uses_backend(self):
        text = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("SmartBuilder", text)
        self.assertIn("parse_pool_text", text)
        self.assertIn("Build Decks", text)
        self.assertIn("Top Builds", text)


if __name__ == "__main__":
    unittest.main()
