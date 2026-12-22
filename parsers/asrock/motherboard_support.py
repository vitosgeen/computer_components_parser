import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_support import MotherboardSupport
from parsers.asrock.site import encode_url, get, get_board_page, get_json, is_blocked, is_missing, list_url, site_url
import utils.support_marker

# The JSON lists are one flat array of values; the columns are in the script of the site (/mb/product.js).
# "Note" is the last value of a CPU row, the site prints it next to the socket ("AM4*").
AMD_CPU = ["Socket", "Family", "Model", "Power", "Core", "Frequency"]
INTEL_CPU = ["Socket", "Family", "Number", "Core", "Frequency"]
CPU_COLUMNS = [
    (("FM1", "FM2", "FM2+", "AM1", "AM4", "TR4"), AMD_CPU + ["Cache", "CPU Rev.", "Validated BIOS"]),
    (("AM5",), AMD_CPU + ["L2 Cache", "L3 Cache", "CPU Rev.", "Validated BIOS"]),
    (("sTRX4", "sWRX8", "sTR5", "TR5"), AMD_CPU + ["Cache", "Validated BIOS"]),
    (("AM3+", "AM3", "AM2+", "AM2"), AMD_CPU + ["FSB", "L2 Cache", "L3 Cache", "CPU Rev.", "Validated BIOS"]),
    (("939", "754", "462"), ["Socket", "Family", "Model", "Frequency", "FSB", "Cache", "CPU Rev.", "Validated BIOS"]),
    (("1150",), ["Socket", "Family", "Model", "Core", "Frequency", "Cache", "Power", "Validated BIOS"]),
    (("478",), INTEL_CPU + ["FSB", "Cache", "Validated BIOS"]),
    (("2066", "1200", "1151", "2011-3", "4677", "1851", "1700"), INTEL_CPU + ["Cache", "Power", "Validated BIOS"]),
    (("FP6",), ["Socket", "Family", "Number", "Power", "Core", "Frequency", "Validated BIOS"]),
]
OTHER_CPU_COLUMNS = INTEL_CPU + ["FSB", "Cache", "Power", "Validated BIOS"]
# the memory lists of a board are files next to its page, one per CPU family; the page names them. For boards whose page
# is behind the bot check (site.py) the names most other boards of the socket have are tried on the main site, until
# the first one that is not there: many requests for missing files bring the bot check to the main site as well
MEMORY_PAGES = {
    "AM4": ["VM", "RN", "MS", "CEZ"],
    "AM5": ["GNR", "RAP", "PHX"],
    "1700": ["ADL", "RPL"],
    "1851": ["ARL", "ARLK"],
}
M2_COLUMNS = ["Vender", "Size", "Interface", "Length", "Part No."]


def start_parser_motherboard_support(mbir, mbsr):
    # stored board by board, so nothing is returned for the caller to store again
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().ASROCK):
        if utils.support_marker.is_done(motherboard_item, mbsr.db):
            print("support is already collected:", motherboard_item.link)
            continue
        if is_blocked(site_url):
            break
        lists = {
            MotherboardSupport.TYPE_CPU: get_cpu_list(motherboard_item.title),
            MotherboardSupport.TYPE_DEVICE: get_storage_list(motherboard_item.title),
            MotherboardSupport.TYPE_MEMORY: get_memory_lists(motherboard_item),
        }
        rows = [(type, json.dumps(row)) for type, list in lists.items() for row in list or []]
        added = mbsr.add_many_new([MotherboardSupport(id=None, mb_item_id=motherboard_item.id, type=type, data=data)
                                   for type, data in dict.fromkeys(rows)])
        print("asrock support:", motherboard_item.title, {type: "not read" if list is None else len(list) for type, list in lists.items()},
              "added:", added)
        # otherwise the next run tries this board again
        if None not in lists.values():
            utils.support_marker.mark_done(motherboard_item, mbsr.db)


# every get_* below: rows as {column: text}, [] when the site has no such list, None when it could not be read

def get_cpu_list(model):
    answer = get_json(list_url("CPU", model), lambda answer: isinstance(answer, dict) and is_list_answer(answer))
    return None if answer is None else parse_cpu_list(answer)


def is_list_answer(answer):
    return isinstance(answer.get("contents"), list) if answer.get("status") == "ok" else "not found" in str(answer.get("message")).lower()


def parse_cpu_list(answer):
    if answer.get("status") != "ok":
        return []
    columns = next((columns for sockets, columns in CPU_COLUMNS if answer.get("socket") in sockets), OTHER_CPU_COLUMNS)
    if answer.get("bootable") == 1:
        columns = columns + ["Bootable since BIOS"]
    rows = split_rows(answer["contents"], columns + ["Note"])
    for row in rows or []:
        row["Socket"] += row.pop("Note")
    return rows


