import re

from parsers.asus.graphics_card_list import product_list
from parsers.asus.graphics_card_techspec import graphics_card_techspec

# fans, fan hubs, thermal pastes and water blocks for custom loops are in the same list
NOT_A_COOLER = re.compile(r'/fans/|/thermal-pastes/|/custom-cooling/|-fans?(?:[-/]|$)|-(?:single|triple)-pack\b', re.I)


def cooler_list(limit=None):
    return [product for product in product_list("cooling") if not NOT_A_COOLER.search(product["link"])][:limit]


# the spec pages of all ASUS parts are alike
cooler_techspec = graphics_card_techspec
