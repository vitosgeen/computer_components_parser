
import sys

import models.motherboard_overview
import parsers
import parsers.asrock
import parsers.asrock.motherboard_list
import parsers.asrock.motherboard_page
import parsers.asrock.motherboard_support
import parsers.asrock.motherboard_techspec
import parsers.asus
import parsers.asus.motherboard_filter
import parsers.asus.motherboard_list
import parsers.asus.motherboard_page
import parsers.asus.motherboard_support
import parsers.asus.motherboard_techspec
import parsers.biostar
import parsers.biostar.motherboard_list
import parsers.biostar.motherboard_page
import parsers.biostar.motherboard_support
import parsers.biostar.motherboard_techspec
import parsers.colorful
import parsers.colorful.motherboard_list
import parsers.colorful.motherboard_support
import parsers.colorful.motherboard_techspec
import parsers.evga
import parsers.evga.motherboard_list
import parsers.evga.motherboard_support
import parsers.galax
import parsers.galax.motherboard_list
import parsers.galax.motherboard_support
import parsers.galax.motherboard_techspec
import parsers.gigabyte
import parsers.gigabyte.motherboard_list
import parsers.gigabyte.motherboard_page
import parsers.gigabyte.motherboard_support
import parsers.gigabyte.motherboard_techspec
import parsers.msi
import parsers.msi.motherboard_list
import parsers.msi.motherboard_page
import parsers.msi.motherboard_support
import parsers.msi.motherboard_techspec
import repository
import repository.motherboard_filter_repository
import repository.motherboard_item_repository
import models.manufacturer
import utils.support_normalize
import utils.support_entities
from models.motherboard_techspec import MotherboardTechSpec
import utils.utils
import repository.motherboard_overview_repository
import repository.motherboard_support_repository
import repository.motherboard_techspec_repository


