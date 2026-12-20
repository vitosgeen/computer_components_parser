from models.motherboard_item import MotherboardItem
from models.manufacturer import Manufacturer
from parsers.evga.motherboard_page import get_boards


def start_parser_moterboard_list():
    motherboards_items = []  # MotherboardItem[]
    for board in get_boards():
        category = "AMD" if "Ryzen" in board["panel"].get_text() else "Intel"
        motherboards_items.append(MotherboardItem(0, board["part_number"], board["title"], "", board["link"], "", category, Manufacturer().EVGA))
    return motherboards_items
