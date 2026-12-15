"""NASA Space Apps Challenge winners, 2013-2026, one hackathon per local event.

Space Apps runs as hundreds of simultaneous local events. Each local event's judges pick
its "Global Nominees" (its local winners); global judging then names finalists, honorable
mentions and winners. Every record here is a team/project that won something, filed under
the local event it competed at (``spaceapps:<year>-<location-slug>``); global awards are
added to ``prizes``.

Three generations of the site are read:

* 2023-2026 (``www.spaceappschallenge.org``): the public GraphQL API the site's own frontend
  calls, ``POST https://api.spaceappschallenge.org/graphql``. Award pages
  (``pages(filtering: child_of <awards index>)`` -> ``page(id) { nominationDetails }``) give the
  nomination ids; ``teams(filtering: [{field: "nomination", ...}])`` lists the teams.
  Project write-ups are only exposed where the site makes them public
  (``canViewProject``); otherwise the record has no description.
* 2016-2022 (``<year>.spaceappschallenge.org`` static archives): challenge pages ->
  ``<challenge>/teams`` (``/projects`` in 2016) cards carrying the nomination badge -> team
  page with the awards block and the project write-up.
* 2013-2015 (``<year>.spaceappschallenge.org`` archives): the awards page lists global
  nominations and local awards grouped by location -> ``/project/<slug>`` write-up.

Usage: python -m sources.spaceapps [--limit N] [--years 2019 2020 ...]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, Tag

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "spaceapps"
API = "https://api.spaceappschallenge.org/graphql"
WWW = "https://www.spaceappschallenge.org"
# pageByPath resolves the site from the Origin header, as in the browser.
API_HEADERS = {"Origin": WWW, "Referer": WWW + "/"}
API_YEARS = (2023, 2024, 2025, 2026)
REACT_YEARS = (2016, 2017, 2018, 2019, 2020, 2021, 2022)
DJANGO_YEARS = (2013, 2014, 2015)
ALL_YEARS = DJANGO_YEARS + REACT_YEARS + API_YEARS

# Event dates as printed on the archive sites themselves (None where no page states them):
# 2013 home page "April 20-21, 2013"; 2015 /location/ "April 11 - 12, 2015"; 2015 home page
# "April 22nd - 24th, 2016"; 2017 /about/ "April 29-30"; 2017 home page "October 19-21, 2018";
# 2018 home page "October 18-20, 2019"; 2020/2021/2022 home pages "October 2-4, 2020",
# "October 2-3, 2021", "October 1-2". 2023+ dates come from the API's event record.
ARCHIVE_DATES = {
    2013: ("2013-04-20", "2013-04-21"),
    2015: ("2015-04-11", "2015-04-12"),
    2016: ("2016-04-22", "2016-04-24"),
    2017: ("2017-04-29", "2017-04-30"),
    2018: ("2018-10-19", "2018-10-21"),
    2019: ("2019-10-18", "2019-10-20"),
    2020: ("2020-10-02", "2020-10-04"),
    2021: ("2021-10-02", "2021-10-03"),
    2022: ("2022-10-01", "2022-10-02"),
}

set_interval(urlsplit(API).hostname, 1.0)
set_interval("www.spaceappschallenge.org", 1.0)
for _y in DJANGO_YEARS + REACT_YEARS:
    set_interval(f"{_y}.spaceappschallenge.org", 1.0)


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- text helpers

URL_ONLY = re.compile(r"^\s*(?:https?://|www\.)\S+\s*$", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# Section headings whose bodies are links, judging boilerplate or team/member credits.
SKIP_SECTION = re.compile(
    r"^(?:link to|global judging|references?\b|hackathon journey|space agency data|tags?\b|"
    r"resources?\b|team\b|team members|members\b|meet the team|credits?\b|about (?:the |our )?team|"
    r"our team|who we are|acknowledg|contributors?\b|authors?\b|contact\b|project information)",
    re.I,
)


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "unknown"


def squash(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


CREDIT_HEAD = re.compile(r"^(?:the |our )?(?:team(?: members)?|members|credits|authors|contributors|"
                         r"team & roles|who we are)\b\s*(?:&[^:]{0,40})?(?::|\s+[-–]\s)", re.I)
NAMEISH = re.compile(r"^(?:[A-Z][\w'’.-]+\s+){1,3}[A-Z][\w'’.-]+(?:\s*[,/(–-].{0,80})?$")


def clean_lines(lines: list[str]) -> str | None:
    """Plain-text lines: no URL-only lines or e-mails, and no team-member credit lists."""
    out = []
    in_credits = False
    for ln in lines:
        ln = EMAIL.sub("", squash(ln))
        if not ln or URL_ONLY.match(ln) or ln in ("-", "|"):
            continue
        if CREDIT_HEAD.match(ln):
            # "Team members: A, B, C" or a "Team Members:" heading followed by one name per line
            in_credits = len(ln) < 40
            continue
        if in_credits and len(ln) < 120 and (NAMEISH.match(ln) or re.search(r"\s[/–-]\s|:", ln)):
            continue
        in_credits = False
        out.append(ln)
    text = "\n".join(dict.fromkeys(out))
    return text or None


def html_text(fragment: str | None) -> str | None:
    if not fragment:
        return None
    soup = BeautifulSoup(fragment, "lxml")
    return clean_lines(blocks_text(soup.body or soup))


BLOCK_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "blockquote", "td"]


def blocks_text(root: Tag) -> list[str]:
    """Text of the block elements below ``root`` in document order, skipping nested repeats."""
    out = []
    for el in root.find_all(BLOCK_TAGS):
        if not nested_block(el, root):
            out.append(el.get_text(" ", strip=True))
    if not any(out):
        out = [root.get_text("\n", strip=True)]
    return out


def nested_block(el: Tag, root: Tag | None = None) -> bool:
    """True if a block-level ancestor (below ``root``) already covers ``el``'s text."""
    for p in el.parents:
        if p is root:
            return False
        if p.name in BLOCK_TAGS:
            return True
    return False


