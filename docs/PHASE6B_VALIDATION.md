# Phase 6B Validation Report

## Status

**PASS**

## Changes validated

- Main Deck Score weights changed from 35/20/15/10/10/10 to **40/15/15/10/10/10**.
- Added separate genuine three-color **Good Stuff** scoring profile.
- Good Stuff profile ignores named WU/WR/UG/BR/BG theme bonuses while retaining generic synergies.
- Genuine three-color decks now require **+1.5 score** over the best contained simpler shell.
- Splash acceptance threshold increased.
- Early/late splash reliability floors increased.
- Effective-source requirements for splashes increased.
- Confidence indicator added.
- 16/17/18 lands, hybrid mana, Adventure handling, fixing, two-color builds, splashes, and genuine three-color support retained.

## Automated tests

**26 / 26 tests passed.**

The suite validates:

- 193-card database completeness;
- Draftsim rating/rank presence;
- parser aliases and Adventure names;
- basic-land handling;
- exact Phase 6B main weights;
- exact Good Stuff weights;
- correct weighted score calculation for both profiles;
- legal 40-card deck construction;
- no invented card copies;
- deterministic results;
- conservative splash requirements;
- double-pip splash rejection;
- 16-land low-curve behavior;
- 18-land top-heavy behavior;
- all ten three-color combinations;
- genuine three-color dependency requirements;
- source support for true three-color decks;
- +1.5 three-color promotion threshold;
- distinct splash vs. true-three-color labels;
- activation of the Good Stuff profile;
- confidence indicator rendering.

## Performance

After adding a second three-color evaluation path, screening was optimized so that:

1. all ten triples are screened under both profiles;
2. screening scores deterministic seeds without expensive hill climbing;
3. only the strongest candidates receive deeper refinement;
4. full mana optimization remains focused on finalists.

Observed benchmark runtimes in this environment were generally around **18–32 seconds per pool** after optimization. Actual Windows performance will vary.

## Benchmark validation

The same ten Phase 6 benchmark pools were re-run. See `PHASE6B_BENCHMARK.md` for the comparison.

Key outcome: Phase 6B corrected the repeated marginal-three-color issue and improved Draftsim top-choice agreement while maintaining independent mana and deck-quality judgment.
