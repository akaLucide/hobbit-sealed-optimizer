from __future__ import annotations

import html
import re
from pathlib import Path

import streamlit as st

from optimizer import CardDatabase, PoolParseError, SmartBuilder, parse_pool_text
from optimizer.card_previews import (
    card_name_hover_html,
    render_card_table_html,
    scryfall_image_url,
)
from optimizer.pool_gallery import (
    POOL_GROUPS,
    cards_by_group,
    counts_to_pool_text,
    decode_counts,
    encode_counts,
    selected_cards,
)
from optimizer.ui_helpers import (
    build_short_code,
    changes_rows,
    color_structure_notes,
    confidence_text,
    curve_counts,
    decklist_text,
    evaluation_label,
    land_rows,
    mana_rows,
    score_rows,
    spell_rows,
)


ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "hobbit_cards.json"
IMAGE_DIR = ROOT / "static" / "card_images"


st.set_page_config(
    page_title="The Hobbit Sealed Optimizer",
    page_icon="🧙",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1450px;}
    div[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,0.25); padding: 0.8rem; border-radius: 0.65rem;}
    .small-muted {opacity: 0.72; font-size: 0.92rem;}

    .pool-status {
        position: sticky;
        top: 0.35rem;
        z-index: 100;
        padding: 0.65rem 0.85rem;
        margin-bottom: 0.65rem;
        border: 1px solid rgba(128,128,128,0.28);
        border-radius: 0.7rem;
        background: var(--background-color, rgba(255,255,255,0.96));
        background: color-mix(in srgb, var(--background-color, #fff) 94%, transparent);
        backdrop-filter: blur(8px);
        font-weight: 650;
    }
    .pool-jump-nav {
        position: sticky;
        top: 3.35rem;
        z-index: 99;
        margin: 0.15rem 0 0.75rem;
        padding: 0.42rem 0 0.5rem;
        background: var(--background-color, rgba(255,255,255,0.96));
    }
    .pool-jump-label {
        margin-bottom: 0.3rem;
        font-size: 0.82rem;
        font-weight: 650;
        opacity: 0.72;
    }
    .pool-jump-links {
        display: flex;
        gap: 0.38rem;
        overflow-x: auto;
        padding-bottom: 0.08rem;
        scrollbar-width: none;
        -webkit-overflow-scrolling: touch;
    }
    .pool-jump-links::-webkit-scrollbar {display: none;}
    .pool-jump-link {
        flex: 0 0 auto;
        padding: 0.38rem 0.58rem;
        border: 1px solid rgba(128,128,128,0.30);
        border-radius: 0.5rem;
        color: inherit !important;
        font-size: 0.82rem;
        font-weight: 620;
        line-height: 1rem;
        text-decoration: none !important;
        background: rgba(128,128,128,0.055);
    }
    .gallery-group-anchor {scroll-margin-top: 7.1rem;}
    .gallery-group-title {
        margin: 1.55rem 0 0.15rem;
        font-size: 1.42rem;
        line-height: 1.75rem;
        font-weight: 760;
    }
    .gallery-mv {
        margin: 1rem 0 0.45rem;
        padding-bottom: 0.25rem;
        border-bottom: 1px solid rgba(128,128,128,0.22);
        font-weight: 700;
    }
    .gallery-image-link {display: block; line-height: 0;}
    .gallery-image {
        display: block;
        width: 100%;
        height: auto;
        border-radius: 0.52rem;
        box-shadow: 0 2px 7px rgba(0,0,0,0.20);
    }
    .gallery-card-name {
        min-height: 3.3rem;
        margin: 0.34rem 0 0.18rem;
        font-size: 0.84rem;
        line-height: 1.15rem;
        font-weight: 620;
        overflow-wrap: anywhere;
    }
    .gallery-quantity {
        height: 2.35rem;
        display: flex;
        align-items: center;
        justify-content: center;
        border: 1px solid rgba(128,128,128,0.30);
        border-radius: 0.45rem;
        font-size: 1.05rem;
        font-weight: 750;
    }
    .selected-pool-review {
        margin: 0.65rem 0 0.75rem;
        padding: 0.72rem 0.82rem;
        border: 1px solid rgba(128,128,128,0.28);
        border-radius: 0.7rem;
        background: rgba(128,128,128,0.055);
    }
    .selected-pool-title {
        margin-bottom: 0.4rem;
        font-weight: 720;
    }
    .selected-pool-empty {
        opacity: 0.68;
        font-size: 0.9rem;
    }
    .selected-pool-group {
        margin-top: 0.48rem;
        font-size: 0.9rem;
        line-height: 1.3rem;
    }
    .selected-pool-card {
        margin-top: 0.16rem;
        padding-left: 0.7rem;
    }
    .metric-grid {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 0.55rem;
        margin: 0.6rem 0 1rem;
    }
    .metric-box, .build-summary-card {
        border: 1px solid rgba(128,128,128,0.25);
        border-radius: 0.65rem;
        padding: 0.72rem;
    }
    .metric-label {font-size: 0.78rem; opacity: 0.7; margin-bottom: 0.2rem;}
    .metric-value {font-size: 1.12rem; font-weight: 700;}
    .build-summary-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.65rem;
        margin: 0.6rem 0 0.8rem;
    }
    .build-summary-title {font-size: 1rem; font-weight: 720; margin-bottom: 0.2rem;}
    .build-summary-score {font-size: 1.28rem; font-weight: 760;}
    .build-summary-note {font-size: 0.78rem; opacity: 0.72; margin-top: 0.2rem;}
    div[data-testid="stHorizontalBlock"] div[data-testid="stButton"] button {
        min-height: 2.35rem;
    }

    .card-table-wrap {
        width: 100%;
        overflow-x: auto;
        border: 1px solid rgba(128,128,128,0.22);
        border-radius: 0.55rem;
        margin-bottom: 0.7rem;
    }
    .card-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.90rem;
    }
    .card-table th {
        text-align: left;
        font-weight: 500;
        opacity: 0.68;
        background: rgba(128,128,128,0.045);
    }
    .card-table th, .card-table td {
        padding: 0.48rem 0.58rem;
        border-bottom: 1px solid rgba(128,128,128,0.16);
        white-space: nowrap;
    }
    .card-table tbody tr:last-child td {border-bottom: none;}
    .card-table td:nth-child(1), .card-table th:nth-child(1) {text-align: right; width: 3rem;}

    .card-hover-name {
        position: relative;
        cursor: zoom-in;
        border-bottom: 1px dotted rgba(128,128,128,0.75);
        outline: none;
        color: inherit;
        text-decoration: none;
    }
    .card-hover-name:hover, .card-hover-name:focus {
        border-bottom-style: solid;
    }
    .card-preview-popover {
        display: none;
        position: fixed;
        top: 5.5rem;
        right: 1.5rem;
        z-index: 999999;
        pointer-events: none;
    }
    .card-hover-name:hover .card-preview-popover,
    .card-hover-name:focus .card-preview-popover {
        display: block;
    }
    .card-preview-popover img {
        width: 300px;
        max-width: min(300px, 28vw);
        max-height: calc(100vh - 7rem);
        object-fit: contain;
        border-radius: 0.85rem;
        box-shadow: 0 12px 34px rgba(0,0,0,0.38);
        background: #111;
    }
    .change-list {margin-top: 0.3rem; padding-left: 1.25rem;}
    .change-list li {margin: 0.26rem 0;}

    @media (max-width: 640px) {
        .block-container {padding: 1.05rem 0.55rem 2.5rem;}
        h1 {font-size: 1.62rem !important; line-height: 1.95rem !important;}
        h2 {font-size: 1.35rem !important;}
        h3 {font-size: 1.12rem !important;}
        .gallery-card-name {font-size: 0.72rem; line-height: 0.94rem; min-height: 3.05rem;}
        .gallery-quantity {height: 2.2rem;}
        div[data-testid="stHorizontalBlock"]:has(.gallery-image) {
            flex-wrap: nowrap !important;
            gap: 0.38rem !important;
            align-items: flex-start !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.gallery-image) > div[data-testid="stColumn"] {
            width: calc((100% - 0.76rem) / 3) !important;
            min-width: 0 !important;
            flex: 0 0 calc((100% - 0.76rem) / 3) !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.gallery-quantity) {
            flex-wrap: nowrap !important;
            gap: 0.18rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.gallery-quantity) > div[data-testid="stColumn"] {
            min-width: 0 !important;
        }
        .selected-pool-review {padding: 0.62rem 0.68rem;}
        .selected-pool-group {font-size: 0.82rem; line-height: 1.18rem;}
        .selected-pool-card {padding-left: 0.55rem;}
        .gallery-group-title {font-size: 1.25rem; line-height: 1.5rem;}
        .metric-grid {grid-template-columns: repeat(2, minmax(0, 1fr));}
        .build-summary-grid {grid-template-columns: 1fr;}
        div[data-testid="stButton"] button {padding-left: 0.25rem; padding-right: 0.25rem;}
        .card-preview-popover {display: none !important;}
        .card-table {font-size: 0.79rem;}
        .card-table th, .card-table td {padding: 0.42rem 0.44rem;}
    }
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_resource
def load_database() -> CardDatabase:
    return CardDatabase(DB_PATH)


