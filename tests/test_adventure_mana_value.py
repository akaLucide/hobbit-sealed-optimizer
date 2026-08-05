from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace

from optimizer.baseline_builder import _effective_curve_value
from optimizer.card_database import CardDatabase
from optimizer.smart_scoring import (
    _ideal_land_count,
    curve_score,
    effective_curve_value,
    primary_mana_value,
)
from optimizer.ui_helpers import curve_counts


ROOT = Path(__file__).resolve().parents[1]
DB = CardDatabase(ROOT / "hobbit_cards.json")


class AdventureMainManaValueTests(unittest.TestCase):
    def test_every_adventure_uses_main_card_mana_value(self):
        adventures = [card for card in DB.cards if card.get("layout") == "adventure"]
        self.assertEqual(len(adventures), 17)
        for card in adventures:
            expected = int(card["mana_value"])
            self.assertEqual(primary_mana_value(card), expected, card["name"])
            self.assertEqual(effective_curve_value(card), expected, card["name"])
            self.assertEqual(_effective_curve_value(card), expected, card["name"])

    def test_cheaper_adventure_does_not_move_card_down_the_curve(self):
        card = DB.by_name["Gollum, Silent Slinker // Meager Meal"]
        self.assertEqual(card["mana_value"], 4)
        self.assertEqual(
            min(
                face["mana_value"]
                for face in card["faces"]
                if "Adventure" in (face.get("type_line") or "")
            ),
            1,
        )
        self.assertEqual(effective_curve_value(card), 4)
        self.assertEqual(curve_counts(SimpleNamespace(selected_spells=[card]))["4"], 1)

    def test_curve_and_land_models_treat_main_side_as_the_card(self):
        synthetic = {
            "name": "Synthetic Adventure",
            "mana_value": 6,
            "mana_cost": "{5}{G}",
            "types": ["Creature"],
            "roles": ["creature"],
            "faces": [
                {"mana_value": 6, "mana_cost": "{5}{G}", "type_line": "Creature"},
                {"mana_value": 1, "mana_cost": "{G}", "type_line": "Instant — Adventure"},
            ],
        }
        cards = [dict(synthetic) for _ in range(23)]
        curve, notes = curve_score(cards)
        self.assertLess(curve, 20.0)
        self.assertTrue(any("MV 6+" in note or "top-end" in note for note in notes))
        self.assertGreater(_ideal_land_count(cards), 17.5)


if __name__ == "__main__":
    unittest.main()
