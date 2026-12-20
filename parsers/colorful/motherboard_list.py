from models.motherboard_item import MotherboardItem
from models.manufacturer import Manufacturer
from parsers.colorful.site import MOTHERBOARDS_ID, site_url, get_json

# every motherboard at once; the site itself asks for pages of 6
list_url = site_url + f"/Home/GetProductPageList?mid={MOTHERBOARDS_ID}&categoryIds=&pageIndex=1&pageSize=1000"


def start_parser_moterboard_list():
    answer = get_json(list_url, is_valid=lambda answer: isinstance(answer, dict) and answer.get("data")
                      and len(answer["data"]) == answer.get("total"))
    if answer is None:
        return []
    return [MotherboardItem(0, item["id"], " ".join(item["title"].split()), "",
                            f"{site_url}/home/product?mid={MOTHERBOARDS_ID}&id={item['id']}", "", "", Manufacturer().COLORFUL)
            for item in answer["data"]]
