# Phase 6B — 10-Pool Benchmark Re-run

## Purpose

Phase 6 identified that the optimizer's card choices inside a chosen color shell were usually strong, but whole-deck ranking sometimes:

1. gave named-archetype Synergy too much influence;
2. promoted genuine three-color decks on very small gains;
3. missed powerful archetype-neutral three-color "Good Stuff" decks.

Phase 6B changed the weights, added a Good Stuff evaluator, raised the genuine three-color promotion threshold, and tightened splash reliability. The same ten benchmark pools were then re-run.

Draftsim is used as a comparison point, **not as ground truth**.

## Phase 6B benchmark results

| Pool | Draftsim #1 | Phase 6B #1 | Phase 6B #2 | Gap #1→#2 | Note |
|---|---|---|---|---:|---|
| 1 | BR | **BR 75.64** | WR 75.49 | 0.15 | Exact #1 agreement; essentially tied internally |
| 2 | BR | **WR 76.12** | BR 75.93 | 0.19 | Same top two; essentially tied rather than marginal 3-color |
| 3 | WRG Good Stuff | **WR 75.64** | URG Good Stuff 74.84 | 0.80 | Good Stuff path activates, but prefers a different triple |
| 4 | WU | **UG 74.73** | WR 74.44 | 0.29 | Main remaining archetype-ranking disagreement |
| 5 | WU | **WU 75.23** | BG 73.58 | 1.65 | Exact #1 agreement |
| 6 | BR | **WR 76.65** | BR 75.79 | 0.86 | Same leading shells, slight ordering disagreement |
| 7 | WBG Good Stuff | **WR 75.95** | BG 74.76 | 1.19 | Draftsim's WBG is mana-greedy; optimizer stays simpler |
| 8 | WR | **BG 75.21** | BR 74.19 | 1.02 | BG/Ferocious remains a meaningful disagreement |
| 9 | WR | **WR 74.65** | BG 73.31 | 1.34 | Exact #1 agreement |
| 10 | BRG Good Stuff | **BRG Good Stuff 75.66** | WU 75.04 | 0.62 | New Good Stuff evaluator recovers Draftsim's top direction |

## Summary

- Exact #1 agreement with Draftsim improved from **2/10 in Phase 5 to 4/10 in Phase 6B**.
- Phase 6B's #1 recommendation appears within Draftsim's own Top 3 in **9/10 pools**.
- Several remaining disagreements are very close internally: Pools 1, 2, and 4 have gaps below 0.5 points.
- The major Phase 5 failure mode — marginal +0.x true three-color promotions — is removed by the +1.5 requirement.
- The new archetype-neutral Good Stuff profile successfully activates and recovers a strong BRG Good Stuff recommendation in Pool 10.
- The benchmark still contains legitimate strategic disagreements (especially Pools 4, 7, and 8), which is expected because Draftsim is not treated as authoritative.

## Why further tuning stopped here

Continuing to tune simply to maximize Draftsim agreement would risk overfitting the optimizer to Draftsim's Auto Build rather than improving actual Sealed reasoning. In particular, Draftsim sometimes accepts very greedy three-color mana bases that this optimizer deliberately penalizes more strongly.

Phase 6B therefore stops once the repeated, explainable Phase 6 problems were corrected while preserving independent judgment.

## Confidence calibration

The ten-pool re-run also supports displaying score gaps rather than implying that #1 is always decisively better:

- 0.0–0.5: **Essentially tied**
- 0.6–1.2: **Slight preference**
- 1.3–2.4: **Clear preference**
- 2.5+: **Strong preference**

This is now shown directly in the optimizer output.
