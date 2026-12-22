import random

from bs4 import BeautifulSoup

import utils.download
import utils.utils

# (row, its title, its value) on www.asus.com and on rog.asus.com
LAYOUTS = [
    ('#productTableBody > div > div', '.rowTableTitle', '.rowTableItemViewBox'),
    ('[class*="ProductSpecSingle__productSpecItemRow__"]', '[class*="ProductSpecSingle__productSpecItemTitle__"]',
     '[class*="ProductSpecSingle__productSpecItemContent__"]'),
]


def techspec_url(card_url):
    return card_url.rstrip('/') + ('/spec/' if '//rog.asus.com/' in card_url else '/techspec/')


def graphics_card_techspec(card_url):
    """[(row name, value)] of the card's spec page; empty when ASUS has not published one yet."""
    url = techspec_url(card_url)
    content = utils.download.download_file(url, sleep_time=random.uniform(1, 3))
    specs = parse_techspec(content) if content else []
    if content and not specs:
        # ASUS answers with the list of all cards; the page may be there next time
        utils.download.delete_cached_file(url)
    return specs


def parse_techspec(content):
    soup = BeautifulSoup(content, 'html.parser')
    for row_selector, title_selector, value_selector in LAYOUTS:
        specs = []
        for row in soup.select(row_selector):
            title, value = row.select_one(title_selector), row.select_one(value_selector)
            if title is None or value is None:
                continue  # the row with the picture, the model row
            name, text = title.get_text(' ', strip=True), utils.utils.text_lines(value)
            if name and text:
                specs.append((name, text))
        if specs:
            return specs
    return []
