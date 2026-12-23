import os
import tempfile
import unittest
from unittest import mock

import coolers
from databases.coolers_db import CoolersDB
from parsers.asus import cooler as asus
from parsers.gigabyte import cooler as gigabyte
from parsers.msi import cooler as msi
from utils import cooler_specs as specs

ASUS = [
    ('Model', 'ProArt LC 240'), ('Water Block', 'Water block dimension:78 x 78 x 49 mm, Block Material (CPU Plate):Copper'),
    ('Radiator', 'Radiator Dimension: 277 x 120 x 27 mm, Radiator Material: Aluminum, Tube Length: 400 mm'),
    ('Fan', '- Size: 2 x Fan Slots (120mm), - Dimension:120 x 120 x 25 mm, - Speed: 0 ~ 3000 +/- 10%, - Noise: 39.5 dB(A), - Control Mode: PWM/ DC'),
    ('Compatibility', 'Intel: LGA 1851, 1700, 1200, 115x\nAMD: AM5,AM4'),
]


def two_models(model):
    return [
        ('Model', model), ('Water Block', 'Water block dimension:80 x 80 x 45 mm'),
        ('Radiator', 'Radiator Dimension: 121 x 272 x 27 mm\n122 x 150 x 27 mm, Radiator Material: Aluminum'),
        ('Fan', 'Fan:TUF, - Size: 2 x Fan Slots (120mm)\n1 x Fan Slot (120mm), - Dimension:120 x 120 x 25 mm, - Noise: 29 dB(A)'),
    ]


class TestSpecs(unittest.TestCase):
    def check(self, rows, **expected):
        fields = specs.fields_from_specs(rows)
        self.assertEqual({name: fields[name] for name in expected}, expected)

    def test_asus(self):
        self.check(ASUS, cooler_type='liquid', radiator_mm=240, radiator_size_mm='277 x 120 x 27', height_mm=None, fans=2, noise_db=39.5,
                   sockets='LGA1851, LGA1700, LGA1200, LGA1156, LGA1155, LGA1151, LGA1150, AM5, AM4')

    def test_a_page_for_two_models(self):
        self.check(two_models('TUF GAMING LC 120 ARGB'), radiator_mm=120, radiator_size_mm='150 x 122 x 27', fans=1)
        self.check(two_models('TUF GAMING LC 240 ARGB'), radiator_mm=240, radiator_size_mm='272 x 121 x 27', fans=2)
        self.check(two_models('TUF GAMING LC ARGB'), radiator_mm=None, radiator_size_mm=None, fans=None)

    def test_msi(self):
        self.check([('Block Dimensions (WxDxH)', '95 x 95 x 83.53 mm'), ('Pump Noise Level', '41.2 dBA'), ('Number of Fans', '3'),
                    ('Radiator Dimensions (WxDxH)', '394 x 120 x 27mm / 15.5 x 4.7 x 1.06 inches'), ('Radiator Size', '360 mm')],
                   cooler_type='liquid', radiator_mm=360, radiator_size_mm='394 x 120 x 27', fans=3, noise_db=None, sockets=None)
        self.check([('Pump', 'Speed: 3000'), ('Radiator', 'Size: 360 mm\nDimensions: 397 x 124.5 x 30 mm'),
                    ('Fan', 'Size: 362 x 125 x 28.4 mm\nQuantity: 3\nNoise: 33 .48 dBA\nLife Expectancy: 40°C，40000 hours')],
                   radiator_mm=360, radiator_size_mm='397 x 124.5 x 30', fans=3, noise_db=33.48)
        self.check([('Number of Fans', '2'), ('Fan Noise Level', '30.11dBA (MAX34.1)'), ('Radiator Dimensions', '152*121*94.5mm'), ('Radiator Heat-pipe SPEC', '4PS')],
                   cooler_type='air', radiator_mm=None, radiator_size_mm=None, height_mm=152, fans=2, noise_db=34.1)

    def test_gigabyte(self):
        self.check([('Radiator & Block', 'Dimensions : 312 x 140 x 27mm\nPump Dimension : 82 x 82 x 74mm\nTube Length : 380mm'),
                    ('Fan', 'Spec : 120 x 25mm ARGB Fan x 3\nAir Pressure : 0.25~3.14mmH20\nNoise Level : 16.9~31.0 dBA')],
                   cooler_type='liquid', radiator_mm=280, radiator_size_mm='312 x 140 x 27', fans=3, noise_db=31)
        for size, height in [('139 x 109 x 169 mm', 169), ('L139 x W107 x H163 mm', 163)]:
            self.check([('Dimensions (LxWxH)', size), ('Heat Sink Material', 'Aluminum'), ('Fan Dimensions', '120 x 25 mm x 2pcs'), ('Noise Level', '18 ~ 31 dBA')],
                       cooler_type='air', height_mm=height, fans=2, noise_db=31)

    def test_radiators_by_their_length(self):
        for length, expected in [(150, 120), (154, 120), (160, 120), (300, 240), (172, 140), (272, 240), (284, 240), (311, 280), (316, 280), (394, 360), (403, 360), (456, 420), (87, None)]:
            self.assertEqual(specs.radiator_mm([length, 120, 27]), expected, length)

    def test_sockets(self):
        for text, expected in [
            ('AM5 / AM4 / Socket TR4 / sTRX4 / SP3', 'AM5, AM4, TR4, STRX4, SP3'), ('AM3+/AM3\nSocketTR4/sTRX4', 'AM3+, AM3, TR4, STRX4'),
            ('LGA 1366/2011/2011-3/2066', 'LGA1366, LGA2011, LGA2011-V3, LGA2066'), ('Intel 1851 / 115X\nAMD TR4, sTR5', 'LGA1851, LGA1156, LGA1155, LGA1151, LGA1150, TR4, STR5'),
            ('AMD: AM5, AM4, TR4*', 'AM5, AM4, TR4'), ('AMD Socket FM2+, 939, 754', 'FM2+'), ('LGA 4677, 4710', 'LGA4677, LGA4710'), ('', None),
        ]:
            self.assertEqual(specs.sockets(text), expected, text)

    def test_noise(self):
        for text, expected in [('31 dBA @ 2000 RPM', 31), ('29.5 dB(A) (100% PWM)', 29.5), ('8.2~29 dBA (Max)', 29), ('38.8 dBA', 38.8)]:
            self.assertEqual(specs.noise_db({'noise level': text}), expected, text)

    def test_a_size_that_is_not_one_of_the_usual_is_not_taken(self):
        self.check([('Pump', 'x'), ('Radiator Size', '394mm x 120mm x 27mm'), ('Radiator', 'Dimensions: 394 x 120 x 27 mm')], radiator_mm=360)
        self.check([('Pump', 'x'), ('Model', 'LC 360'), ('Radiator', 'Size: 240 mm / 360 mm\nDimensions: 277 x 120 x 27 mm\n394 x 120 x 27 mm')], radiator_mm=360)

    def test_a_page_without_known_rows(self):
        self.assertEqual(set(specs.fields_from_specs([('Color', 'White')]).values()), {None})


