from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any


Card = dict[str, Any]

POOL_GROUPS = (
    "White",
    "Blue",
    "Black",
    "Red",
    "Green",
    "Multicolour",
    "Colourless",
    "Lands",
)

COLOR_NAMES = {
    "W": "White",
    "U": "Blue",
    "B": "Black",
    "R": "Red",
    "G": "Green",
}


def pool_group(card: Card) -> str:
    """Return the physical sorting group used by the mobile pool-entry screen."""
    if "Land" in card.get("types", []):
        return "Lands"

    colors = card.get("colors", [])
    if len(colors) > 1:
        return "Multicolour"
    if len(colors) == 1:
        return COLOR_NAMES[colors[0]]
    return "Colourless"


def input_cards(cards: Iterable[Card]) -> list[Card]:
    """Return finite prerelease cards in physical-entry order."""
    finite = [
        card
        for card in cards
        if card.get("prerelease_eligible") and not card.get("is_basic_land")
    ]
    group_order = {name: index for index, name in enumerate(POOL_GROUPS)}
    return sorted(
        finite,
        key=lambda card: (
            group_order[pool_group(card)],
            int(card.get("mana_value", 0)),
            card["name"].casefold(),
        ),
    )


def cards_by_group(cards: Iterable[Card]) -> dict[str, list[Card]]:
    grouped = {name: [] for name in POOL_GROUPS}
    for card in input_cards(cards):
        grouped[pool_group(card)].append(card)
    return grouped


def normalize_counts(
    counts: Mapping[str | int, Any],
    *,
    valid_collector_numbers: set[str] | None = None,
) -> dict[str, int]:
    """Clean external/session counts into positive integer collector-number counts."""
    normalized: dict[str, int] = {}
    for raw_number, raw_quantity in counts.items():
        number = str(raw_number).strip()
        if not number or (valid_collector_numbers is not None and number not in valid_collector_numbers):
            continue
        try:
            quantity = int(raw_quantity)
        except (TypeError, ValueError):
            continue
        if quantity > 0:
            normalized[number] = quantity
    return normalized


def encode_counts(counts: Mapping[str | int, Any]) -> str:
    """Encode selected cards compactly for the browser URL's auto-save parameter."""
    normalized = normalize_counts(counts)
    return ",".join(
        f"{number}:{normalized[number]}"
        for number in sorted(normalized, key=lambda value: int(value))
    )


def decode_counts(
    encoded: str | None,
    *,
    valid_collector_numbers: set[str] | None = None,
) -> dict[str, int]:
    if not encoded:
        return {}

    raw: dict[str, str] = {}
    for item in encoded.split(","):
        if ":" not in item:
            continue
        number, quantity = item.split(":", 1)
        raw[number] = quantity
    return normalize_counts(raw, valid_collector_numbers=valid_collector_numbers)


def counts_to_pool_text(counts: Mapping[str | int, Any], cards: Iterable[Card]) -> str:
    normalized = normalize_counts(counts)
    lines: list[str] = []
    for card in input_cards(cards):
        quantity = normalized.get(str(card["collector_number"]), 0)
        if quantity:
            lines.append(f"{quantity} {card['name']}")
    return "\n".join(lines)


def selected_cards(counts: Mapping[str | int, Any], cards: Iterable[Card]) -> list[tuple[int, Card]]:
    normalized = normalize_counts(counts)
    return [
        (normalized[str(card["collector_number"])], card)
        for card in input_cards(cards)
        if str(card["collector_number"]) in normalized
    ]
