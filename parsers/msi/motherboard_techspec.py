import random
import time
from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
from models.motherboard_techspec import MotherboardTechSpec
import utils
import utils.download
import utils.support_entities
import utils.utils

def start_parser_motherboard_techspec(mbir, mbor):
    # get all msi motherboard items from db
    motherboard_items = mbir.getAllMotherboardsByManufacturer(Manufacturer().MSI)
    motherboard_techspecs_result = []
    for motherboard_item in motherboard_items:
        # get motherboard_overview techspec link from db by mb_item_id
        motherboard_overviews = mbor.getOverviewsByMbItemIdType(motherboard_item.id, MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC)
        if motherboard_overviews is None:
            continue

        it_was = False
        for motherboard_overview in motherboard_overviews:
            # it's for speed up parsing and testing and debugging and development only.
            # remove this line in production
            print("motherboard_overview.text: ", motherboard_overview.text)
            # if motherboard_overview.text == "https://www.msi.com/Motherboard/WS-WRX80/Specification":
            #     it_was = True
            # if not it_was:
            #     continue
            # remove this line in production
            # start parse msi motherboard techspec page
            if "Module" in motherboard_overview.text:
                continue
            if "/xx/" in motherboard_overview.text:
                continue
            if "/xxx/" in motherboard_overview.text:
                continue
            motherboard_techspecs = start_parser_motherboard_techspec_page(motherboard_overview)
            # print("motherboard_techspecs: ", motherboard_techspecs)
            if not motherboard_techspecs:
                print("Error: msi motherboard techspec not found:", motherboard_overview.text)
                continue
            for motherboard_techspec in motherboard_techspecs:
                motherboard_techspec.mb_item_id = motherboard_item.id
                motherboard_techspecs_result.append(motherboard_techspec)

    return motherboard_techspecs_result

def start_parser_motherboard_techspec_page(motherboard_overview):
    if motherboard_overview.type != MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC:
        print("start_parser_motherboard_techspec_page: not a technical spec link")
        return
    # if motherboard_overview.text doesn't have /spec/ in it, return
    if "Spec" not in motherboard_overview.text:
        print("start_parser_motherboard_techspec_page: not a technical spec link", motherboard_overview.text)
        return
    
    print("start_parser_motherboard_techspec_page: ", motherboard_overview.text)
    # get content from overview page like motherboard_overview.text
    content = utils.download.download_file_by_selenium_unvisible(motherboard_overview.text, is_valid=is_techspec_page)
    if content is None:
        return

    # parse content from overview page find type link_overview, link_technical_spec, link_support
    return parse_motherboard_techspec_page(content, motherboard_overview)

def is_techspec_page(content):
    # complete pages have 15-30 titled rows; one saved before it finished loading had 3
    return len(BeautifulSoup(content, 'html.parser').select('.content__row .cellTitle')) >= MIN_TECHSPEC_ROWS

def parse_motherboard_techspec_page(content, motherboard_overview):
    # the specification page (2026 layout): a title, a product image and rows of
    # .content__row > .cellTitle / .cellContent. Boards from about 2020 and older show a short
    # summary there and keep the old detailed table (.table-specifications) in a hidden row.
    soup = BeautifulSoup(content, 'html.parser')
    mb_item_id = motherboard_overview.mb_item_id
    motherboard_techspecs = []

    name = parse_motherboard_techspec_name(content, motherboard_overview)
    if name is not None:
        motherboard_techspecs.append(name)

    image = soup.select_one('img.specInfo__head__imageWrapper--image')
    if image is not None and image.get('src'):
        motherboard_techspecs.append(new_techspec(mb_item_id, MotherboardTechSpec.TYPE_IMAGE,
                                                  utils.utils.absolute_url(image['src'], motherboard_overview.text)))

    legacy_rows = [row for row in soup.select('.table-specifications div.row') if row.select_one('h2')]
    if legacy_rows:
        motherboard_techspecs += parse_motherboard_techspec_rows_legacy(legacy_rows, mb_item_id)
        motherboard_techspecs += parse_motherboard_techspec_rows_summary(soup, mb_item_id)
    elif any(title.get_text(strip=True).lower() == 'socket' for title in soup.select('.content__row .cellTitle')):
        # summary only (no detailed table): short values that need their row title
        motherboard_techspecs += parse_motherboard_techspec_rows_summary(soup, mb_item_id, all_rows=True)
    else:
        motherboard_techspecs += parse_motherboard_techspec_rows_cells(soup, mb_item_id)

    if len(motherboard_techspecs) <= 2:
        print("Error: msi motherboard techspec rows not found:", motherboard_overview.text)
        return None
    return motherboard_techspecs


