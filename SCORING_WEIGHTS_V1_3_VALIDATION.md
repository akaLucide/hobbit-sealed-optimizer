# Scoring Weights v1.3 — Validation Report

## Status

**PASS**

## Final weight decision

The normal named-archetype / balanced profile changed from 40/15/15/10/10/10 to:

| Component | v1.2 | v1.3 |
| --- | ---: | ---: |
| Card Quality | 40% | 45% |
| Synergy | 15% | 10% |
| Curve | 15% | 15% |
| Removal | 10% | 10% |
| Creature Structure | 10% | 10% |
| Mana Consistency | 10% | 10% |

The weights sum to exactly 100%.

The genuine three-color Good Stuff profile remains unchanged at 45/5/15/15/10/10. That profile already suppresses named-archetype influence and assigns the extra five percentage points to interaction.

## Why no other weights changed

- Curve stays at 15% because a functional early game and manageable top end remain essential even when the pool contains individually powerful cards.
- Removal stays at 10% in the normal profile because individual removal strength is already reflected in Card Quality, while the separate component appropriately rewards deck-level interaction density. The Good Stuff profile retains its intentional 15% interaction weight.
- Creature Structure stays at 10% because its nonlinear score already rewards a healthy creature count and early deployment while penalizing genuinely weak structures.
- Mana Consistency stays at 10% because castability is also protected by splash thresholds, source floors, and genuine-three-color validity checks. Raising its percentage would duplicate those safeguards.

Changing any of these four percentages without a larger multi-pool calibration dataset would combine separate tuning questions and make the effect of the approved quality/synergy adjustment harder to isolate.

## Bundled sample comparison

Both versions optimized the identical bundled 72-card sample pool.

| Rank | v1.2 | v1.3 |
| ---: | --- | --- |
| 1 | BRG Three-Color — 78.3, named-theme profile | BRG Three-Color — 77.9, Good Stuff profile |
| 2 | WBR Three-Color — 77.3, Good Stuff | WBR Three-Color — 77.3, Good Stuff |
| 3 | UBR Three-Color — 77.1, Good Stuff | UBR Three-Color — 77.1, Good Stuff |

The top three color combinations and land counts remain unchanged. The intended behavioral difference appears inside BRG: the archetype-neutral Good Stuff build narrowly replaces the more synergy-focused version. The top-two gap changes from 1.0 to 0.6, and both remain a **Slight preference**.

## Automated validation

The suite verifies:

- exact v1.3 normal weights and a 100% total;
- exact unchanged Good Stuff weights;
- exact weighted-score arithmetic for both profiles;
- preservation of all 188 hybrid ratings and 11 manual overrides;
- every Adventure mana-value regression;
- legal 40-card construction and no invented copies;
- deterministic results;
- curve and 16/17/18-land behavior;
- splash and genuine-three-color reliability rules;
- confidence output and interface version labels;
- the reviewed v1.3 decision-logic hash manifest.

**Result: 48/48 tests passed.**