def clear_results() -> None:
    st.session_state.pop("build_results", None)
    st.session_state.pop("build_pool_text", None)
    st.session_state.pop("parse_warnings", None)
    st.session_state.pop("finite_card_count", None)


def save_pool_counts_to_url() -> None:
    encoded = encode_counts(st.session_state.get("pool_counts", {}))
    if encoded:
        st.query_params["pool"] = encoded
    elif "pool" in st.query_params:
        del st.query_params["pool"]


def clear_pool() -> None:
    st.session_state["pool_input"] = ""
    st.session_state["pool_counts"] = {}
    st.session_state.pop("input_errors", None)
    save_pool_counts_to_url()
    clear_results()


def pool_changed() -> None:
    st.session_state.pop("input_errors", None)
    clear_results()


def change_card_count(collector_number: str, amount: int) -> None:
    counts = dict(st.session_state.get("pool_counts", {}))
    quantity = max(0, counts.get(collector_number, 0) + amount)
    if quantity:
        counts[collector_number] = quantity
    else:
        counts.pop(collector_number, None)
    st.session_state["pool_counts"] = counts
    st.session_state["pool_input"] = counts_to_pool_text(counts, load_database().cards)
    st.session_state.pop("input_errors", None)
    save_pool_counts_to_url()
    clear_results()


