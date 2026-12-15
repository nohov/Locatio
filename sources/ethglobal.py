"""ETHGlobal showcase winners (finalists + sponsor prize winners).

Data route: ethglobal.com is a Next.js App Router site; every page embeds its
React Server Components payload in ``self.__next_f.push([1, "..."])`` scripts.

1. ``/showcase`` payload -> list of all events (slug, name, start/end).
2. ``/showcase?events=<slug>&page=N`` (33 cards/page) -> every project of the
   event with its prize list (sponsor logos only).
3. ``/showcase/<slug>-<uuid>`` for each project with >= 1 prize -> full record:
   description, how-it's-made, repo/demo links and named prizes with type
   (``finalist`` / ``tier`` / ``track`` / ``pool``).

A project is written when it holds at least one non-pool prize (finalist,
placed tier, or track win). Pool prizes are split among every qualifying
integration, so pool-only projects are not counted as winners. To save
requests, ``/events/<slug>/prizes`` is read once per event: cards whose prize
badges all belong to sponsors that offered only pool prizes are skipped
without fetching the project page.

Cloudflare challenges bursts (429 + ``cf-mitigated: challenge``), so the crawl
runs at ~0.8 requests/s and cools down for 5 minutes when challenged.

    python -m sources.ethglobal [--limit N] [--events slug,slug] [--workers 2]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "ethglobal"
BASE = "https://ethglobal.com"
HOST = "ethglobal.com"
PAGE_SIZE = 33
_PUSH = re.compile(r"\s*self\.__next_f\.push\((.*)\)\s*;?\s*$", re.S)
_REF = re.compile(r"^\$([0-9a-f]+)$")
_WS = re.compile(r"[ \t\r\f\v]+")
_NL = re.compile(r"\n\s*\n\s*")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def get(url: str) -> str:
    """fetch() with a long cool-down when Cloudflare starts challenging us."""
    for attempt in range(8):
        try:
            return fetch(url, impersonate=True)
        except FetchError as e:
            if e.status != 429 or attempt == 7:
                raise
            log(f"429 challenge on {url}; cooling down 5 min")
            time.sleep(300)
    raise AssertionError


def flight(url: str) -> str:
    """Concatenated RSC flight text embedded in an App Router page."""
    soup = BeautifulSoup(get(url), "lxml")
    out = []
    for sc in soup.find_all("script"):
        m = _PUSH.match(sc.string or "")
        if m:
            a = json.loads(m.group(1))
            if len(a) > 1 and isinstance(a[1], str):
                out.append(a[1])
    return "".join(out)


def text_rows(s: str) -> dict[str, str]:
    """Map RSC row id -> text for ``<id>:T<hexlen>,<text>`` rows (long strings)."""
    b = s.encode("utf-8")
    rows: dict[str, str] = {}
    i = 0
    while i < len(b):
        j = b.find(b":", i)
        if j < 0:
            break
        rid = b[i:j].decode("utf-8", "replace").strip()
        if b[j + 1:j + 2] == b"T":
            k = b.find(b",", j)
            n = int(b[j + 2:k], 16)
            rows[rid] = b[k + 1:k + 1 + n].decode("utf-8")
            i = k + 1 + n
        else:
            k = b.find(b"\n", j)
            i = len(b) if k < 0 else k + 1
    return rows


def objects_with(s: str, prefix: str, required: str):
    """Yield JSON objects in flight text starting with ``prefix`` that contain key ``required``."""
    dec = json.JSONDecoder()
    for m in re.finditer(re.escape(prefix), s):
        try:
            d, _ = dec.raw_decode(s, m.start())
        except ValueError:
            continue
        if isinstance(d, dict) and required in d:
            yield d


def resolve(v, rows: dict[str, str]):
    if not isinstance(v, str):
        return v
    m = _REF.match(v)
    if m:
        return rows.get(m.group(1))
    if v.startswith("$$"):
        return v[1:]
    return v


def clean(t: str | None) -> str | None:
    if not t:
        return None
    t = BeautifulSoup(t, "lxml").get_text(" ") if "<" in t and ">" in t else t
    t = _NL.sub("\n\n", _WS.sub(" ", t)).strip()
    return t or None


def day(ts: str | None) -> str | None:
    return ts[:10] if ts else None


def load_events() -> list[dict]:
    s = flight(BASE + "/showcase")
    evs: dict[str, dict] = {}
    for d in objects_with(s, '{"id":', "startTime"):
        if d.get("slug") and "endTime" in d:
            evs.setdefault(d["slug"], d)
    return list(evs.values())


def event_projects(slug: str) -> list[dict]:
    seen: dict[str, dict] = {}
    page = 1
    while True:
        s = flight(f"{BASE}/showcase?events={slug}&page={page}")
        cards = list(objects_with(s, '{"uuid":', "prizes"))
        new = 0
        for c in cards:
            if c["uuid"] not in seen:
                seen[c["uuid"]] = c
                new += 1
        if len(cards) < PAGE_SIZE or new == 0:
            return list(seen.values())
        page += 1


def pool_only_orgs(slug: str) -> set[str]:
    """Organization uuids whose every prize at this event is a pool prize."""
    try:
        s = flight(f"{BASE}/events/{slug}/prizes")
    except FetchError as e:
        log(f"{slug}: prizes page unavailable ({e}); fetching every prize card")
        return set()
    dec = json.JSONDecoder()
    org_of: dict[int, str] = {}
    types: dict[int, set[str]] = {}
    for m in re.finditer(r'\{"id":\d+,"uuid":"\w+","slug":', s):
        try:
            d, _ = dec.raw_decode(s, m.start())
        except ValueError:
            continue
        org = d.get("organization")
        if isinstance(org, dict) and org.get("uuid"):
            org_of[d["id"]] = org["uuid"]
        if "sponsorId" in d:
            types.setdefault(d["sponsorId"], set()).add(d.get("type") or "?")
    by_org: dict[str, set[str]] = {}
    for sid, ts in types.items():
        if sid in org_of:
            by_org.setdefault(org_of[sid], set()).update(ts)
    return {o for o, ts in by_org.items() if ts == {"pool"}}


def card_orgs(card: dict) -> set[str | None]:
    return {
        (((p.get("prize") or {}).get("sponsor") or {}).get("organization") or {}).get("uuid")
        for p in card.get("prizes") or []
    }


def prize_label(p: dict) -> str:
    prize = p.get("prize") or {}
    kind = prize.get("type")
    name = (p.get("name") or "").strip()
    if kind == "finalist":
        return name or "Finalist"
    sponsor = ((prize.get("sponsor") or {}).get("name") or "").strip()
    pname = (prize.get("name") or "").strip()
    label = f"{sponsor}: {pname}" if sponsor and pname else (pname or sponsor or name)
    if name and name != pname:
        label += f" ({name})"
    if p.get("poolPrize") or kind == "pool":
        label += " [pool prize]"
    return label


def fetch_project(card: dict, events: dict[str, dict]) -> Project | None:
    url = f"{BASE}/showcase/{card['slug']}-{card['uuid']}"
    try:
        s = flight(url)
    except FetchError as e:
        log("skip", url, e)
        return None
    d = next((o for o in objects_with(s, '{"uuid":"%s"' % card["uuid"], "howItsMade")), None)
    if d is None:
        log("no project object", url)
        return None
    prizes = d.get("prizes") or []
    if not any(not p.get("poolPrize") and (p.get("prize") or {}).get("type") != "pool" for p in prizes):
        return None
    rows = text_rows(s)
    desc = clean(resolve(d.get("description"), rows))
    how = clean(resolve(d.get("howItsMade"), rows))
    if how:
        desc = f"{desc}\n\nHow it's made: {how}" if desc else f"How it's made: {how}"
    links: list[str] = []
    for u in (d.get("url"), d.get("sourceCodeUrl"), (d.get("primaryRepository") or {}).get("url")):
        if u and u.startswith("http") and u not in links:
            links.append(u)
    yt = (d.get("video") or {}).get("youtubeId")
    if yt:
        links.append(f"https://www.youtube.com/watch?v={yt}")
    ev = d.get("event") or {}
    slug = ev.get("slug")
    meta = events.get(slug, {})
    hack = Hackathon(
        id=f"{SOURCE}:{slug}",
        name=ev.get("name") or meta.get("name") or slug,
        url=f"{BASE}/events/{slug}",
        start=day(meta.get("startTime") or ev.get("startTime")),
        end=day(meta.get("endTime")),
        organizer="ETHGlobal",
    )
    return Project(
        id=f"{SOURCE}:{card['uuid']}",
        source=SOURCE,
        url=url,
        title=(d.get("name") or card.get("name") or "").strip(),
        hackathon=hack,
        tagline=clean(resolve(d.get("tagline"), rows)),
        description=desc,
        tech=[],
        links=links,
        prizes=[prize_label(p) for p in prizes],
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max events to crawl")
    ap.add_argument("--events", help="comma-separated event slugs")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    set_interval(HOST, 1.2)

    events = load_events()
    log(f"{len(events)} events")
    if args.events:
        want = set(args.events.split(","))
        events = [e for e in events if e["slug"] in want]
    events.sort(key=lambda e: e.get("startTime") or "")
    if args.limit:
        events = events[-args.limit:]
    by_slug = {e["slug"]: e for e in events}

    def scan(e: dict) -> tuple[list[dict], set[str]]:
        ps = event_projects(e["slug"])
        return ps, (pool_only_orgs(e["slug"]) if any(p.get("prizes") for p in ps) else set())

    cards: list[dict] = []
    total = 0
    with ThreadPoolExecutor(args.workers) as ex:
        for e, (ps, pool) in zip(events, ex.map(scan, events)):
            won = [p for p in ps if p.get("prizes")]
            fetchable = [p for p in won if not card_orgs(p) <= pool]
            total += len(ps)
            log(f"{e['slug']}: {len(ps)} projects, {len(won)} with prizes, {len(fetchable)} not pool-only")
            cards.extend(fetchable)
    log(f"{total} showcase projects; fetching {len(cards)} project pages")

    out: list[Project] = []
    with ThreadPoolExecutor(args.workers) as ex:
        for i, p in enumerate(ex.map(lambda c: fetch_project(c, by_slug), cards), 1):
            if p:
                out.append(p)
            if i % 250 == 0:
                log(f"projects {i}/{len(cards)}, winners {len(out)}")
    out.sort(key=lambda p: (p.hackathon.start or "", p.id))
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records from {len(cards)} prize-holding projects")


if __name__ == "__main__":
    main()
