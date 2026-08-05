from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Iterable

from .card_database import CardDatabase


STATIC_IMAGE_URL_PREFIX = "app/static/card_images"


def card_image_filename(card: dict[str, Any]) -> str:
    """Stable local filename for one of the 193 base-checklist cards."""
    collector_number = int(card["collector_number"])
    return f"{collector_number:03d}.jpg"


def card_image_path(image_dir: str | Path, card: dict[str, Any]) -> Path:
    return Path(image_dir) / card_image_filename(card)


def scryfall_image_url(card: dict[str, Any], size: str = "normal") -> str:
    """Construct a Scryfall front-image URL from the stored Scryfall id."""
    if size not in {"small", "normal", "large"}:
        raise ValueError(f"Unsupported Scryfall image size: {size!r}")
    scryfall_id = card.get("identifiers", {}).get("scryfall_id")
    if not scryfall_id or len(scryfall_id) < 2:
        raise ValueError(f"Missing Scryfall id for {card.get('name', '<unknown>')}")
    return (
        f"https://cards.scryfall.io/{size}/front/"
        f"{scryfall_id[0]}/{scryfall_id[1]}/{scryfall_id}.jpg"
    )


def scryfall_normal_image_url(card: dict[str, Any]) -> str:
    return scryfall_image_url(card, "normal")


def cached_image_count(database: CardDatabase, image_dir: str | Path) -> tuple[int, int]:
    image_dir = Path(image_dir)
    cached = sum(1 for card in database.cards if card_image_path(image_dir, card).exists())
    return cached, len(database.cards)


def card_name_hover_html(
    name: str,
    database: CardDatabase,
    image_dir: str | Path,
) -> str:
    """Render a trusted database card name with an offline hover preview when cached."""
    escaped_name = html.escape(name)
    card = database.resolve(name)
    if card is None:
        return escaped_name

    image_path = card_image_path(image_dir, card)
    image_url = (
        f"{STATIC_IMAGE_URL_PREFIX}/{card_image_filename(card)}"
        if image_path.exists()
        else scryfall_normal_image_url(card)
    )
    escaped_url = html.escape(image_url, quote=True)
    escaped_alt = html.escape(f"{card['name']} card preview", quote=True)
    return (
        f'<a class="card-hover-name" href="{escaped_url}" target="_blank">'
        f"{escaped_name}"
        '<span class="card-preview-popover">'
        f'<img src="{escaped_url}" alt="{escaped_alt}">'
        "</span>"
        "</a>"
    )


def render_card_table_html(
    rows: Iterable[dict[str, Any]],
    *,
    card_column: str,
    database: CardDatabase,
    image_dir: str | Path,
    column_order: list[str] | None = None,
) -> str:
    rows = list(rows)
    if not rows:
        return '<div class="card-table-empty">No cards.</div>'

    columns = column_order or list(rows[0].keys())
    header_html = "".join(f"<th>{html.escape(str(column))}</th>" for column in columns)
    body_parts: list[str] = []

    for row in rows:
        cells: list[str] = []
        for column in columns:
            value = row.get(column, "")
            if column == card_column:
                cell = card_name_hover_html(str(value), database, image_dir)
            else:
                cell = html.escape(str(value))
            cells.append(f"<td>{cell}</td>")
        body_parts.append("<tr>" + "".join(cells) + "</tr>")

    return (
        '<div class="card-table-wrap">'
        '<table class="card-table">'
        f"<thead><tr>{header_html}</tr></thead>"
        f"<tbody>{''.join(body_parts)}</tbody>"
        "</table>"
        "</div>"
    )
