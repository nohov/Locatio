"""AI Tinkerers hackathons: winners and finalists from every public results page.

AI Tinkerers (aitinkerers.org) runs city-chapter AI hackathons worldwide. All pages are
server-rendered HTML:

- ``https://aitinkerers.org/hackathons?page=N``               -> hackathon cards (city, date, name, h_<id>)
- ``https://aitinkerers.org/hackathons/h_<id>/results``       -> ``Winners`` / ``Finalists`` sections;
  each placed entry is a card with a label (``1st Place``, ``Finalist``, ``Best Use of X winner``)
  and an ``<h4><a href=/entries/ht_<id>>`` title
- ``https://aitinkerers.org/hackathons/h_<id>/entries/ht_<id>`` -> title, one-liner, ``Project
  Description``, ``Products & Tools``, ``Additional Links``, demo videos

Usage: python -m sources.aitinkerers [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "aitinkerers"
BASE = "https://aitinkerers.org"
HOST = "aitinkerers.org"
HACK_ID = re.compile(r"/hackathons/(h_[\w-]+)")
ENTRY_ID = re.compile(r"/entries/(ht_[\w-]+)")
DATE = re.compile(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}$")
# The site's auto-generated one-liner often describes the team ("Team led by <name>, CEO of ..."),
# not the project; such lines are dropped.
TEAM_BIO = re.compile(r"^(?:a |the )?(?:solo |\w+ )?team\b|\bteam (?:led by|consisting of|of)\b"
                      r"|^(?:a )?(?:solo )?(?:builder|founder|developer|engineer)s? (?:led by|with|from|who)\b",
                      re.I)
NAME_IS = re.compile(r"^([A-Z][\w.'’&+-]*(?: [A-Z][\w.'’&+-]*){0,3}) (?:is|are)\b")
REPO = re.compile(r"https?://(?:www\.)?(?:github\.com|gitlab\.com)/[^/\s]+/([^/?#\s]+)")
MAX_PAGES = 50


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def clean(s: str | None) -> str | None:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s or None


def text_block(el) -> str | None:
    """Plain text of an element, keeping paragraph and <br> breaks."""
    for br in el.find_all("br"):
        br.replace_with("\n")
    parts = [clean(p.get_text(" ")) for p in el.find_all(["h3", "h4", "h5", "p", "li"])]
    parts = parts or [clean(el.get_text(" "))]
    text = "\n\n".join(p for p in parts if p)
    return text or None


# ---------------------------------------------------------------- hackathons

def hackathons() -> list[Hackathon]:
    """Every hackathon card on the paginated index (cards without an h_ link are open/upcoming
    events hosted elsewhere and are skipped)."""
    out: dict[str, Hackathon] = {}
    for page in range(1, MAX_PAGES + 1):
        try:
            html = fetch(f"{BASE}/hackathons", params={"page": page}, max_age=86400)
        except FetchError as e:
            log(f"index page {page}: {e}; stopping")
            break
        new = 0
        for art in BeautifulSoup(html, "lxml").find_all("article"):
            a = art.find("a", href=HACK_ID)
            if not a:
                continue
            hid = HACK_ID.search(a["href"]).group(1)
            if hid in out:
                continue
            bits = [b for b in art.get_text("\n", strip=True).split("\n") if b != "·"]
            city = bits[0] if bits else None
            start = None
            name = None
            for i, b in enumerate(bits):
                if DATE.match(b):
                    start = datetime.strptime(b, "%b %d, %Y").date().isoformat()
                    name = bits[i + 1] if i + 1 < len(bits) else None
                    break
            if name is None:
                name = bits[1] if len(bits) > 1 else hid
            out[hid] = Hackathon(
                id=f"{SOURCE}:{hid}",
                name=name,
                url=f"{BASE}/hackathons/{hid}",
                start=start,
                organizer=f"AI Tinkerers {city}" if city else "AI Tinkerers",
            )
            new += 1
        log(f"index page {page}: {new} new hackathons")
        if not new:
            break
    return list(out.values())


def placed(hid: str) -> dict[str, list[str]]:
    """{entry id: [labels]} from the results page; the label is the card's badge text
    (e.g. "1st Place", "Finalist", "Best Use of X winner"), else the section heading."""
    try:
        html = fetch(f"{BASE}/hackathons/{hid}/results")
    except FetchError as e:
        log(f"  {hid}: results {e}")
        return {}
    soup = BeautifulSoup(html, "lxml")
    out: dict[str, list[str]] = {}
    for a in soup.find_all("a", href=ENTRY_ID):
        if a.parent.name != "h4":
            continue
        eid = ENTRY_ID.search(a["href"]).group(1)
        badge = a.parent.find_previous_sibling("span")
        label = clean(badge.get_text(" ")) if badge else None
        if not label:
            h3 = a.find_previous("h3")
            label = clean(h3.get_text(" ")) if h3 else "Winner"
            label = {"Winners": "Winner", "Finalists": "Finalist"}.get(label, label)
        labels = out.setdefault(eid, [])
        if label not in labels:
            labels.append(label)
    return out


# ---------------------------------------------------------------- entries

def project_title(title: str, members: list[str], desc: str | None, links: list[str]) -> str:
    """Replace a title that is a team member's name: "<Name> is ..." in the description, else
    the repo name, else the description's first words."""
    words = set(re.findall(r"\w+", title.lower()))
    if not any(words and words <= set(re.findall(r"\w+", m.lower())) for m in members):
        return title
    m = NAME_IS.match(desc or "")
    if m:
        return m.group(1)
    for u in links:
        r = REPO.match(u)
        if r:
            return r.group(1).removesuffix(".git")
    return " ".join((desc or "Untitled").split()[:8])