def video_url(src: str) -> str:
    m = re.search(r"youtube(?:-nocookie)?\.com/embed/([\w-]{6,})", src)
    if m:
        return f"https://www.youtube.com/watch?v={m.group(1)}"
    m = re.search(r"player\.vimeo\.com/video/(\d+)", src)
    if m:
        return f"https://vimeo.com/{m.group(1)}"
    return src


def collect_links(root: Tag, base: str) -> list[str]:
    links = []
    for a in root.find_all("a", href=True):
        u = urljoin(base, a["href"].strip())
        if u.startswith("http") and "spaceappschallenge.org" not in urlsplit(u).netloc:
            links.append(u)
    for f in root.find_all("iframe", src=True):
        u = urljoin(base, f["src"])
        if u.startswith("http"):
            links.append(video_url(u))
    return list(dict.fromkeys(links))[:25]


def sectioned(items: list[tuple[bool, str]]) -> tuple[list[str], list[str]]:
    """(is_heading, text) items -> (kept body lines, tags). Drops SKIP_SECTION sections."""
    keep, tags, skipping, in_tags = [], [], False, False
    for is_head, text in items:
        if is_head:
            skipping = bool(SKIP_SECTION.match(text))
            in_tags = bool(re.match(r"^tags?\b", text, re.I))
            continue
        if in_tags:
            tags += [t.lstrip("#").lower() for t in re.split(r"[\s,]+", text) if t.strip("#")]
        elif not skipping:
            keep.append(text)
    return keep, list(dict.fromkeys(t for t in tags if 1 < len(t) <= 40))[:30]


def soup_of(html: str) -> BeautifulSoup:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "svg", "img"]):
        t.decompose()
    return soup


def get_html(url: str) -> str | None:
    try:
        text = fetch(url, timeout=60)
    except FetchError as e:
        if e.status in (403, 404, 410):
            return None
        raise
    # The S3-hosted archives send no charset, so the body was decoded as Latin-1; undo that.
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


# --------------------------------------------------------------------------- 2023+ GraphQL

