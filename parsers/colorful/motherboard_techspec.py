import html
import re

from models.manufacturer import Manufacturer
from models.motherboard_techspec import MotherboardTechSpec
from parsers.colorful.site import MOTHERBOARDS_ID, site_url, get_json

TITLE_TYPES = {
    "model": MotherboardTechSpec.TYPE_NAME,
    "product image": MotherboardTechSpec.TYPE_IMAGE,
    "processor": MotherboardTechSpec.TYPE_CPU,
    "chipset": MotherboardTechSpec.TYPE_CHIPSET,
    "memory": MotherboardTechSpec.TYPE_MEMORY,
    "configuration": MotherboardTechSpec.TYPE_FORM_FACTOR,  # "ATX|305mm x 244mm"
    "graphics support": MotherboardTechSpec.TYPE_GRAPHICS,
    "expansion slots": MotherboardTechSpec.TYPE_EXPANSION_SLOTS,
    "sata ports": MotherboardTechSpec.TYPE_STORAGE,
    "board i/o": MotherboardTechSpec.TYPE_BACK_PANEL_PORTS,
    "lan": MotherboardTechSpec.TYPE_LAN,
    "audio": MotherboardTechSpec.TYPE_AUDIO,
    "bios": MotherboardTechSpec.TYPE_BIOS,
    "hardware monitor": MotherboardTechSpec.TYPE_MANAGEABILITY,
    "power management": MotherboardTechSpec.TYPE_MANAGEABILITY,
    "other features": MotherboardTechSpec.TYPE_SPECIAL_FEATURES,
}


def start_parser_motherboard_techspec(mbir):
    motherboard_techspecs = []
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().COLORFUL):
        url = f"{site_url}/Home/GetAttrbuteValue?mid={MOTHERBOARDS_ID}&id={motherboard_item.orig_id}"
        attributes = get_json(url, is_valid=lambda answer: isinstance(answer, list) and answer, sleep_time=0.5)
        rows = parse_attributes(attributes or [])
        if not rows:
            print("Error: colorful motherboard techspec not found:", motherboard_item.link)
        motherboard_techspecs += [MotherboardTechSpec(id=None, mb_item_id=motherboard_item.id, type=type, text=text, updated_at=None)
                                  for type, text in rows]
    return motherboard_techspecs


def parse_attributes(attributes):
    """[(techspec type, text)], one per line of a value ("ATX|305mm x 244mm" is two)."""
    rows = []
    for attribute in attributes:
        title = " ".join((attribute.get("title") or "").split()).lower()
        type = TITLE_TYPES.get(title, MotherboardTechSpec.TYPE_OTHER)
        if type == MotherboardTechSpec.TYPE_IMAGE:
            image = (attribute.get("content") or "").strip()
            lines = [site_url + image if image.startswith("/") else image]
        else:
            text = html.unescape(re.sub(r"<[^>]+>", " ", attribute.get("content") or ""))
            lines = [re.sub(r"^-\s*", "", " ".join(line.split())) for line in re.split(r"[|\n]", text)]
        rows += [(type, line) for line in lines if line and not re.match(r"\W*Please visit ", line, re.I)]
    return list(dict.fromkeys(rows))