def section(soup, name: str):
    for h2 in soup.find_all("h2"):
        if clean(h2.get_text(" ")) == name:
            return h2.find_parent("section") or h2.parent
    return None


def entry(hk: Hackathon, hid: str, eid: str, prizes: list[str]) -> Project | None:
    url = f"{BASE}/hackathons/{hid}/entries/{eid}"
    try:
        html = fetch(url)
    except FetchError as e:
        log(f"  {eid}: {e}")
        return None
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "svg", "noscript"]):
        t.decompose()
    h1 = soup.find("h1")
    title = clean(h1.get_text(" ")) if h1 else None
    tagline = None
    if h1:
        p = h1.find_next_sibling("p")
        tagline = clean(p.get_text(" ")) if p else None
        if tagline and TEAM_BIO.search(tagline):
            tagline = None
        elif tagline:
            tagline = re.sub(r",?\s*\b(?:led|built|founded) by [^,.;]+", "", tagline) or None
    desc = None
    sec = section(soup, "Project Description")
    if sec:
        body = sec.find("div") or sec
        desc = text_block(body)
    tech: list[str] = []
    sec = section(soup, "Products & Tools")
    if sec:
        for sp in sec.find_all("span"):
            # Free-text tags typed by the team; drop sentences and pasted markdown bullets.
            t = (clean(sp.get_text(" ")) or "").lower()
            if (t and len(t) <= 40 and not re.search(r"[*:\n]|^- |\.$", t)
                    and t != "ai tinkerers" and t not in tech):
                tech.append(t)
    links: list[str] = []
    for a in soup.find_all("a", attrs={"data-project-video-url": True}):
        u = a["data-project-video-url"]
        if "aitinkerers.org" not in u and u not in links:
            links.append(u)
    sec = section(soup, "Additional Links")
    if sec:
        for a in sec.find_all("a", href=True):
            u = a["href"]
            if u.startswith("http") and "aitinkerers.org" not in u and u not in links:
                links.append(u)
    if not title:
        return None
    sec = section(soup, "Team")
    members = [a.get("title") or a.get_text(" ") for a in sec.find_all("a")] if sec else []
    title = project_title(title, members, desc, links)
    return Project(
        id=f"{SOURCE}:{eid}",
        source=SOURCE,
        url=url,
        title=title,
        hackathon=hk,
        tagline=tagline,
        description=desc or tagline,
        tech=tech,
        links=links,
        prizes=prizes,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the first N hackathons")
    args = ap.parse_args()
    set_interval(HOST, 0.5)
    hks = hackathons()
    if args.limit:
        hks = hks[: args.limit]
    log(f"{len(hks)} hackathons")
    out: list[Project] = []
    with_winners = 0
    for i, hk in enumerate(hks, 1):
        hid = hk.id.split(":", 1)[1]
        wins = placed(hid)
        if wins:
            with_winners += 1
        for eid, prizes in wins.items():
            p = entry(hk, hid, eid, prizes)
            if p:
                out.append(p)
        log(f"[{i}/{len(hks)}] {hid} {hk.name[:60]}: {len(wins)} placed")
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"{with_winners} hackathons with results; wrote {n} records")


if __name__ == "__main__":
    main()