TEAM_FIELDS = """
  id title event project canViewProject
  meta { htmlUrl slug }
  nominationBadges awardBadges
  challengeDetails { title }
  locationDetails { id title displayName country meta { slug htmlUrl } }
  projectDetails { name summary details solution projectLink demoLink }
"""
TEAMS_Q = (
    "query Teams($first: Int!, $after: String, $filtering: [Filter!]) {"
    " teams(first: $first, after: $after, filtering: $filtering) {"
    " totalCount pageInfo { hasNextPage endCursor } edges { node {" + TEAM_FIELDS + "} } } }"
)


def gql(query: str, variables: dict | None = None) -> dict:
    body = json.loads(fetch(API, method="POST", json_body={"query": query, "variables": variables or {}},
                            headers=API_HEADERS, timeout=90))
    if body.get("errors") and not body.get("data"):
        raise RuntimeError(f"GraphQL error: {body['errors'][0].get('message')}")
    return body["data"]


def api_nominations() -> list[dict]:
    """Every nomination behind an award page: [{id, name, badge, event}]."""
    idx = gql('query { pages(first: 100, q: "Awards") { edges { node { id title meta { type } } } } }')
    indexes = [e["node"]["id"] for e in idx["pages"]["edges"] if e["node"]["meta"]["type"] == "AWARDSINDEX"]
    noms = {}
    for pid in indexes:
        kids = gql("query($f: [Filter!]) { pages(first: 100, filtering: $f) { edges { node { id title } } } }",
                   {"f": [{"field": "child_of", "value": pid, "compare": "id"}]})
        for e in kids["pages"]["edges"]:
            pg = gql("query($id: EncodedID!) { page(id: $id) { __typename id title ... on AwardPage {"
                     " nominationDetails { id name badgeLabel displayStatus event } } } }",
                     {"id": e["node"]["id"]})["page"]
            nd = (pg or {}).get("nominationDetails")
            if nd and nd.get("displayStatus") is not False:
                noms[nd["id"]] = {"id": nd["id"], "name": nd["name"], "badge": nd["badgeLabel"] or nd["name"],
                                  "event": nd["event"], "page": pg["title"]}
    return list(noms.values())


def api_events(ids: set[str]) -> dict[str, dict]:
    out = {}
    for eid in sorted(ids):
        ev = gql("query($id: EncodedID!) { event(id: $id) { id name slug startDate endDate } }", {"id": eid})["event"]
        out[eid] = ev
    return out


def api_teams(nom_id: str, limit: int | None) -> list[dict]:
    out, after = [], None
    while True:
        d = gql(TEAMS_Q, {"first": 100, "after": after,
                          "filtering": [{"field": "nomination", "value": nom_id, "compare": "id"}]})["teams"]
        out += [e["node"] for e in d["edges"]]
        if not d["pageInfo"]["hasNextPage"] or (limit and len(out) >= limit):
            return out
        after = d["pageInfo"]["endCursor"]


