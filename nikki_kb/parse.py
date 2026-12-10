"""Turn the raw wikitext of quests and readables into clean documents."""

import html
import json
import logging
import re
from collections import Counter
from pathlib import Path

import mwparserfromhell as mw
from mwparserfromhell.nodes import Comment, ExternalLink, Heading, Tag, Template, Text, Wikilink

WIKI_URL = "https://infinity-nikki.fandom.com/wiki/"

RAW_PATH = Path("data/raw/pages.jsonl")
OUT_PATH = Path("data/documents.jsonl")

DROPPED_SECTIONS = {
    "synopsis", "gameplay notes", "trivia", "gallery", "change history",
    "other languages", "navigation", "starting location", "references",
    "notes", "videos", "see also",
}
# Some headings are misspelled ("Gamplay Notes", "Gampelay Notes").
MISSPELLED_NOTES = re.compile(r"^ga\w* notes$")

QUEST_FIELDS = ["quest_id", "quest_type", "chapter", "part", "previous", "next",
                "nation", "region", "area", "subarea", "location", "characters"]
READABLE_FIELDS = ["author", "series", "previous", "next", "area", "subarea",
                   "location", "mentions"]

# Templates whose first argument is plain text to keep.
PLAIN_TEMPLATES = {"link label", "w", "c", "quest", "large dialogue", "sic"}
LIST_TAGS = {"dt", "dd", "li"}
SKIPPED_TAGS = {"ref", "gallery", "hr"}

VERSION_CATEGORY = re.compile(r"^Released in Version (\d+)\.(\d+)$")

# Headings are rendered as a marker line, then used to split the page.
HEADING_MARK = "\x00H"

# Leftovers of broken wikitext and in-game rich text tags (<BlueBold>...</>).
GAME_TAG = re.compile(r"</?[A-Za-z][\w]*>|</>")
BROKEN_TEMPLATE_LINE = re.compile(r"^\{\{[^|}]*(\}\}|\]\])?$|^\}\}$")
BRANCH_LINE = re.compile(r"^\|([^|=]+)\|$")

log = logging.getLogger(__name__)


# --- wikitext -> plain text -----

def render(code):
    """Render parsed wikitext as plain text, keeping only what is read in game."""
    if isinstance(code, str):
        code = mw.parse(code)
    out = []
    for node in code.nodes:
        if isinstance(node, Text):
            out.append(str(node))
        elif isinstance(node, Wikilink):
            title = str(node.title).strip()
            if title.split(":")[0].lower() in {"file", "image", "category"}:
                continue
            out.append(render(node.text) if node.text else title.split("#")[0])
        elif isinstance(node, ExternalLink):
            out.append(render(node.title) if node.title else "")
        elif isinstance(node, Template):
            out.append(render_template(node))
        elif isinstance(node, Tag):
            out.append(render_tag(node))
        elif isinstance(node, Heading):
            out.append(f"\n{HEADING_MARK}{node.level}|{render(node.title).strip()}\n")
        elif isinstance(node, Comment):
            continue
        else:
            out.append(str(node))  # HTML entities, unescaped later
    return "".join(out)


def render_tag(node):
    tag = str(node.tag).lower()
    if tag == "br":
        return "\n"
    if tag in LIST_TAGS:
        # ":", ";", "*" at line start: kept so clean_lines can see the nesting.
        return node.wiki_markup or ""
    if tag in SKIPPED_TAGS or node.contents is None:
        return ""
    return render(node.contents)


def positional(template):
    return [p.value for p in template.params if not p.showkey]


def render_template(t):
    name = str(t.name).strip().lower()
    args = positional(t)

    if name == "color":
        return render(args[-1]) if args else ""
    if name == "dicon":
        return "[Choice] "
    if name == "item":
        text = render(args[0]).strip() if args else ""
        if t.has("x"):
            text += f" x{render(t.get('x').value).strip()}"
        return text
    if name == "quest description":
        return f"\n(Quest description) {render(args[-1]).strip()}\n" if args else ""
    if name == "tabber":
        return render_tabber(args)
    if name in PLAIN_TEMPLATES:
        return render(args[0]) if args else ""
    # Infoboxes, navboxes, icons, tutorials, maintenance tags: nothing to keep.
    return ""


