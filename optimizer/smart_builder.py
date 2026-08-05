from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from .baseline_builder import BaselineBuilder, COLOR_NAMES, COLOR_PAIRS, _copy_sort_key
from .card_database import CardDatabase
from .mana import BASIC_NAMES, COLORS, colored_options, forced_off_color_pips, is_primary_spell_castable, mana_symbols
from .smart_scoring import (
    PAIR_ARCHETYPE,
    ScoreBreakdown,
    adjusted_rating,
    effective_curve_value,
    interaction_units,
    is_creature,
    score_deck,
    splash_candidate_allowed,
)


LAND_COUNTS = (16, 17, 18)
MAX_SPLASH_CARDS = 2
SPLASH_MIN_SCORE_GAIN = 0.75
MIN_THREE_COLOR_CARDS_PER_COLOR = 3
THREE_COLOR_MIN_SCORE_GAIN = 1.50
THREE_COLOR_SCREEN_MARGIN = 2.0
THREE_COLOR_MAX_FULL_SEARCHES = 4
COLOR_TRIPLES = tuple(combinations(COLORS, 3))


@dataclass
class SmartBuildResult:
    base_pair: tuple[str, str]
    colors: tuple[str, ...]
    splash_color: str | None
    valid: bool
    invalid_reason: str | None
    selected_spells: list[dict[str, Any]]
    nonbasic_lands: list[dict[str, Any]]
    basic_lands: Counter[str]
    score: ScoreBreakdown | None
    eligible_spell_count: int
    baseline_selected_names: Counter[str]
    search_evaluations: int
    splash_candidates_considered: int = 0
    two_color_reference_score: float | None = None
    build_type: str = "two_color"

    @property
    def pair(self) -> tuple[str, str]:
        return self.base_pair

    @property
    def pair_code(self) -> str:
        return "".join(self.base_pair)

    @property
    def color_code(self) -> str:
        return "".join(self.colors)

    @property
    def pair_name(self) -> str:
        if self.build_type == "three_color":
            return f"{self.color_code} — Three-Color"
        if self.splash_color:
            return f"{self.pair_code} + {self.splash_color} Splash"
        return f"{COLOR_NAMES[self.base_pair[0]]}/{COLOR_NAMES[self.base_pair[1]]}"

    @property
    def land_count(self) -> int:
        return self.score.land_count if self.score else 0

    @property
    def spell_count(self) -> int:
        return len(self.selected_spells)

    @property
    def deck_score(self) -> float:
        return self.score.deck_score if self.score else 0.0

    @property
    def draftsim_total(self) -> float:
        return sum(float(card.get("draftsim_rating") or 0.0) for card in self.selected_spells)

    @property
    def draftsim_average(self) -> float:
        return self.draftsim_total / len(self.selected_spells) if self.selected_spells else 0.0

    @property
    def creature_count(self) -> int:
        return sum(1 for card in self.selected_spells if is_creature(card))

    @property
    def interaction_count(self) -> int:
        return sum(1 for card in self.selected_spells if interaction_units(card) > 0)

    @property
    def theme_code(self) -> str:
        return self.score.theme_code if self.score else self.pair_code

    @property
    def theme_name(self) -> str:
        if self.score and self.score.evaluation_profile == "good_stuff":
            return "Good Stuff / Card Quality"
        return PAIR_ARCHETYPE.get(self.theme_code, "Open Sealed shell")

    @property
    def evaluation_profile(self) -> str:
        return self.score.evaluation_profile if self.score else "theme"

    def splash_cards(self) -> list[dict[str, Any]]:
        if self.build_type != "splash" or not self.splash_color:
            return []
        return [card for card in self.selected_spells if not is_primary_spell_castable(card, self.base_pair)]

    def changes_from_baseline(self) -> tuple[Counter[str], Counter[str]]:
        smart = Counter(card["name"] for card in self.selected_spells)
        added = smart - self.baseline_selected_names
        removed = self.baseline_selected_names - smart
        return added, removed

    def to_dict(self) -> dict[str, Any]:
        added, removed = self.changes_from_baseline()
        return {
            "base_pair": list(self.base_pair),
            "base_pair_code": self.pair_code,
            "colors": list(self.colors),
            "color_code": self.color_code,
            "splash_color": self.splash_color,
            "build_type": self.build_type,
            "display_name": self.pair_name,
            "valid": self.valid,
            "invalid_reason": self.invalid_reason,
            "deck_score": self.deck_score,
            "components": self.score.component_dict() if self.score else {},
            "notes": list(self.score.notes) if self.score else [],
            "theme_code": self.theme_code,
            "theme_name": self.theme_name,
            "evaluation_profile": self.evaluation_profile,
            "draftsim_total": round(self.draftsim_total, 4),
            "draftsim_average": round(self.draftsim_average, 4),
            "eligible_spell_count": self.eligible_spell_count,
            "creature_count": self.creature_count,
            "interaction_count": self.interaction_count,
            "search_evaluations": self.search_evaluations,
            "splash_candidates_considered": self.splash_candidates_considered,
            "two_color_reference_score": self.two_color_reference_score,
            "land_count": self.land_count,
            "spell_count": self.spell_count,
            "ideal_land_count": self.score.ideal_land_count if self.score else None,
            "splash_reliability": dict(self.score.splash_reliability) if self.score else {},
            "changes_from_rating_only": {
                "added": dict(added),
                "removed": dict(removed),
            },
            "spells": [
                {
                    "name": card["name"],
                    "mana_value": card.get("mana_value"),
                    "draftsim_rating": card.get("draftsim_rating"),
                    "draftsim_rank": card.get("draftsim_rank"),
                    "is_splash": bool(self.build_type == "splash" and self.splash_color and not is_primary_spell_castable(card, self.base_pair)),
                }
                for card in self.selected_spells
            ],
            "lands": {
                "nonbasic": [card["name"] for card in self.nonbasic_lands],
                "basic": dict(self.basic_lands),
            },
            "mana": {
                "colored_demand": dict(self.score.colored_demand) if self.score else {},
                "land_sources": dict(self.score.land_sources) if self.score else {},
                "effective_sources": dict(self.score.effective_sources) if self.score else {},
            },
        }


