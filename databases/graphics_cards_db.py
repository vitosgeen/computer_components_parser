from databases.parts_db import PartsDB


def graphics_cards_db_path(manufacturer):
    return f'{manufacturer.lower()}-graphics-cards.db'


class GraphicsCardsDB(PartsDB):
    TABLE = 'graphics_cards'
    SPECS_TABLE = 'graphics_card_specs'
    SPECS_KEY = 'graphics_card_id'
    FIELDS = ['orig_id', 'name', 'model', 'brand', 'gpu', 'memory_gb', 'memory_type', 'bus', 'length_mm', 'width_mm',
              'thickness_mm', 'radiator_mm', 'slots', 'tdp_w', 'psu_w', 'power_connectors', 'image']
    COLUMNS = '''
                orig_id TEXT,                   -- id on the manufacturer's site
                name TEXT,
                model TEXT,                     -- "DUAL-RTX5060-8G-A"
                brand TEXT,                     -- who made the chip: NVIDIA / AMD
                gpu TEXT,                       -- "GeForce RTX 5060 Ti"
                memory_gb REAL,
                memory_type TEXT,               -- "GDDR7"
                bus TEXT,                       -- "PCIe 5.0"
                length_mm REAL,                 -- the longest side
                width_mm REAL,                  -- from the slot to the edge of the card
                thickness_mm REAL,
                radiator_mm REAL,               -- radiator of a liquid cooled card: its length (272) or its nominal size (240)
                slots REAL,                     -- slots taken, 2.5
                tdp_w INTEGER,                  -- power the card draws (MSI)
                psu_w INTEGER,                  -- power supply the manufacturer recommends
                power_connectors TEXT,          -- "1 x 16-pin", "2 x 8-pin + 1 x 6-pin", "none",
                                                -- "GC-HPWR" (from the motherboard only); NULL: not stated
                image TEXT,'''

    def install(self):
        super().install()
        # columns added after a file was first created
        columns = [row['name'] for row in self.conn.execute('PRAGMA table_info(graphics_cards)')]
        if 'tdp_w' not in columns:
            self.conn.execute('ALTER TABLE graphics_cards ADD COLUMN tdp_w INTEGER')
        self.conn.commit()
