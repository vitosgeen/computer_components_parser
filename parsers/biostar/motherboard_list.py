import random
from bs4 import BeautifulSoup

from models.motherboard_item import MotherboardItem
from models.manufacturer import Manufacturer
import utils
import utils.download

start_url = "https://www.biostar.com.tw/app/en/mb/index.php"
category_url = "https://www.biostar.com.tw/app/en/mb/_product_list.php"

def start_parser_moterboard_list():
    motherboards_items = [] # MotherboardItem[]

    # download start_url
    content = utils.download.download_file(start_url)
    if content is None:
        print("Failed to download Biostar start page")
        return motherboards_items
    categories = parse_category(content)

    for category in categories:
        # sleep for 3 - 8 seconds
        rand_sleep = random.randint(1, 4)

        # download content
        print(f"Start scrape Category: {category['name']}" + "url: " + start_url)
        data = {
            "product_name": '["'+category['name']+'"]',
            "product_group": '["'+category['group']+'"]',
        }
        content = utils.download.download_file(category_url, type="post", data_post=data, sleep_time=rand_sleep)
        # one failed or empty category must not stop the other categories
        if content is None:
            print(f"Failed to download Category: {category['name']}")
            continue

        print(f"End scrape Category: {category['name']}" + "url: " + start_url)

        # parse content
        tmp_motherboards_items = parse_content(content)
        if len(tmp_motherboards_items) == 0:
            print(f"No motherboards in Category: {category['name']}")
            continue

        # add to motherboards_items
        motherboards_items += tmp_motherboards_items        

    return motherboards_items

def parse_category(content):
    soup = BeautifulSoup(content, "html.parser")
    items = soup.select("div.pr-filter-box .condition-wrap input[name='s_category']")
    categories = []
    if len(items) == 0 or items is None:
        return categories
    for item in items:
        categories.append({
            "name": item["value"],
            "group": item["name"]
        })
    return categories

def parse_content(content):
    soup = BeautifulSoup(content, "html.parser")
    items = soup.select(".pr-box")
    motherboards_items = []
    if len(items) == 0 or items is None:
        return motherboards_items
    
    for item in items:
        # get item details
        orig_id = item.select_one("a")["pr-id"]
        name = " ".join(item.select_one("div.name").text.split())
        price = ""
        url = item.select_one("a")["href"] 
        if url is not None and url != "" and not url.startswith("http"):
            url = "https://www.biostar.com.tw/app/en/mb/" + url
        description = ""
        category = ""
        manufacturer = Manufacturer().BIOSTAR

        # add to motherboards_items
        motherboards_items.append(MotherboardItem(0, orig_id, name, price, url, description, category, manufacturer))

    return motherboards_items