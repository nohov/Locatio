"""Build site/, the offline page for browsing the projects that clear the bar in kindling.bar.

    python -m kindling.ui        # standard library only; then open kindling.html

site/ holds index.html, the projects as projects.js and their pictures (see kindling/thumbnails.py)
in pictures/, a few dozen to a file. They are scripts, not JSON, so they also load from disk.
Publish that folder as it is.
"""
from __future__ import annotations

import base64
import csv
import gzip
import hashlib
import json
import re
import shutil
from pathlib import Path

from .bar import Verdict, builders, passing
from .schema import EMAIL, Project

ROOT = Path(__file__).resolve().parent.parent
RANKINGS_CSV = ROOT / "data" / "rankings.csv.gz"
TEMPLATE = Path(__file__).with_name("ui.html")
SEARCH = Path(__file__).with_name("search.js")
WRITEUP = 1500       # characters of each writeup the search can see
SITE = ROOT / "site"
OUT = ROOT / "kindling.html"   # opens the site
PACK = 30            # pictures to a file


def thumbnail(project_id: str) -> Path:
    return ROOT / "images" / (hashlib.sha1(project_id.encode()).hexdigest()[:12] + ".jpg")


def clip(text: str, limit: int) -> str:
    text = " ".join(EMAIL.sub("[email]", text).split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def record(row: dict, verdict: Verdict) -> list:
    """One project, in the order ui.html's ``read`` expects."""
    return [
        clip(row["title"], 140), clip(row["tagline"] or row["summary"], 300), row["source"], row["date"][:4],
        clip(row["hackathons"], 140), clip(row["prizes"], 160), row["url"], int(row["rank"] or 0),
        clip(row["nn_title"], 140), clip(row["nn_hackathon"], 100), verdict.topics, verdict.event if verdict.top else "", [], "",
        clip(verdict.writeup, WRITEUP), row["id"],
    ]


def personal(p: Project, topics: list[str]) -> list:
    """A builder's own project, in the same order. Links are the code, their website and their X profile."""
    return [
        clip(p.title, 140), clip(p.tagline or p.description or "", 300), p.source, (p.hackathon.start or "")[:4],
        clip(p.hackathon.name, 140), p.prizes[0], p.url, 0, "", "", topics, "personal", [x for x in p.links if x != p.url], "",
        clip(p.description or "", WRITEUP), p.id,
    ]


def ordered(rows: list[dict], kept: dict[str, Verdict], own: list[tuple[Project, list[str]]]) -> list[list]:
    """By source, then most technical first, then most original."""
    records = [personal(p, topics) for p, topics in own] + [record(r, kept[r["id"]]) for r in rows if r["id"] in kept]
    first = ("x", "github", "hackernews")
    return sorted(records, key=lambda r: (first.index(r[2]) if r[11] == "personal" else len(first), -len(r[10]), r[7] or float("inf")))


def pack(records: list[list]) -> list[str]:
    """Fills in each record's picture as "file.place", and returns the files."""
    pictured = [r for r in records if thumbnail(r[-1]).exists()]
    files = []
    for n, start in enumerate(range(0, len(pictured), PACK)):
        group = pictured[start:start + PACK]
        for place, r in enumerate(group):
            r[13] = f"{n}.{place}"
        pictures = [base64.b64encode(thumbnail(r[-1]).read_bytes()).decode("ascii") for r in group]
        files.append(f"(self.PICTURES ??= {{}})[{n}] = {json.dumps(pictures, indent=0)};\n")
    return files


def main() -> None:
    kept, own = passing(), builders()
    with gzip.open(RANKINGS_CSV, "rt", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    records = ordered(rows, kept, own)
    files = pack(records)
    shutil.rmtree(SITE / "pictures", ignore_errors=True)
    (SITE / "pictures").mkdir(parents=True)
    for n, text in enumerate(files):
        (SITE / "pictures" / f"{n}.js").write_text(text, encoding="ascii")
    lines = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in records)
    (SITE / "projects.js").write_text(f"self.PROJECTS = [\n{lines}\n];\n", encoding="utf-8")
    search = SEARCH.read_text(encoding="utf-8").replace("export function", "function")
    (SITE / "index.html").write_text(TEMPLATE.read_text(encoding="utf-8").replace("__SEARCH__", search), encoding="utf-8")
    OUT.write_text('<!doctype html><meta charset="utf-8"><title>Kindling</title><meta http-equiv="refresh" content="0; url=site/index.html"><a href="site/index.html">Open Kindling</a>\n')
    size = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file())
    print(f"{len(kept):,} of {len(rows):,} winners and {len(own):,} personal projects -> {SITE} ({size / 1e6:.1f} MB, {len(files)} picture files)")


if __name__ == "__main__":
    main()