@dataclass
class ThreeColorScreen:
    colors: tuple[str, str, str]
    scoring_profile: str
    selected_spells: list[dict[str, Any]]
    total_lands: int
    screen_score: float
    eligible_count: int
    search_evaluations: int


def _copy_id(card: dict[str, Any]) -> tuple[str, int]:
    return (card["name"], int(card.get("_pool_copy_index", 1)))


def _selection_key(cards: list[dict[str, Any]]) -> tuple[tuple[str, int], ...]:
    return tuple(sorted(_copy_id(card) for card in cards))


def _splash_count(cards: list[dict[str, Any]], base_pair: tuple[str, str]) -> int:
    return sum(1 for card in cards if not is_primary_spell_castable(card, base_pair))


def three_color_dependency_counts(
    cards: list[dict[str, Any]], colors: tuple[str, str, str]
) -> Counter[str]:
    """Count spells that truly need each color in a three-color shell.

    A spell counts for color C when it is castable with all three colors but is
    no longer castable after C is removed. Hybrid cards therefore do not create
    fake color commitments when another color can pay the symbol.
    """
    counts: Counter[str] = Counter({color: 0 for color in colors})
    for color in colors:
        without = tuple(c for c in colors if c != color)
        counts[color] = sum(
            1
            for card in cards
            if is_primary_spell_castable(card, colors)
            and not is_primary_spell_castable(card, without)
        )
    return counts


def is_genuine_three_color(
    cards: list[dict[str, Any]], colors: tuple[str, str, str]
) -> bool:
    counts = three_color_dependency_counts(cards, colors)
    return all(counts[color] >= MIN_THREE_COLOR_CARDS_PER_COLOR for color in colors)


def _seed_sort_key(card: dict[str, Any], mode: str, colors: tuple[str, ...]) -> tuple[Any, ...]:
    rating = adjusted_rating(card, colors)
    mv = effective_curve_value(card)
    bonus = 0.0
    if mode == "curve":
        if mv <= 2:
            bonus += 0.25
        elif mv == 3:
            bonus += 0.14
        elif mv >= 6:
            bonus -= 0.12
        if "ramp" in card.get("roles", []):
            bonus += 0.08
    elif mode == "interaction":
        bonus += min(0.35, interaction_units(card) * 0.25)
    elif mode == "creatures":
        if is_creature(card):
            bonus += 0.15
        if is_creature(card) and mv <= 3:
            bonus += 0.08
    elif mode == "theme":
        for code in ("wu", "wr", "ug", "br", "bg"):
            if set(code.upper()).issubset(set(colors)) and any(tag.startswith(code + "_") for tag in card.get("synergy_tags", [])):
                bonus += 0.18
                break
        if any("payoff" in tag for tag in card.get("synergy_tags", [])):
            bonus += 0.05
    return (-(rating + bonus), int(card.get("draftsim_rank", 9999)), card["name"], card.get("_pool_copy_index", 1))


