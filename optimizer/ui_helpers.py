from __future__ import annotations

from collections import Counter
from typing import Any

from .mana import forced_off_color_pips
from .smart_builder import SmartBuildResult, three_color_dependency_counts
from .smart_scoring import GOOD_STUFF_WEIGHTS, WEIGHTS, effective_curve_value


COLOR_NAMES = {
    "W": "White",
    "U": "Blue",
    "B": "Black",
    "R": "Red",
    "G": "Green",
}

CURVE_BUCKETS = ("1", "2", "3", "4", "5", "6+")


def confidence_label(gap: float) -> str:
    if gap <= 0.5:
        return "Essentially tied"
    if gap <= 1.2:
        return "Slight preference"
    if gap <= 2.4:
        return "Clear preference"
    return "Strong preference"


def confidence_text(builds: list[SmartBuildResult]) -> str:
    if len(builds) < 2:
        return "Only one viable build was found."
    gap = builds[0].deck_score - builds[1].deck_score
    return f"{confidence_label(gap)} — #1 leads #2 by {gap:.1f} points."


def evaluation_label(build: SmartBuildResult) -> str:
    return "Good Stuff (archetype-neutral)" if build.evaluation_profile == "good_stuff" else "Named-archetype / balanced"


def build_short_code(build: SmartBuildResult) -> str:
    if build.build_type == "three_color":
        return build.color_code
    if build.splash_color:
        return f"{build.pair_code}+{build.splash_color}"
    return build.pair_code


def curve_counts(build: SmartBuildResult) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for card in build.selected_spells:
        mv = effective_curve_value(card)
        bucket = "6+" if mv >= 6 else str(max(1, mv))
        counts[bucket] += 1
    return {bucket: counts.get(bucket, 0) for bucket in CURVE_BUCKETS}


def score_rows(build: SmartBuildResult) -> list[dict[str, Any]]:
    assert build.score is not None
    components = build.score.component_dict()
    weights = GOOD_STUFF_WEIGHTS if build.evaluation_profile == "good_stuff" else WEIGHTS
    labels = (
        ("Card Quality", "card_quality"),
        ("Synergy", "synergy"),
        ("Curve", "curve"),
        ("Removal", "removal"),
        ("Creatures", "creatures"),
        ("Mana Consistency", "mana_consistency"),
    )
    return [
        {
            "Category": label,
            "Score": round(float(components[key]), 1),
            "Weight": f"{weights[key] * 100:.0f}%",
            "Contribution": round(float(components[key]) * float(weights[key]), 1),
        }
        for label, key in labels
    ]


def spell_rows(build: SmartBuildResult) -> list[dict[str, Any]]:
    grouped: Counter[tuple[str, int, float, int, bool]] = Counter()
    splash_names = Counter(card["name"] for card in build.splash_cards())
    for card in build.selected_spells:
        name = card["name"]
        mv = effective_curve_value(card)
        rating = float(card.get("draftsim_rating") or 0.0)
        rank = int(card.get("draftsim_rank") or 9999)
        is_splash = splash_names[name] > 0
        grouped[(name, mv, rating, rank, is_splash)] += 1
        if is_splash:
            splash_names[name] -= 1

    rows = []
    for (name, mv, rating, rank, is_splash), qty in sorted(grouped.items(), key=lambda item: (item[0][1], item[0][3], item[0][0])):
        rows.append(
            {
                "Qty": qty,
                "Card": name,
                "MV": mv,
                "Sealed /5": round(rating, 1),
                "Sealed rank": rank,
                "Splash": "Yes" if is_splash else "",
            }
        )
    return rows


def land_rows(build: SmartBuildResult) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter(card["name"] for card in build.nonbasic_lands)
    counts.update(build.basic_lands)
    basics = {"Plains", "Island", "Swamp", "Mountain", "Forest"}
    return [
        {"Qty": qty, "Land": name, "Type": "Basic" if name in basics else "Nonbasic"}
        for name, qty in sorted(counts.items(), key=lambda item: (item[0] not in basics, item[0]))
    ]


def mana_rows(build: SmartBuildResult) -> list[dict[str, Any]]:
    assert build.score is not None
    demand = dict(build.score.colored_demand)
    lands = dict(build.score.land_sources)
    effective = dict(build.score.effective_sources)
    return [
        {
            "Color": f"{color} — {COLOR_NAMES.get(color, color)}",
            "Pip demand": round(float(demand.get(color, 0.0)), 1),
            "Land sources": round(float(lands.get(color, 0.0)), 1),
            "Effective sources": round(float(effective.get(color, 0.0)), 1),
        }
        for color in build.colors
    ]


def color_structure_notes(build: SmartBuildResult) -> list[str]:
    assert build.score is not None
    if build.build_type == "three_color":
        counts = three_color_dependency_counts(build.selected_spells, tuple(build.colors))
        notes = [
            f"Genuine {build.color_code} three-color deck: "
            + ", ".join(f"{color} is required by {counts[color]} spells" for color in build.colors)
            + "."
        ]
        if build.two_color_reference_score is not None:
            notes.append(
                f"It improves its best contained simpler shell by {build.deck_score - build.two_color_reference_score:+.1f} points."
            )
        return notes

    if build.splash_color:
        effective = float(dict(build.score.effective_sources).get(build.splash_color, 0.0))
        notes = [f"{build.splash_color} splash with about {effective:.1f} effective sources."]
        if build.two_color_reference_score is not None:
            notes.append(
                f"The splash improves this base shell by {build.deck_score - build.two_color_reference_score:+.1f} points."
            )
        reliability = dict(build.score.splash_reliability)
        for card in build.splash_cards():
            pips = forced_off_color_pips(card, build.base_pair, build.splash_color)
            notes.append(
                f"{card['name']}: {pips} forced {build.splash_color} pip(s), "
                f"about {reliability.get(card['name'], 0.0) * 100:.0f}% on-curve color reliability."
            )
        return notes

    return ["Two-color mana was preferred after the consistency check."]


def changes_rows(build: SmartBuildResult) -> tuple[list[str], list[str]]:
    added, removed = build.changes_from_baseline()
    added_lines = [f"{qty}x {name}" for name, qty in added.items()]
    removed_lines = [f"{qty}x {name}" for name, qty in removed.items()]
    return added_lines, removed_lines


def decklist_text(build: SmartBuildResult) -> str:
    spell_counts: Counter[str] = Counter(card["name"] for card in build.selected_spells)
    land_counts: Counter[str] = Counter(card["name"] for card in build.nonbasic_lands)
    land_counts.update(build.basic_lands)

    spell_order = sorted(
        spell_counts,
        key=lambda name: (
            min(effective_curve_value(card) for card in build.selected_spells if card["name"] == name),
            min(int(card.get("draftsim_rank") or 9999) for card in build.selected_spells if card["name"] == name),
            name,
        ),
    )
    basics = {"Plains", "Island", "Swamp", "Mountain", "Forest"}
    land_order = sorted(land_counts, key=lambda name: (name not in basics, name))

    lines = [f"{spell_counts[name]} {name}" for name in spell_order]
    lines.append("")
    lines.extend(f"{land_counts[name]} {name}" for name in land_order)
    return "\n".join(lines)
