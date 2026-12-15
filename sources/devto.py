"""DEV Community (dev.to) challenges and hackathons: winning submission articles.

DEV runs sponsored build challenges (and, before 2024, "DEV hackathons"). Winners are announced in
posts by the ``devteam`` account; each winning project is a DEV article embedded in that post.
All data comes from the public Forem API (no key):

- ``https://dev.to/api/articles?username=devteam&per_page=100&page=N``  -> every devteam post
- ``https://dev.to/api/articles/<id>``                                 -> winner post ``body_markdown``
- ``https://dev.to/api/articles/<user>/<slug>``                        -> one winning submission

Winner posts are the devteam posts titled "Congrats to the ... Winners!" / "... Winners, Announced!"
/ "Announcing ... Winners". Inside a post every ``{% embed|link|post https://dev.to/<user>/<slug> %}``
before the "What's next" / sponsor / prizes trailer is a winner; the nearest prize heading or bold
label above it is the prize. Writing-only challenges and writing prompts are skipped (essays, not
projects).

Usage: python -m sources.devto [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys
from urllib.parse import urlsplit

from locatio.http import FetchError, fetch, fetch_json, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "devto"
API = "https://dev.to/api"
HOST = "dev.to"
MAX_DESC = 8000

WINNER_TITLE = re.compile(r"winner", re.I)
ANNOUNCE = re.compile(r"^(congrat|announcing)|winners,? announced", re.I)
NOT_ANNOUNCE = re.compile(r"delay|update|big thread|will be announced|extending|\bjoin\b|is now live", re.I)
# Writing contests, explainers and badges: essays, not hackathon projects.
SKIP_CHALLENGE = re.compile(r"writing|computer science challenge", re.I)
WRITING = re.compile(r"\bwrit(e|es|ing|ers?)\b|\bessays?\b|explainer|echoes of experience|\bblog(ging)?\b", re.I)

EMBED = re.compile(r"\{%\s*(?:embed|link|post)\s+(\S+?)\s*%\}")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
BOLD_LINE = re.compile(r"^\s*\*\*([^*]+?)\*\*\s*:?\s*$")
CARD_OPEN = re.compile(r"\{%\s*card\s*%\}")
CARD_CLOSE = re.compile(r"\{%\s*endcard\s*%\}")
STOP = re.compile(r"what.?s next|sponsor|^(the )?prizes?$|^participants|^judges|^up next|"
                  r"next challenge|^about the|^in other news|^thank you", re.I)
LABEL_WORDS = re.compile(r"winner|prize|runner|honou?rable|\bbest\b|\bmost\b|prompt|category|track|award|"
                         r"\bplace\b|mention|choice|favou?rite|overall|edition|judges", re.I)
GENERIC = re.compile(r"^(and,? )?(our |the )?(top \d+ )?(grand prize )?winners?( are)?$|congrat|"
                     r"without further ado|^(meet |here are )?(our |the )winners|^winning projects?$|"
                     r"^and the winners", re.I)
LINK_HOSTS = re.compile(r"https?://(?:www\.)?(?:github\.com|gitlab\.com|bitbucket\.org|youtu\.be|youtube\.com|"
                        r"loom\.com|vimeo\.com|[\w-]+\.vercel\.app|[\w-]+\.netlify\.app|[\w-]+\.pages\.dev|"
                        r"huggingface\.co|codepen\.io|replit\.com|[\w-]+\.github\.io)[^\s)\]\"'<>]*")
META_TAGS = re.compile(r"challenge$|hackathon$|contest$|^showdev$|^devchallenge$")
# DEV's submission template opens every entry with "*This is a submission for the <X> Challenge*".
SUBMISSION_TEMPLATE = re.compile(r"^[\s_*>]*this is a submission for\b.*$", re.I | re.M)


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# ---------------------------------------------------------------- winner posts

def devteam_posts() -> list[dict]:
    posts: list[dict] = []
    page = 1
    while True:
        batch = fetch_json(f"{API}/articles", params={"username": "devteam", "per_page": 100, "page": page},
                           max_age=86400)
        if not batch:
            break
        posts.extend(batch)
        page += 1
    return posts


def is_winner_post(title: str) -> bool:
    return bool(WINNER_TITLE.search(title) and ANNOUNCE.search(title) and not NOT_ANNOUNCE.search(title))


def challenge_name(title: str) -> str:
    t = re.sub(r"[^\w\s\"'’:.,&+!?()/-]", "", title).strip()          # emoji
    t = re.sub(r"^(congrat(s|ulations)|announcing:?)\s+(to\s+)?", "", t, flags=re.I)
    t = re.sub(r"\s*[.!]*\s*now it.s time.*$", "", t, flags=re.I)
    t = re.sub(r"\s*(winners?(\s+and\s+runner-?ups)?)?(,?\s*announced)?\s*[!.]*$", "", t, flags=re.I)
    prev = None
    while prev != t:
        prev = t
        t = re.sub(r"^(the\s+)?winners?\s+of\s+", "", t, flags=re.I)
        t = re.sub(r"^(the|our)\s+", "", t, flags=re.I)
        t = re.sub(r"^(first(-ever)?|latest)\s+", "", t, flags=re.I)
    t = re.sub(r'^"([^"]+)"', r"\1", t.strip()).strip(" '")      # '"Hack the Planet" Contest'
    return t[0].upper() + t[1:] if t else title


def clean_label(s: str) -> str:
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_`]", "", s)
    s = re.sub(r"\s*(?:by|-|–|—|:)?\s*@[\w-]+.*$", "", s)                 # "Best X: @handle"
    s = re.sub(r"^[^\w(\"']+|[^\w)\"'?]+$", "", s.strip())               # emoji / punctuation ends
    s = re.sub(r"\s+", " ", s).strip()
    if re.search(r"runner", s, re.I):
        return "Runner-Up"
    if re.search(r"honou?rable mention", s, re.I):
        return "Honorable Mention"
    return s


def dev_path(url: str) -> tuple[str, str] | None:
    u = url if "://" in url else f"https://dev.to/{url.lstrip('/')}"
    parts = urlsplit(u)
    if parts.hostname not in ("dev.to", "www.dev.to"):
        return None
    segs = [p for p in parts.path.split("/") if p]
    if len(segs) != 2:
        return None
    return segs[0], segs[1]


def winners_in(body: str) -> list[tuple[str, str, str]]:
    """[(user, slug, prize)] for the submissions embedded in a winner post, in order."""
    body = re.sub(r"\A---\n.*?\n---\n", "", body, flags=re.S)
    l2 = l3 = bold = None
    cards = 0
    out: list[tuple[str, str, str]] = []
    for line in body.splitlines():
        if CARD_OPEN.search(line):
            cards += 1
        if CARD_CLOSE.search(line):
            cards = max(0, cards - 1)
        h = HEADING.match(line)
        if h:
            text = clean_label(h.group(2))
            if STOP.search(text):
                break
            # Inside a card a heading without prize words is the project's own title.
            if cards and not LABEL_WORDS.search(text):
                continue
            if len(h.group(1)) <= 2:
                l2, l3, bold = text, None, None
            else:
                l3, bold = text, None
            continue
        b = BOLD_LINE.match(line)
        if b:
            text = clean_label(b.group(1))
            if STOP.search(text):
                break
            bold = text
            continue
        for m in EMBED.finditer(line):
            p = dev_path(m.group(1))
            if not p or p[0] == "devteam":
                continue
            prize = next((x for x in (bold, l3, l2) if x and not GENERIC.search(x)), None) or "Winner"
            out.append((p[0], p[1], prize))
    return out


# ---------------------------------------------------------------- submissions

def md_text(md: str) -> str | None:
    t = re.sub(r"\A---\n.*?\n---\n", "", md, flags=re.S)
    t = re.sub(r"```.*?```", " ", t, flags=re.S)                        # code blocks
    t = SUBMISSION_TEMPLATE.sub("", t)
    t = re.sub(r"\{%.*?%\}", " ", t, flags=re.S)                         # liquid tags
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)                          # images
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)                       # links -> text
    t = re.sub(r"<[^>]+>", " ", t)                                       # html
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)                  # heading markers
    t = re.sub(r"^\s*>\s?", "", t, flags=re.M)                           # quotes
    t = re.sub(r"^\s*[-*+]\s+", "- ", t, flags=re.M)
    t = re.sub(r"(\*\*|__|\*|`|~~)", "", t)
    t = re.sub(r"^\s*(-{3,}|\|?[\s:|-]+\|[\s:|-]*)$", "", t, flags=re.M)  # rules, table separators
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n\s*", "\n\n", t).strip()
    if len(t) > MAX_DESC:
        t = t[:MAX_DESC].rsplit(" ", 1)[0] + " …"
    return t or None


def get_article(user: str, slug: str) -> dict | None:
    """Article JSON by path. When the author has since renamed their account the API path 404s,
    but the dev.to page 301-redirects to the new path; its ``data-article-id`` gives the id."""
    try:
        return fetch_json(f"{API}/articles/{user}/{slug}")
    except FetchError as e:
        if e.status != 404:
            raise
    try:
        html = fetch(f"https://dev.to/{user}/{slug}")
    except FetchError:
        return None
    m = re.search(r'data-article-id="(\d+)"', html)
    return fetch_json(f"{API}/articles/{m.group(1)}") if m else None


def submission_line(md: str) -> str:
    m = re.search(r"submission for[^\n]{0,300}", md[:1500], re.I)
    return m.group(0) if m else ""


def to_project(art: dict, prizes: list[str], hk: Hackathon) -> Project:
    md = art.get("body_markdown") or ""
    tags = art.get("tags") or art.get("tag_list") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",")]
    tech = []
    for t in tags:
        t = t.strip().lower()
        if t and not META_TAGS.search(t) and t not in tech:
            tech.append(t)
    tagline = (art.get("description") or "").strip()
    links: list[str] = []
    for m in LINK_HOSTS.finditer(md):
        u = m.group(0).rstrip(".,;:")
        if u not in links:
            links.append(u)
    return Project(
        id=f"{SOURCE}:{art['id']}",
        source=SOURCE,
        url=art["url"],
        title=art["title"].strip(),
        hackathon=hk,
        tagline=None if SUBMISSION_TEMPLATE.match(tagline) else tagline or None,
        description=md_text(md),
        tech=tech,
        links=links[:20],
        prizes=prizes,
    )


NAME_STOPWORDS = {"challenge", "the", "dev", "join", "our", "us", "for", "in", "on", "prizes", "of", "and",
                  "a", "to", "with", "winners", "winner", "congrats", "hackathon", "edition", "next", "latest"}


def name_words(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", s.lower())) - NAME_STOPWORDS


def launch_post(body: str, post: dict, by_path: dict[str, dict], tag_count: dict[str, int],
                name: str) -> dict | None:
    """The challenge's launch post. Candidates are earlier devteam posts linked from the
    announcement's text above the winners (the trailer links to *upcoming* challenges); the one
    sharing most title words with the challenge name wins, ties going to the most recent. With no
    candidate, the most recent earlier "Join/Announcing ..." post sharing a rare tag is used."""
    want = name_words(name)
    intro = body
    for line in body.splitlines():
        h = HEADING.match(line)
        if h and STOP.search(clean_label(h.group(2))):
            intro = body[: body.index(line)]
            break
    best = None
    for m in re.finditer(r"https://dev\.to(/devteam/[\w-]+)", intro):
        p = by_path.get(m.group(1))
        if (not p or p["path"] == post["path"] or p["published_at"] >= post["published_at"]
                or WINNER_TITLE.search(p["title"]) and not p["title"].lower().startswith("join")):
            continue
        key = (len(want & name_words(p["title"])), p["published_at"])
        if best is None or key > best[0]:
            best = (key, p)
    if best:
        return best[1]
    rare = {t for t in post.get("tag_list") or [] if tag_count.get(t, 0) <= 40}
    fallback = None
    for p in by_path.values():
        if (p["published_at"] < post["published_at"] and rare & set(p.get("tag_list") or [])
                and re.search(r"^(join|announcing|introducing)\b|is now live", p["title"], re.I)
                and (fallback is None or p["published_at"] > fallback["published_at"])):
            fallback = p
    return fallback


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the N most recent winner posts")
    args = ap.parse_args()
    set_interval(HOST, 1.0)   # the API answers bursts with 429s
    posts = devteam_posts()
    by_path = {p["path"]: p for p in posts}
    tag_count: dict[str, int] = {}
    for p in posts:
        for t in p.get("tag_list") or []:
            tag_count[t] = tag_count.get(t, 0) + 1
    winner_posts = [p for p in posts if is_winner_post(p["title"]) and not SKIP_CHALLENGE.search(p["title"])]
    winner_posts.sort(key=lambda p: p["published_at"])
    log(f"{len(posts)} devteam posts, {len(winner_posts)} winner announcements")
    if args.limit:
        winner_posts = winner_posts[-args.limit:]
    used: set[str] = set()
    out: list[Project] = []
    skipped_writing = missing = 0
    for i, post in enumerate(winner_posts, 1):
        full = fetch_json(f"{API}/articles/{post['id']}")
        body = full.get("body_markdown") or ""
        name = challenge_name(post["title"])
        slug = slugify(name)
        if slug in used:                         # e.g. a second "KendoReact Free Components Challenge"
            slug = f"{slug}-{post['published_at'][:7]}"
        used.add(slug)
        launch = launch_post(body, post, by_path, tag_count, name)
        hk = Hackathon(
            id=f"{SOURCE}:{slug}",
            name=name,
            url=launch["url"] if launch else post["url"],
            start=launch["published_at"][:10] if launch else None,
            end=None,
            organizer="DEV Community",
        )
        merged: dict[tuple[str, str], list[str]] = {}
        for user, s, prize in winners_in(body):
            ps = merged.setdefault((user, s), [])
            if prize not in ps:
                ps.append(prize)
        n = 0
        for (user, s), prizes in merged.items():
            if any(WRITING.search(p) for p in prizes):
                skipped_writing += 1
                continue
            try:
                art = get_article(user, s)
            except FetchError as e:
                art = None
                log(f"  {user}/{s}: {e.status}")
            if not art:
                log(f"  {user}/{s}: unavailable")
                missing += 1
                continue
            if WRITING.search(submission_line(art.get("body_markdown") or "")):
                skipped_writing += 1
                continue
            out.append(to_project(art, prizes, hk))
            n += 1
        log(f"[{i}/{len(winner_posts)}] {slug}: {n} winners ({len(merged)} embedded)")
    total = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {total} records; skipped {skipped_writing} writing entries, {missing} unavailable articles")


if __name__ == "__main__":
    main()
