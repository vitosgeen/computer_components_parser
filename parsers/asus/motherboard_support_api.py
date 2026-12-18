# ASUS CPU / memory / device support lists, read from the JSON APIs behind the support pages
# instead of clicking through the pages in Chrome.
#
# www.asus.com: ids (pdid, pdhashedid, model) come from the support page HTML;
#   CPU:    /support/api/product.asmx/GetPDQVLCPU, or the flat /support/webapi/ProductV2/GetPDCPUList
#   memory: /support/api/product.asmx/GetPDQVLMemory,  device: GetPDQVLDevice
# rog.asus.com: id is the product group id (m1Id) from the page's JSON-LD, model is the URL slug;
#   /support/webapi/product/GetPDQVLCPU | GetPDQVLMemory | GetPDQVLDevice
import html
import json
import re
import time
from urllib.parse import quote

from models.motherboard_support import MotherboardSupport
import utils
import utils.download
import utils.utils

# one big page: the API's Count changes between calls, so paging through small pages can skip or repeat rows
PAGE_SIZE = 5000

# column names from the API that differ from the keys already stored (and read by the Laravel app)
KEY_ALIASES = {
    "CPU No": "CPU No.",
    "Part No": "Part No.",
}


ALL_TYPES = (MotherboardSupport.TYPE_CPU, MotherboardSupport.TYPE_MEMORY, MotherboardSupport.TYPE_DEVICE)


def get_motherboard_supports(motherboard_item, support_link, types=ALL_TYPES):
    """Return (MotherboardSupport rows, complete) for the requested list types. complete is False when
    any of them failed, so the caller can store what it got but must not mark the board as done."""
    try:
        if "rog.asus.com" in support_link:
            lists = get_supports_rog(motherboard_item, support_link, types)
        else:
            lists = get_supports_www(support_link, types)
    except Exception as e:
        print("motherboard_support_api: failed for %s: %s" % (support_link, e))
        return [], False
    if lists is None:
        return [], False

    supports = []
    complete = True
    for type, data_rows in lists.items():
        if data_rows is None:
            complete = False
            continue
        for data_row in data_rows:
            supports.append(MotherboardSupport(id=None, mb_item_id=motherboard_item.id, type=type, data=json.dumps(data_row)))
    print("motherboard_support_api: %s -> %s%s" % (
        support_link, {t: (None if r is None else len(r)) for t, r in lists.items()}, "" if complete else " (incomplete)"))
    return supports, complete


# ---------- www.asus.com ----------

def get_supports_www(support_link, types=ALL_TYPES):
    content = utils.download.download_file(support_link)
    ids = parse_www_ids(content or "")
    if ids is None:
        print("motherboard_support_api: ids not found on %s" % support_link)
        # a block or error page must not stay in the download cache
        utils.download.delete_cached_file(support_link)
        return None
    base = "https://www.asus.com/support/api/product.asmx/"
    query = "website=global&model=%s&pdhashedid=%s&pdid=%s&siteID=www&sitelang=" % (ids["model"], ids["pdhashedid"], ids["pdid"])

    lists = {}
    if MotherboardSupport.TYPE_CPU in types:
        cpu = get_qvl_list(base + "GetPDQVLCPUCOL?" + query, base + "GetPDQVLCPU?" + query + "&keyword=")
        if cpu is not None and len(cpu) == 0:
            # older boards publish the CPU list only in the flat format
            cpu = get_www_cpu_list("https://www.asus.com/support/webapi/ProductV2/GetPDCPUList?" + query)
        lists[MotherboardSupport.TYPE_CPU] = cpu
    if MotherboardSupport.TYPE_MEMORY in types:
        lists[MotherboardSupport.TYPE_MEMORY] = get_qvl_list(base + "GetPDQVLMemoryCOL?" + query,
            base + "GetPDQVLMemory?" + query + "&Vendors=&Size=&RAMSpeed=&DIMM=&ECCDIMM=&XMPEXPO=&keyword=&CPUSeries=")
    if MotherboardSupport.TYPE_DEVICE in types:
        lists[MotherboardSupport.TYPE_DEVICE] = get_qvl_list(base + "GetPDQVLDeviceCOL?" + query, base + "GetPDQVLDevice?" + query + "&keyword=&Series=")
    return lists


def parse_www_ids(content):
    # the page embeds its API calls, e.g. GetPDSupportTab?website=global&model=X&pdhashedid=Y&pdid=Z
    content = html.unescape(content)
    match = re.search(r'GetPDSupportTab\?[^"\'\s<>]*', content)
    if match is None:
        return None
    url = match.group(0)
    ids = {}
    for name in ["model", "pdhashedid", "pdid"]:
        value = re.search(r'[?&]' + name + r'=([^&"\'\\\s]+)', url)
        if value is None:
            return None
        ids[name] = value.group(1)
    return ids


