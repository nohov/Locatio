"""Ludum Dare (LD 38+, ldjam.com): the Overall top 3 of the Compo and of the Jam of every event.

    python -m sources.ludumdare            # every finished, graded event
    python -m sources.ludumdare --limit 3  # the 3 most recent events only

Public JSON API at api.ldjam.com (no key): event list, per-category rank feeds, game nodes.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta

from locatio.http import fetch_json, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "ludumdare"
API = "https://api.ldjam.com/vx"
HOST = "api.ldjam.com"
SITE = "https://ldjam.com"
EVENTS_ROOT = 9          # node of /events/ludum-dare
PODIUM = 3
GROUPS = ("compo", "jam")
COMPO_DAYS = 2           # the Compo is 48 h, the Jam 72 h (event-end)

IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
TAG = re.compile(r"<[^>]+>")
EMPH = re.compile(r"(\*\*|__|~~|`+)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s*", re.M)
BULLET = re.compile(r"^\s*[*+]\s+", re.M)
RULE = re.compile(r"^\s*([-*_]\s*){3,}$", re.M)
BLANKS = re.compile(r"\n{3,}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
SHORTCODE = re.compile(r":[a-z0-9_+-]+:")       # :warning: style emoji codes
# "Keep It Alive by Jane Doe - Ludum Dare 46" -> "Keep It Alive" (no participant names in titles)
TITLE_CREDIT = re.compile(r"^(.+?)\s+by\s+.+?\s*[-–|:]\s*Ludum\s*Dare\s*\d+\s*$", re.I)


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def get_nodes(ids: list[int]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        for n in fetch_json(f"{API}/node2/get/" + "+".join(map(str, chunk)))["node"]:
            out[n["id"]] = n
    return out


def plain(md: str | None) -> str | None:
    """Markdown body -> plain text (images dropped, links -> their text, markup removed)."""
    if not md:
        return None
    t = md.replace("\r\n", "\n")
    t = IMAGE.sub("", t)
    t = LINK.sub(r"\1", t)
    t = TAG.sub("", t)
    t = RULE.sub("", t)
    t = HEADING.sub("", t)
    t = BULLET.sub("- ", t)
    t = EMPH.sub("", t)
    t = EMAIL.sub("", t)
    t = SHORTCODE.sub("", t)
    t = "\n".join(line.rstrip() for line in t.split("\n"))
    t = BLANKS.sub("\n\n", t).strip()
    return t or None


def title(name: str) -> str:
    name = name.strip()
    m = TITLE_CREDIT.match(name)
    return m.group(1) if m else name


def day(ts: str | None) -> date | None:
    return date.fromisoformat(ts[:10]) if ts else None


def events() -> list[dict]:
    feed = fetch_json(f"{API}/node/feed/{EVENTS_ROOT}/all/event", params={"limit": 250}, max_age=86400)["feed"]
    nodes = get_nodes([e["id"] for e in feed])
    evs = [n for n in nodes.values()
           if n["slug"].isdigit() and n["meta"].get("event-finished") == "1" and n["meta"].get("grade-01")]
    return sorted(evs, key=lambda n: -int(n["slug"]))


def hackathon(ev: dict, group: str, group_name: str) -> Hackathon:
    m = ev["meta"]
    start = day(m.get("event-start"))
    end = day(m.get("event-end"))
    if group == "compo":
        end = start + timedelta(days=COMPO_DAYS)
    elif end is None or end < start:   # LD60's event-end is a stale placeholder (2019)
        end = start + timedelta(days=COMPO_DAYS + 1)
    theme = m.get("event-theme")
    return Hackathon(
        id=f"{SOURCE}:{ev['slug']}-{group}",
        name=f"{ev['name']} {group_name}" + (f" (theme: {theme})" if theme else ""),
        url=f"{SITE}{ev['path']}",
        start=start.isoformat(),
        end=end.isoformat(),
        organizer="Ludum Dare",
    )


def podium(ev_id: int, group: str) -> list[tuple[int, int]]:
    """[(game id, Overall rank)] for ranks 1..3 (ties can put more than 3 games on the podium)."""
    feed = fetch_json(f"{API}/node/feed/{ev_id}/grade-01-result+reverse+parent/item/game/{group}",
                      params={"limit": 10})["feed"]
    return [(f["id"], f["value"]) for f in feed if f.get("value") and f["value"] <= PODIUM]


def project(g: dict, ev: dict, group_name: str, hk: Hackathon) -> Project:
    m, magic = g.get("meta", {}), g.get("magic", {})
    prizes = []
    for k in sorted(k for k in ev["meta"] if re.fullmatch(r"grade-\d\d", k)):
        rank = magic.get(f"{k}-result")
        if rank and rank <= PODIUM:
            prizes.append(f"{group_name} {ev['meta'][k]} #{rank}")
    links = [m[k] for k in sorted(m) if re.fullmatch(r"link-\d\d", k) and str(m[k]).startswith("http")]
    return Project(
        id=f"{SOURCE}:{g['id']}",
        source=SOURCE,
        url=f"{SITE}{g['path']}",
        title=title(g["name"]),
        hackathon=hk,
        description=plain(g.get("body")),
        links=links,
        prizes=prizes,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the N most recent events")
    args = ap.parse_args()
    set_interval(HOST, 1.0)
    evs = events()
    if args.limit:
        evs = evs[: args.limit]
    log(f"{len(evs)} graded events")
    out: list[Project] = []
    for i, ev in enumerate(evs, 1):
        m = ev["meta"]
        names = {m[k]: m.get(k.replace("slug", "name"), m[k].title())
                 for k in m if k.startswith("event-group-slug-")}
        for group in GROUPS:
            if group not in names:
                continue
            ranked = podium(ev["id"], group)
            games = get_nodes([gid for gid, _ in ranked])
            hk = hackathon(ev, group, names[group])
            for gid, rank in ranked:
                out.append(project(games[gid], ev, names[group], hk))
            log(f"[{i}/{len(evs)}] LD{ev['slug']} {group}: "
                + ", ".join(f"#{r} {games[g]['name']}" for g, r in ranked))
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records")


if __name__ == "__main__":
    main()
