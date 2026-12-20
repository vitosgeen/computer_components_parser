# Bring the manufacturers' databases into the shared database.db and rebuild the part tables.
# python sync.py -m msi        one manufacturer
# python sync.py               every manufacturer that has a database file
import os
import sys

import args
import utils.db_sync
from databases.manufacturer_db import manufacturer_db_path
from models.manufacturer import Manufacturer

if __name__ == '__main__':
    manufacturer = args.get_arg()
    if manufacturer is None:
        manufacturers = [m for m in Manufacturer().list_manufacturers() if os.path.exists(manufacturer_db_path(m))]
    elif args.validate_manufacture(manufacturer):
        manufacturers = [manufacturer.upper()]
    else:
        sys.exit(f'Error: manufacture ({manufacturer}) is not valid')
    missing = [manufacturer_db_path(m) for m in manufacturers if not os.path.exists(manufacturer_db_path(m))]
    if missing or not manufacturers:
        sys.exit(f"Error: {', '.join(missing) or 'no manufacturer database'} not found, collect the data first: make run ARGS=...")
    utils.db_sync.sync_manufacturers(manufacturers)
