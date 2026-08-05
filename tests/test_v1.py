from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from optimizer.card_database import CardDatabase
from optimizer.card_previews import (
    card_image_filename,
    card_name_hover_html,
    render_card_table_html,
    scryfall_normal_image_url,
)


ROOT = Path(__file__).resolve().parents[1]
DB = CardDatabase(ROOT / 'hobbit_cards.json')


class Version1PolishTests(unittest.TestCase):
    def test_all_193_cards_have_unique_preview_targets(self):
        self.assertEqual(len(DB.cards), 193)
        filenames = [card_image_filename(card) for card in DB.cards]
        self.assertEqual(len(set(filenames)), 193)
        self.assertEqual(filenames[0], '001.jpg')
        self.assertEqual(filenames[-1], '193.jpg')

        for card in DB.cards:
            url = scryfall_normal_image_url(card)
            scryfall_id = card['identifiers']['scryfall_id']
            self.assertEqual(
                url,
                f'https://cards.scryfall.io/normal/front/{scryfall_id[0]}/{scryfall_id[1]}/{scryfall_id}.jpg',
            )

    def test_hover_markup_uses_local_static_cache(self):
        card = DB.cards[0]
        with tempfile.TemporaryDirectory() as temp_dir:
            image_dir = Path(temp_dir)
            (image_dir / card_image_filename(card)).write_bytes(b'fake image for markup test')
            markup = card_name_hover_html(card['name'], DB, image_dir)
            self.assertIn('card-hover-name', markup)
            self.assertIn('app/static/card_images/001.jpg', markup)
            self.assertNotIn('cards.scryfall.io', markup)

            table = render_card_table_html(
                [{'Qty': 1, 'Card': card['name'], 'MV': 3}],
                card_column='Card',
                database=DB,
                image_dir=image_dir,
                column_order=['Qty', 'Card', 'MV'],
            )
            self.assertIn('<table', table)
            self.assertIn('card-preview-popover', table)

    def test_streamlit_static_serving_is_enabled(self):
        config = (ROOT / '.streamlit' / 'config.toml').read_text(encoding='utf-8')
        self.assertIn('enableStaticServing = true', config)

    def test_final_ui_polish_is_present(self):
        text = (ROOT / 'app.py').read_text(encoding='utf-8')
        self.assertIn('page_title="The Hobbit Sealed Optimizer"', text)
        self.assertIn('st.title("The Hobbit Sealed Optimizer")', text)
        self.assertNotIn('How to use', text)
        self.assertNotIn('Recommended v2.1 edition', text)
        self.assertIn('Tap a dotted card name', text)
        self.assertIn('Input check:', text)
        self.assertIn('Card gallery', text)
        self.assertIn('Pool total:', text)
        self.assertNotIn('Load sample pool', text)
        self.assertNotIn('load_sample()', text)

    def test_setup_caches_images_and_launcher_checks_cache(self):
        setup = (ROOT / 'setup_app.bat').read_text(encoding='utf-8').lower()
        run = (ROOT / 'run_app.bat').read_text(encoding='utf-8').lower()
        self.assertIn('cache_card_images.py', setup)
        self.assertIn('--check-only', run)
        self.assertIn('193 card previews', setup)

    def test_v2_1_decision_logic_files_match_v1_3_maintenance_manifest(self):
        # v2.1 changes rating data only. The v1.3 manifest therefore remains the
        # correct lock for the reviewed decision logic and scoring weights.
        manifest = ROOT / 'tests' / 'decision_logic_sha256_v1_3.txt'
        for line in manifest.read_text(encoding='utf-8').splitlines():
            expected_hash, relative = line.split('  ', 1)
            actual_hash = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
            self.assertEqual(expected_hash, actual_hash, relative)


if __name__ == '__main__':
    unittest.main()
