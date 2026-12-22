# Collect a manufacturer's power supplies (ASUS, MSI, Gigabyte) into its own file, asus-power-supplies.db.
# python power_supplies.py -m asus              every power supply
# python power_supplies.py -m asus --limit 5    a trial: the first five
import argparse
import sys

import parsers.asus.power_supply
import parsers.gigabyte.power_supply
import parsers.msi.power_supply
from databases.power_supplies_db import PowerSuppliesDB, power_supplies_db_path
from main import single_run
from models.manufacturer import Manufacturer
from utils.collect_parts import collect_parts
from utils.power_supply_specs import fields_from_specs

PARSERS = {
    Manufacturer.ASUS: parsers.asus.power_supply,
    Manufacturer.MSI: parsers.msi.power_supply,
    Manufacturer.GIGABYTE: parsers.gigabyte.power_supply,
}


def collect(manufacturer, limit=None):
    parser = PARSERS[manufacturer]
    db = PowerSuppliesDB(power_supplies_db_path(manufacturer))
    try:
        return collect_parts(manufacturer, 'power supplies', parser.power_supply_list(limit), parser.power_supply_techspec,
                             fields_from_specs, db, stop_after=10, try_again=True)
    finally:
        db.close()


if __name__ == '__main__':
    arguments = argparse.ArgumentParser(description="Collect a manufacturer's power supplies")
    arguments.add_argument('-m', dest='manufacturer', required=True, type=str.upper, choices=list(PARSERS))
    arguments.add_argument('--limit', type=int, help='the first so many, for a trial')
    options = arguments.parse_args()
    with single_run(options.manufacturer + '-power-supplies'):
        if collect(options.manufacturer, options.limit) == 0:
            sys.exit('Error: no power supplies found, the list may have changed')
    print(f'Collected into {power_supplies_db_path(options.manufacturer)}')
