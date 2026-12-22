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
    card_size, radiator_size = card_and_radiator(rows.get('dimensions'))
    length, width, thickness = dimensions(card_size)
    memory_gb, memory_type = video_memory(rows.get('video memory'))
    return {
        'gpu': gpu_name(rows.get('graphic engine')),
        'memory_gb': memory_gb,
        'memory_type': memory_type,
        'bus': bus(rows.get('bus standard')),
        'length_mm': length,
        'width_mm': width,
        'thickness_mm': thickness,
        'radiator_mm': dimensions(radiator_size)[0],
        'slots': slots(rows.get('slot')),
        'psu_w': watts(rows.get('recommended psu')),
        'power_connectors': power_connectors(rows.get('power connectors'), 'hidden-connector (btf)' in rows),
    }


def gpu_name(text):
    """"NVIDIA® GeForce RTX™ 3060 TI" -> "GeForce RTX 3060 Ti"; the same chip is always spelled the same way."""
    if not text:
        return None
    text = re.sub(r'[®™\ufe0f]|\((?:R|TM)\)', ' ', text.split('\n')[0], flags=re.I)
    text = re.sub(r'^\s*(?:NVIDIA|AMD)\b', ' ', text, flags=re.I)
    text = re.sub(r'\b(RTX|GTX|GT|RX)(?=\d)', r'\1 ', text, flags=re.I)
    text = re.sub(r'(?<=\d)(?=(?:Ti|XTX?|SUPER|GRE)\b)', ' ', text, flags=re.I)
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
    radiator = [line for line in lines if re.match(r'\s*radiator', line, re.I)]
    return '\n'.join(line for line in lines if line not in radiator), '\n'.join(radiator)


def dimensions(text):
    """(length, width, thickness) in millimetres. A size given in millimetres is preferred to one in centimetres
    or inches. The sides are sorted, because the pages do not keep one order."""
    sizes = []
    for match in SIZE.finditer(text or ''):
        numbers = [float(match.group(group).replace(',', '.')) for group in (1, 3, 5)]
        # the unit is after the last number ("mm") or after each of them ('10.83 " x 5.31 " x 2.13 " Inch')
        unit = (match.group(7) or match.group(6) or match.group(2) or '').lower()
        scale = next((scale for name, scale in UNITS if unit.startswith(name)), 1) if unit or max(numbers) > 100 else None
        if scale:
            sizes.append((scale, numbers))
    # a graphics card is 10 to 60 cm long; a size outside is a typing error, another unit may be right
    for scale, numbers in sorted(sizes, key=lambda size: size[0]):
        sides = sorted((round(number * scale, 1) for number in numbers), reverse=True)
        if 100 <= sides[0] <= 600 and sides[2] > 5:
            return tuple(sides)
    return None, None, None


def slots(text):
    match = re.search(NUMBER, text or '')
    return float(match.group(1).replace(',', '.')) if match else None


def watts(text):
    """The largest of the stated powers: "750W / 850W" -> 850, "1,200W" -> 1200."""
    powers = [int(power.replace(',', '')) for power in re.findall(r'(?<![\d,])(\d,\d{3}|\d{3,4})\s*W', text or '', re.I)]
    return max(powers, default=None)


def power_connectors(text, from_board=False):
    """"2 x 8-pin, 1 x 6-pin" -> "2 x 8-pin + 1 x 6-pin"; "No" -> "none"; an unknown spelling is left as it is.
    Alternatives are joined with "or". A card powered only by the motherboard has "GC-HPWR"; from_board: it has
    that connector by another row of the page, where some of these cards say "No" here."""
    options = []
    for option in re.split(r'\n|\bor\b|/(?!\s*a\b)', re.sub(r'\([^)]*\)', ' ', text or ''), flags=re.I):
        option = ' '.join(option.split())
        if not option:
            continue
        connectors = {}
        for count, pins in re.findall(r'(?:(\d)\s*[x×*]\s*)?(\d{1,2})[ -]?pin', option, re.I):
            connectors[int(pins)] = connectors.get(int(pins), 0) + int(count or 1)
        if connectors:
            option = ' + '.join(f'{count} x {pins}-pin' for pins, count in sorted(connectors.items(), reverse=True))
        elif re.search(r'gold finger|high-power connector', option, re.I):
            option = BOARD_POWER
        elif re.fullmatch(r'(?:no|none|n/?a|not? required|-)\.?', option, re.I):
            option = BOARD_POWER if from_board else 'none'
        if option not in options:
            options.append(option)
    return ' or '.join(options) or None
