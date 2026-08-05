from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from itertools import combinations
from typing import Any

from .card_database import CardDatabase
from .mana import BASIC_NAMES, is_primary_spell_castable, make_land_plan


COLOR_ORDER = ("W", "U", "B", "R", "G")
COLOR_NAMES = {
    "W": "White",
    "U": "Blue",
    "B": "Black",
    "R": "Red",
    "G": "Green",
}

# Explicit order keeps familiar pair presentation rather than itertools ordering.
COLOR_PAIRS: tuple[tuple[str, str], ...] = (
    ("W", "U"),
    ("W", "B"),
    ("W", "R"),
    ("W", "G"),
    ("U", "B"),
    ("U", "R"),
    ("U", "G"),
    ("B", "R"),
    ("B", "G"),
    ("R", "G"),
)


@dataclass
class BuildResult:
    pair: tuple[str, str]
    valid: bool
    invalid_reason: str | None
    selected_spells: list[dict[str, Any]]
    nonbasic_lands: list[dict[str, Any]]
    basic_lands: Counter[str]
    draftsim_total: float
    draftsim_average: float
    baseline_power_100: float
    eligible_spell_count: int
    creature_count: int
    removal_count: int
    curve: Counter[str]
    colored_demand: Counter[str]

    @property
    def pair_code(self) -> str:
        return "".join(self.pair)

    @property
    def pair_name(self) -> str:
        return f"{COLOR_NAMES[self.pair[0]]}/{COLOR_NAMES[self.pair[1]]}"

    @property
    def land_count(self) -> int:
        return len(self.nonbasic_lands) + sum(self.basic_lands.values())

    def to_dict(self) -> dict[str, Any]:
        return {
            "pair": list(self.pair),
            "pair_code": self.pair_code,
            "pair_name": self.pair_name,
            "valid": self.valid,
            "invalid_reason": self.invalid_reason,
            "draftsim_total": self.draftsim_total,
            "draftsim_average": self.draftsim_average,
            "baseline_power_100": self.baseline_power_100,
            "eligible_spell_count": self.eligible_spell_count,
            "creature_count": self.creature_count,
            "removal_count": self.removal_count,
            "curve": dict(self.curve),
            "colored_demand": dict(self.colored_demand),
            "spells": [
                {
                    "name": card["name"],
                    "mana_value": card.get("mana_value"),
                    "draftsim_rating": card.get("draftsim_rating"),
                    "draftsim_rank": card.get("draftsim_rank"),
                }
                for card in self.selected_spells
            ],
            "lands": {
                "nonbasic": [card["name"] for card in self.nonbasic_lands],
                "basic": dict(self.basic_lands),
            },
        }


def _copy_sort_key(card: dict[str, Any]) -> tuple[Any, ...]:
    rating = card.get("draftsim_rating")
    if rating is None:
        rating = -99.0
    return (-float(rating), int(card.get("draftsim_rank", 9999)), card["name"])


def _effective_curve_value(card: dict[str, Any]) -> int:
    """Main-card mana value, used only as a baseline diagnostic.

    The Adventure spell is optional functionality and is not the card's normal
    mana value, so it must not move the card into a cheaper curve bucket. This
    does NOT influence Phase 2 card selection or pair ranking.
    """
    mv = card.get("mana_value")
    if isinstance(mv, (int, float)):
        return int(mv)
    for face in card.get("faces", []):
        if "Adventure" in (face.get("type_line") or ""):
            continue
        face_mv = face.get("mana_value")
        if isinstance(face_mv, (int, float)):
            return int(face_mv)
    return 0


def _curve_bucket(card: dict[str, Any]) -> str:
    mv = _effective_curve_value(card)
    if mv >= 6:
        return "6+"
    return str(max(0, mv))


def _has_role(card: dict[str, Any], exact: str, contains: str | None = None) -> bool:
    roles = card.get("roles", [])
    if exact in roles:
        return True
    if contains:
        return any(contains in role for role in roles)
    return False


class BaselineBuilder:
    """Draftsim-style Phase 2 baseline.

    Rank every two-color shell ONLY by the Draftsim ratings of the strongest 23
    castable nonland cards. Strategic annotations are diagnostics only in this
    phase; they do not alter selection or ranking.
    """

    def __init__(self, database: CardDatabase):
        self.database = database

    def _expand_pool(self, pool: Counter[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        spells: list[dict[str, Any]] = []
        lands: list[dict[str, Any]] = []
        for name, quantity in pool.items():
            card = self.database.by_name[name]
            target = lands if "Land" in card.get("types", []) else spells
            for copy_index in range(quantity):
                # A shallow copy lets reporting distinguish copies if needed while
                # keeping the authoritative database record unchanged.
                item = dict(card)
                item["_pool_copy_index"] = copy_index + 1
                target.append(item)
        return spells, lands

    def build_pair(self, pool: Counter[str], pair: tuple[str, str]) -> BuildResult:
        pool_spells, pool_lands = self._expand_pool(pool)
        eligible = [card for card in pool_spells if is_primary_spell_castable(card, pair)]
        eligible.sort(key=_copy_sort_key)

        if len(eligible) < 23:
            return BuildResult(
                pair=pair,
                valid=False,
                invalid_reason=f"Only {len(eligible)} castable nonland cards; 23 are required.",
                selected_spells=[],
                nonbasic_lands=[],
                basic_lands=Counter(),
                draftsim_total=0.0,
                draftsim_average=0.0,
                baseline_power_100=0.0,
                eligible_spell_count=len(eligible),
                creature_count=0,
                removal_count=0,
                curve=Counter(),
                colored_demand=Counter(),
            )

        selected = eligible[:23]
        total = round(sum(float(card["draftsim_rating"]) for card in selected), 4)
        average = total / 23
        power_100 = max(0.0, min(100.0, average / 5.0 * 100.0))

        nonbasics, basics_by_color, demand = make_land_plan(selected, pool_lands, pair, 17)
        basic_names: Counter[str] = Counter()
        for color, count in basics_by_color.items():
            if count:
                basic_names[BASIC_NAMES[color]] += count

        curve: Counter[str] = Counter(_curve_bucket(card) for card in selected)
        creature_count = sum(1 for card in selected if "Creature" in card.get("types", []) or any("Creature" in f.get("types", []) for f in card.get("faces", [])))
        removal_count = sum(
            1
            for card in selected
            if any("removal" in role or role in {"counterspell", "sweeper"} for role in card.get("roles", []))
        )

        return BuildResult(
            pair=pair,
            valid=True,
            invalid_reason=None,
            selected_spells=selected,
            nonbasic_lands=nonbasics,
            basic_lands=basic_names,
            draftsim_total=total,
            draftsim_average=average,
            baseline_power_100=power_100,
            eligible_spell_count=len(eligible),
            creature_count=creature_count,
            removal_count=removal_count,
            curve=curve,
            colored_demand=demand,
        )

    def build_all(self, pool: Counter[str]) -> list[BuildResult]:
        results = [self.build_pair(pool, pair) for pair in COLOR_PAIRS]
        results.sort(
            key=lambda build: (
                not build.valid,
                -build.draftsim_total if build.valid else 0,
                build.pair_code,
            )
        )
        return results

    def top_builds(self, pool: Counter[str], count: int = 3) -> list[BuildResult]:
        valid = [result for result in self.build_all(pool) if result.valid]
        return valid[:count]
