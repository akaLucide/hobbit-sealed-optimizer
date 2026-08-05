# Source-Led Reassessment v2.1 — Validation Report

## Scope

Version 2.1 replaces v1.4's active rating layer with the standalone full 188-card reassessment. The later second-LLM audit and v2.0 manual hybrid adjudications are not used.

The update changes rating data, ranks, labels, and audit documentation only. Deck legality, the 16/17/18-land model, splash rules, mana-source calculations, curve treatment, search behavior, and decision logic remain unchanged.

## Rating method

The source evidence center uses 40% Draftsim live pick order, 30% Casual Spike, and 30% Card Game Base. Draftsim's written review is supporting context rather than an independent fourth source.

Final card judgment uses standalone floor, immediate board/tempo/card advantage, Sealed inevitability, castability and curve fit, flexibility, and capped synergy credit. Synergy is capped because the optimizer separately assigns 10% of normal deck score to synergy.

## Final rating set

- Nonbasic cards: 188
- Standalone source-led values used directly: 182
- User-confirmed test-draft targets: 6
- Confirmed targets that already match the reassessment: 4
- Confirmed targets that override the reassessment: 2
- Other-LLM ratings used: 0

Compared with v1.4:

- Ratings changed: 110
- Ratings raised: 93
- Ratings lowered: 17
- Ratings retained: 78
- Mean / median: 2.899 / 2.9
- Exact matches with Draftsim live: 52
- Correlation with Draftsim live: 0.934

## Six confirmed targets

| Card | Source-led review | Final v2.1 |
|---|---:|---:|
| Dáin's Company | 3.5 | 3.5 |
| Settle the Wreckage | 4.4 | 4.4 |
| Iron Hills Stalwart | 1.9 | 1.9 |
| Smaug, the Great Calamity // Spew Flame | 3.0 | 2.9 |
| Nighthowl Pursuer | 3.2 | 3.3 |
| Attercop | 2.7 | 2.7 |

## Scoring profiles retained

Normal two-color, splash, and named-archetype builds remain 45% Card Quality, 10% Synergy, 15% Curve, 10% Removal, 10% Creature Structure, and 10% Mana Consistency.

The genuine three-color Good Stuff profile remains 45/5/15/15/10/10.

## Regression suite

The project passes 50/50 tests covering:

- all 188 active ratings and deterministic ranks;
- exact source-led and six-target mapping;
- historical v1.2–v1.4 audit fields;
- all 17 Adventure main-card mana-value cases;
- 16/17/18-land selection;
- legal two-color, splash, and genuine three-color builds;
- normal and Good Stuff scoring weights;
- deterministic deck generation and 40-card legality;
- parser, interface, launcher, and cached-preview behavior;
- unchanged reviewed decision-logic hashes.

## Identical bundled pool

Versions 1.4, the discarded hybrid 2.0, and source-led 2.1 optimized the same 72-card sample pool.

| Rank | v1.4 | Hybrid v2.0 | Source-led v2.1 |
|---:|---|---|---|
| 1 | BRG — 78.4 | BRG — 79.1 | BRG — 79.0 |
| 2 | WBR — 78.1 | WBR — 78.3 | WBR — 78.3 |
| 3 | UBR — 77.9 | WUR — 78.3 | UBR — 78.2 |

The source-led edition keeps v1.4's BRG/WBR/UBR ordering while increasing the top build's score. BRG remains a legal 22-spell/18-land Good Stuff deck. Its 0.6-point lead over WBR produces a **Slight preference** confidence label.

## Audit files

`rating_source_comparison.xlsx` is the unchanged, previously validated full reassessment workbook. `rating_source_comparison.csv` records the active v2.1 value, final rank, source-led recommendation, confidence, rationale, and six user-target flags for every nonbasic card.

## Result

Version 2.1 faithfully implements the standalone reassessment requested by the user. The only deviations from that reassessment are Smaug at 2.9 and Nighthowl Pursuer at 3.3, both explicitly preserved from the user's confirmed test-draft targets.