def api_records(years: set[int], limit: int | None) -> list[Project]:
    noms = api_nominations()
    events = api_events({n["event"] for n in noms})
    teams: dict[str, dict] = {}
    labels: dict[str, list[str]] = {}
    for n in noms:
        ev = events[n["event"]]
        year = int(re.search(r"\d{4}", ev["slug"] + " " + ev["name"]).group())
        if year not in years:
            continue
        got = api_teams(n["id"], limit)
        log(f"  {year} nomination {n['name']!r}: {len(got)} teams")
        for t in got:
            teams.setdefault(t["id"], t)
            labels.setdefault(t["id"], []).append(n["badge"])
    out = []
    for tid, t in teams.items():
        ev = events[t["event"]]
        year = int(re.search(r"\d{4}", ev["slug"] + " " + ev["name"]).group())
        loc = t.get("locationDetails") or {}
        loc_name = squash(loc.get("displayName") or loc.get("title")) or "Unknown location"
        loc_slug = (loc.get("meta") or {}).get("slug") or slugify(loc_name)
        country = loc.get("country")
        hk = Hackathon(
            id=f"{SOURCE}:{year}-{loc_slug}",
            name=f"NASA Space Apps Challenge {year} – {loc_name}"
                 + (f", {country}" if country and country not in loc_name and country != loc_name else ""),
            url=(loc.get("meta") or {}).get("htmlUrl"),
            start=(ev.get("startDate") or "")[:10] or None,
            end=(ev.get("endDate") or "")[:10] or None,
            organizer="NASA",
        )
        pdet = t.get("projectDetails") or {}
        desc_parts = [html_text(pdet.get(k)) for k in ("summary", "details", "solution")]
        description = clean_lines([p for p in desc_parts if p]) if any(desc_parts) else None
        prizes = list(dict.fromkeys((t.get("nominationBadges") or []) + labels[tid] + (t.get("awardBadges") or [])))
        challenge = (t.get("challengeDetails") or {}).get("title")
        links = [u for u in (pdet.get("projectLink"), pdet.get("demoLink")) if u and u.startswith("http")]
        slug = (t.get("meta") or {}).get("slug") or tid
        out.append(Project(
            id=f"{SOURCE}:{year}/{slug}",
            source=SOURCE,
            url=(t.get("meta") or {}).get("htmlUrl") or f"{WWW}/{year}/find-a-team/{slug}/",
            title=squash(pdet.get("name")) or squash(t["title"]),
            hackathon=hk,
            tagline=f"Challenge: {challenge}" if challenge else None,
            description=description,
            links=list(dict.fromkeys(links)),
            prizes=prizes,
        ))
    return out


# --------------------------------------------------------------------------- 2016-2022 archives

BADGE = re.compile(
    r"^(?:global |local |2\d{3} )*(?:nominee|nomination|finalists?|winners?|semi-finalist|honorable mentions?|"
    r"people'?s?'? choice.*|global finalists honorable mentions|galactic impact|best .*|most .*)$", re.I)
TEAM_PATH = re.compile(r"^/challenges/[^/?#]+/[^/?#]+/(?:teams|projects)/[^/?#]+/?$")


def archive_challenges(year: int) -> list[str]:
    base = f"https://{year}.spaceappschallenge.org"
    seen1, seen2 = set(), set()
    html = get_html(base + "/challenges") or get_html(base + "/challenges/") or ""
    todo = re.findall(r'href="(/challenges/[^"#?]+)"', html)
    for path in todo:
        segs = path.strip("/").split("/")
        if len(segs) == 2:
            seen1.add("/" + "/".join(segs))
        elif len(segs) == 3 and segs[2] not in ("teams", "projects", "details", "resources"):
            seen2.add("/" + "/".join(segs))
    for p1 in sorted(seen1):
        for path in re.findall(r'href="(/challenges/[^"#?]+)"', get_html(base + p1) or ""):
            segs = path.strip("/").split("/")
            if len(segs) == 3 and segs[2] not in ("teams", "projects", "details", "resources"):
                seen2.add("/" + "/".join(segs))
    return sorted(seen2)


def card_of(a: Tag) -> Tag:
    c = a
    for _ in range(4):
        if c.parent is None or len({x["href"] for x in c.parent.find_all("a", href=TEAM_PATH)}) > 1:
            break
        c = c.parent
    return c


