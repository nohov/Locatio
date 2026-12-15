"""Devfolio winning projects.

Uses the public JSON endpoints the devfolio.co frontend calls (no auth):

- ``POST https://api.devfolio.co/api/search/projects`` with ``{"filter": "winners"}``
  returns every project that won at least one prize, with its prizes, hackathon,
  description sections, hashtags (tech) and links.
- ``POST https://api.devfolio.co/v1/graphql`` (anonymous Hasura role, same query
  the hackathon microsite header uses) for hackathon dates.

Run: ``python -m sources.devfolio [--limit N]``
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys

from locatio.http import fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "devfolio"
SEARCH = "https://api.devfolio.co/api/search/projects"
GRAPHQL = "https://api.devfolio.co/v1/graphql"
PAGE = 100
ES_WINDOW = 10_000   # Elasticsearch from+size limit
DAY = 86_400
GQL_ROWS = 20        # anonymous Hasura role returns at most 20 rows per query

# Devfolio's "winners" filter also returns projects whose only "prize" is a
# participation reward or a sponsor pool split among every qualifying team.
_PARTICIPATION = re.compile(
    r"particip|#swagsforall|swags?\s*(for|to)\s*(all|every)|for (all|every)(one| teams| participants)"
    r"|everyone|all (valid |eligible |qualified |qualifying )?(teams|participants|submissions|hackers)"
    r"|certificate", re.I)
_POOL = re.compile(r"\bpool", re.I)
_RANKED = re.compile(r"winner|first|second|third|\b\d(st|nd|rd|th)\b|runner|place|best|top \d", re.I)
POOL_MAX_WINNERS = 3   # a "pool" prize shared by more teams than this is not a competitive win

_TAG = re.compile(r"<[^>]+>")
_MD_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_MD_MARK = re.compile(r"(^|\s)#{1,6}\s+|\*\*|__|`{1,3}|^\s*[-*+]\s+|^\s*>\s?", re.M)
_WS = re.compile(r"\s+")


def plain(text: str | None) -> str:
    """Markdown/HTML -> plain text with collapsed whitespace."""
    if not text:
        return ""
    t = _TAG.sub(" ", text)
    t = _MD_LINK.sub(r"\1", t)
    t = _MD_MARK.sub(" ", t)
    return _WS.sub(" ", html.unescape(t)).strip()


def search_winners(limit: int | None) -> list[dict]:
    out: list[dict] = []
    start = 0
    total = None
    while total is None or start < min(total, ES_WINDOW):
        body = {"filter": "winners", "from": start, "size": PAGE}
        data = json.loads(fetch(SEARCH, method="POST", json_body=body,
                                headers={"Content-Type": "application/json"}, max_age=DAY))
        total = data["hits"]["total"]["value"]
        hits = data["hits"]["hits"]
        if not hits:
            break
        out.extend(h["_source"] for h in hits)
        start += len(hits)
        print(f"[devfolio] winners {len(out)}/{total}", file=sys.stderr)
        if limit and len(out) >= limit:
            return out[:limit]
    if total and total > ES_WINDOW:
        print(f"[devfolio] WARNING: {total} winners exceed the {ES_WINDOW} search window", file=sys.stderr)
    return out


def hackathon_meta(slugs: list[str]) -> dict[str, dict]:
    q = ("query($slugs: [citext!]){ hackathons(where:{slug:{_in:$slugs}})"
         "{ slug name starts_at ends_at } }")
    meta: dict[str, dict] = {}
    slugs = sorted(slugs)
    for i in range(0, len(slugs), GQL_ROWS):
        chunk = slugs[i:i + GQL_ROWS]
        data = json.loads(fetch(GRAPHQL, method="POST",
                                json_body={"query": q, "variables": {"slugs": chunk}},
                                headers={"Content-Type": "application/json"}))
        for h in data["data"]["hackathons"]:
            meta[h["slug"]] = h
    missing = len(set(slugs) - meta.keys())
    if missing:
        print(f"[devfolio] no GraphQL metadata for {missing} hackathons", file=sys.stderr)
    return meta


def prize_winner_counts(srcs: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for s in srcs:
        for p in s.get("prizes") or []:
            counts[p["uuid"]] = counts.get(p["uuid"], 0) + 1
    return counts


def competitive_prizes(prizes: list[dict], counts: dict[str, int]) -> list[str]:
    out = []
    for p in prizes:
        name = (p.get("name") or "").strip()
        if not name or (_PARTICIPATION.search(name) and not _RANKED.search(name)):
            continue
        if _POOL.search(name) and not _RANKED.search(name) and counts.get(p["uuid"], 0) > POOL_MAX_WINNERS:
            continue
        out.append(name)
    return list(dict.fromkeys(out))


def to_project(src: dict, meta: dict[str, dict], counts: dict[str, int]) -> Project | None:
    hk = src.get("hackathon") or {}
    slug = hk.get("slug")
    prizes = competitive_prizes(src.get("prizes") or [], counts)
    if not slug or not prizes:
        return None
    m = meta.get(slug, {})
    sub = hk.get("subdomain") or slug
    sections = []
    for s in src.get("description") or []:
        body = plain(s.get("content"))
        if body:
            title = plain(s.get("title"))
            sections.append(f"{title}: {body}" if title else body)
    links = [u.strip() for u in (src.get("links") or "").split(",") if u.strip()]
    if src.get("video_url"):
        links.append(src["video_url"].strip())
    return Project(
        id=f"{SOURCE}:{src['slug']}",
        source=SOURCE,
        url=f"https://devfolio.co/projects/{src['slug']}",
        title=src["name"].strip() or src["slug"],
        hackathon=Hackathon(
            id=f"{SOURCE}:{slug}",
            name=hk.get("name") or m.get("name") or slug,
            url=f"https://{sub}.devfolio.co/",
            start=(m.get("starts_at") or "")[:10] or None,
            end=(m.get("ends_at") or "")[:10] or None,
        ),
        tagline=plain(src.get("tagline")) or None,
        description=" ".join(sections) or None,
        tech=sorted({h["name"].strip().lower() for h in src.get("hashtags") or [] if h.get("name")}),
        links=list(dict.fromkeys(links)),
        prizes=prizes,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument(
        "--i-have-permission",
        action="store_true",
        help="Devfolio's robots.txt asks bulk data collectors not to crawl; "
        "run only with Devfolio's permission",
    )
    args = ap.parse_args()
    if not args.i_have_permission:
        sys.exit(
            "devfolio.co/robots.txt: 'AI training crawlers and bulk data collectors are not allowed.'\n"
            "Locatio does not ship Devfolio data. Re-run with --i-have-permission only if Devfolio "
            "has granted you permission."
        )
    set_interval("api.devfolio.co", 0.4)
    srcs = search_winners(args.limit)
    slugs = sorted({s["hackathon"]["slug"] for s in srcs if s.get("hackathon")})
    meta = hackathon_meta(slugs)
    print(f"[devfolio] {len(srcs)} winners across {len(slugs)} hackathons", file=sys.stderr)
    counts = prize_winner_counts(srcs)
    projects = [p for s in srcs if (p := to_project(s, meta, counts))]
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", projects)
    print(f"[devfolio] wrote {n} records", file=sys.stderr)


if __name__ == "__main__":
    main()
