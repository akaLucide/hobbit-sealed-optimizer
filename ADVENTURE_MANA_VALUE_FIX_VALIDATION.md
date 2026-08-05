# Adventure Mana-Value Correction — Validation Report

## Purpose

Version 1.1 corrects the curve treatment of Adventure cards. The engine previously used the cheaper of the main card and Adventure spell as an "effective" mana value. That value appeared in the interface and also fed curve scoring, early-creature counts, land-count estimates, search priorities, and some three-color source checks.

## Correct behavior

- The main card's `mana_value` is the card's displayed and curve mana value.
- The Adventure spell's separate mana cost and mana value are used only while evaluating that optional Adventure functionality.
- Adventure color accessibility and its 25%-weighted mana-consistency contribution remain intact.
- Independent Sealed card ratings and ranks are unchanged.

## Regression coverage

The automated checks verify that:

- all 17 HOB Adventure cards use their main-card mana value in both smart and baseline curve helpers;
- a four-mana creature with a one-mana Adventure displays in the MV 4 bucket;
- a synthetic six-mana creature with a one-mana Adventure is treated as top end by Curve scoring;
- the same synthetic card drives the land-count model toward 18 lands rather than appearing to be a one-drop;
- the original parser, deck legality, scoring, splash, three-color, interface, card-preview, and rating-source tests still pass.

## Final result

- Automated suite: **48/48 tests passed**.
- Sample-pool smoke test: three legal 40-card recommendations produced.
- Top sample result: **URG Three-Color, 78.0/100**, with UBR Three-Color 0.6 points behind.