class TestLists(unittest.TestCase):
    def test_what_is_not_a_cooler_is_left_out(self):
        links = {'https://rog.asus.com/cooling/cpu-liquid-coolers/rog-ryuo/rog-ryuo-240-model/': True, 'https://www.asus.com/motherboards-components/cooling/prime/prime-lc-240-argb/': True,
                 'https://rog.asus.com/cooling/fans/rog-gr120-argb-pwm-fan-hub/': False, 'https://rog.asus.com/cooling/thermal-pastes/rog-rg-07/': False,
                 'https://rog.asus.com/cooling/custom-cooling/ryujin/rog-ryujin-iii-wb/': False,
                 'https://www.asus.com/motherboards-components/cooling/asus/asus-ar120-argb-pwm-single-pack/': False,
                 'https://www.asus.com/motherboards-components/cooling/tuf-gaming/tuf-gaming-argb-pwm-fan-hub/': False,
                 'https://www.asus.com/motherboards-components/cooling/tuf-gaming/tuf-gaming-tf120-argb-fan/': False,
                 'https://www.asus.com/motherboards-components/cooling/proart/proart-pf120-fan-triple-pack/': False}
        with mock.patch.object(asus, 'product_list', return_value=[{'link': link} for link in links]):
            self.assertEqual([product['link'] for product in asus.cooler_list()], [link for link, is_cooler in links.items() if is_cooler])
            self.assertEqual(len(asus.cooler_list(1)), 1)
        with mock.patch.object(gigabyte, 'product_list', return_value=[{'name': 'AORUS EZ CHAIN FAN 120'}, {'name': 'ATC800'}]):
            self.assertEqual(gigabyte.cooler_list(), [{'name': 'ATC800'}])

    def test_msi_has_two_lists(self):
        def product_list(line, _, parse):
            return parse([{'id': 1, 'link': line + '-A', 'title': 'A', 'picture': ''}, {'id': 2, 'link': line + '-B', 'title': 'B'}])
        with mock.patch.object(msi, 'product_list', product_list):
            self.assertEqual([cooler['link'] for cooler in msi.cooler_list(1)],
                             ['https://www.msi.com/Liquid-Cooling/liquid-cooling-A', 'https://www.msi.com/Air-Cooling/air-cooling-A'])
            self.assertEqual(len(msi.cooler_list()), 4)

    def test_gigabyte_photo(self):
        from bs4 import BeautifulSoup
        from parsers.gigabyte.graphics_card import parse_list
        box = '''<div class="product_list_box"><img data-src="//static.gigabyte.com/StaticFile/Image/Global/f5/Product/48544/png/300">
            <div class="product_info_text_col"><a href="/CPU-Cooler/ATC800">ATC800</a></div>%s</div>'''
        for extra, expected in [('', 'Product/48544/png/1000'), ('<input class="compareCheckBox" product-num="7" product-img="//static.gigabyte.com/Product/7">', 'Product/7/png/1000')]:
            [cooler] = parse_list(BeautifulSoup(box % extra, 'html.parser').select('div.product_list_box'))
            self.assertTrue(cooler['image'].startswith('https://static.gigabyte.com/') and cooler['image'].endswith(expected), cooler['image'])


class TestCollect(unittest.TestCase):
    def test_collect(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'coolers.db')
            with mock.patch.object(coolers, 'coolers_db_path', return_value=path), \
                    mock.patch.object(asus, 'cooler_list', return_value=[{'manufacturer': 'ASUS', 'link': 'l', 'name': 'ProArt LC 240'}]), \
                    mock.patch.object(asus, 'cooler_techspec', return_value=ASUS), mock.patch('builtins.print'):
                self.assertEqual(coolers.collect('ASUS'), 1)
            db = CoolersDB(path)
            row = db.conn.execute('SELECT name, radiator_mm, fans FROM coolers').fetchone()
            self.assertEqual(tuple(row), ('ProArt LC 240', 240, 2))
            self.assertEqual(db.conn.execute('SELECT count(*) FROM cooler_specs').fetchone()[0], len(ASUS))
            db.close()


if __name__ == '__main__':
    unittest.main()
