# The Hobbit Sealed Optimizer

This is the phone-ready prerelease build. It preserves the finalized engine and adds a visual pool-entry screen designed for an iPhone. Its card ratings use the standalone full-set reassessment and deliberately exclude the later second-LLM card-rating audit.

Keep older editions in separate folders. Do not combine files from different versions.

## Mobile pool entry

- All 188 finite prerelease cards are separated into White, Blue, Black, Red, Green, Multicolour, Colourless, and Lands.
- Every group is ordered by mana value, then card name.
- Three card images appear per row, with large minus and plus controls below each card.
- The pool total and unique-card count update after every tap.
- Selected quantities are automatically saved in the page URL and restored after a refresh or sleeping server reconnect.
- The original paste-a-list input remains available as a fallback.
- Gallery images and result card links use Scryfall's card-image CDN, so the hosted edition requires internet access.

## What changed in v2.1

- All 188 nonbasic cards use the source-led reassessment completed August 5, 2026.
- The reassessment uses Draftsim's live pick order, Casual Spike, and Card Game Base as three independent inputs, followed by a card-by-card Sealed review.
- Luc's six confirmed test-draft targets are preserved exactly.
- No rating or rationale from the other LLM audit affects the active dataset.
- All 188 ranks were recalculated by final rating descending, then collector number ascending.

Compared with v1.4, 110 ratings change: 93 increase, 17 decrease, and 78 remain unchanged. The final mean is 2.899 and the median is 2.9.

The frozen engine still reads `draftsim_rating` and `draftsim_rank` for compatibility. In v2.1, those fields contain the final source-led Sealed rating and rank; they do not represent Draftsim alone.

## Rating method

The evidence center uses:

- 40% Draftsim live pick order;
- 30% Casual Spike;
- 30% Card Game Base.

Draftsim's written review is used only as supporting context because it is not independent from Draftsim's pick order. Final card-by-card judgment uses:

- 30% standalone floor and replacement value;
- 25% immediate board, tempo, or card advantage;
- 15% Sealed inevitability and comeback potential;
- 15% castability, curve fit, and resilience;
- 10% flexibility;
- 5% capped synergy credit.

Synergy is deliberately capped because the optimizer separately awards 10% of total deck score to synergy.

## Six confirmed test-draft targets

| Card | Final |
|---|---:|
| Dáin's Company | 3.5 |
| Settle the Wreckage | 4.4 |
| Iron Hills Stalwart | 1.9 |
| Smaug, the Great Calamity // Spew Flame | 2.9 |
| Nighthowl Pursuer | 3.3 |
| Attercop | 2.7 |

Four already match the standalone reassessment. Smaug and Nighthowl are the only two explicit overrides of its recommendation.

## Scoring weights retained

Normal two-color, splash, and named-archetype builds still use:

- 45% Card Quality
- 10% Synergy
- 15% Curve
- 10% Removal
- 10% Creature Structure
- 10% Mana Consistency

The genuine three-color Good Stuff profile remains 45/5/15/15/10/10. No scoring formula, legality rule, land model, splash rule, or deck-search behavior changed in v2.1.

## Adventure behavior retained

Adventure cards use the main card's mana value for display, curve scoring, early-creature counts, land-count decisions, deck-search priorities, and mana-source requirements. The Adventure spell retains its separate cost for optional castability analysis.

## Streamlit Community Cloud deployment

1. Upload the contents of this folder to the root of a GitHub repository. `app.py`, `requirements.txt`, `hobbit_cards.json`, and the `optimizer` folder must be at the repository root.
2. Sign in at <https://share.streamlit.io> using that GitHub account.
3. Choose **Create app**, select the repository and `main` branch, and set the entrypoint to `app.py`.
4. Deploy the app. No secrets or environment variables are required.
5. Open the resulting `streamlit.app` address in Safari on the iPhone.
6. Use Safari's **Share → Add to Home Screen → Open as Web App → Add**.

Official deployment instructions: <https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app>

## Optional Windows setup

1. Extract the ZIP into its own folder.
2. Double-click `setup_app.bat` once while connected to the internet.
3. Wait for **SETUP COMPLETE**.
4. Double-click `run_app.bat` whenever you want to use the optimizer.
5. Paste your Sealed pool and click **Build Decks**.

Keep the black command window open while the browser app is running. Close one optimizer before opening another because editions normally use the same local Streamlit address.

## Included audit files

- `rating_source_comparison.xlsx` — the complete original 188-card reassessment workbook.
- `rating_source_comparison.csv` — the active v2.1 rating table, including the six confirmed targets.
- `SOURCE_LED_REASSESSMENT_V2_1_VALIDATION.md` — v2.1 validation and sample-pool comparison.
- Historical v1.1–v1.4 validation documents remain for traceability.

These remain expert prerelease judgments rather than gameplay-statistical ratings. They can be recalibrated after a meaningful gameplay sample becomes available.
