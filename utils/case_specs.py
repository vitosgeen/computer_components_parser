# Reads the fields that matter for picking a case from the rows of a manufacturer's spec page.
import re

# largest first; the board is known by the first pattern that fits
BOARD_SIZES = [('XL-ATX', r'XL[ -]?ATX'), ('E-ATX', r'(?:Extended|E)[ -]?ATX'), ('Micro-ATX', r'(?:Micro|M|u|µ)[ -]?ATX'), ('ATX', r'ATX'),
               ('Mini-ITX', r'(?:(?:Mini|M)[ -]?)?ITX'), ('SSI CEB', r'SSI[ -]CEB'), ('SSI EEB', r'SSI[ -]EEB'),
               ('Mini-DTX', r'Mini[ -]?DTX'), ('DTX', r'DTX')]
BOARD = re.compile('|'.join(rf'(?P<b{number}>(?<![a-z-]){pattern}(?![a-z]))' for number, (_, pattern) in enumerate(BOARD_SIZES)), re.I)
RADIATORS = {80, 92, 120, 140, 160, 180, 200, 240, 280, 320, 360, 400, 420, 480, 560}
PLACES = ['front', 'top', 'side', 'bottom', 'rear']
INCH = r'\s*[”“"″\']*\s*'


def fields_from_specs(specs):
    """specs: [(row name, value)], the lines of a value are separated by a line break."""
    rows = {}
    for name, value in specs:
        rows.setdefault(' '.join(name.lower().split()), value)
    # the names of the rows: ASUS, MSI, Gigabyte
    row = lambda *names: next((rows[name] for name in names if name in rows), None)
    # Gigabyte has the three limits in one row: "CPU Height : 198mm\nGPU Length : 490mm\nPSU Length : 200mm"
    limits = {}
    for line in (row('maximum compatibility') or '').split('\n'):
        name, _, value = line.partition(':')
        limits[' '.join(name.lower().split())] = value
    form = row('case form factor')
    psu = row('power supply support', 'power supply type')
    max_psu = row('maximum psu length') or limits.get('psu length')
    sizes = radiators(rows)
    return {
        'case_type': case_type(form),
        # old Gigabyte cases have the boards in the row of the case's form
        'motherboards': motherboards(row('motherboard support', 'motherboard form factor support', 'm/b type') or form),
        'max_gpu_mm': limit_mm(row('maximum gpu length') or limits.get('gpu length') or limits.get('vga length')),
        'max_cooler_mm': limit_mm(row('maximum cpu cooler height') or limits.get('cpu height')),
        # MSI has it in the other row on some pages: "ATX, 160 mm or up to 200 mm (without 3.5\" HDD tray)"
        'max_psu_mm': limit_mm(max_psu or psu),
        'psu_form_factor': psu_form_factor(psu or max_psu),
        'radiators': None if sizes is None else ', '.join(f'{place} {sizes[place]}' for place in PLACES if place in sizes) or 'none',
        'max_radiator_mm': None if sizes is None else max(sizes.values(), default=0),
        'expansion_slots': expansion_slots(rows.get('expansion slots')),
        'bays_35': bays_35(rows),
        'size_mm': size_mm(row('dimensions', 'dimensions (dxwxh)', 'dimensions w/o feet/protrusions/screws (dxwxh)')),
    }


def case_type(text):
    # "Mid-Tower", "Mid-Size", "Micro- ATX Tower"
    match = re.search(r'\b(full|mid|mini|micro|super)[ -]*(?:(?:ATX[ -]*)?tower|size)\b', text or '', re.I)
    if match:
        return match.group(1).title() + ' Tower'
    return 'Test Bench' if re.search(r'\btest bench', text or '', re.I) else None


def motherboards(text):
    """"mini-ITX/m-ATX/ATX" -> "ATX, Micro-ATX, Mini-ITX"; sizes of the boards and the lists of boards with the
    connectors on the back ("Back-connect: ATX / Micro-ATX") do not matter."""
    found = {BOARD_SIZES[int(match.lastgroup[1:])][0] for match in BOARD.finditer(text or '')}
    return ', '.join(name for name in ['XL-ATX', 'E-ATX', 'SSI EEB', 'SSI CEB', 'ATX', 'Micro-ATX', 'DTX', 'Mini-DTX', 'Mini-ITX'] if name in found) or None


