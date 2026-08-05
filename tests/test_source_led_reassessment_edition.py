from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "hobbit_cards.json").read_text(encoding="utf-8"))
CARDS = DATA["cards"]
BASICS = {"Plains", "Island", "Swamp", "Mountain", "Forest"}


class SourceLedReassessmentEditionTests(unittest.TestCase):
    def test_all_rating_layers_are_complete_and_auditable(self):
        finite = [card for card in CARDS if card["name"] not in BASICS]
        basics = [card for card in CARDS if card["name"] in BASICS]

        self.assertEqual(len(finite), 188)
        for field in (
            "independent_sealed_rating_5",
            "external_consensus_sealed_rating_5",
            "hybrid_sealed_rating_5",
            "v1_4_hybrid_sealed_rating_5",
            "draftsim_live_rating_5_2026_08_05",
            "v2_1_source_led_reassessment_5",
            "v2_1_final_rating_5",
        ):
            self.assertTrue(
                all(
                    isinstance(card.get(field), (int, float)) and 0 <= card[field] <= 5
                    for card in finite
                ),
                field,
            )
            self.assertTrue(all(card.get(field) is None for card in basics), field)

        self.assertTrue(
            all(
                isinstance(card.get("independent_sealed_rationale"), str)
                and card["independent_sealed_rationale"].strip()
                and isinstance(card.get("external_consensus_rationale"), str)
                and card["external_consensus_rationale"].strip()
                for card in finite
            )
        )

    def test_engine_compatibility_fields_match_v2_1_fields(self):
        for card in CARDS:
            if card["name"] in BASICS:
                self.assertEqual(card["draftsim_rating"], -1.0)
                continue
            self.assertEqual(
                card["draftsim_rating"], card["v2_1_final_rating_5"], card["name"]
            )
            self.assertEqual(
                card["draftsim_rank"], card["v2_1_final_rank"], card["name"]
            )
            self.assertEqual(card["hybrid_sealed_rating_5"], card["v2_1_final_rating_5"])
            self.assertEqual(card["hybrid_sealed_rank"], card["v2_1_final_rank"])

    def test_final_rank_uses_rating_then_collector_number(self):
        finite = [card for card in CARDS if card["name"] not in BASICS]
        expected = sorted(
            finite,
            key=lambda card: (
                -card["v2_1_final_rating_5"],
                int(card["collector_number"]),
                card["name"],
            ),
        )
        self.assertEqual(
            [card["v2_1_final_rank"] for card in expected], list(range(1, 189))
        )

    def test_prior_sources_remain_unchanged_and_auditable(self):
        finite = [card for card in CARDS if card["name"] not in BASICS]
        self.assertTrue(
            all(isinstance(card.get("legacy_pick_order_rating_5"), (int, float)) for card in finite)
        )
        self.assertTrue(all(isinstance(card.get("limited_review_rating_10"), int) for card in finite))
        self.assertTrue(
            all(card["limited_review_rating_5"] == card["limited_review_rating_10"] / 2 for card in finite)
        )
        self.assertTrue(all(isinstance(card.get("cardgamebase_scaled_5"), (int, float)) for card in finite))

    def test_original_11_hybrid_decision_flags_remain_auditable(self):
        expected = {
            "The Mountain-king's Return",
            "Long Lake Nuisance",
            "Ravenhill Flock",
            "Crude Bent Blade",
            "Gollum, Silent Slinker // Meager Meal",
            "The Misty Mountains Cold",
            "Misty Mountains Raider",
            "Thorin, Mountain-king",
            "Nasty Little Rabbit",
            "Thranduil, Sindarin Liege // Silvan Rally",
            "Sting, Bilbo's Sword",
        }
        overridden = {card["name"] for card in CARDS if card.get("hybrid_manual_override")}
        self.assertEqual(overridden, expected)

    def test_exactly_the_44_v1_4_adjustments_remain_auditable(self):
        expected = {
            "Bofur, Reliable Guardian // Concerted Care": (2.8, 3.0),
            "Goblin-town Flunkies": (2.8, 3.0),
            "Dwarven Mattock": (2.5, 2.7),
            "Snowslope Hunter": (2.9, 3.5),
            "Dori, Bearer of Friends": (2.8, 3.0),
            "Celebrate the Mountain-king": (3.6, 3.8),
            "Misty Mountains Raider": (3.1, 3.0),
            "Iron Hills Stalwart": (2.3, 2.1),
            "Smaug, the Great Calamity // Spew Flame": (3.2, 3.0),
            "Stir Up Trouble": (2.7, 2.8),
            "Desolation Prowler": (3.1, 3.4),
            "Goblin Plate Mail": (2.8, 2.9),
            "Rage into the Valley": (3.1, 3.3),
            "Gundabad Opportunist": (2.7, 2.5),
            "Bolg of the North": (3.2, 3.5),
            "Stone by Sunlight": (3.4, 3.8),
            "Iron Hills Blacksmith": (3.2, 3.3),
            "Dwalin, Weaponmaster": (2.9, 3.1),
            "Bilbo Baggins, Burglar // Take a Glance": (3.4, 3.5),
            "Mirkwood Pathmaker": (3.1, 3.2),
            "Bard's Company": (4.0, 4.1),
            "Dwarven Mauler": (2.6, 3.0),
            "Bothersome Noisemaker": (3.0, 3.7),
            "Gathering of Darkness": (3.1, 3.0),
            "Gollum, Silent Slinker // Meager Meal": (2.5, 2.1),
            "Nasty Little Rabbit": (2.8, 3.6),
            "Nighthowl Pursuer": (2.7, 3.1),
            "Duskwatch Hunter": (2.7, 2.6),
            "The Chief Warg": (3.1, 3.6),
            "Ordinary Bear": (2.4, 2.3),
            "Wilderland Scrounger": (2.9, 3.2),
            "Old Fat Spider": (3.2, 3.0),
            "Enchanted River's Grasp": (3.0, 3.2),
            "Magnificent End": (2.6, 2.8),
            "Pinecone Strike": (3.5, 3.6),
            "Bombur, Gentle Dreamer": (2.3, 2.2),
            "Great Fierce Bee": (2.1, 1.9),
            "Stony-Voiced Goblins": (2.9, 2.7),
            "Bolg's Company": (2.6, 3.0),
            "Gollum the Abandoned": (2.6, 2.7),
            "Troll Negotiations": (3.3, 3.5),
            "Tom, Bert, and William": (4.3, 4.5),
            "Kíli the Resourceful": (3.5, 3.9),
            "Bifur, Melodic Rider": (2.8, 3.0),
        }
        adjusted = {card["name"]: card for card in CARDS if card.get("v1_4_manual_adjustment")}
        self.assertEqual(set(adjusted), set(expected))
        for name, (previous, final) in expected.items():
            self.assertEqual(adjusted[name]["v1_3_hybrid_sealed_rating_5"], previous, name)
            self.assertEqual(adjusted[name]["v1_4_hybrid_sealed_rating_5"], final, name)

        retained = [
            card for card in CARDS
            if card["name"] not in BASICS and not card["v1_4_manual_adjustment"]
        ]
        self.assertEqual(len(retained), 144)
        self.assertTrue(
            all(
                card["v1_4_hybrid_sealed_rating_5"] == card["v1_3_hybrid_sealed_rating_5"]
                for card in retained
            )
        )

    def test_v2_1_uses_the_standalone_reassessment_and_six_user_targets(self):
        finite = [card for card in CARDS if card["name"] not in BASICS]
        source_led = [
            card for card in finite if not card["v2_1_user_confirmed_target"]
        ]
        user_targets = [
            card for card in finite if card["v2_1_user_confirmed_target"]
        ]
        self.assertEqual(len(source_led), 182)
        self.assertEqual(len(user_targets), 6)
        self.assertTrue(
            all(
                card["v2_1_final_rating_5"]
                == card["v2_1_source_led_reassessment_5"]
                for card in source_led
            )
        )

        expected = {
            "Dáin's Company": 3.5,
            "Settle the Wreckage": 4.4,
            "Iron Hills Stalwart": 1.9,
            "Smaug, the Great Calamity // Spew Flame": 2.9,
            "Nighthowl Pursuer": 3.3,
            "Attercop": 2.7,
        }
        self.assertEqual({card["name"] for card in user_targets}, set(expected))
        for card in user_targets:
            self.assertEqual(card["v2_1_final_rating_5"], expected[card["name"]])

        # The only two targets that differ from the standalone reassessment.
        by_name = {card["name"]: card for card in finite}
        self.assertEqual(
            by_name["Smaug, the Great Calamity // Spew Flame"][
                "v2_1_source_led_reassessment_5"
            ],
            3.0,
        )
        self.assertEqual(
            by_name["Nighthowl Pursuer"]["v2_1_source_led_reassessment_5"], 3.2
        )

    def test_frozen_engine_uses_only_compatibility_fields(self):
        forbidden = (
            "legacy_pick_order_rating_5",
            "limited_review_rating_10",
            "independent_sealed_rating_5",
            "external_consensus_sealed_rating_5",
            "hybrid_sealed_rating_5",
        )
        for path in (ROOT / "optimizer").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for field in forbidden:
                self.assertNotIn(field, text, f"{path.name}: {field}")

    def test_comparison_csv_has_every_card_and_source_led_decision(self):
        with (ROOT / "rating_source_comparison.csv").open(
            "r", encoding="utf-8", newline=""
        ) as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 188)
        self.assertEqual({int(row["collector_number"]) for row in rows}, set(range(1, 189)))
        self.assertEqual(sum(row["user_confirmed_target"] == "Yes" for row in rows), 6)
        self.assertEqual(
            sum(
                row["decision_basis"] == "Standalone source-led reassessment"
                for row in rows
            ),
            182,
        )
        self.assertTrue(all(row["rationale"].strip() for row in rows))

    def test_ui_uses_final_branding_and_native_scale(self):
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('page_title="The Hobbit Sealed Optimizer"', app)
        self.assertIn('st.title("The Hobbit Sealed Optimizer")', app)
        self.assertNotIn("How to use", app)
        self.assertNotIn("Recommended v2.1 edition", app)
        self.assertNotIn("Source-Led Reassessment Edition", app)
        self.assertIn("Sealed rating avg", app)
        self.assertIn("Sealed /5", app)
        self.assertNotIn('metric("Review avg"', app)
        self.assertNotIn('metric("Draftsim avg"', app)


if __name__ == "__main__":
    unittest.main()
