from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable

from .mana import (
    BASIC_NAMES,
    COLORS,
    color_requirement_assignments,
    colored_options,
    forced_off_color_pips,
    is_primary_spell_castable,
    land_is_on_colors,
    mana_symbols,
)


WEIGHTS = {
    "card_quality": 0.45,
    "synergy": 0.10,
    "curve": 0.15,
    "removal": 0.10,
    "creatures": 0.10,
    "mana_consistency": 0.10,
}

# Genuine three-color pools are also evaluated with an archetype-neutral
# "Good Stuff" profile. It intentionally shifts most of the synergy budget
# toward raw card quality and interaction rather than rewarding a named set
# archetype that happens to be present in the three colors.
GOOD_STUFF_WEIGHTS = {
    "card_quality": 0.45,
    "synergy": 0.05,
    "curve": 0.15,
    "removal": 0.15,
    "creatures": 0.10,
    "mana_consistency": 0.10,
}

PAIR_ARCHETYPE = {
    "WU": "Humans / Draw Two / Recruit",
    "WB": "Open Sealed shell",
    "WR": "Dwarves / Storied / Equipment",
    "WG": "Open Sealed shell",
    "UB": "Open Sealed shell",
    "UR": "Open Sealed shell",
    "UG": "Elves / Landfall",
    "BR": "Goblins / Amass / Sacrifice",
    "BG": "Wolves / Ferocious",
    "RG": "Open Sealed shell",
}
OFFICIAL_THEME_CODES = {"WU", "WR", "UG", "BR", "BG"}


@dataclass(frozen=True)
class ScoreBreakdown:
    card_quality: float
    synergy: float
    curve: float
    removal: float
    creatures: float
    mana_consistency: float
    deck_score: float
    notes: tuple[str, ...]
    theme_code: str
    evaluation_profile: str
    land_count: int
    land_nonbasics: tuple[str, ...]
    basic_lands: tuple[tuple[str, int], ...]
    colored_demand: tuple[tuple[str, float], ...]
    land_sources: tuple[tuple[str, float], ...]
    effective_sources: tuple[tuple[str, float], ...]
    ideal_land_count: float
    splash_reliability: tuple[tuple[str, float], ...]

    def component_dict(self) -> dict[str, float]:
        return {
            "card_quality": self.card_quality,
            "synergy": self.synergy,
            "curve": self.curve,
            "removal": self.removal,
            "creatures": self.creatures,
            "mana_consistency": self.mana_consistency,
        }