def start_parser(manufacture, db):
    # motherboard filter repository
    mbfr = repository.motherboard_filter_repository.MotherboardFilterRepository(db)
    # motherboard item repository 
    mbir = repository.motherboard_item_repository.MotherboardItemRepository(db)
    # motherboard overview repository
    mbor = repository.motherboard_overview_repository.MotherboardOverviewRepository(db)
    # motherboard techspec repository
    mbtr = repository.motherboard_techspec_repository.MotherboardTechSpecRepository(db)
    # motherboard support repository
    mbsr = repository.motherboard_support_repository.MotherboardSupportRepository(db)
    # start parser based on manufacture type with switch case
    if manufacture.lower() == models.manufacturer.Manufacturer().ASUS.lower():
        # # start asus parser for motherboards filter list
        motherboards_filter = parsers.asus.motherboard_filter.start_parser_moterboard_filter_list()
        add_motherboards_filters(motherboards_filter, mbfr)

        # start asus parser for motherboards list
        motherboards = parsers.asus.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        # start asus parser for motherboards overview pages 
        # only boards without a description or images are parsed; the tab links
        # (techspec, support) are built from the URL scheme for boards that have none
        motherboards_overviews = parsers.asus.motherboard_page.start_parser_motherboard_pages(mbir, mbor)
        add_motherboards_overviews(motherboards_overviews, mbor)
        add_missing_asus_overview_links(mbir, mbor)

        # start asus parser for motherboards techspec pages
        motherboards_techspecs = parsers.asus.motherboard_techspec.start_parser_motherboard_techspec(mbir, mbor)
        print(f"Found {len(motherboards_techspecs)} motherboard techspecs")
        add_motherboards_techspecs(motherboards_techspecs, mbtr)
        
        # start asus parser for motherboards support pages
        motherboards_support = parsers.asus.motherboard_support.start_parser_motherboard_support(mbir, mbor, mbtr, mbsr)
        add_motherboards_support(motherboards_support, mbsr)
        # rows collected by older code (Chrome tables, flat CPU strings) get the current keys
        utils.support_normalize.normalize_stored_supports(db, models.manufacturer.Manufacturer().ASUS)
        # retrive data from db for devices with type cpu memory storage and etc
        # cpu handler
        # motherboards = parsers.asus.motherboard_processor.start_parser_motherboard_processor(mbir, mbor, mbtr, mbsr)

    elif manufacture.lower() == models.manufacturer.Manufacturer().MSI.lower():
        motherboards = parsers.msi.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        # # start msi parser for motherboards overview pages
        motherboards_overviews = parsers.msi.motherboard_page.start_parser_motherboard_pages(mbir)   
        add_motherboards_overviews(motherboards_overviews, mbor)
        # start msi parser for motherboards techspec pages
        motherboards_techspecs = parsers.msi.motherboard_techspec.start_parser_motherboard_techspec(mbir, mbor)
        add_motherboards_techspecs(motherboards_techspecs, mbtr)
        # start msi parser for motherboards support pages
        motherboards_support = parsers.msi.motherboard_support.start_parser_motherboard_support(mbir, mbor, mbtr, mbsr)
        add_motherboards_support(motherboards_support, mbsr)

    elif manufacture.lower() == models.manufacturer.Manufacturer().GIGABYTE.lower():
        motherboards = parsers.gigabyte.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        # start GIGABYTE parser for motherboards overview pages
        motherboards_overviews = parsers.gigabyte.motherboard_page.start_parser_motherboard_pages(mbir)  
        add_motherboards_overviews(motherboards_overviews, mbor)
        # start GIGABYTE parser for motherboards techspec pages
        motherboards_techspecs = parsers.gigabyte.motherboard_techspec.start_parser_motherboard_techspec(mbir, mbor)
        add_motherboards_techspecs(motherboards_techspecs, mbtr)
        # start GIGABYTE parser for motherboards support pages
        motherboards_support = parsers.gigabyte.motherboard_support.start_parser_motherboard_support(mbir, mbor, mbtr, mbsr)
        add_motherboards_support(motherboards_support, mbsr)
    elif manufacture.lower() == models.manufacturer.Manufacturer().ASROCK.lower():
        # start asrock parser for motherboards list
        motherboards = parsers.asrock.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        # start asrock parser for motherboards overview pages
        motherboards_overviews = parsers.asrock.motherboard_page.start_parser_motherboard_pages(mbir)   
        add_motherboards_overviews(motherboards_overviews, mbor)
        # start asrock parser for motherboards techspec pages
        motherboards_techspecs = parsers.asrock.motherboard_techspec.start_parser_motherboard_techspec(mbir, mbor)
        add_motherboards_techspecs(motherboards_techspecs, mbtr)
        # start asrock parser for motherboards support pages
        motherboards_support = parsers.asrock.motherboard_support.start_parser_motherboard_support(mbir, mbor, mbtr, mbsr)
        add_motherboards_support(motherboards_support, mbsr)

    elif manufacture.lower() == models.manufacturer.Manufacturer().BIOSTAR.lower():
        motherboards = parsers.biostar.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        # start BIOSTAR parser for motherboards overview pages
        motherboards_overviews = parsers.biostar.motherboard_page.start_parser_motherboard_pages(mbir)  
        # start BIOSTAR parser for motherboards techspec pages
        add_motherboards_overviews(motherboards_overviews, mbor)
        motherboards_techspecs = parsers.biostar.motherboard_techspec.start_parser_motherboard_techspec(mbir, mbor)
        add_motherboards_techspecs(motherboards_techspecs, mbtr)
        # start BIOSTAR parser for motherboards support pages
        motherboards_support = parsers.biostar.motherboard_support.start_parser_motherboard_support(mbir, mbor, mbtr, mbsr)
        add_motherboards_support(motherboards_support, mbsr)
        
    elif manufacture.lower() == models.manufacturer.Manufacturer().COLORFUL.lower():
        motherboards = parsers.colorful.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        add_motherboards_techspecs(parsers.colorful.motherboard_techspec.start_parser_motherboard_techspec(mbir), mbtr)
        parsers.colorful.motherboard_support.start_parser_motherboard_support(mbir, mbsr)
    elif manufacture.lower() == models.manufacturer.Manufacturer().EVGA.lower():
        motherboards = parsers.evga.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        add_motherboards_techspecs(parsers.evga.motherboard_support.start_parser_motherboard_techspec(mbir), mbtr)
        # the lists of all boards are on one page
        parsers.evga.motherboard_support.start_parser_motherboard_support(mbir, mbsr)
    elif manufacture.lower() == models.manufacturer.Manufacturer().GALAX.lower():
        motherboards = parsers.galax.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
        add_motherboards_techspecs(parsers.galax.motherboard_techspec.start_parser_motherboard_techspec(mbir), mbtr)
        parsers.galax.motherboard_support.start_parser_motherboard_support(mbir, mbsr)
    else:
        print('Error: manufacture (' + manufacture + ') is not implemented')
        sys.exit(1)

    # derive sockets the techspec pages did not state
    normalize_stored_techspecs(db, manufacture.upper())
    normalize_stored_overviews(db, manufacture.upper())
    normalize_stored_sockets(db, manufacture.upper())
    fix_conflicting_sockets(db, mbtr, manufacture.upper())
    add_missing_sockets(mbir, mbtr, manufacture.upper())
    # cpus / memories / storage_devices and their links are built in the shared database, by the sync (utils/db_sync.py)


