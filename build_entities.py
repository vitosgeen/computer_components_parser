# Rebuild cpus / memories / storage_devices and their motherboard links from the stored support rows,
# without crawling any site. The parser runs the same build at the end of every manufacturer run.
import databases.sqlite3
import utils.support_entities

if __name__ == '__main__':
    db = databases.sqlite3.SQLite3()
    db.install()
    db.use_wal()
    utils.support_entities.build_support_entities(db)
