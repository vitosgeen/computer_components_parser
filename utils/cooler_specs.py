# Reads the fields that matter for picking a CPU cooler from the rows of a manufacturer's spec page.
import re

SOCKET = re.compile(r'(?<!\d)(?:4710|4677|4189|3647|2066|2011(?:-V?3)?|1954|1851|1700|1366|1200|115[0156X]|775)(?![\d.])'
                    r'|AM[1-5]\+?|FM[12]\+?|sTRX4|sTR5|TR4|sWRX\d|(?<![a-z])SP[3-6](?!\d)', re.I)
SOCKET_NAMES = {'2011-3': ['LGA2011-V3'], '115X': ['LGA1156', 'LGA1155', 'LGA1151', 'LGA1150']}
SOCKET_ROWS = ['compatibility', 'cpu socket', 'intel socket support', 'intel socket', 'amd socket support', 'amd socket']
RADIATORS = [480, 420, 360, 280, 240, 140, 120]
# "394 x 119 x 27mm", "152*121*94.5mm", "L139 x W107 x H163 mm"
SIDES = re.compile(r'\s*(?:mm)?\s*[x×*]\s*'.join([r'[LWDH]?(\d+(?:\.\d+)?)'] * 3), re.I)
FANS = re.compile(r'\bquantity\s*:\s*(\d)|(?<![\d.])(\d)\s*[x×]\s*(?:fan slot|1[24]0\s*mm)|fans?\s*[x×]\s*(\d)\b|[*x×]\s*(\d)\s*pcs', re.I)


def fields_from_specs(specs):
    """specs: [(row name, value)], the lines of a value are separated by a line break."""
    rows = {}
    for name, value in specs:
        rows.setdefault(' '.join(name.lower().split()), value)
    kind = cooler_type(rows)
    counts = fans(rows)
    fields = {
        'cooler_type': kind,
        'sockets': sockets('\n'.join(rows[name] for name in SOCKET_ROWS if name in rows)),
        'radiator_mm': None,
        'radiator_size_mm': None,
        'height_mm': height_mm(rows) if kind == 'air' else None,
        'fans': counts[0] if counts else None,
        'noise_db': noise_db(rows),
    }
    if kind == 'liquid':
        found = radiators(rows)
        number = 0
        if len({nominal for nominal, _ in found}) > 1:
            # ASUS has one page for "TUF GAMING LC 240 ARGB" and "LC 120 ARGB", with the values of both
            number = next((number for number, (nominal, _) in enumerate(found) if re.search(rf'\b{nominal}\b', rows.get('model', ''))), None)
            fields['fans'] = counts[number] if number is not None and len(counts) == len(found) else None
        if found and number is not None:
            nominal, size = found[number]
            fields['radiator_mm'] = nominal
            fields['radiator_size_mm'] = ' x '.join(f'{side:g}' for side in sorted(size, reverse=True)) if size else None
    return fields


def cooler_type(rows):
    names = '\n'.join(rows)
    if re.search(r'heat[ -]?(?:pipe|sink)', names):
        return 'air'
    return 'liquid' if re.search(r'\bpump|\bblock|^tube$', names, re.M) else None


def sockets(text):
    """"Intel 115x,1200\\nAMD TR4, AM5" -> "LGA1156, LGA1155, LGA1151, LGA1150, LGA1200, TR4, AM5"."""
    found = []
    for match in SOCKET.finditer(text):
        name = match.group(0).upper()
        found += SOCKET_NAMES.get(name) or [f'LGA{name}' if name[0].isdigit() else name]
    return ', '.join(dict.fromkeys(found)) or None


def sides(text):
    match = SIDES.search(text or '')
    return [float(side) for side in match.groups()] if match else None


def radiators(rows):
    """[(360, [394.0, 120.0, 27.0])], usually one. The rest in these rows, the pump or the same in inches, is no radiator."""
    # the names of the rows: MSI, ASUS and MSI, Gigabyte
    text = next((rows[name] for name in ('radiator dimensions (wxdxh)', 'radiator', 'radiator & block') if name in rows), '')
    sizes = [[float(side) for side in match.groups()] for match in SIDES.finditer(text)]
    found = [(radiator_mm(size), size) for size in sizes if radiator_mm(size)]
    stated = re.fullmatch(r'\s*(\d{3})\s*mm\s*', rows.get('radiator size', '')) or re.search(r'^\s*size\s*:\s*(\d{3})\s*mm\s*$', text, re.I | re.M)
    if stated and int(stated.group(1)) in RADIATORS:
        return [(int(stated.group(1)), found[0][1] if found else None)]
    return found


def radiator_mm(size):
    """The tanks at the ends make a radiator 25-45 mm longer than its fans: 394 mm -> 360. The width does not help,
    ASUS has a 360 mm radiator that is 140 mm wide."""
    return next((nominal for nominal in RADIATORS if 25 <= max(size) - nominal <= 60), None)


def height_mm(rows):
    size = sides(rows.get('dimensions (lxwxh)'))
    if size:
        return size[2]
    # MSI does not say which side is the height; the largest one is it for a tower, and is never too small
    size = sides(rows.get('radiator dimensions'))
    return max(size) if size else None


def fans(rows):
    """The number of fans, in a list: a page for two models has two numbers."""
    if 'number of fans' in rows:
        return [int(number) for number in re.findall(r'\d+', rows['number of fans'])[:1]]
    text = '\n'.join(rows.get(name, '') for name in ('fan', 'fan dimensions'))
    return [int(match.group(match.lastindex)) for match in FANS.finditer(text)]


def noise_db(rows):
    text = rows.get('fan noise level') or rows.get('noise level')
    if text is None:
        match = re.search(r'\bnoise[^:\n]*:\s*([^\n,]*)', rows.get('fan') or '', re.I)
        text = match.group(1) if match else ''
    return max((float(number) for number in re.findall(r'(?<![\d.])\d+(?:\.\d+)?(?![\d.])(?!\s*(?:rpm|%|mm))', re.sub(r'(\d) \.(\d)', r'\1.\2', text), re.I)), default=None)
