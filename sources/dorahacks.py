"""DoraHacks winning BUIDLs.

Public JSON API used by the dorahacks.io Nuxt frontend (``https://dorahacks.io/api/v1/hub``):

- ``/hackathons?page=N&page_size=100``            every hackathon (+ ``winner_announced`` flag)
- ``/hackathon-winner-assignments?hackathon=ID``   announced award list -> prizes -> BUIDL ids
- ``/hackathons/ID/bounty-winners``                 sponsor bounty winners -> BUIDLs
- ``/buidls/winning?page=N``                        global list of winning BUIDLs (union / safety net)
- ``/buidls/ID``                                    BUIDL detail (markdown description, links, tags)

Tag ids (``techTrees`` / ``infrastructureTags``) are resolved with the name arrays
shipped in the site's entry JS bundle.

    python -m sources.dorahacks [--limit N] [--workers 4]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, fetch_json, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "dorahacks"
SITE = "https://dorahacks.io"
HUB = SITE + "/api/v1/hub"
GENERIC_PRIZE = {"winner", "winners", "prize", "prizes", ""}


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def get(path: str, **params):
    return fetch_json(HUB + path, params=params or None, impersonate=True)


def paged(path: str, **params) -> list[dict]:
    out: list[dict] = []
    page = 1
    while True:
        d = get(path, page=page, page_size=100, **params)
        out.extend(d.get("results") or [])
        if not d.get("next"):
            return out
        page += 1


def tag_names() -> tuple[list[str], list[str]]:
    """(techTrees names, infrastructureTags names) from the entry bundle; index == id."""
    html = fetch(SITE + "/hackathon", impersonate=True, max_age=7 * 86400)
    m = re.search(r'/_nuxt/entry\.[\w-]+\.js', html)
    if not m:
        log("warn: entry bundle not found; tech tags unresolved")
        return [], []
    js = fetch(SITE + m.group(0), impersonate=True)
    dec = json.JSONDecoder()

    def array_starting(first: str) -> list[str]:
        i = js.find('=["%s"' % first)
        return dec.raw_decode(js, i + 1)[0] if i >= 0 else []

    return array_starting("Crypto / Web3"), array_starting("Ethereum")


_MD_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MD_MARK = re.compile(r"(^|\s)#{1,6}\s+|\*\*|__|`{1,3}|^\s*[-*+>]\s+|^\s*\|?[-:| ]{3,}\|?\s*$", re.M)
_WS = re.compile(r"[ \t\r\f\v\u00a0]+")
_NL = re.compile(r"\n\s*\n\s*")


def plain(text: str | None) -> str | None:
    if not text:
        return None
    if re.search(r"<(p|div|br|h\d|ul|li|span|img)\b", text, re.I):
        text = BeautifulSoup(text, "lxml").get_text("\n")
    text = _MD_IMG.sub(" ", text)
    text = _MD_LINK.sub(r"\1", text)
    text = _MD_MARK.sub(lambda m: m.group(1) or "", text)
    text = _NL.sub("\n\n", _WS.sub(" ", text)).strip()
    return text or None


def day(ts) -> str | None:
    if not ts:
        return None
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime("%Y-%m-%d")


def prize_label(group: str, prize: str | None) -> str:
    group, prize = (group or "").strip(), (prize or "").strip()
    if prize.lower() in GENERIC_PRIZE or prize == group:
        return group or prize
    return f"{group}: {prize}" if group else prize


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max hackathons (most recent first)")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    set_interval("dorahacks.io", 0.4)

    hacks = paged("/hackathons")
    log(f"{len(hacks)} hackathons, {sum(h['winner_announced'] for h in hacks)} with winners announced")
    if args.limit:
        hacks = hacks[: args.limit]
    by_id = {h["id"]: h for h in hacks}
    now = datetime.now(timezone.utc).timestamp()

    # (buidl id, hackathon id) -> prize labels
    wins: dict[tuple[int, int], list[str]] = defaultdict(list)

    def add(bid: int, hid: int, label: str) -> None:
        if label not in wins[(bid, hid)]:
            wins[(bid, hid)].append(label)

    def results_for(h: dict):
        assign = bounties = None
        if h["winner_announced"]:
            try:
                assign = get("/hackathon-winner-assignments", hackathon=h["id"])
            except FetchError as e:
                if e.status != 404:
                    raise
        if (h.get("timeline_end") or now) < now or h["winner_announced"]:
            try:
                bounties = get(f"/hackathons/{h['id']}/bounty-winners").get("results")
            except FetchError as e:
                if e.status != 404:
                    raise
        return h, assign, bounties

    with ThreadPoolExecutor(args.workers) as ex:
        for h, assign, bounties in ex.map(results_for, hacks):
            if assign and assign.get("is_announced", True):
                for award in assign.get("award_list") or []:
                    for pr in award.get("prizes") or []:
                        for bid in pr.get("buidls") or []:
                            add(bid, h["id"], prize_label(award.get("title"), pr.get("name")))
            for b in bounties or []:
                if not b.get("is_announced", True):
                    continue
                for pr in b.get("prizes") or []:
                    for bd in pr.get("buidls") or []:
                        bid = bd["id"] if isinstance(bd, dict) else bd
                        add(bid, h["id"], prize_label(f"Bounty: {b.get('name')}", pr.get("name")))
    log(f"{len(wins)} winning (buidl, hackathon) pairs from award/bounty lists")

    # Safety net: the global winning-BUIDL feed.
    if not args.limit:
        extra = 0
        for r in paged("/buidls/winning"):
            w = r.get("winner") or {}
            hk = w.get("hackathon") or {}
            hid = hk.get("id")
            if not hid:
                continue
            if hid not in by_id:
                by_id[hid] = {"id": hid, "uname": hk.get("uname"), "title": hk.get("title")}
            before = len(wins)
            for a in w.get("award_list") or []:
                for pr in a.get("prizes") or [{}]:
                    add(r["id"], hid, prize_label(a.get("title"), pr.get("name")))
            for b in w.get("bounties") or []:
                for pr in b.get("prizes") or [{}]:
                    add(r["id"], hid, prize_label(f"Bounty: {b.get('name')}", pr.get("name")))
            extra += len(wins) - before
        log(f"+{extra} pairs from /buidls/winning; {len(wins)} total")

    trees, infra = tag_names()

    def detail(bid: int):
        try:
            return get(f"/buidls/{bid}")
        except FetchError as e:
            log("skip buidl", bid, e)
            return None

    bids = sorted({b for b, _ in wins})
    details: dict[int, dict] = {}
    with ThreadPoolExecutor(args.workers) as ex:
        for i, (bid, d) in enumerate(zip(bids, ex.map(detail, bids)), 1):
            if d and not d.get("is_deleted") and not d.get("is_private"):
                details[bid] = d
            if i % 250 == 0:
                log(f"buidls {i}/{len(bids)}")

    out: list[Project] = []
    for (bid, hid), prizes in wins.items():
        d = details.get(bid)
        if not d or not (d.get("name") or "").strip():
            continue
        h = by_id.get(hid, {"id": hid})
        tech: list[str] = []
        for t in d.get("tech_trees") or []:
            if isinstance(t, int) and 0 <= t < len(trees):
                tech.append(trees[t])
        for t in d.get("infrastructure_tags") or []:
            if isinstance(t, int) and 0 <= t < len(infra):
                tech.append(infra[t])
        for t in d.get("other_infrastructures") or []:
            tech.append(str(t).split(":", 1)[-1])
        tech = list(dict.fromkeys(x.strip().lower() for x in tech if x and x.strip()))
        links = list(dict.fromkeys(
            u for u in [d.get("github_url"), d.get("demo_url"), d.get("demo_video_url"), *(d.get("links") or [])]
            if isinstance(u, str) and u.startswith("http")
        ))
        uname = h.get("uname") or str(hid)
        out.append(Project(
            id=f"{SOURCE}:{bid}",
            source=SOURCE,
            url=f"{SITE}/buidl/{bid}",
            title=d["name"].strip(),
            hackathon=Hackathon(
                id=f"{SOURCE}:{uname}",
                name=(h.get("title") or uname).strip(),
                url=f"{SITE}/hackathon/{uname}",
                start=day(h.get("timeline_start")),
                end=day(h.get("timeline_end")),
                organizer=(h.get("owner") or {}).get("name"),
            ),
            tagline=plain(d.get("vision")),
            description=plain(d.get("description")),
            tech=tech,
            links=links,
            prizes=prizes,
        ))
    out.sort(key=lambda p: (p.hackathon.start or "", p.hackathon.id, p.id))
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records ({len(details)} BUIDLs, {len({p.hackathon.id for p in out})} hackathons)")


if __name__ == "__main__":
    main()
