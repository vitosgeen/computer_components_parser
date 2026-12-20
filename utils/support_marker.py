# "The support step of this board is done" markers, kept in ./cache, so `make clear-cache-all` makes
# the next run collect everything again. The key is manufacturer + link: every manufacturer has its own
# database file, so the same motherboard id means different boards in different files.
import hashlib
import json

import utils.cache

PREFIX = "support_done_"
PREFIX_API_CHECKED = "support_types_checked_"
# markers written when all manufacturers shared one database: the key is the id in database.db
LEGACY_PREFIX = "support_motherboard_item_"
LEGACY_PREFIX_API_CHECKED = "support_api_checked_motherboard_item_"


def board_key(motherboard_item):
    return f"{motherboard_item.manufacturer.lower()}_{hashlib.md5(motherboard_item.link.encode()).hexdigest()}"


def is_done(motherboard_item, db):
    marker = read_marker(PREFIX + board_key(motherboard_item))
    if not isinstance(marker, dict):
        return False
    # a marker that counted rows is worth nothing when this database has none (the file was created anew)
    return not marker.get("rows") or count_rows(db, motherboard_item.id) > 0


def mark_done(motherboard_item, db):
    """Call it after the board's rows are stored: the marker keeps how many there are."""
    rows = count_rows(db, motherboard_item.id)
    utils.cache.set_json_cache(PREFIX + board_key(motherboard_item), {"link": motherboard_item.link, "rows": rows})


def checked_types(motherboard_item):
    return read_marker(PREFIX_API_CHECKED + board_key(motherboard_item)) or []


def set_checked_types(motherboard_item, types):
    utils.cache.set_json_cache(PREFIX_API_CHECKED + board_key(motherboard_item), types)


def carry_over_legacy(motherboard_item, db, empty_is_done):
    """Markers of a board copied from database.db with its id. empty_is_done: the manufacturer's parser
    marks a board that has no lists too (the others try such a board again on every run)."""
    if read_marker(PREFIX + board_key(motherboard_item)) is None \
            and utils.cache.check_size_cache(LEGACY_PREFIX + str(motherboard_item.id)) > 0:
        if empty_is_done or count_rows(db, motherboard_item.id):
            mark_done(motherboard_item, db)
    if read_marker(PREFIX_API_CHECKED + board_key(motherboard_item)) is None:
        types = read_marker(LEGACY_PREFIX_API_CHECKED + str(motherboard_item.id))
        if types:
            set_checked_types(motherboard_item, types)


def count_rows(db, mb_item_id):
    return db.conn.execute('SELECT COUNT(*) FROM motherboard_supports WHERE mb_item_id = ?', (mb_item_id,)).fetchone()[0]


def read_marker(key):
    try:
        return utils.cache.get_json_cache(key)
    except json.JSONDecodeError:  # the run was stopped while writing it
        return None