def build_results(pool_text: str) -> None:
    database = load_database()
    try:
        parsed = parse_pool_text(pool_text, database)
    except PoolParseError as exc:
        st.session_state["input_errors"] = list(exc.errors)
        clear_results()
        return

    st.session_state.pop("input_errors", None)
    builder = SmartBuilder(database)
    with st.spinner("Building and comparing two-color, splash, and three-color decks…"):
        all_results = builder.build_all(parsed.counts)
    valid = [result for result in all_results if result.valid]
    st.session_state["build_results"] = valid[:3]
    st.session_state["build_pool_text"] = pool_text
    st.session_state["parse_warnings"] = list(parsed.warnings)
    st.session_state["finite_card_count"] = parsed.finite_card_count


def basic_ignored_count(warnings: list[str]) -> int:
    total = 0
    for warning in warnings:
        match = re.match(r"Ignored\s+(\d+)x\s+", warning)
        if match:
            total += int(match.group(1))
    return total


def render_input_check(pool_text: str, database: CardDatabase) -> None:
    if not pool_text.strip():
        return
    try:
        parsed = parse_pool_text(pool_text, database)
    except PoolParseError as exc:
        st.warning(f"Input check: {len(exc.errors)} issue(s) found. Fix these before building:")
        for error in exc.errors:
            st.caption("• " + error)
        return

    ignored = basic_ignored_count(parsed.warnings)
    detail = f" · {ignored} basic land card(s) ignored" if ignored else ""
    st.caption(f"✓ Input check: {parsed.finite_card_count} finite cards recognized{detail}.")


def render_confidence(builds) -> None:
    text = confidence_text(builds)
    if len(builds) < 2:
        st.info(text)
        return
    gap = builds[0].deck_score - builds[1].deck_score
    if gap <= 0.5:
        st.info("**Confidence: Essentially tied.** " + text.split("—", 1)[-1].strip())
    elif gap <= 1.2:
        st.info("**Confidence: Slight preference.** " + text.split("—", 1)[-1].strip())
    elif gap <= 2.4:
        st.success("**Confidence: Clear preference.** " + text.split("—", 1)[-1].strip())
    else:
        st.success("**Confidence: Strong preference.** " + text.split("—", 1)[-1].strip())