MIN_TECHSPEC_ROWS = 10

# row title (lowercase) -> techspec type; the first keyword found wins, so the specific ones go first
TITLE_TYPES = [
    ('socket', MotherboardTechSpec.TYPE_CPU_SOCKET),
    ('product name', MotherboardTechSpec.TYPE_MODEL),
    ('cpu support', MotherboardTechSpec.TYPE_OTHER),  # old summary row: holds operating system notes
    ('processor', MotherboardTechSpec.TYPE_CPU),
    ('cpu', MotherboardTechSpec.TYPE_CPU),
    ('chipset', MotherboardTechSpec.TYPE_CHIPSET),
    ('dimm', MotherboardTechSpec.TYPE_MEMORY),
    ('memory', MotherboardTechSpec.TYPE_MEMORY),
    ('graphics', MotherboardTechSpec.TYPE_GRAPHICS),
    ('hdmi', MotherboardTechSpec.TYPE_GRAPHICS),
    ('displayport', MotherboardTechSpec.TYPE_GRAPHICS),
    ('dvi', MotherboardTechSpec.TYPE_GRAPHICS),
    ('vga', MotherboardTechSpec.TYPE_GRAPHICS),
    ('directx', MotherboardTechSpec.TYPE_GRAPHICS),
    ('m.2', MotherboardTechSpec.TYPE_STORAGE),
    ('sata', MotherboardTechSpec.TYPE_STORAGE),
    ('storage', MotherboardTechSpec.TYPE_STORAGE),
    ('raid', MotherboardTechSpec.TYPE_OTHER),
    ('thunderbolt', MotherboardTechSpec.TYPE_OTHER),
    ('internal', MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS),
    ('connector', MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS),
    ('back panel', MotherboardTechSpec.TYPE_BACK_PANEL_PORTS),
    ('usb', MotherboardTechSpec.TYPE_USB),
    ('audio', MotherboardTechSpec.TYPE_AUDIO),
    ('wireless', MotherboardTechSpec.TYPE_LAN),
    ('lan', MotherboardTechSpec.TYPE_LAN),
    ('pci', MotherboardTechSpec.TYPE_EXPANSION_SLOTS),
    ('slot', MotherboardTechSpec.TYPE_EXPANSION_SLOTS),
    ('bios', MotherboardTechSpec.TYPE_BIOS),
    ('operating system', MotherboardTechSpec.TYPE_OPERATING_SYSTEM),
    ('box content', MotherboardTechSpec.TYPE_ACCESSORIES),
    ('accessor', MotherboardTechSpec.TYPE_ACCESSORIES),
    ('pcb', MotherboardTechSpec.TYPE_FORM_FACTOR),
    ('dimension', MotherboardTechSpec.TYPE_FORM_FACTOR),
    ('form factor', MotherboardTechSpec.TYPE_FORM_FACTOR),
    ('manageab', MotherboardTechSpec.TYPE_MANAGEABILITY),
    ('feature', MotherboardTechSpec.TYPE_SPECIAL_FEATURES),
    ('led', MotherboardTechSpec.TYPE_SPECIAL_FEATURES),
]


def techspec_type(title):
    title = title.lower()
    for keyword, type in TITLE_TYPES:
        if keyword in title:
            return type
    return MotherboardTechSpec.TYPE_OTHER


def new_techspec(mb_item_id, type, text):
    if type == MotherboardTechSpec.TYPE_CPU_SOCKET:
        text = utils.support_entities.socket_name(text) or text  # MSI writes "1700", "AMD Socket AM4"
    return MotherboardTechSpec(id=None, mb_item_id=mb_item_id, type=type, text=text, updated_at=None)


