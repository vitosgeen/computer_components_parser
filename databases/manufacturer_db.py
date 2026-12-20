# Every manufacturer is collected into its own SQLite file (asus.db, msi.db ...), so several can be
# collected at the same time: SQLite allows one writer per file. `make sync` (utils/db_sync.py) brings
# the files into the shared database.db, the one the API serves.
import os

import databases.sqlite3
import utils.support_marker
from models.manufacturer import Manufacturer
from repository.motherboard_item_repository import MotherboardItemRepository

BOARD_TABLES = {'motherboard_overviews': 'text', 'motherboard_techspecs': 'text', 'motherboard_supports': 'data'}
# parsers that mark a board without support lists as done
EMPTY_IS_DONE = {Manufacturer.ASUS, Manufacturer.ASROCK, Manufacturer.BIOSTAR}


def manufacturer_db_path(manufacturer):
    return f'{manufacturer.lower()}.db'


def open_manufacturer_db(manufacturer, shared_path=databases.sqlite3.SQLite3.DB_NAME):
    """The manufacturer's database; a new one starts with what the shared database already has."""
    path = manufacturer_db_path(manufacturer)
    if not os.path.exists(path):
        create_from_shared(manufacturer, path, shared_path)
    db = databases.sqlite3.SQLite3(path)
    db.install()
    db.use_wal()
    return db


def create_from_shared(manufacturer, path, shared_path):
    # built under another name, so a stopped copy is never taken for a complete database
    part_path = path + '.part'
    remove_files(part_path)
    db = databases.sqlite3.SQLite3(part_path)
    try:
        db.install()
        if os.path.exists(shared_path):
            copy_from_shared(db, manufacturer, shared_path)
        items = MotherboardItemRepository(db).getAllMotherboardsByManufacturer(manufacturer)
        for motherboard_item in items:
            utils.support_marker.carry_over_legacy(motherboard_item, db, empty_is_done=manufacturer in EMPTY_IS_DONE)
        db.close()
        os.rename(part_path, path)
    except BaseException:
        db.close()
        remove_files(part_path)
        raise
    print(f"create_from_shared: {path} created with {len(items)} {manufacturer} motherboards from {shared_path}")


def copy_from_shared(db, manufacturer, shared_path):
    # ids are kept, so the boards' rows stay linked
    db.cursor.execute('ATTACH DATABASE ? AS shared', (shared_path,))
    for table in ['motherboard_items'] + list(BOARD_TABLES):
        columns = ', '.join(row['name'] for row in db.cursor.execute(f'PRAGMA table_info({table})').fetchall())
        where = 'manufacturer = ?' if table == 'motherboard_items' \
            else 'mb_item_id IN (SELECT id FROM shared.motherboard_items WHERE manufacturer = ?)'
        db.cursor.execute(f'INSERT INTO main.{table} ({columns}) SELECT {columns} FROM shared.{table} WHERE {where} ORDER BY id',
                          (manufacturer,))
    if manufacturer == Manufacturer.ASUS:  # the only one whose parser collects site filters
        db.cursor.execute('INSERT INTO main.motherboard_filters SELECT * FROM shared.motherboard_filters')
    db.conn.commit()
    db.cursor.execute('DETACH DATABASE shared')


def remove_files(path):
    for suffix in ['', '-journal', '-wal', '-shm']:
        if os.path.exists(path + suffix):
            os.remove(path + suffix)
