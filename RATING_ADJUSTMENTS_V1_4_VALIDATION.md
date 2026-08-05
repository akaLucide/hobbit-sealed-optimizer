# Rating Adjustments v1.4 — Validation Report

## Status

**PASS**

## Applied change set

Version 1.4 uses the v1.3 hybrid ratings as its baseline and applies exactly 44 user-reviewed adjustments from sealed test-draft comparisons.

- Adjusted cards: 44
- Unlisted v1.3 ratings retained: 144
- Upgrades: 32
- Downgrades: 12
- Iron Hills Stalwart duplicate resolved at: 2.1
- Final ranks: complete and unique from 1 through 188
- Rank order: rating descending, then collector number ascending

Final distribution:

- Mean rating: 2.818
- Median rating: 2.8
- Cards rated 4.0 or higher: 14

## Preserved behavior

No optimizer decision logic changed in v1.4. The v1.3 maintenance hash remains valid for every reviewed scoring and deck-construction module.

The following are retained:

- 45% Card Quality / 10% Synergy normal scoring weights
- 45/5/15/15/10/10 three-color Good Stuff profile
- Adventure main-card mana-value correction
- curve, removal, creature, and mana component formulas
- 16/17/18-land analysis
- splash and genuine-three-color reliability gates
- +1.5 genuine three-color promotion requirement
- interface, confidence, and local card-preview behavior

## Automated validation

The suite verifies:

- every one of the 44 exact before/after values;
- retention of all 144 unlisted v1.3 ratings;
- recalculated ranks for all 188 nonbasic cards;
- exact agreement between the final hybrid fields and engine compatibility aliases;
- preservation of the original 11 v1.2 manual-decision flags;
- all 17 Adventure cards and extreme Adventure curve/land regressions;
- deterministic, legal 40-card deck construction;
- no invented card copies;
- complete parser, scoring, splash, mana, curve, land, confidence, preview, and interface behavior;
- unchanged decision-logic hashes.

**Result: 49/49 tests passed.**

## Bundled sample comparison

Versions 1.3 and 1.4 optimized the identical bundled 72-card sample pool.

| Rank | v1.3 | v1.4 |
| ---: | --- | --- |
| 1 | BRG Three-Color — 77.9 | BRG Three-Color — 78.4 |
| 2 | WBR Three-Color — 77.3 | WBR Three-Color — 78.1 |
| 3 | UBR Three-Color — 77.1 | UBR Three-Color — 77.9 |

The top three color combinations and land counts remain unchanged. The v1.4 ratings alter several card selections within those shells and narrow the top-two gap from 0.6 to 0.3, changing the confidence label from **Slight preference** to **Essentially tied**.

## Workbook validation

The packaged comparison workbook contains Summary, Final Ratings, Manual Decisions, Source Detail, and Methodology sheets. It exposes the v1.3 baseline and final v1.4 value for every card, with a dedicated 44-change table. Formula inspection found no errors, and every sheet passed visual render review.
