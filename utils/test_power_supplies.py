import os
import tempfile
import unittest
from unittest import mock

import power_supplies
from databases.power_supplies_db import PowerSuppliesDB
from parsers.asus import power_supply as asus
from parsers.msi import power_supply as msi
from utils import power_supply_specs as specs
from utils.collect_parts import collect_parts

KINDS = ['pcie_16pin', 'pcie_16pin_w', 'pcie_8pin', 'cpu_connectors', 'sata', 'molex']


def counts(text):
    found = specs.connectors(text.split('\n'))
    return tuple(found[kind] for kind in KINDS)


class TestSpecs(unittest.TestCase):
    def test_length(self):
        for text, expected in [
            ('140 x 150 x 86 mm', 140), ('150 x 160 x 86mm', 160), ('150 x 150 x 86 mm', 150), ('190x150x86 mm', 190),
            ('16 x 15 x 8.6 Centimeter', 160), ('D180 x W150 x H86mm', 180), ('150mm*140mm*86mm mm', 140),
            ('150mm x 140mm x 86mm / 5.91 x 5.51 x 3.39 inches', 140), ('125 x 125 x 63.5 mm', 125),
            ('125 x 100 x 63.5 mm', 100), ('140(L) x 150(W) x 86(H) mm', 140), ('D=160 W=150 H=86 mm', None),
            ('D=160 x W=150 x H=86 mm', 160), ('5.51 x 5.91 x 3.39 inches', 140), ('750 mm', None), (None, None),
        ]:
            self.assertEqual(specs.length_mm(text), expected, text)

    def test_form_factor(self):
        for text, size, expected in [
            ('ATX12V', None, 'ATX'), ('SFX-L', None, 'SFX-L'), ('SFX', None, 'SFX'), ('Intel Form Factor ATX 12V v3.1', None, 'ATX'),
            (None, '160 x 150 x 86 mm', 'ATX'), (None, '5.51 x 5.91 x 3.39 inches', 'ATX'), (None, '125 x 125 x 63.5 mm', None), (None, None, None),
        ]:
            self.assertEqual(specs.form_factor(text, size), expected)

    def test_other_fields(self):
        self.assertEqual([specs.atx_version(text) for text in [
            'ATX 3.1', 'NA', 'Intel Form Factor ATX 12V v2.31', 'Intel Form Factor ATX 12V v3.0 (compatible with ATX 3.1)', 'Intel Form Factor ATX 12V', 'ATX12V 3.1', 'ATX 12V Ver. 2.52', None]],
            ['3.1', None, '2.31', '3.0', None, '3.1', '2.52', None])
        self.assertEqual([specs.efficiency(text) for text in ['80Plus Platinum', '80 PLUS Gold (up to 90%)', '80 PLUS TITANIUM', 'Silver', None]],
                         ['Platinum', 'Gold', 'Titanium', 'Silver', None])
        self.assertEqual([specs.modular(text) for text in ['Yes (full modular)', 'Fully Modular', 'Semi Modular', 'No', 'None Modular', 'Not Modular', 'Full Modular (Non-Fixed)', None]],
                         ['full', 'full', 'semi', 'no', 'no', 'no', 'full', None])

    def test_connectors(self):
        for text, expected in [
            ('MB 24/20-pin x 1\nCPU 4+4-pin x 3\nPCI-E 6+2-pin x 3\nPCI-E 16-pin x 2 (12V-2x6/ROG EQUALIZER)\nSATA x 9\nPERIPHERAL x 3',
             (2, None, 3, 3, 9, 3)),
            ('MB 24/20-pin*1\nCPU 8/4-pin*2\nPCIE 8/6-pin*4\nSATA *12\nPeripheral 4-pin*5\nFloppy*1', (0, None, 4, 2, 12, 5)),
            ('CPU 4+4-pin x 2\nPCIE 5.1 16-pin x 4\nPCIE 6+2-pin x 4\nPeriplheral x 4', (4, None, 4, 2, 0, 4)),
            ('ATX/MB 20+4 Pin x 1 : 600mm*1\nCPU/EPS 4+4 Pin x 2 : 650+150mm*1\nPCI-e 16 Pin (450W) x 1: 600mm*1\n'
             'PCI-e 6+2 Pin x 2 : 600+150mm*1\nPCI-e 6+2 Pin x 1 : 600mm*1', (1, 450, 3, 2, 0, 0)),
            ('PCI-e 16 Pin x 2: 700mm*2\nPCI-e 16 Pin to PCI-e 8 Pin x 2: 700mm*2\nPCI-e 6+2 Pin x 10 : 650mm+150mm*5\n'
             '4 Pin Peripheral x 6+4 Pin Flobby x 2 : 500mm*1', (2, None, 10, 0, 0, 6)),
            ('PCI-e 12+4 Pin x 1:700mm*1\nSATA x 3 + 4 Pin Peripheral x 1 : 500mm+120mm*1\nSATA x 2 + 4 Pin Peripheral x 2 : 500mm*1',
             (1, None, 0, 0, 5, 3)),
            ('CPU/EPS 4+4 Pin x 1(600mm)\nSATA x 4 (500mm+150mm)\n4 Pin Peripheral x 3 & 4 Pin Floppy x 1\n(500mm+150mm)', (0, None, 0, 1, 4, 3)),
            ('1 x Motherboard (24 pin)\n1 x CPU (4+4 pin)\n1 x CPU (8 pin)\n2 x PCIe 5 (12+4 pin) / 600W\n7 x PCIe (6+2 pin)\n8 x SATA\n4 x Peripheral (4 pin)',
             (2, 600, 7, 2, 8, 4)),
            ('PCI-e 6+2 Pin x 1 : 600mm*1\nSATA : 500mm+120mm+120mm*1\nPeripheral : 500mm*1', (0, None, 1, 0, None, None)),
            ('PCI-E 12V-2x6 x 1\n12VHPWR (600W) x 1\nEPS12V 4+4-pin x 2', (2, 600, 0, 2, 0, 0)),
            ('CPU & EPS 4+4 Pin x 2\n4-pin Peripheral & Floppy x 4', (0, None, 0, 2, 0, 4)),
            ('PCI-e 6+2 Pin x 4, SATA x 6\nSATA x 3 + Peripheral x1 : 500mm', (0, None, 4, 0, 9, 1)),
            ('PCI-E 16-pin x 1 (both PSU & component side, PCI-E 8-pin x 2)', (1, None, 0, 0, 0, 0)),
            ('', (None,) * 6),
        ]:
            self.assertEqual(counts(text), expected, text)

    def test_msi_has_a_row_for_each_connector(self):
        fields = specs.fields_from_specs([
            ('Protection', 'OCP'), ('PERIPHERAL (4 pin)', '4'), ('SATA (15 pin)', '16'), ('PCI-E (6+2 pin)', '8'), ('PCI-E 5.0 (16 pin)', '1 (600W)'),
            ('EPS (4+4 pin)', '1'), ('EPS (8 pin)', '1'), ('ATX (24 pin)', '1'), ('Power Watt', '1300W'), ('Dimensions (DxWxH)', '160 x 150 x 86 mm')])
        self.assertEqual([fields[kind] for kind in KINDS], [1, 600, 8, 2, 16, 4])
        self.assertEqual((fields['watts'], fields['form_factor'], fields['length_mm']), (1300, 'ATX', 160))


