import re
import random
from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
import utils
import utils.download
import utils.utils

def start_parser_motherboard_pages(mbir, mbor=None):
    # get all asus motherboard items from db
    motherboard_items = mbir.getAllMotherboardsByManufacturer(Manufacturer().ASUS)
    motherboard_overviews_result = []
    for motherboard_item in motherboard_items:
        # boards that already have a description and images are not parsed again:
        # a page parsed by newer selectors would store the same pictures under other URLs
        if mbor is not None \
                and mbor.getOverviewsByMbItemIdType(motherboard_item.id, MotherboardOverview.TYPE_DESCRIPTION) \
                and mbor.getOverviewsByMbItemIdType(motherboard_item.id, MotherboardOverview.TYPE_IMAGE):
            continue
        # start parse asus motherboard page
        motherboard_overviews = start_parser_motherboard_page(motherboard_item)
        if motherboard_overviews is None:
            continue
        # a type the board already has is not added again (same reason as above)
        stored_types = set()
        if mbor is not None:
            stored_types = {t for t in {o.type for o in motherboard_overviews}
                            if mbor.getOverviewsByMbItemIdType(motherboard_item.id, t)}
        for motherboard_overview in motherboard_overviews:
            if motherboard_overview.type in stored_types:
                continue
            motherboard_overview.mb_item_id = motherboard_item.id
            motherboard_overviews_result.append(motherboard_overview)
    
    return motherboard_overviews_result
        
def start_parser_motherboard_page(motherboard_item):

    print("start_parser_motherboard_page: ", motherboard_item.link)

    motherboard_overviews = []

    # random int for sleep time
    sleep_delay = random.randint(1, 5)

    # get content from overview page like motherboard_item.link
    content = utils.download.download_file(motherboard_item.link, sleep_time=sleep_delay)
    if content is None:
        return
    
    # parse content from overview page find type link_overview, link_technical_spec, link_support
    motherboard_overviews += parse_motherboard_overview_links(content, motherboard_item)
    motherboard_overviews += parse_motherboard_model(content, motherboard_item)
    motherboard_overviews += parse_motherboard_name(content, motherboard_item)
    motherboard_overviews += parse_motherboard_description(content, motherboard_item)
    motherboard_overviews += parse_motherboard_image(content, motherboard_item)

    return motherboard_overviews

def parse_motherboard_overview_page(motherboard):
    pass

def parse_motherboard_technical_spec_page(motherboard):
    pass

def parse_motherboard_support_page(motherboard):
    pass

def parse_motherboard_overview_links(content, motherboard_item):
    links_selectors = [
        "ul.mainTab li a[href]",
        "ul.tabList li a",
        ".asusOfficialProductMenu .mainTab li a[href]",
    ]
    soup = BeautifulSoup(content, "html.parser")
    motherboard_overview = []
    for selector in links_selectors:
        items = soup.select(selector)
        if len(items) == 0:
            continue
        # find link_overview, link_technical_spec, link_support
        for item in items:
            type_item = ""
            if "overview" in item.text.lower():
                type_item = MotherboardOverview.TYPE_LINK_OVERVIEW
            elif "features" in item.text.lower() or "spec" in item.text.lower():
                type_item = MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC
            elif "tech" in item.text.lower() or "spec" in item.text.lower():
                type_item = MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC
            elif "support" in item.text.lower():
                type_item = MotherboardOverview.TYPE_LINK_SUPPORT
            else:
                continue
            
            href = item.get("href")
            if href is None:
                continue
            if href.find("http") == -1:
                href = utils.utils.get_origin(motherboard_item.link) + href
            motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, type_item, href))
        


    if len(motherboard_overview) == 0:
        # the new asus.com layout renders the tabs with JavaScript, so build the links from the known URL scheme
        motherboard_overview = build_motherboard_overview_links(motherboard_item)
        print("Warning: asus motherboard overview links not found in html, built from url: %s" % motherboard_item.link)
    return motherboard_overview

# tab links follow a fixed scheme (checked on all previously parsed ASUS boards):
#   www.asus.com: <link>/techspec/ and <link>/helpdesk_knowledge/
#   rog.asus.com: <link>/spec/ and <link>/helpdesk/
def build_motherboard_overview_links(motherboard_item):
    base = motherboard_item.link.split("?")[0].split("#")[0].rstrip("/") + "/"
    if "rog.asus.com" in base:
        spec, support = "spec/", "helpdesk/"
    else:
        spec, support = "techspec/", "helpdesk_knowledge/"
    return [
        MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_LINK_OVERVIEW, base),
        MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC, base + spec),
        MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_LINK_SUPPORT, base + support),
    ]

def parse_motherboard_name(content, motherboard_item):
    motherboard_overview = []
    soup = BeautifulSoup(content, "html.parser")
    names_selectors = [
        "div[role=main] .KvSummary__productHeadiing__UPRDo",
        "div[role=main] h2.content__title",
        "div[role=main] .kv_info h1",
        "div[role=main] h1.tuf-title",
        ".product-content h1",
        "div[role=main]  h1.txt-linear_blue",
        "#sec-kv figure h1",
        "h1.product-title",
        "h1[class*=\"modelName\"]",
        # new asus.com layout (2026): the name is a div in the sticky header
        "div[class*=\"__modelName___\"]",
        # "titlle"
    ]
    for selector in names_selectors:
        name_elements = soup.select(selector)
        if len(name_elements) == 0:
            continue
        for name_element in name_elements:
            # if text contains "logo" that just replace it with one space
            if "logo" in name_element.text.lower():
                name_element.text = name_element.text.replace("logo", " ")
            motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_NAME, name_element.text))
        # the new layout repeats the header for mobile; one name is enough
        if selector.startswith("div[class*=\"__modelName___\"]"):
            motherboard_overview = motherboard_overview[:1]

    if len(motherboard_overview) == 0:
        print("Error: asus motherboard name not found: %s" % motherboard_item.link)
    
    return motherboard_overview

