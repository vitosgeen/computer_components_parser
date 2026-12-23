# service for the graphics cards, power supplies, cases and coolers, read from the files they are collected into
# (asus-graphics-cards.db ...): they have no links to motherboards, so they are not copied into database.db
import os
import sqlite3

import services.entity_service
from databases.cases_db import CasesDB, cases_db_path
from databases.coolers_db import CoolersDB, coolers_db_path
from databases.graphics_cards_db import GraphicsCardsDB, graphics_cards_db_path
from databases.power_supplies_db import PowerSuppliesDB, power_supplies_db_path
from models.manufacturer import Manufacturer

MANUFACTURERS = [Manufacturer.ASUS, Manufacturer.MSI, Manufacturer.GIGABYTE]

# URL -> the table and the file of a manufacturer
PARTS = {
    'graphics-cards': (GraphicsCardsDB, graphics_cards_db_path),
    'power-supplies': (PowerSuppliesDB, power_supplies_db_path),
    'cases': (CasesDB, cases_db_path),
    'coolers': (CoolersDB, coolers_db_path),
}


def columns(name):
    """`link` is the key of a part; ids are left out, they are only unique within a file."""
    return ['link', 'manufacturer'] + PARTS[name][0].FIELDS + ['created_at', 'updated_at']


class PartsService:
    def page(self, name, limit, offset):
        """One page of the parts of all manufacturers that have a file."""
        limit = services.entity_service.clamp(limit, 100)
        offset = services.entity_service.clamp(offset, 0, services.entity_service.MAX_ID)
        rows = self.rows(name)
        return {'data': rows[offset:offset + limit], 'total': len(rows), 'limit': limit, 'offset': offset}

    @staticmethod
    def rows(name):
        db, db_path = PARTS[name]
        rows = []
        for path in map(db_path, MANUFACTURERS):
            if not os.path.exists(path):
                continue
            conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=30)  # it may be collected into right now
            conn.row_factory = sqlite3.Row
            try:
                rows += [dict(row) for row in conn.execute(f'SELECT {", ".join(columns(name))} FROM {db.TABLE} ORDER BY id')]
            finally:
                conn.close()
        return rows
