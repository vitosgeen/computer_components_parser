import atexit

import hashlib
from lxml import html
import json
import os
import random
import re
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import time

import urllib3

def download_file_by_selenium(url):

    # get hash of url
    hash = hashlib.md5(url.encode()).hexdigest()

    # check if file exists
    if os.path.exists(f'./downloads/{hash}'):
        return read_file(f'./downloads/{hash}')

    # create dir
    create_dir()

    # download file
    try:
        options = Options()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--disable-features=VizDisplayCompositor")
        options.add_argument("--disable-features=NetworkService")
        options.add_argument("--disable-features=NetworkServiceInProcess")
        options.add_argument("--disable-features=IsolateOrigins")

        # set user agent
        options.add_argument(f'user-agent={get_random_user_agent()}')
        options.binary_location = "/usr/bin/google-chrome"

        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        driver.get(url)
        time.sleep(5)
        content = driver.page_source
        driver.quit()

    except Exception as e:
        print(e)
        return None
    
    # save file
    try:
        with open(f'./downloads/{hash}', 'w') as file:
            file.write(content)
    except Exception as e:
        print(e)
        return None
    
    return read_file(f'./downloads/{hash}')


def download_file_by_selenium_unvisible(url, is_valid=None):
    # is_valid: optional function(content) -> bool; an invalid page (block, captcha, error) is not cached.
    # A server's error answer (is_error_page) is never cached, with or without is_valid.
    page_is_valid = lambda content: not is_error_page(content) and (is_valid is None or is_valid(content))

    # get hash of url
    hash = hashlib.md5(url.encode()).hexdigest()
    sleep_delay = random.randint(3,7)
    print('url:', url)
    print('hash file:', hash)
    # check if file exists; drop a cached page that fails validation (cached by an older version)
    if os.path.exists(f'./downloads/{hash}'):
        cached = read_file(f'./downloads/{hash}')
        if cached is not None and page_is_valid(cached):
            return cached
        print(f'download_file_by_selenium_unvisible: cached page is invalid, downloading again: {url}')
        os.remove(f'./downloads/{hash}')

    # create dir
    create_dir()

    # download file
    try:
        chrome_options = webdriver.ChromeOptions()
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--disable-extensions")
        chrome_options.add_argument("--disable-software-rasterizer")
        chrome_options.add_argument("--disable-features=VizDisplayCompositor")
        chrome_options.add_argument("--disable-features=NetworkService")
        chrome_options.add_argument("--disable-features=NetworkServiceInProcess")
        chrome_options.add_argument("--disable-features=IsolateOrigins")
        chrome_options.add_argument("accept=text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")
        chrome_options.add_argument("accept-language=en-US,en;q=0.5")
        chrome_options.add_argument("accept-encoding=gzip, deflate, br, zstd")
        chrome_options.add_argument("connection=keep-alive")
        # chrome_options.add_argument("cookie=_gcl_au=1.1.1988704317.1737913622; _ga_CG23NQ5S7K=GS1.1.1738508275.14.1.1738508944.0.0.0; _ga=GA1.1.1305428397.1737913622; _fbp=fb.1.1737913623246.569777362721416273; _ga_VY0CL36YRE=GS1.1.1738513112.9.1.1738513524.0.0.0; _tt_enable_cookie=1; _ttp=cgiDu68b_vPLostWriAXZplmjWK.tt.1; AcceptCookies=Yes; nlbi_2784046=b7x+E9C07GUnBimdHmvmiAAAAAA1rmtT1EkswMo7bNfxzqUL; incap_ses_878_2784046=K8ljCDxoBBty7PKSd0gvDOGan2cAAAAArnxDx++PHG2f/tlzyf3PcA==; ASPSESSIONIDAGBARCQT=NGKOGNPAMLCCDGEMHCLPENDK; nlbi_2836327=Mkr3MaDC4i6R5NC8rGmgIAAAAACYN4G+ETvvdrIsX/V2QCoy; incap_ses_878_2836327=tJSYcv+Wz2vl6vKSd0gvDOCan2cAAAAAY1Gj0/MECU0ksBTJyLpp6Q==; ASPSESSIONIDAGBCQBQT=FEAIFJMBPBHFDACPMCBMHMFC; ASPSESSIONIDCECDTBQS=ABCNDFJCJFLLJJIKGHDFLFCE; ASPSESSIONIDCGBCSBQT=EILACBGDIMBKACANBPHNGGMA; visid_incap_2836327=ymP+RQ+9SAOGeldxZecquFqJn2cAAAAAQkIPAAAAAADVA1xb/iqLnERUAq8hzNpo")
        chrome_options.add_argument("upgrade-insecure-requests=1")
        chrome_options.add_argument("sec-fetch-dest=document")
        chrome_options.add_argument("sec-fetch-mode=navigate")
        chrome_options.add_argument("sec-fetch-site=cross-site")
        chrome_options.add_argument("priority=u=0, i")
        chrome_options.add_argument("pragma=no-cache")
        chrome_options.add_argument("cache-control=no-cache")

        # add option current user data dir
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')

        # set user agent
        chrome_options.add_argument(f'user-agent={get_random_user_agent()}')
        # add download directory
        prefs = {
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        chrome_options.add_experimental_option("prefs", prefs)
        chrome_options.binary_location = "/usr/bin/google-chrome"

        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
        driver.get(url)
        time.sleep(sleep_delay)
        content = driver.page_source
        response_code = driver.execute_script("return document.readyState")
        if response_code != "complete":
            print("response_code: ", response_code)
            driver.quit()
            return None
        driver.quit()

    except Exception as e:
        print(e)
        return None

    if not page_is_valid(content):
        print(f'download_file_by_selenium_unvisible: unexpected page, not cached: {url}')
        return None

    # save file
    try:
        with open(f'./downloads/{hash}', 'w') as file:
            file.write(content)
    except Exception as e:
        print(e)
        return None
    
    return read_file(f'./downloads/{hash}')

last_status = None  # HTTP status of the last request of download_file, None when there was no answer

def download_file(url, type='get', data_post=None, headers=None, sleep_time=0, verify=None):
    #get hash of url
    hash = hashlib.md5(url.encode()).hexdigest()
    if type == 'post':
        hash = hashlib.md5((url + str(data_post)).encode()).hexdigest()
    print('hash:', hash + ' url:', url + ' type:', type + ' data_post:', data_post)
    # check if file exists
    if os.path.exists(f'./downloads/{hash}'):
        return read_file(f'./downloads/{hash}')
    
    if headers is None:
        headers = {
            'User-Agent': get_random_user_agent()
        }

    if verify == False:
        urllib3.disable_warnings()

    # create dir
    create_dir()
    
    # sleep for a few seconds
    if sleep_time > 0:
        time.sleep(sleep_time)

    # download file with a few attempts
    global last_status
    last_status = None
    response = None
    for attempt in range(3):
        try:
            if type == 'get':
                response = requests.get(url, headers=headers, verify=verify, timeout=60)
            elif type == 'post':
                response = requests.post(url, data=data_post, headers=headers, verify=verify, timeout=60)
            else:
                return None
        except Exception as e:
            print(e)
            response = None
            time.sleep(5)
            continue

        # retry only on rate limiting and server errors
        if response.status_code == 429 or response.status_code >= 500:
            print(f'download_file: HTTP {response.status_code}, retrying: {url}')
            time.sleep(5 * (attempt + 1))
            continue
        break

    last_status = response.status_code if response is not None else None

    # never cache a failed or empty response, otherwise later runs would reuse it
    if response is None:
        print(f'download_file: no response: {url}')
        return None
    if not response.ok:
        print(f'download_file: HTTP {response.status_code}, not cached: {url}')
        return None
    if len(response.content) == 0:
        print(f'download_file: empty response, not cached: {url}')
        return None

    # save file
    try:
        with open(f'./downloads/{hash}', 'wb') as file:
            file.write(response.content)
    except Exception as e:
        print(e)
        return None

    return read_file(f'./downloads/{hash}')

def delete_cached_file(url, type='get', data_post=None):
    # same key as download_file uses
    hash = hashlib.md5(url.encode()).hexdigest()
    if type == 'post':
        hash = hashlib.md5((url + str(data_post)).encode()).hexdigest()
    try:
        if os.path.exists(f'./downloads/{hash}'):
            os.remove(f'./downloads/{hash}')
    except Exception as e:
        print(e)

def create_dir():
    try:
        if not os.path.exists('./downloads'):
            os.makedirs('./downloads')
    except Exception as e:
        print(e)

def read_file(file):
    try:
        with open(file, 'r') as f:
            content = f.read()
            return content
    except Exception as e:
        print(e)
        return None

def get_random_user_agent():
    user_agents = collection_of_user_agents()
    return user_agents[random.randint(0, len(user_agents)-1)]

def collection_of_user_agents():
    return [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.81 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.96 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.81 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.81 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.96 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.81 Safari/537.3',
        'Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
    ]

def save_content_to_file(content, file):
    try:
        with open(file, 'w') as f:
            f.write(content)
    except Exception as e:
        print(e)
        return None
    
def is_error_page(content):
    """A gateway error ("502 Bad Gateway" title) or a JSON refusal ({"status": 403, "body": ""}) saved in place of the page."""
    if not content:
        return True
    if len(content) > 5000:
        return False  # error answers are short; a real page may mention such numbers
    if re.search(r'<title>[^<]*\b(?:403|50[0-4])\b', content, re.I):
        return True
    if '<pre' not in content:
        return False
    answer = parse_json_from_content(content)
    return isinstance(answer, dict) and re.fullmatch(r'[45]\d\d', str(answer.get('status'))) is not None

def parse_json_from_content(content):
    try:
        tree = html.fromstring(content)
        text = tree.xpath('//pre/text()')
        if len(text) == 0:
            return None
        json_content = json.loads(text[0])
    except Exception as e:
        print(e)
        return None
    
    return json_content

# --- requests made from inside a page opened in Chrome ---------------------------------------
# Sites behind Akamai (Gigabyte, MSI) refuse plain HTTP requests but answer the same request when
# the page that normally sends it makes it. One Chrome stays open for the whole run; the answers
# are cached in ./downloads like the other downloads (the key covers method, URL and body).

BROWSER_USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BROWSER_FETCH_SCRIPT = """
const [url, method, body] = arguments;
const options = {method: method, headers: {'X-Requested-With': 'XMLHttpRequest'}};
if (body !== null) {
    options.body = body;
    options.headers['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8';
}
const response = await fetch(url, options);
return [response.status, await response.text()];
"""
_browser = {"driver": None, "origin": None}
atexit.register(lambda: browser_close())


def browser_fetch(url, page_url, method="GET", body=None, is_valid=None, sleep_time=None):
    # url: the request; page_url: a page of the same site to send it from (opened once per site);
    # is_valid: optional function(text) -> bool, an invalid answer is not cached
    hash = hashlib.md5((method + " " + url + " " + (body or "")).encode()).hexdigest()
    path = f"./downloads/{hash}"
    if os.path.exists(path):
        cached = read_file(path)
        if cached is not None and (is_valid is None or is_valid(cached)):
            return cached
        os.remove(path)

    print("browser_fetch:", method, url, body or "")
    driver = _browser_on(page_url)
    if driver is None:
        return None
    try:
        status, text = driver.execute_script(BROWSER_FETCH_SCRIPT, url, method, body)
    except Exception as e:
        print("browser_fetch: request failed:", e)
        browser_close()  # the next request starts a new browser
        return None
    if status != 200 or (is_valid is not None and not is_valid(text)):
        print("browser_fetch: unexpected answer, not cached:", status, url)
        _browser["origin"] = None  # the next request opens the page again (it may have been a block page)
        return None

    create_dir()
    save_content_to_file(text, path)
    time.sleep(random.uniform(1, 3) if sleep_time is None else sleep_time)
    return text


def delete_cached_browser_answer(url, method="GET", body=None):
    # same key as browser_fetch uses
    path = f"./downloads/{hashlib.md5((method + ' ' + url + ' ' + (body or '')).encode()).hexdigest()}"
    if os.path.exists(path):
        os.remove(path)


def browser_get_page(url, is_valid=None, wait=4):
    # a whole page opened in the shared browser, cached by URL like download_file_by_selenium_unvisible
    hash = hashlib.md5(url.encode()).hexdigest()
    path = f"./downloads/{hash}"
    if os.path.exists(path):
        cached = read_file(path)
        if cached is not None and (is_valid is None or is_valid(cached)):
            return cached
        os.remove(path)

    print("browser_get_page:", url)
    driver = _browser_driver()
    if driver is None:
        return None
    try:
        driver.get(url)
        time.sleep(wait)
        content = driver.page_source
    except Exception as e:
        print("browser_get_page: failed:", e)
        browser_close()
        return None
    if is_valid is not None and not is_valid(content):
        print("browser_get_page: unexpected page, not cached:", url)
        _browser["origin"] = None
        return None
    _browser["origin"] = _origin(url)

    create_dir()
    save_content_to_file(content, path)
    return content


def browser_close():
    if _browser["driver"] is not None:
        try:
            _browser["driver"].quit()
        except Exception:
            pass
    _browser["driver"] = None
    _browser["origin"] = None


def _origin(url):
    parts = url.split("/")
    return "/".join(parts[:3])


def _browser_driver():
    if _browser["driver"] is None:
        try:
            options = webdriver.ChromeOptions()
            for argument in ["--headless", "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                             "--disable-extensions", "window-size=1920,1080",
                             "--disable-blink-features=AutomationControlled",
                             "user-agent=" + BROWSER_USER_AGENT]:
                options.add_argument(argument)
            options.binary_location = "/usr/bin/google-chrome"
            driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
            _browser["driver"] = driver  # set first: browser_close() can always quit it
            driver.set_page_load_timeout(90)
            driver.set_script_timeout(180)
        except Exception as e:
            print("browser: cannot start Chrome:", e)
            browser_close()
            return None
    return _browser["driver"]


def _browser_on(page_url):
    driver = _browser_driver()
    if driver is None:
        return None
    if _browser["origin"] != _origin(page_url):
        try:
            driver.get(page_url)
            time.sleep(4)
            _browser["origin"] = _origin(page_url)
        except Exception as e:
            print("browser: cannot open", page_url, e)
            browser_close()
            return None
    return driver