class SmartBuilder:
    """Phase 5 deterministic advanced-mana, splash, and three-color optimizer."""

    def __init__(self, database: CardDatabase):
        self.database = database
        self.baseline = BaselineBuilder(database)

    def _expand_pool(self, pool: Counter[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return self.baseline._expand_pool(pool)

    def _materialize_lands(
        self, pool_lands: list[dict[str, Any]], score: ScoreBreakdown
    ) -> tuple[list[dict[str, Any]], Counter[str]]:
        name_to_lands: dict[str, list[dict[str, Any]]] = {}
        for land in pool_lands:
            name_to_lands.setdefault(land["name"], []).append(land)
        nonbasic_objs: list[dict[str, Any]] = []
        used: Counter[str] = Counter()
        for name in score.land_nonbasics:
            if name not in name_to_lands or used[name] >= len(name_to_lands[name]):
                raise RuntimeError(f"Land plan requested unavailable copy of {name}")
            nonbasic_objs.append(name_to_lands[name][used[name]])
            used[name] += 1
        basics = Counter({name: qty for name, qty in score.basic_lands})
        return nonbasic_objs, basics

    def _score_cached(
        self,
        selected: list[dict[str, Any]],
        pool_lands: list[dict[str, Any]],
        base_pair: tuple[str, str],
        colors: tuple[str, ...],
        total_lands: int,
        cache: dict[tuple[Any, ...], ScoreBreakdown],
        construction_mode: str | None = None,
        scoring_profile: str = "theme",
    ) -> ScoreBreakdown:
        key = (scoring_profile,) + _selection_key(selected)
        if key not in cache:
            cache[key] = score_deck(
                selected, pool_lands, base_pair, colors, total_lands,
                fast_mana=True, construction_mode=construction_mode,
                scoring_profile=scoring_profile,
            )
        return cache[key]

    def _selection_valid(
        self,
        cards: list[dict[str, Any]],
        spell_count: int,
        base_pair: tuple[str, str],
        splash_color: str | None,
    ) -> bool:
        if len(cards) != spell_count:
            return False
        if splash_color is None:
            return all(is_primary_spell_castable(card, base_pair) for card in cards)
        return _splash_count(cards, base_pair) <= MAX_SPLASH_CARDS

    def _greedy_seed(
        self,
        ranked: list[dict[str, Any]],
        spell_count: int,
        base_pair: tuple[str, str],
        splash_color: str | None,
    ) -> list[dict[str, Any]]:
        selected: list[dict[str, Any]] = []
        splashes = 0
        for card in ranked:
            off = not is_primary_spell_castable(card, base_pair)
            if off and splash_color is None:
                continue
            if off and splashes >= MAX_SPLASH_CARDS:
                continue
            selected.append(card)
            if off:
                splashes += 1
            if len(selected) == spell_count:
                break
        return selected

    def _make_seeds(
        self,
        eligible: list[dict[str, Any]],
        spell_count: int,
        base_pair: tuple[str, str],
        colors: tuple[str, ...],
        splash_color: str | None,
        modes: tuple[str, ...] = ("power", "curve", "interaction", "theme"),
    ) -> list[list[dict[str, Any]]]:
        seeds: list[list[dict[str, Any]]] = []
        seen: set[tuple[tuple[str, int], ...]] = set()
        for mode in modes:
            ranked = sorted(eligible, key=lambda card: _seed_sort_key(card, mode, colors))
            cards = self._greedy_seed(ranked, spell_count, base_pair, splash_color)
            if self._selection_valid(cards, spell_count, base_pair, splash_color):
                key = _selection_key(cards)
                if key not in seen:
                    seen.add(key)
                    seeds.append(cards)
        return seeds

    def _hill_climb(
        self,
        seed: list[dict[str, Any]],
        eligible: list[dict[str, Any]],
        pool_lands: list[dict[str, Any]],
        base_pair: tuple[str, str],
        colors: tuple[str, ...],
        splash_color: str | None,
        total_lands: int,
        cache: dict[tuple[Any, ...], ScoreBreakdown],
        max_rounds: int,
    ) -> list[dict[str, Any]]:
        selected = list(seed)
        spell_count = 40 - total_lands
        for _ in range(max_rounds):
            current = self._score_cached(selected, pool_lands, base_pair, colors, total_lands, cache)
            best_score = current.deck_score
            best_swap: tuple[int, dict[str, Any]] | None = None
            selected_ids = {_copy_id(card) for card in selected}
            excluded = [card for card in eligible if _copy_id(card) not in selected_ids]

            for idx, _ in enumerate(selected):
                for incoming in excluded:
                    trial = list(selected)
                    trial[idx] = incoming
                    if not self._selection_valid(trial, spell_count, base_pair, splash_color):
                        continue
                    score = self._score_cached(trial, pool_lands, base_pair, colors, total_lands, cache)
                    if score.deck_score > best_score + 1e-7:
                        best_score = score.deck_score
                        best_swap = (idx, incoming)
                    elif best_swap is not None and abs(score.deck_score - best_score) <= 1e-7:
                        if _copy_sort_key(incoming) < _copy_sort_key(best_swap[1]):
                            best_swap = (idx, incoming)
            if best_swap is None:
                break
            idx, incoming = best_swap
            selected[idx] = incoming
        return selected

    def _full_two_color_17(
        self,
        eligible: list[dict[str, Any]],
        pool_lands: list[dict[str, Any]],
        pair: tuple[str, str],
    ) -> tuple[list[dict[str, Any]], ScoreBreakdown, int]:
        cache: dict[tuple[tuple[str, int], ...], ScoreBreakdown] = {}
        seeds = self._make_seeds(eligible, 23, pair, pair, None)
        if not seeds:
            raise RuntimeError("Could not create a valid two-color seed.")

        finalists: list[list[dict[str, Any]]] = []
        seen: set[tuple[tuple[str, int], ...]] = set()
        for seed in seeds:
            candidate = self._hill_climb(seed, eligible, pool_lands, pair, pair, None, 17, cache, max_rounds=14)
            key = _selection_key(candidate)
            if key not in seen:
                seen.add(key)
                finalists.append(candidate)

        # Search uses the fast mana allocation; only a handful of finalists pay
        # for the full basic-land optimization. This keeps Phase 5 responsive.
        best_cards = finalists[0]
        best_score = score_deck(best_cards, pool_lands, pair, pair, 17)
        for candidate in finalists[1:]:
            score = score_deck(candidate, pool_lands, pair, pair, 17)
            if score.deck_score > best_score.deck_score + 1e-7:
                best_cards, best_score = candidate, score
            elif abs(score.deck_score - best_score.deck_score) <= 1e-7:
                if sum(adjusted_rating(c, pair) for c in candidate) > sum(adjusted_rating(c, pair) for c in best_cards):
                    best_cards, best_score = candidate, score
        return best_cards, best_score, len(cache)

    def _resize_two_color(
        self,
        base_cards: list[dict[str, Any]],
        eligible: list[dict[str, Any]],
        pool_lands: list[dict[str, Any]],
        pair: tuple[str, str],
        total_lands: int,
    ) -> tuple[list[dict[str, Any]], ScoreBreakdown, int]:
        target = 40 - total_lands
        cache: dict[tuple[tuple[str, int], ...], ScoreBreakdown] = {}
        selected_ids = {_copy_id(card) for card in base_cards}
        if target == len(base_cards) + 1:
            candidates = [card for card in eligible if _copy_id(card) not in selected_ids]
            if not candidates:
                raise RuntimeError("No card available for a 24-spell/16-land build.")
            best_cards = base_cards + [candidates[0]]
            best_score = self._score_cached(best_cards, pool_lands, pair, pair, total_lands, cache)
            for incoming in candidates[1:]:
                trial = base_cards + [incoming]
                score = self._score_cached(trial, pool_lands, pair, pair, total_lands, cache)
                if score.deck_score > best_score.deck_score:
                    best_cards, best_score = trial, score
        elif target == len(base_cards) - 1:
            best_cards = base_cards[:-1]
            best_score = self._score_cached(best_cards, pool_lands, pair, pair, total_lands, cache)
            for idx in range(len(base_cards)):
                trial = [card for i, card in enumerate(base_cards) if i != idx]
                score = self._score_cached(trial, pool_lands, pair, pair, total_lands, cache)
                if score.deck_score > best_score.deck_score:
                    best_cards, best_score = trial, score
        else:
            raise ValueError("Resize expects a one-spell change from the 17-land deck.")

        best_cards = self._hill_climb(best_cards, eligible, pool_lands, pair, pair, None, total_lands, cache, max_rounds=7)
        best_score = score_deck(best_cards, pool_lands, pair, pair, total_lands)
        return best_cards, best_score, len(cache)

    def _result_from_selection(
        self,
        base_pair: tuple[str, str],
        colors: tuple[str, ...],
        splash_color: str | None,
        selected: list[dict[str, Any]],
        score: ScoreBreakdown,
        pool_lands: list[dict[str, Any]],
        eligible_count: int,
        rating_baseline: Counter[str],
        evaluations: int,
        splash_candidates_considered: int = 0,
        build_type: str | None = None,
    ) -> SmartBuildResult:
        nonbasics, basics = self._materialize_lands(pool_lands, score)
        selected = sorted(selected, key=lambda card: (effective_curve_value(card), int(card.get("draftsim_rank", 9999)), card["name"]))
        if build_type is None:
            build_type = "splash" if splash_color else "two_color"
        return SmartBuildResult(
            base_pair=base_pair,
            colors=colors,
            splash_color=splash_color,
            valid=True,
            invalid_reason=None,
            selected_spells=selected,
            nonbasic_lands=nonbasics,
            basic_lands=basics,
            score=score,
            eligible_spell_count=eligible_count,
            baseline_selected_names=rating_baseline,
            search_evaluations=evaluations,
            splash_candidates_considered=splash_candidates_considered,
            build_type=build_type,
        )

    def _rating_baseline(
        self,
        eligible: list[dict[str, Any]],
        spell_count: int,
        pair: tuple[str, str],
        splash_color: str | None,
    ) -> Counter[str]:
        ranked = sorted(eligible, key=_copy_sort_key)
        seed = self._greedy_seed(ranked, spell_count, pair, splash_color)
        return Counter(card["name"] for card in seed)

    def _splash_candidate_list(
        self,
        pool_spells: list[dict[str, Any]],
        pair: tuple[str, str],
        splash_color: str,
    ) -> list[dict[str, Any]]:
        tri = pair + (splash_color,)
        output = []
        for card in pool_spells:
            allowed, _ = splash_candidate_allowed(card, pair, splash_color)
            if allowed and is_primary_spell_castable(card, tri):
                output.append(card)
        output.sort(key=lambda c: (-adjusted_rating(c, tri), int(c.get("draftsim_rank", 9999)), c["name"], c.get("_pool_copy_index", 1)))
        return output[:5]

    def _splash_plan_valid(self, cards: list[dict[str, Any]], score: ScoreBreakdown, pair: tuple[str, str], splash: str) -> bool:
        splash_cards = [card for card in cards if not is_primary_spell_castable(card, pair)]
        if not splash_cards or len(splash_cards) > MAX_SPLASH_CARDS:
            return False
        rel = dict(score.splash_reliability)
        effective = dict(score.effective_sources).get(splash, 0.0)
        for card in splash_cards:
            probability = rel.get(card["name"], 0.0)
            pips = forced_off_color_pips(card, pair, splash)
            mv = int(card.get("mana_value") or effective_curve_value(card))
            minimum = 0.82 if pips >= 2 else (0.80 if mv <= 3 else 0.74)
            if probability < minimum:
                return False
        if effective < (5.5 if any(forced_off_color_pips(c, pair, splash) >= 2 for c in splash_cards) else 3.5):
            return False
        if len(splash_cards) == 2 and effective < 4.25:
            return False
        return True

    def _build_splash_for_land_count(
        self,
        base_result: SmartBuildResult,
        pool_spells: list[dict[str, Any]],
        pool_lands: list[dict[str, Any]],
        splash_color: str,
        splash_candidates: list[dict[str, Any]],
    ) -> SmartBuildResult | None:
        pair = base_result.base_pair
        colors = pair + (splash_color,)
        total_lands = base_result.land_count
        spell_count = 40 - total_lands
        base_castable = [card for card in pool_spells if is_primary_spell_castable(card, pair)]
        eligible = base_castable + splash_candidates
        # Deduplicate by physical pool-copy ID because a hybrid/base-castable card
        # should not appear twice through separate candidate paths.
        unique: dict[tuple[str, int], dict[str, Any]] = {_copy_id(card): card for card in eligible}
        eligible = list(unique.values())

        cache: dict[tuple[tuple[str, int], ...], ScoreBreakdown] = {}
        best_cards: list[dict[str, Any]] | None = None
        best_score: ScoreBreakdown | None = None
        base_cards = list(base_result.selected_spells)

        # One-card splashes: try each candidate against every possible cut.
        for incoming in splash_candidates:
            if _copy_id(incoming) in {_copy_id(c) for c in base_cards}:
                continue
            for idx in range(len(base_cards)):
                trial = list(base_cards)
                trial[idx] = incoming
                if _splash_count(trial, pair) > MAX_SPLASH_CARDS:
                    continue
                score = self._score_cached(trial, pool_lands, pair, colors, total_lands, cache)
                if not self._splash_plan_valid(trial, score, pair, splash_color):
                    continue
                if best_score is None or score.deck_score > best_score.deck_score + 1e-7:
                    best_cards, best_score = trial, score

        # Two single-pip splash cards can be worthwhile with strong fixing. Limit
        # cuts to the ten weakest selected cards to keep the search fast.
        single_pip = [c for c in splash_candidates if forced_off_color_pips(c, pair, splash_color) == 1][:4]
        weakest = sorted(range(len(base_cards)), key=lambda i: (adjusted_rating(base_cards[i], pair), -effective_curve_value(base_cards[i]), base_cards[i]["name"]))[:10]
        for first, second in combinations(single_pip, 2):
            if _copy_id(first) == _copy_id(second):
                continue
            for i, j in combinations(weakest, 2):
                trial = list(base_cards)
                trial[i] = first
                trial[j] = second
                if len({_copy_id(c) for c in trial}) != len(trial):
                    continue
                score = self._score_cached(trial, pool_lands, pair, colors, total_lands, cache)
                if not self._splash_plan_valid(trial, score, pair, splash_color):
                    continue
                if best_score is None or score.deck_score > best_score.deck_score + 1e-7:
                    best_cards, best_score = trial, score

        if best_cards is None or best_score is None:
            return None

        best_cards = self._hill_climb(
            best_cards, eligible, pool_lands, pair, colors, splash_color, total_lands, cache, max_rounds=6
        )
        best_score = score_deck(best_cards, pool_lands, pair, colors, total_lands)
        if not self._splash_plan_valid(best_cards, best_score, pair, splash_color):
            return None

        rating_baseline = self._rating_baseline(eligible, spell_count, pair, splash_color)
        return self._result_from_selection(
            pair,
            colors,
            splash_color,
            best_cards,
            best_score,
            pool_lands,
            len(eligible),
            rating_baseline,
            len(cache),
            splash_candidates_considered=len(splash_candidates),
        )

    def build_pair_variants(self, pool: Counter[str], pair: tuple[str, str]) -> list[SmartBuildResult]:
        pool_spells, pool_lands = self._expand_pool(pool)
        eligible = [card for card in pool_spells if is_primary_spell_castable(card, pair)]
        eligible.sort(key=_copy_sort_key)
        if len(eligible) < 22:
            return []

        variants: list[SmartBuildResult] = []
        if len(eligible) >= 23:
            cards17, score17, eval17 = self._full_two_color_17(eligible, pool_lands, pair)
            baseline17 = self._rating_baseline(eligible, 23, pair, None)
            r17 = self._result_from_selection(pair, pair, None, cards17, score17, pool_lands, len(eligible), baseline17, eval17)
            variants.append(r17)

            if len(eligible) >= 24:
                cards16, score16, eval16 = self._resize_two_color(cards17, eligible, pool_lands, pair, 16)
                baseline16 = self._rating_baseline(eligible, 24, pair, None)
                variants.append(self._result_from_selection(pair, pair, None, cards16, score16, pool_lands, len(eligible), baseline16, eval16))

            cards18, score18, eval18 = self._resize_two_color(cards17, eligible, pool_lands, pair, 18)
            baseline18 = self._rating_baseline(eligible, 22, pair, None)
            variants.append(self._result_from_selection(pair, pair, None, cards18, score18, pool_lands, len(eligible), baseline18, eval18))
        else:
            # Exactly 22 castable spells can now form a legitimate 18-land deck.
            selected = list(eligible)
            score = score_deck(selected, pool_lands, pair, pair, 18)
            baseline = Counter(card["name"] for card in selected)
            variants.append(self._result_from_selection(pair, pair, None, selected, score, pool_lands, len(eligible), baseline, 1))

        return variants

    def build_pair(self, pool: Counter[str], pair: tuple[str, str]) -> SmartBuildResult:
        variants = self.build_pair_variants(pool, pair)
        if not variants:
            pool_spells, _ = self._expand_pool(pool)
            eligible = [card for card in pool_spells if is_primary_spell_castable(card, pair)]
            return SmartBuildResult(
                base_pair=pair,
                colors=pair,
                splash_color=None,
                valid=False,
                invalid_reason=f"Only {len(eligible)} castable nonland cards; even an 18-land deck needs 22.",
                selected_spells=[],
                nonbasic_lands=[],
                basic_lands=Counter(),
                score=None,
                eligible_spell_count=len(eligible),
                baseline_selected_names=Counter(),
                search_evaluations=0,
            )

        best_base = max(variants, key=lambda r: (r.deck_score, -abs(r.land_count - 17), r.draftsim_total))
        pool_spells, pool_lands = self._expand_pool(pool)
        splash_results: list[SmartBuildResult] = []
        for splash in COLORS:
            if splash in pair:
                continue
            candidates = self._splash_candidate_list(pool_spells, pair, splash)
            if not candidates:
                continue
            for base_variant in variants:
                result = self._build_splash_for_land_count(base_variant, pool_spells, pool_lands, splash, candidates)
                if result:
                    splash_results.append(result)

        if splash_results:
            best_splash = max(splash_results, key=lambda r: (r.deck_score, -abs(r.land_count - 17), r.draftsim_total))
            if best_splash.deck_score >= best_base.deck_score + SPLASH_MIN_SCORE_GAIN:
                best_splash.two_color_reference_score = best_base.deck_score
                return best_splash
        return best_base

    def _three_color_seed(
        self,
        ranked: list[dict[str, Any]],
        spell_count: int,
        colors: tuple[str, str, str],
    ) -> list[dict[str, Any]]:
        """Create a seed that genuinely uses all three colors, then fill by rank."""
        selected: list[dict[str, Any]] = []
        selected_ids: set[tuple[str, int]] = set()
        rank_index = {_copy_id(card): i for i, card in enumerate(ranked)}

        while True:
            counts = three_color_dependency_counts(selected, colors)
            deficient = {c for c in colors if counts[c] < MIN_THREE_COLOR_CARDS_PER_COLOR}
            if not deficient:
                break
            if len(selected) >= spell_count:
                return []

            candidates: list[tuple[int, int, dict[str, Any]]] = []
            for card in ranked:
                cid = _copy_id(card)
                if cid in selected_ids:
                    continue
                helps = 0
                for color in deficient:
                    without = tuple(c for c in colors if c != color)
                    if not is_primary_spell_castable(card, without):
                        helps += 1
                if helps:
                    candidates.append((-helps, rank_index[cid], card))
            if not candidates:
                return []
            _, _, chosen = min(candidates, key=lambda item: (item[0], item[1], _copy_sort_key(item[2])))
            selected.append(chosen)
            selected_ids.add(_copy_id(chosen))

        for card in ranked:
            if _copy_id(card) in selected_ids:
                continue
            selected.append(card)
            selected_ids.add(_copy_id(card))
            if len(selected) == spell_count:
                break

        if len(selected) != spell_count or not is_genuine_three_color(selected, colors):
            return []
        return selected

    def _make_three_color_seeds(
        self,
        eligible: list[dict[str, Any]],
        spell_count: int,
        colors: tuple[str, str, str],
        modes: tuple[str, ...] = ("power", "curve", "theme"),
    ) -> list[list[dict[str, Any]]]:
        seeds: list[list[dict[str, Any]]] = []
        seen: set[tuple[tuple[str, int], ...]] = set()
        for mode in modes:
            ranked = sorted(eligible, key=lambda card: _seed_sort_key(card, mode, colors))
            cards = self._three_color_seed(ranked, spell_count, colors)
            if cards:
                key = _selection_key(cards)
                if key not in seen:
                    seen.add(key)
                    seeds.append(cards)
        return seeds

    def _three_color_hill_climb(
        self,
        seed: list[dict[str, Any]],
        eligible: list[dict[str, Any]],
        pool_lands: list[dict[str, Any]],
        colors: tuple[str, str, str],
        total_lands: int,
        cache: dict[tuple[Any, ...], ScoreBreakdown],
        max_rounds: int,
        scoring_profile: str = "theme",
    ) -> list[dict[str, Any]]:
        selected = list(seed)
        spell_count = 40 - total_lands
        base_pair = colors[:2]
        for _ in range(max_rounds):
            current = self._score_cached(
                selected, pool_lands, base_pair, colors, total_lands, cache,
                construction_mode="three_color", scoring_profile=scoring_profile,
            )
            best_score = current.deck_score
            best_swap: tuple[int, dict[str, Any]] | None = None
            selected_ids = {_copy_id(card) for card in selected}
            excluded_all = [card for card in eligible if _copy_id(card) not in selected_ids]

            def incoming_value(card: dict[str, Any]) -> float:
                value = adjusted_rating(card, colors)
                value += min(0.30, interaction_units(card) * 0.20)
                if "mana_fixing" in card.get("roles", []):
                    value += 0.22
                if effective_curve_value(card) <= 3:
                    value += 0.08
                if scoring_profile == "theme":
                    if any("payoff" in tag for tag in card.get("synergy_tags", [])):
                        value += 0.08
                else:
                    # Good Stuff search favors independently powerful cards and
                    # interaction rather than named-archetype role density.
                    value += min(0.14, interaction_units(card) * 0.08)
                return value

            priority = sorted(
                excluded_all,
                key=lambda card: (-incoming_value(card), int(card.get("draftsim_rank", 9999)), card["name"]),
            )[:10]
            # Preserve a few color-essential alternatives even when their raw
            # rating is low, so the shortlist cannot trap the search merely by
            # starving one of the three colors.
            priority_ids = {_copy_id(card) for card in priority}
            for color in colors:
                without = tuple(c for c in colors if c != color)
                essential = [c for c in excluded_all if not is_primary_spell_castable(c, without)]
                essential.sort(key=lambda card: (-incoming_value(card), int(card.get("draftsim_rank", 9999)), card["name"]))
                for card in essential[:2]:
                    if _copy_id(card) not in priority_ids:
                        priority.append(card)
                        priority_ids.add(_copy_id(card))
            excluded = priority

            for idx in range(len(selected)):
                for incoming in excluded:
                    trial = list(selected)
                    trial[idx] = incoming
                    if len(trial) != spell_count or not is_genuine_three_color(trial, colors):
                        continue
                    score = self._score_cached(
                        trial, pool_lands, base_pair, colors, total_lands, cache,
                        construction_mode="three_color", scoring_profile=scoring_profile,
                    )
                    if score.deck_score > best_score + 1e-7:
                        best_score = score.deck_score
                        best_swap = (idx, incoming)
                    elif best_swap is not None and abs(score.deck_score - best_score) <= 1e-7:
                        if _copy_sort_key(incoming) < _copy_sort_key(best_swap[1]):
                            best_swap = (idx, incoming)
            if best_swap is None:
                break
            idx, incoming = best_swap
            selected[idx] = incoming
        return selected

    def _three_color_plan_valid(
        self,
        cards: list[dict[str, Any]],
        score: ScoreBreakdown,
        colors: tuple[str, str, str],
    ) -> bool:
        if not is_genuine_three_color(cards, colors):
            return False
        if score.mana_consistency < 80.0:
            return False

        effective = dict(score.effective_sources)
        for color in colors:
            required_cards = []
            without = tuple(c for c in colors if c != color)
            for card in cards:
                if not is_primary_spell_castable(card, without):
                    required_cards.append(card)
            if len(required_cards) < MIN_THREE_COLOR_CARDS_PER_COLOR:
                return False

            earliest = min(effective_curve_value(card) for card in required_cards)
            has_early_double = False
            for card in required_cards:
                if effective_curve_value(card) > 4:
                    continue
                strict_pips = 0
                for symbol in mana_symbols(card.get("mana_cost")):
                    options = colored_options(symbol) & set(colors)
                    if options == {color}:
                        strict_pips += 1
                if strict_pips >= 2:
                    has_early_double = True
                    break

            minimum_sources = 5.0
            if earliest <= 3:
                minimum_sources = 6.5
            if has_early_double:
                minimum_sources = 8.0
            if effective.get(color, 0.0) + 1e-9 < minimum_sources:
                return False

        # Sixteen lands plus three genuine colors is possible, but should be rare
        # and backed by excellent fixing rather than merely a low curve.
        if score.land_count == 16:
            if score.mana_consistency < 90.0:
                return False
            if min(dict(score.effective_sources).get(c, 0.0) for c in colors) < 7.0:
                return False
        return True

    def _primary_pair_for_three_color(
        self,
        score: ScoreBreakdown,
        colors: tuple[str, str, str],
    ) -> tuple[str, str]:
        if len(score.theme_code) == 2 and set(score.theme_code).issubset(set(colors)):
            return (score.theme_code[0], score.theme_code[1])
        demand = dict(score.colored_demand)
        ranked = sorted(colors, key=lambda c: (-demand.get(c, 0.0), COLORS.index(c)))
        return (ranked[0], ranked[1])

    def _resize_three_color(
        self,
        base_cards: list[dict[str, Any]],
        eligible: list[dict[str, Any]],
        pool_lands: list[dict[str, Any]],
        colors: tuple[str, str, str],
        total_lands: int,
        max_rounds: int = 1,
        scoring_profile: str = "theme",
    ) -> tuple[list[dict[str, Any]], ScoreBreakdown, int] | None:
        target = 40 - total_lands
        cache: dict[tuple[tuple[str, int], ...], ScoreBreakdown] = {}
        base_pair = colors[:2]
        selected_ids = {_copy_id(card) for card in base_cards}
        candidates: list[list[dict[str, Any]]] = []

        if target == len(base_cards) + 1:
            for incoming in eligible:
                if _copy_id(incoming) in selected_ids:
                    continue
                trial = list(base_cards) + [incoming]
                if is_genuine_three_color(trial, colors):
                    candidates.append(trial)
        elif target == len(base_cards) - 1:
            for idx in range(len(base_cards)):
                trial = [card for i, card in enumerate(base_cards) if i != idx]
                if is_genuine_three_color(trial, colors):
                    candidates.append(trial)
        else:
            raise ValueError("Three-color resize expects a one-spell change from the 17-land deck.")
        if not candidates:
            return None

        best_cards = candidates[0]
        best_score = self._score_cached(
            best_cards, pool_lands, base_pair, colors, total_lands, cache,
            construction_mode="three_color", scoring_profile=scoring_profile,
        )
        for trial in candidates[1:]:
            score = self._score_cached(
                trial, pool_lands, base_pair, colors, total_lands, cache,
                construction_mode="three_color", scoring_profile=scoring_profile,
            )
            if score.deck_score > best_score.deck_score + 1e-7:
                best_cards, best_score = trial, score

        best_cards = self._three_color_hill_climb(
            best_cards, eligible, pool_lands, colors, total_lands, cache, max_rounds=max_rounds,
            scoring_profile=scoring_profile,
        )
        best_score = score_deck(
            best_cards, pool_lands, base_pair, colors, total_lands,
            construction_mode="three_color", scoring_profile=scoring_profile,
        )
        if not self._three_color_plan_valid(best_cards, best_score, colors):
            return None
        return best_cards, best_score, len(cache)

    def _three_color_rating_baseline(
        self,
        eligible: list[dict[str, Any]],
        spell_count: int,
        colors: tuple[str, str, str],
    ) -> Counter[str]:
        ranked = sorted(eligible, key=_copy_sort_key)
        seed = self._three_color_seed(ranked, spell_count, colors)
        return Counter(card["name"] for card in seed)

    def _three_color_result(
        self,
        colors: tuple[str, str, str],
        selected: list[dict[str, Any]],
        score: ScoreBreakdown,
        pool_lands: list[dict[str, Any]],
        eligible_count: int,
        rating_baseline: Counter[str],
        evaluations: int,
    ) -> SmartBuildResult:
        primary_pair = self._primary_pair_for_three_color(score, colors)
        return self._result_from_selection(
            primary_pair,
            colors,
            None,
            selected,
            score,
            pool_lands,
            eligible_count,
            rating_baseline,
            evaluations,
            build_type="three_color",
        )

    def _screen_three_color(
        self,
        pool: Counter[str],
        colors: tuple[str, str, str],
        scoring_profile: str = "theme",
    ) -> ThreeColorScreen | None:
        """Cheap first pass that also preserves its best candidate for refinement."""
        pool_spells, pool_lands = self._expand_pool(pool)
        eligible = [card for card in pool_spells if is_primary_spell_castable(card, colors)]
        eligible.sort(key=_copy_sort_key)
        if len(eligible) < 22:
            return None
        dependency = three_color_dependency_counts(eligible, colors)
        if any(dependency[color] < MIN_THREE_COLOR_CARDS_PER_COLOR for color in colors):
            return None

        total_lands = 17 if len(eligible) >= 23 else 18
        spell_count = 40 - total_lands
        seed_modes = ("power", "curve", "theme") if scoring_profile == "theme" else ("power", "interaction", "curve", "creatures")
        seeds = self._make_three_color_seeds(
            eligible, spell_count, colors, modes=seed_modes
        )
        if not seeds:
            return None

        base_pair = colors[:2]
        # Phase 6B screens all ten triples under both theme and Good Stuff
        # profiles. Keep screening deliberately cheap: score the deterministic
        # seeds directly and reserve card-by-card hill climbing for finalists.
        shared_cache: dict[tuple[Any, ...], ScoreBreakdown] = {}
        best_cards: list[dict[str, Any]] | None = None
        best_score = -1.0
        for seed in seeds:
            score = self._score_cached(
                seed, pool_lands, base_pair, colors, total_lands, shared_cache,
                construction_mode="three_color", scoring_profile=scoring_profile,
            ).deck_score
            if score > best_score + 1e-7:
                best_cards, best_score = seed, score
            elif best_cards is not None and abs(score - best_score) <= 1e-7:
                if sum(adjusted_rating(c, colors) for c in seed) > sum(adjusted_rating(c, colors) for c in best_cards):
                    best_cards, best_score = seed, score

        if best_cards is None:
            return None
        return ThreeColorScreen(
            colors=colors,
            scoring_profile=scoring_profile,
            selected_spells=best_cards,
            total_lands=total_lands,
            screen_score=best_score,
            eligible_count=len(eligible),
            search_evaluations=len(shared_cache),
        )

    def _refine_three_color_screen(
        self,
        pool: Counter[str],
        screen: ThreeColorScreen,
    ) -> list[SmartBuildResult]:
        colors = screen.colors
        scoring_profile = screen.scoring_profile
        pool_spells, pool_lands = self._expand_pool(pool)
        eligible = [card for card in pool_spells if is_primary_spell_castable(card, colors)]
        eligible.sort(key=_copy_sort_key)
        base_pair = colors[:2]
        total_lands = screen.total_lands

        cache: dict[tuple[Any, ...], ScoreBreakdown] = {}
        cards = self._three_color_hill_climb(
            screen.selected_spells,
            eligible,
            pool_lands,
            colors,
            total_lands,
            cache,
            max_rounds=1, scoring_profile=scoring_profile,
        )
        score = score_deck(
            cards, pool_lands, base_pair, colors, total_lands,
            construction_mode="three_color", scoring_profile=scoring_profile,
        )
        variants: list[SmartBuildResult] = []
        if self._three_color_plan_valid(cards, score, colors):
            baseline = self._three_color_rating_baseline(eligible, 40 - total_lands, colors)
            variants.append(
                self._three_color_result(
                    colors, cards, score, pool_lands, len(eligible), baseline,
                    screen.search_evaluations + len(cache),
                )
            )

        # When the screen starts at 17, also test 16/18 around the refined spell
        # core. These are one-spell changes, so one additional swap round is enough
        # for the land-count comparison without rebuilding the triple from scratch.
        if total_lands == 17:
            refined_cards = cards
            # Only consider shaving to 16 when the 17-land version already has
            # a valid three-color mana base. If 17 fails, 16 cannot be the safer
            # fix for that problem.
            if variants and len(eligible) >= 24:
                resized16 = self._resize_three_color(
                    refined_cards, eligible, pool_lands, colors, 16, max_rounds=1,
                    scoring_profile=scoring_profile,
                )
                if resized16 is not None:
                    cards16, score16, eval16 = resized16
                    baseline16 = self._three_color_rating_baseline(eligible, 24, colors)
                    variants.append(
                        self._three_color_result(
                            colors, cards16, score16, pool_lands, len(eligible), baseline16, eval16
                        )
                    )
            # Always give 18 lands a chance. A 17-land candidate can fail source
            # thresholds while the same core becomes a legitimate three-color
            # deck after cutting one spell for the extra land.
            resized18 = self._resize_three_color(
                refined_cards, eligible, pool_lands, colors, 18, max_rounds=1,
                scoring_profile=scoring_profile,
            )
            if resized18 is not None:
                cards18, score18, eval18 = resized18
                baseline18 = self._three_color_rating_baseline(eligible, 22, colors)
                variants.append(
                    self._three_color_result(
                        colors, cards18, score18, pool_lands, len(eligible), baseline18, eval18
                    )
                )
        return variants

    def build_three_color_variants(
        self,
        pool: Counter[str],
        colors: tuple[str, str, str],
        scoring_profile: str = "theme",
    ) -> list[SmartBuildResult]:
        screen = self._screen_three_color(pool, colors, scoring_profile=scoring_profile)
        if screen is None:
            return []
        return self._refine_three_color_screen(pool, screen)

    def build_three_color(
        self,
        pool: Counter[str],
        colors: tuple[str, str, str],
    ) -> SmartBuildResult | None:
        variants = []
        for scoring_profile in ("theme", "good_stuff"):
            variants.extend(self.build_three_color_variants(pool, colors, scoring_profile=scoring_profile))
        if not variants:
            return None
        return max(variants, key=lambda r: (r.deck_score, -abs(r.land_count - 17), r.draftsim_total))

    def build_all(self, pool: Counter[str]) -> list[SmartBuildResult]:
        pair_results = [self.build_pair(pool, pair) for pair in COLOR_PAIRS]
        valid_simpler = [result for result in pair_results if result.valid]

        # Screen all ten triples cheaply, then spend the deeper card-swap search
        # only on combinations already close enough to a contained simpler shell
        # that optimization could realistically make them the better deck.
        screened: list[tuple[float, float, float, ThreeColorScreen, float | None]] = []
        for colors in COLOR_TRIPLES:
            contained = [r for r in valid_simpler if set(r.colors).issubset(set(colors))]
            reference_score = max((r.deck_score for r in contained), default=None)
            for scoring_profile in ("theme", "good_stuff"):
                screen = self._screen_three_color(pool, colors, scoring_profile=scoring_profile)
                if screen is None:
                    continue
                screen_score = screen.screen_score
                if reference_score is None or screen_score >= reference_score - THREE_COLOR_SCREEN_MARGIN:
                    advantage = screen_score - (reference_score if reference_score is not None else 0.0)
                    depth_bonus = min(0.65, max(0, screen.eligible_count - 23) * 0.03)
                    # Good Stuff gets no arbitrary priority bonus: it must screen
                    # well on its own merits against the named-theme path.
                    search_priority = screen_score + depth_bonus
                    screened.append((search_priority, screen_score, advantage, screen, reference_score))
        screened.sort(reverse=True, key=lambda item: (item[0], item[1], item[2], item[3].colors))
        screened = screened[:THREE_COLOR_MAX_FULL_SEARCHES]

        three_color_results: list[SmartBuildResult] = []
        for _, _, _, screen, reference_score in screened:
            variants = self._refine_three_color_screen(pool, screen)
            if not variants:
                continue
            result = max(variants, key=lambda r: (r.deck_score, -abs(r.land_count - 17), r.draftsim_total))
            if reference_score is not None:
                if result.deck_score < reference_score + THREE_COLOR_MIN_SCORE_GAIN:
                    continue
                result.two_color_reference_score = reference_score
            three_color_results.append(result)

        # Theme and Good Stuff searches can discover the same color triple. Keep
        # only the stronger final interpretation for each triple.
        best_by_triple: dict[str, SmartBuildResult] = {}
        for result in three_color_results:
            current = best_by_triple.get(result.color_code)
            if current is None or (result.deck_score, result.draftsim_total) > (current.deck_score, current.draftsim_total):
                best_by_triple[result.color_code] = result
        three_color_results = list(best_by_triple.values())

        results = pair_results + three_color_results
        results.sort(
            key=lambda result: (
                not result.valid,
                -result.deck_score if result.valid else 0,
                result.color_code if result.valid else result.pair_code,
            )
        )

        # Deduplicate exact final 40-card configurations that can sometimes be
        # discovered from different starting shells.
        deduped: list[SmartBuildResult] = []
        seen: set[tuple[Any, ...]] = set()
        for result in results:
            if not result.valid:
                deduped.append(result)
                continue
            spell_sig = tuple(sorted(Counter(c["name"] for c in result.selected_spells).items()))
            land_sig = tuple(sorted(Counter(c["name"] for c in result.nonbasic_lands).items())) + tuple(sorted(result.basic_lands.items()))
            key = (spell_sig, land_sig)
            if key not in seen:
                seen.add(key)
                deduped.append(result)
        return deduped

    def top_builds(self, pool: Counter[str], count: int = 3) -> list[SmartBuildResult]:
        return [result for result in self.build_all(pool) if result.valid][:count]