def parse_motherboard_model(content, motherboard_item):
    motherboard_overview = []
    soup = BeautifulSoup(content, "html.parser")
    models_selectors = [
        "div[role=main] h1",
        # new asus.com layout (2026): the model is a div in the sticky header
        "div[class*=\"__modelName___\"]",
    ]
    for selector in models_selectors:
        model_elements = soup.select(selector)
        if len(model_elements) == 0:
            continue
        for model_element in model_elements:
            class_model = model_element.get("class")
            if class_model is None:
                continue
            # class_model to string
            class_model = " ".join(class_model)
            if "modelName" in class_model:
                motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_MODEL, model_element.text))
                break
        if len(motherboard_overview) > 0:
            break

    if len(motherboard_overview) == 0 and motherboard_item.link.find("rog") != -1:
        return motherboard_overview
        
    if len(motherboard_overview) == 0:
        print("Error: asus motherboard model not found: %s" % motherboard_item.link)
    
    return motherboard_overview

DESCRIPTION_FIRST_ONLY = {"div[role=main] .content__info"}

def parse_motherboard_description(content, motherboard_item):
    description_selectors = [
        "div[role=main] .KvSummary__productIntro__1WXF- ul li",
        "div[role=main] #hd .text-content",
        "div[role=main] .content__info",
        "div[role=main] .kv_info p",
        "#kv.active .text p",
        "#sec-kv figure p",
        "div[role=main] section#kv .text h6",
        "div#sectionOverview .msect div.text div.descr:nth-of-type(1) p:not([class=\"point\"])",
        "div[role=main] section#sectionOverview > span > div:nth-of-type(1) > div:nth-of-type(1) p",
        ".maintitle .info.text-left",
        # "meta[name=description]"
    ]
    soup = BeautifulSoup(content, "html.parser")
    motherboard_overview = []

    for selector in description_selectors:
        description_elements = soup.select(selector)
        if len(description_elements) == 0:
            continue
        # ".content__info" is the intro first, then blocks about ASUS software (GlideX, DriverHub...)
        if selector in DESCRIPTION_FIRST_ONLY:
            description_elements = description_elements[:1]
        for description_element in description_elements:
            text = description_element.get_text("\n").strip()
            text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
            if text:
                motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_DESCRIPTION, text))
        # the selectors are alternative layouts: the first one that matches is the page's own
        if len(motherboard_overview) > 0:
            break

    # the new layouts (ROG especially) only have the summary in <meta name="description">
    if len(motherboard_overview) == 0:
        meta = soup.find("meta", attrs={"name": "description"})
        text = (meta.get("content") or "").strip() if meta else ""
        if text:
            motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_DESCRIPTION, text))
    if len(motherboard_overview) == 0:
        print("Error: asus motherboard description not found: %s" % motherboard_item.link)
    return motherboard_overview

def parse_motherboard_image(content, motherboard_item):
    image_selectors = [
        "#galleryThumbnails picture source",
        ".chart__img .figure__img img",
        "#sec-spec .section-content figure img",
        "#tuf-spec .image img",
        "#pageContent-spec figure img",
        "div[class*=\"KvSummary__imageWrapper\"] picture img",
        "#hd #kv img[alt]:not([alt=\"\"],[src*=\"icon\"])",
        "div[class*=\"_ProductImage_\"] > img",
        "#sec-kv figure img.pd",
        ".maintitle img.pic_dissipation",
        ".maintitle img.pd",
        ".pd_box img.pd",
        "div.hero img",
        "section#spec figure > img.lazyLoad[data-src]:not([data-src*=\"-m\"])",
        "#kv .pic img[alt]:not([alt=\"\"],[alt*=\"_\"])",
        "section#sectionOverview span > img",
    ]
    soup = BeautifulSoup(content, "html.parser")
    motherboard_overview = []

    for selector in image_selectors:
        image_elements = soup.select(selector)
        if len(image_elements) == 0:
            continue
        for image_element in image_elements:
            src = ""
            #if has srcset
            if image_element.get("srcset") is not None:
                src = image_element.get("srcset")
            # if has data-src
            elif image_element.get("data-src") is not None:
                src = image_element.get("data-src")
            # if has src
            elif image_element.get("src") is not None:
                src = image_element.get("src")
            else:
                continue
            src = full_size_image_url(src, motherboard_item.link)
            if src and src not in [overview.text for overview in motherboard_overview]:
                motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_IMAGE, src))
        # product photos come first in the list; later selectors match feature charts on the same page
        if len(motherboard_overview) > 0:
            break

    if len(motherboard_overview) == 0:
        meta = soup.find("meta", attrs={"property": "og:image"})
        src = full_size_image_url(meta.get("content"), motherboard_item.link) if meta else None
        if src:
            motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_IMAGE, src))

    if len(motherboard_overview) == 0:
        print("Error: asus motherboard image not found: %s" % motherboard_item.link)

    return motherboard_overview

def full_size_image_url(src, page_url):
    """Gallery thumbnails ("https://dlcdnwebimgs.asus.com/gain/<id>/w80/fwebp") -> the full image ("https://dlcdnwebimgs.asus.com/gain/<id>/").
    A srcset keeps only its first URL. Relative URLs are resolved against the page they came from."""
    if not src:
        return src
    parts = src.strip().split(",")[0].split()
    if not parts:
        return None
    src = utils.utils.absolute_url(parts[0], page_url)
    m = re.match(r"^(https?://dlcdnwebimgs\.asus\.com/gain/[^/]+/)", src)
    return m.group(1) if m else src
