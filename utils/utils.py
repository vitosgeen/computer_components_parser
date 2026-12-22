import html
import re
from urllib.parse import urlparse, urljoin


def get_domain(url):
    get_domain = urlparse(url).netloc
    return get_domain

def get_origin(url):
    get_origin = urlparse(url).scheme + "://" + urlparse(url).netloc
    return get_origin
    
def get_url_without_last_slash(url):
    if url[-1] == "/":
        return url[:-1]
    return url

# remove last part of url after slash and return url
def get_url_without_last_part(url):
    return url.rsplit('/', 1)[0]

def get_url_without_first_part(url):
    return url.split('/', 1)[1]

def get_url_without_first_and_last_part(url):
    return get_url_without_last_part(get_url_without_first_part(url))

def get_last_part_from_url(url):
    return url.rsplit('/', 1)[1]

def get_part_before_last_from_url(url):
    url_without_last_part = get_url_without_last_part(url)
    return get_last_part_from_url(url_without_last_part)

def normalize_machine_name(name):
    # remove all non-alphanumeric characters and replace spaces with underscores
    normalized_name = ''.join(e if e.isalnum() else '_' for e in name)
    normalized_name = normalized_name.replace(' ', '_')
    return normalized_name.lower()

def remove_brackets(text):
    # remove all brackets and their content
    import re
    return re.sub(r'\[.*?\]|\(.*?\)|\{.*?\}', '', text).strip()

def extract_socket(text: str) -> str | None:
    # regex pattern to match CPU sockets
    SOCKET_PATTERN = re.compile(
        r"(LGA\d+|AM\d+|sTR\d+|TRX\d+|TR\d+|sWRX\d+|SP\d+|Socket\s*[A-Za-z0-9+]+|Intel CPU onboard)",
        re.IGNORECASE
    )
    match = SOCKET_PATTERN.search(text)
    if match:
        # remove spaces from match and word "Socket"
        return match.group(0).replace(" ", "").replace("Socket", "")
    return None

def search_known_socket(text: str) -> str | None:
    KNOWN_SOCKETS_INTEL = [
        'LGA 4677',
        'LGA 4189',
        'LGA 3647',
        'LGA 2066',
        'LGA 2011-v3',
        'LGA 2011',
        'LGA 1851',
        'LGA 1700',
        'LGA 1200',
        'LGA 1151',
        'LGA 1150',
        'LGA 1155',
        'LGA 1156',
        'LGA 1366',
        'LGA 775',
    ]
    KNOWN_SOCKETS_AMD = [
        'AM 3+',
        'FM 2+',
        'sWRX 8',
        'sTRX 4',
        'sTR 5',
        'TRX 4',
        'TR 4',
        'AM5',
        'AM4',
        'AM1',
        'FM2',
        'FM1',
    ]
    text_lower = text.lower()
    for socket in KNOWN_SOCKETS_INTEL + KNOWN_SOCKETS_AMD:
        parts = socket.lower().split(' ')
        # match the socket as a whole token: "LGA 1700", "LGA1700", "sWRX8", "AM5", but not the "8" in "8000 Series"
        pattern = r'\s*-?\s*'.join(re.escape(part) for part in parts)
        if parts[0] == 'lga':
            # scraped text is often glued: "Socket 11519th Gen", "LGA1851RL-ILM", "Socket 1151for";
            # after the number allow letters or an ordinal ("9th"), but not another plain number
            end = r'(?:(?![0-9])|(?=[0-9]+(?:th|st|nd|rd)))'
            if re.search(r'(?<![a-z0-9])' + pattern + end, text_lower):
                return ''.join(parts).upper()
            # Intel texts sometimes say "Socket 1700" without "LGA"
            if re.search(r'socket\D{0,20}(?<![0-9])' + re.escape(parts[1]) + end, text_lower):
                return ''.join(parts).upper()
        # AMD: the token may be glued to the next word ("AM5for"), but not followed by a digit ("TRX40")
        elif re.search(r'(?<![a-z0-9])' + pattern + r'(?![0-9])', text_lower):
            return ''.join(parts).upper()
    return None

