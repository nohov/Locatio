"""Metagame: hand-curated hackathon winners (MIT-licensed dataset).

One JSON file, ``data/events.json`` in https://github.com/shoryabansalgithub/hack-ideas-
(176 events, 412 winners). Every ``winners[]`` item is one record; the hackathon is the event.

Winners already covered by the Devpost crawl are dropped: every winner of an event whose
``links`` point at devpost.com, and any other winner whose ``sources`` link to devpost.com.

    python -m sources.metagame [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys
from urllib.parse import urlsplit

from locatio.http import fetch_json
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "metagame"
REPO = "https://github.com/shoryabansalgithub/hack-ideas-"
DATA_URL = "https://raw.githubusercontent.com/shoryabansalgithub/hack-ideas-/main/data/events.json"
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Clauses the curator writes when a team's build was never published; they say nothing about the idea.
PLACEHOLDER = re.compile(
    r"never (?:been )?(?:described|published)|(?:were|was|is) not (?:publicly )?(?:published|described)"
    r"|no public description|not disclosed|undisclosed|exact event attribution",
    re.I,
)


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "x"


def is_devpost(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host == "devpost.com" or host.endswith(".devpost.com")


def hosted_on_devpost(event: dict) -> bool:
    """Any event link is on devpost.com: its hackathon site, updates page or Devpost's recap."""
    return any(is_devpost(u) for u in event.get("links") or [])


def redact(text: str, names: list[str]) -> str:
    """Replace participants' full names (from ``members``) so no personal names are stored."""
    for n in sorted({n.strip() for n in names if n and len(n.strip()) > 3}, key=len, reverse=True):
        text = re.sub(re.escape(n) + r"(?:'s|’s)", "the team's", text)
        text = text.replace(n, "the team")
    return text


def describe(idea: str | None, names: list[str]) -> str | None:
    if not idea:
        return None
    text = redact(re.sub(r"\s+", " ", idea).strip(), names)
    if PLACEHOLDER.search(text):
        parts = re.split(r"(?<=[.;])\s+", text)
        text = " ".join(p for p in parts if not PLACEHOLDER.search(p)).strip(" ;")
    return text if len(text) >= 20 else None


def prize_label(rank) -> str:
    if isinstance(rank, int):
        return {1: "1st place", 2: "2nd place", 3: "3rd place"}.get(rank, f"{rank}th place")
    return str(rank).strip() or "Winner"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max events")
    args = ap.parse_args()

    events = fetch_json(DATA_URL, max_age=86400)
    log(f"{len(events)} events, {sum(len(e.get('winners') or []) for e in events)} winners")
    if args.limit:
        events = events[: args.limit]

    out: list[Project] = []
    dropped_event = dropped_winner = no_desc = 0
    for e in events:
        winners = e.get("winners") or []
        if hosted_on_devpost(e):
            dropped_event += len(winners)
            continue
        date = e.get("date") or {}
        start = date.get("start") if DAY.match(date.get("start") or "") else None
        end = date.get("end") if DAY.match(date.get("end") or "") else None
        links = e.get("links") or []
        hack = Hackathon(
            id=f"{SOURCE}:{e['id']}",
            name=e["name"],
            url=links[0] if links else None,
            start=start,
            end=end or start,
            organizer=e.get("organizer"),
        )
        used: set[str] = set()
        for w in winners:
            srcs = [s for s in (w.get("sources") or []) if s.startswith("http")]
            if any(is_devpost(s) for s in srcs):
                dropped_winner += 1
                continue
            title = (w.get("project") or "").strip()
            if not title:
                continue
            key = slug(title)
            n = 2
            while key in used:
                key, n = f"{slug(title)}-{n}", n + 1
            used.add(key)
            desc = describe(w.get("idea"), list(w.get("members") or []))
            no_desc += desc is None
            out.append(Project(
                id=f"{SOURCE}:{e['id']}/{key}",
                source=SOURCE,
                url=srcs[0] if srcs else (links[0] if links else f"{REPO}/blob/main/data/events.json"),
                title=title,
                hackathon=hack,
                description=desc,
                links=srcs,
                prizes=[prize_label(w.get("rank"))],
            ))

    log(f"dropped {dropped_event} winners of Devpost-hosted events, "
        f"{dropped_winner} winners sourced from devpost.com; {no_desc} kept without description")
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records, {len({p.hackathon.id for p in out})} hackathons")


if __name__ == "__main__":
    main()
