"""Hashnode hackathons: winners announced on Townhall, project write-ups on the winners' blogs.

1. ``https://townhall.hashnode.com/sitemap.xml`` (index of ``?page=1..5``) → posts whose slug
   contains ``winners`` (writeathons, giveaways, Dev Retro, bootcamp and OSS-grant posts excluded).
2. ``<post>.md`` — every Hashnode post has a Markdown alternate ("View as Markdown"). Winners
   are the article links (``%[url]`` embeds or ``[title](url)``) under award headings
   ("Grand Winner", "Runner ups", "Best Usage of CLI", ...); sections describing prize money,
   participation/swag prizes and how to claim prizes are skipped.
3. ``<article>.md`` on the winner's blog (Hashnode-hosted, custom domains too) → title and
   write-up; if the blog left Hashnode, the article HTML (``<article>`` text or meta description).

The public GraphQL API (gql.hashnode.com) now redirects to an announcement that reads require a
paid plan, so it is not used. One hackathon per winners post. Author names/handles are not stored.

    python -m sources.hashnode [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "hashnode"
TOWNHALL = "https://townhall.hashnode.com"
NOT_HACKATHON = re.compile(r"writeathon|giveaway|retro|bootcamp|oss-grant|referral")
SKIP_HEADING = re.compile(r"^prizes?$|how to claim|what'?s next|events? (you can|details)|interested in hosting"
                          r"|participation|participants|swag|conclusion|current and upcoming|4articles"
                          r"|new hackathon", re.I)
NOT_ARTICLE_HOSTS = re.compile(
    r"(^|\.)(hashnode\.com|hshno\.de|github\.com|githubusercontent\.com|youtube\.com|youtu\.be|twitter\.com"
    r"|x\.com|linkedin\.com|vercel\.com|vercel\.app|netlify\.app|netlify\.com|bug0\.com|amazon\.\w+"
    r"|discord\.gg|discord\.com|hashnode\.net)$")
LINK = re.compile(r"(?<!!)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\[?(https?://[^)\s\]]+)\]?\)")
GENERIC_TEXT = re.compile(r"\bhere\b|^(read|check|discover|explore|view|link)\b", re.I)
EMBED = re.compile(r"%\[(https?://[^\]\s]+)\]")
MENTION = re.compile(r"@\[([^\]]*)\]\(@[^)]*\)")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def heading_text(h: str) -> str:
    h = re.sub(r"[*_`]", "", h)
    h = re.sub(r"^[^\w$]+", "", h).strip()
    h = re.sub(r"[:\s]*\$[\d,]+.*$", "", h)
    return re.sub(r"[\s:]+$", "", re.sub(r"[^\w\s)'’&+/.,!?-]+$", "", h)).strip()


def is_article(url: str) -> bool:
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    return bool(host) and not NOT_ARTICLE_HOSTS.search(host) and len(p.path.strip("/")) > 3


def md_text(md: str) -> str:
    md = re.sub(r"```.*?```", " ", md, flags=re.S)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", md)
    md = EMBED.sub(" ", md)
    md = MENTION.sub("", md)
    md = re.sub(r"<[^>]+>", " ", md)
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"^\s{0,3}#{1,6}\s*", "", md, flags=re.M)
    md = re.sub(r"(\*\*|__|`)", "", md)
    md = re.sub(r"[ \t]+", " ", md)
    return re.sub(r"\n\s*\n+", "\n\n", md).strip()


def winners_posts() -> list[str]:
    idx = fetch(f"{TOWNHALL}/sitemap.xml", max_age=86400)
    urls: list[str] = []
    for page in re.findall(r"<loc>([^<]+)</loc>", idx):
        urls += re.findall(r"<loc>([^<]+)</loc>", fetch(page.replace("&amp;", "&"), max_age=86400))
    return [u for u in dict.fromkeys(urls)
            if "winners" in u.rsplit("/", 1)[-1] and not NOT_HACKATHON.search(u)]


def blurb_line(block: list[str]) -> str | None:
    """First text line of an entry's announcement text (prize, list and image lines skipped)."""
    for line in block:
        t = line.strip()
        if t and not t.startswith(("💸", "💰", "🎁", "* ", "- ", "[![", "Repo:")) \
                and not re.match(r"(Created|Creatd|Built|Made) by\b", t) and not re.fullmatch(r"[-*_ ]+", t):
            return t
    return None