def render_tabber(args):
    """A tabber holds alternative branches: label, content, label, content..."""
    parts = []
    for label, content in zip(args[0::2], args[1::2]):
        parts.append(f"\n[Branch: {render(label).strip()}]\n{render(content)}")
    return "".join(parts) + "\n"


def clean_lines(text):
    """Strip list markers, quotes and leftover markup; indent nested dialogue."""
    lines = []
    for raw in html.unescape(text).splitlines():
        line = raw.strip()
        if not line or line == "----" or BROKEN_TEMPLATE_LINE.match(line):
            continue
        branch = BRANCH_LINE.match(line)
        if branch:
            lines.append(f"[Branch: {branch.group(1).strip()}]")
            continue
        marker = re.match(r"^[:;*#]+", line)
        depth = len(marker.group(0)) if marker else 0
        line = line[depth:].replace("'''", "").replace("''", "")
        line = GAME_TAG.sub("", line)
        line = re.sub(r"\s{2,}", " ", line).strip()
        if line:
            lines.append("  " * max(depth - 1, 0) + line)
    return "\n".join(lines)


# --- page structure ---------------------------------------------------------

def split_sections(rendered):
    """Split rendered text on heading markers into (heading path, body) pairs."""
    sections = []
    path, levels, body = [], [], []
    for line in rendered.split("\n"):
        if line.startswith(HEADING_MARK):
            sections.append((list(path), "\n".join(body)))
            level, _, heading = line[len(HEADING_MARK):].partition("|")
            level = int(level)
            while levels and levels[-1] >= level:
                levels.pop()
                path.pop()
            levels.append(level)
            path.append(heading)
            body = []
        else:
            body.append(line)
    sections.append((list(path), "\n".join(body)))
    return sections


def is_dropped(path):
    top = path[0].lower() if path else ""
    return not path or top in DROPPED_SECTIONS or bool(MISSPELLED_NOTES.match(top))


def infobox_fields(wikitext, infobox, fields):
    """Fields of the page infobox, or None if the page has no such infobox."""
    
    for t in mw.parse(wikitext).filter_templates(recursive=False):
        if str(t.name).strip().lower() == infobox:
            meta = {}
            for field in fields:
                if t.has(field):
                    value = clean_lines(render(t.get(field).value))
                    if value:
                        meta[field] = value
            return meta
    return None


def release_version(categories):
    versions = []
    for cat in categories:
        match = VERSION_CATEGORY.match(cat)
        if match:
            versions.append((int(match.group(1)), int(match.group(2))))
    if not versions:
        return None
    major, minor = min(versions)
    return f"{major}.{minor}"


def parse_page(page):
    """Return the document for a page, or None for overview pages."""

    wikitext = page.get("wikitext", "")
    kind = page["kind"]
    infobox = "quest infobox" if kind == "quest" else "readable infobox"
    fields = QUEST_FIELDS if kind == "quest" else READABLE_FIELDS
    meta = infobox_fields(wikitext, infobox, fields)
    if meta is None:
        return None

    for key in ("characters", "mentions"):
        if key in meta:
            meta[key] = [name.strip() for name in re.split(r"[;,\n]", meta[key]) if name.strip()]

    sections = []
    for path, body in split_sections(render(wikitext)):
        if is_dropped(path):
            continue
        text = clean_lines(body)
        if text:
            sections.append({"heading": " > ".join(path), "text": text})

    return {
        "id": page["pageid"],
        "title": page["title"],
        "kind": kind,
        "version": release_version(page["categories"]),
        "url": WIKI_URL + page["title"].replace(" ", "_"),
        "revid": page.get("revid"),
        **meta,
        "sections": sections,
    }


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    stats = Counter()
    with RAW_PATH.open(encoding="utf-8") as src, OUT_PATH.open("w", encoding="utf-8") as dst:
        for line in src:
            doc = parse_page(json.loads(line))
            if doc is None:
                stats["overview"] += 1
                continue
            if not doc["sections"]:
                stats["empty"] += 1
                log.debug("no text kept for %s", doc["title"])
                continue
            if doc["version"] is None:
                stats["no version"] += 1
            stats[doc["kind"]] += 1
            dst.write(json.dumps(doc, ensure_ascii=False) + "\n")

    log.info("quests: %d, readables: %d", stats["quest"], stats["readable"])
    log.info("skipped: %d overview pages, %d pages without text",
             stats["overview"], stats["empty"])
    log.info("documents without a release version: %d", stats["no version"])


if __name__ == "__main__":
    main()
