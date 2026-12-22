import os
import tempfile
import unittest
from unittest import mock

import cases
from databases.cases_db import CasesDB
from parsers.asus import case as asus
from utils import case_specs as specs


class TestSpecs(unittest.TestCase):
    def test_motherboards(self):
        for text, expected in [
            ('EATX (12"x10.9")\nATX\nMicro-ATX\nMini-ITX\nBTF motherboard compatible', 'E-ATX, ATX, Micro-ATX, Mini-ITX'),
            ('SSI CEB Compatible 12" x 11" (305 x 267 mm)\nMini-DTX\nDTX\nMini-ITX\nMicro-ATX\nATX', 'SSI CEB, ATX, Micro-ATX, DTX, Mini-DTX, Mini-ITX'),
            ('mini-ITX/m-ATX', 'Micro-ATX, Mini-ITX'), ('M-ATX / ITX', 'Micro-ATX, Mini-ITX'), ('XL-ATX/ATX/Micro ATX', 'XL-ATX, ATX, Micro-ATX'),
            ('Regular: E-ATX / ATX\nBack-connect: ATX / Micro-ATX\nE-ATX: Up to 305 x 280 mm', 'E-ATX, ATX, Micro-ATX'),
            ('Extended ATX / ATX', 'E-ATX, ATX'), ('XL ATX / E ATX', 'XL-ATX, E-ATX'), ('Mid Tower', None), (None, None),
        ]:
            self.assertEqual(specs.motherboards(text), expected, text)

    def test_limits(self):
        for text, expected in [
            ('430 mm / 16.93 inches', 430), ('198mm', 198), ('Above 220mm', 220), ('140-180 mm', 180), ('140 mm ~ 180 mm', 180), ('160 mm (ATX or SFX)', 160),
            ('180 mm / 7.09 inches or\n300 mm / 11.81 inches (without 3.5\'\' HDD tray installed)', 180),
            ('450 mm (Riser Cable above 200mm in length is required)', 450),
            ('400 mm (360 mm with front radiator)', 360), ('400 mm, 360 mm with 30 mm radiator', 360), ('No limit', None), (None, None),
        ]:
            self.assertEqual(specs.limit_mm(text), expected, text)

    def test_radiators(self):
        for rows, expected in [
            ({'radiator support (top)': '360 mm\n240 mm', 'radiator support (rear)': '120 mm'}, {'top': 360, 'rear': 120}),
            ({'radiator size support': 'Top: 120 / 240 / 280 mm (thickness: 80 mm)\nFront: NA\nRear: 120 mm\nPSU shroud: 240 mm'}, {'top': 280, 'rear': 120}),
            ({'radiator support': 'Top : 120mm x3 / 240mm x1 / 360mm x1\nRear : Max 140mm'}, {'top': 360, 'rear': 140}),
            ({'radiator support': 'Rear: 120 mm\n*Max length 400mm\nTop: 120 mm\n240 mm'}, {'rear': 120, 'top': 240}),
            ({'radiator size support': 'Front: N/A\nTop: N/A'}, {}), ({'slots': '7'}, None),
        ]:
            self.assertEqual(specs.radiators(rows), expected)

    def test_counts(self):
        self.assertEqual([specs.expansion_slots(text) for text in [
            '2 (additional vertical)\n8', '8 + 2 (Requires PCI-E Riser Cable)', '7 or 2 (requires PCIE riser cable)', '7 (Horizontal) + 2 (Vertical)', '(3 expansion slots space)', '7\n*Max GPU length 330mm', '4\nPCIe 5.0', None]],
            [8, 8, 7, 7, 3, 7, 4, None])
        for name, text, expected in [
            ('drive bays', '1 x 3.5"+ 2 x 2.5" or 4 x 2.5"', 1), ('drive bays', '2 x 3.5 or 3 x 2.5” Bay', 2),
            ('drive bays', '4 x 2.5"/3.5" Combo Bay\n4 x 2.5" Bay', 4), ('drive mount support', '3 x 2.5” / 2 x 3.5”', 2),
            ('drive mount support', '2 x 2.5”\n1 x 3.5”\n1 x 2.5” / 3.5”', 2), ('drive mount support', 'Up to 2 x 2.5" SSD', 0),
            ('drive bays', '2.5" x 2\n3.5" x 2', 2), ('drive bays', '2 x 2.5" or 3.5"', 2), ('drive bays', '2 x 2.5"/3.5" (max 2 x 3.5")', 2),
            ('drive bays', 'Two 3.5" bays', None),
            ('3.5" drive support', '2 + 3 (Replace from bottom fans)', 2), ('3.5“/2.5” drive bays', '3 or 2.5" SSD x3', 3),
            ('3.5“/2.5” drive bays', '3.5“ x 3/2.5 x 2 (internal)', 3), ('3.5“/2.5” drive bays', '3.5"x1 +5(internal)', 5),
            ('3.5“/2.5” drive bays', '3.5” * 2/2.5*1(internal)', 2), ('expansion slots', '7', None),
        ]:
            self.assertEqual(specs.bays_35({name: text}), expected, text)

    def test_size(self):
        for text, expected in [
            ('H=714 W=301 D=671 mm (Within ± 1% error)', '714 x 671 x 301'), ('H611x W290x D565 mm', '611 x 565 x 290'), ('H469*W211*D458 mm', '469 x 458 x 211'),
            ('194 (W) x 531 (H) x 386 (D) mm\n7.64 (W) x 20.9 (H) x 15.2 (D) inch', '531 x 386 x 194'), ('235*520*485 mm (W*H*D)', '520 x 485 x 235'),
            ('518.7 x 290 x 482 mm / 20.42 x 11.42 x 18.98 inches', '518.7 x 482 x 290'), ('23 x 52 x 48.5 cm', '520 x 485 x 230'),
            ('17.7 x 8.5 x 18.9 in / 45.0 x 21.5 x 48.0 cm', '480 x 450 x 215'),
            ('20.42 x 11.42 x 18.98 inches', None), (None, None),
        ]:
            self.assertEqual(specs.size_mm(text), expected, text)

    def test_gigabyte_has_the_limits_in_one_row(self):
        fields = specs.fields_from_specs([
            ('Case Form Factor', 'Mid Tower'), ('M/B Type', 'mini-ITX/m-ATX/ATX'), ('Power Supply Type', 'Standard ATX (Not included)'),
            ('Maximum Compatibility', 'CPU Height : 170mm\nVGA Length : 400mm\nPSU Length : 180mm')])
        self.assertEqual([fields[name] for name in ['case_type', 'max_cooler_mm', 'max_gpu_mm', 'max_psu_mm', 'psu_form_factor', 'radiators', 'max_radiator_mm']],
                         ['Mid Tower', 170, 400, 180, 'ATX', None, None])

    def test_other_rows_of_msi(self):
        for text, expected in [('Standard ATX, max up to 220mm (without 3.5\'\' HDD tray installed)', 220),
                               ('ATX, 160 mm or up to 200 mm (without 3.5" HDD tray)', 160), ('ATX', None)]:
            fields = specs.fields_from_specs([('Power Supply Support', text), ('Dimensions w/o Feet/Protrusions/Screws (DxWxH)', '420 x 225 x 485 mm')])
            self.assertEqual((fields['max_psu_mm'], fields['psu_form_factor'], fields['size_mm']), (expected, 'ATX', '485 x 420 x 225'))
        self.assertEqual([specs.case_type(text) for text in ['Micro- ATX Tower', 'Micro ATX-Tower', 'Mid-Size', 'Mid-Tower', 'Test Bench', 'ATX / Micro ATX']],
                         ['Micro Tower', 'Micro Tower', 'Mid Tower', 'Mid Tower', 'Test Bench', None])

    def test_old_gigabyte_case(self):
        fields = specs.fields_from_specs([('Case Form Factor', 'ATX / Micro ATX')])
        self.assertEqual((fields['case_type'], fields['motherboards']), (None, 'ATX, Micro-ATX'))


