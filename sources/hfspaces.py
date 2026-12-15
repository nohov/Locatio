"""Hugging Face–hosted hackathons: winning Spaces from public winner announcements.

Only Spaces named as winners/finalists in an official public announcement are recorded:

- Gradio Agents & MCP Hackathon 2025 ........ https://www.gradio.app/hackathon-winners
- MCP's 1st Birthday Hackathon (2025) ....... https://www.gradio.app/mcp-birthday-winners
- Build Small Hackathon 2026 (OpenBMB x HF) . https://huggingface.co/spaces/build-small-hackathon/prize-ledger
- Qai x Hugging Face Hackathon (Doha 2026) .. HF collections linked from
                                              https://huggingface.co/blog/qai-hackathon/qai-hf
- #HackathonSomosNLP 2022 / 2023 ............ the organisers' "Winners" HF collections

Per winning Space the public Hub API (``/api/spaces/<id>``) gives card metadata and the raw
``README.md`` gives the writeup used as ``description``. Spaces that were deleted or made
private keep the announcement's own one-line summary.

Usage: python -m sources.hfspaces [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from locatio.http import FetchError, fetch, fetch_json
from locatio.schema import RAW_DIR, Hackathon, Project, write_jsonl

SOURCE = "hfspaces"
HF = "https://huggingface.co"
SPACE_URL = re.compile(r"huggingface\.co/spaces/([^/?#\s]+/[^/?#\s]+)")
MEDALS = {"🥇": "1st place", "🥈": "2nd place", "🥉": "3rd place", "🏅": "🏅 award"}


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


@dataclass
class Winner:
    space: str                       # "<owner>/<name>"
    prizes: list[str]
    title: str | None = None         # as printed in the announcement
    summary: str | None = None       # announcement one-liner
    extra_links: list[str] = field(default_factory=list)


HACKATHONS = {
    "agents-mcp-hackathon-2025": Hackathon(
        id=f"{SOURCE}:agents-mcp-hackathon-2025",
        name="Gradio Agents & MCP Hackathon 2025",
        url=f"{HF}/Agents-MCP-Hackathon",
        start="2025-06-02", end="2025-06-10", organizer="Gradio / Hugging Face"),
    "mcp-1st-birthday": Hackathon(
        id=f"{SOURCE}:mcp-1st-birthday",
        name="MCP's 1st Birthday Hackathon",
        url=f"{HF}/MCP-1st-Birthday",
        start="2025-11-14", end="2025-11-30", organizer="Gradio / Hugging Face / Anthropic"),
    "build-small-hackathon-2026": Hackathon(
        id=f"{SOURCE}:build-small-hackathon-2026",
        name="Build Small Hackathon 2026",
        url=f"{HF}/build-small-hackathon",
        start="2026-06-05", end="2026-06-15", organizer="Hugging Face / Gradio / OpenBMB"),
    "qai-hackathon-2026": Hackathon(
        id=f"{SOURCE}:qai-hackathon-2026",
        name="Qai x Hugging Face Hackathon",
        url=f"{HF}/qai-hackathon",
        start="2026-11-05", end="2026-11-07", organizer="Hugging Face / Qai"),
    "somosnlp-hackathon-2022": Hackathon(
        id=f"{SOURCE}:somosnlp-hackathon-2022",
        name="#HackathonSomosNLP 2022",
        url=f"{HF}/somosnlp-hackathon-2022",
        organizer="SomosNLP / Hugging Face"),
    "somosnlp-hackathon-2023": Hackathon(
        id=f"{SOURCE}:somosnlp-hackathon-2023",
        name="#HackathonSomosNLP 2023",
        url=f"{HF}/somosnlp-hackathon-2023",
        organizer="SomosNLP / Hugging Face"),
}


def utf8(text: str) -> str:
    """gradio.app serves UTF-8 without a charset header; undo the latin-1 mis-decode."""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def clean(s: str | None) -> str | None:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s or None


def strip_emoji(title: str) -> str:
    """Drop decorative emoji/symbols at either end of a title."""
    t = re.sub(r"^[^\w\"'(\[]+", "", title)
    t = re.sub(r"[^\w\"')\].!?]+$", "", t)
    return t.strip() or title.strip()


# ---------------------------------------------------------------- announcements

def gradio_winners(url: str) -> list[Winner]:
    """gradio.app winners pages: <h1> section headings, then one <a href=space> card per winner.

    Card children: [award label / medal, title, one-line summary]."""
    soup = BeautifulSoup(utf8(fetch(url)), "lxml")

    def heading(h) -> str:
        return strip_emoji(clean(re.sub(r"\bWinners?\b", "", h.get_text(" ", strip=True))) or "")

    out: list[Winner] = []
    for a in soup.find_all("a", href=SPACE_URL):
        h1s = a.find_all_previous("h1")
        section = heading(h1s[0]) if h1s else ""
        # "<X> Category" headings are sub-sections of the preceding "Track N: ..." heading.
        if section.endswith("Category"):
            track = next((heading(h) for h in h1s[1:] if heading(h).startswith("Track")), None)
            if track:
                section = f"{track} – {section}"
        kids = [clean(d.get_text(" ", strip=True)) for d in a.find_all("div", recursive=False)]
        label, title, summary = (kids + [None, None, None])[:3]
        place = None
        for medal, name in MEDALS.items():
            if label and medal in label:
                place = name
                label = label.replace(medal, "")
        label = clean(re.sub(r"\$[\d,]+(?:\s*API Credits)?", "", label or "", flags=re.I))
        parts = [p for p in (section, label, place) if p]
        out.append(Winner(SPACE_URL.search(a["href"]).group(1), [" – ".join(parts)], title, summary))
    return out


def build_small_winners() -> list[Winner]:
    """Prize-ledger Space: one <section> per prize group (h2), one <a class=plate> per winner."""
    html = fetch(f"{HF}/spaces/build-small-hackathon/prize-ledger/raw/main/index.html")
    soup = BeautifulSoup(html, "lxml")
    out: list[Winner] = []
    for sec in soup.find_all("section"):
        h2 = sec.find("h2")
        group = clean(h2.get_text(" ", strip=True)) if h2 else None
        for a in sec.find_all("a", href=SPACE_URL):
            n = a.find(class_="n") or a.find(class_="astamp")
            label = clean(n.get_text(" ", strip=True)) if n else None
            if label:
                label = re.sub(r"^(\d+)(ST|ND|RD|TH)$", lambda m: m.group(1) + m.group(2).lower() + " place", label)
            title_el = a.find(class_="pname")
            desc_el = a.find(class_="pdesc")
            out.append(Winner(
                SPACE_URL.search(a["href"]).group(1),
                [" – ".join(p for p in (group, label) if p)],
                clean(title_el.get_text(" ", strip=True)) if title_el else None,
                clean(desc_el.get_text(" ", strip=True)) if desc_el else None,
            ))
    return out


def collection_spaces(slug: str, prize: str) -> list[Winner]:
    items = fetch_json(f"{HF}/api/collections/{slug}")["items"]
    return [Winner(it["id"], [prize]) for it in items if it.get("type") == "space"]


def qai_winners() -> list[Winner]:
    top = collection_spaces("qai-hackathon/top-3-winners-6af08397468ddf34f328a739", "Top 3 winner")
    fin = collection_spaces("qai-hackathon/finalists-list-of-15-6af082a2c854cb463bcdeb69", "Finalist (top 15)")
    tops = {w.space for w in top}
    for w in top:
        w.prizes.append("Finalist (top 15)")
    return top + [w for w in fin if w.space not in tops]


ANNOUNCEMENTS = [
    ("agents-mcp-hackathon-2025", lambda: gradio_winners("https://www.gradio.app/hackathon-winners")),
    ("mcp-1st-birthday", lambda: gradio_winners("https://www.gradio.app/mcp-birthday-winners")),
    ("build-small-hackathon-2026", build_small_winners),
    ("qai-hackathon-2026", qai_winners),
    ("somosnlp-hackathon-2022", lambda: collection_spaces(
        "somosnlp-hackathon-2022/hackathonsomosnlp-22-winners-and-honor-mentions-6526b64e7b79db4c1ca5d5ad",
        "Winner or honorable mention")),
    ("somosnlp-hackathon-2023", lambda: collection_spaces(
        "somosnlp-hackathon-2023/hackathonsomosnlp-23-winners-and-awarded-projects-6527ad9f77bceabaab32df72",
        "Winner or awarded project")),
]


# ---------------------------------------------------------------- Space cards

FRONT_MATTER = re.compile(r"\A---\s*\n.*?\n---\s*\n", re.S)
MD_SUBS = [
    (re.compile(r"<!--.*?-->", re.S), " "),
    (re.compile(r"```.*?```", re.S), " "),
    (re.compile(r"!\[[^\]]*\]\([^)]*\)"), " "),
    (re.compile(r"\[([^\]]*)\]\([^)]*\)"), r"\1"),
    (re.compile(r"<[^>]+>"), " "),
    (re.compile(r"\[!(?:NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]", re.I), " "),
    (re.compile(r"^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+", re.M), ""),
    (re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", re.M), " "),
    (re.compile(r"(\*\*|__|`|~~)"), ""),
    (re.compile(r"\s+"), " "),
]
BOILERPLATE = re.compile(r"Check out the configuration reference at \S+", re.I)
APP_STRINGS = [
    re.compile(r'(?:"""|\'\'\')(.*?)(?:"""|\'\'\')', re.S),
    re.compile(r'\b(?:title|description|article)\s*=\s*f?"([^"\n]{20,})"'),
    re.compile(r'\bst\.(?:markdown|write|title|header|subheader|caption|info)\(\s*f?["\']([^"\'\n]{20,})'),
    re.compile(r'\bgr\.(?:Markdown|HTML)\(\s*f?["\']([^"\'\n]{20,})'),
]
LOCAL_IMPORT = re.compile(r"^from\s+(\w+)\s+import\s+[^\n]*\b(?:article|description)\b", re.M)
LINK_HOSTS = re.compile(r"https?://(?:www\.)?(github\.com|youtu\.be|youtube\.com|loom\.com|vimeo\.com|"
                        r"x\.com|twitter\.com|linkedin\.com|drive\.google\.com)/[^\s)\]\"'<>]+")