def render_change_list(lines: list[str], database: CardDatabase) -> None:
    if not lines:
        st.write("None")
        return

    items: list[str] = []
    for line in lines:
        match = re.match(r"^(\d+)x\s+(.+)$", line)
        if match:
            quantity, name = match.groups()
            hover = card_name_hover_html(name, database, IMAGE_DIR)
            items.append(f"<li>{html.escape(quantity)}x {hover}</li>")
        else:
            items.append(f"<li>{html.escape(line)}</li>")
    st.markdown('<ul class="change-list">' + "".join(items) + "</ul>", unsafe_allow_html=True)


def card_gallery_image_html(card: dict) -> str:
    thumbnail = html.escape(scryfall_image_url(card, "small"), quote=True)
    full_image = html.escape(scryfall_image_url(card, "normal"), quote=True)
    alt = html.escape(f"{card['name']} card image", quote=True)
    return (
        f'<a class="gallery-image-link" href="{full_image}" target="_blank" '
        f'aria-label="Open a larger image of {alt}">'
        f'<img class="gallery-image" src="{thumbnail}" alt="{alt}" loading="lazy">'
        "</a>"
    )


def render_card_gallery(cards: list[dict]) -> None:
    counts = st.session_state.get("pool_counts", {})
    cards_by_mana_value: dict[int, list[dict]] = {}
    for card in cards:
        cards_by_mana_value.setdefault(int(card.get("mana_value", 0)), []).append(card)

    for mana_value, mana_cards in cards_by_mana_value.items():
        label = "Nonbasic lands" if mana_value == 0 else f"Mana value {mana_value}"
        st.markdown(f'<div class="gallery-mv">{html.escape(label)}</div>', unsafe_allow_html=True)

        for start in range(0, len(mana_cards), 3):
            row = st.columns(3, gap="small")
            for column, card in zip(row, mana_cards[start : start + 3]):
                collector_number = str(card["collector_number"])
                quantity = counts.get(collector_number, 0)
                with column:
                    st.markdown(card_gallery_image_html(card), unsafe_allow_html=True)
                    st.markdown(
                        f'<div class="gallery-card-name">{html.escape(card["name"])}</div>',
                        unsafe_allow_html=True,
                    )
                    controls = st.columns([1, 0.82, 1], gap="small")
                    controls[0].button(
                        "−",
                        key=f"minus_{collector_number}",
                        help=f"Remove one {card['name']}",
                        disabled=quantity == 0,
                        on_click=change_card_count,
                        args=(collector_number, -1),
                        width="stretch",
                    )
                    controls[1].markdown(
                        f'<div class="gallery-quantity">{quantity}</div>',
                        unsafe_allow_html=True,
                    )
                    controls[2].button(
                        "+",
                        key=f"plus_{collector_number}",
                        help=f"Add one {card['name']}",
                        on_click=change_card_count,
                        args=(collector_number, 1),
                        width="stretch",
                    )


def render_selected_pool(database: CardDatabase) -> None:
    counts = st.session_state.get("pool_counts", {})
    chosen = selected_cards(counts, database.cards)
    total = sum(quantity for quantity, _ in chosen)
    parts = [
        '<div class="selected-pool-review">',
        f'<div class="selected-pool-title">Review selected cards — {total} total</div>',
    ]
    if not chosen:
        parts.append('<div class="selected-pool-empty">No cards selected yet.</div>')
    else:
        grouped = cards_by_group(database.cards)
        chosen_by_number = {
            str(card["collector_number"]): quantity for quantity, card in chosen
        }
        for group in POOL_GROUPS:
            lines = [
                f"{chosen_by_number[str(card['collector_number'])]}x "
                f"{html.escape(card['name'])}"
                for card in grouped[group]
                if str(card["collector_number"]) in chosen_by_number
            ]
            if lines:
                parts.append(
                    '<div class="selected-pool-group">'
                    f"<strong>{html.escape(group)}:</strong>"
                    + "".join(
                        f'<div class="selected-pool-card">{line}</div>' for line in lines
                    )
                    + "</div>"
                )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


