# Reads the fields that matter for picking a power supply from the rows of a manufacturer's spec page.
import re

from utils.graphics_card_specs import dimensions, watts

EFFICIENCIES = ['Titanium', 'Platinum', 'Gold', 'Silver', 'Bronze', 'Standard', 'White']
# rows with the connectors, one per line: ASUS, Gigabyte, some pages of MSI
CONNECTOR_ROWS = ['cable connectors', 'connectors', 'connector']
# the other pages of MSI have a row for each kind: "PCI-E 5.1 (16 pin)" = "1 (600W)"
CONNECTOR_ROW = re.compile(r'(?:pci-?e|eps|atx|sata|peripheral|fdd)\b.*\(.*pin\)', re.I)


def fields_from_specs(specs):
    """specs: [(row name, value)], the lines of a value are separated by a line break."""
    rows = {}
    for name, value in specs:
        rows.setdefault(name.strip().lower(), value)
    # the names of the rows: ASUS, MSI, Gigabyte
    row = lambda *names: next((rows[name] for name in names if name in rows), None)
    size = row('dimensions', 'dimensions (dxwxh)')
    lines = (row(*CONNECTOR_ROWS) or '').split('\n')
    lines += [f'{value.split()[0]} x {name} {value}' for name, value in specs
              if CONNECTOR_ROW.match(name) and re.match(r'\d+\b', value)]
    return {
        'watts': watts(row('total output', 'power watt', 'output capacity')),
        'form_factor': form_factor(row('intel form factor', 'form factor', 'type'), size),
        'atx_version': atx_version(row('atx standard', 'type')) or atx_version(row('intel form factor', 'form factor')),
        'efficiency': efficiency(row('80 plus efficiency', 'efficiency rating', '80 plus')),
        'modular': modular(rows.get('modular')),
        'length_mm': length_mm(size),
        **connectors(lines),
    }


def sides(text):
    # Gigabyte: "D160 x W150 x H86mm"
    return dimensions(re.sub(r'\b[DLWH]\s*=?\s*(?=\d)|\([DLWH]\)', '', text or ''))


def is_about(side, size):
    return side is not None and abs(side - size) <= 1  # 5.91 inches are 150.1 mm


def form_factor(text, size):
    match = re.search(r'\bSFX(?:-L)?\b|\bATX', text or '', re.I)
    if match:
        return match.group(0).upper()
    # not stated: only ATX power supplies are 150 mm wide and 86 mm high
    all_sides = sides(size)
    return 'ATX' if any(is_about(side, 150) for side in all_sides) and is_about(all_sides[2], 86) else None


def length_mm(size):
    """The makers do not keep one order of the sides. The height is the smallest one, the width is fixed by the
    form factor: 150 mm (ATX) or 125 mm (SFX); the side that is left goes into the case."""
    length, width, height = sides(size)
    if length is None:
        return None
    for standard_width in (150, 125):
        for side, other in [(length, width), (width, length)]:
            if is_about(side, standard_width):
                return other
    return length


def atx_version(text):
    # "ATX 3.1", "Intel Form Factor ATX 12V v3.0 (compatible with ATX 3.1)"
    match = re.search(r'\b(?:v|ver\.?|ATX(?:\s*12V)?)\s*(\d\.\d+)', text or '', re.I)
    return match.group(1) if match else None


def efficiency(text):
    return next((name for name in EFFICIENCIES if re.search(rf'\b{name}\b', text or '', re.I)), None)


def modular(text):
    if not text:
        return None
    for value, pattern in [('semi', r'\bsemi'), ('full', r'\bfull|\byes\b'), ('no', r'\b(?:no|non|none|not)\b')]:
        if re.search(pattern, text, re.I):
            return value
    return None


def connectors(lines):
    """How many connectors of each kind the lines state: "PCI-E 16-pin x 1 (12V-2x6)", "PCIE 8/6-pin*4",
    "PCI-e 6+2 Pin x 6 : 650mm+150mm*2, 750mm*2", "SATA x 3 + 4 Pin Peripheral x 1 : 500mm", "PCI-e 6+2 Pin x 4, SATA x 6",
    "2 x PCIe 5 (12+4 pin) / 600W"."""
    counts = {'pcie_16pin': 0, 'pcie_8pin': 0, 'cpu_connectors': 0, 'sata': 0, 'molex': 0}
    powers = []
    unknown = set()
    found = False
    for line in lines:
        line = line.split(':')[0]  # the lengths of the cables are after it
        for part in re.split(r'(?<=\d)\s*[+&,]\s*(?=(?:4[ -]?pin\s+)?[a-z]{3})(?![^(]*\))', line, flags=re.I):
            kind = connector_kind(part)
            text = re.sub(r'\([^)]*\)|12V-?2x6', ' ', part, flags=re.I)  # the "x6" is not a count
            count = re.match(r'\s*(\d+)\s*[x×*]\s', text) or re.search(r'[x×*]\s*(\d+)', text)
            if kind is None:
                continue
            found = True
            if count is None:
                unknown.add(kind)  # "SATA : 500mm+120mm+120mm*1": there are some, but not said how many
                continue
            counts[kind] += int(count.group(1))
            if kind == 'pcie_16pin' and watts(part):
                powers.append(watts(part))
    if not found:
        return {**dict.fromkeys(counts), 'pcie_16pin_w': None}
    return {**{kind: None if kind in unknown else count for kind, count in counts.items()},
            'pcie_16pin_w': max(powers, default=None)}


def connector_kind(text):
    if re.search(r'\bpci-?e|12V-?2x6|12VHPWR', text, re.I):
        if re.search(r'\bto\b', text, re.I):
            return None  # an adapter cable, "PCI-e 16 Pin to PCI-e 8 Pin x 2"
        return 'pcie_16pin' if re.search(r'\b16[ -]?pin|12\+4|12V-?2x6|12VHPWR', text, re.I) else 'pcie_8pin'
    if re.search(r'\b(?:cpu|eps(?:12v)?)\b', text, re.I):
        return 'cpu_connectors'
    if re.search(r'\bsata\b', text, re.I):
        return 'sata'
    # "Periplheral" is on several ASUS pages
    return 'molex' if re.search(r'\bperip|\bmolex\b', text, re.I) else None
