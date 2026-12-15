"""AKINDO hackathon winners and WaveHack grantees.

Public JSON API used by the app.akindo.io frontend (base ``https://api.akindo.io/public``, no auth):

- ``/hackathons?page=N``                              every listed hackathon (10 per page)
- ``/hackathons/<id>/prizes``                         prize rows; a filled ``product.id`` is a winner
- ``/hackathons/<id>/submissions``                    submissions with full product (name, tagline, markdown)
- ``/wave-hacks?page=N``                              every WaveHack (multi-wave grant programme)
- ``/wave-hacks/<id>/waves``                          the waves of one WaveHack
- ``/wave-hacks/<id>/waves/<waveId>/submissions``     submissions with ``earnedAmount`` and judge ``votes``

Hackathons that are sponsor tracks of one event (same open and close day, e.g. the eight
"Buidl idea pitch" pages of the ETHGlobal Tokyo Builders Session) are merged into one hackathon.
A WaveHack is one hackathon; a product that received a grant in any completed wave is a winner.
WaveHacks in the "Contents" and "Design" categories (write articles / translate docs / mint art)
are skipped.

    python -m sources.akindo [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict

from locatio.http import FetchError, fetch_json, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "akindo"
API = "https://api.akindo.io/public"
APP = "https://app.akindo.io"
DAY = 86400
# WaveHack categories whose grantees are articles, videos, translations or artworks, not builds.
NON_BUILD_CATEGORIES = {"Contents", "Design"}

_MD_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MD_MARK = re.compile(r"(^|\s)#{1,6}\s+|\*\*|__|`{1,3}|^\s*[-*+>]\s+|^\s*\|?[-:| ]{3,}\|?\s*$|\\(?=[-*_#|.!])", re.M)
_HTML = re.compile(r"</?(?:p|div|br|span|u|strong|em|img|h\d|ul|ol|li)\b[^>]*>", re.I)
_WS = re.compile(r"[ \t\r\f\v\u00a0]+")
_NL = re.compile(r"\n\s*\n\s*")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def get(path: str, max_age: float | None = None):
    return fetch_json(API + path, max_age=max_age)


def paged(path: str) -> list[dict]:
    out: list[dict] = []
    page = 1
    while True:
        d = get(f"{path}?page={page}", max_age=DAY)
        out += d["items"]
        if page >= d["meta"]["totalPages"]:
            return out
        page += 1


def plain(md: str | None) -> str | None:
    if not md:
        return None
    t = _HTML.sub("\n", md)
    t = _MD_IMG.sub(" ", t)
    t = _MD_LINK.sub(r"\1", t)
    t = _MD_MARK.sub(lambda m: m.group(1) or "", t)
    t = _NL.sub("\n\n", _WS.sub(" ", t)).strip()
    return t or None


def day(ts: str | None) -> str | None:
    return ts[:10] if ts else None


def amount(a, denom: str | None) -> str:
    v = float(a or 0)
    return f"{v:,.0f} {denom}".strip() if v else ""


def tech_of(product: dict) -> list[str]:
    names = [t.get("tag", {}).get("name") for t in product.get("productTags") or []]
    names += [t.get("productTech", {}).get("name") for t in product.get("productTechs") or []]
    names += [c.get("productCategory", {}).get("name") for c in product.get("productCategories") or []]
    return list(dict.fromkeys(n.strip().lower() for n in names if n and n.strip()))


def links_of(product: dict) -> list[str]:
    urls = [product.get(k) for k in ("deliverableUrl", "liveDemoUrl", "videoUrl")]
    return list(dict.fromkeys(u.strip() for u in urls if u and u.strip().startswith("http")))


def record(product: dict, community_id: str, hack: Hackathon, prizes: list[str]) -> Project | None:
    title = (product.get("name") or "").strip()
    if not title:
        return None
    return Project(
        id=f"{SOURCE}:{product['id']}",
        source=SOURCE,
        url=f"{APP}/communities/{community_id}/products/{product['id']}",
        title=title,
        hackathon=hack,
        tagline=(product.get("tagline") or "").strip() or None,
        description=plain(product.get("description")),
        tech=tech_of(product),
        links=links_of(product),
        prizes=prizes,
    )


def event_groups(hacks: list[dict]) -> dict[str, list[dict]]:
    """Merge sponsor-track pages of one event: same open day and same close day.

    The group key is the "hub" page: the member whose description links to the most other
    members (the main event page lists its sponsor tracks), else the earliest-opened member."""
    by_dates: dict[tuple, list[dict]] = defaultdict(list)
    for h in hacks:
        by_dates[(day(h["openedAt"]), day(h["expiredAt"]))].append(h)
    groups: dict[str, list[dict]] = {}
    for members in by_dates.values():
        ids = {m["id"] for m in members}
        hub = max(members, key=lambda m: (sum(i in (m.get("description") or "") for i in ids - {m["id"]}),
                                          -members.index(m)))
        groups[hub["id"]] = [hub] + [m for m in members if m is not hub]
    return groups


def hackathon_winners(limit: int | None) -> list[Project]:
    hacks = paged("/hackathons")
    log(f"{len(hacks)} hackathons")
    if limit:
        hacks = hacks[:limit]
    out: list[Project] = []
    for hub_id, members in event_groups(hacks).items():
        hub = members[0]
        communities = {m["community"]["name"].strip() for m in members}
        grouped = len(members) > 1
        hack = Hackathon(
            id=f"{SOURCE}:{hub_id}",
            name=communities.pop() if grouped and len(communities) == 1 else hub["title"].strip(),
            url=f"{APP}/hackathons/{hub_id}",
            start=day(hub["openedAt"]),
            end=day(hub["expiredAt"]),
            organizer=hub["community"]["name"].strip(),
        )
        wins: dict[str, list[str]] = {}
        products: dict[str, dict] = {}
        for h in members:
            prizes = [p for p in get(f"/hackathons/{h['id']}/prizes", max_age=7 * DAY) if p.get("product")]
            if not prizes:
                continue
            for s in get(f"/hackathons/{h['id']}/submissions", max_age=7 * DAY):
                if s.get("product"):
                    products[s["product"]["id"]] = s["product"]
            denom = (h.get("rewardDenomination") or {}).get("name")
            for p in prizes:
                label = (p.get("label") or "").strip()
                parts = [h["title"].strip()] if grouped else []
                parts.append(label or ("Prize " + amount(p.get("amount"), denom)).strip())
                wins.setdefault(p["product"]["id"], []).append(": ".join(parts))
        for pid, prizes in wins.items():
            prod = products.get(pid)
            if prod is None:
                log("winner without submission", hub_id, pid)
                continue
            rec = record(prod, prod["communityId"], hack, list(dict.fromkeys(prizes)))
            if rec:
                out.append(rec)
    log(f"hackathons: {len(out)} winners in {len({p.hackathon.id for p in out})} events")
    return out


def wave_hack_grantees(limit: int | None) -> list[Project]:
    whs = paged("/wave-hacks")
    log(f"{len(whs)} wave-hacks")
    if limit:
        whs = whs[:limit]
    out: list[Project] = []
    for i, wh in enumerate(whs, 1):
        category = (wh.get("hackathonCategory") or {}).get("name")
        if category in NON_BUILD_CATEGORIES:
            log(f"[{i}/{len(whs)}] {wh['title'][:50]}: skipped (category {category})")
            continue
        waves = [w for w in get(f"/wave-hacks/{wh['id']}/waves", max_age=DAY) if w.get("completedAt")]
        if not waves:
            continue
        hack = Hackathon(
            id=f"{SOURCE}:wave-{wh['id']}",
            name=wh["title"].strip(),
            url=f"{APP}/wave-hacks/{wh['id']}",
            start=day(min(w.get("startedAt") or w["openedAt"] for w in waves)),
            end=day(max(w["submissionDeadline"] for w in waves)),
            organizer=(wh.get("community") or {}).get("name"),
        )
        denom = (wh.get("grantDenomination") or {}).get("name")
        grants: dict[str, list[str]] = {}
        products: dict[str, dict] = {}
        for w in sorted(waves, key=lambda w: w["waveCount"]):
            subs = get(f"/wave-hacks/{wh['id']}/waves/{w['id']}/submissions")["submissions"]
            for s in subs:
                earned = float(s.get("earnedAmount") or 0)
                fixed = sum(float(v.get("fixedAmount") or 0) for v in s.get("votes") or [])
                if earned <= 0 and fixed <= 0:
                    continue
                products[s["productId"]] = s["product"]
                grants.setdefault(s["productId"], []).append(
                    f"Wave {w['waveCount']} grant ({amount(earned or fixed, denom)})")
        for pid, prizes in grants.items():
            prod = products[pid]
            rec = record(prod, (prod.get("community") or {}).get("id") or prod.get("communityId"), hack, prizes)
            if rec:
                out.append(rec)
        log(f"[{i}/{len(whs)}] {wh['title'][:50]}: {len(waves)} completed waves, {len(grants)} grantees")
    log(f"wave-hacks: {len(out)} grantees in {len({p.hackathon.id for p in out})} wave-hacks")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max hackathons and max wave-hacks")
    args = ap.parse_args()
    set_interval("api.akindo.io", 0.5)
    out = hackathon_winners(args.limit) + wave_hack_grantees(args.limit)
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records, {len({p.hackathon.id for p in out})} hackathons")


if __name__ == "__main__":
    main()
