"""Devpost winning projects.

Stages (each resumable; intermediate output in ``data/work/devpost/``):

1. ``hackathons``: page ``/api/hackathons?status[]=ended`` (40/page) -> hackathons.jsonl
2. ``galleries``:  ``<sub>.devpost.com/project-gallery`` page 1 embeds a complete
   ``#challenge-winners-json-ld`` ItemList (every winner + award names, not just page 1).
   Without it, fall back to paging entries with the winner ribbon (winners are listed
   first, so paging stops at the first non-winner) -> galleries.jsonl (one line per
   hackathon, including zero-winner ones)
3. ``projects``:   ``devpost.com/software/<slug>`` for winners whose project text is not in the
   CC-BY Hugging Face dump (``sources/devpost_hf.py``; ``--fetch-all``: every winner): writeup,
   built-with, links, and per-hackathon prizes from the "Submitted to" block -> projects.jsonl.gz

``all`` runs the three stages and then writes ``data/raw/devpost-<YYYY>.jsonl.gz`` shards
(by hackathon end year; split into ``-<YYYY>a``, ``-<YYYY>b``... above ~80 MB, to stay under
GitHub's 100 MB file limit).

    python -m sources.devpost [--limit-hackathons N] [--spread] [--hackathon SUB ...]
                              [--stage all|hackathons|galleries|projects|write] [--workers K]
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import string
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup

from locatio import http
from locatio.schema import RAW_DIR, ROOT, Hackathon, Project, write_jsonl

SOURCE = "devpost"
WORK = ROOT / "data" / "work" / "devpost"
HACKATHONS = WORK / "hackathons.jsonl"
GALLERIES = WORK / "galleries.jsonl"
PROJECTS = WORK / "projects.jsonl.gz"
SHARD_MAX_BYTES = 80 * 2**20
LIST_API = "https://devpost.com/api/hackathons"
PER_PAGE = 40          # API maximum
LIST_MAX_AGE = 86400   # refresh the hackathon listing daily (new hackathons shift pages)
MAX_GALLERY_PAGES = 200


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- throttling
# locatio.http spaces requests per hostname, but galleries live on one subdomain per
# hackathon. This limiter spaces *live* requests across all devpost hosts; cache hits skip it.

class _Limiter:
    def __init__(self, interval: float):
        self.interval = interval
        self.lock = threading.Lock()
        self.next = 0.0

    def wait(self) -> None:
        with self.lock:
            delay = self.next - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self.next = time.monotonic() + self.interval


LIMIT = _Limiter(0.3)


def _cached(url: str, max_age: float | None) -> bool:
    key = json.dumps(["GET", url, None], sort_keys=True)  # same key as locatio.http.fetch
    try:
        mtime = http._cache_path(key).stat().st_mtime
    except FileNotFoundError:
        return False
    return max_age is None or time.time() - mtime < max_age


def get(url: str, params: dict | None = None, **kw) -> str:
    if params:
        url = url + ("&" if "?" in url else "?") + urlencode(params, doseq=True)
    if not _cached(url, kw.get("max_age")):
        LIMIT.wait()
    return http.fetch(url, **kw)


# --------------------------------------------------------------------------- helpers

_MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_DATE_RE = re.compile(
    r"(?P<m1>[A-Za-z]{3})\w*\.? (?P<d1>\d{1,2})(?:, (?P<y1>\d{4}))?"
    r"(?: ?- ?(?:(?P<m2>[A-Za-z]{3})\w*\.? )?(?P<d2>\d{1,2}), (?P<y2>\d{4}))?$"
)


def parse_dates(s: str | None) -> tuple[str | None, str | None]:
    """'Nov 10 - Dec 07, 2026' | 'Nov 11 - 30, 2026' | 'Oct 10, 2026' |
    'Dec 28, 2025 - Jan 05, 2026' -> (start, end) as YYYY-MM-DD."""
    if not s:
        return None, None
    m = _DATE_RE.match(s.strip())
    if not m:
        return None, None
    g = m.groupdict()
    m1 = _MONTHS.get(g["m1"].lower())
    if m1 is None:
        return None, None
    if g["d2"] is None:  # single day
        d = f"{g['y1']}-{m1:02d}-{int(g['d1']):02d}" if g["y1"] else None
        return d, d
    m2 = _MONTHS.get(g["m2"].lower()) if g["m2"] else m1
    if m2 is None:
        return None, None
    y2 = int(g["y2"])
    y1 = int(g["y1"]) if g["y1"] else (y2 - 1 if m1 > m2 else y2)
    return f"{y1}-{m1:02d}-{int(g['d1']):02d}", f"{y2}-{m2:02d}-{int(g['d2']):02d}"


def subdomain(url: str) -> str | None:
    host = (urlsplit(url).hostname or "").lower()
    if host.endswith(".devpost.com") and host.count(".") == 2:
        return host[: -len(".devpost.com")]
    return None


def clean(s: str | None) -> str | None:
    if s is None:
        return None
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def read_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    opener = gzip.open if path.suffix == ".gz" else open
    out = []
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:  # truncated tail from an interrupted run
                pass
    return out


def append_line(f, obj: dict) -> None:
    f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    f.flush()


# --------------------------------------------------------------------------- stage 1

def _hackathon_row(h: dict) -> dict | None:
    sub = subdomain(h.get("url") or "")
    if not sub:
        return None
    start, end = parse_dates(h.get("submission_period_dates"))
    return {
        "devpost_id": h.get("id"),
        "sub": sub,
        "name": clean(h.get("title")) or sub,
        "url": f"https://{sub}.devpost.com/",
        "gallery_url": h.get("submission_gallery_url") or f"https://{sub}.devpost.com/project-gallery",
        "dates": h.get("submission_period_dates"),
        "start": start,
        "end": end,
        "organizer": clean(h.get("organization_name")),
        "winners_announced": bool(h.get("winners_announced")),
        "registrations": h.get("registrations_count"),
        "themes": [t.get("name") for t in h.get("themes") or [] if t.get("name")],
    }


def stage_hackathons(max_pages: int | None = None) -> list[dict]:
    first = json.loads(get(LIST_API, {"status[]": "ended", "per_page": PER_PAGE, "page": 1},
                           max_age=LIST_MAX_AGE))
    total = first["meta"]["total_count"]
    pages = math.ceil(total / PER_PAGE)
    if max_pages:
        pages = min(pages, max_pages)
    log(f"[hackathons] {total} ended hackathons, {pages} pages")
    # Merge into the existing list so a partial (limited) listing never drops known hackathons.
    rows: dict[str, dict] = {h["sub"]: h for h in read_lines(HACKATHONS)}
    seen: set[str] = set()
    skipped = 0
    for page in range(1, pages + 1):
        d = first if page == 1 else json.loads(get(
            LIST_API, {"status[]": "ended", "per_page": PER_PAGE, "page": page}, max_age=LIST_MAX_AGE))
        for h in d.get("hackathons") or []:
            row = _hackathon_row(h)
            if row is None:
                skipped += 1
                continue
            if row["sub"] not in seen:
                seen.add(row["sub"])
                rows[row["sub"]] = row
        if page % 25 == 0:
            log(f"[hackathons] page {page}/{pages}: {len(seen)} hackathons")
        if not d.get("hackathons"):
            break
    WORK.mkdir(parents=True, exist_ok=True)
    tmp = HACKATHONS.with_name(HACKATHONS.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for row in rows.values():
            append_line(f, row)
    tmp.replace(HACKATHONS)
    log(f"[hackathons] wrote {len(rows)} -> {HACKATHONS} (skipped {skipped} without a devpost subdomain)")
    return list(rows.values())


# --------------------------------------------------------------------------- stage 2

_SLUG_RE = re.compile(r"devpost\.com/software/([^/?#\s]+)")


def _awards(raw: list[str], names: set[str]) -> list[str]:
    """'Winner, <prize> — <hackathon name>' -> prize names won at the hackathon in `names`."""
    mine = []
    for a in raw or []:
        prize, sep, hack = a.rpartition(" — ")
        if not sep:
            prize, hack = a, None
        prize = re.sub(r"^Winner,\s*", "", prize).strip()
        if prize and (hack is None or clean(hack) in names):
            mine.append(prize)
    return mine


def parse_gallery(html: str, names: set[str]) -> tuple[list[dict] | None, list[dict], bool]:
    """-> (ItemList winners or None if absent, page entries with 'winner' flag, has_next)."""
    s = BeautifulSoup(html, "lxml")
    ld_winners = None
    tag = s.select_one("#challenge-winners-json-ld")
    if tag and tag.string:
        try:
            ld = json.loads(tag.string)
        except json.JSONDecodeError:
            ld = None
        if ld is not None:
            names = names | {clean(re.sub(r"\s+winners$", "", ld.get("name") or ""))}
            ld_winners = []
            for el in ld.get("itemListElement") or []:
                m = _SLUG_RE.search(el.get("url") or "")
                if m:
                    ld_winners.append({"slug": m.group(1), "title": clean(el.get("name")),
                                       "awards": _awards(el.get("award"), names)})
    entries = []
    for item in s.select(".gallery-item"):
        a = item.select_one("a.link-to-software[href], a.software-entry-link[href]")
        m = _SLUG_RE.search(a["href"]) if a else None
        if not m:
            continue
        h5, tl = item.select_one("h5"), item.select_one("p.tagline")
        sid = item.get("data-software-id")
        entries.append({
            "slug": m.group(1),
            "software_id": int(sid) if sid and sid.isdigit() else None,
            "title": clean(h5.get_text(" ")) if h5 else None,
            "tagline": clean(tl.get_text(" ")) if tl else None,
            "winner": item.select_one('aside.entry-badge img[alt="Winner"]') is not None,
        })
    has_next = s.select_one('.pagination li.next_page:not(.unavailable) a[rel="next"]') is not None
    return ld_winners, entries, has_next


def crawl_gallery(h: dict) -> dict:
    names = {h["name"]}
    winners: list[dict] = []
    pages = 0
    error = None
    via = "itemlist"
    page = 1
    while page <= MAX_GALLERY_PAGES:
        try:
            html = get(h["gallery_url"], {"page": page})
        except http.FetchError as e:
            error = str(e.status)
            break
        pages += 1
        ld_winners, entries, has_next = parse_gallery(html, names)
        if page == 1 and ld_winners is not None:
            # Complete list; enrich with page-1 tagline / software id where present.
            seen = {e["slug"]: e for e in entries}
            for w in ld_winners:
                e = seen.get(w["slug"]) or {}
                winners.append({**w, "software_id": e.get("software_id"),
                                "title": w["title"] or e.get("title"), "tagline": e.get("tagline")})
            break
        via = "badges"
        done = False
        for e in entries:
            if not e.pop("winner"):
                done = True
                break
            winners.append({**e, "awards": []})
        if done or not entries or not has_next:
            break
        page += 1
    for w in winners:
        w["url"] = f"https://devpost.com/software/{w['slug']}"
    return {"sub": h["sub"], "pages": pages, "via": via if winners else None,
            "error": error, "winners": winners}


def stage_galleries(hacks: list[dict], workers: int) -> dict[str, dict]:
    done = {g["sub"]: g for g in read_lines(GALLERIES)}
    todo = [h for h in hacks if h["sub"] not in done]
    log(f"[galleries] {len(hacks)} hackathons, {len(hacks) - len(todo)} already done, {len(todo)} to crawl")
    WORK.mkdir(parents=True, exist_ok=True)
    with open(GALLERIES, "a", encoding="utf-8") as f, ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(crawl_gallery, h): h for h in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            g = fut.result()
            done[g["sub"]] = g
            append_line(f, g)
            if i % 50 == 0 or i == len(todo):
                nw = sum(len(done[h["sub"]]["winners"]) for h in hacks if h["sub"] in done)
                log(f"[galleries] {i}/{len(todo)} crawled; {nw} winners so far")
    return done


# --------------------------------------------------------------------------- stage 3

_VIDEO_RE = re.compile(r"(?:youtube(?:-nocookie)?\.com/embed/|player\.vimeo\.com/video/)([\w-]+)")


def parse_project(html: str) -> dict:
    s = BeautifulSoup(html, "lxml")
    out: dict = {}
    title = s.select_one("#app-title")
    out["title"] = clean(title.get_text(" ")) if title else None
    tagline = title.find_next_sibling("p") if title else None
    out["tagline"] = clean(tagline.get_text(" ")) if tagline else None
    left = s.select_one("#app-details-left")
    desc = None
    if left:
        body = [c for c in left.find_all(recursive=False)
                if c.get("id") not in ("gallery", "built-with") and "app-links" not in (c.get("class") or [])]
        for child in body:
            for tag in child.find_all(["script", "style"]):
                tag.decompose()
        full = clean(" ".join(c.get_text(" ") for c in body))
        # Drop template headings ("Inspiration", "What it does", ...). Some authors write
        # their text inside headings, so keep long ones, and keep everything if nothing else remains.
        for child in body:
            for h in child.find_all(re.compile(r"^h[1-6]$")):
                if len(h.get_text(" ", strip=True)) <= 60:
                    h.decompose()
        desc = clean(" ".join(c.get_text(" ") for c in body)) or full
    out["description"] = desc
    out["tech"] = list(dict.fromkeys(
        t for t in (clean(x.get_text(" ")) for x in s.select("#built-with .cp-tag")) if t))
    links = [a["href"] for a in s.select(".app-links a[href]") if a["href"].startswith("http")]
    for fr in s.select("#gallery iframe[src]"):
        m = _VIDEO_RE.search(fr["src"])
        if m:
            links.append(f"https://www.youtube.com/watch?v={m.group(1)}" if "youtube" in fr["src"]
                         else f"https://vimeo.com/{m.group(1)}")
    out["links"] = list(dict.fromkeys(links))
    subs: dict[str, list[str]] = {}
    for li in s.select("#submissions ul.software-list-with-thumbnail > li"):
        a = li.select_one(".software-list-content a[href]") or li.select_one("a[href]")
        sub = subdomain(a["href"]) if a else None
        if not sub:
            continue
        prizes = []
        for p in li.select(".software-list-content ul li"):
            if p.select_one(".winner"):
                lab = p.select_one(".winner")
                lab.extract()
                prizes.append(clean(p.get_text(" ")) or "Winner")
        subs[sub] = prizes
    out["submissions"] = subs
    return out


def fetch_project(slug: str) -> dict:
    try:
        html = get(f"https://devpost.com/software/{slug}")
    except http.FetchError as e:
        return {"slug": slug, "error": str(e.status)}
    d = parse_project(html)
    d["slug"] = slug
    d["error"] = None
    return d


def project_slugs_to_fetch(winners: list[dict], dump_slugs: set[str], fetch_all: bool) -> list[str]:
    """Slugs needing a project page: not in the dump, or the gallery gave no prize names
    (badge fallback), or the page is already cached (free, and cleaner than the dump)."""
    need: dict[str, bool] = {}
    for w in winners:
        s = w["slug"]
        need[s] = need.get(s, False) or fetch_all or s not in dump_slugs or not w.get("awards")
    return [s for s, n in need.items() if n or _cached(f"https://devpost.com/software/{s}", None)]


def stage_projects(winners: list[dict], workers: int, dump_slugs: set[str], fetch_all: bool) -> dict[str, dict]:
    done = {p["slug"]: p for p in read_lines(PROJECTS)}
    wanted = project_slugs_to_fetch(winners, dump_slugs, fetch_all)
    todo = [s for s in wanted if s not in done]
    n_slugs = len({w["slug"] for w in winners})
    log(f"[projects] {n_slugs} winner projects, {n_slugs - len(wanted)} covered by the dump, "
        f"{len(wanted) - len(todo)} already parsed, {len(todo)} to fetch")
    WORK.mkdir(parents=True, exist_ok=True)
    with gzip.open(PROJECTS, "at", encoding="utf-8") as f, ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(fetch_project, s) for s in todo]
        for i, fut in enumerate(as_completed(futs), 1):
            p = fut.result()
            done[p["slug"]] = p
            append_line(f, p)
            if i % 100 == 0 or i == len(todo):
                log(f"[projects] {i}/{len(todo)} fetched")
    return done


# --------------------------------------------------------------------------- output

def build_records(hacks: list[dict], galleries: dict[str, dict], projects: dict[str, dict],
                  dump: dict[str, dict]):
    """One record per gallery winner. Prizes: gallery JSON-LD awards, else the project page's
    "Submitted to" block. Text: project page if fetched, else the dump record for the slug."""
    for h in hacks:
        g = galleries.get(h["sub"])
        if not g:
            continue
        hk = Hackathon(id=f"{SOURCE}:{h['sub']}", name=h["name"], url=h["url"],
                       start=h["start"], end=h["end"], organizer=h["organizer"])
        for w in g["winners"]:
            p = projects.get(w["slug"])
            page = p if p and not p.get("error") else {}
            d = dump.get(w["slug"]) or {}

            def pick(key):
                return page.get(key) or d.get(key)

            prizes = w.get("awards") or (page.get("submissions") or {}).get(h["sub"]) or []
            yield Project(
                id=f"{SOURCE}:{w['slug']}", source=SOURCE, url=w["url"],
                title=w.get("title") or pick("title") or w["slug"],
                hackathon=hk, tagline=w.get("tagline") or pick("tagline"),
                description=pick("description"),
                tech=[t.lower() for t in pick("tech") or []],
                links=list(pick("links") or []),
                prizes=list(dict.fromkeys(prizes)),
            )


def write_shards(projects, out_dir: Path = RAW_DIR, max_bytes: int = SHARD_MAX_BYTES) -> dict[Path, int]:
    """Write records to ``devpost-<YYYY>.jsonl.gz`` by hackathon end year ("unknown" if absent),
    splitting a year into ``<YYYY>a``, ``<YYYY>b``... while any part exceeds ``max_bytes``.
    Removes the legacy ``devpost.jsonl.gz`` and stale shards. Returns {path: record count}."""
    by_year: dict[str, dict[tuple[str, str], Project]] = {}
    for p in projects:
        year = (p.hackathon.end or p.hackathon.start or "")[:4]
        by_year.setdefault(year if year.isdigit() else "unknown", {}).setdefault(p.key, p)
    written: dict[Path, int] = {}
    for year, recs in sorted(by_year.items()):
        recs = list(recs.values())  # deduplicated up front: a split never separates duplicates
        parts = 1
        while True:
            n = len(recs)
            paths = [out_dir / (f"{SOURCE}-{year}.jsonl.gz" if parts == 1
                                else f"{SOURCE}-{year}{string.ascii_lowercase[i]}.jsonl.gz")
                     for i in range(parts)]
            counts = {path: write_jsonl(path, recs[i * n // parts:(i + 1) * n // parts])
                      for i, path in enumerate(paths)}
            biggest = max(path.stat().st_size for path in paths)
            if biggest <= max_bytes or parts >= min(len(recs), 26):
                break
            for path in paths:
                path.unlink()
            parts = min(max(parts + 1, math.ceil(parts * biggest / max_bytes)), 26)
        written.update(counts)
    for path in [out_dir / f"{SOURCE}.jsonl.gz", *out_dir.glob(f"{SOURCE}-*.jsonl.gz")]:
        if path.exists() and path not in written:
            path.unlink()
    return written


def select(hacks: list[dict], args) -> list[dict]:
    if args.hackathon:
        by = {h["sub"]: h for h in hacks}
        missing = [s for s in args.hackathon if s not in by]
        if missing:
            log(f"[select] not in hackathon list: {missing}")
        sel = [by[s] for s in args.hackathon if s in by]
    else:
        sel = hacks
        if args.announced_only:
            sel = [h for h in sel if h["winners_announced"]]
    n = args.limit_hackathons
    if n and n < len(sel) and not args.hackathon:
        sel = [sel[round(i * (len(sel) - 1) / max(n - 1, 1))] for i in range(n)] if args.spread else sel[:n]
    return sel


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=["all", "hackathons", "galleries", "projects", "write"], default="all")
    ap.add_argument("--limit-hackathons", type=int)
    ap.add_argument("--spread", action="store_true",
                    help="with --limit-hackathons: pick evenly spaced hackathons across the list (mixed eras)")
    ap.add_argument("--hackathon", action="append", metavar="SUB",
                    help="only this hackathon subdomain (repeatable), e.g. treehacks-2024")
    ap.add_argument("--announced-only", action="store_true",
                    help="skip hackathons whose winners_announced flag is false (flag is unreliable)")
    ap.add_argument("--fetch-all", action="store_true",
                    help="fetch every winner's project page, even when the devpost_hf dump has its text")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--interval", type=float, default=0.3,
                    help="seconds between live requests across all devpost hosts")
    args = ap.parse_args(argv)

    LIMIT.interval = args.interval
    http.set_interval("devpost.com", args.interval)

    stages = ["hackathons", "galleries", "projects", "write"] if args.stage == "all" else [args.stage]

    if "hackathons" in stages or not HACKATHONS.exists():
        max_pages = None
        if args.limit_hackathons and not args.spread and not args.hackathon and not args.announced_only:
            max_pages = math.ceil(args.limit_hackathons / PER_PAGE)
        hacks = stage_hackathons(max_pages)
    else:
        hacks = read_lines(HACKATHONS)
    sel = select(hacks, args)
    for h in sel:
        http.set_interval(f"{h['sub']}.devpost.com", args.interval)
    if args.stage == "hackathons":
        return

    if "galleries" in stages:
        galleries = stage_galleries(sel, args.workers)
    else:
        galleries = {g["sub"]: g for g in read_lines(GALLERIES)}
    if args.stage == "galleries":
        return

    # The raw output always covers every hackathon crawled so far, not just this run's selection.
    all_galleries = {g["sub"]: g for g in read_lines(GALLERIES)} | galleries
    # Project text from the CC-BY Hugging Face dump (all ~101k dumped projects, winners or not).
    # Imported here: sources.devpost_hf imports this module.
    from sources.devpost_hf import load_dump_text
    dump = load_dump_text({w["slug"] for g in all_galleries.values() for w in g["winners"]})
    log(f"[dump] text for {len(dump)} gallery-winner slugs")
    winners = [w for h in sel for w in (galleries.get(h["sub"]) or {}).get("winners", [])]
    if "projects" in stages:
        projects = stage_projects(winners, args.workers, set(dump), args.fetch_all)
    else:
        projects = {p["slug"]: p for p in read_lines(PROJECTS)}
    if args.stage == "projects":
        return

    shards = write_shards(build_records(hacks, all_galleries, projects, dump))
    log(f"[write] {sum(shards.values())} records -> {len(shards)} shards in {RAW_DIR}")


if __name__ == "__main__":
    main()
