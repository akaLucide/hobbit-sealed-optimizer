from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from optimizer import CardDatabase, PoolParseError, SmartBuilder, parse_pool_text
from optimizer.reporting import render_summary
from optimizer.smart_scoring import GOOD_STUFF_WEIGHTS, WEIGHTS


ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "hobbit_cards.json"
DEFAULT_POOL = ROOT / "pool.txt"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build HOB Sealed decks with The Hobbit Sealed Optimizer."
    )
    parser.add_argument(
        "pool_file",
        nargs="?",
        default=str(DEFAULT_POOL),
        help="Text file containing your pool (default: pool.txt next to this script).",
    )
    parser.add_argument("--top", type=int, default=3, help="Number of builds to show (default: 3).")
    parser.add_argument("--json", dest="json_output", help="Optional path to save build results as JSON.")
    parser.add_argument(
        "--all-builds", "--all-pairs", dest="all_builds", action="store_true",
        help="Show every viable two-color, splash, and accepted three-color build.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.top < 1:
        print("--top must be at least 1.", file=sys.stderr)
        return 2

    pool_path = Path(args.pool_file)
    if not pool_path.exists():
        print(f"Pool file not found: {pool_path}", file=sys.stderr)
        return 2

    database = CardDatabase(DEFAULT_DB)
    try:
        parsed = parse_pool_text(pool_path.read_text(encoding="utf-8"), database)
    except PoolParseError as exc:
        print("POOL INPUT ERROR", file=sys.stderr)
        for error in exc.errors:
            print(f"  - {error}", file=sys.stderr)
        return 2

    for warning in parsed.warnings:
        print(f"Warning: {warning}", file=sys.stderr)

    builder = SmartBuilder(database)
    all_results = builder.build_all(parsed.counts)
    valid_results = [result for result in all_results if result.valid]
    shown = valid_results if args.all_builds else valid_results[: args.top]

    print(render_summary(shown, parsed.finite_card_count))

    if args.json_output:
        out_path = Path(args.json_output)
        payload = {
            "phase": "6b-source-led-reassessment-v2.1",
            "rating_source": "Standalone 188-card source-led reassessment plus six user-confirmed test-draft targets dated 2026-08-05; no second-LLM ratings used",
            "mana_value_model": "Main-card mana value for curve; Adventure cost modeled separately as optional functionality",
            "weights": WEIGHTS,
            "good_stuff_weights": GOOD_STUFF_WEIGHTS,
            "pool_file": str(pool_path),
            "finite_pool_count": parsed.finite_card_count,
            "builds": [result.to_dict() for result in shown],
        }
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nSaved JSON results to: {out_path}")

    invalid = [result for result in all_results if not result.valid]
    if invalid:
        print("\nBase pairs skipped because even an 18-land deck lacked 22 castable spells:", file=sys.stderr)
        for result in invalid:
            print(f"  {result.pair_code}: {result.invalid_reason}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
