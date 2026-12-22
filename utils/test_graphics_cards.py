import json
import os
import tempfile
import unittest
from unittest import mock

import graphics_cards
from databases.graphics_cards_db import GraphicsCardsDB
from parsers.asus import graphics_card_list, graphics_card_techspec
from utils import graphics_card_specs as specs

ASUS_PAGE = '''<div id="productTableBody"><div>
<div><div class="rowTableItemViewBox"><img src="a.png"></div></div>
<div><div class="rowTableTitle">Model</div><div class="pdName">DUAL-RTX5060-8G-A</div></div>
<div><div class="rowTableTitle">Graphic Engine</div><div class="rowTableItemViewBox"><p>NVIDIA<sup>®</sup> GeForce RTX™ 5060</p></div></div>
<div><div class="rowTableTitle">Dimensions</div><div class="rowTableItemViewBox"><div><p>228 x 123 x 50 mm<br/>8.98 x 4.84 x 1.97 inches</p></div></div></div>
</div></div>'''
ROG_PAGE = '''<div class="rowDescription ProductSpecSingle__productSpecItemRow__BK"><h2 class="ProductSpecSingle__productSpecItemTitle__HK">Slot</h2>
<div class="ProductSpecSingle__productSpecItemContent__oJ"><div><span style="display:none;"></span><span>3.9 slot</span></div></div></div>'''


class TestSpecs(unittest.TestCase):
    def test_dimensions(self):
        for text, expected in [
            ('228 x 123 x 50 mm\n8.98 x 4.84 x 1.97 inches', (228, 123, 50)),
            ('12.53 " x 5.51 " x 2.27 " Inch\n31.85  x 14.01  x 5.78  Centimeter', (318.5, 140.1, 57.8)),
            ('19.2 x 11.5 x 3.9 cm\n7.6 x 4.5 x 1.5 inch', (192, 115, 39)),
            ('8.1 " x 4.9 " x 1.8 " Inch\n20.6 x 12.4 x4.6 Centimeter', (206, 124, 46)),
            ('174x 126 x 39 mm', (174, 126, 39)),
            ('150.5 x 370,3 x 77.3mm', (370.3, 150.5, 77.3)),
            ('10 " x 5 " x 2 "', (254, 127, 50.8)),
            ('300 x 120 x 50', (300, 120, 50)),
            ('228 mm x 123 mm x 50 mm', (228, 123, 50)),
            ('12 x 5 x 2 in', (304.8, 127, 50.8)),
            ('385 × 151 × 80 mm\n15.16 × 5.94 × 3.15 inch', (385, 151, 80)),
            ('31.8 x 14 x 5.7 mm\n12.5 x 5.5 x 2.2 inch', (317.5, 139.7, 55.9)),  # centimetres called millimetres
            ('30 x 12 x 5', (None, None, None)),
            ('', (None, None, None)),
            (None, (None, None, None)),
        ]:
            self.assertEqual(specs.dimensions(text), expected, text)

    def test_liquid_cooled_card(self):
        for text, card, radiator in [
            ('Card: 293 x 133 x 52 mm\nRadiator: 272 x 121 x 54 mm', 293, 272),
            ('Card 288.46 x 153.7 x 48 mm\nRadiator: 400 x 120 x 65mm', 288.5, 400),
            ('Radiator: 27.2 x 12.1 x 5.4 cm (including fan)\nCard: 29.3 x 13.3 x 5.2 cm', 293, 272),
            ('228 x 123 x 50 mm', 228, None),
        ]:
            fields = specs.fields_from_specs([('Dimensions', text)])
            self.assertEqual((fields['length_mm'], fields['radiator_mm']), (card, radiator))

    def test_gpu_name(self):
        for text, expected in [
            ('NVIDIA® GeForce RTX™ 3060 TI', 'GeForce RTX 3060 Ti'),
            ('NVIDIA® GeForce® GTX 1660 SUPER™', 'GeForce GTX 1660 SUPER'),
            ('NVIDIA ® GeForce RTX™️ 5070Ti', 'GeForce RTX 5070 Ti'),
            ('AMD Radeon™ RX 9070 XT', 'Radeon RX 9070 XT'),
            ('RX 7900XTX', 'Radeon RX 7900 XTX'),
            ('NVIDIA® RTX™ 6000 Ada Generation', 'RTX 6000 Ada Generation'),
            ('AMD Radeon(tm) RX7800 XT', 'Radeon RX 7800 XT'),
            (None, None),
        ]:
            self.assertEqual(specs.gpu_name(text), expected)

    def test_other_fields(self):
        self.assertEqual(specs.video_memory('12GB GDDR6X'), (12, 'GDDR6X'))
        self.assertEqual(specs.video_memory('512 MB DDR3'), (0.5, 'DDR3'))
        self.assertEqual(specs.video_memory('GDDR5 2GB'), (2, 'GDDR5'))
        self.assertEqual(specs.video_memory('1.5GB GDDR5'), (1.5, 'GDDR5'))
        self.assertEqual([specs.bus(text) for text in ['PCI Express 5.0', 'PCI Express 4', 'PCI-E 3.0 x16', 'PCI Express x16 4.0', 'PCI Express x16', None]],
                         ['PCIe 5.0', 'PCIe 4.0', 'PCIe 3.0', 'PCIe 4.0', None, None])
        self.assertEqual([specs.watts(text) for text in ['1200W+', '550 W', '1,000W', '750W / 850W', 'No', None]],
                         [1200, 550, 1000, 850, None, None])
        self.assertEqual([specs.slots(text) for text in ['2.56 Slot', '3 slots', None]], [2.56, 3.0, None])

    def test_power_connectors(self):
        for text, expected in [('1 x 16-pin', '1 x 16-pin'), ('1 x 6-pin, 2 x 8-pin', '2 x 8-pin + 1 x 6-pin'), ('8-pin + 8 pin', '2 x 8-pin'),
                               ('No', 'none'), ('N/A', 'none'), ('1 x 16-pin or 2 x 8-pin', '1 x 16-pin or 2 x 8-pin'),
                               ('1 x 16-pin (adapter 3 x 8-pin to 16-pin)', '1 x 16-pin'),
                               ('1 x 16-pin, Graphics card high-power (GC-HPWR) gold finger\n1 x 16-pin', '1 x 16-pin'),
                               ('Graphics card high-power (GC-HPWR) gold finger', 'GC-HPWR'), ('PCIe high-power connector', 'GC-HPWR'),
                               ('Ask us', 'Ask us'), ('', None), (None, None)]:
            self.assertEqual(specs.power_connectors(text), expected)
        self.assertEqual(specs.power_connectors('No', from_board=True), 'GC-HPWR')