@st.fragment
def render_gallery_entry(database: CardDatabase) -> None:
    """Render pool entry with fragment-only reruns for stable mobile scrolling."""
    counts = st.session_state["pool_counts"]
    pool_total = sum(counts.values())
    selected_unique = len(counts)
    st.markdown(
        f'<div class="pool-status">Pool total: {pool_total} cards · '
        f"{selected_unique} unique</div>",
        unsafe_allow_html=True,
    )

    build_col, clear_col = st.columns([2, 1])
    build_clicked = build_col.button(
        "Build Decks",
        type="primary",
        disabled=pool_total == 0,
        width="stretch",
        key="gallery_build_decks",
    )
    clear_col.button(
        "Clear Pool",
        on_click=clear_pool,
        width="stretch",
        key="gallery_clear_pool",
    )

    # Keep the complete review visible near the top instead of hiding it in an expander.
    render_selected_pool(database)

    grouped_cards = cards_by_group(database.cards)
    navigation_links = []
    for group in POOL_GROUPS:
        selected_in_group = sum(
            counts.get(str(card["collector_number"]), 0) for card in grouped_cards[group]
        )
        anchor = group.casefold().replace(" ", "-")
        navigation_links.append(
            f'<a class="pool-jump-link" href="#pool-group-{anchor}">'
            f"{html.escape(group)} · {selected_in_group}</a>"
        )
    st.markdown(
        '<nav class="pool-jump-nav" aria-label="Jump to colour group">'
        '<div class="pool-jump-label">Colour group — tap to jump</div>'
        '<div class="pool-jump-links">'
        + "".join(navigation_links)
        + "</div></nav>",
        unsafe_allow_html=True,
    )
    st.caption("Cards are sorted by mana value. Tap a card image to open a larger copy.")
    for group in POOL_GROUPS:
        anchor = group.casefold().replace(" ", "-")
        st.markdown(
            f'<div id="pool-group-{anchor}" class="gallery-group-anchor"></div>'
            f'<div class="gallery-group-title">{html.escape(group)}</div>',
            unsafe_allow_html=True,
        )
        render_card_gallery(grouped_cards[group])

    pool_text = counts_to_pool_text(st.session_state["pool_counts"], database.cards)
    st.session_state["pool_input"] = pool_text
    if build_clicked:
        build_results(pool_text)
        # Results live outside this fragment, so refresh the complete page only after building.
        st.rerun()


def render_build(build, placement: int, database: CardDatabase) -> None:
    st.subheader(f"#{placement} — {build.pair_name}")
    st.caption(f"{evaluation_label(build)} · {build.theme_name}")

    metric_items = (
        ("Deck score", f"{build.deck_score:.1f}/100"),
        ("Sealed rating avg", f"{build.draftsim_average:.2f}/5"),
        ("Spells / lands", f"{build.spell_count} / {build.land_count}"),
        ("Creatures", str(build.creature_count)),
        ("Interaction", str(build.interaction_count)),
    )
    metric_html = "".join(
        '<div class="metric-box">'
        f'<div class="metric-label">{html.escape(label)}</div>'
        f'<div class="metric-value">{html.escape(value)}</div>'
        "</div>"
        for label, value in metric_items
    )
    st.markdown(f'<div class="metric-grid">{metric_html}</div>', unsafe_allow_html=True)

    st.markdown("#### Decklist")
    st.caption("Tap a dotted card name to open its image. On a computer, you can also hover.")
    st.markdown(
        render_card_table_html(
            spell_rows(build),
            card_column="Card",
            database=database,
            image_dir=IMAGE_DIR,
            column_order=["Qty", "Card", "MV", "Sealed /5", "Sealed rank", "Splash"],
        ),
        unsafe_allow_html=True,
    )
    st.markdown("**Lands**")
    st.markdown(
        render_card_table_html(
            land_rows(build),
            card_column="Land",
            database=database,
            image_dir=IMAGE_DIR,
            column_order=["Qty", "Land", "Type"],
        ),
        unsafe_allow_html=True,
    )
    with st.expander("Copyable 40-card decklist"):
        st.code(decklist_text(build), language=None)

    with st.expander("Score breakdown, curve, and mana"):
        st.markdown("**Score breakdown**")
        st.dataframe(score_rows(build), hide_index=True, width="stretch")

        st.markdown("**Curve**")
        curve = curve_counts(build)
        st.dataframe(
            [{"Mana value": bucket, "Cards": count} for bucket, count in curve.items()],
            hide_index=True,
            width="stretch",
        )

        st.markdown("**Mana**")
        st.dataframe(mana_rows(build), hide_index=True, width="stretch")
        st.caption(f"Model land estimate: {build.score.ideal_land_count:.2f}; selected {build.land_count} lands.")

    st.markdown("#### Why this build")
    for note in color_structure_notes(build):
        st.write("• " + note)
    if build.score.notes:
        for note in build.score.notes:
            st.write("• " + note)

    added, removed = changes_rows(build)
    with st.expander("Changes vs. rating-only baseline"):
        if not added and not removed:
            st.write("No changes from the rating-only baseline.")
        else:
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**IN**")
                render_change_list(added, database)
            with c2:
                st.markdown("**OUT**")
                render_change_list(removed, database)


