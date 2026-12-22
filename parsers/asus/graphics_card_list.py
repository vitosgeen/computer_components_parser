import json
import re

import utils.download
import utils.utils
from models.manufacturer import Manufacturer

LIST_URL = ("https://odinapi.asus.com/recent-data/apiv2/SeriesFilterResult?SystemCode=asus&WebsiteCode=global"
            "&ProductLevel1Code=motherboards-components&ProductLevel2Code=graphics-cards&PageSize=20&CategoryName={brand}"
            "&SeriesName=&SubSeriesName=&Spec=&SubSpec=&PriceMin=&PriceMax=&Sort=Recommend&siteID=www&sitelang=&PageIndex={page}")
# makers of the chip (CategoryName values of the ASUS API)
BRANDS = ["NVIDIA", "AMD"]


def graphics_card_list(limit=None):
    """Every card ASUS lists; with a limit, about as many of each brand."""
    cards = []
    for brand in BRANDS:
        brand_cards = []
        page = 1
        while limit is None or len(brand_cards) < limit:
            url = LIST_URL.format(brand=brand, page=page)
            # the list is asked anew in every run, or new cards would never be found
            utils.download.delete_cached_file(url)
            content = utils.download.download_file(url, sleep_time=1)
            if content is None:
                # half a list must not pass for the whole one
                raise RuntimeError(f"page {page} of {brand} cards was not loaded, run again")
            page_cards = parse_list(content, brand)
            if not page_cards:
                break
            known = {card["link"] for card in brand_cards}
            page_cards = [card for card in page_cards if card["link"] not in known]
            if not page_cards:
                break  # the last page again
            brand_cards += page_cards
            page += 1
        cards += brand_cards[:limit]
    return cards


def parse_list(content, brand):
    cards = []
    for item in json.loads(content)["Result"]["ProductList"] or []:
        cards.append({
            "manufacturer": Manufacturer.ASUS,
            "orig_id": str(item["ProductID"]),
            "link": item["ProductURL"],
            "name": card_name(item["Name"]),
            "model": item.get("PDWebPath"),
            "brand": brand,
            "image": card_image(item),
        })
    return cards


def card_name(text):
    return " ".join(utils.utils.clean_html_text(text).replace("\ufe0f", "").split())


def card_image(item):
    # "https://dlcdnwebimgs.asus.com/gain/<id>/w185": without the size it is the whole picture
    for images in item.get("ImageList") or []:
        for url in images.get("ImageURL") or []:
            return utils.utils.absolute_url(re.sub(r"/w\d+/?$", "/", url), item["ProductURL"])
    return None
