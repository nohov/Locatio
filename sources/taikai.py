"""TAIKAI hackathon winners.

TAIKAI (taikai.network) exposes the anonymous GraphQL API its own frontend uses
at ``https://api.taikai.network/api/graphql``:

- ``challenges`` (paged, 20/page): every published hackathon.
- ``challengeBalanceTables``: the final standings shown on a challenge's
  results page: one row per (voting track, project) with ``position`` and the
  token/score balance the jury awarded.
- ``votingTracks``: the names of those tracks (sponsor bounties, main track...).
- ``project(id)``: teaser, HTML description, tags, demo/code/video links.

TAIKAI has no explicit "winner" flag, so a project counts as a winner when it
finished in the top ``PODIUM`` positions of a judged voting track (pre-selection
/ screening tracks are excluded). ``prizes`` lists "<track> #<position>".

Run: ``python -m sources.taikai [--limit N]``  (N = max challenges)
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from locatio.http import fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "taikai"
API = "https://api.taikai.network/api/graphql"
SITE = "https://taikai.network"
HEADERS = {"Content-Type": "application/json", "Origin": SITE, "Referer": SITE + "/"}
DAY = 86_400
PODIUM = 3
# Standings of these tracks are intermediate filters, not awards.
NON_AWARD = re.compile(r"screening|pre-?selec|pré-?sele|shortlist|intermediate|interm[eé]dia|predselek", re.I)

# orderBy must be unique: paging over the non-unique `order` field repeats/skips rows.
Q_CHALLENGES = """query($page:Int){ challenges(where:{publishInfo:{state:{equals:ACTIVE}}}, page:$page, orderBy:{createdAt:asc}){
  id name slug isClosed projectsCount organization{ slug name } steps{ startDate } } }"""
Q_STANDINGS = """query($w: ChallengeBalanceTableWhereInput){ challengeBalanceTables(where:$w, orderBy:{position:asc}){
  position finalBalance votingTrack{ id name } project{ id name } } }"""
Q_PROJECT = """query($id: ID!){ project(id:$id){ id name teaser description tags demoUrl codeUrl videoUrl state } }"""

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def gql(query: str, variables: dict, max_age: float | None = None) -> dict:
    body = fetch(API, method="POST", json_body={"query": query, "variables": variables},
                 headers=HEADERS, max_age=max_age)
    data = json.loads(body)
    if data.get("errors"):
        raise RuntimeError(f"taikai graphql error: {data['errors']}")
    return data["data"]


def plain(text: str | None) -> str:
    if not text:
        return ""
    t = re.sub(r"<(br|/p|/h\d|/li)\s*/?>", " ", text, flags=re.I)
    return _WS.sub(" ", html.unescape(_TAG.sub(" ", t))).strip()


def all_challenges(limit: int | None) -> list[dict]:
    out: dict[str, dict] = {}
    page = 0
    while True:
        got = gql(Q_CHALLENGES, {"page": page}, max_age=DAY)["challenges"]
        if not got:
            break
        out.update((c["id"], c) for c in got)
        page += 1
        if limit and len(out) >= limit:
            break
    return list(out.values())[:limit]


def podium(rows: list[dict]) -> dict[str, list[str]]:
    """project id -> prize labels for top-PODIUM finishes in award tracks.

    Ties with the PODIUM-th balance are included (pooled prizes split evenly
    show up as many rows with identical balances).
    """
    tracks: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("project") and int(r.get("finalBalance") or 0) > 0:
            name = ((r.get("votingTrack") or {}).get("name") or "Overall").strip()
            tracks.setdefault(name, []).append(r)
    won: dict[str, list[str]] = {}
    for name, rs in tracks.items():
        if NON_AWARD.search(name):
            continue
        rs.sort(key=lambda r: r["position"])
        cut = int(rs[min(PODIUM, len(rs)) - 1]["finalBalance"])
        for r in rs:
            if r["position"] <= PODIUM or int(r["finalBalance"]) >= cut:
                won.setdefault(r["project"]["id"], []).append(f"{name} #{r['position']}")
    return won


def challenge_winners(ch: dict) -> list[Project]:
    rows = gql(Q_STANDINGS, {"w": {"challenge": {"id": {"equals": ch["id"]}}}})["challengeBalanceTables"]
    won = podium(rows)
    if not won:
        return []
    org = ch["organization"]
    dates = sorted(s["startDate"][:10] for s in ch.get("steps") or [] if s.get("startDate"))
    hk = Hackathon(
        id=f"{SOURCE}:{org['slug']}/{ch['slug']}",
        name=ch["name"].strip(),
        url=f"{SITE}/{org['slug']}/hackathons/{ch['slug']}",
        start=dates[0] if dates else None,
        end=dates[-1] if dates else None,
        organizer=org.get("name"),
    )
    out = []
    for pid, prizes in won.items():
        p = gql(Q_PROJECT, {"id": pid})["project"]
        if not p or not (p.get("name") or "").strip():
            continue
        links = [u.strip() for u in (p.get("codeUrl"), p.get("demoUrl"), p.get("videoUrl")) if u and u.strip()]
        out.append(Project(
            id=f"{SOURCE}:{pid}",
            source=SOURCE,
            url=f"{SITE}/{org['slug']}/hackathons/{ch['slug']}/projects/{pid}/idea",
            title=p["name"].strip(),
            hackathon=hk,
            tagline=plain(p.get("teaser")) or None,
            description=plain(p.get("description")) or None,
            tech=sorted({t.strip().lower() for t in p.get("tags") or [] if t and t.strip()}),
            links=list(dict.fromkeys(links)),
            prizes=prizes,
        ))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max challenges")
    args = ap.parse_args()
    set_interval("api.taikai.network", 0.35)
    challenges = all_challenges(args.limit)
    print(f"[taikai] {len(challenges)} challenges", file=sys.stderr)
    projects: list[Project] = []
    with ThreadPoolExecutor(3) as ex:
        for i, got in enumerate(ex.map(challenge_winners, challenges), 1):
            projects.extend(got)
            if i % 20 == 0 or i == len(challenges):
                print(f"[taikai] {i}/{len(challenges)} challenges, {len(projects)} winners", file=sys.stderr)
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", projects)
    print(f"[taikai] wrote {n} records", file=sys.stderr)


if __name__ == "__main__":
    main()
