"""HackerEarth hackathon winners.

HackerEarth has no public archive listing of past hackathons (the compete API
only returns the ~45 current/recent events), so event slugs are discovered from
the Internet Archive CDX index of ``hackerearth.com/challenges/hackathon/*`` and
``/sprints/*`` URLs, plus the live compete API.

Per event, using the JSON endpoints the hackerearth.com frontend calls:

- ``/challengesapp/api/events/<slug>/widgets/winner/``: the "Winners" widget
  (rank, prize titles, team, submission_url). 404 when no winners are declared.
- ``/challengesapp/api/events/<slug>/``: title and organizer.
- event page HTML (embedded Next.js flight data): start/end dates.
- winner ``submission_url`` page -> pagelet
  ``/challenges/hackathon/<event_id>/teams/<team_id>/submission/`` (JSON) listing
  the team's submissions -> submission detail (JSON with HTML fragment):
  title, theme, description, tags, demo/video links.

Winners whose submissions are not public ("You do not have access to the
submissions") are skipped: there is no project title to record.

Run: ``python -m sources.hackerearth [--limit N]``  (N = max events)
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "hackerearth"
BASE = "https://www.hackerearth.com"
CDX = "https://web.archive.org/cdx/search/cdx"
CDX_PREFIXES = ("hackerearth.com/challenges/hackathon/", "hackerearth.com/sprints/",
                "hackerearth.com/challenges/sprints/")
JSON_H = {"Accept": "application/json"}
XHR_H = {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}
WEEK = 7 * 86_400

_SLUG_RE = re.compile(r"/(?:challenges/hackathon|challenges/sprints|sprints)/([A-Za-z0-9][A-Za-z0-9_.-]*[A-Za-z0-9])")
_NOT_EVENT = {"admin", "ajax", "api", "pagelets", "public", "static"}
_PAGELET_RE = re.compile(r'"(/challenges/hackathon/\d+/teams/\d+/submission/)"')
_SUB_RE = re.compile(r'ajax="(/challenges/hackathon/[^"]+/teams/[^"]+/submission/[^"]+/)"')
_WS = re.compile(r"\s+")


def text(node) -> str:
    return _WS.sub(" ", node.get_text(" ", strip=True)).strip() if node else ""


def discover_slugs() -> list[str]:
    slugs: set[str] = set()
    for prefix in CDX_PREFIXES:
        pages = int(fetch(CDX, params={"url": prefix, "matchType": "prefix", "showNumPages": "true"},
                          timeout=300, max_age=WEEK).strip() or 0)
        for page in range(pages):
            body = fetch(CDX, params={"url": prefix, "matchType": "prefix", "fl": "original",
                                      "collapse": "urlkey", "page": page}, timeout=300, max_age=WEEK)
            slugs.update(m.group(1).lower() for m in _SLUG_RE.finditer(body))
        print(f"[hackerearth] CDX {prefix}: {len(slugs)} slugs so far", file=sys.stderr)
    live = json.loads(fetch(BASE + "/api/community/challenges/compete/", headers=JSON_H, max_age=86_400))
    slugs.update(c["slug"].lower() for c in live["data"] if c.get("type") == "Hackathon")
    return sorted(s for s in slugs if s not in _NOT_EVENT and not s.isdigit())


def get_json(url: str, headers: dict = JSON_H):
    try:
        return json.loads(fetch(url, headers=headers))
    except FetchError as e:
        if e.status in (404, 410, 403):
            return None
        raise
    except json.JSONDecodeError:
        return None


def event_meta(slug: str) -> Hackathon:
    det = get_json(f"{BASE}/challengesapp/api/events/{slug}/") or {}
    page = ""
    try:
        page = fetch(f"{BASE}/challenges/hackathon/{slug}/")
    except FetchError:
        pass
    start = re.search(r'\\"start_date\\":\\"(\d{4}-\d\d-\d\d)', page)
    end = re.search(r'\\"end_date\\":\\"(\d{4}-\d\d-\d\d)', page)
    orgs = det.get("organizer") or []
    return Hackathon(
        id=f"{SOURCE}:{slug}",
        name=(det.get("title") or slug).strip(),
        url=f"{BASE}/challenges/hackathon/{slug}/",
        start=start.group(1) if start else None,
        end=end.group(1) if end else None,
        organizer=(orgs[0].get("title") or None) if orgs else None,
    )


def parse_submission(fragment: str) -> dict | None:
    s = BeautifulSoup(fragment, "lxml")
    title = text(s.select_one(".submission_title"))
    if not title:
        return None
    theme = s.select_one(".theme-wrapper")
    proj = s.select_one("#team-project")
    desc = ""
    if proj:
        body = proj.select_one(".word-wrap-break")
        desc = text(body)
    tags = [text(li).lower() for li in s.select(".tags-list li") if text(li)]
    links: list[str] = []
    video = s.select_one("#team-video")
    if video:
        for f in video.select("iframe[src]"):
            links.append(f["src"].strip())
        for a in video.select("a[href]"):
            href = a["href"].strip()
            # presentation files are short-lived signed S3 URLs: useless as links
            if href.startswith("http") and "hackerearth.com/he-s3" not in href:
                links.append(href)
    return {"title": title, "theme": text(theme), "description": html.unescape(desc),
            "tags": tags, "links": list(dict.fromkeys(links))}


def winner_projects(slug: str, hk: Hackathon, w: dict, stats: dict) -> list[Project]:
    sub_page_url = urljoin(BASE, w["submission_url"])
    try:
        page = fetch(sub_page_url)
    except FetchError:
        stats["no_page"] += 1
        return []
    m = _PAGELET_RE.search(page)
    if not m:
        stats["no_page"] += 1
        return []
    pagelet = get_json(BASE + m.group(1), XHR_H) or {}
    listing = pagelet.get("pagelet-1") or ""
    sub_paths = list(dict.fromkeys(_SUB_RE.findall(listing)))
    if not sub_paths:
        stats["private"] += 1
        return []
    prizes = [p["prize_title"].strip() for p in w.get("prizes") or [] if p.get("prize_title")]
    out = []
    for path in sub_paths:
        det = get_json(BASE + path, XHR_H) or {}
        sub = parse_submission(det.get("data") or det.get("pagelet-1") or "")
        if not sub:
            continue
        sub_slug = path.rstrip("/").rsplit("/", 1)[-1]
        out.append(Project(
            id=f"{SOURCE}:{slug}/{w['team_slug']}/{sub_slug}",
            source=SOURCE,
            url=sub_page_url,
            title=sub["title"],
            hackathon=hk,
            tagline=None,
            description=sub["description"] or None,
            tech=sorted(set(sub["tags"])),
            links=sub["links"],
            prizes=prizes,
        ))
    return out


def event_winners(slug: str, stats: dict) -> list[Project]:
    w = get_json(f"{BASE}/challengesapp/api/events/{slug}/widgets/winner/")
    if not w or not w.get("list"):
        return []
    stats["events"] += 1
    stats["winners"] += len(w["list"])
    hk = event_meta(slug)
    out: list[Project] = []
    for entry in sorted(w["list"], key=lambda e: e.get("rank") or 0):
        out.extend(winner_projects(slug, hk, entry, stats))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max events")
    args = ap.parse_args()
    set_interval("www.hackerearth.com", 0.4)
    set_interval("web.archive.org", 1.0)
    slugs = discover_slugs()[: args.limit]
    print(f"[hackerearth] {len(slugs)} candidate events", file=sys.stderr)
    stats = {"events": 0, "winners": 0, "private": 0, "no_page": 0}
    projects: list[Project] = []
    with ThreadPoolExecutor(3) as ex:
        for i, got in enumerate(ex.map(lambda s: event_winners(s, stats), slugs), 1):
            projects.extend(got)
            if i % 25 == 0 or i == len(slugs):
                print(f"[hackerearth] {i}/{len(slugs)} events, {len(projects)} projects {stats}", file=sys.stderr)
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", projects)
    print(f"[hackerearth] wrote {n} records; {stats}", file=sys.stderr)


if __name__ == "__main__":
    main()
