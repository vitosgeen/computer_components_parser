from parsers.msi.graphics_card import load_techspec, parse_techspec, product_list
from parsers.msi.power_supply import parse_list

START_PAGE = "https://www.msi.com/Liquid-Cooling"
# product line of the MSI API -> address of a product
LINES = {
    "liquid-cooling": "https://www.msi.com/Liquid-Cooling/{link}",
    "air-cooling": "https://www.msi.com/Air-Cooling/{link}",
}


def cooler_list(limit=None):
    """Every cooler; with a limit, as many of each line."""
    coolers = []
    for line, product_url in LINES.items():
        coolers += product_list(line, START_PAGE, lambda items: parse_list(items, product_url))[:limit]
    return coolers


def cooler_techspec(url):
    """[(row name, value)] of the specification page; empty when it was not loaded."""
    return load_techspec(url + "/Specification", START_PAGE, parse_techspec)
