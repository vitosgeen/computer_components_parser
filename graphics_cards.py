# Collect a manufacturer's graphics cards (ASUS, MSI, Gigabyte) into its own file, asus-graphics-cards.db.
# python graphics_cards.py -m asus              every card
# python graphics_cards.py -m asus --limit 5    a trial: five cards of each chip brand
import argparse
import sys

import parsers.asus.graphics_card_list
import parsers.asus.graphics_card_techspec
import parsers.gigabyte.graphics_card
import parsers.msi.graphics_card
from databases.graphics_cards_db import GraphicsCardsDB, graphics_cards_db_path
from models.manufacturer import Manufacturer
from main import single_run
from utils.graphics_card_specs import fields_from_specs

# manufacturer: (the list of cards, the rows of a card's spec page)
PARSERS = {
    Manufacturer.ASUS: (parsers.asus.graphics_card_list.graphics_card_list, parsers.asus.graphics_card_techspec.graphics_card_techspec),
    Manufacturer.MSI: (parsers.msi.graphics_card.graphics_card_list, parsers.msi.graphics_card.graphics_card_techspec),
    Manufacturer.GIGABYTE: (parsers.gigabyte.graphics_card.graphics_card_list, parsers.gigabyte.graphics_card.graphics_card_techspec),
}
# These sites may start refusing every request; so many failed pages in a row stop the run.
# ASUS is not here: it has long rows of old cards without a spec page.
FAILED_IN_A_ROW = {Manufacturer.MSI: 10, Manufacturer.GIGABYTE: 10}


def collect(manufacturer, limit=None):
    card_list, card_techspec = PARSERS[manufacturer]
    db = GraphicsCardsDB(graphics_cards_db_path(manufacturer))
    try:
        cards = card_list(limit)
        without_specs = []
        failed_in_a_row = 0
        for number, card in enumerate(cards, 1):
            print(f"{number}/{len(cards)} {card['name']}")
            specs = card_techspec(card['link'])
            if specs:
                card.update({field: value for field, value in fields_from_specs(specs).items() if value is not None})
                failed_in_a_row = 0
            else:
                without_specs.append(card['link'])
                failed_in_a_row += 1
                if failed_in_a_row == FAILED_IN_A_ROW.get(manufacturer):
                    sys.exit(f'Error: {failed_in_a_row} pages in a row were not loaded, the site may be refusing requests. '
                             'Run again later, the loaded pages are kept')
            db.save(card, specs)  # card by card, a stopped run keeps what it has
        print(f"{manufacturer}: {len(cards)} graphics cards, {len(without_specs)} without a spec page")
        for link in without_specs:
            print('  no spec page:', link)
        return len(cards)
    finally:
        db.close()


if __name__ == '__main__':
    arguments = argparse.ArgumentParser(description="Collect a manufacturer's graphics cards")
    arguments.add_argument('-m', dest='manufacturer', required=True, type=str.upper, choices=list(PARSERS))
    arguments.add_argument('--limit', type=int, help='cards of each chip brand, for a trial')
    options = arguments.parse_args()
    with single_run(options.manufacturer + '-graphics-cards'):
        if collect(options.manufacturer, options.limit) == 0:
            sys.exit('Error: no graphics cards found, the list may have changed')
    print(f'Collected into {graphics_cards_db_path(options.manufacturer)}')
