"""lablab.ai (now Starfield Labs) AI-hackathon winners, recovered from the Wayback Machine.

lablab.ai rebranded to starfieldlabs.ai in 2026; every old ``lablab.ai/event/...`` URL now
301-redirects to the new hackathon list, and the new site keeps no submissions or winners.
The old Next.js pages embedded everything in ``__NEXT_DATA__``, and the Internet Archive
captured many of them, so this scraper reads archived captures:

1. CDX prefix query for ``lablab.ai/event/`` -> every archived event / team / project URL.
2. For each event, archived captures of ``/event/<slug>`` newest first, until one whose
   ``pageProps.submissions`` / ``topSubmissions`` carry a placement (``eventPosition`` other
   than ``OTHER``, or a numeric ``position`` on 2022-era events).
3. Archived project pages ``/event/<slug>/<team>/<project>`` add repo/demo links and the full
   writeup, and for events whose event-page captures carry no placements they are the only
   winner signal (their ``data.eventPosition`` / ``data.position``).

Usage: python -m sources.lablab [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "lablab"
WB = "web.archive.org"
CDX = f"https://{WB}/cdx/search/cdx"
MAX_EVENT_CAPTURES = 8      # event-page captures tried per event before giving up
NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
HOST = re.compile(r"^https?://(?:www\.)?lablab\.ai(?::\d+)?", re.I)

set_interval(WB, 1.5)


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def path_parts(url: str) -> list[str]:
    """['<event>', '<team>', '<project>'] for a lablab.ai/event/... URL (possibly shorter)."""
    p = HOST.sub("", url.split("?")[0].split("#")[0]).rstrip("/")
    segs = p.split("/")
    return segs[2:] if len(segs) > 2 and segs[1] == "event" else []


def wb_fetch(url: str, **kw) -> str:
    """fetch() with extra cool-down rounds: the Archive throttles bursts with long 429 spells."""
    for attempt in range(6):
        try:
            return fetch(url, **kw)
        except FetchError as e:
            if e.status not in (None, 429) or attempt == 5:
                raise
            log(f"  archive throttled ({e.status}); cooling down")
            time.sleep(90 * (attempt + 1))
    raise AssertionError


def cdx(url: str, **params) -> list[list[str]]:
    q = {"url": url, "fl": "timestamp,original", "filter": "statuscode:200", **params}
    return [l.split(" ") for l in wb_fetch(CDX, params=q, timeout=300).splitlines() if l.strip()]


def archived(ts: str, url: str) -> str:
    return wb_fetch(f"https://{WB}/web/{ts}id_/{url}", timeout=120)


def page_props(html: str) -> dict | None:
    m = NEXT_DATA.search(html)
    if not m:
        return None
    try:
        return json.loads(m.group(1)).get("props", {}).get("pageProps") or None
    except json.JSONDecodeError:
        return None


def placement(sub: dict) -> str | None:
    """Prize label for a placed submission, None for unplaced ones."""
    ep = sub.get("eventPosition")
    if ep and ep != "OTHER":
        if ep == "WINNERS":
            return "Winner"
        if ep == "FINALISTS":
            return "Finalist"
        m = re.fullmatch(r"TOP_(\d+)", ep)
        if m:
            return ordinal(int(m.group(1))) + " place"
        return ep.replace("_", " ").title()
    pos = sub.get("position")
    if pos not in (None, "", 0, "0"):
        try:
            return ordinal(int(pos)) + " place"
        except (TypeError, ValueError):
            return str(pos)
    return None


def ordinal(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


_MD_SUBS = [
    (re.compile(r"```.*?```", re.S), " "),
    (re.compile(r"!\[[^\]]*\]\([^)]*\)"), " "),
    (re.compile(r"\[([^\]]*)\]\([^)]*\)"), r"\1"),
    (re.compile(r"<[^>]+>"), " "),
    (re.compile(r"^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+", re.M), ""),
    (re.compile(r"(\*\*|__|\*|_|`|~~)"), ""),
    (re.compile(r"\s+"), " "),
]


def md_text(s: str | None) -> str | None:
    if not s:
        return None
    for rx, rep in _MD_SUBS:
        s = rx.sub(rep, s)
    s = s.strip()
    return s or None


def tech_names(sub: dict) -> list[str]:
    out = []
    for t in sub.get("techIn") or []:
        name = t.get("techName") or (t.get("tech") or {}).get("name")
        if name and name.strip().lower() not in out:
            out.append(name.strip().lower())
    return out


def hackathon_of(slug: str, ev: dict | None) -> Hackathon:
    ev = ev or {}
    return Hackathon(
        id=f"{SOURCE}:{slug}",
        name=ev.get("name") or slug.replace("-", " ").title(),
        url=f"https://lablab.ai/event/{slug}",
        start=(ev.get("startAt") or "")[:10] or None,
        end=(ev.get("endAt") or "")[:10] or None,
        organizer="lablab.ai",
    )


def scan_event(slug: str) -> tuple[dict | None, list[dict], str | None]:
    """Newest event-page capture with placements: (event meta, placed submissions, capture ts)."""
    caps = cdx(f"lablab.ai/event/{slug}")
    meta = None
    for ts, orig in reversed(caps[-MAX_EVENT_CAPTURES:]):
        try:
            pp = page_props(archived(ts, orig))
        except FetchError as e:
            log(f"  {slug} {ts}: {e}")
            continue
        if not pp:
            continue
        meta = meta or pp.get("event")
        subs = (pp.get("topSubmissions") or []) + (pp.get("submissions") or [])
        placed = list({s.get("id") or s.get("slug"): s for s in reversed(subs) if placement(s)}.values())
        if placed:
            return pp.get("event") or meta, placed, ts
    return meta, [], None


def project_data(ts: str, url: str) -> dict | None:
    try:
        pp = page_props(archived(ts, url))
    except FetchError as e:
        log(f"  project {url}: {e}")
        return None
    data = (pp or {}).get("data")
    return data if isinstance(data, dict) and data.get("id") else None


def links_of(d: dict) -> list[str]:
    out = []
    for k in ("repoLink", "demoUrl", "ytVideoLink", "videoLink", "presentationLink"):
        v = (d.get(k) or "").strip()
        if v.startswith("http") and v not in out:
            out.append(v)
    return out


def build(slug: str, ev: dict | None, sub: dict, pdata: dict | None) -> Project:
    d = {**sub, **(pdata or {})}
    team = (d.get("team") or {}).get("slug") or (sub.get("team") or {}).get("slug")
    proj_slug = d.get("slug")
    url = (f"https://lablab.ai/event/{slug}/{team}/{proj_slug}" if team and proj_slug
           else f"https://lablab.ai/event/{slug}")
    desc = md_text(d.get("description"))
    tags = tech_names(d) or tech_names(sub)
    for c in d.get("categories") or []:
        name = ((c.get("submissionCategory") or {}).get("name") or "").strip().lower()
        if name and name not in tags:
            tags.append(name)
    return Project(
        id=f"{SOURCE}:{d.get('id') or f'{slug}/{team}/{proj_slug}'}",
        source=SOURCE,
        url=url,
        title=d["title"].strip(),
        hackathon=hackathon_of(slug, ev),
        tagline=md_text(d.get("shortDescription")),
        description=desc,
        tech=tags,
        links=links_of(d),
        prizes=[placement(d) or placement(sub)],
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the first N events")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()

    log("CDX: listing archived lablab.ai/event/ URLs")
    rows = cdx("lablab.ai/event/", matchType="prefix", collapse="urlkey", limit="500000")
    projects_by_event: dict[str, dict[tuple[str, str], tuple[str, str]]] = defaultdict(dict)
    events: set[str] = set()
    for ts, orig in rows:
        p = path_parts(orig)
        if not p or not p[0]:
            continue
        events.add(p[0])
        if len(p) == 3:
            projects_by_event[p[0]].setdefault((p[1], p[2].lower()), (ts, orig))
    slugs = sorted(events)[: args.limit] if args.limit else sorted(events)
    log(f"{len(rows)} archived URLs, {len(events)} events, "
        f"{sum(map(len, projects_by_event.values()))} archived project pages")

    with ThreadPoolExecutor(args.workers) as ex:
        scanned = dict(zip(slugs, ex.map(scan_event, slugs)))

    out: list[Project] = []
    positions: Counter = Counter()
    stats: dict[str, int] = {}

    def finish(slug: str) -> list[Project]:
        ev, placed, ts = scanned[slug]
        archived_projects = projects_by_event.get(slug, {})
        recs: list[Project] = []
        if placed:
            for sub in placed:
                team = (sub.get("team") or {}).get("slug")
                cap = archived_projects.get((team, (sub.get("slug") or "").lower()))
                pdata = project_data(*cap) if cap else None
                recs.append(build(slug, ev, sub, pdata))
            how = f"event page @{ts}"
        else:
            # Fall back to every archived project page of this event.
            for (team, _), cap in archived_projects.items():
                pdata = project_data(*cap)
                if pdata and placement(pdata):
                    recs.append(build(slug, ev or pdata.get("event"), pdata, None))
            how = f"{len(archived_projects)} archived project pages"
        log(f"{slug}: {len(recs)} winners ({how})")
        return recs

    with ThreadPoolExecutor(args.workers) as ex:
        for slug, recs in zip(slugs, ex.map(finish, slugs)):
            stats[slug] = len(recs)
            for r in recs:
                positions[r.prizes[0]] += 1
            out.extend(recs)

    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records; events with winners: {sum(1 for v in stats.values() if v)}/{len(stats)}")
    log(f"placements: {dict(positions)}")
    log("events without winners: " + ", ".join(s for s, v in stats.items() if not v))


if __name__ == "__main__":
    main()