def archive_listing(year: int, chal: str) -> tuple[str, list[dict]]:
    """Challenge name and the badge-carrying cards on its team (or 2016 project) listing."""
    base = f"https://{year}.spaceappschallenge.org"
    html = get_html(base + chal + ("/projects" if year == 2016 else "/teams"))
    if not html:
        return chal.rsplit("/", 1)[-1], []
    soup = BeautifulSoup(html, "lxml")
    title = squash(soup.title.get_text() if soup.title else "")
    name = re.split(r"\s+[-|]\s+(?:Teams|Projects)\b|\s+[-|]\s+Space Apps|\s+\[Space Apps", title)[0].strip()
    cards, seen = [], set()
    for a in soup.find_all("a", href=TEAM_PATH):
        href = a["href"].rstrip("/")
        if href in seen:
            continue
        seen.add(href)
        card = card_of(a)
        parts = [p for p in card.get_text(" | ", strip=True).split(" | ") if p.strip() not in ("|", ",", "")]
        # 2017-2022 cards carry every award as an icon tooltip (data-tip), including local
        # awards such as "Local People's Choice Winner" that have no visible text.
        badges = list(dict.fromkeys(squash(el["data-tip"]) for el in card.find_all(attrs={"data-tip": True})
                                    if squash(el["data-tip"])))
        tips = bool(badges)
        lead = 0
        for p in parts:
            if not BADGE.match(p.strip()):
                break
            lead += 1
            badges.append(p.strip())
        badges = list(dict.fromkeys(badges))
        if badges:
            loc = None
            nums = [i for i, p in enumerate(parts) if p.isdigit()]
            if nums and nums[0] > 0:
                loc = parts[nums[0] - 1]
            cards.append({"path": href, "badges": badges, "loc": loc, "tips": tips,
                          "name": parts[lead] if len(parts) > lead else None})
    total = re.search(r"(?:Teams|Projects)\s*\((\d+)\)", soup.get_text(" ", strip=True))
    if total and int(total.group(1)) > len(seen):
        log(f"  WARN {year}{chal}: listing shows {len(seen)} of {total.group(1)} teams")
    return name or chal.rsplit("/", 1)[-1], cards


def parse_react_team(year: int, url: str, html: str) -> dict | None:
    soup = soup_of(html)
    # awards block
    badges = []
    p = soup.find(lambda t: t.name == "p" and "has received the following awards" in t.get_text())
    if p is not None:
        for sp in p.parent.find_all("span"):
            if sp.find_parent("p") is None:
                t = squash(sp.get_text(" "))
                if t:
                    badges.append(t)
    # location
    loc_name = loc_slug = None
    for a in soup.find_all("a", href=re.compile(r"^/locations/[^/]+")):
        loc_slug = a["href"].strip("/").split("/")[-1]
        loc_name = squash(a.get_text(" "))
        break
    # project title
    h2 = soup.find("h2", class_=re.compile(r"^projectTitle"))
    if h2 is None:
        proj = soup.find("div", class_=re.compile(r"^project-"))
        if proj is not None:
            h2 = proj.find("h2")
    if h2 is None:
        ep = soup.find("div", class_=re.compile(r"^editProject"))
        h2 = ep.find("h2") if ep else None
    title = squash(h2.get_text(" ")) if h2 is not None else None
    if year == 2017 and loc_name is None:
        bg = soup.find("div", class_=re.compile(r"^bgContent"))
        if bg is not None:
            divs = [squash(d.get_text(" ")) for d in bg.find_all("div") if not d.find("div")]
            loc_name = next((d for d in divs if d), None)
    if h2 is None or "has not shared any details yet" in soup.get_text(" "):
        # nominated team that never published its project write-up
        return {"title": title, "badges": list(dict.fromkeys(badges)), "loc_name": loc_name,
                "loc_slug": loc_slug, "description": None, "tags": [], "links": []}
    # body: block elements after the title, stopping at the sidebar / other tab panels
    items: list[tuple[bool, str]] = []
    panel = h2.find_parent("div", class_=re.compile(r"ReactTabs__TabPanel"))
    for el in h2.find_all_next(BLOCK_TAGS):
        if panel is not None and el.find_parent("div", class_=re.compile(r"ReactTabs__TabPanel")) is not panel:
            break
        if el.find_parent("div", class_=re.compile(r"^(?:sidebar|card-)")) is not None:
            continue
        if nested_block(el):
            continue
        text = squash(el.get_text(" "))
        if not text:
            continue
        is_head = el.name.startswith("h") and (
            bool(re.match(r"^headingLabels", " ".join(el.get("class", [])))) or len(text) <= 60)
        items.append((is_head, text))
    body, tags = sectioned(items)
    root = panel or soup
    return {
        "title": title, "badges": list(dict.fromkeys(badges)), "loc_name": loc_name, "loc_slug": loc_slug,
        "description": clean_lines(body), "tags": tags, "links": collect_links(root, url),
    }


