# Read the fields of the collected graphics cards, power supplies, cases and coolers again from their stored spec pages,
# after utils/*_specs.py was changed. Nothing is loaded from the sites.
import os

import utils.case_specs
import utils.cooler_specs
import utils.graphics_card_specs
import utils.power_supply_specs
from databases.cases_db import CasesDB, cases_db_path
from databases.coolers_db import CoolersDB, coolers_db_path
from databases.graphics_cards_db import GraphicsCardsDB, graphics_cards_db_path
from databases.power_supplies_db import PowerSuppliesDB, power_supplies_db_path
from models.manufacturer import Manufacturer

KINDS = [
    (GraphicsCardsDB, graphics_cards_db_path, utils.graphics_card_specs.fields_from_specs),
    (PowerSuppliesDB, power_supplies_db_path, utils.power_supply_specs.fields_from_specs),
    (CasesDB, cases_db_path, utils.case_specs.fields_from_specs),
    (CoolersDB, coolers_db_path, utils.cooler_specs.fields_from_specs),
]

if __name__ == '__main__':
    for open_db, db_path, fields_from_specs in KINDS:
        for manufacturer in [Manufacturer.ASUS, Manufacturer.MSI, Manufacturer.GIGABYTE]:
            path = db_path(manufacturer)
            if not os.path.exists(path):
                continue
            db = open_db(path)
            changes = db.recompute(fields_from_specs)
            db.close()
            print(f'{path}: {len(changes)} values changed')
            for name, field, old, new in changes:
                print(f'  {name}: {field} {old} -> {new}')
