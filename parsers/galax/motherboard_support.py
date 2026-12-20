import json
import re

from models.manufacturer import Manufacturer
from models.motherboard_support import MotherboardSupport
from parsers.galax.site import get_motherboard


def start_parser_motherboard_support(mbir, mbsr):
    # stored board by board, so nothing is returned for the caller to store again
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().GALAX):
        board = get_motherboard(motherboard_item.orig_id)
        if board is None:
            continue
        rows = parse_support_lists(board)
        counts = {type: sum(1 for row_type, _ in rows if row_type == type) for type in dict.fromkeys(type for type, _ in rows)}
        added = mbsr.add_many_new([MotherboardSupport(id=None, mb_item_id=motherboard_item.id, type=type, data=json.dumps(row, ensure_ascii=False))
                                   for type, row in rows])
        print("galax support:", motherboard_item.title, counts or "no lists", "added:", added)


def parse_support_lists(board):
    """[(support type, row of the site)]; a row that names two parts is two rows."""
    rows = []
    for row in board.get("SupportCPUs") or []:
        row = clean_row(row)
        model = row.get("CPUModel", "")
        # "3900X(T)" is the 3900X and the 3900XT
        models = [model[:-3], model[:-3] + "T"] if model.endswith("(T)") else [model]
        rows += [(MotherboardSupport.TYPE_CPU, {**row, "CPUModel": model}) for model in models]
    for row in board.get("SupportDDRs") or []:
        row = clean_row(row)
        # "KP436D2445HY004806 / KP436D2445HY004807"; "/" alone is a missing part number
        parts = [part for part in re.split(r"\s+/\s+", row.get("PartNumber", "")) if part not in ("", "/")]
        rows += [(MotherboardSupport.TYPE_MEMORY, {**row, "PartNumber": part}) for part in parts]
    unique = {(type, json.dumps(row, ensure_ascii=False)): (type, row) for type, row in rows}
    return list(unique.values())


def clean_row(row):
    return {column: " ".join(str(value if value is not None else "").split()) for column, value in row.items()}
