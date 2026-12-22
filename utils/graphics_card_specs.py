# Reads the fields that matter for picking a graphics card from the rows of a manufacturer's spec page.
import re

NUMBER = r'(\d+(?:[.,]\d+)?)'
UNIT = r'(mm|millimet\w*|cm|centimet\w*|inch(?:es)?|in\b|["”])?'
SIZE = re.compile(r'\s*[x×*]\s*'.join([NUMBER + r'\s*' + UNIT] * 3) + r'\s*(mm|millimet|cm|centimet|inch)?', re.I)
UNITS = [('mm', 1), ('millimet', 1), ('cm', 10), ('centimet', 10), ('in', 25.4), ('"', 25.4), ('”', 25.4)]
# the connector of the cards without cables: the power comes from the motherboard (ASUS BTF)
BOARD_POWER = 'GC-HPWR'


def fields_from_specs(specs):
    """specs: [(row name, value)], the lines of a value are separated by a line break."""
    rows = {}
    for name, value in specs:
        rows.setdefault(name.strip().lower(), value)
    # the names of the rows: ASUS, MSI, Gigabyte
    row = lambda *names: next((rows[name] for name in names if name in rows), None)
    card_size, radiator_size = card_and_radiator(row('dimensions', 'card dimension (mm)', 'card size'))
    length, width, thickness = dimensions(card_size)
    memory_gb, memory_type = video_memory(
        row('video memory', 'memory') or f"{with_unit(row('memory size'), 'MB')} {row('memory type') or ''}")
    return {
        'gpu': gpu_name(row('graphic engine', 'graphics processing unit', 'graphics processing')),
        'memory_gb': memory_gb,
        'memory_type': memory_type,
        'bus': bus(row('bus standard', 'interface', 'card bus')),
        'length_mm': length,
        'width_mm': width,
        'thickness_mm': thickness,
        'radiator_mm': watercooler_mm(radiator_size) or watercooler_mm(rows.get('radiator')),
        'slots': slots(rows.get('slot')),
        'tdp_w': watts(row('power consumption', 'max power consumption')),
        'psu_w': watts(rows.get('recommended psu')),
        'power_connectors': power_connectors(rows.get('power connectors'), 'hidden-connector (btf)' in rows),
    }


def with_unit(text, unit):
    """Old MSI pages have bare numbers: "2048" (MB), "300" (W)."""
    text = (text or '').strip()
    return f'{text} {unit}' if re.fullmatch(r'\d{3,4}' if unit == 'MB' else r'\d{2,4}', text) else text


def gpu_name(text):
    """"NVIDIA® GeForce RTX™ 3060 TI" -> "GeForce RTX 3060 Ti"; the same chip is always spelled the same way."""
    if not text:
        return None
    text = re.sub(r'\(\d+ ?GB\)|\b\d+ ?GB\b|\bGDDR\d\w*', ' ', text)  # the memory is not a part of the name
    text = re.sub(r'[®™\ufe0f]|\((?:R|TM)\)', ' ', text.split('\n')[0], flags=re.I)
    text = re.sub(r'^\s*(?:NVIDIA|AMD)\b', ' ', text, flags=re.I)
    text = re.sub(r'\b(RTX|GTX|GT|RX)(?=\d)', r'\1 ', text, flags=re.I)
    text = re.sub(r'(?<=\d)(?=(?:Ti|XTX?|SUPER|GRE)\b)', ' ', text, flags=re.I)
    text = re.sub(r'\b(RTX|GTX|RX)(?:\s+\1)+\b', r'\1', text, flags=re.I)  # "GeForce RTX RTX 3060"
    words = {'geforce': 'GeForce', 'radeon': 'Radeon', 'ti': 'Ti', 'super': 'SUPER'}
    words.update({word.lower(): word for word in ['RTX', 'GTX', 'GT', 'RX', 'XT', 'XTX', 'GRE', 'PRO']})
    text = ' '.join(words.get(word.lower(), word) for word in text.split())
    if re.match(r'(?:RTX|GTX|GT) \d', text) and not re.search(r'\b(?:Ada|PRO)\b', text):
        text = 'GeForce ' + text
    elif re.match(r'RX \d', text):
        text = 'Radeon ' + text
    return text or None


