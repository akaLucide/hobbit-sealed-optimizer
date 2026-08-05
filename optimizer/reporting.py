from __future__ import annotations

from collections import Counter

from .smart_builder import SmartBuildResult, three_color_dependency_counts
from .smart_scoring import GOOD_STUFF_WEIGHTS, PAIR_ARCHETYPE, WEIGHTS, effective_curve_value
from .mana import forced_off_color_pips


CURVE_ORDER = ["0", "1", "2", "3", "4", "5", "6+"]


def _curve(build: SmartBuildResult) -> Counter[str]:
    output: Counter[str] = Counter()
    for card in build.selected_spells:
        mv = effective_curve_value(card)
        output["6+" if mv >= 6 else str(max(0, mv))] += 1
    return output


def _group_spell_lines(build: SmartBuildResult) -> list[str]:
    groups: Counter[tuple[str, float, int, int, bool]] = Counter()
    for card in build.selected_spells:
        is_splash = bool(build.splash_color and card in build.splash_cards())
        key = (
            card["name"],
            float(card["draftsim_rating"]),
            int(card.get("draftsim_rank", 9999)),
            effective_curve_value(card),
            is_splash,
        )
        groups[key] += 1
    ordered = sorted(groups, key=lambda key: (key[3], key[2], key[0]))
    lines = []
    for name, rating, rank, mv, is_splash in ordered:
        splash = "  [SPLASH]" if is_splash else ""
        lines.append(
            f"    {groups[(name, rating, rank, mv, is_splash)]}x {name}  "
            f"[MV {mv}, Sealed {rating:.1f}/5, sealed rank #{rank}]{splash}"
        )
    return lines


def _land_lines(build: SmartBuildResult) -> list[str]:
    counts: Counter[str] = Counter(card["name"] for card in build.nonbasic_lands)
    counts.update(build.basic_lands)
    basics = {"Plains", "Island", "Swamp", "Mountain", "Forest"}
    return [
        f"    {qty}x {name}"
        for name, qty in sorted(counts.items(), key=lambda item: (item[0] not in basics, item[0]))
    ]


def _change_lines(build: SmartBuildResult) -> list[str]:
    added, removed = build.changes_from_baseline()
    if not added and not removed:
        return ["  Changes vs rating-only baseline: none"]

    def fmt(counter: Counter[str]) -> str:
        return ", ".join(f"{qty}x {name}" for name, qty in counter.items())

    lines = ["  Changes vs rating-only baseline:"]
    if added:
        lines.append("    IN : " + fmt(added))
    if removed:
        lines.append("    OUT: " + fmt(removed))
    return lines


def _color_structure_lines(build: SmartBuildResult) -> list[str]:
    if build.build_type == "three_color" and build.score:
        colors = tuple(build.colors)
        counts = three_color_dependency_counts(build.selected_spells, colors)
        lines = [f"  Three-color: genuine {build.color_code} main-color build (not a splash)"]
        lines.append(
            "    - Spells that truly require each color: "
            + "  ".join(f"{color}:{counts[color]}" for color in colors)
        )
        if build.two_color_reference_score is not None:
            gain = build.deck_score - build.two_color_reference_score
            lines.append(f"    - Improves the best contained simpler shell by {gain:+.1f} score")
        return lines

    if not build.splash_color or not build.score:
        return ["  Splash: none — two-color mana was better after the consistency check."]
    rel = dict(build.score.splash_reliability)
    eff = dict(build.score.effective_sources).get(build.splash_color, 0.0)
    lines = [f"  Splash: {build.splash_color} with ~{eff:.1f} effective sources"]
    if build.two_color_reference_score is not None:
        gain = build.deck_score - build.two_color_reference_score
        lines.append(f"    - Improves this base shell by {gain:+.1f} score vs staying two colors")
    for card in build.splash_cards():
        pips = forced_off_color_pips(card, build.base_pair, build.splash_color)
        lines.append(
            f"    - {card['name']}: {pips} forced {build.splash_color} pip(s), "
            f"~{rel.get(card['name'], 0.0) * 100:.0f}% on-curve color reliability"
        )
    return lines


