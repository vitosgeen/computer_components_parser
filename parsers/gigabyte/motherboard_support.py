import json
import re
import traceback

from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
from models.motherboard_support import MotherboardSupport
import utils
import utils.cache
import utils.download
from parsers.gigabyte.motherboard_page import is_skipped

# const prefix for cache key: a board whose lists were collected is not asked again
CACHE_PREFIX = "support_motherboard_item_"

CPU_LIST_URL = "https://www.gigabyte.com/Ajax/SupportFunction/GetCpuList"
MEMORY_LIST_URL = "https://www.gigabyte.com/Ajax/SupportFunction/GetMemorySupportTable"
STORAGE_LIST_URL = ("https://www.gigabyte.com/iisApplicationNuxt/api/proxy/api/v1.0/Consumer/global/"
                    "GetSupportContentAjaxAsync/StorageSupport/{}")
SITE = "https://www.gigabyte.com"


def start_parser_motherboard_support(mbir, mbor, mbtr, mbsr):
    # the rows are stored board by board as they come (lists are big: up to ~9000 memory rows a board),
    # so nothing is returned for the caller to store again
    motherboard_items = mbir.getAllMotherboardsByManufacturer(Manufacturer().GIGABYTE)
    for motherboard_item in motherboard_items:
        if is_skipped(motherboard_item.link):
            continue
        key_motherboard_support = CACHE_PREFIX + str(motherboard_item.id)
        # the cache holds a short summary, not the rows, so the usual 100-byte minimum does not apply
        if utils.cache.get_json_cache(key_motherboard_support) is not None \
                and utils.cache.check_cache_size_is_valid(key_motherboard_support, min_size=20):
            print("cache exists: ", key_motherboard_support)
            continue

        motherboard_overviews = mbor.getOverviewsByMbItemIdType(motherboard_item.id, MotherboardOverview.TYPE_LINK_SUPPORT)
        if not motherboard_overviews:
            print("Error: gigabyte motherboard support link not found:", motherboard_item.link)
            continue
        support_page = motherboard_overviews[0].text
        print("start_parser_motherboard_support: ", support_page, "id:", motherboard_item.id, "pid:", motherboard_item.orig_id)
        try:
            motherboard_supports = parse_motherboard_support_lists(motherboard_item, support_page)
        except Exception as e:
            print("start_parser_motherboard_support: exception", e)
            traceback.print_exception(type(e), e, e.__traceback__)
            continue

        counts = {}
        for motherboard_support in motherboard_supports:
            counts[motherboard_support.type] = counts.get(motherboard_support.type, 0) + 1
        added = mbsr.add_many_new(motherboard_supports)
        print("gigabyte support:", motherboard_item.link, counts, "added:", added)
        if counts.get(MotherboardSupport.TYPE_CPU):
            utils.cache.set_json_cache(key_motherboard_support,
                                       {"link": support_page, "pid": motherboard_item.orig_id, "counts": counts})
        else:
            # not marked as done: the next run tries this board again
            print("motherboard_support_result is empty:", motherboard_item.link)

    return []


def parse_motherboard_support_lists(motherboard_item, support_page):
    pid = str(motherboard_item.orig_id or "").strip()
    if not pid.isdigit():
        print("Error: gigabyte product id not found:", motherboard_item.link)
        return []
    rows = []
    rows += [new_support(motherboard_item, MotherboardSupport.TYPE_CPU, row) for row in cpu_rows(pid, support_page)]
    rows += [new_support(motherboard_item, MotherboardSupport.TYPE_MEMORY, row) for row in memory_rows(pid, support_page)]
    rows += [new_support(motherboard_item, MotherboardSupport.TYPE_DEVICE, row) for row in storage_rows(pid, support_page)]
    return rows


def new_support(motherboard_item, type, row):
    return MotherboardSupport(id=None, mb_item_id=motherboard_item.id, type=type, data=json.dumps(row))


def cell_text(cell):
    return " ".join(cell.get_text(" ").replace("‎", "").replace("​", "").split())


# ---------- CPU ----------

def cpu_rows(pid, support_page):
    # one table: "Socket AM4" row, board model and PCB rows, then the header row (Vendor, CPU Model, ...) and the CPUs
    content = utils.download.browser_fetch(CPU_LIST_URL, support_page, method="POST",
                                           body=f"Value={pid}&Type=Product",
                                           is_valid=lambda text: "<table" in text or "<tr" in text)
    if content is None:
        return []
    return parse_cpu_rows(content)