def parse_2016(url: str, html: str) -> dict | None:
    soup = soup_of(html)
    head = soup.find("div", class_=re.compile(r"projectPageHead---content"))
    h1 = head.find("h1") if head else soup.find("h1")
    if h1 is None:
        return None
    badges = [squash(h.get_text(" ")) for h in soup.select("div[class*=ProjectVoteBox---inner] h3")]
    main = soup.find("div", class_=re.compile(r"ProjectDetail---main"))
    side = soup.find("div", class_=re.compile(r"ProjectDetail---sidebar"))
    loc_name = None
    if side is not None:
        for m in side.find_all("div", class_=re.compile(r"map---")):
            m.decompose()
        st = side.get_text(" | ", strip=True)
        m = re.search(r"Made in \| (.*?)(?: \| from the minds of|$)", st)
        if m:
            loc_name = ", ".join(x.strip() for x in m.group(1).split(" | ") if x.strip(" ,"))
    items: list[tuple[bool, str]] = []
    challenge = None
    if main is not None:
        cur = None
        for el in main.find_all("div", recursive=True):
            cls = " ".join(el.get("class", []))
            if "typography---title" in cls:
                txt = squash(el.get_text(" "))
                if txt.upper().startswith("THE CHALLENGE"):
                    challenge = squash(txt.split(":", 1)[-1])
                    cur = "challenge"
                else:
                    cur = txt
                    items.append((True, txt))
            elif "cms---cmsContainer" in cls and cur not in (None, "challenge"):
                items += [(False, t) for t in blocks_text(el)]
    body, _ = sectioned(items)
    links = collect_links(main, url) if main is not None else []
    if side is not None:
        links += collect_links(side, url)
    return {"title": squash(h1.get_text(" ")), "badges": badges, "loc_name": loc_name, "loc_slug": None,
            "description": clean_lines(body), "tags": [], "links": list(dict.fromkeys(links)),
            "challenge": challenge}


def react_records(year: int, limit: int | None) -> list[Project]:
    base = f"https://{year}.spaceappschallenge.org"
    chals = archive_challenges(year)
    log(f"  {year}: {len(chals)} challenges")
    cards = []
    for chal in chals:
        name, cs = archive_listing(year, chal)
        for c in cs:
            c["challenge"] = name
        cards += cs
    log(f"  {year}: {len(cards)} nominated teams on listings")
    if limit:
        cards = cards[:limit]
    out = []
    for c in cards:
        url = base + c["path"]
        html = get_html(url)
        if not html:
            # 2016 project slugs containing dots (".../projects/h.o.p.s") 404 on the static archive
            log(f"  {year}: missing {url}")
            continue
        d = parse_2016(url, html) if year == 2016 else parse_react_team(year, url, html)
        if d is None:
            log(f"  {year}: unparsed {url}")
            continue
        if not d["badges"] and not c["tips"]:
            continue   # card text only looked like a badge (e.g. a team called "Best …")
        badges = d["badges"] or c["badges"]
        loc_name = d["loc_name"] or c["loc"] or "Unknown location"
        loc_slug = d["loc_slug"] or slugify(loc_name)
        start, end = ARCHIVE_DATES.get(year, (None, None))
        segs = c["path"].strip("/").split("/")
        challenge = d.get("challenge") or c["challenge"]
        out.append(Project(
            id=f"{SOURCE}:{year}/{segs[2]}/{segs[-1]}",
            source=SOURCE,
            url=url,
            title=d["title"] or c["name"] or segs[-1],
            hackathon=Hackathon(
                id=f"{SOURCE}:{year}-{loc_slug}",
                name=f"NASA Space Apps Challenge {year} – {loc_name}",
                url=f"{base}/locations/{loc_slug}" if d["loc_slug"] else None,
                start=start, end=end, organizer="NASA"),
            tagline=f"Challenge: {challenge}" if challenge else None,
            description=d["description"],
            tech=d["tags"],
            links=d["links"],
            prizes=list(dict.fromkeys(badges)),
        ))
    return out


