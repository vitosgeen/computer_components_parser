import re

from bs4 import BeautifulSoup

import utils.download
import utils.utils
from models.manufacturer import Manufacturer
from parsers.msi.graphics_card import first_of_each_brand, load_techspec

# the requests are refused unless a gigabyte.com page sends them, see utils.download.browser_fetch
START_PAGE = "https://www.gigabyte.com/Graphics-Card"
LIST_URL = "https://www.gigabyte.com/Ajax/Product/GetConsumerListPageInfo"
LIST_BODY = "ClassKey={class_key}&PageNumber={page}&PageSize={size}"
CLASS_KEY = 3  # graphics cards
PAGE_SIZE = 500
# graphics cards in a case of their own (GAMING BOX, AI BOX) and mining cards without video outputs
NOT_FOR_A_PC = re.compile(r'\b(?:GAMING|AI) BOX\b|\bCMP\b', re.I)


def graphics_card_list(limit=None):
    return first_of_each_brand(product_list(CLASS_KEY, START_PAGE), limit)


def product_list(class_key, start_page):
    """Every product of the section of the site; class_key: the number the list page of the section asks with."""
    products = {}
    page = 1
    while True:
        body = LIST_BODY.format(class_key=class_key, page=page, size=PAGE_SIZE)
        utils.download.delete_cached_browser_answer(LIST_URL, "POST", body)
        # a page past the last one has no products; the first one always has them
        content = utils.download.browser_fetch(LIST_URL, start_page, method="POST", body=body,
                                               is_valid=lambda text: page > 1 or "product_list_box" in text)
        if content is None:
            raise RuntimeError(f"page {page} of {start_page} was not loaded, run again")
        boxes = BeautifulSoup(content, "html.parser").select("div.product_list_box")
        known = len(products)
        for product in parse_list(boxes):
            products.setdefault(product["link"], product)
        if len(boxes) < PAGE_SIZE or len(products) == known:
            break
        page += 1
    return list(products.values())


def parse_list(boxes):
    cards = []
    for box in boxes:
        link = box.select_one("div.product_info_text_col a[href]")
        if link is None:
            continue
        name = " ".join(link.get_text(" ").split())
        if NOT_FOR_A_PC.search(name):
            continue
        url = utils.utils.absolute_url(link["href"], START_PAGE)
        model = url.rstrip("/").rsplit("/", 1)[-1]
        compare = box.select_one("input.compareCheckBox")
        image = compare.get("product-img") if compare is not None else None
        if compare is None:  # the coolers have no box to compare them, only a small photo, ".../Product/48544/png/300"
            photo = box.select_one('img[data-src*="/png/"]')
            image = re.sub(r"/png/\d+$", "", photo["data-src"]) if photo is not None else None
        cards.append({
            "manufacturer": Manufacturer.GIGABYTE,
            "orig_id": compare.get("product-num") if compare is not None else None,
            "link": url,
            "name": name,
            "model": re.sub(r"-rev-[\d-]+$", "", model),
            # old cards are named by the model only, GV-R... are Radeon
            "brand": "AMD" if re.search(r"radeon", name, re.I) or re.match(r"GV-R|W\d", model) else "NVIDIA",
            "image": utils.utils.absolute_url(image, url) + "/png/1000" if image else None,
        })
    return cards


def graphics_card_techspec(card_url):
    """[(row name, value)] of the card's specification page; empty when it was not loaded."""
    return load_techspec(card_url + "/sp", START_PAGE, parse_techspec)


def parse_techspec(content):
    soup = BeautifulSoup(content, "html.parser")
    specs = []
    # the page has the list twice, for desktop and for phones
    for row in soup.select(".desktop-content-spec-list .spec-item-list") or soup.select(".spec-item-list"):
        title, value = row.select_one(".spec-title"), row.select_one(".spec-desc")
        if title is None or value is None:
            continue
        name, text = " ".join(title.get_text().split()), utils.utils.text_lines(value)
        if name and text and (name, text) not in specs:
            specs.append((name, text))
    return specs
