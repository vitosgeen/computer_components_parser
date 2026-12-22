import re

from parsers.asus.graphics_card_list import product_list
from parsers.asus.graphics_card_techspec import graphics_card_techspec

# holders for graphics cards and lighting are in the same list
NOT_A_CASE = re.compile(r'/accessories/|lighting-kit', re.I)


def case_list(limit=None):
    return [product for product in product_list("cases") if not NOT_A_CASE.search(product["link"])][:limit]


# the spec pages of all ASUS parts are alike
case_techspec = graphics_card_techspec
