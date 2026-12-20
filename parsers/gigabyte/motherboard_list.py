from bs4 import BeautifulSoup

from models.motherboard_item import MotherboardItem
from models.manufacturer import Manufacturer
import utils
import utils.download

start_url = "https://www.gigabyte.com/Ajax/Product/GetConsumerListPageInfo"
# the list request is refused unless a gigabyte.com page sends it (Akamai), see utils.download.browser_fetch
start_page = "https://www.gigabyte.com/Motherboard"
# ClassKey 2 = motherboards. The site answers with the whole list in one page when asked for a big one.
PAGE_SIZE = 500
MAX_PAGES = 20


def start_parser_moterboard_list():
    motherboards_items = []  # MotherboardItem[]
    seen = set()
    for page in range(1, MAX_PAGES + 1):
        print(f"Start scrape Page: {page} url: {start_url}")
        content = utils.download.browser_fetch(
            start_url, start_page, method="POST",
            body=f"ClassKey=2&PageNumber={page}&PageSize={PAGE_SIZE}",
            is_valid=lambda text: "product_list_box" in text)
        if content is None:
            break  # past the last page (or blocked): nothing is cached

        page_items = parse_content(content)
        new_items = []
        for item in page_items:
            if item.link not in seen:
                seen.add(item.link)
                new_items.append(item)
        print(f"Motherboards items: {len(new_items)}")
        motherboards_items += new_items
        # the last page is the one with fewer products (counted before products without a link are dropped)
        if len(BeautifulSoup(content, "html.parser").select("div.product_list_box")) < PAGE_SIZE:
            break

    return motherboards_items


def parse_content(content):
    # parse content to get items list of motherboards from gigabyte website with beautifulsoup
    soup = BeautifulSoup(content, "html.parser")
    motherboards_items = []
    for item in soup.select("div.product_list_box"):
        link = item.select_one("div.product_info_text_col a")
        if link is None or not link.get("href"):
            continue
        orig_id = item.select_one("input.compareCheckBox")
        orig_id = orig_id.get("product-num", "") if orig_id is not None else ""
        name = " ".join(link.get_text(" ").split())
        url = link["href"]
        if url.startswith("/"):
            url = "https://www.gigabyte.com" + url
        description = item.select_one("div.product_info_summary div.gs-summary div")
        description = " ".join(description.get_text(" ").split()) if description is not None else ""

        motherboards_items.append(MotherboardItem(0, orig_id, name, "", url, description, "", Manufacturer().GIGABYTE))

    return motherboards_items