def get_storage_list(model):
    answer = get_json(list_url("Storage", model), lambda answer: isinstance(answer, list) and len(answer) > 1 and all(isinstance(part, dict) for part in answer)
                      and all(is_list_answer(part) for part in answer[1:]))
    return None if answer is None else parse_storage_list(answer)


def parse_storage_list(answer):
    """[{"model", "status"}, {"type": "PCIe SSD", "status": "na"}, {"type": "Blazing M.2", "status": "ok", "contents": [...]}, ...]"""
    result = []
    for number, part in enumerate(answer):
        if number == 0 or part.get("status") != "ok":
            continue
        columns = {1: ["Vender", "Size", "Interface", "Part No."], 2: ["Vender", "Size", "Part No."],
                   9: ["Vender", "Size", "Interface", "Part No."]}.get(number, M2_COLUMNS)
        rows = split_rows(part["contents"], columns)
        if rows is None:
            return None
        result += rows
    return result


def split_rows(values, columns):
    if len(values) % len(columns):
        print("Error: asrock support list does not fit the columns:", columns, values[:len(columns) + 1])
        return None
    values = [clean(value) for value in values]
    return [dict(zip(columns, values[i:i + len(columns)])) for i in range(0, len(values), len(columns))]


def clean(value):
    value = "" if value is None else str(value)
    if "<" in value or "&" in value:
        value = BeautifulSoup(f"<p>{value}</p>".replace("<br>", " ").replace("<br/>", " ").replace("<br />", " "), "html.parser").get_text()
    return " ".join(value.split())


def get_memory_lists(motherboard_item):
    """All memory lists of the board: newer boards have one for every CPU family."""
    url, soup = get_board_page(motherboard_item.link)
    known = soup is not None
    if known:
        pages = parse_memory_pages(str(soup))
    elif url.startswith(site_url):
        return None
    else:
        url = motherboard_item.link
        # boards without such files have the list in the database of the site; asked first, it is one request
        rows = get_memory_json(motherboard_item.title)
        if rows is None or rows:
            return rows
        pages = [f"Memory-{name}.asp" for name in MEMORY_PAGES.get(board_socket(motherboard_item), [])]
    result = []
    for page in pages:
        page = encode_url(urljoin(url, page))
        content = get(page, lambda text: "<table" in text)
        if content is None and not known and is_missing(page):
            break
        rows = parse_memory_list(BeautifulSoup(content, "html.parser")) if content is not None else None
        if rows is None:
            print("Error: asrock memory list not read:", page)
            return None
        result += rows
    return result or (get_memory_json(motherboard_item.title) if known else [])


def board_socket(motherboard_item):
    """The list of boards keeps it in the description: "Z890 Taichi1851 (ATX)"."""
    return (motherboard_item.description or "").removeprefix(motherboard_item.title).split(" (")[0]


def get_memory_json(model):
    answer = get_json(list_url("Memory", model), lambda answer: isinstance(answer, dict) and is_list_answer(answer))
    return None if answer is None else parse_memory_json(answer)


def parse_memory_json(answer):
    if answer.get("status") != "ok":
        return []
    rows = split_rows(answer["contents"], ["Type", "RAM Speed", "Size", "", "Module", "Chip", "Chip Part No", "SS/DS", "DIMM Socket Support",
                                           "Dual Channel", "Triple Channel", "Quad Channel", "OC", "Note"])
    for row in rows or []:
        row["OC"] = "v" if row["OC"] == "True" else ""
        # the number of modules ("2/4"); lists of old boards have a mark for a single channel here
        count = row["DIMM Socket Support"]
        row["DIMM Socket Support"] = count.replace("/", ",") if re.fullmatch(r"\d(/\d)*", count) else ""
        row["notice"] = "Memory QVL"
    return rows


def parse_memory_pages(page):
    """The script of the board page names them: $('#Memory').load('Memory-ADL.asp')"""
    return list(dict.fromkeys(re.findall(r"""\$\(['"]#Memory['"]\)\.load\(['"]([^'"]+)['"]""", page)))


def parse_memory_list(soup):
    title = soup.select_one("h3")
    notice = clean(title.decode_contents()) if title else ""
    result = []
    for table in soup.select("table"):
        # the vendor column has a filter instead of a title
        columns = ["" if cell.select_one("select") else clean(cell.decode_contents()) for cell in table.select("thead th")]
        for row in table.select("tbody tr"):
            cells = [clean(cell.decode_contents()) for cell in row.find_all("td", recursive=False)]
            if not any(cells):
                continue
            while len(cells) > len(columns) and not cells[-1]:
                cells.pop()  # some lists have an empty cell too many
            if len(cells) != len(columns):
                print("Error: asrock memory row does not fit the columns:", columns, cells)
                return None
            result.append({**dict(zip(columns, cells)), "notice": notice})
    return result
