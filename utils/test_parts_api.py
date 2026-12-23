import os
import sys
import tempfile
import unittest
from unittest import mock

from databases.cases_db import CasesDB

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'api'))
from routes.entity_routes import openapi_paths  # noqa: E402
from services import parts_service  # noqa: E402


class TestPartsApi(unittest.TestCase):
    def test_pages_go_through_the_files_of_all_manufacturers(self):
        with tempfile.TemporaryDirectory() as folder:
            def path(manufacturer):
                return os.path.join(folder, f'{manufacturer}.db')
            for manufacturer, names in [('ASUS', 'AB'), ('GIGABYTE', 'C')]:  # MSI has no file
                db = CasesDB(path(manufacturer))
                for name in names:
                    db.save({'manufacturer': manufacturer, 'name': name, 'link': name, 'max_gpu_mm': 400}, [('Slots', '7')])
                db.close()
            with mock.patch.dict(parts_service.PARTS, {'cases': (CasesDB, path)}):
                first = parts_service.PartsService().page('cases', '2', None)
                second = parts_service.PartsService().page('cases', '2', '2')
            self.assertEqual(sorted(os.listdir(folder)), ['ASUS.db', 'GIGABYTE.db'])
        self.assertEqual([row['name'] for row in first['data'] + second['data']], ['A', 'B', 'C'])
        self.assertEqual((first['total'], second['total']), (3, 3))
        self.assertEqual((first['data'][0]['manufacturer'], first['data'][0]['max_gpu_mm'], 'id' in first['data'][0]), ('ASUS', 400, False))

    def test_openapi_has_the_parts(self):
        paths, schemas = openapi_paths()
        self.assertTrue({'/graphics-cards', '/power-supplies', '/cases', '/coolers', '/cpus', '/motherboard-list'} <= set(paths))
        self.assertIn('max_gpu_mm', schemas['Cases']['properties'])
        self.assertTrue({'Motherboards', 'Cpus', 'StorageDevices', 'MotherboardCpu'} <= set(schemas))


if __name__ == '__main__':
    unittest.main()
