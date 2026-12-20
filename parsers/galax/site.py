# galax.com has no motherboards any more (only BIOS files of 8 old ones). The Chinese site of the brand (影驰, www.szgalaxy.com)
# has them all; its pages are filled by scripts from JSON answers, the parser reads those answers directly.
import json

import utils.download

site_url = "https://www.szgalaxy.com"
api_url = "https://api.szgalaxy.com/OfficialGalaxy/Product/"
MOTHERBOARDS_ID = "297917888327716864"  # the category "主板"


def post_json(method, body, is_valid, sleep_time=0):
    """"value" of the answer; None (and nothing kept in the cache) when it is not the expected JSON."""
    url, data_post = api_url + method, json.dumps(body)
    content = utils.download.download_file(url, type="post", data_post=data_post, sleep_time=sleep_time, headers={
        "User-Agent": utils.download.get_random_user_agent(), "Content-Type": "application/json", "Origin": site_url, "Referer": site_url + "/"})
    try:
        answer = json.loads(content) if content else None
    except ValueError:
        answer = None
    if not isinstance(answer, dict) or not is_valid(answer):
        print("Error: galax unexpected answer, not kept:", url, data_post, (content or "")[:200])
        utils.download.delete_cached_file(url, type="post", data_post=data_post)
        return None
    return answer["value"]


def get_motherboard(orig_id):
    """Everything the site has about one board: specs, images, support lists."""
    return post_json("Get", {"Id": orig_id}, sleep_time=0.5,
                     is_valid=lambda answer: isinstance(answer.get("value"), dict) and answer["value"].get("Id") == orig_id)