# desktop chipset -> CPU socket, for boards whose CPU text does not name the socket
CHIPSET_SOCKETS = {
    'LGA1851': ['Z890', 'B860', 'H810', 'W880', 'Q870'],
    'LGA1700': ['Z790', 'B760', 'H770', 'Q670', 'Z690', 'B660', 'H670', 'H610', 'W680', 'R680E', 'Q670E', 'H610E'],
    'LGA1200': ['Z590', 'B560', 'H570', 'H510', 'Q570', 'W580', 'Z490', 'B460', 'H470', 'H410', 'Q470', 'W480'],
    'LGA1151': ['Z390', 'B365', 'B360', 'H370', 'H310', 'Z370', 'Q370', 'C246', 'Z270', 'B250', 'H270', 'Q270', 'Z170', 'B150', 'H170', 'H110', 'Q170', 'C236'],
    'LGA1150': ['Z97', 'H97', 'Z87', 'H87', 'B85', 'H81', 'Q87', 'C226'],
    'LGA2066': ['X299', 'C422'],
    'LGA2011-V3': ['X99', 'C612'],
    'LGA4677': ['W790', 'C741'],
    'LGA3647': ['C621'],
    'AM5': ['X870E', 'X870', 'B850', 'B840', 'X670E', 'X670', 'B650E', 'B650', 'A620'],
    'AM4': ['X570', 'B550', 'A520', 'X470', 'B450', 'X370', 'B350', 'A320', 'A300'],
    'STR5': ['TRX50', 'WRX90'],
    'SWRX8': ['WRX80'],
    'STRX4': ['TRX40'],
    'TR4': ['X399'],
}

def search_socket_by_chipset(text: str) -> str | None:
    text_lower = (text or '').lower()
    for socket, chipsets in CHIPSET_SOCKETS.items():
        for chipset in chipsets:
            # whole chipset token; letters may follow ("B850M", "B650E-F"), digits may not ("Z8900")
            if re.search(r'(?<![a-z0-9])' + chipset.lower() + r'(?![0-9])', text_lower):
                return socket
    return None

def clean_html_text(text):
    """Plain text from an HTML fragment: tags removed, entities decoded (&reg; -> ®, &nbsp; -> space), whitespace collapsed."""
    if text is None:
        return text
    # block tags separate words, inline tags (<sup>, <span>, <b>) do not
    text = re.sub(r'<\s*/?\s*(br|p|div|li|ul|ol|h[1-6]|tr|td|th)\b[^>]*>', ' ', str(text), flags=re.I)
    text = re.sub(r'<[^>]*>', '', text)
    text = html.unescape(text)
    return re.sub(r'\s+', ' ', text).strip()

CORE_WORDS = {'single': 1, 'dual': 2, 'triple': 3, 'quad': 4, 'hexa': 6, 'six': 6, 'octa': 8, 'eight': 8}

