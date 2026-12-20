from models.motherboard_item import MotherboardItem
from models.manufacturer import Manufacturer
from parsers.galax.site import MOTHERBOARDS_ID, post_json, site_url


def start_parser_moterboard_list():
    # every motherboard at once; the site itself asks for pages of 18
    boards = post_json("Page", {"Page": {"PageSize": 1000, "CurrentIndex": 1, "CategoryId": MOTHERBOARDS_ID, "Name": ""}},
                       is_valid=lambda answer: isinstance(answer.get("value"), list) and answer["value"] and len(answer["value"]) == answer.get("total")
                       and all(isinstance(board, dict) and board.get("Id") and board.get("Name") for board in answer["value"]))
    return [MotherboardItem(0, board["Id"], " ".join(board["Name"].split()), "", f"{site_url}/goods/detail?id={board['Id']}",
                            "", "", Manufacturer().GALAX)
            for board in boards or []]
