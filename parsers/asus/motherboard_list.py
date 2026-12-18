import json

from models.motherboard_item import MotherboardItem
from models.manufacturer import Manufacturer
import utils
import utils.download
import utils.utils

start_url = "https://odinapi.asus.com/recent-data/apiv2/SeriesFilterResult?SystemCode=asus&WebsiteCode=global&ProductLevel1Code=motherboards-components&ProductLevel2Code=motherboards&PageSize=20&CategoryName=%category%&SeriesName=&SubSeriesName=&Spec=&SubSpec=&PriceMin=&PriceMax=&Sort=Recommend&siteID=www&sitelang=&PageIndex=%page_index%"

# platforms (CategoryName values) supported by the ASUS API
categories = ["Intel", "AMD"]

def start_parser_moterboard_list():
    motherboards_items = [] # MotherboardItem[]
    for category in categories:
        motherboards_items += start_parser_moterboard_list_by_category(category)
    return motherboards_items

def start_parser_moterboard_list_by_category(category):
    motherboards_items = [] # MotherboardItem[]
    page = 1
    while True:
        url = start_url.replace('%category%', category).replace('%page_index%', str(page))
        page += 1

        # download content
        content = utils.download.download_file(url)
        if content is None:
            break

        # parse content
        tmp_motherboards_items = parse_content(content, category)
        if len(tmp_motherboards_items) == 0:
            break

        # add to motherboards_items
        motherboards_items += tmp_motherboards_items

    return motherboards_items

def parse_content(content, category):
    json_content = json.loads(content)
    motherboards_items = []
    
    items = json_content["Result"]["ProductList"]
    if len(items) == 0 or items is None:
        return motherboards_items
    
    for item in items:
        # get item details
        orig_id = item["ProductID"]
        # the API returns HTML fragments ("<h2>PRIME B850M-A</h2>", "Intel<sup>&reg;</sup> ...")
        name = utils.utils.clean_html_text(item["Name"])
        price = item["Price"]
        url = item["ProductURL"]
        description = utils.utils.clean_html_text(item["ModelSpec"])
        # the API's CategoryName is sometimes the model name, so use the requested platform
        manufacturer = Manufacturer().ASUS
        
        # add to motherboards_items
        motherboards_items.append(MotherboardItem(0, orig_id, name, price, url, description, category, manufacturer))

    return motherboards_items