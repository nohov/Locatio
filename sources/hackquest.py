"""HackQuest hackathon winners.

Public GraphQL API used by the hackquest.io frontend (``POST https://api.hackquest.io/graphql``,
no auth):

- ``listHackathons(page, limit)``        every published hackathon (+ ``winnerCount``, timeline, host)
- ``findHackathonReward(hackathonId)``   prize tracks; each lists its candidate projects, and a
                                          project won the track when its ``winner[]`` has an entry
                                          with that ``rewardId``

``listProjects { winner }`` (the gallery query) is avoided: resolving ``winner`` there 503s.

    python -m sources.hackquest [--limit N]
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

SOURCE = "hackquest"
API = "https://api.hackquest.io/graphql"
SITE = "https://www.hackquest.io"

HACKATHONS = """query($page: Int, $limit: Int) {
  listHackathons(page: $page, limit: $limit) {
    total
    data { id alias name winnerCount timeline { submissionOpen submissionClose } info { host } }
  }
}"""

REWARDS = """query($id: String!) {
  findHackathonReward(hackathonId: $id) {
    id name rewardName announce
    projects {
      id alias name oneLineIntro description tracks teachStack
      openSourceLink demoVideo pitchVideo projectLinks
      winner { id rewardId place announce }
    }
  }
}"""


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def gql(query: str, use_cache: bool = True, **variables):
    body = json.loads(fetch(API, method="POST", json_body={"query": query, "variables": variables},
                            headers={"Content-Type": "application/json"}, use_cache=use_cache))
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


def plain(html: str | None) -> str | None:
    if not html:
        return None
    text = BeautifulSoup(html, "lxml").get_text("\n")
    text = re.sub(r"\n\s*\n\s*", "\n\n", re.sub(r"[ \t\r\f\v\u00a0]+", " ", text)).strip()
    return text or None


def day(ts: str | None) -> str | None:
    return ts[:10] if ts else None


def links_of(p: dict) -> list[str]:
    out = [p.get("openSourceLink"), p.get("demoVideo"), p.get("pitchVideo")]
    extra = p.get("projectLinks")
    if isinstance(extra, dict):
        extra = list(extra.values())
    for v in extra or []:
        out.append(v.get("url") or v.get("link") if isinstance(v, dict) else v)
    return list(dict.fromkeys(u.strip() for u in out if isinstance(u, str) and u.strip().startswith("http")))


def prize_name(reward: dict) -> str:
    # winner.place is not a rank (values such as 132 or 25 for a track with 8 winners), so it is ignored.
    return (reward.get("name") or reward.get("rewardName") or "Winner").strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max hackathons")
    args = ap.parse_args()
    set_interval("api.hackquest.io", 2.0)   # the API 503s under load; stay gentle

    hacks: list[dict] = []
    page = 1
    while True:
        d = gql(HACKATHONS, page=page, limit=50)["listHackathons"]
        hacks += d["data"]
        if not d["data"] or len(hacks) >= d["total"]:
            break
        page += 1
    log(f"{len(hacks)} hackathons, {sum(1 for h in hacks if h.get('winnerCount'))} with winnerCount > 0")
    if args.limit:
        hacks = hacks[: args.limit]

    out: list[Project] = []
    by_project: dict[tuple[str, str], Project] = {}
    for i, h in enumerate(hacks, 1):
        try:
            rewards = gql(REWARDS, id=h["id"])["findHackathonReward"] or []
            # The resolver sometimes answers with every track's project list empty; refetch (and
            # overwrite the cached copy) a few times when the hackathon reports winners.
            for _ in range(3):
                if not h.get("winnerCount") or any(r.get("projects") for r in rewards):
                    break
                log(f"{h['alias']}: empty reward projects, retrying")
                time.sleep(15)
                rewards = gql(REWARDS, use_cache=False, id=h["id"])["findHackathonReward"] or []
        except (FetchError, RuntimeError) as e:
            log("skip hackathon", h["alias"], e)
            continue
        tl, info = h.get("timeline") or {}, h.get("info") or {}
        hack = Hackathon(
            id=f"{SOURCE}:{h['alias']}",
            name=h["name"].strip(),
            url=f"{SITE}/hackathons/{h['alias']}",
            start=day(tl.get("submissionOpen")),
            end=day(tl.get("submissionClose")),
            organizer=(info.get("host") or "").strip() or None,
        )
        n = 0
        for r in rewards:
            for p in r.get("projects") or []:
                wins = [w for w in p.get("winner") or []
                        if w.get("rewardId") == r["id"] and w.get("announce") is not False]
                if not wins or not (p.get("name") or "").strip():
                    continue
                prize = prize_name(r)
                key = (p["id"], hack.id)
                if key in by_project:
                    if prize not in by_project[key].prizes:
                        by_project[key].prizes.append(prize)
                    continue
                tech = [t.strip().lower() for t in (p.get("teachStack") or []) + (p.get("tracks") or [])
                        if isinstance(t, str) and t.strip()]
                rec = Project(
                    id=f"{SOURCE}:{p['alias'] or p['id']}",
                    source=SOURCE,
                    url=f"{SITE}/projects/{p['alias'] or p['id']}",
                    title=p["name"].strip(),
                    hackathon=hack,
                    tagline=(p.get("oneLineIntro") or "").strip() or None,
                    description=plain(p.get("description")),
                    tech=list(dict.fromkeys(tech)),
                    links=links_of(p),
                    prizes=[prize],
                )
                by_project[key] = rec
                out.append(rec)
                n += 1
        if n or h.get("winnerCount"):
            log(f"[{i}/{len(hacks)}] {h['alias']}: {n} winners (winnerCount {h.get('winnerCount')})")

    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records, {len({p.hackathon.id for p in out})} hackathons")


if __name__ == "__main__":
    main()
