import json
import os
import sqlite3
import tempfile
import unittest
from unittest import mock

import databases.manufacturer_db as manufacturer_db
import databases.sqlite3
import utils.cache
import utils.db_sync
import utils.support_marker as support_marker
from models.motherboard_item import MotherboardItem
from models.motherboard_support import MotherboardSupport
from repository.motherboard_item_repository import MotherboardItemRepository
from repository.motherboard_support_repository import MotherboardSupportRepository

CPU = json.dumps({"CPU Model": "Ryzen 5 9600X"})


class TestDbSync(unittest.TestCase):
    """Runs in an empty folder, so it never touches the project's databases and cache."""

    def setUp(self):
        self.old_cwd = os.getcwd()
        self.folder = tempfile.TemporaryDirectory()
        os.chdir(self.folder.name)
        self.shared = databases.sqlite3.SQLite3('database.db')
        self.shared.install()

    def tearDown(self):
        self.shared.close()
        os.chdir(self.old_cwd)
        self.folder.cleanup()

    def add_board(self, db, manufacturer, name, supports=(), specs=()):
        fields = dict(id=None, orig_id='1', title=name, price=None, link=f'https://x/{name}', description='',
                      category='AMD', manufacturer=manufacturer)
        board_id = MotherboardItemRepository(db).add(MotherboardItem(**fields))
        for type, data in supports:
            db.cursor.execute('INSERT INTO motherboard_supports (mb_item_id, type, data) VALUES (?, ?, ?)', (board_id, type, data))
        for type, text in specs:
            db.cursor.execute('INSERT INTO motherboard_techspecs (mb_item_id, type, text) VALUES (?, ?, ?)', (board_id, type, text))
        db.conn.commit()
        return board_id

    def rows(self, sql, *args):
        return [tuple(row) for row in self.shared.conn.execute(sql, args).fetchall()]

    def test_new_file_starts_with_the_shared_data(self):
        self.add_board(self.shared, 'ASUS', 'a1')
        msi_id = self.add_board(self.shared, 'MSI', 'm1', [('cpu', CPU)], [('cpu_socket', 'AM5')])
        db = manufacturer_db.open_manufacturer_db('MSI')
        items = MotherboardItemRepository(db).getAllMotherboards(10, 0)
        self.assertEqual([(i.id, i.title) for i in items], [(msi_id, 'm1')])
        self.assertEqual(support_marker.count_rows(db, msi_id), 1)
        db.close()

    def test_failed_copy_leaves_no_file(self):
        with mock.patch.object(manufacturer_db, 'copy_from_shared', side_effect=sqlite3.OperationalError('disk full')):
            with self.assertRaises(sqlite3.OperationalError):
                manufacturer_db.open_manufacturer_db('MSI')
        self.assertEqual([f for f in os.listdir('.') if f.startswith('msi')], [])

    def test_boards_with_the_same_id_in_two_files_do_not_mix(self):
        for manufacturer in ['MSI', 'GIGABYTE']:
            db = manufacturer_db.open_manufacturer_db(manufacturer)
            self.assertEqual(self.add_board(db, manufacturer, manufacturer, [('cpu', CPU)], [('cpu_socket', 'AM5')]), 1)
            db.close()
        utils.db_sync.sync_manufacturers(['MSI', 'GIGABYTE'])
        self.assertEqual(self.rows('SELECT i.manufacturer, COUNT(*) FROM motherboard_supports s JOIN motherboard_items i '
                                   'ON i.id = s.mb_item_id GROUP BY 1'), [('GIGABYTE', 1), ('MSI', 1)])
        self.assertEqual(self.rows('SELECT COUNT(*) FROM cpus'), [(1,)])
        self.assertEqual(self.rows('SELECT COUNT(*) FROM motherboard_cpu'), [(2,)])

    def test_sync_keeps_ids_and_other_manufacturers_and_repeats_without_changes(self):
        asus_id = self.add_board(self.shared, 'ASUS', 'a1', [('cpu', CPU)])
        msi_id = self.add_board(self.shared, 'MSI', 'm1', [('cpu', CPU)])
        db = manufacturer_db.open_manufacturer_db('MSI')
        self.add_board(db, 'MSI', 'm2', [('cpu', CPU)])
        db.close()
        utils.db_sync.sync_manufacturers(['MSI'])
        boards = self.rows('SELECT id, title FROM motherboard_items ORDER BY id')
        self.assertEqual(boards[:2], [(asus_id, 'a1'), (msi_id, 'm1')])
        supports = self.rows('SELECT * FROM motherboard_supports ORDER BY id')
        self.assertEqual(len(supports), 3)
        utils.db_sync.sync_manufacturers(['MSI'])
        self.assertEqual(self.rows('SELECT id, title FROM motherboard_items ORDER BY id'), boards)
        self.assertEqual(self.rows('SELECT * FROM motherboard_supports ORDER BY id'), supports)

    def test_changed_rows_are_replaced_and_an_empty_list_erases_nothing(self):
        msi_id = self.add_board(self.shared, 'MSI', 'm1', [('cpu', CPU), ('memory', '{"a": 1}')], [('cpu_socket', '1700')])
        db = manufacturer_db.open_manufacturer_db('MSI')
        db.conn.execute("UPDATE motherboard_techspecs SET text = 'LGA1700'")
        db.conn.execute("DELETE FROM motherboard_supports WHERE type = 'memory'")
        db.conn.commit()
        db.close()
        utils.db_sync.sync_manufacturers(['MSI'])
        self.assertEqual(self.rows('SELECT text FROM motherboard_techspecs WHERE mb_item_id = ?', msi_id), [('LGA1700',)])
        self.assertEqual(self.rows('SELECT type FROM motherboard_supports ORDER BY type'), [('cpu',), ('memory',)])

    def test_empty_file_and_errors_change_nothing(self):
        self.add_board(self.shared, 'MSI', 'm1', [('cpu', CPU)])
        manufacturer_db.open_manufacturer_db('GIGABYTE').close()
        with self.assertRaises(RuntimeError):
            utils.db_sync.sync_manufacturers(['GIGABYTE'])
        # among others an empty file (a run that stopped at the start) is passed over
        manufacturer_db.open_manufacturer_db('MSI').close()
        utils.db_sync.sync_manufacturers(['GIGABYTE', 'MSI'])
        db = manufacturer_db.open_manufacturer_db('MSI')
        self.add_board(db, 'MSI', 'm2', [('cpu', CPU)])
        db.close()
        with mock.patch('utils.support_entities.build_support_entities', side_effect=ValueError):
            with self.assertRaises(ValueError):
                utils.db_sync.sync_manufacturers(['MSI'])
        self.assertEqual(self.rows('SELECT title FROM motherboard_items'), [('m1',)])

    def test_sync_while_the_manufacturer_is_being_collected(self):
        db = manufacturer_db.open_manufacturer_db('MSI')
        board_id = self.add_board(db, 'MSI', 'm1', [('cpu', CPU)])
        db.conn.execute('INSERT INTO motherboard_supports (mb_item_id, type, data) VALUES (?, ?, ?)', (board_id, 'cpu', '{}'))
        utils.db_sync.sync_manufacturers(['MSI'])  # the uncommitted row neither blocks it nor gets in
        self.assertEqual(self.rows('SELECT data FROM motherboard_supports'), [(CPU,)])
        db.conn.commit()
        db.close()

    def test_marker_is_ignored_when_the_file_was_started_anew(self):
        db = manufacturer_db.open_manufacturer_db('MSI')
        repository = MotherboardItemRepository(db)
        item = repository.getById(self.add_board(db, 'MSI', 'm1', [('cpu', CPU)]))
        self.assertFalse(support_marker.is_done(item, db))
        support_marker.mark_done(item, db)
        self.assertTrue(support_marker.is_done(item, db))
        db.conn.execute('DELETE FROM motherboard_supports')
        self.assertFalse(support_marker.is_done(item, db))
        support_marker.mark_done(item, db)  # the manufacturer publishes no lists
        self.assertTrue(support_marker.is_done(item, db))
        db.close()

    def test_old_markers_are_carried_over(self):
        boards = {name: self.add_board(self.shared, manufacturer, name, supports) for manufacturer, name, supports in [
            ('MSI', 'done', [('cpu', CPU)]), ('MSI', 'empty', []), ('MSI', 'unmarked', [('cpu', CPU)]), ('ASUS', 'asus-empty', [])]}
        for name in ['done', 'empty', 'asus-empty']:
            utils.cache.set_cache(f'support_motherboard_item_{boards[name]}', '[]')
        utils.cache.set_json_cache(f"support_api_checked_motherboard_item_{boards['asus-empty']}", ['vga'])
        done = {}
        for manufacturer in ['MSI', 'ASUS']:
            db = manufacturer_db.open_manufacturer_db(manufacturer)
            for item in MotherboardItemRepository(db).getAllMotherboards(10, 0):
                done[item.title] = support_marker.is_done(item, db)
                if item.title == 'asus-empty':
                    self.assertEqual(support_marker.checked_types(item), ['vga'])
            db.close()
        self.assertEqual(done, {'done': True, 'empty': False, 'unmarked': False, 'asus-empty': True})

    def test_add_many_new_skips_stored_rows(self):
        board_id = self.add_board(self.shared, 'MSI', 'm1', [('cpu', CPU)])
        rows = [MotherboardSupport(None, board_id, 'cpu', CPU), MotherboardSupport(None, board_id, 'cpu', '{"b": 1}')]
        self.assertEqual(MotherboardSupportRepository(self.shared).add_many_new(rows), 1)


if __name__ == '__main__':
    unittest.main()
