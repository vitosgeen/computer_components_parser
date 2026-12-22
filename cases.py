# Collect a manufacturer's cases (ASUS, MSI, Gigabyte) into its own file, asus-cases.db.
# python cases.py -m asus              every case
# python cases.py -m asus --limit 5    a trial: the first five
import argparse
import sys

import parsers.asus.case
import parsers.gigabyte.case
import parsers.msi.case
from databases.cases_db import CasesDB, cases_db_path
from main import single_run
from models.manufacturer import Manufacturer
from utils.case_specs import fields_from_specs
from utils.collect_parts import collect_parts

PARSERS = {
    Manufacturer.ASUS: parsers.asus.case,
    Manufacturer.MSI: parsers.msi.case,
    Manufacturer.GIGABYTE: parsers.gigabyte.case,
}


def collect(manufacturer, limit=None):
    parser = PARSERS[manufacturer]
    db = CasesDB(cases_db_path(manufacturer))
    try:
        return collect_parts(manufacturer, 'cases', parser.case_list(limit), parser.case_techspec,
                             fields_from_specs, db, stop_after=10, try_again=True)
    finally:
        db.close()


if __name__ == '__main__':
    arguments = argparse.ArgumentParser(description="Collect a manufacturer's cases")
    arguments.add_argument('-m', dest='manufacturer', required=True, type=str.upper, choices=list(PARSERS))
    arguments.add_argument('--limit', type=int, help='the first so many, for a trial')
    options = arguments.parse_args()
    with single_run(options.manufacturer + '-cases'):
        if collect(options.manufacturer, options.limit) == 0:
            sys.exit('Error: no cases found, the list may have changed')
    print(f'Collected into {cases_db_path(options.manufacturer)}')
