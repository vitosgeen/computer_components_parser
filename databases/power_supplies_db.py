from databases.parts_db import PartsDB


def power_supplies_db_path(manufacturer):
    return f'{manufacturer.lower()}-power-supplies.db'


class PowerSuppliesDB(PartsDB):
    TABLE = 'power_supplies'
    SPECS_TABLE = 'power_supply_specs'
    SPECS_KEY = 'power_supply_id'
    FIELDS = ['orig_id', 'name', 'model', 'watts', 'form_factor', 'atx_version', 'efficiency', 'modular', 'length_mm',
              'pcie_16pin', 'pcie_16pin_w', 'pcie_8pin', 'cpu_connectors', 'sata', 'molex', 'image']
    COLUMNS = '''
                orig_id TEXT,                   -- id on the manufacturer's site
                name TEXT,
                model TEXT,                     -- "TUF-GAMING-850G-EVO"
                watts INTEGER,
                form_factor TEXT,               -- "ATX", "SFX", "SFX-L"
                atx_version TEXT,               -- "3.1"; NULL: not stated
                efficiency TEXT,                -- 80 PLUS: "Standard", "Bronze" ... "Titanium"; NULL: not stated
                modular TEXT,                   -- "full", "semi", "no"; NULL: not stated
                length_mm REAL,                 -- the side that goes into the case, without the cables
                -- connectors for the parts; 0: the page lists the connectors and has none of these, NULL: no list
                pcie_16pin INTEGER,             -- 12VHPWR / 12V-2x6
                pcie_16pin_w INTEGER,           -- the most one of them gives, where it is stated
                pcie_8pin INTEGER,              -- 6+2-pin
                cpu_connectors INTEGER,         -- 4+4-pin and 8-pin
                sata INTEGER,
                molex INTEGER,                  -- 4-pin peripheral
                image TEXT,'''
