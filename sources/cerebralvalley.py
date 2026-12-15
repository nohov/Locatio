"""Cerebral Valley hackathons: placed (1st/2nd/3rd, finalist, special award) projects.

Cerebral Valley (cerebralvalley.ai) runs the launch hackathons of AI labs (Anthropic, OpenAI,
Google DeepMind, Mistral, ...). Every event gallery has a public Markdown alternate:

- ``https://cerebralvalley.ai/sitemap.xml``           -> gallery URLs (``/e/<slug>/hackathon/gallery``)
- ``<gallery>.md?offset=N``                            -> 60 projects per page; header
  ``**Projects:** 227 (8 placed)``; placed projects carry ``- **Awards:** <award>``
- ``<gallery>/<n>.md``                                 -> one project: metadata + full description
- ``https://cerebralvalley.ai/e/<slug>``               -> event HTML; ``startDateTime`` gives the year

Usage: python -m sources.cerebralvalley [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "cerebralvalley"
BASE = "https://cerebralvalley.ai"
HOST = "cerebralvalley.ai"
PAGE = 60

GALLERY_URL = re.compile(r"<loc>(https://cerebralvalley\.ai/e/([^/<]+)/hackathon/gallery)</loc>")
FIELD = re.compile(r"^- \*\*([^*]+):\*\*\s*(.*)$", re.M)
MD_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")
PLACED = re.compile(r"\*\*Projects:\*\*\s*(\d+)\s*\((\d+) placed\)")
PROJECT_URL = re.compile(r"^- \*\*Project:\*\*\s*(\S+/gallery/(\d+))\s*$", re.M)
MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
MONTH_DAY = re.compile(r"\b(" + "|".join(MONTHS) + r")[a-z]* (\d{1,2})\b")
START_TS = re.compile(r'startDateTime\\?"\s*:\s*\\?"(\d{4})-(\d{2})-(\d{2})')
URL = re.compile(r"https?://[^\s)\]<>\"']+")
TITLE_VERB = re.compile(
    r"^([A-Z0-9][\w.'’&+-]*(?: [A-Z0-9][\w.'’&+-]*){0,3})"
    r"(?:\s+(?:is|are|was|helps|lets|turns|tackles|uses|makes|brings|transforms|gives|"
    r"enables|allows|reads|builds|creates|combines|provides|connects|watches|listens)\b|\s*[—–:])"
    r"|^([A-Z][a-z0-9]+[A-Z][\w.'’&+-]*|[A-Z]{2,}[\w]*) [a-z]+s\b")   # "FenceFlow eliminates ..."
NOT_NAMES = {"this", "it", "we", "our", "i", "the", "a", "an", "my", "in", "with", "when", "most", "every"}
CAP_WORD = re.compile(r"[A-Z][\w.'-]*[A-Za-z0-9]")
REPO = re.compile(r"https?://(?:(?:www\.)?(?:github\.com|gitlab\.com|huggingface\.co)/[^/\s]+|[\w-]+\.github\.io)"
                  r"/([^/?#\s]+)")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def fields(md: str) -> dict[str, str]:
    """First occurrence of every ``- **Key:** value`` line."""
    out: dict[str, str] = {}
    for k, v in FIELD.findall(md):
        out.setdefault(k.strip(), v.strip())
    return out


def link_texts(v: str | None) -> list[tuple[str, str]]:
    return MD_LINK.findall(v or "")


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


# ---------------------------------------------------------------- hackathons

def galleries() -> list[tuple[str, str]]:
    xml = fetch(f"{BASE}/sitemap.xml", max_age=86400)
    seen: dict[str, str] = {}
    for url, slug in GALLERY_URL.findall(xml):
        seen.setdefault(slug, url)
    return [(slug, url) for slug, url in seen.items()]


def event_dates(slug: str, when: str | None) -> tuple[str | None, str | None]:
    """Local start/end from the gallery's ``When:`` line (no year), year from the event page."""
    md = MONTH_DAY.findall(when or "")
    if not md:
        return None, None
    try:
        html = fetch(f"{BASE}/e/{slug}")
    except FetchError:
        return None, None
    m = START_TS.search(html)
    if not m:
        return None, None
    utc = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    (m1, d1), (m2, d2) = md[0], md[-1]
    year = utc.year
    start = date(year, MONTHS[m1], int(d1))
    if abs((start - utc).days) > 2:      # Dec 31 local vs Jan 1 UTC, or the reverse
        year += 1 if start < utc else -1
        start = date(year, MONTHS[m1], int(d1))
    end = date(year, MONTHS[m2], int(d2))
    if end < start:
        end = date(year + 1, MONTHS[m2], int(d2))
    return start.isoformat(), end.isoformat()


def hackathon(slug: str, url: str, head: str) -> Hackathon:
    f = fields(head)
    name_m = re.match(r"#\s*(.+?):\s*Project Gallery\s*$", head.splitlines()[0])
    ev = link_texts(f.get("Event"))
    name = (ev[0][0] if ev else None) or (name_m.group(1) if name_m else slug)
    hosts = [t for t, _ in link_texts(f.get("Hosts"))]
    start, end = event_dates(slug, f.get("When"))
    return Hackathon(
        id=f"{SOURCE}:{slug}",
        name=name.strip(),
        url=f"{BASE}/e/{slug}",
        start=start,
        end=end,
        organizer=", ".join(hosts) or None,
    )


