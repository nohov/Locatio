"""Microsoft Imagine Cup: award-winning teams (World Champions, world/regional/national finals).

1. ``https://imaginecup.microsoft.com/winners`` embeds two JSON blobs:
   - ``YearlyHeroContent``: the World Champion of each year (2003-2026) with its team page URL;
   - ``cacheData()``: the winners map, 1,142 awards (``TeamWinnerAttributeName`` such as
     "National Finals Winner", "2023 Americas World Finals Winner - Earth Category") with
     ``TeamGUID`` / ``CompetitionName`` / ``CompetitionYear``. Its ``TeamDescription`` is the team's
     "About Team" bio (member names), so it is NOT used.
   The page also links per-year finalist pages (``/winners/2019WorldChampions``,
   ``/en-us/winners/2022WorldFinalists``, ...) whose ``h2`` sections ("2022 Asia World Finals")
   list each team with a project write-up.
2. ``/Team/Index/<guid>`` (public team page) → "Project Overview" text and technology tags.
   Private team pages and pre-2013 awards (no team page, team name is a person's name) have no
   project text and are skipped.

One hackathon per competition year. Semifinalist-only awards are not counted as wins.

    python -m sources.imaginecup [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from html import unescape

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "imaginecup"
BASE = "https://imaginecup.microsoft.com"
WINNERS = f"{BASE}/winners"
# Awards that only mark a team as a semifinalist (not a winner or finalist).
SEMI_ONLY = re.compile(r"semifinalist|^\d{4} Online Semifinals - \w+ Category$", re.I)
GENERIC = re.compile(r"^(National Finals Winner|First place|Second place|Third place|Winner|"
                     r"Online Finals Winner|Award Winner|Challenge Winner)$", re.I)
# "<Name> is a …" at the start of a write-up names the project.
_NAME = r"([A-Z0-9][\w.+&'’-]*(?:[ \t]+[A-Z0-9][\w.+&'’-]*){0,3}|[a-z]+[A-Z0-9][\w.+&'’-]*)"
LEAD_NAME = re.compile(
    r"^(?:The[ \t]+)?[\"“']?" + _NAME + r"[\"”']?(?:[ \t]*\([^)]{1,40}\))?(?:,\s*[^,]{1,80},)?[ \t]+"
    r"(?:is|are|was|will be|helps|uses|aims|provides|enables|allows|offers|extends|seeks|"
    r"combines|empowers|leverages|transforms|brings|makes|connects|creates|detects)\b")
# "Our project is AT SUNDOWN™, …", "The project "Clothes For Me" is …", "Our project, Beehive Drones Agriculture, is …"
OUR_PROJECT = re.compile(
    r"^(?:Our|The)[ \t]+(?:project|app|application|game|solution|product|device|platform)[ \t]*,?[ \t]*"
    r"(?:is[ \t]+|called[ \t]+|named[ \t]+)?[\"“]?" + _NAME + r"[\"”™]?[ \t]*[,.]?[ \t]")
PLACEHOLDER = re.compile(r"^No project description has been provided\.?$", re.I)
NOT_NAMES = {"this", "our", "we", "it", "team", "the", "project", "its", "their", "my", "in", "with",
             "many", "every", "most", "there", "today", "currently", "a", "an", "i", "you", "people",
             "millions", "according", "each", "over", "around", "approximately", "nearly"}


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def js_value(html: str, marker: str, opener: str):
    """Decode the JSON literal that starts at the first ``opener`` after ``marker``."""
    i = html.index(marker)
    return json.JSONDecoder().raw_decode(html[html.index(opener, i):])[0]


def guid_of(url: str | None) -> str | None:
    m = re.search(r"Team/Index/([0-9a-fA-F-]{36})", url or "")
    return m.group(1).lower() if m else None


def clean(text: str) -> str:
    text = unescape(text).replace("\r", "")
    text = re.sub(r"^[ \t]*#{1,6}[ \t]*", "", text, flags=re.M)  # Markdown headings
    text = text.replace("**", "")
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def year_pages(html: str) -> list[str]:
    paths = set(re.findall(r'href="(?:https://imaginecup\.microsoft\.com)?(?:/en-us)?(/winners/\d{4}World\w+)"', html))
    return sorted(BASE + p for p in paths)


def parse_year_page(html: str) -> list[tuple[str, str, str, str]]:
    """(guid, section label, team name, write-up) per team block."""
    soup = BeautifulSoup(html, "lxml")
    out = []
    for block in soup.select("div[data-teamid]"):
        h2 = block.find_previous("h2")
        name = block.select_one(".c-heading")
        para = block.select("p.c-paragraph-3, p.c-paragraph")
        text = clean("\n\n".join(p.get_text(" ", strip=True) for p in para))
        out.append((block["data-teamid"].lower(), h2.get_text(" ", strip=True) if h2 else "",
                    name.get_text(" ", strip=True) if name else "", text))
    return out


def team_page(guid: str) -> tuple[str | None, str | None, list[str]]:
    """(team name, project overview, technology tags); overview None for private pages."""
    html = fetch(f"{BASE}/Team/Index/{guid}")
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    team = re.sub(r"\s+-\s+.*$", "", title.replace(" | Imagine Cup", "")) or None
    h2 = soup.find("h2", string=re.compile(r"Project Overview"))
    overview = clean(h2.find_next("div").get_text("\n")) if h2 else None
    if overview and PLACEHOLDER.match(overview):
        overview = None
    tags_h2 = soup.find("h2", string=re.compile(r"Technologies"))
    tags = []
    if tags_h2:
        tags = [t.get_text(" ", strip=True).lower() for t in tags_h2.find_parent("div").select("div.c-tag")]
    return team, overview or None, tags


def is_person(team: str, desc: str) -> bool:
    """The team name is a member's name, introduced as such in the write-up."""
    if not re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+){1,2}", team):
        return False
    n = re.escape(team)
    return re.search(rf"(?:I am|I'm|My name is|Greetings\s*\n)\s*{n}|{n}\s+from\b", desc) is not None


