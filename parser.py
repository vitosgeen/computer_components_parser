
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
import parsers.evga
import parsers.evga.motherboard_list
import parsers.galax
import parsers.galax.motherboard_list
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
        # motherboards_filter = parsers.asus.motherboard_filter.start_parser_moterboard_filter_list()
        # add_motherboards_filters(motherboards_filter, mbfr)
        # # start asus parser for motherboards list
        # motherboards = parsers.asus.motherboard_list.start_parser_moterboard_list()
        # add_motherboards(motherboards, mbir)
        # # start asus parser for motherboards overview pages 
        # motherboards_overviews = parsers.asus.motherboard_page.start_parser_motherboard_pages(mbir)
        # add_motherboards_overviews(motherboards_overviews, mbor)
        # # start asus parser for motherboards techspec pages 
        # motherboards_techspecs = parsers.asus.motherboard_techspec.start_parser_motherboard_techspec(mbir, mbor)
        # print(f"Found {len(motherboards_techspecs)} motherboard techspecs")
        # add_motherboards_techspecs(motherboards_techspecs, mbtr)
        # start asus parser for motherboards support pages
        motherboards_support = parsers.asus.motherboard_support.start_parser_motherboard_support(mbir, mbor, mbtr, mbsr)
        add_motherboards_support(motherboards_support, mbsr)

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
    elif manufacture.lower() == models.manufacturer.Manufacturer().EVGA.lower():
        motherboards = parsers.evga.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)
    elif manufacture.lower() == models.manufacturer.Manufacturer().GALAX.lower():
        motherboards = parsers.galax.motherboard_list.start_parser_moterboard_list()
        add_motherboards(motherboards, mbir)

    else:
        print('Error: manufacture (' + manufacture + ') is not implemented')
        sys.exit(1)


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
        # check if motherboard techspec exists in db by mb_item_id and type
        motherboard_techspec_loaded = mbtr.getTechSpecsByMbItemIdTypeText(motherboard_techspec.mb_item_id, motherboard_techspec.type, motherboard_techspec.text)
        if motherboard_techspec_loaded is None:
            mbtr.add(motherboard_techspec)

def add_motherboards_support(motherboards_support, mbsr):
    for motherboard_support in motherboards_support:
        # check if motherboard support exists in db by mb_item_id and type
        motherboard_support_loaded = mbsr.getSupportsByMbItemIdTypeData(motherboard_support.mb_item_id, motherboard_support.type, motherboard_support.data)
        if motherboard_support_loaded is None:
            mbsr.add(motherboard_support)

def get_motherboard_overviews_by_type(mbor, manufacture, type):
    return mbor.getAllByType(type, manufacture)

def motherboards_list_by_manufacture(mbir, manufacture):
    return mbir.getAllMotherboardsByManufacturer(manufacture)