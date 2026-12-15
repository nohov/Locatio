"""Devpost winners from the public Hugging Face dump ``xenosaac/alphahack-devpost`` (CC BY 4.0).

Backfill for ``sources/devpost.py``: same platform, same ids (``devpost:<software slug>``,
hackathon ``devpost:<subdomain>``), so ``read_all()`` merges the two by (id, hackathon.id).

Stages:

1. ``download``: ``events/events.jsonl`` and ``projects/projects_00..09.jsonl`` (~0.95 GB) from
   ``https://huggingface.co/datasets/<repo>/resolve/<revision>/<path>`` into
   ``data/work/devpost_hf/`` (gitignored). Resumes partial files with HTTP Range; a file whose
   size matches the Hub listing is skipped.
2. ``write``: stream the project rows, keep winners (``is_winner`` or a non-empty
   ``prizes_won``) at hackathons whose gallery the live crawler has *not* read
   (``data/work/devpost/galleries.jsonl``; the crawler's gallery winners list is authoritative),
   map to ``Project`` and write ``data/raw/devpost_hf-<YYYY>.jsonl.gz`` shards by hackathon end
   year (``-unknown`` without a date; ``-<YYYY>a``, ``-<YYYY>b``... above 80 MB).

``load_dump_text()`` gives the live crawler the dump's cleaned writeups by project slug.

    python -m sources.devpost_hf [--stage all|download|write] [--limit N]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import string
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterable
from urllib.parse import urlsplit

import requests

from locatio import http
from locatio.http import UA
from locatio.schema import RAW_DIR, ROOT, Hackathon, Project, write_jsonl
from sources import devpost

SOURCE = "devpost"          # records are Devpost records; only the shard names say "devpost_hf"
SHARD = "devpost_hf"
REPO = "xenosaac/alphahack-devpost"
REVISION = "31afb9462dc9cf92076b4bb25c7f17997422ffdb"   # dataset commit used (2026-04-30)
HF = "https://huggingface.co"
WORK = ROOT / "data" / "work" / "devpost_hf"
CRAWLER_HACKATHONS = ROOT / "data" / "work" / "devpost" / "hackathons.jsonl"
CRAWLER_GALLERIES = ROOT / "data" / "work" / "devpost" / "galleries.jsonl"
FILES = ["events/events.jsonl"] + [f"projects/projects_{i:02d}.jsonl" for i in range(10)]
SHARD_MAX_BYTES = 80 * 2**20


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- download

def stage_download() -> None:
    session = requests.Session()
    session.headers["User-Agent"] = UA
    tree = session.get(f"{HF}/api/datasets/{REPO}/tree/{REVISION}?recursive=true", timeout=60)
    tree.raise_for_status()
    sizes = {f["path"]: f["size"] for f in tree.json() if f["type"] == "file"}
    for rel in FILES:
        dest = WORK / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        want = sizes[rel]
        have = dest.stat().st_size if dest.exists() else 0
        if have == want:
            continue
        if have > want:
            dest.unlink()
            have = 0
        log(f"[download] {rel}: {have:,} -> {want:,} bytes")
        headers = {"Range": f"bytes={have}-"} if have else {}
        with session.get(f"{HF}/datasets/{REPO}/resolve/{REVISION}/{rel}", headers=headers,
                         stream=True, timeout=120) as r:
            r.raise_for_status()
            mode = "ab" if have and r.status_code == 206 else "wb"
            with open(dest, mode) as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        if dest.stat().st_size != want:
            raise RuntimeError(f"{rel}: got {dest.stat().st_size:,} bytes, expected {want:,}")


# --------------------------------------------------------------------------- hackathon metadata

def load_listing() -> dict[str, dict]:
    """Devpost hackathon listing rows by subdomain (name, url, start, end, organizer).

    The dump's events carry no usable dates (4 of 6,912 winning events), so dates come from
    Devpost's public listing: the live crawler's ``data/work/devpost/hackathons.jsonl`` when it
    exists, else the same ``/api/hackathons`` pages through the shared HTTP cache. Using the
    crawler's rows also gives both sources identical ``Hackathon`` metadata for one id."""
    if CRAWLER_HACKATHONS.exists():
        return {h["sub"]: h for h in devpost.read_lines(CRAWLER_HACKATHONS)}
    params = {"status[]": "ended", "per_page": devpost.PER_PAGE}
    first = json.loads(devpost.get(devpost.LIST_API, params | {"page": 1}))
    pages = math.ceil(first["meta"]["total_count"] / devpost.PER_PAGE)
    rows: dict[str, dict] = {}
    for page in range(1, pages + 1):
        d = first if page == 1 else json.loads(devpost.get(devpost.LIST_API, params | {"page": page}))
        for h in d.get("hackathons") or []:
            row = devpost._hackathon_row(h)
            if row:
                rows.setdefault(row["sub"], row)
        if not d.get("hackathons"):
            break
    log(f"[listing] {len(rows)} hackathons from {devpost.LIST_API}")
    return rows