def limit_mm(text):
    """The longest part that surely fits. "140-180 mm" -> 180; of several limits, "400 mm (360 mm with a front
    radiator)", the smallest one. A number below half of the largest is something else: "30 mm radiator"."""
    text = re.sub(r'\d+(?:\.\d+)?\s*(?:mm)?\s*[-–~]\s*(?=\d)', '', text or '')
    limits = [float(number) for number in re.findall(r'(\d+(?:\.\d+)?)\s*mm', text, re.I)]
    return min((limit for limit in limits if limit >= max(limits) / 2), default=None)


def psu_form_factor(text):
    # MSI once states "Micro-ATX", it is the usual ATX
    found = [name for name, pattern in [('ATX', r'ATX'), ('SFX', r'SFX')] if re.search(pattern, text or '', re.I)]
    return ', '.join(found) or None


def radiators(rows):
    """{place: the largest radiator}; None when the page has no word about radiators."""
    lines = []
    for name, value in rows.items():
        match = re.fullmatch(r'radiator support \((\w+)\)', name)  # ASUS has a row for each place
        if match:
            lines.append(f"{match.group(1)}: {value}".replace('\n', ' '))
        elif name in ('radiator size support', 'radiator support'):
            lines += value.split('\n')
    if not lines:
        return None
    sizes = {}
    place = None
    for line in lines:
        match = re.match(rf'\s*({"|".join(PLACES)})\b', line, re.I)
        if match:
            place = match.group(1).lower()
        elif not re.match(r'\s*\d[^:]*$', line):
            place = None  # another place, "PSU shroud: ...", or a note
        numbers = {int(number) for number in re.findall(r'(?<![\d.])\d{2,3}(?![\d.])', re.sub(r'\([^)]*\)', ' ', line))} & RADIATORS
        if place and numbers:
            sizes[place] = max(numbers | {sizes.get(place, 0)})
    return sizes


def expansion_slots(text):
    """Without the additional ones for a vertical card: "2 (additional vertical)\\n8", "8 + 2 (Requires PCI-E Riser Cable)"."""
    counts = [int(re.search(r'\d+', part).group(0)) for part in re.split(r'\n|\+|\bor\b', text or '')
              if re.match(r'\W*(?:[a-z]+\s*:\s*)?\d', part, re.I) and not re.match(r'\s*\*', part) and not re.search(r'vertical|riser', part, re.I)]
    return max(counts, default=None)


def bays_35(rows):
    """How many 3.5" drives fit, without those that take the place of something else, as fans."""
    for name in ('drive bays', 'drive mount support'):  # ASUS, MSI: '2 x 2.5"/3.5" Combo Bay\n1 x 2.5" Bay'
        if name in rows:
            text = re.sub(r'\([^)]*\)', ' ', rows[name])
            counts = re.findall(rf'(\d+)\s*[x×]\s*(?:2\.5{INCH}(?:/|or){INCH})?3\.5', text, re.I) \
                or re.findall(rf'3\.5{INCH}[x×*]\s*(\d+)', text, re.I)
            # 3.5" is there in a way that was not understood: not known, instead of none
            return None if not counts and '3.5' in rows[name] else sum(int(count) for count in counts)
    for name, value in rows.items():  # Gigabyte: '3.5" Drive Support' = '2 + 3 (Replace from bottom fans)'
        if name.startswith('3.5'):
            # an old case, '3.5" x 1 + 4 (internal)': the first number is for the bays that open to the front
            match = re.match(rf'3\.5{INCH}[x×*]\s*\d+\s*\+\s*(\d+)|3\.5{INCH}[x×*]\s*(\d+)|(\d+)(?![.\d])', value.strip(), re.I)
            return int(next(group for group in match.groups() if group)) if match else None
    return None


def size_mm(text):
    """The three sides, the longest first: the makers do not keep one order and often do not name it."""
    text = re.sub(r'\([^)]*\)|(?<![a-z])[HWDL]\s*=?\s*(?=\d)', ' ', text or '', flags=re.I)
    for match in re.finditer(r'\s*(?:[x×*]|\s)\s*'.join([r'(\d+(?:\.\d+)?)\s*(?:mm|cm|centim\w*)?'] * 3), text, re.I):
        sides = sorted((float(side) for side in match.groups()), reverse=True)
        if sides[0] < 100 and re.search(r'c', match.group(0), re.I):
            sides = [side * 10 for side in sides]
        if sides[0] >= 100:  # otherwise inches
            return ' x '.join(f'{side:g}' for side in sides)
    return None