def parse_cpu_string(cpu):
    """Split an ASUS CPU support string into fields. Handles the old and new layouts, e.g.
    "Celeron G5900 (3.4GHz, 58W, L3:2M, 2C rev.G-1)", "Ryzen 9 9950X (4.3GHz, 170W, 64MB, 16, )",
    "Athlon II X2 (ADX240OCK23GQ),2.8GHz,1MB,rev.C2,65W,SocketAM3"."""
    cpu = (cpu or '').strip()
    row = {}
    # the name ends at whichever comes first: "(" or ","
    cut = min([i for i in (cpu.find('('), cpu.find(',')) if i >= 0] or [len(cpu)])
    name = cpu[:cut].strip()
    details = cpu[cut:]
    tokens = [t.strip() for t in re.split(r'[(),/]', details) if t.strip()]

    tokens_left = []
    for token in tokens:
        low = token.lower()
        m = re.fullmatch(r'(\d+(?:\.\d+)?)\s*g(?:hz)?', low)
        if m and 'Frequency' not in row:
            row['Frequency'] = m.group(1) + 'GHz'
            continue
        m = re.fullmatch(r'(\d+(?:\.\d+)?(?:\s*[-~]\s*\d+(?:\.\d+)?)?)\s*w', low)
        if m and 'Wattage' not in row:
            row['Wattage'] = m.group(1).replace(' ', '').replace('~', '-') + 'W'
            continue
        m = re.fullmatch(r'(l[23])\s*:\s*(\d+(?:\.\d+)?)\s*(m|mb|k|kb)?', low)
        if m:
            unit = 'KB' if (m.group(3) or '').startswith('k') else 'MB'
            row[m.group(1).upper()] = m.group(2) + unit
            continue
        m = re.fullmatch(r'(\d+(?:\.\d+)?)\s*(mb?|kb?)(x\d+)?', low)
        if m and 'L3' not in row and 'L2' not in row:
            unit = 'KB' if m.group(2).startswith('k') else 'MB'
            row['L3'] = m.group(1) + unit + (m.group(3) or '')
            continue
        # "6C", "6C rev.U0", "16C ,B0"
        m = re.fullmatch(r'(\d+)\s*c(?:\s+(.*))?', low)
        if m and 'Core' not in row:
            row['Core'] = m.group(1)
            if m.group(2):
                tokens_left.append(token[len(token) - len(m.group(2)):])
            continue
        m = re.fullmatch(r'(single|dual|triple|quad|hexa|six|octa|eight)[- ]core', low)
        if m and 'Core' not in row:
            row['Core'] = str(CORE_WORDS[m.group(1)])
            continue
        tokens_left.append(token)

    for token in tokens_left:
        low = token.lower()
        m = re.fullmatch(r'rev\s*(?:0\s*[.:]|[.:])?\s*([a-z0-9-]+)', low)
        if m:
            row['Stepping'] = token[len(token) - len(m.group(1)):].upper()
            continue
        if re.fullmatch(r'socket\s*\S+', low):
            row['Socket'] = re.sub(r'(?i)^socket\s*', '', token)
            continue
        if re.fullmatch(r'(am[1-5]\+?|fm[12]\+?|lga\s*\d+)', low):
            row['Socket'] = token.upper().replace(' ', '')
            continue
        if low == 'ht':
            row['Hyper-Threading'] = 'Yes'
            continue
        # new layout: the bare number after the cache is the core count, a short code is the stepping
        if re.fullmatch(r'\d{1,3}', low) and 'Core' not in row and 1 <= int(low) <= 256:
            row['Core'] = token
            continue
        if re.fullmatch(r'[a-z]-?\d(-\d)?', low) and not re.fullmatch(r'[vxi]\d', low) and 'Stepping' not in row:
            row['Stepping'] = token.upper()
            continue
        row.setdefault('_other', []).append(token)

    words = name.split()
    result = {'CPU No.': name, 'Processor': ' '.join(words[:-1]) if len(words) > 1 else name}
    result.update({k: v for k, v in row.items() if k != '_other'})
    if row.get('_other'):
        # OPN codes, code names, graphics: kept, not lost
        result['Details'] = ', '.join(row['_other'])
    return result


def absolute_url(src, page_url):
    """An image or link URL as stored: absolute, with a protocol.
    "//host/a.png" -> "https://host/a.png"; "/websites/a.png" and "img/a.png" are resolved against the page they came from."""
    if not src:
        return src
    src = src.strip()
    if src.startswith("//"):
        return "https:" + src
    if re.match(r"^[a-z][a-z0-9+.-]*:", src, re.I):
        return src
    return urljoin(page_url or "", src)


def text_lines(element):
    """The text with its line breaks: a <br>, a paragraph or a list item starts a line, <sup> and <span> do not."""
    for br in element.find_all('br'):
        br.replace_with('\n')
    for block in element.find_all(['p', 'div', 'li']):
        block.insert_before('\n')
        block.append('\n')
    lines = (' '.join(line.replace('\u200b', '').split()) for line in element.get_text().split('\n'))
    return '\n'.join(line for line in lines if line)