def load_events() -> dict[str, dict]:
    with open(WORK / "events" / "events.jsonl", encoding="utf-8") as f:
        return {e["event_id"]: e for e in map(json.loads, f)}


def _norm(s: str | None) -> str:
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


def hackathon_for(sub: str, scraped: str, listing: dict[str, dict], events: dict[str, dict]) -> Hackathon:
    """Hackathon for a dump event crawled on ``scraped`` (YYYY-MM-DD).

    Devpost reuses subdomains: after the dump was crawled, ``openai`` and ``kiroween`` became
    2026 hackathons and their 2025 editions moved to ``openai2025`` / ``kiroween-2025``. When the
    listing row for ``sub`` starts after the crawl, the edition is looked up by name among the
    listing rows whose subdomain extends ``sub``; failing that, the dump's own event metadata
    (no dates) is used under the dump's subdomain."""
    h, e = listing.get(sub), events.get(sub) or {}
    if h and (h["start"] or "") > scraped:
        name = _norm(e.get("event_name"))
        moved = [x for x in listing.values() if x["sub"] != sub and x["sub"].startswith(sub)
                 and _norm(x["name"]) == name and (x["start"] or "") <= scraped]
        h = moved[0] if len(moved) == 1 else None
    if h:
        return Hackathon(id=f"{SOURCE}:{h['sub']}", name=h["name"], url=h["url"], start=h["start"],
                         end=h["end"], organizer=h["organizer"])
    return Hackathon(id=f"{SOURCE}:{sub}", name=devpost.clean(e.get("event_name")) or sub,
                     url=f"https://{sub}.devpost.com/", start=(e.get("start_date") or "")[:10] or None,
                     end=(e.get("end_date") or "")[:10] or None,
                     organizer=devpost.clean(e.get("host_institution")))


# --------------------------------------------------------------------------- dump rows

def iter_rows():
    for rel in FILES[1:]:
        with open(WORK / rel, encoding="utf-8") as f:
            for line in f:
                yield json.loads(line)


def slug_of(url: str) -> str:
    path = urlsplit(url).path
    if not path.startswith("/software/"):
        raise ValueError(f"not a devpost software url: {url}")
    return path[len("/software/"):].strip("/")


_HEADINGS = re.compile(
    r"(?:Inspiration|What it does|How (?:we|I) built it|Challenges (?:we|I) ran into"
    r"|Accomplishments that (?:we['’]re|I['’]m) proud of|What (?:we|I) learned)"
    r"(?=[^\sa-z])")   # glued to the next word ("InspirationUniversity"), not "Inspiration came"


def clean_description(text: str | None, title: str, tags: list[str]) -> str | None:
    """The dump's ``full_description`` is the writeup's text with no separators between
    elements: template headings run into the next sentence and the "Built With" tags and
    "Try it out" links are appended. Drop those (as the crawler does), keep the rest."""
    if not text:
        return None
    i = text.rfind("Built With")
    if i >= 0 and text[i + 10:].startswith("".join(tags)):
        text = text[:i]
    else:
        i = text.rfind("Try it out")
        if i >= 0 and not re.search(r"\s", text[i + 10:]):
            text = text[:i]
    text = re.sub(r"What['’]s next for " + re.escape(title), " ", text)
    text = _HEADINGS.sub(" ", text)
    return devpost.clean(text)