class TestLists(unittest.TestCase):
    def test_asus_cables_are_left_out(self):
        products = [{'link': 'https://rog.asus.com/power-supply-units/' + link} for link in
                    ['rog-equalizer/ROG-EQUALIZER/', 'rog-strix/rog-strix-850p-gaming-e/', 'rog-thor/a/']]
        with mock.patch('parsers.asus.power_supply.product_list', return_value=products):
            self.assertEqual(asus.power_supply_list(), products[1:])
            self.assertEqual(asus.power_supply_list(1), products[1:2])

    def test_msi(self):
        product, = msi.parse_list([{'id': 1, 'title': 'MAG A850GL PCIE5', 'link': 'MAG-A850GL-PCIE5', 'picture': ''}], msi.PRODUCT_URL)
        self.assertEqual((product['link'], product['image']), ('https://www.msi.com/Power-Supply/MAG-A850GL-PCIE5', None))


class TestCollect(unittest.TestCase):
    def test_page_that_was_not_loaded_is_asked_once_more(self):
        products = [{'manufacturer': 'MSI', 'name': name, 'link': name} for name in 'AB']
        asked = []

        def techspec(link):
            asked.append(link)
            return [('Power Watt', '650W')] if link == 'A' and asked.count('A') == 2 else []
        parser = mock.Mock(power_supply_list=lambda limit: products, power_supply_techspec=techspec)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.db')
            with mock.patch.dict(power_supplies.PARSERS, {'MSI': parser}), mock.patch('power_supplies.power_supplies_db_path', return_value=path):
                self.assertEqual(power_supplies.collect('MSI'), 2)
            db = PowerSuppliesDB(path)
            stored = [tuple(row) for row in db.conn.execute('SELECT name, watts FROM power_supplies')]
            db.close()
        self.assertEqual((asked, stored), (['A', 'B', 'A', 'B'], [('A', 650), ('B', None)]))

    def test_recompute(self):
        with tempfile.TemporaryDirectory() as folder:
            db = PowerSuppliesDB(os.path.join(folder, 'a.db'))
            part = {'manufacturer': 'MSI', 'name': 'A', 'link': 'a', 'watts': 1, 'efficiency': 'Gold'}
            db.save(part, [('Power Watt', '650W')])
            self.assertEqual(db.recompute(specs.fields_from_specs), [('A', 'watts', 1, 650)])
            self.assertEqual(db.recompute(specs.fields_from_specs), [])
            stored = tuple(db.conn.execute('SELECT watts, efficiency FROM power_supplies').fetchone())
            db.close()
        self.assertEqual(stored, (650, 'Gold'))

    def test_second_round_stops_when_the_site_refuses(self):
        products = [{'manufacturer': 'MSI', 'name': str(number), 'link': number} for number in range(24)]
        asked = []

        def techspec(link):  # half of the pages load in the first round, none after it
            asked.append(link)
            return [('Power Watt', '650W')] if len(asked) <= 24 and link % 2 else []
        with tempfile.TemporaryDirectory() as folder:
            db = PowerSuppliesDB(os.path.join(folder, 'a.db'))
            collect_parts('MSI', 'power supplies', products, techspec, specs.fields_from_specs, db, stop_after=10, try_again=True)
            db.close()
        self.assertEqual(len(asked), 24 + 10)


if __name__ == '__main__':
    unittest.main()