def video_memory(text):
    match = re.search(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(GB?|MB)\b', text or '', re.I)
    kind = re.search(r'\b(?:GDDR\d+X?|DDR\d|HBM\d?E?)\b', text or '', re.I)
    size = None
    if match:
        size = float(match.group(1)) / (1024 if match.group(2).upper() == 'MB' else 1)
        size = int(size) if size == int(size) else size
    return size, kind.group(0).upper() if kind else None


def bus(text):
    # "PCI-E 3.0 x16", "PCI Express x16 4.0": the lanes are not the version
    text = re.sub(r'[x×]\s*\d+', ' ', text or '', flags=re.I)
    match = re.search(r'(?:PCI[ -]?Express|PCI-?E)\D{0,12}(\d(?:\.\d)?)', text, re.I)
    if not match:
        return None
    version = match.group(1)
    return 'PCIe ' + (version if '.' in version else version + '.0')


def card_and_radiator(text):
    """A liquid cooled card states two sizes, "Card: 293 x 133 x 52 mm" and "Radiator: 272 x 121 x 54 mm"."""
    lines = (text or '').split('\n')
    radiator = [line for line in lines if re.match(r'\s*(?:radiator|cooler)\b', line, re.I)]
    return '\n'.join(line for line in lines if line not in radiator), '\n'.join(radiator)


def dimensions(text):
    """(length, width, thickness) in millimetres. A size given in millimetres is preferred to one in centimetres
    or inches. The sides are sorted, because the pages do not keep one order."""
    text = re.sub(r'\([LWH]\)', ' ', text or '')  # "278(L)*115(W)*52(H)mm"
    # Gigabyte: "L=304 W=126 H=50 mm", "H=40 L=267 W=111, Dual Slot"
    named = dict(re.findall(r'\b([LWH])\s*=\s*(\d+(?:\.\d+)?)', text or ''))
    if len(named) == 3:
        text = f"{named['L']} x {named['W']} x {named['H']} mm"
    sizes = []
    for match in SIZE.finditer(text or ''):
        numbers = [float(match.group(group).replace(',', '.')) for group in (1, 3, 5)]
        # the unit is after the last number ("mm") or after each of them ('10.83 " x 5.31 " x 2.13 " Inch')
        unit = (match.group(7) or match.group(6) or match.group(2) or '').lower()
        scale = next((scale for name, scale in UNITS if unit.startswith(name)), 1) if unit or max(numbers) > 100 else None
        if scale:
            sizes.append((scale, numbers))
    # the same size in inches has the smaller numbers; otherwise the page has the two units the wrong way round
    inches = next((numbers for scale, numbers in sizes if scale == 25.4), None)
    centimetres = next((numbers for scale, numbers in sizes if scale == 10), None)
    if inches and centimetres and 2 < max(inches) / max(centimetres) < 3:
        sizes = [size for size in sizes if size[0] == 1] + [(10, inches), (25.4, centimetres)]
    # a graphics card is 10 to 60 cm long; a size outside is a typing error, another unit may be right
    for scale, numbers in sorted(sizes, key=lambda size: size[0]):
        sides = sorted((round(number * scale, 1) for number in numbers), reverse=True)
        if 100 <= sides[0] <= 600 and sides[2] > 5:
            return tuple(sides)
    return None, None, None


def watercooler_mm(text):
    # the nominal size, "240 mm"; ASUS states the real length of the same radiator, 272
    match = re.search(r'(\d{3})\s*mm', text or '', re.I)
    return dimensions(text)[0] or (float(match.group(1)) if match else None)


def slots(text):
    match = re.search(NUMBER, text or '')
    return float(match.group(1).replace(',', '.')) if match else None


def watts(text):
    """The largest of the stated powers: "115 W or 120 W" -> 120, "1,200W" -> 1200."""
    powers = [int(power.replace(',', '')) for power in re.findall(r'(?<![\d,.])(\d,\d{3}|\d{2,4})(?:\.\d+)?\s*W(?:atts?)?\b', with_unit(text, 'W'), re.I)]
    return max(powers, default=None)


def power_connectors(text, from_board=False):
    """"2 x 8-pin, 1 x 6-pin", "6-pin x 1 / 8-pin x 2", "8 Pin*2, 6 Pin*1" -> "2 x 8-pin + 1 x 6-pin";
    "No" -> "none"; an unknown spelling is left as it is. Alternatives are joined with "or".
    A card powered only by the motherboard has "GC-HPWR"; from_board: it has that connector by another row
    of the page, where some of these cards say "No" here."""
    text = re.sub(r'\b12\s*(?:\+|V-)\s*(?:4|2x6)\b', '16', re.sub(r'\([^)]*\)', ' ', text or ''), flags=re.I)
    options = []
    for option in re.split(r'\bor\b', text, flags=re.I):
        connectors = {}
        # the same line twice is one connector (ASUS), different lines are all needed
        for line in dict.fromkeys(option_connectors(line) for line in option.split('\n')):
            for pins, count in line:
                connectors[pins] = connectors.get(pins, 0) + count
        option = ' '.join(option.split())
        if connectors:
            option = ' + '.join(f'{count} x {pins}-pin' for pins, count in sorted(connectors.items(), reverse=True))
        elif re.search(r'gold finger|high-power connector', option, re.I):
            option = BOARD_POWER
        elif re.fullmatch(r'(?:no|none|n/?a|not? required|-)\.?', option, re.I):
            option = BOARD_POWER if from_board else 'none'
        if option and option not in options:
            options.append(option)
    return ' or '.join(options) or None


def option_connectors(line):
    return tuple((int(pins), int(before or after or 1)) for before, pins, after in re.findall(
        r'(?:(\d)\s*[x×*]\s*)?(\d{1,2})[ -]?pins?\b(?:\s*[x×*]\s*(\d)(?!\s*[x×*]))?', line, re.I))