def md_text(md: str) -> str | None:
    md = BOILERPLATE.sub("", FRONT_MATTER.sub("", md))
    for rx, rep in MD_SUBS:
        md = rx.sub(rep, md)
    md = md.strip()
    return md or None


def app_text(space: str, app_file: str) -> str | None:
    """Prose embedded in the Space's app (Gradio title/description/article, Streamlit markdown).

    Used only when README.md is the bare Spaces template."""
    try:
        src = fetch(f"{HF}/spaces/{space}/raw/main/{app_file}")
    except FetchError:
        return None
    for mod in LOCAL_IMPORT.findall(src):
        try:
            src += "\n" + fetch(f"{HF}/spaces/{space}/raw/main/{mod}.py")
        except FetchError:
            pass
    chunks: list[str] = []
    for rx in APP_STRINGS:
        for m in rx.finditer(src):
            t = md_text(m.group(1))
            if (t and len(t) >= 20 and t not in chunks
                    and not re.search(r"\bdef |import |\{\}|\bself\.", t)
                    and not re.search(r"\{[^}]*:[^}]*;", t)):          # inline CSS
                chunks.append(t)
    return clean(" ".join(chunks))[:6000] if chunks else None


def space_card(space: str) -> tuple[dict | None, str | None]:
    try:
        meta = fetch_json(f"{HF}/api/spaces/{space}")
    except FetchError as e:
        log(f"  {space}: api {e.status}")
        return None, None
    try:
        md = fetch(f"{HF}/spaces/{space}/raw/main/README.md")
    except FetchError:
        md = None
    return meta, md


