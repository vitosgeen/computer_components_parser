import re

from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_techspec import MotherboardTechSpec
from parsers.asrock.site import get_board_page

# row title (lowercase) -> techspec type; the first keyword found wins
TITLE_TYPES = [
    ("cpu", MotherboardTechSpec.TYPE_CPU),
    ("chipset", MotherboardTechSpec.TYPE_CHIPSET),
    ("memory", MotherboardTechSpec.TYPE_MEMORY),
    ("graphic", MotherboardTechSpec.TYPE_GRAPHICS),
    ("slot", MotherboardTechSpec.TYPE_EXPANSION_SLOTS),
    ("storage", MotherboardTechSpec.TYPE_STORAGE),
    ("lan", MotherboardTechSpec.TYPE_LAN),
    ("usb", MotherboardTechSpec.TYPE_USB),
    ("audio", MotherboardTechSpec.TYPE_AUDIO),
    ("rear panel", MotherboardTechSpec.TYPE_BACK_PANEL_PORTS),
    ("connector", MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS),
    ("feature", MotherboardTechSpec.TYPE_SPECIAL_FEATURES),
    ("bios", MotherboardTechSpec.TYPE_BIOS),
    ("raid", MotherboardTechSpec.TYPE_STORAGE),
    ("accessories", MotherboardTechSpec.TYPE_ACCESSORIES),
    ("os", MotherboardTechSpec.TYPE_OPERATING_SYSTEM),
    ("form factor", MotherboardTechSpec.TYPE_FORM_FACTOR),
    ("software", MotherboardTechSpec.TYPE_SOFTWARE),
]


def start_parser_motherboard_techspec(mbir):
    motherboard_techspecs = []
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().ASROCK):
        url, soup = get_board_page(motherboard_item.link)
        rows = parse_techspecs(soup) if soup else []
        if not rows:
            print("Error: asrock motherboard techspec not read:", url)
        motherboard_techspecs += [MotherboardTechSpec(id=None, mb_item_id=motherboard_item.id, type=type, text=text, updated_at=None)
                                  for type, text in rows]
    return motherboard_techspecs


def parse_techspecs(soup):
    """[(techspec type, line)]"""
    rows = []
    for item in soup.select(".SpecForm li"):
        title, value = item.select_one(".SpecItem"), item.select_one(".SpecData")
        if title is None or value is None:
            continue
        type = techspec_type(title.get_text())
        value = BeautifulSoup(re.sub(r"<br\s*/?>", "\x1f", str(value)), "html.parser").get_text()
        lines = (" ".join(line.split()) for line in value.split("\x1f"))
        rows += [(type, line) for line in lines if line]
    return list(dict.fromkeys(rows))


def techspec_type(title):
    title = title.lower()
    return next((type for keyword, type in TITLE_TYPES if keyword in title), MotherboardTechSpec.TYPE_OTHER)