def render_build(build: SmartBuildResult, placement: int | None = None) -> str:
    assert build.score is not None
    prefix = f"#{placement} — " if placement is not None else ""
    components = build.score.component_dict()
    weights = GOOD_STUFF_WEIGHTS if build.evaluation_profile == "good_stuff" else WEIGHTS
    code_suffix = "" if build.build_type == "three_color" else f" ({build.color_code})"
    lines = [
        f"{prefix}{build.pair_name}{code_suffix}",
        f"  DECK SCORE: {build.deck_score:.1f}/100",
        f"  Evaluation: {'Good Stuff (archetype-neutral)' if build.evaluation_profile == 'good_stuff' else 'Named-archetype / balanced'}",
        f"  Primary plan: {build.theme_name}",
        f"  Deck composition: {build.spell_count} spells + {build.land_count} lands = 40 cards",
        f"  Land-count estimate: {build.land_count} chosen; model ideal ~{build.score.ideal_land_count:.2f}",
        "  Score breakdown:",
        f"    Card Quality      {components['card_quality']:5.1f}  x {weights['card_quality']:.0%}",
        f"    Synergy           {components['synergy']:5.1f}  x {weights['synergy']:.0%}",
        f"    Curve             {components['curve']:5.1f}  x {weights['curve']:.0%}",
        f"    Removal           {components['removal']:5.1f}  x {weights['removal']:.0%}",
        f"    Creatures         {components['creatures']:5.1f}  x {weights['creatures']:.0%}",
        f"    Mana Consistency  {components['mana_consistency']:5.1f}  x {weights['mana_consistency']:.0%}",
        f"  Source-led Sealed ratings: {build.draftsim_total:.1f} total | {build.draftsim_average:.2f}/5 average",
        f"  Structure: {build.creature_count} creatures | {build.interaction_count} interaction cards",
    ]

    curve = _curve(build)
    curve_bits = [f"{bucket}:{curve.get(bucket, 0)}" for bucket in CURVE_ORDER if curve.get(bucket, 0)]
    lines.append("  Curve: " + "  ".join(curve_bits))

    demand = dict(build.score.colored_demand)
    lands = dict(build.score.land_sources)
    effective = dict(build.score.effective_sources)
    lines.append(
        "  Mana demand / sources: "
        + "  ".join(
            f"{color}:{demand.get(color, 0):.1f} pips / {lands.get(color, 0):.0f} land / {effective.get(color, 0):.1f} effective"
            for color in build.colors
        )
    )
    lines.extend(_color_structure_lines(build))

    if build.score.notes:
        lines.append("  Key diagnostics:")
        for note in build.score.notes:
            lines.append("    - " + note)
    lines.extend(_change_lines(build))
    lines.extend(["", f"  SPELLS ({build.spell_count})"])
    lines.extend(_group_spell_lines(build))
    lines.extend(["", f"  LANDS ({build.land_count})"])
    lines.extend(_land_lines(build))
    return "\n".join(lines)


def _confidence_label(gap: float) -> str:
    if gap <= 0.5:
        return "Essentially tied"
    if gap <= 1.2:
        return "Slight preference"
    if gap <= 2.4:
        return "Clear preference"
    return "Strong preference"


def render_summary(builds: list[SmartBuildResult], finite_pool_count: int) -> str:
    lines = [
        "THE HOBBIT SEALED OPTIMIZER",
        "=" * 70,
        f"Finite cards entered: {finite_pool_count}",
        "Ranking rule: optimize the full 40-card deck, including 16/17/18 lands, splashes, and genuine three-color decks.",
        "Main weights: 45% Quality | 10% Synergy | 15% Curve | 10% Removal | 10% Creatures | 10% Mana",
        "Two colors and 17 lands remain the defaults; genuine three-color decks must clear a stronger improvement threshold.",
        "",
    ]
    if not builds:
        lines.append("No shell could produce a legal 40-card deck.")
        return "\n".join(lines)

    lines.append("TOP BUILDS")
    for index, build in enumerate(builds, start=1):
        if build.build_type == "three_color":
            short = build.color_code
        elif build.splash_color:
            short = f"{build.pair_code}+{build.splash_color}"
        else:
            short = build.pair_code
        profile = " [Good Stuff]" if build.evaluation_profile == "good_stuff" else ""
        lines.append(
            f"  #{index}: {short:<5}  {build.pair_name:<30}  {build.deck_score:5.1f}/100  "
            f"({build.spell_count}/{build.land_count}, Sealed avg {build.draftsim_average:.2f}/5){profile}"
        )

    if len(builds) >= 2:
        gap = builds[0].deck_score - builds[1].deck_score
        lines.extend([
            "",
            f"CONFIDENCE: {_confidence_label(gap)} — #{1} leads #{2} by {gap:.1f} points.",
        ])

    for index, build in enumerate(builds, start=1):
        lines.extend(["", "-" * 78, "", render_build(build, placement=index)])
    return "\n".join(lines)