def element_lines(element):
    # text of an element split at <br>, whitespace collapsed, empty lines dropped
    html = str(element).replace('<br/>', '|||||').replace('<br>', '|||||')
    text = BeautifulSoup(html, 'html.parser').get_text(' ')
    return [line for line in (' '.join(part.split()) for part in text.split('|||||')) if line]


def parse_motherboard_techspec_rows_cells(soup, mb_item_id):
    # current layout: one value block per row, lines separated by <br>
    motherboard_techspecs = []
    for row in soup.select('.content__row'):
        title = row.select_one('.cellTitle')
        content = row.select_one('.cellContent')
        if title is None or content is None:
            continue
        type = techspec_type(title.get_text(' ', strip=True))
        for value in content.find_all('div', recursive=False):
            if 'cellContent__title' in (value.get('class') or []):
                continue
            for line in element_lines(value):
                motherboard_techspecs.append(new_techspec(mb_item_id, type, line))
    return motherboard_techspecs


def parse_motherboard_techspec_rows_legacy(rows, mb_item_id):
    # old detailed table: h2 title, values in li / p
    motherboard_techspecs = []
    for row in rows:
        type = techspec_type(row.select_one('h2').get_text(' ', strip=True))
        seen = set()
        for element in row.select('ul li, ol li, p'):
            if element.find_parent(['li', 'p']) is not None:
                continue  # nested in a value already taken
            for line in element_lines(element):
                if line in seen or line.lower().startswith('see supported'):
                    continue
                seen.add(line)
                motherboard_techspecs.append(new_techspec(mb_item_id, type, line))
    return motherboard_techspecs


def parse_motherboard_techspec_rows_summary(soup, mb_item_id, all_rows=False):
    # old summary rows. Next to the detailed table only the values it lacks; with all_rows (no
    # detailed table) every row, as "Title: value" where the value alone means nothing ("4", "Y")
    motherboard_techspecs = []
    for row in soup.select('.content__row'):
        title = row.select_one('.cellTitle')
        content = row.select_one('.cellContent')
        if title is None or content is None:
            continue
        title = title.get_text(' ', strip=True)
        value = ' '.join(lines for value in content.find_all('div', recursive=False)
                         if 'cellContent__title' not in (value.get('class') or [])
                         for lines in element_lines(value))
        if not value:
            continue
        if title.lower() == 'socket':
            motherboard_techspecs.append(new_techspec(mb_item_id, MotherboardTechSpec.TYPE_CPU_SOCKET, value))
        elif title.lower() == 'dimm slots' and value.isdigit():
            motherboard_techspecs.append(new_techspec(mb_item_id, MotherboardTechSpec.TYPE_MEMORY, value + 'x DIMM'))
        elif title.lower().startswith('max memory') and value.isdigit():
            motherboard_techspecs.append(new_techspec(mb_item_id, MotherboardTechSpec.TYPE_MEMORY, 'Max Memory ' + value + 'GB'))
        elif title.lower() == 'form factor':
            motherboard_techspecs.append(new_techspec(mb_item_id, MotherboardTechSpec.TYPE_FORM_FACTOR, value))
        elif all_rows and title.lower() == 'chipset':
            motherboard_techspecs.append(new_techspec(mb_item_id, MotherboardTechSpec.TYPE_CHIPSET, value))
        elif all_rows:
            motherboard_techspecs.append(new_techspec(mb_item_id, techspec_type(title), title + ': ' + value))
    return motherboard_techspecs

def parse_motherboard_techspec_rows_2(items, motherboard_overview):
    print("parse_motherboard_techspec_rows_2")
    motherboard_techspecs = []
    for item in items:
        # mti = parse_motherboard_techspec_type_image_2(item, motherboard_overview)
        # if mti is not None:
        #     motherboard_techspecs.append(mti)
        #     continue

        mts = parse_motherboard_techspec_type_row_2(item, motherboard_overview)
        if mts is not None:
            motherboard_techspecs += mts
            continue

    # print("motherboard_techspecs: ", motherboard_techspecs)
    # exit(0)
    return motherboard_techspecs

