import json
import re

from bs4 import BeautifulSoup

import utils.download
import utils.utils
from models.manufacturer import Manufacturer

# plain requests are refused; the site's own page may send them, see utils.download.browser_fetch
START_PAGE = "https://www.msi.com/Graphics-Cards"
LIST_URL = "https://www.msi.com/api/v1/product/getProductList?product_line={line}&page_size=100&sort=default&page_number={page}"
CARD_URL = "https://www.msi.com/Graphics-Card/{link}"
NOT_FOR_A_PC = re.compile(r'\bCMP\b|\bMINER\b')  # mining cards, they have no video outputs


def graphics_card_list(limit=None):
    return first_of_each_brand(product_list("vga", START_PAGE, parse_list), limit)


def product_list(line, start_page, parse):
    """Every product of the MSI product line; parse: function(items of a page) -> products."""
    products = {}
    page = 1
    while True:
        url = LIST_URL.format(line=line, page=page)
        utils.download.delete_cached_browser_answer(url)  # asked anew in every run, or new products would never be found
        content = utils.download.browser_fetch(url, start_page, is_valid=is_list)
        if content is None:
            raise RuntimeError(f"page {page} of MSI {line} was not loaded, run again")
        known = len(products)
        for product in parse(json.loads(content)["result"]["getProductList"]):
            products.setdefault(product["link"], product)
        if len(products) == known:
            break
        page += 1
    return list(products.values())


def is_list(content):
    try:
        return isinstance(json.loads(content)["result"]["getProductList"], list)
    except (ValueError, KeyError, TypeError):
        return False


def parse_list(items):
    cards = []
    for item in items:
        name = utils.utils.clean_html_text(item["title"])
        if NOT_FOR_A_PC.search(name):
            continue
        cards.append({
            "manufacturer": Manufacturer.MSI,
            "orig_id": str(item["id"]),
            "link": CARD_URL.format(link=item["link"]),
            "name": name,
            "model": item["link"],
            "brand": "AMD" if "radeon" in name.lower() else "NVIDIA",
            "image": item.get("picture") or None,
        })
    return cards


def first_of_each_brand(cards, limit):
    if limit is None:
        return cards
    return [card for brand in ("NVIDIA", "AMD") for card in [card for card in cards if card["brand"] == brand][:limit]]


def graphics_card_techspec(card_url):
    """[(row name, value)] of the card's specification page; empty when it was not loaded."""
    return load_techspec(card_url + "/Specification", START_PAGE, parse_techspec)


def load_techspec(url, start_page, parse):
    # after a failure the browser opens the start page again, which is often enough
    for _ in range(2):
        content = utils.download.browser_fetch(url, start_page, is_valid=lambda text: bool(parse(text)))
        if content is not None:
            return parse(content)
    return []


def parse_techspec(content):
    specs = []
    for row in BeautifulSoup(content, "html.parser").select(".content__row"):
        title, value = row.select_one(".cellTitle"), row.select_one(".cellContent")
        if title is None or value is None:
            continue
        for repeated in value.select(".cellContent__title"):  # the title again, for phones
            repeated.decompose()
        # some titles have their tags as text: "CUDA&lt;sup&gt;&amp;reg;&lt;/sup&gt; CORES"
        name, text = utils.utils.clean_html_text(title.get_text()), utils.utils.text_lines(value)
        if name and text:
            specs.append((name, text))
    return specs
