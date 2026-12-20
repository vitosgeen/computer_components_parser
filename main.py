import contextlib
import fcntl
import sys

from flask import Flask

import args
from databases import sqlite3
import databases.sqlite3
import parser
import databases
import databases.manufacturer_db
import repository
import repository.motherboard_item_repository
import models.manufacturer
import repository.motherboard_overview_repository
import repository.motherboard_support_repository
import repository.motherboard_techspec_repository
import api.routes.motherboard_routes
import api.services
import api.services.motherboard_service
import api.routes


def api_mode(db):
    pass

def cli_mode():
    # get manufature from args
    manufacture = args.get_arg()
    if manufacture is None:
        print('Error: manufacture (' + args.ARG_MANUFACTURE + ') is required')
        sys.exit(1)

    # validate manufacture
    is_valid = args.validate_manufacture(manufacture)
    if not is_valid:
        print('Error: manufacture (' + manufacture + ') is not valid')
        sys.exit(1)

    # every manufacturer is collected into its own file, so several can run at the same time
    with single_run(manufacture):
        db = databases.manufacturer_db.open_manufacturer_db(manufacture.upper())
        parser.start_parser(manufacture, db)
    print(f'Collected into {databases.manufacturer_db.manufacturer_db_path(manufacture)}. '
          f'To bring it into database.db: make sync ARGS={manufacture}')

@contextlib.contextmanager
def single_run(manufacture):
    # two runs of one manufacturer would do the same work and wait for each other
    with open(databases.manufacturer_db.manufacturer_db_path(manufacture) + '.lock', 'w') as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit(f'Error: {manufacture} is already being collected')
        yield

if __name__ == '__main__':
    if len(sys.argv) > 1:
        cli_mode()
    else:
        # init sqlite3
        db = databases.sqlite3.SQLite3()
        db.install()
        api_mode(db)

