import json
import re

import utils.download
import utils.utils
from models.manufacturer import Manufacturer

LIST_URL = ("https://odinapi.asus.com/recent-data/apiv2/SeriesFilterResult?SystemCode=asus&WebsiteCode=global"
            "&ProductLevel1Code=motherboards-components&ProductLevel2Code={category}&PageSize=20&CategoryName={brand}"
            "&SeriesName=&SubSeriesName=&Spec=&SubSpec=&PriceMin=&PriceMax=&Sort=Recommend&siteID=www&sitelang=&PageIndex={page}")
# makers of the chip (CategoryName values of the ASUS API)
BRANDS = ["NVIDIA", "AMD"]


def graphics_card_list(limit=None):
    """Every card ASUS lists; with a limit, about as many of each brand."""
    cards = []
    for brand in BRANDS:
        cards += [{**card, "brand": brand} for card in product_list("graphics-cards", brand, limit)]
    return cards


def product_list(category, brand="", limit=None):
    products = []
    page = 1
    while limit is None or len(products) < limit:
        url = LIST_URL.format(category=category, brand=brand, page=page)
        # the list is asked anew in every run, or new products would never be found
        utils.download.delete_cached_file(url)
        content = utils.download.download_file(url, sleep_time=1)
        if content is None:
            # half a list must not pass for the whole one
            raise RuntimeError(f"page {page} of ASUS {brand} {category} was not loaded, run again")
        known = {product["link"] for product in products}
        new_products = [product for product in parse_list(content) if product["link"] not in known]
        if not new_products:
            break  # no products, or the last page again
        products += new_products
        page += 1
    return products[:limit]


def parse_list(content):
    products = []
    for item in json.loads(content)["Result"]["ProductList"] or []:
        products.append({
            "manufacturer": Manufacturer.ASUS,
            "orig_id": str(item["ProductID"]),
            "link": item["ProductURL"],
            "name": product_name(item["Name"]),
            "model": item.get("PDWebPath"),
            "image": product_image(item),
        })
    return products


def product_name(text):
    return " ".join(utils.utils.clean_html_text(text).replace("\ufe0f", "").split())


def product_image(item):
    # "https://dlcdnwebimgs.asus.com/gain/<id>/w185": without the size it is the whole picture
    for images in item.get("ImageList") or []:
        for url in images.get("ImageURL") or []:
            return utils.utils.absolute_url(re.sub(r"/w\d+/?$", "/", url), item["ProductURL"])
    return None
