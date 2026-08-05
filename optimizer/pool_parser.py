from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from .card_database import CardDatabase


@dataclass
class PoolParseResult:
    counts: Counter[str]
    warnings: list[str] = field(default_factory=list)
    source_lines: int = 0

    @property
    def finite_card_count(self) -> int:
        return sum(self.counts.values())


class PoolParseError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _split_quantity(line: str) -> tuple[int, str]:
    # Supports: "2 Card", "2x Card", "2 x Card"
    match = re.match(r"^\s*(\d+)\s*[xX]?\s+(.+?)\s*$", line)
    if match:
        return int(match.group(1)), match.group(2).strip()

    # Supports: "Card x2"
    match = re.match(r"^\s*(.+?)\s+[xX](\d+)\s*$", line)
    if match:
        return int(match.group(2)), match.group(1).strip()

    return 1, line.strip()


def _strip_arena_suffix(card_name: str) -> str:
    # Accepts common Arena-style exports: "Card Name (HOB) 123"
    return re.sub(r"\s+\([A-Za-z0-9]+\)\s+\d+[A-Za-z]?\s*$", "", card_name).strip()


def parse_pool_text(text: str, database: CardDatabase) -> PoolParseResult:
    counts: Counter[str] = Counter()
    warnings: list[str] = []
    errors: list[str] = []
    source_lines = 0

    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        source_lines += 1

        quantity, entered_name = _split_quantity(line)
        if quantity <= 0:
            errors.append(f"Line {line_number}: quantity must be positive: {raw_line!r}")
            continue

        entered_name = _strip_arena_suffix(entered_name)
        card = database.resolve(entered_name)
        if card is None:
            suggestions = database.suggestions(entered_name)
            hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
            errors.append(f"Line {line_number}: unknown HOB card {entered_name!r}.{hint}")
            continue

        if card.get("is_basic_land"):
            warnings.append(
                f"Ignored {quantity}x {card['name']}: basic lands are unlimited in Sealed and are added automatically."
            )
            continue

        counts[card["name"]] += quantity

    if errors:
        raise PoolParseError(errors)

    if not counts:
        raise PoolParseError(["No finite HOB cards were found in the pool input."])

    return PoolParseResult(counts=counts, warnings=warnings, source_lines=source_lines)
