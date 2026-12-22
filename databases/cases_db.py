from databases.parts_db import PartsDB


def cases_db_path(manufacturer):
    return f'{manufacturer.lower()}-cases.db'


class CasesDB(PartsDB):
    TABLE = 'cases'
    SPECS_TABLE = 'case_specs'
    SPECS_KEY = 'case_id'
    FIELDS = ['orig_id', 'name', 'model', 'case_type', 'motherboards', 'max_gpu_mm', 'max_cooler_mm', 'max_psu_mm',
              'psu_form_factor', 'radiators', 'max_radiator_mm', 'expansion_slots', 'bays_35', 'size_mm', 'image']
    COLUMNS = '''
                orig_id TEXT,                   -- id on the manufacturer's site
                name TEXT,
                model TEXT,                     -- "MAG-FORGE-120A-AIRFLOW"
                case_type TEXT,                 -- "Mid Tower"
                motherboards TEXT,              -- "ATX, Micro-ATX, Mini-ITX", the largest first
                -- the longest part that surely fits; NULL: not stated, or no limit (a test bench)
                max_gpu_mm REAL,
                max_cooler_mm REAL,             -- height of the CPU cooler
                max_psu_mm REAL,
                psu_form_factor TEXT,           -- "ATX", "ATX, SFX"
                radiators TEXT,                 -- the largest at each place, "front 360, top 280, rear 120"; "none"
                max_radiator_mm INTEGER,        -- 0: none fits, NULL: not stated
                expansion_slots INTEGER,        -- without the additional ones for a vertical card
                bays_35 INTEGER,                -- 3.5" drives
                size_mm TEXT,                   -- "591 x 565 x 250", the longest side first
                image TEXT,'''