def project_name(desc: str, team: str) -> str:
    """Project name from a leading "<Name> is …" in the write-up, else the team name."""
    text = re.sub(r"^(?:Overview|Introduction|About|Project Overview)\s*\n+", "", desc)
    m = LEAD_NAME.match(text) or OUR_PROJECT.match(text)
    if m:
        name = m.group(1).strip(" .,'’\"")
        quoted = re.search(r"[\"“]" + re.escape(name) + r"[\"”]", text[:300]) is not None
        # A lone Title-case word ("Water is one of …", "Depression is …") is usually a topic, not a
        # name: keep it only if quoted, part of the team name, or used capitalised mid-sentence
        # other than after a preposition ("rural areas of Pakistan").
        mid = re.search(r"(?<!\bof)(?<!\bin)(?<!\bto)(?<!\bfor)(?<!\bon)(?<!\bat)(?<!\bfrom)(?<!\bacross)"
                        r"(?<=[a-z,;:])\s+" + re.escape(name) + r"\b", text)
        common = re.fullmatch(r"[A-Z][a-z]+", name) and not quoted and name.lower() not in team.lower() and not mid
        if name.split()[0].lower() not in NOT_NAMES and 2 <= len(name) <= 40 and not common:
            return name
    return team


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max teams")
    args = ap.parse_args()

    html = fetch(WINNERS, max_age=7 * 86400)
    heroes = js_value(html, "var YearlyHeroContent", "[")
    awards = js_value(html, "function cacheData()", '{"success"')["data"]
    log(f"{len(heroes)} world champions, {len(awards)} awards on the winners map")

    # (guid, year) -> team info
    teams: dict[tuple[str, int], dict] = {}

    def add(guid: str, year: int, prize: str, name: str = "", page: str | None = None, text: str = ""):
        t = teams.setdefault((guid, year), {"prizes": [], "name": name, "page": page, "text": ""})
        if prize and prize not in t["prizes"]:
            t["prizes"].append(prize)
        t["name"] = t["name"] or name
        t["page"] = t["page"] or page
        if len(text) > len(t["text"]):
            t["text"] = text

    def norm(s: str) -> str:
        return re.sub(r"[^a-z0-9]", "", s.lower())

    names_by_guid: dict[str, set[str]] = {}
    for a in awards:
        if a.get("TeamGUID"):
            names_by_guid.setdefault(a["TeamGUID"].lower(), set()).add(norm(a.get("TeamName") or ""))
    no_page = semi = 0
    for h in heroes:
        g, year, name = guid_of(h.get("teamUrl")), int(h["year"]), norm(h.get("teamName") or "")
        known = names_by_guid.get(g or "")
        if g and known and not any(n and (n.startswith(name) or name.startswith(n)) for n in known):
            # the champion link points at another team's page (2023 "TAWI" → REWEBA's page):
            # use the team of that name in the awards data instead
            same = {a["TeamGUID"].lower() for a in awards if a.get("TeamGUID")
                    and int(a["CompetitionYear"]) == year and norm(a.get("TeamName") or "") == name}
            log(f"  {year} champion {h.get('teamName')!r} links to {sorted(known)}; using {sorted(same)}")
            g = next(iter(same)) if len(same) == 1 else None
        if g:
            add(g, year, "World Champion", h.get("teamName") or "", f"{BASE}/winners")
    for a in awards:
        label = re.sub(r"\s+", " ", a.get("TeamWinnerAttributeName") or "").strip()
        if SEMI_ONLY.search(label):
            semi += 1
            continue
        g = (a.get("TeamGUID") or "").lower()
        if not g:
            no_page += 1
            continue
        comp = re.sub(r"\s+", " ", a.get("CompetitionName") or "").strip()
        prize = f"{comp} - {label}" if GENERIC.match(label) and comp else label
        add(g, int(a["CompetitionYear"]), prize, a.get("TeamName") or "")
    log(f"skipped {semi} semifinalist-only awards, {no_page} awards without a team page (pre-2013)")

    for url in year_pages(html):
        try:
            page = fetch(url, max_age=7 * 86400)
        except FetchError as e:
            log(f"  {url}: {e}")
            continue
        year = int(re.search(r"/(\d{4})World", url).group(1))
        rows = parse_year_page(page)
        log(f"  {url}: {len(rows)} teams")
        for g, section, name, text in rows:
            label = section if re.match(r"\d{4}", section) else f"{year} {section}".strip()
            add(g, year, label, name, url, text)

    keys = sorted(teams, key=lambda k: (-k[1], k[0]))
    if args.limit:
        keys = keys[: args.limit]
    log(f"{len(keys)} winning teams with a team page; fetching team pages")

    def load(k):
        try:
            return k, team_page(k[0])
        except FetchError as e:
            return k, (None, None, [])

    out: list[Project] = []
    private = 0
    with ThreadPoolExecutor(3) as pool:
        for i, (k, (team, overview, tags)) in enumerate(pool.map(load, keys), 1):
            t = teams[k]
            guid, year = k
            desc = overview if len(overview or "") >= len(t["text"]) else t["text"]
            if i % 50 == 0:
                log(f"  {i}/{len(keys)}")
            if not desc:
                private += 1
                continue
            team_name = (t["name"] or team or "").strip()
            title = project_name(desc, team_name)
            if title == team_name and is_person(team_name, desc):
                # a one-person team named after its member: use the organisation it introduces
                # ("<Name> from Dimen Draw"), never the person's name
                org = re.search(re.escape(team_name) + r"\s+from\s+([A-Z][\w&.-]*(?:[ \t]+[A-Z][\w&.-]*){0,3})", desc)
                desc = desc.replace(team_name, "the team")
                if not org:
                    log(f"  {guid}: team is a person's name, no project name; skipped")
                    continue
                title = org.group(1)
            out.append(Project(
                id=f"{SOURCE}:{guid}",
                source=SOURCE,
                url=f"{BASE}/Team/Index/{guid}",
                title=title,
                hackathon=Hackathon(
                    id=f"{SOURCE}:{year}",
                    name=f"Imagine Cup {year}",
                    url=WINNERS,
                    organizer="Microsoft",
                ),
                tagline=None,
                description=desc,
                tech=tags,
                links=[t["page"]] if t["page"] and t["page"] != WINNERS else [],
                prizes=t["prizes"],
            ))
    log(f"{private} teams without project text (private team page) skipped")
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records, {len({p.hackathon.id for p in out})} hackathons")


if __name__ == "__main__":
    main()
