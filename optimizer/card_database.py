from __future__ import annotations

import json
import re
import unicodedata
from difflib import get_close_matches
from pathlib import Path
from typing import Any


Card = dict[str, Any]


def normalize_name(value: str) -> str:
    """Normalize a user-entered card name while preserving enough detail to be safe."""
    value = value.strip().replace("’", "'").replace("‘", "'")
    value = value.replace("–", "-").replace("—", "-")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"\s+", " ", value)
    return value.casefold()


class CardDatabase:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        with self.path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)

        self.metadata = payload.get("metadata", {})
        self.cards: list[Card] = payload["cards"]
        self.by_name: dict[str, Card] = {card["name"]: card for card in self.cards}

        self._aliases: dict[str, str] = {}
        for card in self.cards:
            self._add_alias(card["name"], card["name"])

            # Adventure cards are printed with a front-face name that users may type
            # instead of the combined JSON name. Accept either face name as an alias.
            for face in card.get("faces", []):
                face_name = face.get("name")
                if face_name:
                    self._add_alias(face_name, card["name"])

        self._normalized_display_names = {
            normalize_name(card["name"]): card["name"] for card in self.cards
        }

    def _add_alias(self, alias: str, canonical: str) -> None:
        key = normalize_name(alias)
        existing = self._aliases.get(key)
        if existing is not None and existing != canonical:
            raise ValueError(f"Ambiguous card-name alias: {alias!r}")
        self._aliases[key] = canonical

    def resolve(self, user_name: str) -> Card | None:
        canonical = self._aliases.get(normalize_name(user_name))
        return self.by_name.get(canonical) if canonical else None

    def canonical_name(self, user_name: str) -> str | None:
        return self._aliases.get(normalize_name(user_name))

    def suggestions(self, user_name: str, limit: int = 3) -> list[str]:
        query = normalize_name(user_name)
        matches = get_close_matches(query, list(self._aliases.keys()), n=limit, cutoff=0.58)
        seen: set[str] = set()
        output: list[str] = []
        for match in matches:
            canonical = self._aliases[match]
            if canonical not in seen:
                seen.add(canonical)
                output.append(canonical)
        return output

    @property
    def basics_by_color(self) -> dict[str, Card]:
        output: dict[str, Card] = {}
        for card in self.cards:
            if card.get("is_basic_land"):
                identity = card.get("color_identity", [])
                if len(identity) == 1:
                    output[identity[0]] = card
        return output
