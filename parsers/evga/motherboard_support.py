import json

from models.manufacturer import Manufacturer
from models.motherboard_support import MotherboardSupport
from models.motherboard_techspec import MotherboardTechSpec
from parsers.evga.motherboard_page import clean, get_boards

# the sockets come from the chipset in the board's name; this name has none (the list is Xeon W-3175X, W-32xx)
SOCKETS = {"160-CX-W999-KR": "LGA3647"}


def start_parser_motherboard_techspec(mbir):
    return [MotherboardTechSpec(id=None, mb_item_id=motherboard_item.id, type=MotherboardTechSpec.TYPE_CPU_SOCKET,
                                text=SOCKETS[motherboard_item.orig_id], updated_at=None)
            for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().EVGA)
            if motherboard_item.orig_id in SOCKETS]


def start_parser_motherboard_support(mbir, mbsr):
    # stored board by board, so nothing is returned for the caller to store again
    items = {motherboard_item.link: motherboard_item for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().EVGA)}
    for board in get_boards():
        motherboard_item = items.get(board["link"])
        if motherboard_item is None:
            print("Error: evga motherboard is not in the database:", board["link"])
            continue
        rows = parse_support_tables(board["panel"])
        counts = {type: sum(1 for row_type, _ in rows if row_type == type) for type in dict.fromkeys(type for type, _ in rows)}
        added = mbsr.add_many_new([MotherboardSupport(id=None, mb_item_id=motherboard_item.id, type=type, data=json.dumps(row, ensure_ascii=False))
                                   for type, row in rows])
        print("evga support:", board["title"], counts, "added:", added)


def parse_support_tables(panel):
    """[(support type, {column: text})] of the board's tables."""
    rows = []
    for table in panel.select("table"):
        table_rows = [[clean(cell.get_text(" ")) for cell in row.find_all(["th", "td"])] for row in table.select("tr")]
        if not table_rows:
            continue
        columns = table_rows[0]
        if "DIMM" in columns:
            type = MotherboardSupport.TYPE_MEMORY
        elif "Part Number" in columns:
            type = MotherboardSupport.TYPE_CPU
        else:
            print("Error: evga unknown support table:", columns)
            continue
        heading = None
        for cells in table_rows[1:]:
            if len(cells) == 1:
                heading = cells[0]  # "Raptor Lake-S", "ECC RDIMM": the rows below belong to it
            elif len(cells) != len(columns):
                print("Error: evga support row does not fit the columns:", columns, cells)
            elif any(cells):
                row = dict(zip(columns, cells))
                if heading:
                    row["notice"] = heading
                rows.append((type, row))
    return rows
