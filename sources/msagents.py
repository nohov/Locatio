"""Microsoft AI Agents Hackathon 2025: category winners and honorable mentions.

1. Winners page https://microsoft.github.io/AI_Agents_Hackathon/winners/ (MkDocs HTML): one
   ``<h2>`` per category winner ("🥇 Best C# Agent – <project>") followed by a write-up and a
   link to the project's submission issue; an "Honorable Mentions" ``<ul>`` of
   ``<strong>name</strong>: blurb`` items without links.
2. Submissions are GitHub issues in microsoft/AI_Agents_Hackathon (issue-form Markdown:
   ``### Project Name``, ``### Description``, ``### Language & Framework``, repo/video URLs,
   ``### Team Members``). Winners link their issue; honorable mentions are looked up with the
   GitHub issue search API (title search inside the repo). Team members are never stored.

    python -m sources.msagents [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys

from bs4 import BeautifulSoup, Tag

from locatio.http import FetchError, fetch, fetch_json, set_interval
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "msagents"
PAGE = "https://microsoft.github.io/AI_Agents_Hackathon/winners/"
REPO = "microsoft/AI_Agents_Hackathon"
API = f"https://api.github.com/repos/{REPO}/issues"
HACK = Hackathon(
    id=f"{SOURCE}:ai-agents-hackathon-2025",
    name="Microsoft AI Agents Hackathon 2025",
    url="https://microsoft.github.io/AI_Agents_Hackathon/",
    start="2025-04-08",
    end="2025-04-30",
    organizer="Microsoft",
)
FORM_FIELDS = ("Project Name", "Description", "Language & Framework", "Project Repository URL",
               "Deployed Endpoint URL", "Project Video", "Team Members", "Registration Check")
DASH = re.compile(r"\s+[–—-]\s+")
NAME_SPLIT = re.compile(r"\s+[–—-]\s+|:\s+")


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def md_text(md: str) -> str:
    """Issue Markdown/HTML → plain text: drop code blocks, images, tags; keep link text."""
    md = re.sub(r"```.*?```", " ", md, flags=re.S)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", md)
    md = re.sub(r"<[^>]+>", " ", md)
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"^\s{0,3}#{1,6}\s*", "", md, flags=re.M)
    md = re.sub(r"(\*\*|__|`)", "", md)
    md = re.sub(r"^\s*[-*+]\s+", "- ", md, flags=re.M)
    md = re.sub(r"[ \t]+", " ", md)
    return re.sub(r"\n\s*\n+", "\n\n", md).strip()


def form(body: str) -> dict[str, str]:
    """Split an issue-form body into its top-level fields (inner ### headings stay in place)."""
    pat = re.compile(r"^#{1,3} (" + "|".join(map(re.escape, FORM_FIELDS)) + r")\s*$", re.M)
    marks = list(pat.finditer(body))
    out: dict[str, str] = {}
    for m, nxt in zip(marks, marks[1:] + [None]):
        v = body[m.end(): nxt.start() if nxt else len(body)].strip()
        if v and v != "_No response_":
            out.setdefault(m.group(1), v)
    return out


def issue(number: int) -> dict:
    return fetch_json(f"{API}/{number}")


def find_issue(name: str) -> dict | None:
    """Search submission issues whose title contains the project's short name."""
    key = DASH.split(name)[0].strip()
    res = fetch_json("https://api.github.com/search/issues",
                     params={"q": f"repo:{REPO} is:issue {key}"})
    for it in res.get("items") or []:
        t = it["title"].lower()
        if t.startswith(("project", key.lower())) and key.lower() in t:
            return issue(it["number"])
    return None


def record(name: str, prize: str, blurb: str, iss: dict | None) -> Project:
    """``name``/``blurb`` from the winners page; ``iss`` the submission issue (if found)."""
    title = NAME_SPLIT.split(name)[0].strip().strip('"“”')
    tagline = NAME_SPLIT.split(name, maxsplit=1)[1].strip() if NAME_SPLIT.search(name) else None
    desc, links, tech, url = blurb, [], [], f"{PAGE}"
    if iss:
        f = form(iss.get("body") or "")
        url = iss["html_url"]
        if f.get("Description"):
            desc = md_text(f["Description"])
        links = []  # first URL of each link field (later ones are usually docs/screenshots)
        for k in ("Project Repository URL", "Deployed Endpoint URL", "Project Video"):
            u = re.search(r"https?://[^\s)\]>\"']+", f.get(k, ""))
            if u and u.group(0).rstrip(".,") not in links:
                links.append(u.group(0).rstrip(".,"))
        tech = [t.strip().lower() for t in re.findall(r"^- \[[xX]\]\s*(.+)$", f.get("Language & Framework", ""), re.M)]
        tech += [l["name"].lower() for l in iss.get("labels") or [] if l["name"].lower() not in tech]
    return Project(
        id=f"{SOURCE}:{iss['number'] if iss else slug(title)}",
        source=SOURCE,
        url=url,
        title=title,
        hackathon=HACK,
        tagline=tagline,
        description=desc,
        tech=[t for t in tech if t not in ("project", "submission")],
        links=links,
        prizes=[prize],
    )


def winners(soup: BeautifulSoup) -> list[tuple[str, str, str, int | None]]:
    """(name, prize, page blurb, issue number) for category winners and honorable mentions."""
    art = soup.select_one("article")
    out = []
    for h2 in art.find_all("h2"):
        head = h2.get_text(" ", strip=True)
        if h2.get("id") == "honorable-mentions":
            ul = h2.find_next_sibling("ul")
            for li in ul.find_all("li", recursive=False):
                name = li.strong.get_text(" ", strip=True)
                blurb = li.get_text(" ", strip=True)[len(name):].lstrip(" :")
                out.append((name, "Honorable Mention", blurb, None))
            continue
        m = re.match(r"^\W*(Best .+?)\s+[–—-]\s+(.+)$", head)
        if not m:
            continue
        parts, num = [], None
        for sib in h2.next_siblings:
            if isinstance(sib, Tag) and sib.name == "h2":
                break
            if not isinstance(sib, Tag):
                continue
            for a in sib.find_all("a", href=True):
                n = re.search(r"/issues/(\d+)", a["href"])
                if n and num is None:
                    num = int(n.group(1))
            text = sib.get_text(" ", strip=True)
            if text and not text.startswith(("Technologies", "Learn more")) and not re.search(r"\(#\d+\)$", text):
                parts.append(text)
        prize = re.sub(r"\s+Winner$", "", m.group(1))
        out.append((m.group(2), prize, " ".join(parts), num))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max projects")
    args = ap.parse_args()
    set_interval("api.github.com", 7.0)  # unauthenticated search API: 10 requests/min

    rows = winners(BeautifulSoup(fetch(PAGE, max_age=7 * 86400), "lxml"))
    log(f"{len(rows)} winners on the page")
    if args.limit:
        rows = rows[: args.limit]
    out = []
    for name, prize, blurb, num in rows:
        try:
            iss = issue(num) if num else find_issue(name)
        except FetchError as e:
            log(f"  {name}: {e}")
            iss = None
        log(f"  {prize}: {name} -> {'#' + str(iss['number']) if iss else 'no issue'}")
        out.append(record(name, prize, blurb, iss))
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records")


if __name__ == "__main__":
    main()
