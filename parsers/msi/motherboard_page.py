import random
import time
from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
import utils
import utils.download
import utils.utils

def start_parser_motherboard_pages(mbir):
    # get all msi motherboard items from db
    motherboard_items = mbir.getAllMotherboardsByManufacturer(Manufacturer().MSI)
    motherboard_overviews_result = []
    it_was = False
    for motherboard_item in motherboard_items:
        print("start_parser_motherboard_page: ", motherboard_item.link)
        # it's for speed up parsing and testing and debugging and development only.
        # remove this line in production
        # if motherboard_item.link == "https://www.msi.com/Motherboard/TPM-20-Module":
        #     it_was = True
        # if not it_was:
        #     continue
        # remove this line in production
        # start parse msi motherboard page
        if "Module" in motherboard_item.link:
            continue
        if "/xx/" in motherboard_item.link:
            continue
        if "/xxx/" in motherboard_item.link:
            continue
        motherboard_overviews = start_parser_motherboard_page(motherboard_item)
        if motherboard_overviews is None:
            continue
        for motherboard_overview in motherboard_overviews:
            motherboard_overview.mb_item_id = motherboard_item.id
            motherboard_overviews_result.append(motherboard_overview)

    return motherboard_overviews_result
        
def start_parser_motherboard_page(motherboard_item):

    print("start_parser_motherboard_page: ", motherboard_item.link)

    motherboard_overviews = []
    
    # get content from overview page like motherboard_item.link
    content = utils.download.download_file_by_selenium(motherboard_item.link)
    if content is None:
        return None
    
    # parse content from overview page find type link_overview, link_technical_spec, link_support
    motherboard_overviews_links = parse_motherboard_overview_links(content, motherboard_item)
    if len(motherboard_overviews_links) == 0:
        print("Error: msi motherboard overview links not found:", motherboard_item.link)
        return None
    motherboard_overviews += motherboard_overviews_links
    motherboard_overviews += parse_motherboard_model(content, motherboard_item)
    motherboard_overviews += parse_motherboard_name(content, motherboard_item)
    motherboard_overviews += parse_motherboard_description(content, motherboard_item)
    motherboard_overviews += parse_motherboard_image(content, motherboard_item)

    return motherboard_overviews

def parse_motherboard_overview_links(content, motherboard_item):
    links_selectors = [
        ".productMenu a.productMenu__item",
    ]
    soup = BeautifulSoup(content, "html.parser")
    motherboard_overview = []
    for selector in links_selectors:
        items = soup.select(selector)
        if len(items) == 0:
            print("Error: msi motherboard overview links not found (selector: %s)" % selector)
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
            print("parse_motherboard_overview_links: ", type_item, href)
            motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, type_item, href))

    return motherboard_overview

def parse_motherboard_name(content, motherboard_item):
    motherboard_overview = []
    soup = BeautifulSoup(content, "html.parser")
    names_selectors = [
        ".productNav__mainNav__title"
        # "titlle"
    ]
    for selector in names_selectors:
        name_elements = soup.select(selector)
        if len(name_elements) == 0:
            print("Error: msi motherboard name not found (selector: %s)" % selector)
            continue
        for name_element in name_elements:
            # some titles carry the word "logo" from an image alt text
            name = " ".join(name_element.get_text(" ").replace("logo", " ").split())
            if name:
                motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_NAME, name))

    return motherboard_overview

def parse_motherboard_model(content, motherboard_item):
    motherboard_overview = []
    soup = BeautifulSoup(content, "html.parser")
    models_selectors = [
        "h1.productNav__mainNav__title",
    ]
    for selector in models_selectors:
        model_elements = soup.select(selector)
        if len(model_elements) == 0:
            print("Error: msi motherboard model not found (selector: %s)" % selector)
            continue
        for model_element in model_elements:
            model = " ".join(model_element.get_text(" ").split())
            if model:
                motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_MODEL, model))

    return motherboard_overview

# description: the product's own intro, else its key-feature list (by page generation), else the
# meta description. Only the first selector that matches is used: the others hold MSI series blurbs,
# software offers (Norton, AIDA64) and feature texts shared by many boards.
DESCRIPTION_SELECTORS = [
    ".kv .msiText",
    ".foucs__feature li",
    "#Product .productslist li",
    "#product.gaming .list-container ul li",
    "#mbheder .leftbox li",
]
DESCRIPTION_FIRST_ONLY = {".kv .msiText"}
DESCRIPTION_MIN_LENGTH = 40


def parse_motherboard_description(content, motherboard_item):
    soup = BeautifulSoup(content, "html.parser")
    motherboard_overview = []

    for selector in DESCRIPTION_SELECTORS:
        texts = []
        for element in soup.select(selector):
            text = " ".join(element.get_text(" ").split())
            if len(text) >= DESCRIPTION_MIN_LENGTH and text not in texts:
                texts.append(text)
        if not texts:
            continue
        if selector in DESCRIPTION_FIRST_ONLY:
            texts = texts[:1]
        for text in texts:
            motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_DESCRIPTION, text))
        return motherboard_overview

    for meta in ('meta[property="og:description"]', 'meta[name="description"]'):
        element = soup.select_one(meta)
        text = " ".join((element.get("content") or "").split()) if element is not None else ""
        if text:
            motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_DESCRIPTION, text))
            break
    return motherboard_overview


# images: the product gallery (photos of the board), else og:image
IMAGE_SELECTORS = [
    "#pd-slideshow img",
    "#mbheder img.io",
]


def image_url(image_element, page_url):
    src = image_element.get("srcset") or image_element.get("data-src") or image_element.get("src") or ""
    src = src.strip().split(",")[0].strip().split(" ")[0]  # first srcset candidate
    return utils.utils.absolute_url(src, page_url) if src else ""


def parse_motherboard_image(content, motherboard_item):
    soup = BeautifulSoup(content, "html.parser")
    motherboard_overview = []

    for selector in IMAGE_SELECTORS:
        urls = []
        for image_element in soup.select(selector):
            url = image_url(image_element, motherboard_item.link)
            if url and url not in urls:
                urls.append(url)
        if urls:
            for url in urls:
                motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_IMAGE, url))
            return motherboard_overview

    element = soup.select_one('meta[property="og:image"]')
    if element is not None and element.get("content"):
        url = utils.utils.absolute_url(element["content"].strip(), motherboard_item.link)
        motherboard_overview.append(MotherboardOverview(0, motherboard_item.id, MotherboardOverview.TYPE_IMAGE, url))
    return motherboard_overview
