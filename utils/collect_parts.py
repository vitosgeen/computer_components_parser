# The run that collects one kind of parts (graphics cards, power supplies) of a manufacturer.
import sys


def collect_parts(manufacturer, what, parts, techspec, fields_from_specs, db, stop_after=None, try_again=False):
    """parts: the list of the manufacturer's site; techspec: function(link) -> rows of the part's spec page, empty
    when it was not loaded; stop_after: this many such pages in a row stop the run, the site may be refusing
    requests; try_again: ask once more, at the end, for the pages that were not loaded."""
    def save(part):
        specs = techspec(part['link'])
        if specs:
            part.update({field: value for field, value in fields_from_specs(specs).items() if value is not None})
        db.save(part, specs)  # part by part, a stopped run keeps what it has
        return bool(specs)

    without_specs = []
    failed_in_a_row = 0
    for number, part in enumerate(parts, 1):
        print(f"{number}/{len(parts)} {part['name']}")
        if save(part):
            failed_in_a_row = 0
            continue
        without_specs.append(part)
        failed_in_a_row += 1
        if failed_in_a_row == stop_after:
            sys.exit(f'Error: {failed_in_a_row} pages in a row were not loaded, the site may be refusing requests. '
                     'Run again later, the loaded pages are kept')
    if try_again and without_specs:
        print(f'{len(without_specs)} pages were not loaded, asking once more')
        still_without = []
        failed_in_a_row = 0
        for number, part in enumerate(without_specs):
            if failed_in_a_row == stop_after:
                still_without += without_specs[number:]  # the site is refusing requests, leave it alone
                break
            if save(part):
                failed_in_a_row = 0
            else:
                still_without.append(part)
                failed_in_a_row += 1
        without_specs = still_without
    print(f"{manufacturer}: {len(parts)} {what}, {len(without_specs)} without a spec page")
    for part in without_specs:
        print('  no spec page:', part['link'])
    return len(parts)