class TestRun(unittest.TestCase):
    def test_asus_accessories_are_left_out(self):
        products = [{'link': link} for link in ['https://rog.asus.com/cases/rog-z11-model/', 'https://rog.asus.com/graphics-cards/accessories/a/',
                                                'https://www.asus.com/motherboards-components/cases/tuf-gaming/tuf-gaming-argb-lighting-kit-for-gt502-horizon-series/']]
        with mock.patch('parsers.asus.case.product_list', return_value=products):
            self.assertEqual(asus.case_list(), products[:1])

    def test_case_is_stored(self):
        parser = mock.Mock(case_list=lambda limit: [{'manufacturer': 'MSI', 'name': 'A', 'link': 'a'}],
                           case_techspec=lambda link: [('Maximum GPU Length', '330 mm'), ('Radiator Size Support', 'Top: N/A')])
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.db')
            with mock.patch.dict(cases.PARSERS, {'MSI': parser}), mock.patch('cases.cases_db_path', return_value=path):
                self.assertEqual(cases.collect('MSI'), 1)
            db = CasesDB(path)
            stored = [tuple(row) for row in db.conn.execute('SELECT name, max_gpu_mm, radiators, max_radiator_mm FROM cases')]
            db.close()
        self.assertEqual(stored, [('A', 330, 'none', 0)])


if __name__ == '__main__':
    unittest.main()
