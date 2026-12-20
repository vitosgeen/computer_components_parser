from bs4 import BeautifulSoup, NavigableString

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
from models.motherboard_techspec import MotherboardTechSpec
import utils
import utils.download
import utils.utils
from parsers.gigabyte.motherboard_page import is_skipped


def start_parser_motherboard_techspec(mbir, mbor):
    # get all gigabyte motherboard items from db
    motherboard_items = mbir.getAllMotherboardsByManufacturer(Manufacturer().GIGABYTE)
    motherboard_techspecs_result = []
    for motherboard_item in motherboard_items:
        if is_skipped(motherboard_item.link):
            continue
        motherboard_overviews = mbor.getOverviewsByMbItemIdType(motherboard_item.id, MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC)
        if not motherboard_overviews:
            print("Error: gigabyte motherboard techspec link not found:", motherboard_item.link)
            continue
        for motherboard_overview in motherboard_overviews:
            motherboard_techspecs = start_parser_motherboard_techspec_page(motherboard_overview)
            if not motherboard_techspecs:
                print("Error: gigabyte motherboard techspec not found:", motherboard_overview.text)
                continue
            for motherboard_techspec in motherboard_techspecs:
                motherboard_techspec.mb_item_id = motherboard_item.id
                motherboard_techspecs_result.append(motherboard_techspec)

    return motherboard_techspecs_result


def is_spec_page(content):
    return content is not None and "spec-item-list" in content


def start_parser_motherboard_techspec_page(motherboard_overview):
    if motherboard_overview.type != MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC:
        print("start_parser_motherboard_techspec_page: not a technical spec link")
        return None
    if not motherboard_overview.text.rstrip("/").endswith("/sp"):
        print("start_parser_motherboard_techspec_page: not a technical spec link", motherboard_overview.text)
        return None

    print("start_parser_motherboard_techspec_page: ", motherboard_overview.text)
    content = utils.download.browser_get_page(motherboard_overview.text, is_valid=is_spec_page)
    if content is None:
        return None
    return parse_motherboard_techspec_page(content, motherboard_overview)


def parse_motherboard_techspec_page(content, motherboard_overview):
    # the specification page: a list of .spec-item-list (title + description), once for desktop
    # and once more for mobile; only the desktop copy is read
    soup = BeautifulSoup(content, 'html.parser')
    mb_item_id = motherboard_overview.mb_item_id
    motherboard_techspecs = []

    title = soup.select_one('h1.model-base-info-title') or soup.select_one('h1')
    if title is not None and title.get_text(strip=True):
        motherboard_techspecs.append(new_techspec(mb_item_id, MotherboardTechSpec.TYPE_NAME,
                                                  " ".join(title.get_text(" ").split())))

    rows = soup.select('.desktop-content-spec-list .spec-item-list') or soup.select('.spec-item-list')
    seen_titles = set()
    for row in rows:
        row_title = row.select_one('.spec-title')
        row_desc = row.select_one('.spec-desc')
        if row_title is None or row_desc is None:
            continue
        row_title = " ".join(row_title.get_text(" ").split())
        if row_title in seen_titles:
            continue  # second copy (mobile list) when the desktop list is not marked
        seen_titles.add(row_title)
        type = techspec_type(row_title)
        for line in element_lines(row_desc):
            if line.lower().startswith(("(please refer", "please refer", "* please refer")):
                continue
            motherboard_techspecs.append(new_techspec(mb_item_id, type, line))

    if len(motherboard_techspecs) <= 2:
        print("Error: gigabyte motherboard techspec rows not found:", motherboard_overview.text)
        return None
    return motherboard_techspecs


# row title (lowercase) -> techspec type; the first keyword found wins, so the specific ones go first
TITLE_TYPES = [
    ('socket', MotherboardTechSpec.TYPE_CPU_SOCKET),
    ('cpu', MotherboardTechSpec.TYPE_CPU),
    ('processor', MotherboardTechSpec.TYPE_CPU),
    ('chipset', MotherboardTechSpec.TYPE_CHIPSET),
    ('memory', MotherboardTechSpec.TYPE_MEMORY),
    ('multi-graphics', MotherboardTechSpec.TYPE_GRAPHICS),
    ('graphics', MotherboardTechSpec.TYPE_GRAPHICS),
    ('storage', MotherboardTechSpec.TYPE_STORAGE),
    ('raid', MotherboardTechSpec.TYPE_STORAGE),
    ('audio', MotherboardTechSpec.TYPE_AUDIO),
    ('wireless', MotherboardTechSpec.TYPE_LAN),
    ('lan', MotherboardTechSpec.TYPE_LAN),
    ('expansion', MotherboardTechSpec.TYPE_EXPANSION_SLOTS),
    ('slot', MotherboardTechSpec.TYPE_EXPANSION_SLOTS),
    ('usb', MotherboardTechSpec.TYPE_USB),
    ('internal', MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS),
    ('back panel', MotherboardTechSpec.TYPE_BACK_PANEL_PORTS),
    ('i/o controller', MotherboardTechSpec.TYPE_OTHER),
    ('monitoring', MotherboardTechSpec.TYPE_MANAGEABILITY),
    ('bios', MotherboardTechSpec.TYPE_BIOS),
    ('unique features', MotherboardTechSpec.TYPE_SPECIAL_FEATURES),
    ('feature', MotherboardTechSpec.TYPE_SPECIAL_FEATURES),
    ('software', MotherboardTechSpec.TYPE_SOFTWARE),
    ('operating system', MotherboardTechSpec.TYPE_OPERATING_SYSTEM),
    ('form factor', MotherboardTechSpec.TYPE_FORM_FACTOR),
    ('accessor', MotherboardTechSpec.TYPE_ACCESSORIES),
    ('remark', MotherboardTechSpec.TYPE_NOTE),
]


def techspec_type(title):
    title = title.lower()
    for keyword, type in TITLE_TYPES:
        if keyword in title:
            return type
    return MotherboardTechSpec.TYPE_OTHER


def new_techspec(mb_item_id, type, text):
    return MotherboardTechSpec(id=None, mb_item_id=mb_item_id, type=type, text=text, updated_at=None)


LINE_BREAK = '|||||'


def element_lines(element):
    # text of an element, one line per <br>, list item, paragraph or block; whitespace collapsed
    element = BeautifulSoup(str(element), 'html.parser')
    for br in element.find_all('br'):
        br.replace_with(NavigableString(LINE_BREAK))
    for block in element.find_all(['li', 'p', 'div', 'ol', 'ul', 'tr']):
        block.insert_before(NavigableString(LINE_BREAK))
        block.append(NavigableString(LINE_BREAK))
    text = element.get_text(' ').replace('​', '')
    lines = []
    for part in text.split(LINE_BREAK):
        line = ' '.join(part.split())
        if line and line not in lines:
            lines.append(line)
    return lines
