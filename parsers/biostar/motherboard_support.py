import json

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
from models.motherboard_support import MotherboardSupport
from parsers.biostar.motherboard_page import get_page
import utils.support_marker

# tab page -> support type; storage goes in as "device", like the storage lists of the other manufacturers
TAB_TYPES = {
    "mb_cpu.php": MotherboardSupport.TYPE_CPU,
    "mb_memory.php": MotherboardSupport.TYPE_MEMORY,
    "mb_storage.php": MotherboardSupport.TYPE_DEVICE,
    "mb_m2.php": MotherboardSupport.TYPE_DEVICE,
}


def start_parser_motherboard_support(mbir, mbor, mbtr, mbsr):
    # the rows are stored board by board, so nothing is returned for the caller to store again
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().BIOSTAR):
        if utils.support_marker.is_done(motherboard_item, mbsr.db):
            print("support is already collected:", motherboard_item.link)
            continue
        links = mbor.getOverviewsByMbItemIdType(motherboard_item.id, MotherboardOverview.TYPE_LINK_SUPPORT)
        if not links:
            print("Error: biostar motherboard support links not found:", motherboard_item.link)
            continue

        rows = []
        failed = False
        for link in links:
            type = TAB_TYPES[link.text.split("?")[0].split("/")[-1]]
            soup = get_page(link.text, "table.table2excel thead tr")
            table_rows = parse_support_table(soup) if soup else None
            if table_rows is None:
                print("Error: biostar support page not read:", link.text)
                failed = True
                continue
            if "mb_m2.php" in link.text:
                for row in table_rows:
                    row["notice"] = "M.2 SSD"  # the rows themselves only say "SATA" or "PCIe"
            rows += [(type, json.dumps(row, ensure_ascii=False)) for row in table_rows]
        counts = {type: sum(1 for row_type, _ in rows if row_type == type) for type in dict.fromkeys(type for type, _ in rows)}
        added = mbsr.add_many_new([MotherboardSupport(id=None, mb_item_id=motherboard_item.id, type=type, data=data) for type, data in rows])
        print("biostar support:", motherboard_item.link, counts, "added:", added)
        # otherwise the next run tries this board again
        if not failed:
            utils.support_marker.mark_done(motherboard_item, mbsr.db)
    return []


def parse_support_table(soup):
    """Rows of the list as {column: text}; [] when the list is empty, None when its rows could not be read."""
    table = soup.select_one("table.table2excel")
    columns = []
    for cell in table.select_one("thead tr").find_all(["th", "td"], recursive=False):
        inner = cell.select_one("table")
        if inner is None:
            columns.append(" ".join(cell.get_text(" ").split()))
        else:
            # "DIMM" over "1", "2", "4": a mark for every number of modules the memory was tested with
            columns += [("DIMM", count) for count in (" ".join(c.get_text().split()) for c in inner.select("th, td")) if count.isdigit()]

    rows = []
    misfits = 0
    # the site does not close <thead>, so the body is inside it; the rows of the nested DIMM table are not ours
    for table_row in (tr for tr in table.select("tbody > tr") if tr.find_parent("table") is table):
        cells = [" ".join(cell.get_text(" ").split()) for cell in table_row.find_all("td", recursive=False)]
        if len(cells) != len(columns):
            if len(cells) > 1:
                misfits += 1
                print("Error: biostar support row does not fit the columns:", columns, cells)
            continue  # one cell: a note under the list
        row = {}
        for column, value in zip(columns, cells):
            if isinstance(column, tuple):
                title, count = column
                row.setdefault(title, "")
                if value and value.upper() not in ("N/A", "X", "-"):
                    row[title] += ("," if row[title] else "") + count
            else:
                row[column] = value
        if any(row.values()):
            rows.append(row)
    return None if misfits and not rows else rows