@dataclass(frozen=True)
class LandPlan:
    nonbasics: tuple[dict[str, Any], ...]
    basics: tuple[tuple[str, int], ...]
    demand: tuple[tuple[str, float], ...]
    land_sources: tuple[tuple[str, float], ...]
    effective_sources: tuple[tuple[str, float], ...]
    mana_score: float
    ideal_land_count: float
    splash_reliability: tuple[tuple[str, float], ...]
    notes: tuple[str, ...]


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def primary_mana_value(card: dict[str, Any]) -> int:
    """Return the mana value of the card's main/primary characteristics.

    Adventure is an optional way to cast the card, not the card's normal mana
    value.  The root JSON fields already describe the main card.  The face
    fallback exists only for defensive compatibility with incomplete records
    and deliberately ignores the Adventure face.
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


def effective_curve_value(card: dict[str, Any]) -> int:
    """Mana value used for deck curve, land count, and card ordering.

    For an Adventure card this is the main card's mana value.  The Adventure
    spell remains modeled separately as optional functionality in the mana
    consistency calculation.
    """
    return primary_mana_value(card)


def is_creature(card: dict[str, Any]) -> bool:
    if "Creature" in card.get("types", []):
        return True
    return any("Creature" in face.get("types", []) for face in card.get("faces", []))


def has_any_role(card: dict[str, Any], roles: set[str]) -> bool:
    return bool(set(card.get("roles", [])) & roles)


def adventure_half_accessible(card: dict[str, Any], colors: Iterable[str]) -> bool:
    allowed = set(colors)
    adventure_faces = [face for face in card.get("faces", []) if "Adventure" in (face.get("type_line") or "")]
    if not adventure_faces:
        return True
    for face in adventure_faces:
        for symbol in mana_symbols(face.get("mana_cost")):
            options = colored_options(symbol)
            if options and not (options & allowed):
                return False
    return True


def adjusted_rating(card: dict[str, Any], colors: Iterable[str]) -> float:
    rating = float(card.get("draftsim_rating") or 0.0)
    if card.get("layout") == "adventure" and not adventure_half_accessible(card, colors):
        rating -= 0.30
    return max(0.0, rating)


def card_quality_score(cards: list[dict[str, Any]], colors: Iterable[str]) -> float:
    if not cards:
        return 0.0
    avg = sum(adjusted_rating(card, colors) for card in cards) / len(cards)
    return clamp(avg / 5.0 * 100.0)


# payoff tag, support tags, support density for full value, points per payoff
PAIR_RELATIONSHIPS: dict[str, tuple[tuple[str, tuple[str, ...], int, float], ...]] = {
    "WU": (
        ("wu_draw_two_payoff", ("wu_draw_two_enabler",), 5, 5.0),
        ("wu_human_payoff", ("wu_human",), 5, 4.0),
    ),
    "BR": (
        ("br_goblin_army_payoff", ("br_goblin", "br_amass_enabler"), 5, 5.0),
        ("br_sacrifice_enabler", ("br_sacrifice_fodder", "br_amass_enabler"), 4, 2.5),
        ("sacrifice_payoff", ("br_sacrifice_fodder", "br_amass_enabler"), 4, 4.0),
    ),
    "BG": (
        ("bg_ferocious_payoff", ("bg_ferocious_enabler",), 4, 5.5),
        ("bg_wild_creature_payoff", ("bg_wild_creature",), 4, 4.0),
    ),
    "WR": (
        ("rw_storied_payoff", ("rw_storied_enabler",), 7, 5.0),
        ("rw_dwarf_payoff", ("rw_dwarf",), 5, 4.5),
        ("rw_equipment_payoff", ("rw_equipment_enabler",), 3, 4.0),
    ),
    "UG": (
        ("ug_landfall_payoff", ("ug_landfall_enabler",), 3, 5.0),
        ("ug_elf_payoff", ("ug_elf",), 5, 4.5),
    ),
}

GENERIC_RELATIONSHIPS: tuple[tuple[str, tuple[str, ...], int, float], ...] = (
    ("treasure_payoff", ("treasure_generator",), 2, 3.0),
    ("graveyard_payoff", ("graveyard_enabler",), 3, 3.0),
    ("token_payoff", ("token_generator",), 3, 3.0),
    ("dragon_payoff", ("dragon",), 2, 3.5),
    ("halfling_payoff", ("halfling",), 4, 3.0),
    ("wizard_payoff", ("wizard",), 3, 3.0),
)


def _tag_counts(cards: Iterable[dict[str, Any]]) -> Counter[str]:
    return Counter(tag for card in cards for tag in card.get("synergy_tags", []))


def _relationship_bonus(
    tags: Counter[str],
    relationships: Iterable[tuple[str, tuple[str, ...], int, float]],
) -> tuple[float, list[tuple[float, str]]]:
    raw_bonus = 0.0
    notes: list[tuple[float, str]] = []
    for payoff, support_tags, needed, weight in relationships:
        payoff_count = tags[payoff]
        if not payoff_count:
            continue
        support = sum(tags[tag] for tag in support_tags)
        if payoff in support_tags:
            support = max(0, support - payoff_count)
        support_factor = min(1.0, support / max(1, needed))
        payoff_factor = sum(1.0 / (1.0 + 0.28 * i) for i in range(payoff_count))
        points = payoff_factor * weight * support_factor
        raw_bonus += points
        if points >= 1.8:
            notes.append((points, f"{payoff_count} {payoff.replace('_', ' ')} supported by {support} enabler(s)"))
    return raw_bonus, notes


def synergy_score(
    cards: list[dict[str, Any]],
    colors: Iterable[str],
    archetype_neutral: bool = False,
) -> tuple[float, list[str], str]:
    """Score coherent synergies without letting three colors double-dip.

    The normal profile rewards the strongest named Hobbit Limited archetype
    contained in the deck. The archetype-neutral profile is used only for the
    three-color Good Stuff evaluator: it keeps generic card-to-card synergies
    but deliberately ignores WU/WR/UG/BR/BG theme bonuses.
    """
    colors_set = set(colors)
    tags = _tag_counts(cards)
    generic_raw, generic_notes = _relationship_bonus(tags, GENERIC_RELATIONSHIPS)

    if archetype_neutral:
        score = 48.0 + 32.0 * (1.0 - math.exp(-generic_raw / 18.0))
        score = clamp(score, 42.0, 80.0)
        generic_notes.sort(reverse=True)
        return score, [text for _, text in generic_notes[:3]], "GS"

    candidate_codes = [code for code in OFFICIAL_THEME_CODES if set(code).issubset(colors_set)]
    best_code = "".join(colors) if len(tuple(colors)) == 2 else ""
    best_pair_raw = 0.0
    best_pair_notes: list[tuple[float, str]] = []

    for code in candidate_codes:
        pair_raw, pair_notes = _relationship_bonus(tags, PAIR_RELATIONSHIPS[code])
        prefix = code.lower() + "_"
        themed_cards = sum(
            1 for card in cards if any(tag.startswith(prefix) for tag in card.get("synergy_tags", []))
        )
        if themed_cards >= 7:
            cohesion = min(6.0, (themed_cards - 6) * 0.55)
            pair_raw += cohesion
            pair_notes.append((cohesion, f"{themed_cards} cards participate in the {code} set theme"))
        if pair_raw > best_pair_raw + 1e-9:
            best_pair_raw, best_pair_notes, best_code = pair_raw, pair_notes, code

    raw_bonus = generic_raw + best_pair_raw
    score = 45.0 + 50.0 * (1.0 - math.exp(-raw_bonus / 24.0))
    score = clamp(score, 35.0, 95.0)
    notes = generic_notes + best_pair_notes
    notes.sort(reverse=True)
    return score, [text for _, text in notes[:3]], best_code


def curve_score(cards: list[dict[str, Any]]) -> tuple[float, list[str]]:
    mvs = [effective_curve_value(card) for card in cards]
    n = len(cards) or 23
    scale = n / 23.0
    early2 = sum(1 for mv in mvs if mv <= 2)
    early3 = sum(1 for mv in mvs if mv <= 3)
    five_plus = sum(1 for mv in mvs if mv >= 5)
    six_plus = sum(1 for mv in mvs if mv >= 6)
    ramp = sum(1 for card in cards if "ramp" in card.get("roles", []))
    cheap_interaction = sum(
        1
        for card in cards
        if effective_curve_value(card) <= 3
        and has_any_role(card, {"removal", "conditional_removal", "counterspell", "tempo", "combat_trick"})
    )

    penalty = 0.0
    reasons: list[tuple[float, str]] = []
    min_early2 = 4.0 * scale
    max_early2 = 10.0 * scale
    min_early3 = 9.0 * scale

    if early2 < min_early2:
        p = (min_early2 - early2) * 8.0
        penalty += p
        reasons.append((p, f"only {early2} plays at mana value 2 or less"))
    elif early2 > max_early2:
        p = (early2 - max_early2) * 2.0
        penalty += p
        reasons.append((p, f"very low-heavy curve ({early2} plays at MV 2 or less)"))

    if early3 < min_early3:
        p = (min_early3 - early3) * 4.5
        penalty += p
        reasons.append((p, f"only {early3} plays by mana value 3"))

    allowed_six = 2.0 * scale + 0.35 * ramp + 0.06 * cheap_interaction
    if six_plus > allowed_six:
        p = (six_plus - allowed_six) * 6.5
        penalty += p
        reasons.append((p, f"{six_plus} cards at MV 6+ with {ramp} ramp card(s)"))

    allowed_five = 4.5 * scale + 0.40 * ramp + 0.08 * cheap_interaction
    if five_plus > allowed_five:
        p = (five_plus - allowed_five) * 4.5
        penalty += p
        reasons.append((p, f"{five_plus} cards at MV 5+ create significant top-end load"))

    top_end_load = sum(max(0, mv - 4) for mv in mvs)
    load_allowance = 6.0 * scale + 0.75 * ramp + 0.15 * cheap_interaction
    if top_end_load > load_allowance:
        p = (top_end_load - load_allowance) * 2.0
        penalty += p
        reasons.append((p, f"top-end load {top_end_load:.0f} exceeds support from ramp/interaction"))

    avg_mv = sum(mvs) / n if n else 0.0
    comfortable_ceiling = 3.50 + min(0.32, ramp * 0.05) + min(0.10, cheap_interaction * 0.012)
    if avg_mv > comfortable_ceiling:
        p = (avg_mv - comfortable_ceiling) * 16.0
        penalty += p
        reasons.append((p, f"average main-card MV {avg_mv:.2f} is high for available setup"))

    bonus = 0.0
    if 5 * scale <= early2 <= 8.5 * scale:
        bonus += 1.5
    if 11 * scale <= early3 <= 15.5 * scale:
        bonus += 1.0
    if 2 * scale <= five_plus <= 5.2 * scale:
        bonus += 1.0
    score = clamp(92.0 + bonus - penalty, 0.0, 96.0)
    reasons.sort(reverse=True)
    notes = [text for _, text in reasons[:2]]
    if not notes:
        notes.append(f"balanced Sealed curve: {early2} plays by MV2, {early3} by MV3, {five_plus} at MV5+")
    return score, notes


def interaction_units(card: dict[str, Any]) -> float:
    roles = set(card.get("roles", []))
    if "removal" in roles:
        value = 1.0
    elif "conditional_removal" in roles:
        value = 0.65
    elif "counterspell" in roles:
        value = 0.60
    elif "tempo" in roles:
        value = 0.45
    elif "artifact_enchantment_removal" in roles:
        value = 0.35
    else:
        value = 0.0
    if "sweeper" in roles:
        value += 0.35
    return value


def removal_score(cards: list[dict[str, Any]]) -> tuple[float, list[str], float]:
    units = sum(interaction_units(card) for card in cards)
    scale = len(cards) / 23.0 if cards else 1.0
    normalized = units / max(0.9, scale)
    anchors = [
        (0.0, 25.0), (1.0, 43.0), (2.0, 59.0), (3.0, 71.0),
        (4.0, 81.0), (5.0, 88.0), (6.0, 93.0), (7.0, 96.0),
        (8.0, 97.5), (9.0, 98.0),
    ]
    if normalized >= 9:
        score = 98.0
    else:
        lo = int(math.floor(normalized))
        hi = min(9, lo + 1)
        lo_score = anchors[lo][1]
        hi_score = anchors[hi][1]
        score = lo_score + (normalized - lo) * (hi_score - lo_score)
    premium = sum(1 for card in cards if "removal" in card.get("roles", []))
    conditional = sum(1 for card in cards if "conditional_removal" in card.get("roles", []))
    return clamp(score), [f"{units:.1f} interaction units ({premium} full removal, {conditional} conditional)"], units


def creature_score(cards: list[dict[str, Any]]) -> tuple[float, list[str], int]:
    creatures = [card for card in cards if is_creature(card)]
    count = len(creatures)
    n = len(cards) or 23
    normalization = 23.0 / n
    token_noncreatures = sum(1 for card in cards if not is_creature(card) and "token_generator" in card.get("roles", []))
    effective_count = (count + 0.35 * min(token_noncreatures, 4)) * normalization
    early_creatures = sum(1 for card in creatures if effective_curve_value(card) <= 3)
    normalized_early = early_creatures * normalization
    evasive = sum(1 for card in creatures if "evasive_threat" in card.get("roles", []))
    defensive = sum(1 for card in creatures if "defensive_body" in card.get("roles", []))

    if effective_count < 10:
        score = 30.0 + max(0.0, effective_count - 7.0) * 8.0
    elif effective_count < 13:
        score = 54.0 + (effective_count - 10.0) * (19.0 / 3.0)
    elif effective_count < 15:
        score = 73.0 + (effective_count - 13.0) * 7.0
    elif effective_count < 17:
        score = 87.0 + (effective_count - 15.0) * 2.5
    elif effective_count <= 18.5:
        score = 92.0
    elif effective_count <= 20:
        score = 92.0 - (effective_count - 18.5) * 4.0
    else:
        score = 86.0 - (effective_count - 20.0) * 6.0

    reasons: list[tuple[float, str]] = []
    if normalized_early < 6:
        p = (6 - normalized_early) * 3.5
        score -= p
        reasons.append((p, f"only {early_creatures} creatures deploy by MV3"))
    elif normalized_early >= 8:
        score += min(2.0, (normalized_early - 7) * 0.75)

    role_count = evasive + defensive
    if role_count < 3:
        p = (3 - role_count) * 1.8
        score -= p
        reasons.append((p, "few evasive/defensive creature roles"))
    elif role_count >= 5:
        score += min(1.5, (role_count - 4) * 0.5)

    score = clamp(score, 0.0, 96.0)
    reasons.sort(reverse=True)
    notes = [text for _, text in reasons[:2]] or [f"{count} creatures, {early_creatures} by MV3"]
    return score, notes, count


def _colored_demand(cards: list[dict[str, Any]], colors: tuple[str, ...]) -> Counter[str]:
    demand: Counter[str] = Counter({color: 0.0 for color in colors})
    allowed = set(colors)
    for card in cards:
        for symbol in mana_symbols(card.get("mana_cost")):
            options = colored_options(symbol) & allowed
            if options:
                share = 1.0 / len(options)
                for color in options:
                    demand[color] += share
        if adventure_half_accessible(card, colors):
            for face in card.get("faces", []):
                if "Adventure" not in (face.get("type_line") or ""):
                    continue
                for symbol in mana_symbols(face.get("mana_cost")):
                    options = colored_options(symbol) & allowed
                    if options:
                        share = 0.35 / len(options)
                        for color in options:
                            demand[color] += share
    return demand


def _early_color_pressure(cards: list[dict[str, Any]], colors: tuple[str, ...]) -> tuple[Counter[str], Counter[str]]:
    early: Counter[str] = Counter({color: 0 for color in colors})
    double: Counter[str] = Counter({color: 0 for color in colors})
    allowed = set(colors)
    for card in cards:
        if primary_mana_value(card) > 3:
            continue
        counts: Counter[str] = Counter()
        for symbol in mana_symbols(card.get("mana_cost")):
            options = colored_options(symbol) & allowed
            if len(options) == 1:
                counts[next(iter(options))] += 1
        for color, qty in counts.items():
            if qty:
                early[color] += 1
            if qty >= 2:
                double[color] += 1
    return early, double


def _eligible_nonbasics(pool_lands: list[dict[str, Any]], colors: tuple[str, ...]) -> list[dict[str, Any]]:
    allowed = set(colors)
    output = [card for card in pool_lands if land_is_on_colors(card, colors)]

    def value(card: dict[str, Any]) -> tuple[float, float, str]:
        produced = set(card.get("produced_mana", [])) & allowed
        if len(produced) >= 2:
            strategic = 4.2
        elif card.get("name") in {"Elven Passage", "Hobbit Hole"}:
            strategic = 4.0
        elif len(produced) == 1:
            strategic = 3.0
        else:
            strategic = 1.0
        return (-strategic, -float(card.get("draftsim_rating") or 0.0), card["name"])

    output.sort(key=value)
    # A large pile of tapped/fetch lands can hurt tempo. The score also penalizes
    # this, but limiting to the six most useful finite nonbasics keeps the plan
    # realistic and avoids replacing nearly every basic in unusual test pools.
    return output[:6]


def _source_contribution(card: dict[str, Any], colors: tuple[str, ...]) -> Counter[str]:
    sources: Counter[str] = Counter({color: 0.0 for color in colors})
    produced = set(card.get("produced_mana", []))
    for color in colors:
        if color in produced:
            sources[color] += 1.0
    if card.get("name") in {"Elven Passage", "Hobbit Hole"}:
        for color in colors:
            sources[color] += 1.0
    return sources


def _fixer_profile(
    card: dict[str, Any],
    base_pair: tuple[str, str],
    colors: tuple[str, ...],
    construction_mode: str = "two_color",
) -> tuple[float, int, set[str]] | None:
    """Approximate a selected nonland fixer's reliability and first useful turn.

    Splash decks only count fixers that can already be cast from the two base
    colors, preventing circular logic. Genuine three-color decks may use a
    fixer from any of their three colors, but the fixer does not count toward a
    color that its own mana cost strictly requires.
    """
    if "mana_fixing" not in card.get("roles", []):
        return None
    if construction_mode == "three_color":
        if not is_primary_spell_castable(card, colors):
            return None
    elif not is_primary_spell_castable(card, base_pair):
        return None

    name = card["name"]
    mv = max(1, primary_mana_value(card))
    overrides: dict[str, tuple[float, int]] = {
        "Giant's Boulder": (0.85, 2),
        "Troop of Ponies": (0.65, 4),
        "Old Thrush": (0.35, 3),
        "Thrór's Map": (0.55, 3),
        "Long-Bodied Grey Dog": (0.55, 4),
        "Dori, Bearer of Friends": (0.55, 4),
        "The Misty Mountains Cold": (0.60, 4),
        "The Sackville-Bagginses": (0.40, 3),
        "Gleaming Splendor": (0.25, 4),
        "Bejeweled Warg": (0.20, 3),
        "Orcrist, Goblin-cleaver": (0.20, 5),
        "Smaug the Magnificent": (0.20, 5),
        "Smaug, Wicked Worm": (0.15, 6),
        "Down in the Valley": (0.45, 4),
    }
    if name in overrides:
        weight, turn = overrides[name]
    elif "land_search" in card.get("roles", []):
        weight, turn = 0.45, min(7, mv + 1)
    elif "treasure_generator" in card.get("roles", []):
        weight, turn = 0.35, min(7, mv + 1)
    else:
        weight, turn = 0.30, min(7, mv + 1)

    # HOB's mana-fixing tags are for any-color Treasure/basic-search effects.
    target_colors = set(colors)
    if construction_mode == "three_color":
        # A green Wood Elves can help find the other colors after green is
        # available, but it should not be credited as a source that helps cast
        # itself. Colorless fixers such as Giant's Boulder can help all colors.
        required_to_cast: set[str] = set()
        for symbol in mana_symbols(card.get("mana_cost")):
            options = colored_options(symbol) & set(colors)
            if len(options) == 1:
                required_to_cast.update(options)
        target_colors -= required_to_cast
        if not target_colors:
            return None
    return weight, turn, target_colors


def _nonland_fixers(
    cards: list[dict[str, Any]],
    base_pair: tuple[str, str],
    colors: tuple[str, ...],
    construction_mode: str = "two_color",
) -> list[tuple[str, float, int, set[str]]]:
    output: list[tuple[str, float, int, set[str]]] = []
    for card in cards:
        profile = _fixer_profile(card, base_pair, colors, construction_mode)
        if profile:
            weight, turn, targets = profile
            output.append((card["name"], weight, turn, targets))
    return output


def _binomial_at_least(success_equivalents: float, draws: int, required: int, deck_size: int = 40) -> float:
    """Smooth castability approximation supporting fractional fixer sources."""
    if required <= 0:
        return 1.0
    p = clamp(success_equivalents / deck_size, 0.0, 1.0)
    if p <= 0:
        return 0.0
    if p >= 1:
        return 1.0
    probability_below = 0.0
    for k in range(required):
        probability_below += math.comb(draws, k) * (p ** k) * ((1 - p) ** (draws - k))
    return clamp(1.0 - probability_below, 0.0, 1.0)


def _available_sources_by_turn(
    color: str,
    turn: int,
    land_sources: Counter[str],
    fixers: list[tuple[str, float, int, set[str]]],
) -> float:
    value = float(land_sources[color])
    for _, weight, available_turn, targets in fixers:
        # The fixer has to be online before the spell's casting turn.
        if color in targets and available_turn < turn:
            value += weight
    return value


def _cost_castability_probability(
    cost: str | None,
    turn: int,
    colors: tuple[str, ...],
    land_sources: Counter[str],
    fixers: list[tuple[str, float, int, set[str]]],
) -> float:
    assignments = color_requirement_assignments(cost, colors)
    if not assignments:
        return 0.0
    draws = max(7, min(14, 6 + max(1, turn)))  # on-the-play approximation
    best = 0.0
    for req in assignments:
        probability = 1.0
        for color, count in req.items():
            sources = _available_sources_by_turn(color, turn, land_sources, fixers)
            probability *= _binomial_at_least(sources, draws, count)
        best = max(best, probability)
    return best


def _ideal_land_count(cards: list[dict[str, Any]], construction_mode: str = "two_color") -> float:
    mvs = [effective_curve_value(card) for card in cards]
    if not mvs:
        return 17.0
    avg = sum(mvs) / len(mvs)
    early2 = sum(1 for mv in mvs if mv <= 2)
    five_plus = sum(1 for mv in mvs if mv >= 5)
    six_plus = sum(1 for mv in mvs if mv >= 6)
    ramp = sum(1 for card in cards if "ramp" in card.get("roles", []))
    cheap_draw = sum(
        1 for card in cards if effective_curve_value(card) <= 3 and has_any_role(card, {"card_draw", "card_selection"})
    )

    ideal = 17.0
    # Only unusually lean decks should move meaningfully toward 16. The model
    # uses a continuous ideal so borderline cases still prefer the 17-land
    # default unless the extra spell makes the whole deck better.
    if avg <= 2.62 and five_plus <= 2 and early2 >= 8:
        ideal = 16.20
        if cheap_draw >= 2:
            ideal = 16.10
    elif avg <= 2.82 and five_plus <= 3 and early2 >= 8 and cheap_draw >= 2:
        ideal = 16.55

    # Likewise, 18 lands is reserved for genuinely mana-hungry decks. Ramp
    # offsets some of that pressure, but does not count as a full land.
    if avg >= 3.42 or five_plus >= 6:
        ideal = max(ideal, 17.60)
    if six_plus >= 3:
        ideal = max(ideal, 17.80)
    if avg >= 3.70:
        ideal = max(ideal, 17.88)
    if ideal > 17.0 and ramp:
        ideal -= min(0.24, ramp * 0.06)

    # A third color makes shaving a land more costly. A light splash can still
    # reach 16 in an unusually lean/fixed deck, while a genuine three-color
    # deck needs exceptional circumstances to overcome an ideal near 17.
    if construction_mode == "splash":
        ideal = max(ideal, 16.55)
    elif construction_mode == "three_color":
        ideal = max(ideal, 16.90)

    return max(16.10, min(17.90, ideal))


def _land_count_fit(total_lands: int, ideal: float) -> float:
    # Land count is a high-leverage construction decision. A full land away
    # from the model's ideal should be a real mana-consistency cost, not a tiny
    # rounding difference hidden inside the 10% Mana category.
    return clamp(96.0 - 22.0 * abs(total_lands - ideal), 50.0, 96.0)


def _initial_basic_split(
    basic_slots: int,
    cards: list[dict[str, Any]],
    colors: tuple[str, ...],
    nonbasic_sources: Counter[str],
) -> Counter[str]:
    demand = _colored_demand(cards, colors)
    early, double = _early_color_pressure(cards, colors)
    weights: dict[str, float] = {}
    for color in colors:
        weights[color] = max(0.05, demand[color] + 1.15 * early[color] + 2.2 * double[color] - nonbasic_sources[color] * 0.75)

    total_weight = sum(weights.values()) or 1.0
    raw = {color: basic_slots * weights[color] / total_weight for color in colors}
    split = Counter({color: int(math.floor(raw[color])) for color in colors})
    left = basic_slots - sum(split.values())
    for color in sorted(colors, key=lambda c: (raw[c] - split[c], weights[c]), reverse=True)[:left]:
        split[color] += 1

    demanded = [color for color in colors if demand[color] > 0]
    for color in demanded:
        if split[color] == 0 and nonbasic_sources[color] < 3 and basic_slots >= len(demanded):
            donor = max(colors, key=lambda c: split[c])
            if split[donor] > 1:
                split[donor] -= 1
                split[color] += 1
    return split


def _basic_split_candidates(
    initial: Counter[str],
    basic_slots: int,
    colors: tuple[str, ...],
    construction_mode: str = "two_color",
) -> list[Counter[str]]:
    seen: set[tuple[int, ...]] = set()
    output: list[Counter[str]] = []

    def add(values: Counter[str]) -> None:
        if sum(values[c] for c in colors) != basic_slots or any(values[c] < 0 for c in colors):
            return
        key = tuple(values[c] for c in colors)
        if key not in seen:
            seen.add(key)
            output.append(Counter({c: values[c] for c in colors}))

    add(initial)
    # Local +/-1 and +/-2 shifts around the demand-based allocation.
    for source in colors:
        for target in colors:
            if source == target:
                continue
            for qty in (1, 2):
                trial = Counter(initial)
                trial[source] -= qty
                trial[target] += qty
                add(trial)

    if len(colors) == 3 and construction_mode == "splash":
        # Light splash plans benefit from explicitly testing 1-5 basics of the
        # third color, even if raw pip demand would initially allocate fewer.
        splash = colors[2]
        base = colors[:2]
        for splash_basics in range(1, min(5, max(0, basic_slots - 2)) + 1):
            remainder = basic_slots - splash_basics
            base_total = initial[base[0]] + initial[base[1]]
            first = round(remainder * (initial[base[0]] / base_total)) if base_total else remainder // 2
            trial = Counter({base[0]: first, base[1]: remainder - first, splash: splash_basics})
            add(trial)
    elif len(colors) == 3 and construction_mode == "three_color":
        # For a real three-color deck no color is privileged as "the splash".
        # The full allocator therefore checks every legal basic split. There are
        # at most 171 splits with 17 basic slots, and this exhaustive pass runs
        # only on finalists rather than during the card-swap search.
        a, b, c = colors
        for first in range(basic_slots + 1):
            for second in range(basic_slots - first + 1):
                third = basic_slots - first - second
                add(Counter({a: first, b: second, c: third}))
    return output


def _mana_score_for_plan(
    cards: list[dict[str, Any]],
    base_pair: tuple[str, str],
    colors: tuple[str, ...],
    total_lands: int,
    nonbasics: list[dict[str, Any]],
    basics: Counter[str],
    construction_mode: str = "two_color",
) -> tuple[float, Counter[str], Counter[str], Counter[str], float, list[tuple[str, float]], list[str]]:
    demand = _colored_demand(cards, colors)
    land_sources: Counter[str] = Counter({color: float(basics[color]) for color in colors})
    for land in nonbasics:
        land_sources.update(_source_contribution(land, colors))
    fixers = _nonland_fixers(cards, base_pair, colors, construction_mode)
    effective_sources = Counter({color: float(land_sources[color]) for color in colors})
    for _, weight, _, targets in fixers:
        for color in colors:
            if color in targets:
                effective_sources[color] += weight

    weighted_prob = 0.0
    total_weight = 0.0
    important_probs: list[tuple[float, str]] = []
    splash_reliability: list[tuple[str, float]] = []
    for card in cards:
        turn = max(2, min(7, primary_mana_value(card)))
        probability = _cost_castability_probability(card.get("mana_cost"), turn, colors, land_sources, fixers)
        rating = adjusted_rating(card, colors)
        weight = 0.85 + max(0.0, rating - 2.0) * 0.22
        if primary_mana_value(card) <= 3:
            weight += 0.22
        weighted_prob += probability * weight
        total_weight += weight
        if rating >= 3.5 or primary_mana_value(card) <= 2:
            important_probs.append((probability, card["name"]))

        if construction_mode == "splash" and len(colors) == 3 and not is_primary_spell_castable(card, base_pair):
            splash_reliability.append((card["name"], probability))

        # Accessible Adventure halves are optional functionality. They contribute
        # to the mana score, but only at 25% of a normal spell's weight.
        if adventure_half_accessible(card, colors):
            for face in card.get("faces", []):
                if "Adventure" not in (face.get("type_line") or ""):
                    continue
                face_mv = face.get("mana_value")
                turn2 = max(2, min(7, int(face_mv) if isinstance(face_mv, (int, float)) else turn))
                p2 = _cost_castability_probability(face.get("mana_cost"), turn2, colors, land_sources, fixers)
                weighted_prob += p2 * 0.25 * weight
                total_weight += 0.25 * weight

    avg_probability = weighted_prob / total_weight if total_weight else 1.0
    color_score = 54.0 + 44.0 * avg_probability
    notes: list[tuple[float, str]] = []

    if important_probs:
        worst_prob, worst_name = min(important_probs)
        if worst_prob < 0.72:
            penalty = (0.72 - worst_prob) * 18.0
            color_score -= penalty
            notes.append((penalty, f"{worst_name} has only ~{worst_prob * 100:.0f}% early-color reliability"))

    # Splash reliability matters more than an ordinary single spell's average
    # contribution. This is the conservative tax that prevents weak, greedy
    # splashes from winning on card-quality/synergy points alone.
    if splash_reliability:
        for name, probability in splash_reliability:
            if probability < 0.76:
                penalty = (0.76 - probability) * 30.0
                color_score -= penalty
                notes.append((penalty, f"splash {name} is only ~{probability * 100:.0f}% castable on curve"))
        color_score -= 1.8 + max(0, len(splash_reliability) - 1) * 2.0

    if construction_mode == "three_color":
        # Genuine three-color decks are judged by all three source requirements,
        # not by pretending one color is merely a splash. Source floors are soft
        # penalties; spell-by-spell castability above remains the main signal.
        early, double = _early_color_pressure(cards, colors)
        for color in colors:
            floor = 5.5
            if early[color] > 0:
                floor = 6.5
            if double[color] > 0:
                floor = 8.0
            if effective_sources[color] < floor:
                penalty = (floor - effective_sources[color]) * 2.6
                color_score -= penalty
                notes.append((penalty, f"{color} has only ~{effective_sources[color]:.1f} effective sources for a three-color main deck"))

    ideal = _ideal_land_count(cards, construction_mode)
    land_fit = _land_count_fit(total_lands, ideal)
    mana_score = 0.65 * color_score + 0.35 * land_fit

    tapped_like = 0
    for land in nonbasics:
        text = (land.get("oracle_text") or "").lower()
        if "enters tapped" in text or land.get("name") in {"Elven Passage", "Hobbit Hole"}:
            tapped_like += 1
    if tapped_like > 3:
        penalty = (tapped_like - 3) * 1.8
        mana_score -= penalty
        notes.append((penalty, f"{tapped_like} tapped/fetch nonbasics add tempo cost"))

    mana_score = clamp(mana_score, 0.0, 98.0)
    notes.sort(reverse=True)
    return (
        mana_score,
        demand,
        land_sources,
        effective_sources,
        ideal,
        splash_reliability,
        [text for _, text in notes[:3]],
    )


def best_land_plan(
    cards: list[dict[str, Any]],
    pool_lands: list[dict[str, Any]],
    base_pair: tuple[str, str],
    colors: tuple[str, ...],
    total_lands: int,
    fast: bool = False,
    construction_mode: str = "two_color",
) -> LandPlan:
    nonbasics = _eligible_nonbasics(pool_lands, colors)[:total_lands]
    basic_slots = total_lands - len(nonbasics)

    nonbasic_sources: Counter[str] = Counter({color: 0.0 for color in colors})
    for land in nonbasics:
        nonbasic_sources.update(_source_contribution(land, colors))
    initial = _initial_basic_split(basic_slots, cards, colors, nonbasic_sources)

    best: tuple[float, Counter[str], Counter[str], Counter[str], Counter[str], float, list[tuple[str, float]], list[str]] | None = None
    split_candidates = [initial] if fast else _basic_split_candidates(initial, basic_slots, colors, construction_mode)
    for basics in split_candidates:
        result = _mana_score_for_plan(cards, base_pair, colors, total_lands, nonbasics, basics, construction_mode)
        mana_score, demand, land_sources, effective_sources, ideal, splash_rel, notes = result
        candidate = (mana_score, basics, demand, land_sources, effective_sources, ideal, splash_rel, notes)
        if best is None or mana_score > best[0] + 1e-9:
            best = candidate
        elif best is not None and abs(mana_score - best[0]) <= 1e-9:
            # Deterministic tiebreak: fewer basics in splash color, then lexical.
            if construction_mode == "splash" and len(colors) == 3 and basics[colors[2]] < best[1][colors[2]]:
                best = candidate

    assert best is not None
    mana_score, basics, demand, land_sources, effective_sources, ideal, splash_rel, notes = best
    return LandPlan(
        nonbasics=tuple(nonbasics),
        basics=tuple((color, int(basics[color])) for color in colors if basics[color]),
        demand=tuple((color, round(float(demand[color]), 3)) for color in colors),
        land_sources=tuple((color, round(float(land_sources[color]), 3)) for color in colors),
        effective_sources=tuple((color, round(float(effective_sources[color]), 3)) for color in colors),
        mana_score=round(mana_score, 4),
        ideal_land_count=round(ideal, 3),
        splash_reliability=tuple((name, round(prob, 4)) for name, prob in splash_rel),
        notes=tuple(notes),
    )


def score_deck(
    cards: list[dict[str, Any]],
    pool_lands: list[dict[str, Any]],
    base_pair: tuple[str, str],
    colors: tuple[str, ...] | None = None,
    total_lands: int = 17,
    fast_mana: bool = False,
    construction_mode: str | None = None,
    scoring_profile: str = "theme",
) -> ScoreBreakdown:
    colors = tuple(colors or base_pair)
    if construction_mode is None:
        construction_mode = "two_color" if len(colors) == 2 else "splash"
    if construction_mode not in {"two_color", "splash", "three_color"}:
        raise ValueError(f"Unknown construction mode: {construction_mode}")
    if scoring_profile not in {"theme", "good_stuff"}:
        raise ValueError(f"Unknown scoring profile: {scoring_profile}")
    if scoring_profile == "good_stuff" and construction_mode != "three_color":
        raise ValueError("Good Stuff scoring is reserved for genuine three-color builds.")
    expected_spells = 40 - total_lands
    if len(cards) != expected_spells:
        raise ValueError(f"Phase 5 scoring expects {expected_spells} spells with {total_lands} lands, got {len(cards)}")
    if total_lands not in {16, 17, 18}:
        raise ValueError("Phase 5 only evaluates 16, 17, or 18 lands.")

    quality = card_quality_score(cards, colors)
    synergy, synergy_notes, theme_code = synergy_score(
        cards, colors, archetype_neutral=(scoring_profile == "good_stuff")
    )
    curve, curve_notes = curve_score(cards)
    removal, removal_notes, _ = removal_score(cards)
    creatures, creature_notes, _ = creature_score(cards)
    land_plan = best_land_plan(cards, pool_lands, base_pair, colors, total_lands, fast=fast_mana, construction_mode=construction_mode)
    mana = land_plan.mana_score

    components = {
        "card_quality": quality,
        "synergy": synergy,
        "curve": curve,
        "removal": removal,
        "creatures": creatures,
        "mana_consistency": mana,
    }
    weights = GOOD_STUFF_WEIGHTS if scoring_profile == "good_stuff" else WEIGHTS
    total = sum(components[key] * weight for key, weight in weights.items())

    notes: list[str] = []
    if synergy_notes:
        notes.append("Synergy: " + synergy_notes[0])
    if curve_notes:
        notes.append("Curve: " + curve_notes[0])
    if removal_notes:
        notes.append("Interaction: " + removal_notes[0])
    if land_plan.notes:
        notes.append("Mana: " + land_plan.notes[0])
    elif total_lands != 17:
        notes.append(f"Mana: {total_lands} lands vs estimated ideal {land_plan.ideal_land_count:.2f}")

    return ScoreBreakdown(
        card_quality=round(quality, 4),
        synergy=round(synergy, 4),
        curve=round(curve, 4),
        removal=round(removal, 4),
        creatures=round(creatures, 4),
        mana_consistency=round(mana, 4),
        deck_score=round(clamp(total), 4),
        notes=tuple(notes[:4]),
        theme_code=theme_code,
        evaluation_profile=scoring_profile,
        land_count=total_lands,
        land_nonbasics=tuple(card["name"] for card in land_plan.nonbasics),
        basic_lands=tuple(sorted((BASIC_NAMES[color], count) for color, count in land_plan.basics)),
        colored_demand=land_plan.demand,
        land_sources=land_plan.land_sources,
        effective_sources=land_plan.effective_sources,
        ideal_land_count=land_plan.ideal_land_count,
        splash_reliability=land_plan.splash_reliability,
    )


def splash_candidate_allowed(card: dict[str, Any], base_pair: tuple[str, str], splash_color: str) -> tuple[bool, str]:
    """Conservative pre-filter before the expensive splash search."""
    tri = tuple(base_pair) + (splash_color,)
    if is_primary_spell_castable(card, base_pair) or not is_primary_spell_castable(card, tri):
        return False, "not an off-color spell for this base pair"

    pips = forced_off_color_pips(card, base_pair, splash_color)
    mv = primary_mana_value(card)
    rating = adjusted_rating(card, tri)
    roles = set(card.get("roles", []))
    impact_bonus = 0.0
    if "removal" in roles:
        impact_bonus += 0.20
    if "sweeper" in roles:
        impact_bonus += 0.20
    if "card_draw" in roles:
        impact_bonus += 0.08
    value = rating + impact_bonus

    if pips <= 0 or pips >= 3:
        return False, f"requires {pips} forced splash pips"
    if mv <= 2:
        return False, "too early for a conservative splash"
    if pips == 1:
        threshold = 3.55 if mv == 3 else 3.20
        if value < threshold:
            return False, f"impact {value:.2f} below {threshold:.2f} splash threshold"
        return True, "single-pip high-impact splash candidate"
    # Double-pip splashes need to be true late bombs. Even a very good 4-drop is
    # generally a third *main* color, not a sensible splash.
    if pips == 2 and mv >= 5 and value >= 4.15:
        return True, "double-pip late bomb; requires exceptional fixing"
    return False, "double-pip requirement is too demanding for a splash"
