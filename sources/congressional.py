"""Congressional App Challenge (US House district app contests) winners, 2018-2025.

Each participating Member of the House runs a contest in their district and names one
winning app; the program's site publishes one narrative post per winner, e.g.
"JourneyKeep wins Rep. Emily Randall's 2025 Congressional App Challenge in Washington 6th
District". One record = one district winner; one hackathon = one (year, district) contest,
id ``congressional:<year>-<state><district>`` (at-large districts use ``00``).

Endpoint: the site's public WordPress REST API,
``GET https://www.congressionalappchallenge.us/wp-json/wp/v2/posts?categories=6&per_page=100&page=N``
(category 6 = blog, which holds the winner posts).

Winners are school students, so no personal names are stored: the title is the app name,
and the description keeps only the sentences about the app (with the students' names
removed); posts whose app name cannot be separated from a student's name are skipped.

Usage: python -m sources.congressional [--limit N]
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
from collections import Counter
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "congressional"
SITE = "https://www.congressionalappchallenge.us"
API = SITE + "/wp-json/wp/v2/posts"
CATEGORY = 6
FIELDS = "id,slug,date,link,title,content"

set_interval("www.congressionalappchallenge.us", 1.0)

STATES = {
    "alabama": "al", "alaska": "ak", "american samoa": "as", "arizona": "az", "arkansas": "ar",
    "california": "ca", "colorado": "co", "connecticut": "ct", "delaware": "de",
    "district of columbia": "dc", "florida": "fl", "georgia": "ga", "guam": "gu", "hawaii": "hi",
    "idaho": "id", "illinois": "il", "indiana": "in", "iowa": "ia", "kansas": "ks", "kentucky": "ky",
    "louisiana": "la", "maine": "me", "maryland": "md", "massachusetts": "ma", "michigan": "mi",
    "minnesota": "mn", "mississippi": "ms", "missouri": "mo", "montana": "mt", "nebraska": "ne",
    "nevada": "nv", "new hampshire": "nh", "new jersey": "nj", "new mexico": "nm", "new york": "ny",
    "north carolina": "nc", "north dakota": "nd", "northern mariana islands": "mp", "ohio": "oh",
    "oklahoma": "ok", "oregon": "or", "pennsylvania": "pa", "puerto rico": "pr", "rhode island": "ri",
    "south carolina": "sc", "south dakota": "sd", "tennessee": "tn", "texas": "tx", "utah": "ut",
    "vermont": "vt", "virgin islands": "vi", "virginia": "va", "washington": "wa",
    "west virginia": "wv", "wisconsin": "wi", "wyoming": "wy",
}
ORDINALS = {w: i for i, w in enumerate(
    "zeroth first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
    "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split())}

TITLE_WINS = re.compile(r"^(?P<app>.+?)\s+wins?\s+(?P<rest>.*Congressional App Challenge.*)$", re.I)
TITLE_REP = re.compile(r"^(?P<app>.+?)\s+(?P<rest>(?:Rep\.|Representative|Sen\.)\s.*(?:20\d\d) Congressional App Challenge.*)$")
SLUG_DISTRICT = re.compile(r"^(?:\d\d|20\d\d)-([a-z]{2})-?(\d{1,2}|al)(?:-\d+)?$")

ANNOUNCE = re.compile(r"has (?:named|selected|chosen|announced)|is (?:happy|proud|pleased) to announce|"
                      r"as the winners? of|\battends?\b|\battending\b|\bgrader\b|involved (?:with|in)|"
                      r"congratulat|^(?:Rep|Sen)\.|^Representative\b", re.I)
SCHOOLISH = re.compile(r"\b(?:School|Academy|High|College|University|Institute|Prep|Preparatory|Middle|"
                       r"Elementary|Center|Centre|Charter|Grader|grade|student|students|STEM|Magnet)\b")
NAME_STOP = {"The", "And", "Of", "From", "At", "A", "An", "Rep", "Dr", "Mr", "Ms", "Mrs", "Jr", "Sr",
             "II", "III", "IV"}
SENT_SPLIT = re.compile(r"(?<=[.!?”\"])\s+(?=[A-Z“\"])")
ABBREV = re.compile(r"\b(Rep|Reps|Sen|Dr|Mr|Mrs|Ms|St|Jr|Sr|Mt|Inc|Co|No|vs|U\.S|D\.C|e\.g|i\.e)\.\s+")
# a quote that introduces someone by name ("his name is Terris") is dropped as well
NAMING = re.compile(r"\b(?:name is|names are|called me|I am|I'm|I’m)\s+[A-Z][a-z]+\b(?!\s+(?:app|application|game))")
QUOTE = re.compile(r"\b(?:said|replied|says|explained|shared|stated|added|noted|wrote)[,:]?\s*[“\"”](?P<x>.+)$")
THEIR_APP = re.compile(r"\b[Tt]heir (?:app|application|project|game|website)\b,?\s+(?P<x>.+)$")
SUBMITTED = re.compile(r"\bsubmitted\s+(?P<x>.+)$")
CREATED_TO = re.compile(r"\bcreated (?:this|the|their) (?:app|application) (?P<x>(?:to|for|in order to|because) .+)$")
APP_FROM_CREATION = re.compile(r"inspired (?:the )?creation of\s+(?P<app>.+?),\s+(?:the )?(?:students?|team|they|he|she)\b")
APP_FROM_THEIR = re.compile(r"\b[Tt]heir app,?\s+(?:called |named |titled )?(?P<app>.+?)\s+(?:is|was|helps|allows|uses|aims|"
                            r"provides|lets|enables|connects|serves|gives|offers|makes|can|will|teaches|"
                            r"tracks|combines|turns|brings)\b")
APP_FROM_SUBMITTED = re.compile(r"\bsubmitted\s+(?P<app>[^,]+?)\s*,\s+an?\s")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def squash(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def unq(s: str) -> str:
    return squash(htmllib.unescape(s)).replace("\\’", "’").replace("\\'", "'")


def all_posts() -> list[dict]:
    posts, page = [], 1
    while True:
        try:
            body = json.loads(fetch(API, params={"categories": CATEGORY, "per_page": 100, "page": page,
                                                 "_fields": FIELDS}, max_age=86400, timeout=120))
        except FetchError as e:
            if e.status == 400:   # WordPress: page number beyond the last page
                break
            raise
        posts += body
        if len(body) < 100:
            break
        page += 1
    log(f"{len(posts)} blog posts")
    return posts


def parse_title(t: str) -> tuple[str, str] | None:
    m = TITLE_WINS.match(t) or TITLE_REP.match(t)
    if not m or not m.group("app").strip():
        return None
    return m.group("app").strip(" .:-–—\"“”"), m.group("rest")


def year_of(rest: str, slug: str, date: str) -> int:
    m = re.search(r"(20\d\d) Congressional App Challenge", rest)
    if m:
        return int(m.group(1))
    m = re.match(r"^(\d\d)-", slug)
    if m:
        return 2000 + int(m.group(1))
    m = re.match(r"^(20\d\d)-", slug)
    if m:
        return int(m.group(1))
    y, mo = int(date[:4]), int(date[5:7])
    return y if mo >= 9 else y - 1   # winners are announced Dec-Mar after the fall contest


def district_of(rest: str, slug: str) -> tuple[str, int] | None:
    m = SLUG_DISTRICT.match(slug)
    if m:
        return m.group(1), 0 if m.group(2) == "al" else int(m.group(2))
    m = re.search(r"\(([A-Z]{2})-(\d{1,2}|AL)\)", rest)
    if m:
        return m.group(1).lower(), 0 if m.group(2) == "AL" else int(m.group(2))
    low = rest.lower().replace("’", "'")
    for name in sorted(STATES, key=len, reverse=True):
        i = low.find(name)
        if i < 0:
            continue
        tail = low[i + len(name):]
        if re.match(r"^'?s?'?\s+at[- ]large", tail):
            return STATES[name], 0
        m = re.match(r"^'?s?'?\s+(\d{1,2})(?:st|nd|rd|th)?\b", tail)
        if m:
            return STATES[name], int(m.group(1))
        m = re.match(r"^'?s?'?\s+([a-z]+)\b", tail)
        if m and m.group(1) in ORDINALS:
            return STATES[name], ORDINALS[m.group(1)]
    return None


def representative(rest: str) -> str | None:
    m = re.search(r"(Rep\.|Representative|Sen\.)\s+(.+?)(?:’s|'s|’|')?\s+(?:\(|20\d\d |Congressional)", rest)
    if m:
        return f"Rep. {m.group(2).strip()}" if m.group(1) != "Sen." else f"Sen. {m.group(2).strip()}"
    m = re.search(r"represented by (.+)$", rest)
    return f"Rep. {m.group(1).strip(' .')}" if m else None


def paragraphs(content: str) -> list[str]:
    soup = BeautifulSoup(content, "lxml")
    out = []
    for el in soup.find_all(["p", "li", "h2", "h3", "h4", "blockquote"]):
        if el.find_parent(["p", "li", "blockquote"]) is not None:
            continue
        t = unq(el.get_text(" "))
        if t:
            out.append(t)
    return out


def links_of(content: str) -> list[str]:
    soup = BeautifulSoup(content, "lxml")
    out = []
    for f in soup.find_all("iframe"):
        src = f.get("src") or f.get("data-src") or ""
        m = re.search(r"youtube(?:-nocookie)?\.com/embed/([\w-]{6,})", src)
        if m:
            out.append(f"https://www.youtube.com/watch?v={m.group(1)}")
    for a in soup.find_all("a", href=True):
        u = a["href"].strip()
        host = urlsplit(u).netloc.lower()
        if u.startswith("http") and not any(h in host for h in (
                "congressionalappchallenge.us", "house.gov", "facebook.com", "twitter.com", "x.com",
                "instagram.com", "linkedin.com")):
            out.append(u)
    return list(dict.fromkeys(out))


def name_tokens(paras: list[str]) -> set[str]:
    """Capitalised words of the student names given in the announcement sentences."""
    segs = []
    for p in paras:
        for pat in (r"has (?:named|selected|chosen)\s+(?P<s>.+?)\s+as (?:the |a )?winners?",
                    r"\bcreated by\s+(?P<s>[^.]+?)\.(?:\s|$|[A-Z])",
                    r"’s\s+(?P<s>[A-Z][^.]*?)\s+submitted\b", r"'s\s+(?P<s>[A-Z][^.]*?)\s+submitted\b",
                    r"(?:^|\.\s+)(?P<s>[A-Z][^.’']*?)\s+submitted\b",
                    r"[Cc]ongratulations to\s+(?P<s>[^.!]+?)(?:\s+(?:for|on|of|from)\b|[.!])",
                    r"winner(?:s)? (?:is|are|was|were)\s+(?P<s>[^.]+?)(?:\s+(?:of|from)\b|[.,])"):
            segs += [m.group("s") for m in re.finditer(pat, p)]
    toks: set[str] = set()
    for seg in segs:
        seg = re.sub(r"\([^)]*\)", " ", seg)
        for part in re.split(r",|\band\b|&", seg):
            # "11th grader Aubrey Baker", "... Mathematics students Owen Lee" -> the trailing name
            part = re.split(r"\b(?:graders?|students?|seniors?|juniors?|sophomores?|freshm[ae]n)\s+", part.strip())[-1]
            part = re.split(r"\s+(?:of|from|at|who|a|an)\s+", part.strip())[0].strip()
            if not part or not part[0].isupper() or SCHOOLISH.search(part):
                continue
            words = [w.strip("’'.()") for w in part.split()]
            if not (1 <= len(words) <= 5) or not all(w[:1].isupper() for w in words if w):
                continue
            toks |= {w for w in words if len(w) > 1 and w not in NAME_STOP}
    return toks


def has_name(s: str, toks: set[str]) -> bool:
    return any(re.search(rf"(?<![\w-]){re.escape(t)}(?![\w-])", s) for t in toks)


def rescue(sentence: str) -> str | None:
    for pat, fmt in ((QUOTE, "{x}"), (THEIR_APP, "{x}"), (SUBMITTED, "{x}"), (CREATED_TO, "The app was created {x}")):
        m = pat.search(sentence)
        if m:
            x = m.group("x").strip().rstrip("”\"").strip()
            return fmt.format(x=x[:1].upper() + x[1:]) if x else None
    return None


def describe(paras: list[str], boiler: set[str], toks: set[str]) -> str | None:
    out = []
    for p in paras:
        if p[:60] in boiler:
            continue
        kept = []
        # protect "Rep. X" style abbreviations and initials ("Timothy M. Kennedy") from the splitter
        protected = re.sub(r"\b([A-Z])\.(?=\s+[A-Z])", "\\1\u2024", ABBREV.sub(lambda m: m.group(1) + "\u2024 ", p))
        for s in SENT_SPLIT.split(protected):
            s = s.replace("\u2024", ".").strip()
            if not s:
                continue
            if s.startswith(("When asked", "Their app")) or has_name(s, toks) or ANNOUNCE.search(s):
                s = rescue(s)
            elif not toks and re.search(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", s):
                # names unknown: a capitalised word pair may be a person, keep only the app part
                s = rescue(s)
            if s and not has_name(s, toks) and not ANNOUNCE.search(s) and not NAMING.search(s):
                kept.append(s)
        if kept:
            out.append(" ".join(kept))
    text = "\n".join(dict.fromkeys(out)).strip()
    return text or None


def app_name(paras: list[str]) -> str | None:
    for p in paras:
        for pat in (APP_FROM_CREATION, APP_FROM_THEIR, APP_FROM_SUBMITTED):
            m = pat.search(p)
            if m and 0 < len(m.group("app")) <= 120:
                return m.group("app").strip(" .,\"“”")
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    posts = all_posts()
    winners = []
    for p in posts:
        t = unq(p["title"]["rendered"])
        pt = parse_title(t)
        if pt:
            winners.append((p, t, *pt))
    log(f"{len(winners)} winner posts")
    paras_by_id = {p["id"]: paragraphs(p["content"]["rendered"]) for p, *_ in winners}
    freq = Counter(x[:60] for ps in paras_by_id.values() for x in set(ps))
    boiler = {k for k, n in freq.items() if n >= 4}
    if args.limit:
        winners = winners[: args.limit]
    records, skipped, no_names = [], Counter(), 0
    for p, full_title, app, rest in winners:
        paras = paras_by_id[p["id"]]
        toks = name_tokens(paras)
        no_names += not toks
        year = year_of(rest, p["slug"], p["date"])
        dist = district_of(rest, p["slug"])
        if dist is None:
            skipped["no district"] += 1
            log(f"  skip (district?): {full_title}")
            continue
        title = app
        if has_name(title, toks) or re.search(r"\b(?:students?|team)\b", title, re.I) and not toks:
            alt = app_name(paras)
            if alt is None or has_name(alt, toks):
                skipped["title is a student name, no app name"] += 1
                log(f"  skip (name in title): {p['link']}")
                continue
            title = alt
        st, num = dist
        code = f"{st.upper()}-{num:02d}" if num else f"{st.upper()}-AL"
        rep = representative(rest)
        records.append(Project(
            id=f"{SOURCE}:{p['slug']}",
            source=SOURCE,
            url=p["link"],
            title=title,
            hackathon=Hackathon(
                id=f"{SOURCE}:{year}-{st}{num:02d}",
                name=f"{year} Congressional App Challenge – {code}",
                organizer=f"Office of {rep}" if rep else "U.S. House of Representatives",
            ),
            description=describe(paras, boiler, toks),
            links=links_of(p["content"]["rendered"]),
            prizes=["District winner"],
        ))
    # The same winner is sometimes posted twice (slug suffix "-2", "24-pa-03" vs "24-pa03").
    best: dict[tuple[str, str], Project] = {}
    for r in records:
        k = (r.hackathon.id, re.sub(r"[^a-z0-9]", "", r.title.lower()))
        if k not in best or len(r.description or "") > len(best[k].description or ""):
            best[k] = r
    skipped["duplicate post"] = len(records) - len(best)
    records = list(best.values())
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", records)
    log(f"wrote {n} records, {len({r.hackathon.id for r in records})} hackathons; skipped {dict(skipped)}; "
        f"{no_names} posts had no extractable student names (strict sentence filter used)")


if __name__ == "__main__":
    main()