# --------------------------------------------------------------------------- 2013-2015 archives

def django_awards(year: int) -> tuple[list[dict], dict[str, list[str]]]:
    """[(path, title, location, label)] from global nominations & local awards, plus global prizes."""
    base = f"https://{year}.spaceappschallenge.org"
    html = get_html(base + ("/awards" if year == 2013 else "/awards/" if year == 2014 else "/award/")) or ""
    soup = BeautifulSoup(html, "lxml")
    entries: list[dict] = []
    extra: dict[str, list[str]] = {}
    if year == 2013:
        loc = None
        content = soup.find("div", id="content") or soup
        for el in content.find_all(["h4", "a"]):
            if el.name == "h4":
                loc = squash(el.get_text(" "))
            elif loc and re.match(r"^/project/[^/]+/?$", el.get("href", "")):
                entries.append({"path": el["href"].rstrip("/"), "title": squash(el.get_text(" ")),
                                "loc": loc, "label": "Global Nominee"})
        return entries, extra
    nom = soup.find(id="globalnomTab")
    if nom is not None:
        for li in nom.find_all("li", recursive=True):
            h2 = li.find("h2", recursive=False)
            if h2 is None:
                continue
            loc = squash(h2.get_text(" "))
            for item in li.find_all("li"):
                a = item.find("a", href=re.compile(r"^/project/"))
                if a is None:
                    continue
                label = squash(item.get_text(" ").replace(a.get_text(" "), "", 1)) or "Global Nominee"
                entries.append({"path": a["href"].rstrip("/"), "title": squash(a.get_text(" ")),
                                "loc": loc, "label": label})
    fin = soup.find(id="globalawardsTab")
    if fin is not None:
        for li in fin.find_all("li", class_=True):
            h = li.find(["h1", "h2"])
            cat = squash(h.get_text(" ")) if h else "Global Award"
            for a in li.find_all("a", href=re.compile(r"^/project/")):
                extra.setdefault(a["href"].rstrip("/"), []).append(f"Global Finalist – {cat}")
    win = soup.find(id="globalwinTab")
    if win is not None:
        for li in win.find_all("li"):
            h = li.find("h2")
            if h is None:
                continue
            for a in li.find_all("a", href=re.compile(r"^/project/")):
                extra.setdefault(a["href"].rstrip("/"), []).append(f"Global Winner – {squash(h.get_text(' '))}")
    m = re.search(r"window\.DATA\s*=\s*\{\s*voting:\s*\{\s*projects:\s*(\[.*?\])\s*[,}]", html, re.S)
    if m:
        try:
            for p in json.loads(m.group(1)):
                extra.setdefault(p["url"].rstrip("/"), []).append("People's Choice Finalist")
        except json.JSONDecodeError:
            pass
    return entries, extra


def parse_django_project(url: str, html: str) -> dict:
    soup = soup_of(html)
    col = soup.find("div", class_="nine") or soup.find("section", id="content") or soup
    em = col.find("em")
    summary = squash(em.get_text(" ")) if em else None
    challenge = None
    strong = col.find(lambda t: t.name == "strong" and "This project is solving the" in t.get_text())
    if strong is not None:
        a = strong.find("a") or strong.find_next("a")
        challenge = squash(a.get_text(" ")) if a else None
    items: list[tuple[bool, str]] = []
    # Most pages have a "Description" label before the write-up; older ones start right away.
    started = col.find(lambda t: t.name == "strong" and squash(t.get_text(" ")) == "Description") is None
    for el in col.find_all(BLOCK_TAGS + ["strong"]):
        text = squash(el.get_text(" "))
        if not started:
            if el.name == "strong" and text == "Description":
                started = True
            continue
        if el.name == "h1" or "This project is solving the" in text:
            continue
        if text.startswith("Project Information") or text in ("Team", "Team Members"):
            if el.name in ("h1", "h2", "h3", "h4", "strong"):
                break
        if el.name == "strong" or nested_block(el):
            continue
        if text:
            items.append((el.name.startswith("h") and len(text) <= 60, text))
    body, _ = sectioned(items)
    desc_lines = ([summary] if summary else []) + body
    return {"description": clean_lines(desc_lines), "challenge": challenge, "links": collect_links(col, url)}


