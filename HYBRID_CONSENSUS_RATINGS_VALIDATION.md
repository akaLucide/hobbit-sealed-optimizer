# Hybrid Consensus Ratings Edition v1.2 — Validation Report

## Purpose

Version 1.2 makes the reviewed hybrid dataset the optimizer's active Card Quality source. It adopts 177 external consensus scores and applies Luc's 11 manually chosen final scores. The corrected v1.1 Adventure mana-value model remains in place.

## Rating coverage

- Nonbasic HOB cards: 188
- External assessment scores: 188/188
- Final hybrid scores: 188/188
- Final ranks: complete and unique from 1 through 188
- Final rank order: score descending, then collector number ascending
- Manual overrides: exactly 11
- External scores adopted unchanged: exactly 177
- Mean final rating: 2.783
- Median final rating: 2.8
- Cards rated 4.0 or higher: 14
- Changes versus prior independent assessment: 67 upgrades, 84 downgrades, 37 unchanged
- Changes versus external assessment: 8 upgrades and 3 downgrades, matching the 11 manual decisions
- Basics: unrated because they are unlimited in Sealed

## Active and retained data

The engine actively uses:

- `hybrid_sealed_rating_5`
- `hybrid_sealed_rank`

For compatibility with the validated builder, those values are copied into `draftsim_rating` and `draftsim_rank`. The optimizer modules continue to read only the compatibility fields.

Every nonbasic card also retains the original Draftsim pick order, Draftsim Limited review, prior independent Sealed assessment, external consensus assessment, component-source values, rationales, and the manual-override flag.

## Manual decisions verified

| Card | Prior independent | External | Final |
| --- | ---: | ---: | ---: |
| The Mountain-king's Return | 3.6 | 2.9 | 3.4 |
| Long Lake Nuisance | 2.8 | 2.3 | 2.4 |
| Ravenhill Flock | 2.2 | 2.7 | 2.5 |
| Crude Bent Blade | 3.0 | 2.3 | 2.5 |
| Gollum, Silent Slinker // Meager Meal | 2.8 | 2.3 | 2.5 |
| The Misty Mountains Cold | 3.3 | 2.8 | 3.3 |
| Misty Mountains Raider | 3.3 | 2.8 | 3.1 |
| Thorin, Mountain-king | 3.3 | 3.8 | 3.6 |
| Nasty Little Rabbit | 2.4 | 2.9 | 2.8 |
| Thranduil, Sindarin Liege // Silvan Rally | 4.0 | 3.4 | 3.6 |
| Sting, Bilbo's Sword | 3.6 | 2.4 | 2.6 |

## Decision-logic preservation

The v1.2 rating update does not change deck construction or scoring logic. The maintenance hash manifest confirms that the validated core modules still match the v1.1 Adventure-corrected build.

The Adventure regression suite confirms that all 17 Adventure cards use the main card's mana value for display, curve scoring, search, and land-count analysis while keeping the Adventure spell's cost for separate optional-functionality checks.

## Automated checks

The packaged test suite verifies:

- complete independent, external, and hybrid datasets;
- exact application of all 11 manual decisions;
- adoption of the external assessment for the other 177 cards;
- unique monotonic final ranks from 1 through 188;
- exact agreement between active hybrid values and compatibility aliases;
- preservation of source ratings and rationales;
- all Adventure mana-value regressions;
- all original parser, scoring, synergy, curve, removal, creature, mana, splash, land-count, three-color, confidence, preview, and interface behavior;
- decision-logic module hashes.

**Result: 48/48 tests passed.**

## Runtime smoke test

The packaged CLI optimized the included 72-card sample pool and produced three legal 40-card recommendations:

| Rank | Build | Score | Spells / lands | Hybrid rating average |
| ---: | --- | ---: | ---: | ---: |
| 1 | BRG Three-Color | 78.3 | 22 / 18 | 3.15 |
| 2 | WBR Three-Color | 77.3 | 23 / 17 | 3.07 |
| 3 | UBR Three-Color | 77.1 | 22 / 18 | 3.09 |

The top build leads the second by 1.0 point, which the interface correctly labels as a slight preference.

## Workbook validation

The packaged comparison workbook contains Summary, Final Ratings, Manual Decisions, Source Detail, and Methodology sheets. Formula inspection found no errors, and every sheet passed a visual render review.
