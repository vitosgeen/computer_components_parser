import utils.utils
from models.manufacturer import Manufacturer
from parsers.msi.graphics_card import load_techspec, parse_techspec, product_list

START_PAGE = "https://www.msi.com/Power-Supplies"
PRODUCT_URL = "https://www.msi.com/Power-Supply/{link}"


def power_supply_list(limit=None):
    return product_list("power-supply", START_PAGE, lambda items: parse_list(items, PRODUCT_URL))[:limit]


def parse_list(items, product_url):
    return [{
        "manufacturer": Manufacturer.MSI,
        "orig_id": str(item["id"]),
        "link": product_url.format(link=item["link"]),
        "name": utils.utils.clean_html_text(item["title"]),
        "model": item["link"],
        "image": item.get("picture") or None,
    } for item in items]


def power_supply_techspec(url):
    """[(row name, value)] of the specification page; empty when it was not loaded."""
    return load_techspec(url + "/Specification", START_PAGE, parse_techspec)
