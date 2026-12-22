import re

from models.motherboard_item import MotherboardItem
from models.manufacturer import Manufacturer
from parsers.asrock.site import get, site_url

start_url = "https://www.asrock.com/mb/index.asp"


def start_parser_moterboard_list():
    content = get(start_url, lambda text: len(parse_models(text)) > 0)
    if content is None:
        print("Error: asrock list of motherboards not read:", start_url)
        return []
    return [make_item(*model) for model in parse_models(content)]


def parse_models(content):
    """[(name, socket, chipset, form factor)] of the current boards. The page keeps them in a script:
    models=[['Z890 Taichi','1851','Intel Z890','ATX',1,1,...], ...]; "allmodels" next to it also has the boards of the last 20 years."""
    start = re.search(r"(?<!\w)models\s*=\s*\[(?=\['[^']*','[^']*','[^']*','[^']*',\d)", content)
    if start is None:
        return []
    end = content.find("]]", start.end())
    if end == -1:
        return []
    array = content[start.end():end + 1]
    return list(dict.fromkeys(re.findall(r"\['([^']+)','([^']*)','([^']*)','([^']*)'", array)))


def make_item(name, socket, chipset, form_factor):
    # link, id and description as the site builds them
    link = f"{site_url}/mb/{chipset.split(' ')[0]}/{name.replace('/', '')}/index.asp"
    orig_id = re.sub(r"[^A-Za-z0-9_]", "", name.replace("+", "p", 1))
    return MotherboardItem(0, orig_id, name, "", link, f"{name}{socket} ({form_factor})", "", Manufacturer().ASROCK)
