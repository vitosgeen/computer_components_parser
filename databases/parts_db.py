# Parts of one kind of a manufacturer (graphics cards, power supplies) are collected into a file of their own,
# so they can be collected while the same manufacturer's motherboards are.
import databases.sqlite3


class PartsDB:
    TABLE = None        # "graphics_cards"
    SPECS_TABLE = None  # "graphics_card_specs": the spec page as it is, row by row
    SPECS_KEY = None    # its column with the id of the part, "graphics_card_id"
    FIELDS = []         # columns of TABLE besides the manufacturer, the link and the times
    COLUMNS = ''        # SQL of these columns

    def __init__(self, path):
        self.db = databases.sqlite3.SQLite3(path)
        self.conn = self.db.conn
        self.install()

    def install(self):
        self.conn.executescript(f'''
            CREATE TABLE IF NOT EXISTS {self.TABLE} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                manufacturer TEXT NOT NULL,     -- who made the part: ASUS, MSI ...
                link TEXT NOT NULL UNIQUE,
                {self.COLUMNS}
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS {self.SPECS_TABLE} (
                {self.SPECS_KEY} INTEGER NOT NULL REFERENCES {self.TABLE} (id),
                position INTEGER NOT NULL,
                name TEXT NOT NULL,
                value TEXT NOT NULL,
                PRIMARY KEY ({self.SPECS_KEY}, position)
            );
        ''')
        self.conn.commit()

    def save(self, part, specs):
        """A part is known by its link. Fields the site no longer states keep their stored value."""
        stored = self.conn.execute(f'SELECT * FROM {self.TABLE} WHERE link = ?', (part['link'],)).fetchone()
        if stored is None:
            columns = ['manufacturer', 'link'] + self.FIELDS
            part_id = self.conn.execute(
                f"INSERT INTO {self.TABLE} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
                [part.get(column) for column in columns]).lastrowid
        else:
            part_id = stored['id']
            changed = [field for field in self.FIELDS if part.get(field) is not None and part[field] != stored[field]]
            if changed:
                self.conn.execute(
                    f"UPDATE {self.TABLE} SET {', '.join(f'{field} = ?' for field in changed)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    [part[field] for field in changed] + [part_id])
            self.conn.execute(f'UPDATE {self.TABLE} SET last_seen_at = CURRENT_TIMESTAMP WHERE id = ?', (part_id,))
        if specs:
            self.conn.execute(f'DELETE FROM {self.SPECS_TABLE} WHERE {self.SPECS_KEY} = ?', (part_id,))
            self.conn.executemany(f'INSERT INTO {self.SPECS_TABLE} VALUES (?, ?, ?, ?)',
                                  [(part_id, position, name, value) for position, (name, value) in enumerate(specs)])
        self.conn.commit()
        return part_id

    def recompute(self, fields_from_specs):
        """Read the fields again from the stored spec pages, after the reading was corrected. As in save(), a
        field that the stored page does not state keeps its value: an earlier version of the page may have had it.
        Returns [(name, field, old value, new value)]."""
        changes = []
        for part in self.conn.execute(f'SELECT * FROM {self.TABLE}').fetchall():
            specs = [tuple(row) for row in self.conn.execute(
                f'SELECT name, value FROM {self.SPECS_TABLE} WHERE {self.SPECS_KEY} = ? ORDER BY position', (part['id'],))]
            if not specs:
                continue
            for field, value in fields_from_specs(specs).items():
                if value is not None and value != part[field]:
                    changes.append((part['name'], field, part[field], value))
                    self.conn.execute(f'UPDATE {self.TABLE} SET {field} = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', (value, part['id']))
        self.conn.commit()
        return changes

    def close(self):
        self.db.close()
