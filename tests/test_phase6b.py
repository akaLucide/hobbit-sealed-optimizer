from __future__ import annotations

import unittest
from collections import Counter
from pathlib import Path

from optimizer.baseline_builder import COLOR_PAIRS
from optimizer.card_database import CardDatabase
from optimizer.mana import forced_off_color_pips, is_primary_spell_castable
from optimizer.pool_parser import PoolParseError, parse_pool_text
from optimizer.smart_builder import (
    COLOR_TRIPLES, MAX_SPLASH_CARDS, MIN_THREE_COLOR_CARDS_PER_COLOR,
    THREE_COLOR_MIN_SCORE_GAIN, SmartBuilder, three_color_dependency_counts,
)
from optimizer.smart_scoring import (
    GOOD_STUFF_WEIGHTS, WEIGHTS,
    effective_curve_value,
    score_deck,
    splash_candidate_allowed,
)


ROOT = Path(__file__).resolve().parents[1]
DB = CardDatabase(ROOT / "hobbit_cards.json")


class DatabaseAndParserTests(unittest.TestCase):
    def test_database_complete(self):
        self.assertEqual(len(DB.cards), 193)
        self.assertTrue(all(card.get("draftsim_rating") is not None for card in DB.cards))
        self.assertTrue(all(card.get("draftsim_rank") is not None for card in DB.cards))
        self.assertTrue(all(card.get("roles") for card in DB.cards))

    def test_adventure_and_accent_aliases(self):
        self.assertEqual(DB.resolve("Seek the Heart")["name"], "The Arkenstone // Seek the Heart")
        self.assertTrue(DB.resolve("Gloin the Mighty")["name"].startswith("Glóin the Mighty"))

    def test_basics_ignored(self):
        parsed = parse_pool_text("1 Mountain\n1 Forest\n2 Long-Bodied Grey Dog\n", DB)
        self.assertEqual(parsed.counts["Long-Bodied Grey Dog"], 2)
        self.assertEqual(len(parsed.warnings), 2)

    def test_unknown_card_errors(self):
        with self.assertRaises(PoolParseError):
            parse_pool_text("1 Definitely Not A Hobbit Card\n", DB)