class TestAsus(unittest.TestCase):
    def test_list(self):
        item = {"ProductID": 7, "ProductURL": "https://www.asus.com/a/", "Name": "<h2>ASUS Dual GeForce RTX™️ 5060\u00a08GB</h2>",
                "PDWebPath": "DUAL-RTX5060-8G", "ImageList": [{"ImageURL": ["https://img/gain/1/w185", "https://img/gain/2/w185"]}]}
        content = json.dumps({"Result": {"ProductList": [item, {**item, "ImageList": []}]}})
        first, second = graphics_card_list.parse_list(content, "NVIDIA")
        self.assertEqual((first["name"], first["model"], first["image"]), ("ASUS Dual GeForce RTX™ 5060 8GB", "DUAL-RTX5060-8G", "https://img/gain/1/"))
        self.assertIsNone(second["image"])

    def test_list_stops_when_a_page_is_missing(self):
        with mock.patch('utils.download.download_file', return_value=None), self.assertRaises(RuntimeError):
            graphics_card_list.graphics_card_list()

    def test_techspec(self):
        self.assertEqual(graphics_card_techspec.parse_techspec(ASUS_PAGE), [
            ('Graphic Engine', 'NVIDIA® GeForce RTX™ 5060'), ('Dimensions', '228 x 123 x 50 mm\n8.98 x 4.84 x 1.97 inches')])
        self.assertEqual(graphics_card_techspec.parse_techspec(ROG_PAGE), [('Slot', '3.9 slot')])
        self.assertEqual(graphics_card_techspec.techspec_url('https://rog.asus.com/a/b'), 'https://rog.asus.com/a/b/spec/')

    def test_page_without_specs_is_not_kept(self):
        with mock.patch('utils.download.download_file', return_value='<html></html>'), \
                mock.patch('utils.download.delete_cached_file') as delete:
            self.assertEqual(graphics_card_techspec.graphics_card_techspec('https://www.asus.com/a/'), [])
        delete.assert_called_once_with('https://www.asus.com/a/techspec/')


class TestCollect(unittest.TestCase):
    def test_cards_are_stored_once_and_keep_what_they_had(self):
        card = {'manufacturer': 'ASUS', 'link': 'https://a', 'name': 'A', 'image': None}
        rows = [('Slot', '2.5 Slot'), ('Recommended PSU', '550W')]
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.db')
            for name, page in [('A', rows), ('B', [])]:  # the second time the spec page is not there
                with mock.patch.dict(graphics_cards.PARSERS, {'ASUS': (lambda limit, name=name: [{**card, 'name': name}], lambda link, page=page: page)}), \
                        mock.patch('graphics_cards.graphics_cards_db_path', return_value=path):
                    self.assertEqual(graphics_cards.collect('ASUS'), 1)
            db = GraphicsCardsDB(path)
            stored = [tuple(row) for row in db.conn.execute('SELECT name, slots, psu_w FROM graphics_cards')]
            count = db.conn.execute('SELECT COUNT(*) FROM graphics_card_specs').fetchone()[0]
            db.close()
        self.assertEqual((stored, count), ([('B', 2.5, 550)], 2))


if __name__ == '__main__':
    unittest.main()