def add_motherboards_filters(motherboards_filters, mbfr):
    for motherboard_filter in motherboards_filters:
        # check if motherboard filter exists in db by name
        motherboard_filter_loaded = mbfr.getByValueAndType(motherboard_filter.value, motherboard_filter.type)
        if motherboard_filter_loaded is None:
            mbfr.add(motherboard_filter)
        else:
            print('add_motherboards_filters: ' + motherboard_filter.name + ' exists')

def add_motherboards(motherboards, mbir):
    for motherboard in motherboards:
        # check if motherboard exists in db by url
        motherboard_loaded = mbir.getByLink(motherboard.link)
        if motherboard_loaded is None:
            mbir.add(motherboard)
            continue

        # refresh a known motherboard when the site shows different data, otherwise only mark it as seen
        if motherboard_item_changed(motherboard_loaded, motherboard):
            motherboard.id = motherboard_loaded.id
            mbir.update(motherboard)
            print('add_motherboards: updated ' + str(motherboard.title))
        else:
            mbir.touch(motherboard_loaded.id)

def motherboard_item_changed(old, new):
    fields = ['orig_id', 'title', 'price', 'description', 'category']
    return any(normalize_value(getattr(old, f)) != normalize_value(getattr(new, f)) for f in fields)

# compare values the way SQLite stores them: 199, "199" and 199.0 are equal, None equals ""
def normalize_value(value):
    if value is None:
        return ''
    try:
        return str(float(value))
    except (TypeError, ValueError):
        return str(value)

def normalize_stored_techspecs(db, manufacture):
    """Trim stored techspec text; a row that becomes equal to another row of the same board and type is deleted."""
    rows = db.cursor.execute(
        'SELECT t.id, t.mb_item_id, t.type, t.text FROM motherboard_techspecs t JOIN motherboard_items i ON i.id = t.mb_item_id '
        "WHERE i.manufacturer = ? AND t.text != trim(t.text, ' ' || char(9) || char(10) || char(13) || char(160)) ORDER BY t.id", (manufacture,)).fetchall()
    updated = deleted = 0
    for row in rows:
        text = row['text'].strip()
        exists = db.cursor.execute('SELECT id FROM motherboard_techspecs WHERE mb_item_id = ? AND type = ? AND text = ? AND id != ?',
                                   (row['mb_item_id'], row['type'], text, row['id'])).fetchone()
        if exists:
            db.cursor.execute('DELETE FROM motherboard_techspecs WHERE id = ?', (row['id'],))
            deleted += 1
        else:
            db.cursor.execute('UPDATE motherboard_techspecs SET text = ? WHERE id = ?', (text, row['id']))
            updated += 1
    db.conn.commit()
    print(f"normalize_stored_techspecs: {manufacture}: {updated} rows trimmed, {deleted} duplicates removed")