def parse_motherboard_techspec_rows_3(items, motherboard_overview):
    print("parse_motherboard_techspec_rows_3")
    motherboard_techspecs = []
    for item in items:
        mti = parse_motherboard_techspec_type_image_2(item, motherboard_overview)
        if mti is not None:
            motherboard_techspecs.append(mti)
            continue

        mts = parse_motherboard_techspec_type_row_3(item, motherboard_overview)
        if mts is not None:
            motherboard_techspecs += mts
            continue

    return motherboard_techspecs


def parse_motherboard_techspec_rows_1(items, motherboard_overview):
    motherboard_techspecs = []
    for item in items:
        name = item.select_one('th span')
        if name is None:
            print("Error: msi motherboard techspec name not found")
            continue
        name = name.text
        if "chipset" in name.lower():
            value = item.select_one('td')
            if value is None:
                continue
            value = value.text
            motherboard_techspec = MotherboardTechSpec(
                id=None,
                mb_item_id=motherboard_overview.mb_item_id,
                type=MotherboardTechSpec.TYPE_CHIPSET,
                text=value,
                updated_at=None
            )
            motherboard_techspecs.append(motherboard_techspec)
        if "model" in name.lower():
            value = item.select_one('td').text
            motherboard_techspec = MotherboardTechSpec(
                id=None,
                mb_item_id=motherboard_overview.mb_item_id,
                type=MotherboardTechSpec.TYPE_MODEL,
                text=value,
                updated_at=None
            )
            motherboard_techspecs.append(motherboard_techspec)
        elif "cpu" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_CPU,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "memory" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_MEMORY,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "graphics" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_GRAPHICS,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "slot" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_EXPANSION_SLOTS,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "storage" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_STORAGE,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "lan" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_LAN,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "usb" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_USB,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "audio" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_AUDIO,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "back panel" in name.lower():
            value_html = item.select_one('td')
            # # value_html to string
            # value_html = str(value_html)
            # value_html = value_html.replace("<br/>", "|||||")
            # # value_html to html again
            # value_html = BeautifulSoup(value_html, 'html.parser')
            # values = value_html.text.split("|||||")
            values = value_html.select('li')
            for value in values:
                if value is None:
                    continue
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_BACK_PANEL_PORTS,
                    text=value.text,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "internal" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "feature" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_SPECIAL_FEATURES,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
        elif "pcb" in name.lower():
            value = item.select_one('td')
            if value is None:
                continue
            value = value.text
            motherboard_techspec = MotherboardTechSpec(
                id=None,
                mb_item_id=motherboard_overview.mb_item_id,
                type=MotherboardTechSpec.TYPE_FORM_FACTOR,
                text=value,
                updated_at=None
            )
            motherboard_techspecs.append(motherboard_techspec)
        elif "bios" in name.lower():
            value = item.select_one('div.rowTableItemViewBox')
            if value is None:
                continue
            value = value.text
            motherboard_techspec = MotherboardTechSpec(
                id=None,
                mb_item_id=motherboard_overview.mb_item_id,
                type=MotherboardTechSpec.TYPE_BIOS,
                text=value,
                updated_at=None
            )
            motherboard_techspecs.append(motherboard_techspec)
        elif "operating system" in name.lower():
            value = item.select_one('td')
            if value is None:
                continue
            value = value.text
            motherboard_techspec = MotherboardTechSpec(
                id=None,
                mb_item_id=motherboard_overview.mb_item_id,
                type=MotherboardTechSpec.TYPE_OPERATING_SYSTEM,
                text=value,
                updated_at=None
            )
            motherboard_techspecs.append(motherboard_techspec)
        elif "raid" in name.lower():
            value = item.select_one('td')
            if value is None:
                continue
            value = value.text
            motherboard_techspec = MotherboardTechSpec(
                id=None,
                mb_item_id=motherboard_overview.mb_item_id,
                type=MotherboardTechSpec.TYPE_OTHER,
                text=value,
                updated_at=None
            )
            motherboard_techspecs.append(motherboard_techspec)
        elif "onboard thunderbolt" in name.lower():
            value_html = item.select_one('td')
            # value_html to string
            value_html = str(value_html)
            value_html = value_html.replace("<br/>", "|||||")
            # value_html to html again
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=motherboard_overview.mb_item_id,
                    type=MotherboardTechSpec.TYPE_OTHER,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)

    return motherboard_techspecs

