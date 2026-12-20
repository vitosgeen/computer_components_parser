import sqlite3
import unittest
from types import SimpleNamespace

from bs4 import BeautifulSoup

from parsers.biostar.motherboard_page import parse_tab_links
from parsers.biostar.motherboard_support import parse_support_table
from utils.support_entities import cpu_from_row, max_memory_gb, memory_from_row, sockets_by_list, storage_from_row

PAGE = "https://www.biostar.com.tw/app/en/mb/introduction.php?S_ID=1009"


def table(head, body):
    # as the site sends it: <thead> is not closed before <tbody>
    return BeautifulSoup(f'<table class="table2excel"><thead><tr>{head}<tbody>{body}</tbody></table>', "html.parser")


class TestBiostarParser(unittest.TestCase):
    def test_body_inside_the_unclosed_head(self):
        soup = table("<th>Brand</th><th>Model</th></tr>", "<tr><td>WD</td><td>SN850</td></tr>")
        self.assertEqual(parse_support_table(soup), [{"Brand": "WD", "Model": "SN850"}])
        soup = table("<th>Brand</th><th>Model</th>", "<tr><td>WD</td><td>SN850</td></tr>")  # <tr> not closed either
        self.assertEqual(parse_support_table(soup), [{"Brand": "WD", "Model": "SN850"}])

    def test_dimm_marks_and_notes(self):
        head = ("<th>Brand</th><th>Part NO.</th><th colspan=3><table class='inner-table'><tr><th colspan=3>DIMM</th></tr>"
                "<tr><td>1</td><td>2</td><td>4</td></tr></table></th></tr>")
        body = ("<tr><td>ADATA</td><td>AX5</td><td>∨</td><td>∨</td><td></td></tr>"
                "<tr><td colspan=5>This is not a full listing</td></tr>")
        self.assertEqual(parse_support_table(table(head, body)), [{"Brand": "ADATA", "Part NO.": "AX5", "DIMM": "1,2"}])

    def test_empty_list_and_unreadable_rows(self):
        self.assertEqual(parse_support_table(table("<th>Brand</th></tr>", "")), [])
        self.assertIsNone(parse_support_table(table("<th>Brand</th></tr>", "<tr><td>WD</td><td>SN850</td></tr>")))

    def test_tab_links(self):
        soup = BeautifulSoup('<li route="mb_cpu.php?S_ID=1009&pname=TB360-BTC D+"></li><li route="mb_award.php?S_ID=1009"></li>', "html.parser")
        self.assertEqual(parse_tab_links(soup, PAGE),
                         [("link_support", "https://www.biostar.com.tw/app/en/mb/mb_cpu.php?S_ID=1009&pname=TB360-BTC%20D%2B")])

    def test_cpu_keys_match_the_other_manufacturers(self):
        for processor, model, socket, key, name in [
            ("Intel Core i9 Processor", "11900K", "1200", "INTEL|11900K", "Core i9-11900K"),
            ("Intel Core Ultra 9 Processor", "285K", "1851", "INTEL|285K", "Core Ultra 9-285K"),
            ("Intel® Pentium® Gold Processor", "G6400", "1200", "INTEL|G6400", "Pentium Gold G6400"),
            ("Ryzen 9", "PRO 7945", "AM5", "AMD|PRO 7945", "Ryzen 9 PRO 7945"),
            ("Bristol A12", "9800E", "AM4", "AMD|A12-9800E", "A12-9800E"),
            ("AMD A8", "7600", "FM2+", "AMD|A8-7600", "A8-7600"),
            ("Ryzen 5", "7600", "AM5", "AMD|7600", "Ryzen 5 7600"),
        ]:
            entity, _ = cpu_from_row({"Socket": socket, "Processor": processor, "Processor Model": model}, "", None)
            self.assertEqual((entity["key"], entity["name"]), (key, name))

    def test_socket_from_the_cpu_list(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript('''CREATE TABLE cpus (id INTEGER, socket TEXT); CREATE TABLE motherboard_cpu (mb_item_id INTEGER, cpu_id INTEGER);
            INSERT INTO cpus VALUES (1, 'FM2'), (2, 'FM2+'), (3, 'AM5'), (4, NULL);
            INSERT INTO motherboard_cpu VALUES (1, 1), (1, 2), (2, 3), (2, 4), (3, 2), (3, 3), (4, 1), (5, 4);''')
        self.assertEqual(sockets_by_list(SimpleNamespace(cursor=conn.cursor())), {1: "FM2+", 2: "AM5", 4: "FM2"})

    def test_memory_and_storage(self):
        entity, link = memory_from_row({"Brand": "ADATA", "Part NO.": "AX5U", "Size": "16G", "XMP/EXPO Support": "N/A",
                                        "Type": "DDR5 5200", "Support Frequency": "5200", "SS/DS": "SS", "DIMM": "1,2"}, None)
        self.assertEqual((entity["key"], entity["type"], entity["speed"], entity["xmp_expo"]), ("ADATA|AX5U|16GB", "DDR5", "5200", None))
        self.assertEqual((link["run_speed"], link["dimm"]), ("5200", "1,2"))
        device = storage_from_row({"Brand": "WD", "Model": "Blue SN5000", "Size": "4TB", "Interface": "PCIe NVMe", "Length": "2280"})
        self.assertEqual((device["key"], device["type"]), ("WD|BLUE SN5000 4TB", "M.2 SSD"))

    def test_gigabyte_max_capacity(self):
        self.assertEqual(max_memory_gb(["Max. Capacity 256 GB"]), 256)


if __name__ == "__main__":
    unittest.main()
