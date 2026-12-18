import json
import random
from bs4 import BeautifulSoup

from models.motherboard_filter import MotherboardFilter
from models.manufacturer import Manufacturer
import utils
import utils.download
import utils.utils

start_url = "https://www.asus.com/motherboards-components/motherboards/all-series/"

def start_parser_moterboard_filter_list():
    motherboards_filters = []  # MotherboardFilter[]
    # random int for sleep time
    sleep_delay = random.randint(1, 5)

    content = utils.download.download_file(start_url, sleep_time=sleep_delay)
    if content is None:
        return motherboards_filters

    # parse content
    tmp_motherboards_filters = parse_content(content)
    if len(tmp_motherboards_filters) == 0:
        return motherboards_filters

    # add to motherboards_filters
    motherboards_filters += tmp_motherboards_filters

    return motherboards_filters

def parse_content(content):
    links_selectors = [
        "div[class*=\"SeriesFilter__filterSection__\"]",
    ]
    soup = BeautifulSoup(content, "html.parser")
    motherboards_filters = []  # MotherboardFilter[]
    for selector in links_selectors:
        items = soup.select(selector)
        if len(items) == 0:
            print("Error: asus motherboard overview links not found (selector: %s)" % selector)
            continue

        name = ""
        selector_name = "div[class*=\"SeriesFilter__title__\"]"
        selector_values = "div[class*=\"SeriesFilter__listContainer\"]"

        for item in items:
            name = item.select_one(selector_name)
            if name is None:
                print("Error: asus motherboard filter name not found (selector: %s)" % selector_name)
                continue
            name = name.text.strip()
            machine_name_type = utils.utils.normalize_machine_name(name)

            values = item.select(selector_values)
            if len(values) == 0:
                print("Error: asus motherboard filter values not found (selector: %s)" % selector_values)
                continue

            for value in values:
                value_items = value.select("a")
                for value_item in value_items:
                    value_text = value_item.text.strip()
                    if value_text == "":
                        continue

                    # normalize value text
                    value_text = utils.utils.remove_brackets(value_text)
                    
                    # create motherboard filter
                    motherboard_filter = MotherboardFilter(
                        name=name,
                        type=machine_name_type,
                        value=value_text,
                    )
                    motherboards_filters.append(motherboard_filter)

                    # sub container
                    sub_container = value.select_one("div[class*=\"SeriesFilter__subListContainer__\"]")
                    # print("Sub container found for value: %s" % value.text)
                    if sub_container is not None:
                        sub_items = sub_container.select("div[class*=\"SeriesFilter__listContent__\"] label")
                        for sub_item in sub_items:
                            sub_item_text = sub_item.text.strip()
                            print(sub_item_text)
                            if sub_item_text == "":
                                continue

                            # normalize sub item text
                            sub_item_text = utils.utils.remove_brackets(sub_item_text)

                            # create motherboard filter
                            sub_motherboard_filter = MotherboardFilter(
                                name=name,
                                type=machine_name_type,
                                value=sub_item_text,
                            )
                            motherboards_filters.append(sub_motherboard_filter)
                    # else:
                    #     print("No sub container found for value: %s" % value_text)

    return motherboards_filters