def to_project(key: str, w: Winner) -> Project:
    meta, md = space_card(w.space)
    card = (meta or {}).get("cardData") or {}
    desc = md_text(md) if md else None
    if not desc and meta:
        desc = app_text(w.space, card.get("app_file") or "app.py")
    title = w.title or card.get("title") or w.space.split("/")[1].replace("-", " ").replace("_", " ")
    tags: list[str] = []
    for t in [(meta or {}).get("sdk")] + list(card.get("tags") or []):
        t = (t or "").strip().lower()
        if t and t not in tags:
            tags.append(t)
    links: list[str] = []
    for m in LINK_HOSTS.finditer(md or ""):
        u = m.group(0)
        u = u.rstrip(".,;")
        if u not in links:
            links.append(u)
    return Project(
        id=f"{SOURCE}:{w.space}",
        source=SOURCE,
        url=f"{HF}/spaces/{w.space}",
        title=strip_emoji(title),
        hackathon=HACKATHONS[key],
        tagline=w.summary or clean(card.get("short_description")),
        description=desc or w.summary,
        tech=tags,
        links=links[:20],
        prizes=w.prizes,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the first N winners per hackathon")
    args = ap.parse_args()
    out: list[Project] = []
    for key, collect in ANNOUNCEMENTS:
        winners = collect()
        # A Space that won several awards at one hackathon is one record with all its prizes.
        merged: dict[str, Winner] = {}
        for w in winners:
            if w.space in merged:
                merged[w.space].prizes += [p for p in w.prizes if p not in merged[w.space].prizes]
            else:
                merged[w.space] = w
        ws = list(merged.values())[: args.limit] if args.limit else list(merged.values())
        log(f"{key}: {len(winners)} awards -> {len(ws)} Spaces")
        out.extend(to_project(key, w) for w in ws)
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records")


if __name__ == "__main__":
    main()
