import unittest
from types import SimpleNamespace
from unittest import mock

from bs4 import BeautifulSoup

from parsers.asrock import motherboard_list, motherboard_page, motherboard_support, motherboard_techspec, site
from utils.support_entities import cpu_from_row, memory_from_row, storage_from_row

BOARD = "https://www.asrock.com/mb/Intel/Z790 Taichi/index.asp"
BOT_CHECK = '<html><head><script src="/_Incapsula_Resource?SWJIYLWA=1"></script><body></body></html>'


def soup(text):
    return BeautifulSoup(text, "html.parser")


class TestAsrockParser(unittest.TestCase):
    def setUp(self):
        site._blocked_hosts.clear()
        site._failures.clear()

    def test_list_of_current_boards(self):
        page = ("<script>models=[['H510 Pro BTC+','1200','Intel H510','ATX',1,0], ['B450M/ac','AM4','AMD B450','mATX',0,1]];"
                "allmodels=[['775i65G','775','Intel 865G','mATX']];</script>")
        models = motherboard_list.parse_models(page)
        self.assertEqual([model[0] for model in models], ["H510 Pro BTC+", "B450M/ac"])
        item = motherboard_list.make_item(*models[0])
        self.assertEqual((item.link, item.orig_id, item.description),
                         ("https://www.asrock.com/mb/Intel/H510 Pro BTC+/index.asp", "H510ProBTCp", "H510 Pro BTC+1200 (ATX)"))
        self.assertEqual(motherboard_list.make_item(*models[1]).link, "https://www.asrock.com/mb/AMD/B450Mac/index.asp")

    def test_forwarding_pages(self):
        url = site.encode_url(BOARD)
        self.assertEqual(url, "https://www.asrock.com/mb/Intel/Z790%20Taichi/index.asp")
        specs = "https://www.asrock.com/mb/Intel/Z790%20Taichi/Specification.asp"
        self.assertEqual(site.forward_url("<script>if(hash=='CPU'){location.href='Specification.asp#'+hash}</script>", url), specs)
        self.assertEqual(site.forward_url('<a href="Specification.asp#Specification">Specification</a>', url), specs)
        self.assertIsNone(site.forward_url('<a href="Specification.asp#Specification">Specification</a>', specs))
        self.assertEqual(site.forward_url("<script>location.href='https://pg.asrock.com/mb/AMD/A520M Phantom Gaming 4/index.asp';</script>", url),
                         "https://pg.asrock.com/mb/AMD/A520M%20Phantom%20Gaming%204/index.asp")
        self.assertIsNone(site.forward_url("<h1>Server Error</h1>", url))

    def test_bot_check_stops_the_host(self):
        with mock.patch("utils.download.download_file", return_value=BOT_CHECK) as download, \
                mock.patch("utils.download.delete_cached_file"):
            self.assertIsNone(site.get("https://pg.asrock.com/test-1", lambda text: "SpecForm" in text))
            self.assertIsNone(site.get("https://pg.asrock.com/test-2", lambda text: "SpecForm" in text))
            self.assertEqual(download.call_count, 1)
        self.assertTrue(site.is_blocked("https://pg.asrock.com/"))
        self.assertFalse(site.is_blocked("https://www.asrock.com/"))

    def test_pauses(self):
        with mock.patch.object(site, "_requests", 0):
            pauses = [site.next_pause() for _ in range(site.LONG_PAUSE_EVERY * 2)]
        long = [number for number, pause in enumerate(pauses, 1) if pause >= site.LONG_PAUSE[0]]
        self.assertEqual(long, [site.LONG_PAUSE_EVERY, site.LONG_PAUSE_EVERY * 2])
        self.assertGreaterEqual(min(pauses), site.PAUSE[0])

    def test_refused_requests_stop_the_host(self):
        with mock.patch("utils.download.download_file", return_value=None) as download:
            for number in range(site.MAX_FAILURES + 3):
                site.get(f"https://www.asrock.com/test-{number}", lambda text: True)
            self.assertEqual(download.call_count, site.MAX_FAILURES)

    def test_page(self):
        page = soup('<div id="briefGallery"><a data-image="/mb/photo/Z790 Taichi(M1).png" data-zoom-image="/mb/photo/Z790 Taichi(L1).png"></a></div>'
                    '<h2 id="briefModel">Z790 Taichi</h2><div id="briefDesc"><li>4 x DDR5 DIMMs<br>Dual Channel</li></div>')
        rows = motherboard_page.parse_page(site.encode_url(BOARD), page, "Z790 Taichi")
        self.assertIn(("image", "https://www.asrock.com/mb/photo/Z790%20Taichi(L1).png"), rows)
        self.assertIn(("description", "4 x DDR5 DIMMs\nDual Channel"), rows)
        self.assertIn(("link_support", "https://www.asrock.com/mb/Intel/Z790%20Taichi/index.asp#Support"), rows)
        # the page is behind the bot check: the photo of the list
        rows = motherboard_page.parse_page("https://pg.asrock.com/x/index.asp", None, "Z790 PG Lightning/D4")
        self.assertIn(("image", "https://www.asrock.com/mb/photo/Z790%20PG%20LightningD4.png"), rows)

    def test_techspecs(self):
        page = soup('<ul class="SpecForm"><li><div class="SpecItem">CPU</div><div class="SpecData"><b>Intel</b><br />- 14<sup>th</sup> Gen'
                    '<br /><br /><div class=Notice>*Note</div></div></li><li><div class="SpecItem">OS</div><div class="SpecData">- Windows 11</div></li></ul>')
        self.assertEqual(motherboard_techspec.parse_techspecs(page),
                         [("cpu", "Intel"), ("cpu", "- 14th Gen"), ("cpu", "*Note"), ("operating_system", "- Windows 11")])

    def test_cpu_list(self):
        answer = site.parse_json('{"status":"ok", "socket":"1700", "bootable":1, "remark":"a\nb", "contents":['
                                 '"1700", "Core i9", "i9-14900K(B0)", "Raptor Lake-S", "3.2GHz", "36MB", "125W", "9.09", "8.03", "*",\n]}')
        rows = motherboard_support.parse_cpu_list(answer)
        self.assertEqual(rows, [{"Socket": "1700*", "Family": "Core i9", "Number": "i9-14900K(B0)", "Core": "Raptor Lake-S", "Frequency": "3.2GHz",
                                 "Cache": "36MB", "Power": "125W", "Validated BIOS": "9.09", "Bootable since BIOS": "8.03"}])
        entity, link = cpu_from_row(rows[0], "", None)
        self.assertEqual((entity["key"], entity["socket"], link["bios"]), ("INTEL|14900K", "LGA1700", "9.09"))
        self.assertIsNone(motherboard_support.parse_cpu_list({"status": "ok", "socket": "AM5", "contents": ["AM5", "Ryzen 9"]}))
        self.assertEqual(motherboard_support.parse_cpu_list({"status": "err", "message": "Support MB not found!"}), [])

    def test_storage_list(self):
        missing = {"status": "na", "message": "Model not found!"}
        answer = [{"model": "X", "status": "ok"}, missing, missing,
                  {"status": "ok", "contents": ["ADATA", "1TB", "PCIe4 x4", 2280, "LEGEND 960"]}]
        rows = motherboard_support.parse_storage_list(answer)
        self.assertEqual(rows, [{"Vender": "ADATA", "Size": "1TB", "Interface": "PCIe4 x4", "Length": "2280", "Part No.": "LEGEND 960"}])
        self.assertEqual(storage_from_row(rows[0])["type"], "M.2 SSD")

    def test_memory_lists(self):
        script = "{$('#Memory').load('Memory-ADL.asp').fadeIn();}else{$('#Memory').load('Memory-RPL.asp').fadeIn();}$('#BIOS').load('BIOS.html')"
        self.assertEqual(motherboard_support.parse_memory_pages(script), ["Memory-ADL.asp", "Memory-RPL.asp"])
        page = soup('<h3>Memory QVL (ADL)</h3><table><thead><tr><th>Type</th><th><label>Vendor</label><select><option>Vendor</option></select></th>'
                    '<th>Size</th><th>Module</th></tr></thead><tbody><tr><td>DDR5</td><td>ADATA</td><td>16GB</td><td>AX5</td><td></td></tr></tbody></table>')
        rows = motherboard_support.parse_memory_list(page)
        self.assertEqual(rows, [{"Type": "DDR5", "": "ADATA", "Size": "16GB", "Module": "AX5", "notice": "Memory QVL (ADL)"}])
        self.assertEqual(memory_from_row(rows[0], None)[0]["key"], "ADATA|AX5|16GB")

    def test_memory_of_a_board_behind_the_bot_check(self):
        item = SimpleNamespace(title="Z690 PG Riptide", link="https://www.asrock.com/mb/Intel/Z690 PG Riptide/index.asp", description="Z690 PG Riptide1700 (ATX)")
        table = "<h3>QVL</h3><table><thead><tr><th>Module</th></tr></thead><tbody><tr><td>AX5</td></tr></tbody></table>"
        asked = []

        def get(url, is_valid):
            asked.append(url.rsplit("/", 1)[1])
            return table if "ADL" in url else None

        with mock.patch.object(motherboard_support, "get_board_page", return_value=("https://pg.asrock.com/x/index.asp", None)), \
                mock.patch.object(motherboard_support, "get", side_effect=get), \
                mock.patch.object(motherboard_support, "is_missing", return_value=True) as missing, \
                mock.patch.object(motherboard_support, "get_memory_json", return_value=[]):
            self.assertEqual(motherboard_support.get_memory_lists(item), [{"Module": "AX5", "notice": "QVL"}])
            self.assertEqual(asked, ["Memory-ADL.asp", "Memory-RPL.asp"])
            missing.return_value = False  # no answer is not "no such list"
            self.assertIsNone(motherboard_support.get_memory_lists(item))

    def test_memory_from_the_database_of_the_site(self):
        answer = {"status": "ok", "contents": ["DDR4", "4133", "8GB", "ADATA", "AX4U", "SPECTEK", "", "SS", "2/4", "", "", "", True, ""]}
        entity, link = memory_from_row(motherboard_support.parse_memory_json(answer)[0], None)
        self.assertEqual((entity["key"], entity["type"], entity["speed"], link["dimm"]), ("ADATA|AX4U|8GB", "DDR4", "4133", "2,4"))
        self.assertEqual(motherboard_support.parse_memory_json({"status": "err", "message": "Support not found!"}), [])


if __name__ == "__main__":
    unittest.main()
