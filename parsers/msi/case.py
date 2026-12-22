from parsers.msi.graphics_card import load_techspec, parse_techspec, product_list
from parsers.msi.power_supply import parse_list

START_PAGE = "https://www.msi.com/PC-Cases"
PRODUCT_URL = "https://www.msi.com/PC-Case/{link}"


def case_list(limit=None):
    return product_list("pcc", START_PAGE, lambda items: parse_list(items, PRODUCT_URL))[:limit]


def case_techspec(url):
    """[(row name, value)] of the specification page; empty when it was not loaded."""
    return load_techspec(url + "/Specification", START_PAGE, parse_techspec)
