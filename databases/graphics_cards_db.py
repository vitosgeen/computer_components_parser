# Graphics cards of a manufacturer are collected into a file of their own (asus-graphics-cards.db),
# so they can be collected while the same manufacturer's motherboards are.
import databases.sqlite3

FIELDS = ['orig_id', 'name', 'model', 'brand', 'gpu', 'memory_gb', 'memory_type', 'bus', 'length_mm', 'width_mm',
          'thickness_mm', 'radiator_mm', 'slots', 'tdp_w', 'psu_w', 'power_connectors', 'image']


def graphics_cards_db_path(manufacturer):
    return f'{manufacturer.lower()}-graphics-cards.db'


class GraphicsCardsDB:
    def __init__(self, path):
        self.db = databases.sqlite3.SQLite3(path)
        self.conn = self.db.conn
        self.install()

    def install(self):
        self.conn.executescript('''
            CREATE TABLE IF NOT EXISTS graphics_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                manufacturer TEXT NOT NULL,     -- who made the card: ASUS, MSI ...
                orig_id TEXT,                   -- id on the manufacturer's site
                link TEXT NOT NULL UNIQUE,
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
                image TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            -- the spec page as it is, row by row
            CREATE TABLE IF NOT EXISTS graphics_card_specs (
                graphics_card_id INTEGER NOT NULL REFERENCES graphics_cards (id),
                position INTEGER NOT NULL,
                name TEXT NOT NULL,
                value TEXT NOT NULL,
                PRIMARY KEY (graphics_card_id, position)
            );
        ''')
        # columns added after a file was first created
        columns = [row['name'] for row in self.conn.execute('PRAGMA table_info(graphics_cards)')]
        if 'tdp_w' not in columns:
            self.conn.execute('ALTER TABLE graphics_cards ADD COLUMN tdp_w INTEGER')
        self.conn.commit()

    def save(self, card, specs):
        """A card is known by its link. Fields the site no longer states keep their stored value."""
        stored = self.conn.execute('SELECT * FROM graphics_cards WHERE link = ?', (card['link'],)).fetchone()
        if stored is None:
            columns = ['manufacturer', 'link'] + FIELDS
            card_id = self.conn.execute(
                f"INSERT INTO graphics_cards ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
                [card.get(column) for column in columns]).lastrowid
        else:
            card_id = stored['id']
            changed = [field for field in FIELDS if card.get(field) is not None and card[field] != stored[field]]
            if changed:
                self.conn.execute(
                    f"UPDATE graphics_cards SET {', '.join(f'{field} = ?' for field in changed)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    [card[field] for field in changed] + [card_id])
            self.conn.execute('UPDATE graphics_cards SET last_seen_at = CURRENT_TIMESTAMP WHERE id = ?', (card_id,))
        if specs:
            self.conn.execute('DELETE FROM graphics_card_specs WHERE graphics_card_id = ?', (card_id,))
            self.conn.executemany('INSERT INTO graphics_card_specs VALUES (?, ?, ?, ?)',
                                  [(card_id, position, name, value) for position, (name, value) in enumerate(specs)])
        self.conn.commit()
        return card_id

    def close(self):
        self.db.close()