def get_www_cpu_list(url):
    # flat format: {"CPU": "Ryzen 9 PRO 9965X3D (4.3GHz, 170W, 128MB, 16, )", "PcbVersion": "all", "BiosVersion": "1681", "Memo": ""}
    data = fetch_json_with_retry(url)
    if data is None:
        return None
    return [parse_flat_cpu(item) for item in data.get("Obj") or []]


def parse_flat_cpu(item):
    cpu = (item.get("CPU") or "").strip()
    # the raw string stays; the fields are parsed out of it (see utils.utils.parse_cpu_string)
    row = {"CPU": cpu}
    row.update(utils.utils.parse_cpu_string(cpu))
    row["Validated since BIOS"] = item.get("BiosVersion") or ""
    row["Validated since PCB"] = item.get("PcbVersion") or ""
    row["Note"] = item.get("Memo") or ""
    return row


# ---------- rog.asus.com ----------

def get_supports_rog(motherboard_item, support_link, types=ALL_TYPES):
    content = utils.download.download_file(support_link)
    match = re.search(r'"productGroupID"\s*:\s*"?(\d+)', content or "")
    if match is None:
        print("motherboard_support_api: m1Id not found on %s" % support_link)
        # a block or error page must not stay in the download cache
        utils.download.delete_cached_file(support_link)
        return None
    m1id = match.group(1)
    model = motherboard_item.link.split("?")[0].split("#")[0].rstrip("/").split("/")[-1]
    base = "https://rog.asus.com/support/webapi/product/"
    query = "website=global&model=%s&pdid=0&m1Id=%s&systemCode=rog" % (quote(model), m1id)

    lists = {}
    if MotherboardSupport.TYPE_CPU in types:
        cpu = get_qvl_list(base + "GetPDQVLCPUCOL?" + query, base + "GetPDQVLCPU?" + query + "&keyword=")
        if cpu is not None and len(cpu) == 0:
            # newer boards publish the CPU list only in the flat format, as on www.asus.com
            cpu = get_www_cpu_list(base + "GetPDCPUList?" + query)
        lists[MotherboardSupport.TYPE_CPU] = cpu
    if MotherboardSupport.TYPE_MEMORY in types:
        lists[MotherboardSupport.TYPE_MEMORY] = get_qvl_list(base + "GetPDQVLMemoryCOL?" + query, base + "GetPDQVLMemory?" + query + "&keyword=")
    if MotherboardSupport.TYPE_DEVICE in types:
        lists[MotherboardSupport.TYPE_DEVICE] = get_qvl_list(base + "GetPDQVLDeviceCOL?" + query, base + "GetPDQVLDevice?" + query + "&keyword=")
    return lists


# ---------- shared ----------

def get_qvl_list(columns_url, list_url):
    """All rows of a QVL list with the API keys (CPUNo) renamed to the column titles (CPU No.).
    Returns None when the columns or any page could not be read, [] when the list is really empty."""
    columns = fetch_json_with_retry(columns_url)
    if columns is None:
        # without the column titles the rows would be stored under raw API keys
        print("motherboard_support_api: columns failed: %s" % columns_url)
        return None
    names = {}
    for column in columns.get("Obj") or []:
        name = column.get("Name") or column.get("Key")
        names[column.get("Key")] = KEY_ALIASES.get(name, name)

    rows = []
    page = 1
    while True:
        data = fetch_json_with_retry(list_url + "&PageSize=%d&PageIndex=%d" % (PAGE_SIZE, page))
        if data is None:
            print("motherboard_support_api: page %d failed: %s" % (page, list_url))
            return None
        items = data.get("Obj") or []
        for item in items:
            rows.append({names.get(key, key): value for key, value in item.items()})
        total = int(data.get("Count") or 0)
        if len(items) == 0 or len(rows) >= total:
            break
        page += 1
    return rows


def fetch_json_with_retry(url, attempts=3):
    # the API fails now and then; a failed answer is not cached, so the next attempt asks again
    for attempt in range(attempts):
        data = fetch_json(url)
        if data is not None:
            return data
        if attempt < attempts - 1:
            time.sleep(5 * (attempt + 1))
    return None


def fetch_json(url):
    """Return the API's Result object, or None. A response that is not a successful API answer is not kept in the cache."""
    content = utils.download.download_file(url)
    if content is None:
        return None
    try:
        data = json.loads(content)
    except ValueError:
        data = None
    if not isinstance(data, dict) or data.get("Status") != "SUCCESS" or not isinstance(data.get("Result"), dict):
        print("motherboard_support_api: unexpected answer, not cached: %s" % url)
        utils.download.delete_cached_file(url)
        return None
    return data["Result"]
