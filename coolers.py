# Collect a manufacturer's coolers (ASUS, MSI, Gigabyte) into its own file, asus-coolers.db.
# python coolers.py -m asus              every cooler
# python coolers.py -m asus --limit 5    a trial: the first five
import argparse
import sys

import parsers.asus.cooler
import parsers.gigabyte.cooler
import parsers.msi.cooler
from databases.coolers_db import CoolersDB, coolers_db_path
from main import single_run
from models.manufacturer import Manufacturer
from utils.cooler_specs import fields_from_specs
from utils.collect_parts import collect_parts

PARSERS = {
    Manufacturer.ASUS: parsers.asus.cooler,
    Manufacturer.MSI: parsers.msi.cooler,
    Manufacturer.GIGABYTE: parsers.gigabyte.cooler,
}


def collect(manufacturer, limit=None):
    parser = PARSERS[manufacturer]
    db = CoolersDB(coolers_db_path(manufacturer))
    try:
        return collect_parts(manufacturer, 'coolers', parser.cooler_list(limit), parser.cooler_techspec,
                             fields_from_specs, db, stop_after=10, try_again=True)
    finally:
        db.close()


if __name__ == '__main__':
    arguments = argparse.ArgumentParser(description="Collect a manufacturer's coolers")
    arguments.add_argument('-m', dest='manufacturer', required=True, type=str.upper, choices=list(PARSERS))
    arguments.add_argument('--limit', type=int, help='the first so many, for a trial')
    options = arguments.parse_args()
    with single_run(options.manufacturer + '-coolers'):
        if collect(options.manufacturer, options.limit) == 0:
            sys.exit('Error: no coolers found, the list may have changed')
    print(f'Collected into {coolers_db_path(options.manufacturer)}')
