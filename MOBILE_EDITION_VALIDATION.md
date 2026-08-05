# Mobile Edition Validation

Validated: August 6, 2026

## Scope

This edition changes only the Streamlit interface, card-image delivery, deployment dependency pin, and mobile pool-entry helpers. The finalized v2.1 card ratings and deck-building engine remain frozen.

## Pool-entry validation

- 188/188 finite prerelease cards appear exactly once.
- Basic lands are excluded because the optimizer supplies them without limit.
- Physical sorting groups contain:
  - White: 29
  - Blue: 29
  - Black: 28
  - Red: 29
  - Green: 28
  - Multicolour: 26
  - Colourless: 11
  - Lands: 8
- Cards sort by mana value, then alphabetically inside each group.
- Quantity controls generate the same canonical pool text accepted by the original parser.
- Compact URL state round-trips valid quantities and rejects unknown collector numbers or nonpositive values.

## Streamlit interaction validation

Tested with Streamlit 1.61.1 using its application-testing framework:

- Gallery opens as the default input mode without exceptions.
- A saved pool in the page URL restores into the gallery and canonical pool text.
- Plus and minus controls update the quantity, pool total, parser text, and URL state.
- Clear Pool removes all quantities and the saved URL parameter.
- Paste-a-list mode remains operational.
- The bundled 72-card sample runs through the full app and returns:
  1. BRG — Three-Color: 79.0
  2. WBR — Three-Color: 78.3
  3. UBR — Three-Color: 78.2

## Regression validation

- 54/54 packaged unit and regression tests pass.
- `hobbit_cards.json` is byte-identical to the frozen final edition.
- `optimizer/smart_builder.py` is byte-identical to the frozen final edition.
- `optimizer/smart_scoring.py` is byte-identical to the frozen final edition.
- The sample recommendations and scores are unchanged.

## Deployment assumptions

- The hosted app requires internet access.
- Streamlit Community Cloud runs the optimizer; the user's home computer is not involved.
- Card thumbnails and enlarged images load from Scryfall's card-image CDN in the phone browser.
