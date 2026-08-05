from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from optimizer import CardDatabase, parse_pool_text
from optimizer.pool_gallery import (
    POOL_GROUPS,
    cards_by_group,
    counts_to_pool_text,
    decode_counts,
    encode_counts,
    input_cards,
)


class MobilePoolEntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.database = CardDatabase(ROOT / "hobbit_cards.json")

    def test_gallery_contains_every_finite_prerelease_card_exactly_once(self) -> None:
        cards = input_cards(self.database.cards)
        self.assertEqual(len(cards), 188)
        self.assertEqual(len({card["name"] for card in cards}), 188)
        self.assertFalse(any(card.get("is_basic_land") for card in cards))

    def test_physical_sorting_groups_and_counts_are_stable(self) -> None:
        grouped = cards_by_group(self.database.cards)
        self.assertEqual(tuple(grouped), POOL_GROUPS)
        self.assertEqual(
            {group: len(cards) for group, cards in grouped.items()},
            {
                "White": 29,
                "Blue": 29,
                "Black": 28,
                "Red": 29,
                "Green": 28,
                "Multicolour": 26,
                "Colourless": 11,
                "Lands": 8,
            },
        )
        for cards in grouped.values():
            self.assertEqual(
                cards,
                sorted(
                    cards,
                    key=lambda card: (int(card["mana_value"]), card["name"].casefold()),
                ),
            )

    def test_compact_url_state_round_trips_and_rejects_unknown_cards(self) -> None:
        valid = {
            str(card["collector_number"]) for card in input_cards(self.database.cards)
        }
        encoded = encode_counts({"5": 2, "4": 1, "188": 1})
        self.assertEqual(encoded, "4:1,5:2,188:1")
        self.assertEqual(
            decode_counts(
                encoded + ",999:4,bad:data,1:-2",
                valid_collector_numbers=valid,
            ),
            {"4": 1, "5": 2, "188": 1},
        )

    def test_gallery_counts_generate_parser_compatible_pool_text(self) -> None:
        counts = {"4": 1, "5": 2, "188": 1}
        pool_text = counts_to_pool_text(counts, self.database.cards)
        parsed = parse_pool_text(pool_text, self.database)
        self.assertEqual(parsed.finite_card_count, 4)
        self.assertEqual(
            parsed.counts,
            {
                "Belladonna Took": 1,
                "Bilbo's Gambit": 2,
                "Mirkwood": 1,
            },
        )


if __name__ == "__main__":
    unittest.main()
