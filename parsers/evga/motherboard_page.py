# EVGA has closed its motherboard pages (they redirect to the home page). What is left is one support page with the
# CPU and memory lists of every board: an accordion, a button with the board's name and a panel with its tables.
import re

from bs4 import BeautifulSoup

import utils.download

page_url = "https://www.evga.com/support/motherboard/"


def get_boards():
    """[{"part_number", "title", "link", "panel"}] of the support page; [] when it could not be read."""
    content = utils.download.download_file(page_url)
    boards = parse_boards(content) if content else []
    if content and not boards:
        print("Error: evga support page without motherboards, not kept:", page_url)
        utils.download.delete_cached_file(page_url)
    return boards


def parse_boards(content):
    soup = BeautifulSoup(content, "html.parser")
    boards = []
    for button in soup.select("h2.accordion-button button[aria-controls]"):
        panel = soup.find(id=button["aria-controls"])
        part_number = button.select_one(".part-number")
        if panel is None or part_number is None:
            print("Error: evga motherboard without a panel or a part number:", clean(button.get_text(" ")))
            continue
        number = clean(part_number.get_text()).strip("()")
        boards.append({
            "part_number": number,
            "title": clean(button.get_text(" ")).replace(f"({number})", "").strip(),
            "link": page_url + "#" + button["aria-controls"],
            "panel": panel,
        })
    return boards


def clean(text):
    # the trademark signs are broken on the site: "Core ??i9-13900K", "Pentium簧 G7400"
    return " ".join(re.sub(r"\?\?|簧|[™®]", " ", text).split())
