# The pages of www.colorfulgroup.com are filled by scripts from JSON answers; the parser reads those answers directly.
import json

import utils.download

site_url = "https://www.colorfulgroup.com"
MOTHERBOARDS_ID = 84  # "mid" of the motherboards section


def get_json(url, type="get", is_valid=None, sleep_time=0):
    """The parsed answer; None (and nothing kept in the cache) when it is not the expected JSON."""
    content = utils.download.download_file(url, type=type, sleep_time=sleep_time)
    if content is None:
        utils.download.delete_cached_file(url, type=type)  # an answer that is not text
        return None
    try:
        answer = json.loads(content)
    except ValueError:
        answer = None
    if answer is None or (is_valid is not None and not is_valid(answer)):
        print("Error: colorful unexpected answer, not kept:", url, content[:200])
        utils.download.delete_cached_file(url, type=type)
        return None
    return answer
