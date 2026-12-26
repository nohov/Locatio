"""Small pictures for the projects on the page, saved in ``images/``. Projects without a good one are shown as text.

- X: the picture or video still from the post, from X pages cached in data/work/ (not in git).
- Anything with a YouTube demo: the video's still.
- Otherwise the project's own website: the preview image it offers for link previews (og:image).
  GitHub's automatic repository cards are skipped; they are only text, unreadable at this size.

    python -m kindling.thumbnails    # macOS only, uses its sips tool; skips pictures already saved
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .bar import builders, passing
from .schema import ROOT, Project, read_all
from .ui import thumbnail

CACHE = ROOT / "data" / "work" / "builders"
WIDTH = 288          # twice the size shown, for sharp screens
MIN_BYTES = 2200     # a smaller file is a blank or nearly black frame
MAX_BYTES = 12_000_000
WORKERS = 16

YOUTUBE = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:\S*&)?v=|embed/|shorts/|live/))([\w-]{11})")
META = re.compile(r"<meta\b[^>]*\b(?:property|name)\s*=\s*[\"']?(?:og:image|twitter:image)(?::src|:url)?[\"'\s][^>]*>", re.I)
NO_PREVIEW = re.compile(r"^https?://([\w-]+\.)*(github\.com|x\.com|twitter\.com|devpost\.com|news\.ycombinator\.com|youtube\.com|youtu\.be)(/|$)", re.I)


def get(url: str, limit: int) -> bytes:
    if not re.match(r"https?://", url, re.I):
        raise ValueError(url)
    request = urllib.request.Request(urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~"), headers={"User-Agent": "idea-bank/1.0"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read(limit)


def preview(page: str, url: str) -> str | None:
    """The picture a web page offers for link previews."""
    for tag in META.findall(page):
        content = re.search(r"\bcontent\s*=\s*(?:\"([^\"]+)\"|'([^']+)')", tag, re.I)
        if content:
            image = urllib.parse.urljoin(url, html.unescape(content[1] or content[2]).strip())
            return None if "opengraph.githubassets.com" in image else image
    return None


def post_pictures() -> dict[str, str]:
    out = {}
    for path in (CACHE / "x").glob("*.json"):
        for post in json.loads(path.read_text(encoding="utf-8")).get("results") or []:
            media = (post.get("media") or {}).get("all")
            if media:
                out[f"x:{post['id']}"] = media[0].get("thumbnail_url") or media[0]["url"]
    return out


def candidates(p: Project, posts: dict[str, str]):
    """Picture addresses to try, best first."""
    if p.id in posts:
        yield posts[p.id]
    links = [p.url, *p.links]
    for link in links:
        if video := YOUTUBE.search(link):
            yield f"https://i.ytimg.com/vi/{video[1]}/mqdefault.jpg"
    site = p.url if p.source in ("github", "hackernews") else next((link for link in links if not NO_PREVIEW.match(link)), "")
    if site and not NO_PREVIEW.match(site):
        if image := preview(get(site, 500_000).decode("utf-8", "ignore"), site):
            yield image


def save(p: Project, posts: dict[str, str]) -> bool:
    out = thumbnail(p.id)
    if out.exists():
        return True
    try:
        for url in candidates(p, posts):
            with tempfile.TemporaryDirectory() as tmp:
                source, small = Path(tmp, "in"), Path(tmp, "out.jpg")
                try:
                    source.write_bytes(get(url, MAX_BYTES))
                except (OSError, ValueError):
                    continue
                subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "55", "--resampleWidth", str(WIDTH), str(source), "--out", str(small)],
                               capture_output=True, timeout=30)
                if small.exists() and small.stat().st_size >= MIN_BYTES:
                    out.write_bytes(small.read_bytes())
                    return True
    except Exception as error:   # any of 3,000 strangers' sites can fail in its own way; that project just goes without
        print(f"[thumbnails] {p.id}: {type(error).__name__}", file=sys.stderr)
    return False


def main() -> None:
    kept, posts = passing(), post_pictures()
    projects = [p for p, _ in builders()] + list({p.id: p for p in read_all() if p.id in kept}.values())
    thumbnail("").parent.mkdir(exist_ok=True)
    with ThreadPoolExecutor(WORKERS) as pool:
        done = list(pool.map(lambda p: save(p, posts), projects))
    have, total = Counter(p.source for p, ok in zip(projects, done) if ok), Counter(p.source for p in projects)
    print(f"{sum(done):,} of {len(done):,} projects have a picture: " + ", ".join(f"{s} {have[s]}/{n}" for s, n in total.most_common(5)))


if __name__ == "__main__":
    main()
