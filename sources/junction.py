"""Junction (hackjunction.com) winners and finalists, recovered from public archives.

Junction's own galleries are gone or closed:
- ``app.hackjunction.com`` / ``projects.hackjunction.com`` (JunctionApp, 2019-2023) no longer resolve;
- ``eu.junctionplatform.com`` (JunctionApp, 2024) times out;
- the 2025+ platform ``hackjunction.app`` answers ``event.getFinalists`` with 401 (login required),
  and has no public project gallery.

So this scraper reads what the Internet Archive captured:

1. JunctionApp public API JSON (``/api/events/public/<slug>`` and ``/api/projects/<slug>``) on both
   JunctionApp hosts: an event's ``finalists`` list joined with its public project gallery.
2. hackjunction.com ``/past-projects`` (2025 site): "see the winning project" links into the
   archived gallery -> challenge winner (challenge taken from the project's own data).
3. Official winner announcements with names only (no project writeups survive):
   live.hackjunction.com/winners (Junction 2018), "The winners of Junction 2019" and
   "the winners of Solve the SDGs" (blog.hackjunction.com, 2019/2020).

Usage: python -m sources.junction [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "junction"
WB = "web.archive.org"
CDX = f"https://{WB}/cdx/search/cdx"
API_HOSTS = ["app.hackjunction.com", "eu.junctionplatform.com"]
PAST_PROJECTS = "hackjunction.com/past-projects"
LIVE_2018 = ("20190112162425", "https://live.hackjunction.com/winners/")
BLOG_2019 = ("20191219094110", "https://blog.hackjunction.com/the-winners-of-junction-2019-de539036dc3f?gi=75e90a21cfec")
BLOG_SDGS = ("20220814113658", "https://blog.hackjunction.com/a-hackathon-for-a-better-world-the-winners-"
                                "of-solve-the-sdgs-ab6d216df4d9?gi=b70daca64d12")

set_interval(WB, 1.5)


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def wb_fetch(url: str, **kw) -> str:
    for attempt in range(6):
        try:
            return fetch(url, **kw)
        except FetchError as e:
            if e.status not in (None, 429) or attempt == 5:
                raise
            log(f"  archive throttled ({e.status}); cooling down")
            time.sleep(90 * (attempt + 1))
    raise AssertionError


def cdx(url: str, **params) -> list[tuple[str, str]]:
    q = {"url": url, "fl": "timestamp,original", "filter": "statuscode:200", **params}
    return [tuple(l.split(" ")) for l in wb_fetch(CDX, params=q, timeout=300).splitlines() if l.strip()]


def archived(ts: str, url: str) -> str:
    """Raw capture. Captures without a charset header come back latin-1-decoded; undo that."""
    body = wb_fetch(f"https://{WB}/web/{ts}id_/{url}", timeout=120)
    try:
        return body.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return body


def snapshot_url(ts: str, url: str) -> str:
    return f"https://{WB}/web/{ts}/{url}"


def clean(s: str | None) -> str | None:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s or None


_MD_SUBS = [
    (re.compile(r"!\[[^\]]*\]\([^)]*\)"), " "),
    (re.compile(r"\[([^\]]*)\]\([^)]*\)"), r"\1"),
    (re.compile(r"<[^>]+>"), " "),
    (re.compile(r"^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+", re.M), ""),
    (re.compile(r"(\*\*|__|`|~~)"), ""),
]


def md_text(s: str | None) -> str | None:
    if not s:
        return None
    for rx, rep in _MD_SUBS:
        s = rx.sub(rep, s)
    return clean(s)


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def date(iso: str | None) -> str | None:
    return iso[:10] if iso else None


# ------------------------------------------------------------------ JunctionApp API

def latest_captures(host: str) -> dict[str, tuple[str, str]]:
    """path -> newest (timestamp, original) for every archived /api/ URL on one host."""
    out: dict[str, tuple[str, str]] = {}
    for ts, orig in cdx(f"{host}/api/", matchType="prefix"):
        path = re.sub(r"^https?://[^/]+", "", orig.split("?")[0])
        if path not in out or ts > out[path][0]:
            out[path] = (ts, orig)
    return out


def api_project(host: str, slug: str, p: dict, ev: dict, prizes: list[str]) -> Project:
    challenges = {c.get("slug"): c for c in ev.get("challenges") or []}
    links = []
    for k in ("source", "demo", "video"):
        v = (p.get(k) or "").strip()
        if v.startswith("http") and v not in links:
            links.append(v)
    tech = []
    for t in p.get("technologies") or []:
        t = t.strip().lower()
        if t and t not in tech:
            tech.append(t)
    for c in p.get("challenges") or []:
        name = (challenges.get(c) or {}).get("name")
        if name and name.lower() not in tech:
            tech.append(f"challenge: {name.lower()}")
    return Project(
        id=f"{SOURCE}:{p['_id']}",
        source=SOURCE,
        url=f"https://{host}/projects/{slug}/view/{p['_id']}",
        title=p["name"].strip(),
        hackathon=Hackathon(
            id=f"{SOURCE}:{slug}", name=ev.get("name") or slug,
            url=f"https://{host}/events/{slug}",
            start=date(ev.get("startTime")), end=date(ev.get("endTime")), organizer="Junction"),
        tagline=clean(p.get("punchline")),
        description=md_text(p.get("description")),
        tech=tech,
        links=links,
        prizes=prizes,
    )


def challenge_winner_ids() -> dict[str, str]:
    """Project id -> slug of the event, from 'see the winning project' links on /past-projects."""
    out: dict[str, str] = {}
    for ts, orig in cdx(PAST_PROJECTS):
        soup = BeautifulSoup(archived(ts, orig), "lxml")
        for a in soup.find_all("a", href=re.compile(r"/projects/[^/]+/view/[0-9a-f]{24}")):
            m = re.search(r"/projects/([^/]+)/view/([0-9a-f]{24})", a["href"])
            out[m.group(2)] = m.group(1)
    return out


def from_api() -> list[Project]:
    winners_by_id = challenge_winner_ids()
    out: list[Project] = []
    for host in API_HOSTS:
        caps = latest_captures(host)
        for path, (ts, orig) in sorted(caps.items()):
            m = re.fullmatch(r"/api/events/public/([^/]+)", path)
            if not m:
                continue
            slug = m.group(1)
            ev = json.loads(archived(ts, orig))
            finalists = set(ev.get("finalists") or [])
            gallery_cap = caps.get(f"/api/projects/{slug}")
            projects = json.loads(archived(*gallery_cap)) if gallery_cap else []
            by_id = {p["_id"]: p for p in projects}
            # Finalists missing from the gallery capture may have their own /id/<id> capture.
            for pid in finalists - by_id.keys():
                cap = caps.get(f"/api/projects/id/{pid}")
                if cap:
                    by_id[pid] = json.loads(archived(*cap))
            challenges = {c.get("slug"): c for c in ev.get("challenges") or []}
            n = 0
            for pid, p in by_id.items():
                prizes = []
                if pid in finalists:
                    prizes.append("Finalist")
                if winners_by_id.get(pid) == slug:
                    for c in p.get("challenges") or [None]:
                        ch = challenges.get(c) or {}
                        prizes.append("Challenge winner" + (f": {ch['name']} ({ch.get('partner')})" if ch else ""))
                for a in p.get("achievements") or []:
                    prizes.append(str(a.get("name") or a) if isinstance(a, dict) else str(a))
                if prizes:
                    out.append(api_project(host, slug, p, ev, prizes))
                    n += 1
            missing = finalists - by_id.keys()
            log(f"{host} {slug}: {len(finalists)} finalists, {len(projects)} gallery projects -> {n} records"
                + (f" ({len(missing)} finalists not archived)" if missing else ""))
    return out


# ------------------------------------------------------------------ announcements (names only)

class NameOnly:
    """Collects title-only winners for one hackathon, merging prizes per team name."""

    def __init__(self, hackathon: Hackathon, url: str):
        self.h, self.url = hackathon, url
        self.recs: dict[str, Project] = {}

    def add(self, name: str | None, prize: str) -> None:
        name = clean(re.sub(r"[🥇🥈🥉]", "", name or ""))
        if not name:
            return
        key = slugify(name).replace("-", "")
        if key not in self.recs:
            self.recs[key] = Project(
                id=f"{SOURCE}:{self.h.id.split(':', 1)[1]}/{slugify(name)}",
                source=SOURCE, url=self.url, title=name, hackathon=self.h, prizes=[])
        if prize not in self.recs[key].prizes:
            self.recs[key].prizes.append(prize)


def junction_2018() -> list[Project]:
    ts, url = LIVE_2018
    soup = BeautifulSoup(archived(ts, url), "lxml")
    acc = NameOnly(Hackathon(id=f"{SOURCE}:junction-2018", name="Junction 2018",
                             url="https://live.hackjunction.com/", organizer="Junction"),
                   snapshot_url(ts, url))
    main = soup.find("p", string=re.compile(r"Main Prize"))
    if main and main.find_next("p"):
        acc.add(main.find_next("p").get_text(" ", strip=True), "Main prize")
    track = mode = challenge = None
    for el in soup.find_all(["h1", "h2", "h3", "h4"], class_="winners"):
        text = clean(el.get_text(" ", strip=True))
        if el.name == "h1":
            track, mode, challenge = text, None, None
        elif el.name == "h2":
            mode = text
        elif el.name == "h3":
            challenge = text
        elif mode == "Track winner":
            acc.add(text, f"Track winner: {track}")
        elif challenge:
            # The page lists "the winning teams and runner-ups" per challenge without telling them apart.
            acc.add(text, f"Challenge winner or runner-up: {challenge} ({track} track)")
    return list(acc.recs.values())


def junction_2019() -> list[Project]:
    ts, url = BLOG_2019
    art = BeautifulSoup(archived(ts, url), "lxml").find("article")
    acc = NameOnly(Hackathon(id=f"{SOURCE}:junction-2019", name="Junction 2019",
                             url="https://app.hackjunction.com/events/junction-2019", organizer="Junction"),
                   snapshot_url(ts, url))
    track = None
    for el in art.find_all(["h1", "h2", "p"]):
        if el.name == "h1":
            track = clean(el.get_text(" ", strip=True))
            continue
        for br in el.find_all("br"):
            br.replace_with("\n")
        lines = [clean(l) for l in el.get_text("").split("\n")]
        lines = [l for l in lines if l]
        if el.name == "h2":
            m = re.match(r"Track winner:\s*(.+)", lines[0] if lines else "")
            if m:
                acc.add(m.group(1), f"Track winner: {track}")
            continue
        if not lines:
            continue
        m = re.match(r"(Main Prize winner|1st runner-up|2nd runner-up):\s*(.+)", lines[0])
        if m:
            acc.add(m.group(2), {"Main Prize winner": "Main prize winner"}.get(m.group(1), f"Main prize {m.group(1)}"))
            continue
        if len(lines) < 2 or ":" not in lines[1]:
            continue          # narrative paragraph
        challenge = lines[0]
        for line in lines[1:]:
            label, _, names = line.partition(":")
            label = re.sub(r"^(Winner|Honorable mention)s\b", r"\1", clean(label) or "", flags=re.I)
            for name in re.split(r"\s*(?:&|,)\s*", names):
                acc.add(name, f"{clean(label)}: {challenge}" + (f" ({track} track)" if track != "Bonus Challenges" else ""))
    return list(acc.recs.values())


def solve_the_sdgs() -> list[Project]:
    ts, url = BLOG_SDGS
    art = BeautifulSoup(archived(ts, url), "lxml").find("article")
    acc = NameOnly(Hackathon(id=f"{SOURCE}:solve-the-sdgs-2020", name="Solve the SDGs (2020)",
                             url="https://app.hackjunction.com/events/solve-the-sdgs-by-junction-and-aalto-university",
                             organizer="Junction & Aalto Ventures Program"),
                   snapshot_url(ts, url))
    lines = [clean(l) for l in art.get_text("\n").split("\n")]
    lines = [l for l in lines if l]
    challenge = None
    for i, line in enumerate(lines):
        if i and not re.search(r"\w", lines[i - 1]) and i + 1 < len(lines) and lines[i + 1].startswith("with"):
            challenge = line                       # emoji line, challenge name, "with <partner>"
        m = re.match(r"Winner of the challenge(.*?):", line)
        if m and i + 1 < len(lines) and challenge:
            prize = f"Challenge winner: {challenge}"
            if "main winner" in m.group(1):
                acc.add(lines[i + 1], "Main winner")
            acc.add(lines[i + 1], prize)
    return list(acc.recs.values())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="cap records per part (debugging)")
    args = ap.parse_args()
    out: list[Project] = []
    for part in (from_api, junction_2018, junction_2019, solve_the_sdgs):
        recs = part()
        log(f"{part.__name__}: {len(recs)} records")
        out.extend(recs[: args.limit] if args.limit else recs)
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records")


if __name__ == "__main__":
    main()
