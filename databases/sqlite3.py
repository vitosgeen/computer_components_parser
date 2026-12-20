# connect to sqlite3 database
import sqlite3

# class to connect to sqlite3 database
# part entities and their links to motherboards (see create_entity_tables); links first, so they go before what they point to
ENTITY_TABLES = ['motherboard_cpu', 'motherboard_memory', 'motherboard_storage_device', 'cpus', 'memories', 'storage_devices', 'motherboards']

class SQLite3:
    DB_NAME = 'database.db'
    
    # constructor
    def __init__(self, db_name=DB_NAME, timeout=60):
        self.db_name = db_name
        # wait up to `timeout` seconds for a lock another process holds (a backup, the API, a second run) instead of failing after 5 s
        self.conn = sqlite3.connect(self.db_name, check_same_thread=False, timeout=timeout)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()

    # install tables
    def install(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS motherboard_filters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                type TEXT,
                value TEXT
            )
            ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS motherboard_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                orig_id text,
                title TEXT,
                price REAL,
                link TEXT,
                description TEXT,
                category TEXT,
                manufacturer TEXT
            )
            ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS motherboard_overviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mb_item_id INTEGER,
                type TEXT,
                text TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            ''')
        self.cursor.execute(''' CREATE TABLE IF NOT EXISTS motherboard_techspecs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mb_item_id INTEGER,
                type TEXT,
                text TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            ''')
        self.cursor.execute(''' CREATE TABLE IF NOT EXISTS motherboard_supports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mb_item_id INTEGER,
                type TEXT,
                data TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            ''')
        self.conn.commit()
        self.migrate()

    # schema changes for databases created by older versions; safe to run on every start
    def migrate(self):
        # motherboard_items: when a row was added, last changed and last seen on the manufacturer site
        columns = [row['name'] for row in self.cursor.execute('PRAGMA table_info(motherboard_items)').fetchall()]
        for column in ['created_at', 'updated_at', 'last_seen_at']:
            if column not in columns:
                # SQLite cannot add a column with a CURRENT_TIMESTAMP default, so backfill existing rows
                self.cursor.execute(f'ALTER TABLE motherboard_items ADD COLUMN {column} TIMESTAMP')
                self.cursor.execute(f'UPDATE motherboard_items SET {column} = CURRENT_TIMESTAMP WHERE {column} IS NULL')

        # indexes for the lookups the parser runs before every insert and for the API
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_motherboard_items_link ON motherboard_items (link)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_motherboard_items_manufacturer ON motherboard_items (manufacturer)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_motherboard_items_updated_at ON motherboard_items (updated_at)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_motherboard_overviews_item_type ON motherboard_overviews (mb_item_id, type)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_motherboard_techspecs_item_type ON motherboard_techspecs (mb_item_id, type)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_motherboard_supports_item_type ON motherboard_supports (mb_item_id, type)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_motherboard_filters_type_value ON motherboard_filters (type, value)')
        self.create_entity_tables()
        self.conn.commit()

    # Compatible parts as separate entities, linked to motherboards (many-to-many).
    # Built from motherboard_supports by utils/support_entities.py; ids stay the same between runs,
    # because rows are matched by their natural key (`key` column).
    def create_entity_tables(self):
        self.cursor.executescript('''
            -- one row per motherboard with the fields that matter for picking parts;
            -- id = motherboard_items.id (the mb_item_id of every link table); full specs stay in motherboard_techspecs
            CREATE TABLE IF NOT EXISTS motherboards (
                id INTEGER PRIMARY KEY REFERENCES motherboard_items (id),
                manufacturer TEXT,              -- ASUS, ASROCK ...
                platform TEXT,                  -- Intel / AMD
                name TEXT,
                model TEXT,
                socket TEXT,                    -- "LGA1700", "AM5"
                chipset TEXT,                   -- "Z790", "B650E", "TRX50"
                form_factor TEXT,               -- ATX, Micro ATX, Mini-ITX, E-ATX, ...
                memory_type TEXT,               -- DDR4 / DDR5 (several: "DDR4/DDR5")
                memory_slots INTEGER,
                max_memory_gb INTEGER,
                image TEXT,
                link TEXT,
                price REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_motherboards_socket ON motherboards (socket);
            CREATE INDEX IF NOT EXISTS idx_motherboards_chipset ON motherboards (chipset);

            CREATE TABLE IF NOT EXISTS cpus (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL UNIQUE,       -- brand + model, e.g. "INTEL|13900K", "AMD|PRO 8700G"
                brand TEXT,                     -- Intel / AMD
                series TEXT,                    -- "Core i9", "Ryzen 7 PRO", "Xeon"
                model TEXT,                     -- "13900K", "PRO 8700G", "E3-1240 V3"
                name TEXT,                      -- "Core i9-13900K"
                socket TEXT,                    -- "LGA1700", "AM5"
                cores INTEGER,
                frequency TEXT,                 -- base clock, "3.0GHz"
                tdp TEXT,                       -- "125W", "45-65W"
                l2 TEXT,
                l3 TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS motherboard_cpu (
                mb_item_id INTEGER NOT NULL REFERENCES motherboard_items (id),
                cpu_id INTEGER NOT NULL REFERENCES cpus (id),
                stepping TEXT,                  -- the validated stepping, "B0"
                bios TEXT,                      -- validated since BIOS
                note TEXT,
                PRIMARY KEY (mb_item_id, cpu_id)
            );
            CREATE INDEX IF NOT EXISTS idx_motherboard_cpu_cpu ON motherboard_cpu (cpu_id);

            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL UNIQUE,       -- vendor + part number + size
                vendor TEXT,
                part_number TEXT,
                size TEXT,                      -- "16GB", "2x16GB" (a kit)
                modules INTEGER,                -- 1 for a single module, 2 for "2x16GB"
                module_gb INTEGER,              -- 16 for "2x16GB"
                total_gb INTEGER,               -- 32 for "2x16GB"
                type TEXT,                      -- DDR3 / DDR4 / DDR5 (from the motherboard when the list has none)
                speed TEXT,                     -- rated module speed, MT/s
                ss_ds TEXT,                     -- single / double sided
                chip TEXT,                      -- chip brand / die
                timing TEXT,
                voltage TEXT,
                xmp_expo TEXT,                  -- "XMP", "EXPO", "XMP/EXPO"
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS motherboard_memory (
                mb_item_id INTEGER NOT NULL REFERENCES motherboard_items (id),
                memory_id INTEGER NOT NULL REFERENCES memories (id),
                run_speed TEXT,                 -- speed validated on this motherboard
                dimm TEXT,                      -- number of DIMMs validated, "1,2" / "2,4"
                note TEXT,
                PRIMARY KEY (mb_item_id, memory_id)
            );
            CREATE INDEX IF NOT EXISTS idx_motherboard_memory_memory ON motherboard_memory (memory_id);

            CREATE TABLE IF NOT EXISTS storage_devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL UNIQUE,       -- vendor + model
                vendor TEXT,
                model TEXT,
                type TEXT,                      -- "M.2 SSD", "SATA SSD", "HDD", "U.2 SSD", "USB Storage" ...
                interface TEXT,                 -- "M.2 PCIE & NVME", "SATA 6G", "PCIe4 x4"
                size TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS motherboard_storage_device (
                mb_item_id INTEGER NOT NULL REFERENCES motherboard_items (id),
                storage_device_id INTEGER NOT NULL REFERENCES storage_devices (id),
                PRIMARY KEY (mb_item_id, storage_device_id)
            );
            CREATE INDEX IF NOT EXISTS idx_motherboard_storage_device_device ON motherboard_storage_device (storage_device_id);
        ''')
        # columns added after the tables were first created
        columns = [row['name'] for row in self.cursor.execute('PRAGMA table_info(memories)').fetchall()]
        for column in ['modules', 'module_gb', 'total_gb']:
            if column not in columns:
                self.cursor.execute(f'ALTER TABLE memories ADD COLUMN {column} INTEGER')

    # readers (the API, a sync reading a manufacturer's file) do not block the writer and the other way round;
    # the mode is stored in the file, so it is switched once
    def use_wal(self):
        try:
            self.conn.execute('PRAGMA journal_mode = WAL')
            # give the disk space back after a big transaction
            self.conn.execute('PRAGMA journal_size_limit = 67108864')
        except sqlite3.OperationalError as e:
            # the file is in use in the old mode; everything works in it too, only with waiting
            print('use_wal: not switched now:', e)

    # close connection
    def close(self):
        self.conn.close()

    # uninstall tables
    def uninstall(self):
        self.cursor.execute('DROP TABLE IF EXISTS motherboard_filters')
        self.cursor.execute('DROP TABLE IF EXISTS motherboard_items')
        self.cursor.execute('DROP TABLE IF EXISTS motherboard_overviews')
        self.cursor.execute('DROP TABLE IF EXISTS motherboard_techspecs')
        self.cursor.execute('DROP TABLE IF EXISTS motherboard_supports')
        for table in ENTITY_TABLES:
            self.cursor.execute(f'DROP TABLE IF EXISTS {table}')
        self.conn.commit()
    
    # clear all tables
    def clear(self):
        self.cursor.execute('DELETE FROM motherboard_filters')
        self.cursor.execute('DELETE FROM motherboard_items')
        self.cursor.execute('DELETE FROM motherboard_overviews')
        self.cursor.execute('DELETE FROM motherboard_techspecs')
        self.cursor.execute('DELETE FROM motherboard_supports')
        for table in ENTITY_TABLES:
            self.cursor.execute(f'DELETE FROM {table}')
        self.conn.commit()
