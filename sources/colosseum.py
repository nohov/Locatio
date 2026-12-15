"""Colosseum / Solana Foundation online hackathon winners.

Two public sources:

1. Colosseum hall of fame JSON (the arena frontend's own API, no auth):
   ``https://api.colosseum.com/api/hackathon/hall-of-fame`` -> every finished
   Colosseum-run Solana hackathon (Renaissance, Radar, Breakout, Cypherpunk,
   Frontier, ...) with grand prize, track winners, awards and honorable mentions.
2. Solana Foundation winner recaps on solana.com/news for the earlier online
   hackathons (Wormhole/inaugural, Serum DeFi, Season, Riptide, Summer Camp,
   Grizzlython, Hyperdrive). Ignition is skipped: its projects live on Devpost.
   Riptide / Summer Camp / Grizzlython project pages are gone from solana.com,
   so their full submission text is read from the Wayback Machine snapshot
   (``__NEXT_DATA__``) when one exists; otherwise the recap blurb is used.

    python -m sources.colosseum [--no-archive]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, NavigableString, Tag

from locatio.http import FetchError, fetch, fetch_json, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "colosseum"
HOF = "https://api.colosseum.com/api/hackathon/hall-of-fame"
ARENA = "https://arena.colosseum.org/projects/explore/"
NEWS = "https://solana.com/news/"

# slug -> (recap post, display name, project-page URL regex or None for heading-style recaps)
RECAPS = {
    "wormhole": ("announcing-the-winners-of-solana-s-inaugural-hackathon", "Solana Wormhole Hackathon (Inaugural)", None),
    "serum-defi": ("winners-of-the-solana-x-serum-defi-hackathon", "Solana x Serum DeFi Hackathon", None),
    "season": ("announcing-winners-of-the-solana-season-hackathon", "Solana Season Hackathon", None),
    "riptide": ("riptide-hackathon-winners-solana", "Solana Riptide", r"solana\.com/riptide/voting/([^/?#]+)"),
    "summercamp": ("solana-summer-camp-winners", "Solana Summer Camp", r"solana\.com/summercamp/voting/([^/?#]+)"),
    "grizzlython": ("solana-grizzlython-winners", "Solana Grizzlython", r"solana\.com/grizzlython/projects/([^/?#]+)"),
    "hyperdrive": ("solana-hyperdrive-hackathon-winners", "Solana Hyperdrive", r"hyperdrive\.solana\.com/projects/explore\?nameQuery=([^&#]+)"),
}
ARCHIVE_YEAR = {"riptide": "2022", "summercamp": "2022", "grizzlython": "2023"}
PLACES = {"first": "1st Place", "second": "2nd Place", "third": "3rd Place", "fourth": "4th Place", "fifth": "5th Place"}
_AWARD_TAIL = re.compile(
    r",?\s*(?:securing|received|receiving|with an award|with a prize|taking home)\b.*$", re.S | re.I
)
_LEAD = re.compile(r"^(?:which|that|who)\s+", re.I)
_WS = re.compile(r"\s+")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def squash(t: str | None) -> str | None:
    t = _WS.sub(" ", t or "").strip()
    return t or None


def key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# --------------------------------------------------------------------------- Colosseum API

def from_hall_of_fame() -> list[Project]:
    d = fetch_json(HOF, impersonate=True, max_age=86400)
    out: list[Project] = []
    for h in d.get("hackathons") or []:
        hk = h["hackathon"]
        slug = key(hk["name"])
        hack = Hackathon(
            id=f"{SOURCE}:{slug}",
            name=f"Solana {hk['name']}" if not hk["name"].lower().startswith("solana") else hk["name"],
            url=hk.get("landingPageUrl"),
            start=(hk.get("startDate") or "")[:10] or None,
            end=(hk.get("endDate") or "")[:10] or None,
            organizer="Colosseum",
        )
        by_project: dict[int, Project] = {}
        for g in h.get("prizeGroups") or []:
            for w in g.get("winners") or []:
                prize = (w.get("prize") or {}).get("name") or g.get("name")
                if prize.lower() == "winner":  # Frontier track prizes carry no track name
                    prize = g.get("name") or prize
                p = by_project.get(w["id"])
                if p:
                    if prize not in p.prizes:
                        p.prizes.append(prize)
                    continue
                links = [
                    u for u in (w.get("repoLink"), w.get("website"), w.get("liveProductLink"),
                                w.get("presentationLink"), w.get("pitchVideoLink"),
                                w.get("technicalDemoLink"), w.get("demoVideoLink"))
                    if isinstance(u, str) and u.startswith("http")
                ]
                by_project[w["id"]] = Project(
                    id=f"{SOURCE}:{w['id']}",
                    source=SOURCE,
                    url=ARENA + w["slug"],
                    title=w["name"].strip(),
                    hackathon=hack,
                    description=squash(w.get("description")),
                    tech=[t.lower() for t in (w.get("technologies") or []) if isinstance(t, str)],
                    links=list(dict.fromkeys(links)),
                    prizes=[prize],
                )
        out.extend(by_project.values())
        log(f"{hack.name}: {len(by_project)} winners")
    return out


# --------------------------------------------------------------------------- solana.com recaps

def archived_project(slug: str, page_url: str) -> dict | None:
    """Submission JSON from a Wayback snapshot of a retired solana.com project page."""
    try:
        html = fetch(f"https://web.archive.org/web/{ARCHIVE_YEAR[slug]}id_/{page_url}", retries=2)
    except FetchError as e:
        log(f"  no archive for {page_url} ({e.status})")
        return None
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return None
    return (json.loads(m.group(1)).get("props", {}).get("pageProps") or {}).get("hackathonProject")


class Entry:
    def __init__(self, name: str):
        self.name = name
        self.blurb: str | None = None
        self.prizes: list[str] = []
        self.links: list[str] = []
        self.page: str | None = None
        self.native: str | None = None


def text_before(el: Tag, anchor: Tag) -> str:
    out = []
    for node in el.descendants:
        if node is anchor:
            break
        if isinstance(node, NavigableString):
            out.append(str(node))
    return "".join(out)


def text_after(el: Tag, anchor: Tag) -> str:
    seen = False
    out = []
    for node in el.descendants:
        if node is anchor:
            seen = True
            continue
        if seen and isinstance(node, NavigableString) and anchor not in node.parents:
            out.append(str(node))
    return "".join(out)


def parse_linked(article: Tag, pat: re.Pattern) -> dict[str, Entry]:
    """Recaps whose winners are links to project pages (Riptide ... Hyperdrive)."""
    entries: dict[str, Entry] = {}
    section, hm = "", False
    for el in article.find_all(["h2", "h3", "p", "li"]):
        if el.name in ("h2", "h3"):
            section, hm = squash(el.get_text()) or "", False
            continue
        text = el.get_text(" ")
        if el.name == "p" and "honorable mention" in text.lower():
            hm = True
        anchors = [a for a in el.find_all("a", href=True) if pat.search(a["href"])]
        for a in anchors:
            m = pat.search(a["href"])
            native = m.group(1).replace("+", " ")
            name = (squash(a.get_text()) or "").strip(" ,;:")
            if not native or not name:
                continue
            before = text_before(el, a).lower()
            strong = el.find("strong")
            label_strong = squash(strong.get_text()).rstrip(":") if strong and strong is not a and a not in strong.parents and strong.get_text().strip() != name else None
            place = re.match(r"\s*(first|second|third|fourth|fifth)\b", before)
            if hm:
                prize = f"{section} - Honorable Mention"
            elif el.name == "li" and place:
                prize = f"{section} - {PLACES[place.group(1)]}"
            elif el.name == "li" and label_strong:
                prize = label_strong
            elif el.name == "p" and re.search(r"first (place|prize)", before):
                prize = f"{section} - 1st Place"
            elif el.name == "p" and label_strong and label_strong.lower() not in section.lower():
                prize = label_strong
            else:
                prize = section
            e = entries.setdefault(native.lower(), Entry(name))
            if prize not in e.prizes:
                e.prizes.append(prize)
            e.native, e.page = native, a["href"]
            if len(anchors) == 1 and not e.blurb:
                tail = text_after(el, a).strip()
                tail = _AWARD_TAIL.sub("", tail).strip().lstrip(",").strip().rstrip(".").strip()
                tail = _LEAD.sub("", tail)
                if len(tail) > 15 and not tail.startswith("["):
                    e.blurb = tail[0].upper() + tail[1:] + "."
    return entries


def parse_headed(article: Tag) -> dict[str, Entry]:
    """Older recaps: <p><strong>Name</strong></p> (or <h3>) + description paragraph + link list."""
    entries: dict[str, Entry] = {}
    section, cur = "", None
    for el in article.children:
        if not isinstance(el, Tag):
            continue
        txt = squash(el.get_text(" ")) or ""
        strong = el.find("strong") if el.name == "p" else None
        is_name = (
            (el.name == "h3" and cur is None and section)
            or (strong is not None and squash(strong.get_text()) == txt and 0 < len(txt) < 60 and not txt.endswith(":"))
        )
        nxt = el.find_next_sibling()
        if el.name == "h2" or (el.name == "h3" and not (nxt is not None and nxt.name == "p" and len(nxt.get_text()) > 40)):
            section, cur = txt, None
            if "honorable mention" in txt.lower():
                for a in el.find_next_siblings("ul")[0].find_all("a", href=True) if el.find_next_siblings("ul") else []:
                    name = squash(a.get_text())
                    if name:
                        e = entries.setdefault(key(name), Entry(name))
                        e.prizes.append("Honorable Mention")
                        e.links.append(a["href"])
            continue
        if (
            is_name and nxt is not None and nxt.name == "p" and len(nxt.get_text()) > 25
            and "honorable" not in section.lower()
            and not re.search(r"\b(award|prize|winners?)$", txt, re.I)
        ):
            name = re.sub(r"^#\d+\s*", "", txt).strip()
            place = re.match(r"^#(\d)\b", txt)
            prize = section + (f" - #{place.group(1)}" if place else "")
            cur = entries.setdefault(key(name), Entry(name))
            if prize not in cur.prizes:
                cur.prizes.append(prize)
            continue
        if cur is None:
            continue
        if el.name == "p" and not cur.blurb and len(txt) > 25:
            cur.blurb = txt
        elif el.name == "ul":
            for a in el.find_all("a", href=True):
                h = a["href"]
                if h.startswith("http") and h not in cur.links:
                    cur.links.append(h)
            cur = None  # link list closes a project block
    return entries


def from_recaps(use_archive: bool) -> list[Project]:
    out: list[Project] = []
    for slug, (post, name, pat) in RECAPS.items():
        url = NEWS + post
        article = BeautifulSoup(fetch(url, impersonate=True), "lxml").find("article")
        if article is None:
            log(f"{slug}: no <article> in {url}")
            continue
        entries = parse_linked(article, re.compile(pat)) if pat else parse_headed(article)
        hack = Hackathon(id=f"{SOURCE}:{slug}", name=name, url=url, organizer="Solana Foundation")
        for k, e in entries.items():
            desc, links = e.blurb, list(e.links)
            if e.page and "hyperdrive" not in e.page:
                links.insert(0, e.page)
            if use_archive and slug in ARCHIVE_YEAR and e.page:
                sub = archived_project(slug, e.page)
                if sub:
                    desc = squash(sub.get("description")) or desc
                    extra = squash(sub.get("additionalInformation"))
                    if extra and desc and extra not in desc and len(extra) > 40:
                        desc = f"{desc}\n\n{extra}"
                    links += [u for u in (sub.get("repoUrl"), sub.get("presentationUrl")) if u and u.startswith("http")]
            out.append(Project(
                id=f"{SOURCE}:{slug}/{key(e.native or e.name)}",
                source=SOURCE,
                url=url,
                title=e.name,
                hackathon=hack,
                tagline=e.blurb if desc != e.blurb else None,
                description=desc,
                links=list(dict.fromkeys(links)),
                prizes=e.prizes,
            ))
        log(f"{name}: {len(entries)} winners / honorable mentions")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-archive", action="store_true", help="skip Wayback enrichment of retired project pages")
    ap.add_argument("--limit", type=int, help="ignored (source is small); accepted for CLI uniformity")
    args = ap.parse_args()
    set_interval("web.archive.org", 2.0)
    recs = from_hall_of_fame() + from_recaps(not args.no_archive)
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", recs)
    log(f"wrote {n} records")


if __name__ == "__main__":
    main()