def parse_motherboard_techspec_name(content, motherboard_overview):
    selectors = [
        'h1.specInfo__head__title',
        '#product h3',
    ]
    soup = BeautifulSoup(content, 'html.parser')
    for selector in selectors:            
        name = soup.select_one(selector)
        if name is None:
            continue
        name = ' '.join(name.get_text(' ').split())
        motherboard_techspec = MotherboardTechSpec(
            id=None,
            mb_item_id=motherboard_overview.mb_item_id,
            type=MotherboardTechSpec.TYPE_NAME,
            text=name,
            updated_at=None
        )
        return motherboard_techspec
    
    return None

def parse_motherboard_techspec_type_image_2(item, motherboard_overview):
    img = item.select_one('#product img.io')
    if img:
        motherboard_techspec = MotherboardTechSpec(
            id=None,
            mb_item_id=motherboard_overview.mb_item_id,
            type=MotherboardTechSpec.TYPE_IMAGE,
            text=img['src'],
            updated_at=None
        )
        return motherboard_techspec
    return None

def parse_motherboard_techspec_type_name_2(item, motherboard_overview):
    names = item.select_one('[class^="ProductSpecSingle__specProductName__"]')
    if names is None:
        print("Error: msi motherboard techspec name not found")
        return None
    for name in names:
        # if name is None or empty or doesn't have text, skip
        if name is None or name.text == "" or not name.text:
            continue
        name = name.text
        # if name is empty, skip or ""
        if name == "":
            continue
        motherboard_techspec = MotherboardTechSpec(
            id=None,
            mb_item_id=motherboard_overview.mb_item_id,
            type=MotherboardTechSpec.TYPE_MODEL,
            text=name,
            updated_at=None
        )
        return motherboard_techspec
    return None

def parse_motherboard_techspec_type_row_2(item, motherboard_overview):
    h2 = item.select_one('h2')
    if h2 is None:
        return None
    h2 = h2.text

    if "processor" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_CPU, motherboard_overview.mb_item_id, item_elements)
    elif "chipset" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_CHIPSET, motherboard_overview.mb_item_id, item_elements)
    elif "memory" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_MEMORY, motherboard_overview.mb_item_id, item_elements)
    elif "graphics" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_GRAPHICS, motherboard_overview.mb_item_id, item_elements)
    elif "expansion slots" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_EXPANSION_SLOTS, motherboard_overview.mb_item_id, item_elements)
    elif "multi-gpu" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_OTHER, motherboard_overview.mb_item_id, item_elements)
    elif "storage" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_STORAGE, motherboard_overview.mb_item_id, item_elements)
    elif "sata" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_STORAGE, motherboard_overview.mb_item_id, item_elements)
    elif "ssd" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_STORAGE, motherboard_overview.mb_item_id, item_elements)
    elif "lan" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_LAN, motherboard_overview.mb_item_id, item_elements)
    elif "usb" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_USB, motherboard_overview.mb_item_id, item_elements)
    elif "audio" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_AUDIO, motherboard_overview.mb_item_id, item_elements)
    elif "back panel" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_BACK_PANEL_PORTS, motherboard_overview.mb_item_id, item_elements)
    elif "power connector" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS, motherboard_overview.mb_item_id, item_elements)
    elif "fan connectors" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS, motherboard_overview.mb_item_id, item_elements)
    elif "system connectors" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS, motherboard_overview.mb_item_id, item_elements)
    elif "internal" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS, motherboard_overview.mb_item_id, item_elements)
    elif "feature" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_SPECIAL_FEATURES, motherboard_overview.mb_item_id, item_elements)
    elif "bios" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_BIOS, motherboard_overview.mb_item_id, item_elements)
    elif "manageability" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_MANAGEABILITY, motherboard_overview.mb_item_id, item_elements)
    elif "accessories" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_ACCESSORIES, motherboard_overview.mb_item_id, item_elements)
    elif "jumpers" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_ACCESSORIES, motherboard_overview.mb_item_id, item_elements)
    elif "switches" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_ACCESSORIES, motherboard_overview.mb_item_id, item_elements)
    elif "operating system" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_OPERATING_SYSTEM, motherboard_overview.mb_item_id, item_elements)
    elif "form factor" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_FORM_FACTOR, motherboard_overview.mb_item_id, item_elements)
    elif "i/o controller" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_OTHER, motherboard_overview.mb_item_id, item_elements)
    elif "hardware monitor" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_OTHER, motherboard_overview.mb_item_id, item_elements)
    elif "raid" in h2.lower():
        item_elements = item.select('ul li, ol li, p')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_OTHER, motherboard_overview.mb_item_id, item_elements)
        