def parse_cpu_rows(content):
    soup = BeautifulSoup(content, "lxml")
    socket = None
    header = None
    rows = []
    for tr in soup.select("tr"):
        cells = [cell_text(cell) for cell in tr.select("th, td")]
        if not cells:
            continue
        if header is None:
            if len(cells) == 1 and cells[0].lower().startswith("socket"):
                socket = re.sub(r"(?i)^socket\s*", "", cells[0]).strip() or None
            elif cells[0].lower() == "vendor":
                header = cells
            continue
        if len(cells) != len(header) or not any(cells):
            continue
        row = dict(zip(header, cells))
        if not row.get("CPU Model") or row["CPU Model"] == "CPU Model":
            continue  # empty or a repeated header row
        if socket:
            row["Socket"] = socket
        rows.append(row)
    return rows


# ---------- memory ----------

def memory_rows(pid, support_page):
    # boards from about 2022 on have their memory list here, one table per CPU series;
    # older boards only have a PDF (not collected) and the request fails
    content = utils.download.browser_fetch(MEMORY_LIST_URL, support_page, method="POST", body=f"id={pid}",
                                           is_valid=lambda text: "memory-support-table" in text)
    if content is None:
        return []
    return parse_memory_rows(content)


def parse_memory_rows(content):
    soup = BeautifulSoup(content, "lxml")
    group_names = {option.get("value"): cell_text(option) for option in soup.select("select option") if option.get("value")}
    rows = []
    for table in soup.select("table"):
        wrapper = table.find_parent(attrs={"data-tableid": True})
        group = group_names.get(wrapper.get("data-tableid")) if wrapper is not None else None
        for row in table_rows(table):
            dimm = [label.split()[-1] for label, value in row.items()
                    if label.lower().startswith("memory socket") and value.strip().lower() == "v"]
            row = {label: value for label, value in row.items() if not label.lower().startswith("memory socket")}
            row["DIMM"] = ",".join(dimm)
            if group:
                row["notice"] = group
            rows.append(row)
    return rows


def table_rows(table):
    # rows of a table whose header takes several rows (colspan / rowspan): a column's label is its
    # header texts from top to bottom ("Memory socket support 1")
    header_rows = []
    body_rows = []
    for tr in table.select("tr"):
        cells = tr.find_all(["th", "td"], recursive=False)
        if not cells:
            continue
        if not body_rows and all(cell.name == "th" for cell in cells):
            header_rows.append(cells)
        else:
            body_rows.append(cells)

    grid = {}  # (row, column) -> label
    for r, cells in enumerate(header_rows):
        c = 0
        for cell in cells:
            while (r, c) in grid:
                c += 1
            colspan = int(cell.get("colspan") or 1)
            rowspan = int(cell.get("rowspan") or 1)
            for dr in range(rowspan):
                for dc in range(colspan):
                    grid[(r + dr, c + dc)] = cell_text(cell)
            c += colspan
    width = max([c for (_, c) in grid] or [-1]) + 1
    labels = []
    for c in range(width):
        parts = []
        for r in range(len(header_rows)):
            part = grid.get((r, c))
            if part and part not in parts:
                parts.append(part)
        labels.append(" ".join(parts))

    rows = []
    for cells in body_rows:
        values = [cell_text(cell) for cell in cells]
        if len(values) != width or not any(values):
            continue
        rows.append(dict(zip(labels, values)))
    return rows


# ---------- storage ----------

def storage_rows(pid, support_page):
    # the storage list is one list GIGABYTE validated across its boards (stored in a file shared by all of
    # them); it is linked to the boards whose support page shows it. Older boards only have PDFs.
    content = utils.download.browser_fetch(STORAGE_LIST_URL.format(pid), support_page,
                                           is_valid=lambda text: isinstance((parse_json(text) or {}).get("data"), list))
    data = parse_json(content)
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        return []
    rows = []
    for table in data["data"]:
        path = table.get("totalViewPath") if isinstance(table, dict) else None
        if not path:
            continue
        table_data = parse_json(utils.download.browser_fetch(
            SITE + path, support_page, is_valid=lambda text: isinstance((parse_json(text) or {}).get("items"), list)))
        if not isinstance(table_data, dict):
            continue
        labels = {column.get("key"): column.get("label") for column in table_data.get("columnsTitle") or []}
        for item in table_data.get("items") or []:
            if not isinstance(item, dict):
                continue
            row = {(labels.get(key) or key): " ".join(str(value).split()) if value is not None else ""
                   for key, value in item.items()}
            if row:
                rows.append(row)
    return rows


def parse_json(content):
    if content is None:
        return None
    try:
        data = json.loads(content)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None
