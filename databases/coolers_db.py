from databases.parts_db import PartsDB


def coolers_db_path(manufacturer):
    return f'{manufacturer.lower()}-coolers.db'


class CoolersDB(PartsDB):
    TABLE = 'coolers'
    SPECS_TABLE = 'cooler_specs'
    SPECS_KEY = 'cooler_id'
    FIELDS = ['orig_id', 'name', 'model', 'cooler_type', 'sockets', 'radiator_mm', 'radiator_size_mm', 'height_mm', 'fans', 'noise_db', 'image']
    COLUMNS = '''
                orig_id TEXT,                   -- id on the manufacturer's site
                name TEXT,
                model TEXT,                     -- "MAG-CORELIQUID-E360"
                cooler_type TEXT,               -- "liquid", "air"
                -- "LGA1851, LGA1700, AM5, AM4", named as in the table cpus. Some old ASUS pages name the AMD ones only:
                -- without any socket of a maker it is not known whether its processors fit
                sockets TEXT,
                radiator_mm INTEGER,            -- 360: the size a case is chosen by; NULL for an air cooler
                radiator_size_mm TEXT,          -- "397 x 120 x 27", the longest side first
                height_mm REAL,                 -- of an air cooler, for the limit of the case
                fans INTEGER,                   -- on the radiator or the heat sink
                noise_db REAL,                  -- of the fans, the loudest stated
                image TEXT,'''
