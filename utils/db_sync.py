# Brings the manufacturers' databases (asus.db, msi.db ...) into the shared database.db.
import databases.sqlite3
import utils.support_entities
from databases.manufacturer_db import BOARD_TABLES, manufacturer_db_path

ITEM_FIELDS = ['orig_id', 'title', 'price', 'description', 'category']


def sync_manufacturers(manufacturers, shared_path=databases.sqlite3.SQLite3.DB_NAME):
    """All the given manufacturers and the rebuilt part tables go in as one transaction: the shared
    database has either everything or, after an error, exactly what it had before."""
    # another sync may be running: rebuilding the part tables takes minutes, so wait for it
    shared = databases.sqlite3.SQLite3(shared_path, timeout=1800)
    try:
        shared.install()
        shared.use_wal()
        shared.conn.execute('BEGIN IMMEDIATE')
        synced = [manufacturer for manufacturer in manufacturers if sync_manufacturer(shared, manufacturer)]
        if not synced:
            raise RuntimeError(f"no motherboards in the files of {', '.join(manufacturers)}, nothing to sync")
        utils.support_entities.build_support_entities(shared)  # commits
    except BaseException:
        shared.conn.rollback()
        raise
    finally:
        shared.close()


def sync_manufacturer(shared, manufacturer):
    source = databases.sqlite3.SQLite3(manufacturer_db_path(manufacturer))
    try:
        # one snapshot for all reads: the manufacturer may be being collected right now
        source.conn.execute('BEGIN')
        items = source.conn.execute('SELECT * FROM motherboard_items WHERE manufacturer = ? ORDER BY id', (manufacturer,)).fetchall()
        if not items:
            # a run that stopped before it stored anything; it must not stop the sync of the others
            print(f'sync_manufacturer: {manufacturer_db_path(manufacturer)} has no motherboards, skipped')
            return None
        stored = {row['link']: row for row in shared.conn.execute(
            'SELECT * FROM motherboard_items WHERE manufacturer = ?', (manufacturer,)).fetchall()}

        counts = {'boards added': 0, 'boards updated': 0, 'rows added': 0, 'rows removed': 0}
        for item in items:
            shared_id = sync_item(shared, item, stored.get(item['link']), counts)
            for table, column in BOARD_TABLES.items():
                sync_board_rows(source, shared, table, column, item['id'], shared_id, counts)
        sync_filters(source, shared)
        # a board the file does not have is kept: the file may have been started anew
        counts['boards only in the shared database'] = len(stored.keys() - {item['link'] for item in items})
        print(f"sync_manufacturer: {manufacturer}: {len(items)} boards, {counts}")
        return counts
    finally:
        source.close()


def sync_item(shared, item, stored, counts):
    """Boards are matched by manufacturer and link; a known one keeps its id in the shared database."""
    if stored is None:
        columns = ITEM_FIELDS + ['link', 'manufacturer', 'created_at', 'updated_at', 'last_seen_at']
        counts['boards added'] += 1
        return shared.conn.execute(
            f"INSERT INTO motherboard_items ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
            [item[column] for column in columns]).lastrowid
    columns = ITEM_FIELDS + ['updated_at', 'last_seen_at']
    if any(item[column] != stored[column] for column in columns):
        shared.conn.execute(f"UPDATE motherboard_items SET {', '.join(f'{column} = ?' for column in columns)} WHERE id = ?",
                            [item[column] for column in columns] + [stored['id']])
        counts['boards updated'] += any(item[column] != stored[column] for column in ITEM_FIELDS)
    return stored['id']


def sync_board_rows(source, shared, table, column, source_id, shared_id, counts):
    """The board's rows become the same as in the manufacturer's file, type by type. A type the file has
    no rows of is left alone: an empty list more often means a failed download than a withdrawn one."""
    rows = {}
    for row in source.conn.execute(f'SELECT type, {column}, updated_at FROM {table} WHERE mb_item_id = ? ORDER BY id', (source_id,)):
        rows.setdefault((row[0], row[1]), row[2])
    types = {type for type, _ in rows}
    stored = set()
    outdated = []
    for row in shared.conn.execute(f'SELECT id, type, {column} FROM {table} WHERE mb_item_id = ?', (shared_id,)):
        key = (row[1], row[2])
        if key in rows:
            stored.add(key)
        elif row[1] in types:
            outdated.append((row[0],))
    new = [(shared_id, type, value, updated_at) for (type, value), updated_at in rows.items() if (type, value) not in stored]
    shared.conn.executemany(f'DELETE FROM {table} WHERE id = ?', outdated)
    shared.conn.executemany(f'INSERT INTO {table} (mb_item_id, type, {column}, updated_at) VALUES (?, ?, ?, ?)', new)
    counts['rows added'] += len(new)
    counts['rows removed'] += len(outdated)


def sync_filters(source, shared):
    for row in source.conn.execute('SELECT name, type, value FROM motherboard_filters ORDER BY id').fetchall():
        shared.conn.execute('INSERT INTO motherboard_filters (name, type, value) SELECT ?, ?, ? '
                            'WHERE NOT EXISTS (SELECT 1 FROM motherboard_filters WHERE type IS ? AND value IS ?)',
                            (row['name'], row['type'], row['value'], row['type'], row['value']))