database = load_database()
valid_collector_numbers = {
    str(card["collector_number"])
    for card in database.cards
    if card.get("prerelease_eligible") and not card.get("is_basic_land")
}
if "pool_counts" not in st.session_state:
    saved_pool = st.query_params.get("pool")
    if isinstance(saved_pool, list):
        saved_pool = saved_pool[0] if saved_pool else None
    st.session_state["pool_counts"] = decode_counts(
        saved_pool,
        valid_collector_numbers=valid_collector_numbers,
    )
if "pool_input" not in st.session_state:
    st.session_state["pool_input"] = counts_to_pool_text(
        st.session_state["pool_counts"],
        database.cards,
    )

st.title("The Hobbit Sealed Optimizer")
st.caption("Enter your prerelease pool, then let the finalized engine compare the strongest builds.")

entry_mode = st.radio(
    "Pool entry method",
    ("Card gallery", "Paste a list"),
    horizontal=True,
    label_visibility="collapsed",
)

clicked = False
if entry_mode == "Card gallery":
    render_gallery_entry(database)
else:
    button_left, _ = st.columns([1, 3])
    button_left.button("Clear", on_click=clear_pool, width="stretch")
    pool_text = st.text_area(
        "Sealed pool",
        key="pool_input",
        height=310,
        placeholder="1 Smaug the Magnificent\n2 Pinecone Strike\n1 Thorin Oakenshield\n…",
        help="Accepted formats include '2 Card Name', '2x Card Name', or 'Card Name x2'. Basic lands are ignored because they are unlimited in Sealed.",
        on_change=pool_changed,
    )
    render_input_check(pool_text, database)
    build_col, _ = st.columns([1, 3])
    clicked = build_col.button("Build Decks", type="primary", width="stretch")

if clicked:
    build_results(pool_text)

if st.session_state.get("input_errors"):
    st.error("I couldn't read the pool. Fix the following line(s) and try again:")
    for error in st.session_state["input_errors"]:
        st.write("• " + error)

builds = st.session_state.get("build_results")
if builds:
    warnings = st.session_state.get("parse_warnings", [])
    finite_count = st.session_state.get("finite_card_count", 0)
    ignored = basic_ignored_count(warnings)
    ignored_text = f"; {ignored} basic land card(s) ignored" if ignored else ""
    st.success(f"Pool parsed successfully: {finite_count} finite cards recognized{ignored_text}.")

    st.divider()
    st.header("Top Builds")
    summary_cards = "".join(
        '<div class="build-summary-card">'
        f'<div class="build-summary-title">#{index} · {html.escape(build_short_code(build))} · '
        f'{html.escape(build.pair_name)}</div>'
        f'<div class="build-summary-score">{build.deck_score:.1f}/100</div>'
        f'<div class="build-summary-note">{html.escape(build.theme_name)} · '
        f'{build.spell_count} spells / {build.land_count} lands</div>'
        "</div>"
        for index, build in enumerate(builds, start=1)
    )
    st.markdown(
        f'<div class="build-summary-grid">{summary_cards}</div>',
        unsafe_allow_html=True,
    )

    render_confidence(builds)

    tab_labels = [f"#{index} {build_short_code(build)}" for index, build in enumerate(builds, start=1)]
    tabs = st.tabs(tab_labels)
    for index, (tab, build) in enumerate(zip(tabs, builds), start=1):
        with tab:
            render_build(build, index, database)

    st.divider()
    st.caption("Scores are recommendations, not guarantees. When the confidence indicator says builds are close, treat them as legitimate alternatives and use your own playstyle or matchup preferences as a tiebreaker.")
else:
    if entry_mode == "Card gallery":
        st.info("Use the **+** buttons to enter your cards, then tap **Build Decks**. Optimization can take about 15–45 seconds.")
    else:
        st.info("Paste a pool above and click **Build Decks**. Optimization can take about 15–45 seconds on a deeper pool.")
