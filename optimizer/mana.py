from __future__ import annotations

import math
import re
from collections import Counter
from itertools import product
from typing import Any, Iterable


COLORS = ("W", "U", "B", "R", "G")
BASIC_NAMES = {
    "W": "Plains",
    "U": "Island",
    "B": "Swamp",
    "R": "Mountain",
    "G": "Forest",
}


def mana_symbols(cost: str | None) -> list[str]:
    if not cost:
        return []
    return re.findall(r"\{([^}]+)\}", cost)


def colored_options(symbol: str) -> set[str]:
    """Return the normal/hybrid color choices represented by a mana symbol."""
    parts = symbol.upper().split("/")
    return {part for part in parts if part in COLORS}


def is_primary_spell_castable(card: dict[str, Any], colors: Iterable[str]) -> bool:
    """Whether the card's front/primary spell can be paid with the given colors.

    This deliberately treats hybrid mana correctly: {R/W} is payable if either
    R or W is available. Generic/X/colorless symbols do not impose a color test.
    Lands are not spells and return False here.
    """
    if "Land" in card.get("types", []):
        return False

    allowed = set(colors)
    for symbol in mana_symbols(card.get("mana_cost")):
        options = colored_options(symbol)
        if options and not (options & allowed):
            return False
    return True


def cost_is_castable(cost: str | None, colors: Iterable[str]) -> bool:
    allowed = set(colors)
    for symbol in mana_symbols(cost):
        options = colored_options(symbol)
        if options and not (options & allowed):
            return False
    return True


def forced_off_color_pips(card: dict[str, Any], base_colors: Iterable[str], splash_color: str) -> int:
    """Minimum number of primary-cost symbols that truly require splash_color.

    A hybrid symbol such as {R/W} does not count as a red splash pip if the base
    deck already contains white, because it can be paid without red.
    """
    base = set(base_colors)
    forced = 0
    for symbol in mana_symbols(card.get("mana_cost")):
        options = colored_options(symbol)
        if not options:
            continue
        if options & base:
            continue
        if splash_color in options:
            forced += 1
        else:
            # The cost needs some color outside base+splash; caller should have
            # rejected castability already. Return a large sentinel.
            return 99
    return forced


def colored_demand(cards: list[dict[str, Any]], colors: Iterable[str]) -> Counter[str]:
    colors_tuple = tuple(colors)
    demand: Counter[str] = Counter({color: 0.0 for color in colors_tuple})
    allowed = set(colors_tuple)

    for card in cards:
        for symbol in mana_symbols(card.get("mana_cost")):
            options = colored_options(symbol) & allowed
            if not options:
                continue
            share = 1.0 / len(options)
            for color in options:
                demand[color] += share

    return demand


def color_requirement_assignments(cost: str | None, colors: Iterable[str]) -> list[Counter[str]]:
    """Enumerate possible colored-pip assignments for a mana cost.

    This is primarily used by Phase 5's castability estimate. A {R/W}{R/W}
    spell can therefore choose RR, RW, or WW depending on the actual source mix.
    HOB has at most a few hybrid symbols per cost, so the product is tiny.
    """
    allowed = set(colors)
    choices: list[tuple[str | None, ...]] = []
    for symbol in mana_symbols(cost):
        options = tuple(sorted(colored_options(symbol) & allowed))
        if not options:
            # Generic/X/C/etc. contributes no colored pip. A colored symbol with
            # no allowed option makes the cost impossible.
            if colored_options(symbol):
                return []
            choices.append((None,))
        else:
            choices.append(options)

    if not choices:
        return [Counter()]

    seen: set[tuple[tuple[str, int], ...]] = set()
    output: list[Counter[str]] = []
    for assignment in product(*choices):
        req: Counter[str] = Counter(x for x in assignment if x is not None)
        key = tuple(sorted(req.items()))
        if key not in seen:
            seen.add(key)
            output.append(req)
    return output


def _largest_remainder_split(total: int, weights: dict[str, float], order: tuple[str, ...]) -> Counter[str]:
    result: Counter[str] = Counter({color: 0 for color in order})
    if total <= 0:
        return result

    weight_sum = sum(max(0.0, weights.get(color, 0.0)) for color in order)
    if weight_sum <= 0:
        for i in range(total):
            result[order[i % len(order)]] += 1
        return result

    raw = {color: total * max(0.0, weights.get(color, 0.0)) / weight_sum for color in order}
    floors = {color: int(math.floor(raw[color])) for color in order}
    for color in order:
        result[color] = floors[color]

    remaining = total - sum(result.values())
    ranked = sorted(order, key=lambda c: (raw[c] - floors[c], weights.get(c, 0.0)), reverse=True)
    for index in range(remaining):
        result[ranked[index % len(ranked)]] += 1
    return result


def land_is_on_colors(card: dict[str, Any], colors: Iterable[str]) -> bool:
    if "Land" not in card.get("types", []) or card.get("is_basic_land"):
        return False

    allowed = set(colors)
    identity = set(card.get("color_identity", []))

    # HOB's colorless fetch lands can find a basic of any chosen deck color.
    if not identity:
        return card.get("name") in {"Elven Passage", "Hobbit Hole"}
    return identity.issubset(allowed)


# Backwards-compatible name used by older phase modules/tests.
def land_is_on_pair(card: dict[str, Any], pair: tuple[str, str]) -> bool:
    return land_is_on_colors(card, pair)


def make_land_plan(
    selected_spells: list[dict[str, Any]],
    pool_land_copies: list[dict[str, Any]],
    pair: tuple[str, str],
    total_lands: int = 17,
) -> tuple[list[dict[str, Any]], Counter[str], Counter[str]]:
    """Legacy simple two-color land allocator retained for baseline comparisons."""
    nonbasics = [card for card in pool_land_copies if land_is_on_colors(card, pair)]
    nonbasics.sort(
        key=lambda card: (
            -(card.get("draftsim_rating") if card.get("draftsim_rating") is not None else -99),
            card.get("draftsim_rank", 9999),
            card["name"],
        )
    )
    nonbasics = nonbasics[:total_lands]

    basic_slots = total_lands - len(nonbasics)
    demand = colored_demand(selected_spells, pair)
    basics_by_color = _largest_remainder_split(basic_slots, demand, pair)

    positive = [color for color in pair if demand[color] > 0]
    if basic_slots >= len(positive):
        for color in positive:
            if basics_by_color[color] == 0:
                donor = max(pair, key=lambda c: basics_by_color[c])
                if basics_by_color[donor] > 1:
                    basics_by_color[donor] -= 1
                    basics_by_color[color] += 1

    return nonbasics, basics_by_color, demand
