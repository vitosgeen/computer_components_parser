# asrock.com answers plain requests: the board page has the specs inside, the support lists are separate answers
# (JSON for CPU and storage, a small page per CPU family for memory). No Chrome needed.
# Boards of the gaming series have their page on pg.asrock.com, which is behind the Imperva bot check. The check is
# never worked around: after the first such answer the host is left alone until the next run. The main site
# still has the support lists and the photo of those boards, but not their specs.
import hashlib
import json
import os
import random
import re
from urllib.parse import quote, unquote, urljoin, urlparse

from bs4 import BeautifulSoup

import utils.download

site_url = "https://www.asrock.com"
MAX_FAILURES = 10  # this many requests in a row without an answer: the site does not want us now

# seconds; many requests in a short time bring the bot check to the main site too
PAUSE = (5, 10)        # before every request
LONG_PAUSE = (60, 120)  # instead of it before every LONG_PAUSE_EVERY-th one
LONG_PAUSE_EVERY = 40

_requests = 0
_blocked_hosts = set()
_failures = {}
_missing = set()  # addresses the site answered 404 to in this run


def encode_url(url):
    """ "/mb/AMD/B650E PG+/index.asp": spaces and other special characters of a board name; already encoded names stay."""
    parts = urlparse(url)
    return parts._replace(path=quote(unquote(parts.path), safe="/()+")).geturl()


def list_url(category, model):
    return f"{site_url}/mb/productGet.asp?cat={category}&Model={quote(model, safe='')}"


def is_bot_check(content):
    """The Imperva page that comes instead of the real one."""
    return "_Incapsula_Resource" in content and len(content) < 5000 or "Additional security check is required" in content


def get(url, is_valid):
    """Text of the answer; None (and nothing kept in the cache) when it is not what is_valid expects.
    A host that shows the bot check or refuses many requests in a row gets no more requests in this run."""
    host = urlparse(url).netloc
    if os.path.exists(f"./downloads/{hashlib.md5(url.encode()).hexdigest()}"):
        content = utils.download.download_file(url)
        if content is not None and is_valid(content):
            return content
        utils.download.delete_cached_file(url)  # unreadable or kept by older code: ask again
    if host in _blocked_hosts:
        return None
    content = utils.download.download_file(url, sleep_time=next_pause(), headers={"User-Agent": utils.download.BROWSER_USER_AGENT})
    if content is not None and is_valid(content):
        _failures[host] = 0
        return content
    utils.download.delete_cached_file(url)
    if content is not None:
        print("Error: asrock unexpected answer, not kept:", url, " ".join(content[:200].split()))
        if is_bot_check(content):
            stop_host(host, "shows the bot check (CAPTCHA)")
        return None
    if utils.download.last_status == 404:
        _failures[host] = 0
        _missing.add(url)
        return None
    _failures[host] = _failures.get(host, 0) + 1
    if _failures[host] >= MAX_FAILURES:
        stop_host(host, f"did not answer {MAX_FAILURES} requests in a row")
    return None


def next_pause():
    """Cached pages are read without it."""
    global _requests
    _requests += 1
    if _requests % LONG_PAUSE_EVERY:
        return random.uniform(*PAUSE)
    pause = random.uniform(*LONG_PAUSE)
    print(f"asrock: {_requests} requests, a break of {pause:.0f} seconds")
    return pause


def stop_host(host, reason):
    _blocked_hosts.add(host)
    print(f"STOP: {host} {reason}; no more requests to it in this run, what is collected stays. Try again later.")


def is_missing(url):
    return url in _missing


def is_blocked(url):
    return urlparse(url).netloc in _blocked_hosts


def get_json(url, is_valid):
    """The parsed answer, None when it is not the expected JSON."""
    def valid(content):
        try:
            return is_valid(parse_json(content))
        except ValueError:
            return False
    content = get(url, valid)
    return parse_json(content) if content is not None else None


def parse_json(content):
    # written by hand on the site: raw line breaks in the remarks, a comma after the last value
    return json.loads(re.sub(r",(\s*[\]}])", r"\1", content.lstrip("\ufeff")), strict=False)


def get_board_page(link):
    """(address, parsed page) of the page with the specs; (address, None) when it can not be read.
    Some board addresses only forward: to "Specification.asp" or to pg.asrock.com."""
    url = encode_url(link)
    for _ in range(3):
        content = get(url, lambda text: 'class="SpecForm"' in text or forward_url(text, url) is not None)
        if content is None:
            return url, None
        if 'class="SpecForm"' in content:
            return url, BeautifulSoup(content, "html.parser")
        url = forward_url(content, url)
    return url, None


def forward_url(content, url):
    """Where the specs are when the page of the board has none: a forwarding script, or a promotional page with
    the link "Specification.asp#Specification" in its menu."""
    found = re.search(r"^\s*<script>location\.href\s*=\s*'(https://(?:www|pg)\.asrock\.com/[^'#]+)'", content)
    if found:
        target = encode_url(found.group(1))
    else:
        target = urljoin(url, "Specification.asp") if re.search(r"""['"]Specification\.asp#""", content) else None
    return None if target == url else target
