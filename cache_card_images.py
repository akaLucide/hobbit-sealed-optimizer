from __future__ import annotations

import argparse
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from optimizer.card_database import CardDatabase
from optimizer.card_previews import (
    cached_image_count,
    card_image_path,
    scryfall_normal_image_url,
)


ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "hobbit_cards.json"
IMAGE_DIR = ROOT / "static" / "card_images"
USER_AGENT = "Hobbit-Sealed-Optimizer/1.0 (local personal-use card preview cache)"


def download_image(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "image/jpeg,image/*;q=0.9,*/*;q=0.8",
        },
    )
    temporary = destination.with_suffix(destination.suffix + ".part")
    try:
        with urllib.request.urlopen(request, timeout=30) as response, temporary.open("wb") as handle:
            content_type = response.headers.get("Content-Type", "")
            if content_type and not content_type.lower().startswith("image/"):
                raise RuntimeError(f"unexpected content type {content_type!r}")
            shutil.copyfileobj(response, handle)
        if temporary.stat().st_size < 10_000:
            raise RuntimeError("downloaded file was unexpectedly small")
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink(missing_ok=True)


def cache_all_images(database: CardDatabase) -> list[str]:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    total = len(database.cards)

    for index, card in enumerate(database.cards, start=1):
        destination = card_image_path(IMAGE_DIR, card)
        if destination.exists() and destination.stat().st_size >= 10_000:
            print(f"[{index:3d}/{total}] Cached: {card['name']}")
            continue

        url = scryfall_normal_image_url(card)
        print(f"[{index:3d}/{total}] Downloading: {card['name']}")
        try:
            download_image(url, destination)
        except (OSError, RuntimeError, urllib.error.URLError, urllib.error.HTTPError) as exc:
            failures.append(f"{card['name']}: {exc}")
            print(f"            FAILED: {exc}")

        # Scryfall explicitly asks applications to cache imagery. Keep requests polite.
        time.sleep(0.08)

    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Cache all Hobbit card previews locally.")
    parser.add_argument("--check-only", action="store_true", help="Only verify that all 193 images are cached.")
    args = parser.parse_args()

    database = CardDatabase(DB_PATH)
    cached, total = cached_image_count(database, IMAGE_DIR)

    if args.check_only:
        print(f"Card preview cache: {cached}/{total}")
        return 0 if cached == total else 1

    print("=" * 60)
    print("THE HOBBIT SEALED OPTIMIZER - CARD PREVIEW CACHE")
    print("=" * 60)
    print(f"Current cache: {cached}/{total} images")
    print("Images are downloaded once and then served locally by the app.")
    print()

    failures = cache_all_images(database)
    cached, total = cached_image_count(database, IMAGE_DIR)
    print()
    print(f"Final cache: {cached}/{total} images")

    if failures or cached != total:
        print()
        print("ERROR: The preview cache is incomplete.")
        for failure in failures[:12]:
            print(" - " + failure)
        if len(failures) > 12:
            print(f" - ...and {len(failures) - 12} more")
        print("Run setup_app.bat again while connected to the internet.")
        return 1

    print("All 193 Hobbit card previews are cached locally.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