def placed_entries(gallery: str) -> tuple[str, list[tuple[str, str]]]:
    """(first page markdown, [(project number, award text)]) for every placed project.

    Placed projects are listed first, so paging stops once the header's placed count is reached."""
    first = fetch(f"{gallery}.md")
    m = PLACED.search(first)
    total, placed = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    out: list[tuple[str, str]] = []
    offset, page = 0, first
    while True:
        for block in re.split(r"^### ", page, flags=re.M)[1:]:
            f = fields(block)
            pm = PROJECT_URL.search(block)
            if f.get("Awards") and pm:
                out.append((pm.group(2), f["Awards"]))
        offset += PAGE
        if len(out) >= placed or offset >= total:
            break
        page = fetch(f"{gallery}.md", params={"offset": offset})
    return first, out


# ---------------------------------------------------------------- projects

def body_text(md: str) -> str | None:
    """Description: everything between the metadata list and ``## More from``."""
    body = md.split("\n## More from", 1)[0]
    lines = body.splitlines()
    i = 0
    while i < len(lines) and (not lines[i].strip() or lines[i].startswith("#") or FIELD.match(lines[i])):
        i += 1
    text = "\n".join(lines[i:])
    text = MD_LINK.sub(r"\1", text)
    text = re.sub(r"[*_`]{1,3}", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n\s*", "\n\n", text).strip()
    return text or None


def person_match(heading: str, team: list[tuple[str, str]]) -> str | None:
    """"name" when the gallery heading is (part of) a team member's display name, "handle" when it
    is a member's profile handle, else None."""
    h = set(re.findall(r"[a-z0-9]+", heading.lower()))
    if not h:
        return None
    for name, url in team:
        if h <= set(re.findall(r"[a-z0-9]+", name.lower())):
            return "name"
    for _, url in team:
        if norm(heading) == norm(url.rstrip("/").rsplit("/", 1)[-1]):
            return "handle"
    return None


def derive_title(desc: str | None, repo_name: str | None) -> str | None:
    """Project name for entries whose heading is a person: the longest run of capitalised
    description words that also appears in the repo name, then a leading "<Name> is/—/:" phrase."""
    head = (desc or "")[:400]
    rn = norm(repo_name or "")
    if rn:
        best = None
        words = [(m.group(0), m.start(), m.end()) for m in CAP_WORD.finditer(head)]
        for i in range(len(words)):
            for j in range(i, min(i + 4, len(words))):
                if j > i and head[words[j - 1][2]:words[j][1]] != " ":
                    break
                phrase = head[words[i][1]:words[j][2]]
                for cand in (phrase, phrase.split(".")[0]):
                    k = norm(cand)
                    if len(k) >= 5 and k in rn and (best is None or len(k) > len(norm(best))):
                        best = cand
        if best:
            return best
    m = TITLE_VERB.match(head)
    if m:
        t = m.group(1) or m.group(2)
        if t.lower() not in NOT_NAMES:
            return t
    return None


def project(slug: str, n: str, awards: str, hk: Hackathon) -> Project:
    url = f"{BASE}/e/{slug}/hackathon/gallery/{n}"
    md = fetch(f"{url}.md")
    f = fields(md)
    heading = md.splitlines()[0].lstrip("#").strip()
    team = link_texts(f.get("Team"))
    desc = body_text(md)
    repo = REPO.search(f.get("GitHub", ""))
    repo_name = repo.group(1).removesuffix(".git") if repo else None
    title = heading
    match = person_match(heading, team)
    if match:
        derived = derive_title(desc, repo_name)
        if derived:
            title = derived
        elif match == "name":   # never publish a participant's real name as the title
            title = repo_name or (desc or "")[:80].rsplit(" ", 1)[0] or "Untitled"
    links: list[str] = []
    for k, v in f.items():
        if k in ("Team", "Event", "Gallery", "Page", "Hosts"):
            continue
        for u in URL.findall(v):
            if HOST not in u and u not in links:
                links.append(u)
    prizes = [re.sub(r"^[^\w(]+", "", a).strip() for a in re.split(r"\s*[,;]\s*", awards)]
    prizes = [p for p in prizes if p]
    tagline = None
    if desc:
        tagline = re.split(r"(?<=[.!?])\s", desc, maxsplit=1)[0][:300]
    return Project(
        id=f"{SOURCE}:{slug}/{n}",
        source=SOURCE,
        url=url,
        title=title,
        hackathon=hk,
        tagline=tagline,
        description=desc,
        links=links,
        prizes=prizes,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the first N galleries")
    args = ap.parse_args()
    set_interval(HOST, 0.5)
    gs = galleries()
    if args.limit:
        gs = gs[: args.limit]
    log(f"{len(gs)} galleries")
    out: list[Project] = []
    for i, (slug, gallery) in enumerate(gs, 1):
        try:
            head, placed = placed_entries(gallery)
        except FetchError as e:
            log(f"[{i}/{len(gs)}] {slug}: gallery failed ({e})")
            continue
        if not placed:
            log(f"[{i}/{len(gs)}] {slug}: no placed projects")
            continue
        hk = hackathon(slug, gallery, head)
        for n, awards in placed:
            try:
                out.append(project(slug, n, awards, hk))
            except FetchError as e:
                log(f"  {slug}/{n}: {e}")
        log(f"[{i}/{len(gs)}] {slug}: {len(placed)} placed ({hk.start})")
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records")


if __name__ == "__main__":
    main()
