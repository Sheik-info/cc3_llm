"""Small client for the Infinity Nikki Fandom wiki (MediaWiki API)."""

import logging
import time

import requests

API_URL = "https://infinity-nikki.fandom.com/api.php"
USER_AGENT = "cc3-llm-student-project/0.1 (python-requests)"

#one request per second and max retry of 4.
MIN_DELAY = 1.0
MAX_RETRIES = 4

log = logging.getLogger(__name__)

_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT
_last_request = 0.0


def api_get(**params):
    global _last_request
    params = {"action": "query", "format": "json", "formatversion": 2, **params}

    for attempt in range(1, MAX_RETRIES + 1):
        wait = MIN_DELAY - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            resp = _session.get(API_URL, params=params, timeout=30)
            _last_request = time.monotonic()
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as err:
            if attempt == MAX_RETRIES:
                raise
            log.warning("request failed (%s), retry %d/%d", err, attempt, MAX_RETRIES)
            time.sleep(2 ** attempt)
            continue

        if "error" in data:
            raise RuntimeError(f"API error: {data['error']}")
        return data


def category_members(category):
    """Get all the titles of articles in a category, following pagination."""
    params = {
        "list": "categorymembers",
        "cmtitle": f"Category:{category}",
        "cmnamespace": 0,
        "cmlimit": "max",
    }
    while True:
        data = api_get(**params)
        for member in data["query"]["categorymembers"]:
            yield member["title"]
        if "continue" not in data:
            break
        params.update(data["continue"])


def fetch_pages(titles, batch_size=20):
    """Yield one dict per page with its wikitext, revision info and categories."""
    
    titles = list(titles)
    for start in range(0, len(titles), batch_size):
        batch = titles[start:start + batch_size]
        params = {
            "titles": "|".join(batch),
            "prop": "revisions|categories",
            "rvprop": "ids|timestamp|content",
            "rvslots": "main",
            "cllimit": "max",
            "redirects": 1,
        }
        pages = {}
        while True:
            data = api_get(**params)
            for page in data["query"]["pages"]:
                if page.get("missing"):
                    log.warning("missing page: %s", page["title"])
                    continue
                entry = pages.setdefault(page["title"], {
                    "pageid": page["pageid"],
                    "title": page["title"],
                    "categories": [],
                })
                for cat in page.get("categories", []):
                    entry["categories"].append(cat["title"].removeprefix("Category:"))
                if "revisions" in page:
                    rev = page["revisions"][0]
                    entry["revid"] = rev["revid"]
                    entry["timestamp"] = rev["timestamp"]
                    entry["wikitext"] = rev["slots"]["main"]["content"]
            if "continue" not in data:
                break
            params.update(data["continue"])

        yield from pages.values()