def normalize_stored_sockets(db, manufacture):
    """One spelling per socket ("1700" -> "LGA1700", "AMD Socket AM4" -> "AM4"); rows that become equal are deleted."""
    rows = db.cursor.execute(
        'SELECT t.id, t.mb_item_id, t.text FROM motherboard_techspecs t JOIN motherboard_items i ON i.id = t.mb_item_id '
        'WHERE i.manufacturer = ? AND t.type = ? ORDER BY t.id', (manufacture, MotherboardTechSpec.TYPE_CPU_SOCKET)).fetchall()
    updated = deleted = 0
    for row in rows:
        text = utils.support_entities.socket_name(row['text'])
        if text is None or text == row['text']:
            continue
        exists = db.cursor.execute('SELECT id FROM motherboard_techspecs WHERE mb_item_id = ? AND type = ? AND text = ?',
                                   (row['mb_item_id'], MotherboardTechSpec.TYPE_CPU_SOCKET, text)).fetchone()
        if exists:
            db.cursor.execute('DELETE FROM motherboard_techspecs WHERE id = ?', (row['id'],))
            deleted += 1
        else:
            db.cursor.execute('UPDATE motherboard_techspecs SET text = ? WHERE id = ?', (text, row['id']))
            updated += 1
    db.conn.commit()
    print(f"normalize_stored_sockets: {manufacture}: {updated} sockets renamed, {deleted} duplicates removed")

def normalize_stored_overviews(db, manufacture):
    """Image URLs stored by older code without a protocol ("//host/a.png", "/websites/a.png") are made absolute,
    the relative ones against the board page they came from."""
    rows = db.cursor.execute(
        "SELECT o.id, o.mb_item_id, o.text, i.link FROM motherboard_overviews o JOIN motherboard_items i ON i.id = o.mb_item_id "
        "WHERE i.manufacturer = ? AND o.type = 'image' AND o.text NOT LIKE 'http://%' AND o.text NOT LIKE 'https://%' "
        "AND o.text != '' ORDER BY o.id", (manufacture,)).fetchall()
    updated = deleted = 0
    for row in rows:
        text = utils.utils.absolute_url(row['text'], row['link'])
        if text == row['text']:
            continue
        exists = db.cursor.execute("SELECT id FROM motherboard_overviews WHERE mb_item_id = ? AND type = 'image' AND text = ?",
                                   (row['mb_item_id'], text)).fetchone()
        if exists:
            db.cursor.execute('DELETE FROM motherboard_overviews WHERE id = ?', (row['id'],))
            deleted += 1
        else:
            db.cursor.execute('UPDATE motherboard_overviews SET text = ? WHERE id = ?', (text, row['id']))
            updated += 1
    db.conn.commit()
    print(f"normalize_stored_overviews: {manufacture}: {updated} image urls fixed, {deleted} duplicates removed")

def fix_conflicting_sockets(db, mbtr, manufacture):
    """A board with several cpu_socket rows keeps the one its CPU text names; rows left by an older detector are deleted."""
    boards = db.cursor.execute(
        "SELECT t.mb_item_id FROM motherboard_techspecs t JOIN motherboard_items i ON i.id = t.mb_item_id "
        "WHERE i.manufacturer = ? AND t.type = ? GROUP BY t.mb_item_id HAVING COUNT(DISTINCT t.text) > 1",
        (manufacture, MotherboardTechSpec.TYPE_CPU_SOCKET)).fetchall()
    fixed = 0
    for board in boards:
        mb_item_id = board['mb_item_id']
        sockets = {utils.support_entities.socket_name(utils.utils.search_known_socket(row.text or '')) for row in mbtr.getTechSpecsByMbItemIdType(mb_item_id, MotherboardTechSpec.TYPE_CPU)}
        sockets.discard(None)
        # only when the CPU text names exactly one socket; otherwise the rows are left for a person to check
        if len(sockets) != 1:
            print(f"fix_conflicting_sockets: board {mb_item_id}: CPU text names {sockets or 'no socket'}, left as is")
            continue
        socket = sockets.pop()
        stored = {row.text for row in mbtr.getTechSpecsByMbItemIdType(mb_item_id, MotherboardTechSpec.TYPE_CPU_SOCKET)}
        if socket not in stored:
            mbtr.add(MotherboardTechSpec(id=None, mb_item_id=mb_item_id, type=MotherboardTechSpec.TYPE_CPU_SOCKET, text=socket, updated_at=None))
        db.cursor.execute('DELETE FROM motherboard_techspecs WHERE mb_item_id = ? AND type = ? AND text IS NOT ?',
                          (mb_item_id, MotherboardTechSpec.TYPE_CPU_SOCKET, socket))
        db.conn.commit()
        fixed += 1
    print(f"fix_conflicting_sockets: {manufacture}: {fixed} of {len(boards)} boards fixed")

