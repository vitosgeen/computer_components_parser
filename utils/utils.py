import re
from urllib.parse import urlparse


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
        if len(parts) == 2:
            p1 = parts[0].strip()
            p2 = parts[1].strip()
            full_part = p1 + p2
            # Check if the full part exists in the text
            if full_part in text_lower:
                return full_part.upper()
            # Check if both parts exist in the text
            if p1 in text_lower and p2 in text_lower:
                return full_part.upper()
            # Check if the first part "Socket" exists in the text
            if "socket" in text_lower and p2 in text_lower:
                return full_part.upper()
        else:
            if socket.lower() in text_lower:
                return socket.upper()
    return None
