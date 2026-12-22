import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from models.manufacturer import Manufacturer
from models.motherboard_overview import MotherboardOverview
from parsers.asrock.site import encode_url, get_board_page, site_url


def start_parser_motherboard_pages(mbir):
    motherboard_overviews = []
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().ASROCK):
        url, soup = get_board_page(motherboard_item.link)
        if soup is None:
            print("Error: asrock motherboard page not read:", url)
        motherboard_overviews += [MotherboardOverview(0, motherboard_item.id, type, text)
                                  for type, text in parse_page(url, soup, motherboard_item.title)]
    return motherboard_overviews


def parse_page(url, soup, title):
    """[(overview type, text)]; without the page: the links and the photo the list of boards shows."""
    rows = [(MotherboardOverview.TYPE_LINK_OVERVIEW, url + "#Overview"),
            (MotherboardOverview.TYPE_LINK_TECHNICAL_SPEC, url + "#Specification"),
            (MotherboardOverview.TYPE_LINK_SUPPORT, url + "#Support")]
    if soup is None:
        return rows + [(MotherboardOverview.TYPE_IMAGE, encode_url(f"{site_url}/mb/photo/{title.replace('/', '')}.png"))]

    rows += [(MotherboardOverview.TYPE_MODEL, text(element)) for element in soup.select("#briefModel")]
    # every photo has three sizes, the zoom one is the largest
    photos = [a.get("data-zoom-image") or a.get("data-image") for a in soup.select("#briefGallery a")]
    photos = [photo for photo in photos if photo] or [image.get("data-zoom-image") or image.get("src") for image in soup.select("#briefPhoto")]
    rows += [(MotherboardOverview.TYPE_IMAGE, encode_url(urljoin(url, photo))) for photo in photos if photo]
    rows += [(MotherboardOverview.TYPE_DESCRIPTION, text(element)) for element in soup.select("#briefDesc li, #sOverview .Context")]
    return [row for row in dict.fromkeys(rows) if row[1]]


def text(element):
    """A line break of the page is a line break of the text: "4 x DDR5 DIMMs<br>Supports Dual Channel"."""
    html = re.sub(r"<br\s*/?>", "\x1f", str(element))
    lines = BeautifulSoup(html, "html.parser").get_text().replace("Read more", "").split("\x1f")
    return "\n".join(" ".join(line.split()) for line in lines).strip()
