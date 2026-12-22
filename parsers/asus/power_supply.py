import re

from parsers.asus.graphics_card_list import product_list
from parsers.asus.graphics_card_techspec import graphics_card_techspec

NOT_A_POWER_SUPPLY = re.compile(r'/rog-equalizer/', re.I)  # a cable, sold separately


def power_supply_list(limit=None):
    products = product_list("power-supply-units")
    return [product for product in products if not NOT_A_POWER_SUPPLY.search(product["link"])][:limit]


# the spec pages of all ASUS parts are alike
power_supply_techspec = graphics_card_techspec