def announced_title(text: str) -> tuple[str, str]:
    """(title, blurb) from a winners-post line such as "**Rec & Triv** is a web app … by @[Name](@h)"."""
    text = re.sub(r"\s*(?:by|from)\s+(?:@\[[^\]]*\]\(@[^)]*\)|\[[^\]]*\]\(https://hashnode\.com/@[^)]*\)).*$", "", text)
    text = re.sub(r"^Project:\s*", "", text)
    bold = re.match(r"^\*\*[“\"]?(.+?)[”\"]?\*\*", text)
    plain = md_text(text).strip(" .\"“”")
    # a trailing plain-text credit ("… by Jane Doe"), but not "powered/built/made by <Product>"
    credit = re.search(r"(?<!powered)(?<!built)(?<!made)(?<!driven)\s+by\s+[A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3}\.?$", plain)
    if credit:
        plain = plain[:credit.start()]
    title = re.sub(r"\s+by$", "", bold.group(1).strip()) if bold else plain
    return title, plain


def parse_post(md: str) -> list[dict]:
    """Winning entries in post order: {url, link_text, links, prize, title?, blurb?}.

    ``title``/``blurb`` come from the announcement text around the entry and are only used when
    the linked article is gone. Posts put that text either before every link or after it; the
    first entry decides which.
    """
    lines = md.strip().splitlines()
    path: dict[int, str] = {}
    skip_level: int | None = None
    started = False
    entries: list[dict] = []
    seen: set[str] = set()
    cur: dict | None = None
    bounds: list[int] = []  # headings and separators
    for i, line in enumerate(lines):
        if re.fullmatch(r"\s*(-{3,}|(\* ){2,}\*|\*{3,})\s*", line):
            bounds.append(i)
        h = re.match(r"^(#{1,6})\s+(.*)$", line)
        if h:
            bounds.append(i)
            if i == 0:
                continue  # the post title
            level, text = len(h.group(1)), heading_text(h.group(2))
            if skip_level is not None and level > skip_level:
                continue
            skip_level = level if SKIP_HEADING.search(text) else None
            path = {k: v for k, v in path.items() if k < level}
            path[level] = text
            started, cur = True, None
            continue
        if not started or skip_level is not None:
            continue
        found = [(None, u) for u in EMBED.findall(line)] + [(t, u) for t, u in LINK.findall(line)]
        found.sort(key=lambda tu: line.find(tu[1]))
        art = next(((t, u) for t, u in found if is_article(u)), None)
        if art and art[1] not in seen:
            seen.add(art[1])
            text = re.sub(r"[*\"“”]", "", art[0] or "").strip()
            cur = {"url": art[1], "link_text": None if GENERIC_TEXT.search(text) else text or None,
                   "links": [], "prize": path[max(path)] if path else None, "line": i}
            entries.append(cur)
            continue
        if cur is not None:
            for _, u in found:  # repo links following the entry ("Repo: [owner/name](…)")
                if "github.com" in u and u not in cur["links"]:
                    cur["links"].append(u)
    stops = sorted(set(bounds) | {e["line"] for e in entries} | {len(lines)})
    for e in entries:
        i = e["line"]
        prev = max(s for s in stops if s < i) if any(s < i for s in stops) else -1
        nxt = min(s for s in stops if s > i)
        e["before"], e["after"] = lines[prev + 1:i], lines[i + 1:nxt]
    side = "before" if entries and blurb_line(entries[0]["before"]) else "after"
    for e in entries:
        line = blurb_line(e[side])
        del e["before"], e["after"], e["line"]
        e["title"], e["blurb"] = announced_title(line) if line else (None, None)
    return entries


