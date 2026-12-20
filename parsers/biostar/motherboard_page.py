# Biostar pages are plain HTML: the board page (introduction.php) names the tabs and shows the product
# photos, every tab (mb_overview.php, mb_content.php, mb_cpu.php ...) is a page of its own. No Chrome needed.
import random

from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
import utils.download
import utils.utils

# tab page -> overview type; the other tabs (awards, downloads, media ...) are not collected
TAB_TYPES = {
    "mb_overview.php": MotherboardOverview.TYPE_LINK_OVERVIEW,
    "mb_content.php": MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC,
    "mb_cpu.php": MotherboardOverview.TYPE_LINK_SUPPORT,
    "mb_memory.php": MotherboardOverview.TYPE_LINK_SUPPORT,
    "mb_storage.php": MotherboardOverview.TYPE_LINK_SUPPORT,
    "mb_m2.php": MotherboardOverview.TYPE_LINK_SUPPORT,
}


def start_parser_motherboard_pages(mbir):
    motherboard_overviews_result = []
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().BIOSTAR):
        motherboard_overviews = start_parser_motherboard_page(motherboard_item)
        # one unusual board must not stop the others
        if not motherboard_overviews:
            print("Error: biostar motherboard page not parsed:", motherboard_item.link)
            continue
        motherboard_overviews_result += motherboard_overviews
    return motherboard_overviews_result


def get_page(url, selector):
    """Parsed page of the site, None when it is not there or has no `selector` (a block or error page:
    it does not stay in the cache, so the next run asks again). Cached pages are read without the pause."""
    content = utils.download.download_file(url, sleep_time=random.randint(1, 3))
    if content is None:
        return None
    soup = BeautifulSoup(content, "html.parser")
    if soup.select_one(selector) is None:
        print("Error: biostar page without", selector + ", not kept:", url)
        utils.download.delete_cached_file(url)
        return None
    return soup


def start_parser_motherboard_page(motherboard_item):
    print("start_parser_motherboard_page: ", motherboard_item.link, motherboard_item.id)
    soup = get_page(motherboard_item.link, "[route]")
    if soup is None:
        return []

    links = parse_tab_links(soup, motherboard_item.link)
    if not links:
        print("Error: biostar motherboard tab links not found:", motherboard_item.link)
        return []

    rows = list(links)
    rows += [(MotherboardOverview.TYPE_MODEL, text) for text in texts(soup, ".info-block .info-text .main p")]
    rows += [(MotherboardOverview.TYPE_IMAGE, src) for src in parse_images(soup, motherboard_item.link)]
    descriptions = texts(soup, ".info-block .info-text .text ul li")
    for type, link in links:
        if type == MotherboardOverview.TYPE_LINK_OVERVIEW:
            overview = get_page(link, "div")
            if overview is not None:
                descriptions += texts(overview, ".info-detail-wrap .box-inner .text-wrap .text") or texts(overview, ".text-wrap .text")
    rows += [(MotherboardOverview.TYPE_DESCRIPTION, text) for text in descriptions if len(text) >= 10]
    return [MotherboardOverview(0, motherboard_item.id, type, text) for type, text in dict.fromkeys(rows)]


def parse_tab_links(soup, page_url):
    links = []
    for tab in soup.select("[route]"):
        route = (tab.get("route") or "").strip()
        type = TAB_TYPES.get(route.split("?")[0].split("/")[-1])
        if type is not None:
            # "mb_cpu.php?S_ID=1161&pname=X870E VALKYRIE&s_Cpu_mark="
            links.append((type, utils.utils.absolute_url(route, page_url).replace(" ", "%20").replace("+", "%2B")))  # "TB360-BTC D+"
    return list(dict.fromkeys(links))


def parse_images(soup, page_url):
    sources = [image.get("data-src") or image.get("src") for image in soup.select(".swiper-block .swiper-main img")]
    return [utils.utils.absolute_url(src, page_url).replace(" ", "%20") for src in sources if src]


def texts(soup, selector):
    found = (" ".join(element.get_text(" ").split()) for element in soup.select(selector))
    return [text for text in found if text]
