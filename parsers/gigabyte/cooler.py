import re

from parsers.gigabyte.graphics_card import parse_techspec, product_list
from parsers.msi.graphics_card import load_techspec

START_PAGE = "https://www.gigabyte.com/CPU-Cooler"
CLASS_KEY = 40  # CPU coolers
NOT_A_COOLER = re.compile(r'\bFAN\b', re.I)  # fans for a case are in the same list


def cooler_list(limit=None):
    return [product for product in product_list(CLASS_KEY, START_PAGE) if not NOT_A_COOLER.search(product["name"])][:limit]


def cooler_techspec(url):
    """[(row name, value)] of the specification page; empty when it was not loaded."""
    return load_techspec(url + "/sp", START_PAGE, parse_techspec)
