"""Download the primary lore sources (quests and readables) from the wiki."""

import json
import logging
from pathlib import Path

from nikki_kb.wiki import category_members, fetch_pages

SOURCES = {
    "quest": [
        "Quests",
        "Main Quests",
        "World Quests",
        "Event Quests",
        "Random Quests",
        "Exclusive Quests",
        "Past Quests",
    ],
    "readable": ["Readables"],
}

OUT_PATH = Path("data/raw/pages.jsonl")

log = logging.getLogger(__name__)


def list_titles():
    kinds = {}
    for kind, categories in SOURCES.items():
        for category in categories:
            titles = list(category_members(category))
            log.info("%-18s %4d pages", category, len(titles))
            for title in titles:
                kinds.setdefault(title, kind)
    return kinds


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    kinds = list_titles()
    log.info("%d distinct pages to download", len(kinds))

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with OUT_PATH.open("w", encoding="utf-8") as f:
        for page in fetch_pages(sorted(kinds)):
            page["kind"] = kinds.get(page["title"], "quest")
            f.write(json.dumps(page, ensure_ascii=False) + "\n")
            count += 1
            if count % 200 == 0:
                log.info("%d pages saved", count)
    log.info("done: %d pages written to %s", count, OUT_PATH)


if __name__ == "__main__":
    main()