def dump_links(r: dict) -> list[str]:
    out = []
    for key in ("github_url", "live_demo_url", "demo_video_url"):
        url = r.get(key)
        if not url:
            continue
        m = devpost._VIDEO_RE.search(url)
        if m:
            url = (f"https://www.youtube.com/watch?v={m.group(1)}" if "youtube" in url
                   else f"https://vimeo.com/{m.group(1)}")
        out.append(url)
    return list(dict.fromkeys(out))


def dump_text(r: dict) -> dict:
    """Cleaned text fields of one dump row."""
    tags = list(dict.fromkeys(t.lower() for t in r.get("tech_tags") or []))
    return {"description": clean_description(r.get("full_description"), r["title"], tags),
            "tech": tags, "links": dump_links(r), "tagline": devpost.clean(r.get("tagline"))}


def load_dump_text(slugs: Iterable[str] | None = None) -> dict[str, dict]:
    """``{slug: {"description", "tech", "links", "tagline"}}`` for every project in the dump
    (winners or not; ~101k slugs), or only for ``slugs`` when given. Text is cleaned as in the
    write stage: ``description`` is plain text or None, ``tech`` lowercased, ``links`` are
    repo / demo / watch-URL video links. A project's rows under several events share one
    project page, so the first row is used. Needs the download stage (``data/work/devpost_hf``)."""
    want = set(slugs) if slugs is not None else None
    out: dict[str, dict] = {}
    for r in iter_rows():
        slug = slug_of(r["source_url"])
        if slug not in out and (want is None or slug in want):
            out[slug] = dump_text(r)
    return out


def covered_subs() -> set[str] | None:
    """Subdomains whose project gallery the live crawler has read without error
    (``data/work/devpost/galleries.jsonl``, read-only), or None if that file does not exist."""
    if not CRAWLER_GALLERIES.exists():
        return None
    return {g["sub"] for g in devpost.read_lines(CRAWLER_GALLERIES) if not g.get("error")}


# --------------------------------------------------------------------------- write

