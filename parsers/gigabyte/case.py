from parsers.gigabyte.graphics_card import parse_techspec, product_list
from parsers.msi.graphics_card import load_techspec

START_PAGE = "https://www.gigabyte.com/PC-Case"
CLASS_KEY = 9  # cases


def case_list(limit=None):
    return product_list(CLASS_KEY, START_PAGE)[:limit]


def case_techspec(url):
    """[(row name, value)] of the specification page; empty when it was not loaded."""
    return load_techspec(url + "/sp", START_PAGE, parse_techspec)