def article(url: str) -> tuple[str | None, str | None]:
    """(title, plain-text body) of a winner's write-up."""
    try:
        md = fetch(url.split("?")[0].rstrip("/") + ".md", retries=2)
        if md.lstrip().startswith("#"):
            title = md.lstrip().splitlines()[0].lstrip("# ").strip()
            body = md.lstrip().split("\n", 1)[1] if "\n" in md.lstrip() else ""
            return title, md_text(body) or None
    except FetchError:
        pass
    try:
        html = fetch(url, retries=2)
    except FetchError:
        return None, None
    soup = BeautifulSoup(html, "lxml")
    title = (soup.find("meta", property="og:title") or {}).get("content") or \
        (soup.title.get_text(strip=True) if soup.title else None)
    art = soup.find("article")
    if art:
        for x in art(["script", "style", "pre", "code", "nav", "header", "footer"]):
            x.decompose()
        text = re.sub(r"\n\s*\n+", "\n\n", art.get_text("\n")).strip()
        if len(text) > 200:
            return title, text
    desc = (soup.find("meta", property="og:description") or soup.find("meta", attrs={"name": "description"}) or {})
    return title, desc.get("content") if desc else None


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{3,}", s.lower())}


def hackathon(url: str, md: str) -> Hackathon:
    """Named after the winners post, plus the year it was published (several sponsors ran twice)."""
    slug = url.rsplit("/", 1)[-1]
    title = md.lstrip().splitlines()[0].lstrip("# ")
    name = re.sub(r"[^\w\s#+&.,'’-]", "", title)
    name = re.sub(r"\s*(Hackathon\s+)?Winners(\s+Announced)?!?\s*$", r" \1", name, flags=re.I).strip()
    if "hackathon" not in name.lower():
        name += " Hackathon"
    published = re.search(r'article:published_time" content="(\d{4})-', fetch(url, max_age=30 * 86400))
    if published and published.group(1) not in name:
        name += f" {published.group(1)}"
    return Hackathon(id=f"{SOURCE}:{slug}", name=name, url=url, organizer="Hashnode")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max winners posts")
    args = ap.parse_args()
    set_interval("townhall.hashnode.com", 1.0)

    posts = winners_posts()
    log(f"{len(posts)} winners posts")
    if args.limit:
        posts = posts[: args.limit]
    out: list[Project] = []
    for url in posts:
        md = fetch(url + ".md", max_age=30 * 86400)
        entries = parse_post(md)
        hk = hackathon(url, md)
        log(f"  {hk.name}: {len(entries)} winners")
        for e in entries:
            a_title, body = article(e["url"])
            expected = e["link_text"] or e["title"]
            if a_title and expected and not words(a_title) & words(expected):
                a_title = body = None  # redirected to a homepage / parked domain
            if body and re.match(r"I(?:'ve| have)? moved this (?:post|article)", body):
                body = None  # stub pointing to another blog
            title = (a_title or e["link_text"] or e["title"] or "").strip()
            if not body and e["blurb"] and len(e["blurb"]) > 30:
                body = e["blurb"]  # article deleted: keep the announcement's one-line summary
            if not title:
                log(f"    no title for {e['url']}, skipped")
                continue
            p = urlsplit(e["url"])
            out.append(Project(
                id=f"{SOURCE}:{p.hostname}{p.path.rstrip('/')}",
                source=SOURCE,
                url=e["url"],
                title=title,
                hackathon=hk,
                description=body,
                links=e["links"],
                prizes=[e["prize"] or "Winner"],
            ))
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records, {len({p.hackathon.id for p in out})} hackathons")


if __name__ == "__main__":
    main()