def build_records(limit: int | None, workers: int):
    """Yield Project records for the dump's winners at hackathons the live crawler has not covered.

    Hackathons whose gallery is in the crawler's ``galleries.jsonl`` are skipped: the gallery's
    winners list is authoritative and ``sources/devpost.py`` writes those records.

    ``is_winner`` / ``prizes_won`` are read from the project page, so they are per *project*,
    not per event: a project submitted to several events is flagged a winner in every one of
    its rows, and ``prize_name`` is always the bare label "Winner". Slugs with a single dump row
    are taken as they are unless the page is already in the shared HTTP cache (fetched by the
    live crawler; no request). Slugs with several rows are always checked against the live
    project page (``devpost.com/software/<slug>``, the crawler's parser). A checked slug keeps
    only the events listed on its page with a "Winner" label, with their real prize names and
    the page's writeup."""
    rows_by_slug: dict[str, list[dict]] = {}
    for r in iter_rows():
        if r["is_winner"] or r["prizes_won"]:
            rows_by_slug.setdefault(slug_of(r["source_url"]), []).append(r)
    slugs = list(rows_by_slug)[:limit] if limit else list(rows_by_slug)

    listing, events = load_listing(), load_events()
    scraped: dict[str, str] = {}
    for rows in rows_by_slug.values():
        for r in rows:
            day = r["scrape_timestamp"][:10]
            scraped[r["event_id"]] = max(scraped.get(r["event_id"], day), day)
    hacks = {sub: hackathon_for(sub, day, listing, events) for sub, day in scraped.items()}

    covered = covered_subs()
    if covered is None:
        log(f"[write] WARNING: {CRAWLER_GALLERIES} missing; keeping dump winners at every hackathon")
        covered = set()
    todo = {s: [r for r in rows_by_slug[s] if hacks[r["event_id"]].id[len(SOURCE) + 1:] not in covered]
            for s in slugs}
    todo = {s: rows for s, rows in todo.items() if rows}
    n_all = sum(len(rows_by_slug[s]) for s in slugs)
    n_todo = sum(map(len, todo.values()))
    # A slug with several dump rows needs its page even if only one row is left: the win may be elsewhere.
    check = [s for s in todo if len(rows_by_slug[s]) > 1
             or devpost._cached(f"https://devpost.com/software/{s}", None)]
    log(f"[write] {n_all} winner rows, {len(slugs)} slugs; {n_all - n_todo} rows at {len(covered)} "
        f"crawler-covered hackathons skipped; {n_todo} rows left; checking {len(check)} multi-event "
        f"or cached slugs on devpost.com")
    live: dict[str, dict] = {}
    with ThreadPoolExecutor(workers) as pool:
        for n, p in enumerate(pool.map(devpost.fetch_project, check), 1):
            live[p["slug"]] = p
            if n % 200 == 0:
                log(f"[verify] {n}/{len(check)}")

    stats = {"rows": n_todo, "kept": 0, "dropped_not_won_here": 0, "dropped_page_error": 0}
    for slug, rows in todo.items():
        p = live.get(slug)
        for r in rows:
            hk = hacks[r["event_id"]]
            base = dict(id=f"{SOURCE}:{slug}", source=SOURCE, url=f"https://devpost.com/software/{slug}",
                        hackathon=hk)
            if p is None:   # unchecked single dump row: trust the dump
                rec = Project(**base, title=devpost.clean(r["title"]) or slug, **dump_text(r),
                              prizes=["Winner"], fetched_at=r["scrape_timestamp"][:19])
            elif p.get("error"):
                stats["dropped_page_error"] += 1
                continue
            else:
                prizes = (p.get("submissions") or {}).get(hk.id[len(SOURCE) + 1:])
                if not prizes:
                    stats["dropped_not_won_here"] += 1
                    continue
                rec = Project(**base, title=p.get("title") or devpost.clean(r["title"]) or slug,
                              tagline=p.get("tagline") or devpost.clean(r.get("tagline")),
                              description=p.get("description"),
                              tech=[t.lower() for t in p.get("tech") or []],
                              links=p.get("links") or [], prizes=list(dict.fromkeys(prizes)))
            stats["kept"] += 1
            yield rec
    log(f"[write] {stats}")


def write_shards(projects, out_dir: Path = RAW_DIR, max_bytes: int = SHARD_MAX_BYTES) -> dict[Path, int]:
    """``devpost_hf-<YYYY>.jsonl.gz`` by hackathon end year (start year, else "unknown"); a year
    whose file would exceed ``max_bytes`` is split evenly into ``-<YYYY>a``, ``-<YYYY>b``...
    Stale ``devpost_hf-*`` shards from earlier runs are removed."""
    by_year: dict[str, dict[tuple[str, str], Project]] = {}
    for p in projects:
        year = (p.hackathon.end or p.hackathon.start or "")[:4]
        by_year.setdefault(year if year.isdigit() else "unknown", {}).setdefault(p.key, p)
    written: dict[Path, int] = {}
    for year, recs in sorted(by_year.items()):
        recs = list(recs.values())
        parts = 1
        while True:
            n = len(recs)
            paths = [out_dir / (f"{SHARD}-{year}.jsonl.gz" if parts == 1
                                else f"{SHARD}-{year}{string.ascii_lowercase[i]}.jsonl.gz")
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
    for path in out_dir.glob(f"{SHARD}-*.jsonl.gz"):
        if path not in written:
            path.unlink()
    return written


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=["all", "download", "write"], default="all")
    ap.add_argument("--limit", type=int, help="only the first N winning project slugs")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--interval", type=float, default=1.0,
                    help="seconds between live devpost.com requests (the live crawler also runs)")
    args = ap.parse_args(argv)
    devpost.LIMIT.interval = args.interval
    http.set_interval("devpost.com", args.interval)
    if args.stage in ("all", "download"):
        stage_download()
    if args.stage in ("all", "write"):
        shards = write_shards(build_records(args.limit, args.workers))
        log(f"[write] {sum(shards.values())} records -> {len(shards)} shards in {RAW_DIR}")


if __name__ == "__main__":
    main()