def parse_motherboard_techspec_type_row_2_value(type, mb_item_id, item_elements):
    motherboard_techspecs = []
    for item_element in item_elements:
        if item_element is None:
            continue
        # if item_element is p
        if item_element.name == "p":
            value_html = str(item_element)
            value_html = value_html.replace("<br/>", "|||||")
            value_html = BeautifulSoup(value_html, 'html.parser')
            values = value_html.text.split("|||||")
            for value in values:
                motherboard_techspec = MotherboardTechSpec(
                    id=None,
                    mb_item_id=mb_item_id,
                    type=type,
                    text=value,
                    updated_at=None
                )
                motherboard_techspecs.append(motherboard_techspec)
            pass
        else:
            value = item_element.text
            motherboard_techspec = MotherboardTechSpec(
                id=None,
                mb_item_id=mb_item_id,
                type=type,
                text=value,
                updated_at=None
            )
            motherboard_techspecs.append(motherboard_techspec)
            
    return motherboard_techspecs


def parse_motherboard_techspec_type_row_3(item, motherboard_overview):
    h2 = item.select_one('.TechSpec__title')
    if h2 is None:
        return None
    h2 = h2.text

    if "cpu" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_CPU, motherboard_overview.mb_item_id, value_html)
    elif "chipset" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_CHIPSET, motherboard_overview.mb_item_id, value_html)
    elif "memory" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_MEMORY, motherboard_overview.mb_item_id, value_html)
    elif "graphics" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_GRAPHICS, motherboard_overview.mb_item_id, value_html)
    elif "expansion slots" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_EXPANSION_SLOTS, motherboard_overview.mb_item_id, value_html)
    elif "storage" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_STORAGE, motherboard_overview.mb_item_id, value_html)
    elif "ethernet" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_LAN, motherboard_overview.mb_item_id, value_html)
    elif "usb" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_USB, motherboard_overview.mb_item_id, value_html)
    elif "audio" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_AUDIO, motherboard_overview.mb_item_id, value_html)
    elif "back panel" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_BACK_PANEL_PORTS, motherboard_overview.mb_item_id, value_html)
    elif "internal i/o" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_INTERNAL_I_O_PORTS, motherboard_overview.mb_item_id, value_html)
    elif "special features" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_SPECIAL_FEATURES, motherboard_overview.mb_item_id, value_html)
    elif "bios" in h2.lower():
        value = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_BIOS, motherboard_overview.mb_item_id, value)
    elif "manageability" in h2.lower():
        value = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_MANAGEABILITY, motherboard_overview.mb_item_id, value)
    elif "accessories" in h2.lower():
        value_html = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_ACCESSORIES, motherboard_overview.mb_item_id, value_html)
    elif "operating system" in h2.lower():
        value = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_OPERATING_SYSTEM, motherboard_overview.mb_item_id, value)
    elif "form factor" in h2.lower():
        value = item.select_one('.TechSpec__content')
        return parse_motherboard_techspec_type_row_2_value(MotherboardTechSpec.TYPE_FORM_FACTOR, motherboard_overview.mb_item_id, value)