class Phase6BCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parsed = parse_pool_text((ROOT / "sample_pool.txt").read_text(encoding="utf-8"), DB)
        cls.pool = parsed.counts
        cls.builder = SmartBuilder(DB)
        cls.results = cls.builder.build_all(cls.pool)
        cls.valid = [r for r in cls.results if r.valid]

    def test_phase6b_main_weights(self):
        self.assertAlmostEqual(sum(WEIGHTS.values()), 1.0)
        self.assertEqual(WEIGHTS["card_quality"], 0.45)
        self.assertEqual(WEIGHTS["synergy"], 0.10)
        self.assertEqual(WEIGHTS["curve"], 0.15)
        self.assertEqual(WEIGHTS["removal"], 0.10)
        self.assertEqual(WEIGHTS["creatures"], 0.10)
        self.assertEqual(WEIGHTS["mana_consistency"], 0.10)

    def test_good_stuff_weights(self):
        self.assertAlmostEqual(sum(GOOD_STUFF_WEIGHTS.values()), 1.0)
        self.assertEqual(GOOD_STUFF_WEIGHTS["card_quality"], 0.45)
        self.assertEqual(GOOD_STUFF_WEIGHTS["synergy"], 0.05)
        self.assertEqual(GOOD_STUFF_WEIGHTS["removal"], 0.15)
        self.assertLess(GOOD_STUFF_WEIGHTS["synergy"], WEIGHTS["synergy"])

    def test_top_results_are_valid_40_card_decks(self):
        self.assertGreaterEqual(len(self.valid), 3)
        for result in self.valid:
            self.assertIn(result.land_count, {16, 17, 18})
            self.assertEqual(result.spell_count + result.land_count, 40)

    def test_no_cards_invented_beyond_pool(self):
        for result in self.valid:
            chosen = Counter(card["name"] for card in result.selected_spells + result.nonbasic_lands)
            for name, qty in chosen.items():
                self.assertLessEqual(qty, self.pool[name])

    def test_score_is_exact_weighted_sum(self):
        for result in self.valid:
            components = result.score.component_dict()
            weights = GOOD_STUFF_WEIGHTS if result.evaluation_profile == "good_stuff" else WEIGHTS
            expected = sum(components[key] * weights[key] for key in weights)
            self.assertAlmostEqual(result.deck_score, expected, places=3)

    def test_top_results_sorted(self):
        scores = [r.deck_score for r in self.valid]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_splash_is_conservative_and_source_checked(self):
        splashed = [r for r in self.valid if r.splash_color]
        self.assertTrue(splashed, "Sample benchmark should exercise at least one accepted splash.")
        for result in splashed:
            cards = result.splash_cards()
            self.assertLessEqual(len(cards), MAX_SPLASH_CARDS)
            self.assertGreaterEqual(len(cards), 1)
            rel = dict(result.score.splash_reliability)
            effective = dict(result.score.effective_sources)[result.splash_color]
            self.assertGreaterEqual(effective, 3.5)
            for card in cards:
                pips = forced_off_color_pips(card, result.base_pair, result.splash_color)
                minimum = 0.82 if pips >= 2 else (0.80 if int(card.get("mana_value") or 0) <= 3 else 0.74)
                self.assertGreaterEqual(rel[card["name"]] + 1e-9, minimum)

    def test_deterministic_pair_result(self):
        first = self.builder.build_pair(self.pool, ("R", "G"))
        again = self.builder.build_pair(self.pool, ("R", "G"))
        self.assertEqual(first.splash_color, again.splash_color)
        self.assertEqual(first.land_count, again.land_count)
        self.assertEqual([c["name"] for c in first.selected_spells], [c["name"] for c in again.selected_spells])
        self.assertAlmostEqual(first.deck_score, again.deck_score, places=6)

    def test_double_pip_four_drop_is_not_a_splash(self):
        smaug = DB.by_name["Smaug the Magnificent"]
        allowed, reason = splash_candidate_allowed(smaug, ("B", "G"), "R")
        self.assertFalse(allowed)
        self.assertIn("double-pip", reason)

    def test_three_color_single_pip_card_can_be_considered(self):
        thranduil = DB.by_name["Thranduil, the Elvenking"]
        self.assertFalse(is_primary_spell_castable(thranduil, ("B", "G")))
        self.assertTrue(is_primary_spell_castable(thranduil, ("B", "G", "U")))
        # This edition intentionally rates Thranduil much lower, so isolate the
        # mana-rule behavior from the active rating source for this unit test.
        boosted = dict(thranduil)
        boosted["draftsim_rating"] = 5.0
        allowed, _ = splash_candidate_allowed(boosted, ("B", "G"), "U")
        self.assertTrue(allowed)

    def test_exactly_22_castable_spells_can_build_18_lands(self):
        pair = ("U", "B")
        eligible = [
            c for c in DB.cards
            if "Land" not in c.get("types", []) and is_primary_spell_castable(c, pair)
        ]
        eligible.sort(key=lambda c: (-(c.get("draftsim_rating") or 0), c["name"]))
        pool = Counter(c["name"] for c in eligible[:22])
        variants = self.builder.build_pair_variants(pool, pair)
        self.assertEqual(len(variants), 1)
        self.assertEqual(variants[0].land_count, 18)
        self.assertEqual(variants[0].spell_count, 22)

    def test_extremely_lean_pool_can_prefer_16_lands(self):
        pair = ("W", "U")
        cards = [
            c for c in DB.cards
            if "Land" not in c.get("types", [])
            and is_primary_spell_castable(c, pair)
            and effective_curve_value(c) <= 3
        ]
        cards.sort(key=lambda c: (effective_curve_value(c), -(c.get("draftsim_rating") or 0), c["name"]))
        pool = Counter(c["name"] for c in cards[:32])
        variants = self.builder.build_pair_variants(pool, pair)
        best = max(variants, key=lambda r: r.deck_score)
        self.assertEqual(best.land_count, 16)
        self.assertLess(best.score.ideal_land_count, 16.5)

    def test_deliberately_top_heavy_pool_can_prefer_18_lands(self):
        pair = ("B", "G")
        eligible = [
            c for c in DB.cards
            if "Land" not in c.get("types", []) and is_primary_spell_castable(c, pair)
        ]
        low = sorted(
            [c for c in eligible if effective_curve_value(c) <= 3],
            key=lambda c: (-(c.get("draftsim_rating") or 0), c["name"]),
        )[:12]
        high = sorted(
            [c for c in eligible if effective_curve_value(c) >= 5],
            key=lambda c: (-(c.get("draftsim_rating") or 0), c["name"]),
        )[:20]
        pool = Counter(c["name"] for c in (low + high)[:32])
        variants = self.builder.build_pair_variants(pool, pair)
        best = max(variants, key=lambda r: r.deck_score)
        self.assertEqual(best.land_count, 18)
        self.assertGreater(best.score.ideal_land_count, 17.0)

    def test_full_mana_plan_can_improve_over_fast_search_plan(self):
        pair = ("R", "G")
        result = self.builder.build_pair(self.pool, pair)
        _, pool_lands = self.builder._expand_pool(self.pool)
        recalculated = score_deck(
            result.selected_spells,
            pool_lands,
            result.base_pair,
            result.colors,
            result.land_count,
            fast_mana=False,
        )
        self.assertAlmostEqual(result.deck_score, recalculated.deck_score, places=6)
        self.assertEqual(result.basic_lands, Counter(dict(recalculated.basic_lands)))

    def test_batch_file_has_immediate_running_message(self):
        text = (ROOT / "run_pool.bat").read_text(encoding="utf-8").lower()
        self.assertIn("running the hobbit sealed optimizer", text)

    def test_all_ten_three_color_combinations_are_defined(self):
        self.assertEqual(len(COLOR_TRIPLES), 10)
        self.assertEqual(len(set(COLOR_TRIPLES)), 10)

    def test_three_color_results_are_genuinely_three_color(self):
        three = [r for r in self.valid if r.build_type == "three_color"]
        self.assertTrue(three, "The sample benchmark should exercise genuine three-color support.")
        for result in three:
            counts = three_color_dependency_counts(result.selected_spells, tuple(result.colors))
            for color in result.colors:
                self.assertGreaterEqual(counts[color], MIN_THREE_COLOR_CARDS_PER_COLOR)
            self.assertIsNone(result.splash_color)
            self.assertIn("Three-Color", result.pair_name)

    def test_three_color_results_have_real_source_support(self):
        for result in [r for r in self.valid if r.build_type == "three_color"]:
            effective = dict(result.score.effective_sources)
            self.assertGreaterEqual(result.score.mana_consistency, 80.0)
            for color in result.colors:
                self.assertGreaterEqual(effective[color], 5.0)
            if result.land_count == 16:
                self.assertGreaterEqual(result.score.mana_consistency, 90.0)
                self.assertGreaterEqual(min(effective[c] for c in result.colors), 7.0)

    def test_accepted_three_color_build_beats_simpler_reference(self):
        for result in [r for r in self.valid if r.build_type == "three_color"]:
            self.assertIsNotNone(result.two_color_reference_score)
            self.assertGreaterEqual(
                result.deck_score + 1e-9,
                result.two_color_reference_score + THREE_COLOR_MIN_SCORE_GAIN,
            )

    def test_splash_and_three_color_labels_are_distinct(self):
        splashes = [r for r in self.valid if r.build_type == "splash"]
        three = [r for r in self.valid if r.build_type == "three_color"]
        self.assertTrue(splashes)
        self.assertTrue(three)
        self.assertTrue(all("Splash" in r.pair_name for r in splashes))
        self.assertTrue(all("Three-Color" in r.pair_name for r in three))


    def test_good_stuff_profile_is_exercised(self):
        good = [r for r in self.valid if r.evaluation_profile == "good_stuff"]
        self.assertTrue(good, "Sample pool should exercise the archetype-neutral Good Stuff evaluator.")
        self.assertTrue(all(r.build_type == "three_color" for r in good))
        self.assertTrue(all(r.theme_name == "Good Stuff / Card Quality" for r in good))

    def test_confidence_indicator_is_rendered(self):
        from optimizer.reporting import render_summary
        text = render_summary(self.valid[:3], sum(self.pool.values()))
        self.assertIn("CONFIDENCE:", text)
        self.assertIn("Main weights: 45% Quality | 10% Synergy", text)

if __name__ == "__main__":
    unittest.main()
