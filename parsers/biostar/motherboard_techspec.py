from bs4 import NavigableString

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
from models.motherboard_techspec import MotherboardTechSpec
from parsers.biostar.motherboard_page import get_page


def start_parser_motherboard_techspec(mbir, mbor):
    motherboard_techspecs_result = []
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().BIOSTAR):
        for motherboard_overview in mbor.getOverviewsByMbItemIdType(motherboard_item.id, MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC):
            print("start_parser_motherboard_techspec_page: ", motherboard_overview.text)
            soup = get_page(motherboard_overview.text, "table")
            motherboard_techspecs = parse_motherboard_techspec_page(soup, motherboard_item.id) if soup else []
            if not motherboard_techspecs:
                print("Error: biostar motherboard techspec not found:", motherboard_overview.text)
            motherboard_techspecs_result += motherboard_techspecs
    return motherboard_techspecs_result


def parse_motherboard_techspec_page(soup, mb_item_id):
    # one table: the board name in the head, then rows of title + value
    table = soup.select_one(".specifcations-block table") or soup.select_one("table")
    rows = []
    for row in table.select("tbody tr"):
        cells = row.find_all("td", recursive=False)
        if len(cells) < 2:
            continue
        type = techspec_type(" ".join(cells[0].get_text(" ").split()))
        rows += [(type, line) for line in element_lines(cells[1]) if not line.lower().lstrip("*※ ").startswith("please refer to")]
    if not rows:
        return []
    name = table.select_one("thead th")
    if name is not None and name.get_text(strip=True):
        rows.insert(0, (MotherboardTechSpec.TYPE_NAME, " ".join(name.get_text(" ").split())))
    return [MotherboardTechSpec(id=None, mb_item_id=mb_item_id, type=type, text=text, updated_at=None)
            for type, text in dict.fromkeys(rows)]


# row title (lowercase) -> techspec type; the first keyword found wins, so the specific ones go first
TITLE_TYPES = [
    ("chipset", MotherboardTechSpec.TYPE_CHIPSET),
    ("cpu", MotherboardTechSpec.TYPE_CPU),
    ("memory", MotherboardTechSpec.TYPE_MEMORY),
    ("video", MotherboardTechSpec.TYPE_GRAPHICS),
    ("graphics", MotherboardTechSpec.TYPE_GRAPHICS),
    ("storage", MotherboardTechSpec.TYPE_STORAGE),
    ("sata", MotherboardTechSpec.TYPE_STORAGE),
    ("ssd", MotherboardTechSpec.TYPE_STORAGE),
    ("raid", MotherboardTechSpec.TYPE_STORAGE),
    ("wireless", MotherboardTechSpec.TYPE_LAN),
    ("wifi", MotherboardTechSpec.TYPE_LAN),
    ("lan", MotherboardTechSpec.TYPE_LAN),
    ("audio", MotherboardTechSpec.TYPE_AUDIO),
    ("usb", MotherboardTechSpec.TYPE_USB),
    ("expansion", MotherboardTechSpec.TYPE_EXPANSION_SLOTS),
    ("rear i/o", MotherboardTechSpec.TYPE_BACK_PANEL_PORTS),
    ("internal i/o", MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS),
    ("h/w monitor", MotherboardTechSpec.TYPE_MANAGEABILITY),
    ("hardware monitor", MotherboardTechSpec.TYPE_MANAGEABILITY),
    ("dimension", MotherboardTechSpec.TYPE_FORM_FACTOR),
    ("form factor", MotherboardTechSpec.TYPE_FORM_FACTOR),
    ("os support", MotherboardTechSpec.TYPE_OPERATING_SYSTEM),
    ("operating system", MotherboardTechSpec.TYPE_OPERATING_SYSTEM),
    ("bios", MotherboardTechSpec.TYPE_BIOS),
    ("accessor", MotherboardTechSpec.TYPE_ACCESSORIES),
    ("software", MotherboardTechSpec.TYPE_SOFTWARE),
    ("feature", MotherboardTechSpec.TYPE_SPECIAL_FEATURES),
    ("note", MotherboardTechSpec.TYPE_NOTE),
]


def techspec_type(title):
    title = title.lower()
    for keyword, type in TITLE_TYPES:
        if keyword in title:
            return type
    return MotherboardTechSpec.TYPE_OTHER


def element_lines(element):
    # text of a cell, one line per <br>, list item or paragraph; whitespace collapsed
    for br in element.find_all("br"):
        br.replace_with(NavigableString("\x00"))
    for block in element.find_all(["li", "p", "div"]):
        block.insert_before(NavigableString("\x00"))
        block.append(NavigableString("\x00"))
    lines = (" ".join(part.split()) for part in element.get_text(" ").split("\x00"))
    return [line for line in lines if line]