def django_records(year: int, limit: int | None) -> list[Project]:
    base = f"https://{year}.spaceappschallenge.org"
    entries, extra = django_awards(year)
    # One project can sit under two headings: the city and its venue ("Bangalore, IN" and
    # "Bangalore"), or two cities of a joint team. Keep one record per project, filed under the
    # heading that gave it a global nomination, else the "City, CC" heading; union the labels.
    by_path: dict[str, list[dict]] = {}
    for e in entries:
        by_path.setdefault(e["path"], []).append(e)
    rows = []
    for path, es in by_path.items():
        locs = list(dict.fromkeys(e["loc"] for e in es))
        loc = next((e["loc"] for e in es if e["label"].startswith("Global Nominee")), None) \
            or next((l for l in locs if re.search(r", [A-Z]{2}$", l)), locs[0])
        rows.append({"path": path, "title": es[0]["title"], "loc": loc,
                     "labels": list(dict.fromkeys(e["label"] for e in es))})
    log(f"  {year}: {len(rows)} awarded projects")
    if limit:
        rows = rows[:limit]
    start, end = ARCHIVE_DATES.get(year, (None, None))
    out = []
    for r in rows:
        url = base + r["path"] + "/"
        html = get_html(url)
        if html is None:   # 2013 project URLs have no trailing slash
            url = base + r["path"]
            html = get_html(url)
        d = parse_django_project(url, html) if html else {"description": None, "challenge": None, "links": []}
        slug = r["path"].rstrip("/").rsplit("/", 1)[-1]
        out.append(Project(
            id=f"{SOURCE}:{year}/{slug}",
            source=SOURCE,
            url=url,
            title=r["title"] or slug,
            hackathon=Hackathon(id=f"{SOURCE}:{year}-{slugify(r['loc'])}",
                                name=f"NASA Space Apps Challenge {year} – {r['loc']}",
                                start=start, end=end, organizer="NASA"),
            tagline=f"Challenge: {d['challenge']}" if d["challenge"] else None,
            description=d["description"],
            links=d["links"],
            prizes=list(dict.fromkeys(r["labels"] + extra.get(r["path"], []))),
        ))
    return out


# --------------------------------------------------------------------------- main

def run_year(year: int, limit: int | None) -> list[Project]:
    log(f"== {year}")
    if year in DJANGO_YEARS:
        return django_records(year, limit)
    return react_records(year, limit)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max teams per year / nomination (smoke test)")
    ap.add_argument("--years", type=int, nargs="*", default=list(ALL_YEARS))
    args = ap.parse_args()
    years = set(args.years)
    records: list[Project] = []
    archive_years = [y for y in sorted(years) if y not in API_YEARS]
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {y: ex.submit(run_year, y, args.limit) for y in archive_years}
        if years & set(API_YEARS):
            log("== 2023+ (GraphQL)")
            records += api_records(years & set(API_YEARS), args.limit)
        for y in archive_years:
            got = futs[y].result()
            log(f"  {y}: {len(got)} records")
            records += got
    # Site boilerplate that leaks into write-ups ("SpaceApps is a NASA incubator innovation
    # program.", judging notices): drop any line shared by 5+ different records.
    line_freq = Counter(ln for p in records if p.description for ln in set(p.description.split("\n")))
    for p in records:
        if p.description:
            p.description = "\n".join(ln for ln in p.description.split("\n") if line_freq[ln] < 5) or None
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", records)
    hk = len({p.hackathon.id for p in records})
    with_desc = sum(1 for p in records if p.description)
    log(f"wrote {n} records, {hk} hackathons, {with_desc} with description -> data/raw/{SOURCE}.jsonl")


if __name__ == "__main__":
    main()