def add_missing_sockets(mbir, mbtr, manufacture):
    """Add a cpu_socket techspec row to boards that have none: from the CPU text, else from the chipset or the title."""
    added = 0
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(manufacture):
        if mbtr.getTechSpecsByMbItemIdType(motherboard_item.id, MotherboardTechSpec.TYPE_CPU_SOCKET):
            continue
        socket = None
        for row in mbtr.getTechSpecsByMbItemIdType(motherboard_item.id, MotherboardTechSpec.TYPE_CPU):
            socket = utils.support_entities.socket_name(utils.utils.search_known_socket(row.text or ''))
            if socket is not None:
                break
        if socket is None:
            for row in mbtr.getTechSpecsByMbItemIdType(motherboard_item.id, MotherboardTechSpec.TYPE_CHIPSET):
                socket = utils.utils.search_socket_by_chipset(row.text)
                if socket is not None:
                    break
        if socket is None:
            socket = utils.utils.search_socket_by_chipset(motherboard_item.title)
        if socket is None:
            continue
        mbtr.add(MotherboardTechSpec(id=None, mb_item_id=motherboard_item.id, type=MotherboardTechSpec.TYPE_CPU_SOCKET, text=socket, updated_at=None))
        added += 1
    print(f"add_missing_sockets: socket added for {added} {manufacture} motherboards")

def add_missing_asus_overview_links(mbir, mbor):
    added = 0
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(models.manufacturer.Manufacturer().ASUS):
        links = parsers.asus.motherboard_page.build_motherboard_overview_links(motherboard_item)
        # only fill link types the board does not have yet
        missing = [link for link in links if not mbor.getOverviewsByMbItemIdType(motherboard_item.id, link.type)]
        if missing:
            add_motherboards_overviews(missing, mbor)
            added += 1
    print(f"add_missing_asus_overview_links: links added for {added} motherboards")

def add_motherboards_overviews(motherboards_overviews, mbor):
    for motherboard_overview in motherboards_overviews:
        # check if motherboard overview exists in db by mb_item_id and type
        motherboard_overview_loaded = mbor.getOverviewsByMbItemIdTypeText(motherboard_overview.mb_item_id, motherboard_overview.type, motherboard_overview.text)
        if motherboard_overview_loaded is None:
            print('add_motherboards_overviews: ' + motherboard_overview.text)
            mbor.add(motherboard_overview)
        else:
            print('add_motherboards_overviews: ' + motherboard_overview.text + ' exists')

def add_motherboards_techspecs(motherboards_techspecs, mbtr):
    for motherboard_techspec in motherboards_techspecs:
        # " Build in Intel C236" and "Build in Intel C236" are the same row
        if isinstance(motherboard_techspec.text, str):
            motherboard_techspec.text = motherboard_techspec.text.strip()
        # check if motherboard techspec exists in db by mb_item_id and type
        motherboard_techspec_loaded = mbtr.getTechSpecsByMbItemIdTypeText(motherboard_techspec.mb_item_id, motherboard_techspec.type, motherboard_techspec.text)
        if motherboard_techspec_loaded is None:
            mbtr.add(motherboard_techspec)

def add_motherboards_support(motherboards_support, mbsr):
    mbsr.add_many_new(motherboards_support)

def get_motherboard_overviews_by_type(mbor, manufacture, type):
    return mbor.getAllByType(type, manufacture)

def motherboards_list_by_manufacture(mbir, manufacture):
    return mbir.getAllMotherboardsByManufacturer(manufacture)