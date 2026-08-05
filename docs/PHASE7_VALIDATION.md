# Phase 7 Validation Report

## Result

**PASS**

Phase 7 adds a Streamlit browser interface while preserving the Phase 6B benchmark-calibrated optimizer backend.

## Backend preservation

The existing Phase 6B backend files were byte-compared against the Phase 7 package:

- `optimizer/__init__.py`
- `optimizer/baseline_builder.py`
- `optimizer/card_database.py`
- `optimizer/mana.py`
- `optimizer/pool_parser.py`
- `optimizer/reporting.py`
- `optimizer/smart_builder.py`
- `optimizer/smart_scoring.py`
- `hobbit_cards.json`

All were unchanged.

The Phase 6B command-line optimizer and the Phase 7 package's retained command-line optimizer were also run against the same bundled sample pool. Their complete Top 3 terminal output was identical.

## Automated tests

**31 / 31 passed.**

This consists of:

- all 26 existing Phase 6B backend tests;
- 5 new Phase 7 interface/helper tests.

The new tests verify:

- confidence labels;
- UI spell/land/curve rows reconcile to the full deck;
- copyable decklists contain exactly 40 cards;
- first-time setup and app launcher files exist and call the expected commands;
- the Streamlit app is connected to `SmartBuilder` and `parse_pool_text` rather than duplicating optimizer logic.

## Static validation

`app.py` and `optimizer/ui_helpers.py` compile successfully with Python.

## Streamlit compatibility

The app uses basic stable Streamlit APIs (`st.text_area`, `st.button`, `st.spinner`, `st.metric`, `st.tabs`, `st.dataframe`, `st.expander`, and session state). Streamlit's current documentation lists Python 3.10 through Python 3.14 as supported, which includes the Python 3.14 installation being used for this project.

The execution environment used to package this project cannot access the public Python package index, so the actual Streamlit package could not be installed and a live browser server could not be launched here. The included `setup_app.bat` performs that one-time installation on the user's Windows computer.

## Phase 7 files

- `app.py` — local browser interface.
- `optimizer/ui_helpers.py` — presentation-only transformations of validated build results.
- `setup_app.bat` — one-time Streamlit installation.
- `run_app.bat` — everyday app launcher.
- `requirements.txt` — Streamlit dependency.
- `README.md` — first-time and everyday-use instructions.
- `tests/test_phase7.py` — interface/helper validation.

The legacy `run_pool.bat` and `run_optimizer.py` remain available as a backup command-line workflow.
