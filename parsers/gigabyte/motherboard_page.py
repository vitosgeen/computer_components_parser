from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
import utils
import utils.download
import utils.utils

# not motherboards: accessories that the motherboard list also holds
SKIPPED_LINKS = ["GC-TPM", "-Bridge", "MiniSAS", "GP-OP-AMP", "GP-TN90", "GC-CI"]


def is_skipped(link):
    return any(part in link for part in SKIPPED_LINKS)


def is_board_page(content):
    # a block page (Akamai "Access Denied") has no product title
    return content is not None and "model-base-info-title" in content


def start_parser_motherboard_pages(mbir):
    # get all gigabyte motherboard items from db
    motherboard_items = mbir.getAllMotherboardsByManufacturer(Manufacturer().GIGABYTE)
    motherboard_overviews_result = []
    for motherboard_item in motherboard_items:
        if is_skipped(motherboard_item.link):
            continue
        motherboard_overviews = start_parser_motherboard_page(motherboard_item)
        if not motherboard_overviews:
            print("Error: gigabyte motherboard page not parsed:", motherboard_item.link)
            continue
        print("motherboard_overviews: ", len(motherboard_overviews))
        for motherboard_overview in motherboard_overviews:
            motherboard_overview.mb_item_id = motherboard_item.id
            motherboard_overviews_result.append(motherboard_overview)

    return motherboard_overviews_result


def start_parser_motherboard_page(motherboard_item):
    print("start_parser_motherboard_page: ", motherboard_item.link, motherboard_item.id)
    content = utils.download.browser_get_page(motherboard_item.link, is_valid=is_board_page)
    if content is None:
        return None
    return parse_motherboard_page(content, motherboard_item)


def parse_motherboard_page(content, motherboard_item):
    soup = BeautifulSoup(content, "html.parser")
    links = parse_motherboard_overview_links(soup, motherboard_item)
    if len(links) == 0:
        print("Error: gigabyte motherboard overview links not found:", motherboard_item.link)
        return None
    motherboard_overviews = links
    motherboard_overviews += parse_motherboard_name_model(soup, motherboard_item)
    motherboard_overviews += parse_motherboard_description(soup, motherboard_item)
    motherboard_overviews += parse_motherboard_image(soup, motherboard_item)
    return motherboard_overviews


def new_overview(motherboard_item, type, text):
    return MotherboardOverview(0, motherboard_item.id, type, text)


def parse_motherboard_overview_links(soup, motherboard_item):
    # the page tabs: "Key Features" (or "Overview" on old boards), "Specifications", "Support"
    board_path = "/" + "/".join(motherboard_item.link.split("/")[3:5])
    motherboard_overviews = []
    seen = set()
    for item in soup.select("a[href]"):
        text = item.get_text(" ", strip=True).lower()
        href = item["href"].split("#")[0].split("?")[0]
        path = "/" + "/".join(href.split("/")[3:]) if href.startswith("http") else href
        if path != board_path and not path.startswith(board_path + "/"):
            continue  # a link to another board (or another revision of it)
        if text in ("key features", "overview"):
            type_item = MotherboardOverview.TYPE_LINK_OVERVIEW
        elif text == "specifications":
            type_item = MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC
        elif text == "support":
            type_item = MotherboardOverview.TYPE_LINK_SUPPORT
        else:
            continue
        href = utils.utils.absolute_url(href, motherboard_item.link)
        if (type_item, href) in seen:
            continue
        seen.add((type_item, href))
        motherboard_overviews.append(new_overview(motherboard_item, type_item, href))
    return motherboard_overviews


def parse_motherboard_name_model(soup, motherboard_item):
    title = soup.select_one("h1.model-base-info-title")
    if title is None:
        return []
    name = " ".join(title.get_text(" ").split())
    return [new_overview(motherboard_item, MotherboardOverview.TYPE_NAME, name),
            new_overview(motherboard_item, MotherboardOverview.TYPE_MODEL, name)]


# key features, first selector that matches wins: the summary next to the product photo on
# current pages, the header summary on most others, then the old key-feature page text
DESCRIPTION_SELECTORS = [
    ".section-summary .summary-text li",
    ".model-base-info-summary li",
    ".KeyfeatureParseContenArea #keyf li",
    "main .text ul li",
]
DESCRIPTION_MIN_LENGTH = 10
DESCRIPTION_MAX_ROWS = 20


def parse_motherboard_description(soup, motherboard_item):
    for selector in DESCRIPTION_SELECTORS:
        lines = []
        for element in soup.select(selector):
            if element.find("li") is not None:
                continue
            line = " ".join(element.get_text(" ").replace("​", "").split())
            if len(line) >= DESCRIPTION_MIN_LENGTH and line not in lines:
                lines.append(line)
        if lines:
            return [new_overview(motherboard_item, MotherboardOverview.TYPE_DESCRIPTION, line)
                    for line in lines[:DESCRIPTION_MAX_ROWS]]
    return []


# product photos: the gallery next to the title, else og:image (the product photo, also on boards
# without a gallery), else the picture of the key-feature summary


def image_src(element):
    for attribute in ("data-src", "src"):
        value = element.get(attribute)
        if value and not value.startswith("data:"):
            return value
    srcset = element.get("srcset")
    if srcset:
        return srcset.split(",")[0].strip().split(" ")[0]
    return None


def image_urls(soup, selector, motherboard_item):
    urls = []
    for element in soup.select(selector):
        src = image_src(element)
        if not src:
            continue
        src = utils.utils.absolute_url(src, motherboard_item.link)
        if src not in urls:
            urls.append(src)
    return urls


def parse_motherboard_image(soup, motherboard_item):
    urls = image_urls(soup, "[class*=gallery] img", motherboard_item)
    if not urls:
        og_image = soup.select_one('meta[property="og:image"]')
        if og_image is not None and og_image.get("content"):
            urls = [utils.utils.absolute_url(og_image["content"], motherboard_item.link)]
    if not urls:
        urls = image_urls(soup, ".section-summary .summary-img img", motherboard_item)
    return [new_overview(motherboard_item, MotherboardOverview.TYPE_IMAGE, url) for url in urls]
