import json

from models.manufacturer import Manufacturer
from models.motherboard_support import MotherboardSupport
from parsers.colorful.site import MOTHERBOARDS_ID, site_url, get_json

# "test_type" of a list; storage goes in as "device", like the storage lists of the other manufacturers
LIST_TYPES = {
    "0": MotherboardSupport.TYPE_CPU,
    "1": MotherboardSupport.TYPE_MEMORY,
    "2": MotherboardSupport.TYPE_DEVICE,
}
# The lists are typed by hand: one column has many names, some of them Chinese. Name -> its other names (lowercase)
CPU_COLUMNS = {
    "Supplier": ["suppliers", "brand", "manufacturer", "cpu manufacturer", "供货商"],
    "CPU Model": [],
    "Frequency": ["base frequency"],
    "L3 Cache": ["l3"],
    "GPU Frequency": ["gpu"],
    "Core Name": [],
    "Process": [],
    "Stepping": [],
    "Wattage": ["tdp"],
    "BCLK": [],
    "BIOS edition": ["bios version", "since bios", "supported from this version of bios", "从该版本bios开始支持"],
}
MEMORY_COLUMNS = {
    "CPU Series": [],
    "Speed": ["frequency", "operating frequency", "ram speed", "频率", "运行频率", "ram速度"],
    "Run Speed": ["maximum operating speed", "运行速度"],
    "Module Supplier": ["mudule suplier", "memory make", "brand", "品牌名称"],
    "Capacity": ["size", "容量"],
    "Ranks x DRAM devices": ["of ranksx dram devices", "of ranks x dram devices", "of ranks x dram"],
    "Module P/N.": [],
    "SS/DS": [],
    "Chip Brand": [],
    "Timing": [],
    "Voltage": [],
    "Memory socket support": ["dimm slot"],
    "XMP": ["xmp/expov"],
    "Native": [],
    "RGB": [],
}
COLUMN_NAMES = {
    type: {name.lower(): column for column, others in columns.items() for name in [column] + others}
    for type, columns in ((MotherboardSupport.TYPE_CPU, CPU_COLUMNS), (MotherboardSupport.TYPE_MEMORY, MEMORY_COLUMNS))
}
# the column every row gets, empty too: utils/support_entities.py tells the manufacturer's rows by it
MARK_COLUMNS = {MotherboardSupport.TYPE_CPU: "BIOS edition", MotherboardSupport.TYPE_MEMORY: "Memory socket support"}


def start_parser_motherboard_support(mbir, mbsr):
    # stored board by board, so nothing is returned for the caller to store again
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().COLORFUL):
        url = f"{site_url}/Home/GetTestData?mid={MOTHERBOARDS_ID}&id={motherboard_item.orig_id}"
        lists = get_json(url, type="post", is_valid=lambda answer: isinstance(answer, list), sleep_time=0.5)
        if lists is None:
            print("Error: colorful support lists not read:", motherboard_item.link)
            continue
        rows = parse_support_lists(lists)
        counts = {type: sum(1 for row_type, _ in rows if row_type == type) for type in dict.fromkeys(type for type, _ in rows)}
        added = mbsr.add_many_new([MotherboardSupport(id=None, mb_item_id=motherboard_item.id, type=type, data=json.dumps(row, ensure_ascii=False))
                                   for type, row in rows])
        # boards older than the 600 series mostly have no lists
        print("colorful support:", motherboard_item.title, counts or "no lists", "added:", added)


def parse_support_lists(lists):
    """[(support type, {column: text})]; of several lists of one type the site shows the first."""
    rows = []
    seen = set()
    for support_list in lists:
        test_type = str(support_list.get("test_type"))
        if test_type in seen:
            continue
        seen.add(test_type)
        if test_type not in LIST_TYPES:
            print("Error: colorful unknown support list:", test_type)
            continue
        content = support_list.get("content")
        try:
            table_rows = json.loads(content) if content and content.strip() else []
        except ValueError as e:
            print("Error: colorful support list not read:", test_type, e, content[:200])
            continue
        type = LIST_TYPES[test_type]
        unknown = set()
        for table_row in table_rows or []:
            row = normalize_row(type, table_row, unknown)
            # one cell: a note or a heading between the rows
            if sum(1 for value in row.values() if value) > 1:
                rows.append((type, row))
        if unknown:
            print("Error: colorful unknown columns, kept as they are:", type, sorted(unknown))
    return rows


def normalize_row(type, table_row, unknown):
    cells = {" ".join(column.split()): " ".join(str(value if value is not None else "").split()) for column, value in table_row.items()}
    names = COLUMN_NAMES.get(type)
    if names is None:
        return cells
    # a list with two "XMP" columns: the first one holds the speed
    if "XMP_1" in cells and "Speed" not in cells:
        cells["Speed"], cells["XMP"] = cells.get("XMP", ""), cells.pop("XMP_1")
    # a column without a title: in some lists it is the DIMM count, next to a named one it is a leftover
    untitled = cells.pop("__EMPTY", "")
    row = {}
    for column, value in cells.items():
        name = names.get(column.lower())
        if name is None:
            unknown.add(column)
            name = column
        if value or name not in row:  # an empty column does not replace its namesake
            row[name] = value
    mark = MARK_COLUMNS[type]
    if mark not in row:
        row[mark] = untitled if type == MotherboardSupport.TYPE_MEMORY else ""
    return row
