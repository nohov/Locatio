"""HackWinnerDB: community YAML database of hackathon winners (data CC BY 4.0).

Source: https://github.com/notsointresting/hackwinnerdb, shallow-cloned into
``data/work/hackwinnerdb``. Model: ``data/entries/*.yaml`` link a project
(``data/projects``) to a hackathon (``data/hackathons/<year>``) with its awards and a source URL.

Only entries NOT from Devpost are imported (Devpost is crawled separately): an entry is
dropped when its ``source.platform`` or its hackathon's ``platform`` is ``devpost``, or when any
of its URLs (submission, source, hackathon sources/website) is on devpost.com.

    python -m sources.hackwinnerdb [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from locatio.schema import RAW_DIR, ROOT, Hackathon, Project, write_jsonl

SOURCE = "hackwinnerdb"
REPO = "https://github.com/notsointresting/hackwinnerdb"
WORK = ROOT / "data" / "work" / "hackwinnerdb"
# Auto-import boilerplate the dataset puts in `summary` until a maintainer writes one.
PLACEHOLDER = re.compile(r"imported automatically|summary and source check are still pending", re.I)


def log(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


# --- minimal YAML (the subset the dataset uses: maps, block lists, plain/quoted/folded scalars) ---

def _scalar(s: str):
    s = s.strip()
    if not s or s in ("null", "~"):
        return None
    if s[0] == '"':
        return json.loads(s)
    if s[0] == "'":
        return s[1:-1].replace("''", "'")
    if s in ("true", "false"):
        return s == "true"
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if s == "[]":
        return []
    return s


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _strip_comment(s: str) -> str:
    if s.lstrip().startswith(("'", '"')):
        return s
    return re.sub(r"\s+#.*$", "", s)


def _block(lines: list[str], i: int, ind: int, style: str) -> tuple[str, int]:
    """Folded (>) or literal (|) block scalar whose lines are indented more than ``ind``."""
    parts: list[str] = []
    while i < len(lines) and (not lines[i].strip() or _indent(lines[i]) > ind):
        parts.append(lines[i].strip())
        i += 1
    while parts and not parts[-1]:
        parts.pop()
    if style.startswith("|"):
        return "\n".join(parts), i
    return re.sub(r"(?<!\n) ?\n(?!\n)", " ", "\n".join(parts)).strip(), i


def _value(rest: str, lines: list[str], i: int, ind: int):
    """Value after ``key:``; may continue on following, deeper-indented lines."""
    rest = _strip_comment(rest).strip()
    if rest in (">", ">-", "|", "|-", ">+", "|+"):
        return _block(lines, i, ind, rest)
    if rest:
        if rest[0] == '"' and not (len(rest) > 1 and rest.endswith('"') and not rest.endswith('\\"')):
            while i < len(lines):  # multi-line double-quoted scalar
                rest += " " + lines[i].strip()
                i += 1
                if rest.endswith('"'):
                    break
        else:
            while i < len(lines) and lines[i].strip() and _indent(lines[i]) > ind:
                rest += " " + lines[i].strip()  # folded plain scalar
                i += 1
        return _scalar(rest), i
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and (_indent(lines[i]) > ind or
                           (_indent(lines[i]) == ind and lines[i].lstrip().startswith("- "))):
        return _node(lines, i, _indent(lines[i]))
    return None, i


def _node(lines: list[str], i: int, ind: int):
    if lines[i].lstrip().startswith("- "):
        out: list = []
        while i < len(lines) and _indent(lines[i]) == ind and lines[i].lstrip().startswith("- "):
            item = lines[i][ind + 2:]
            if re.match(r"[\w-]+:(\s|$)", item):  # list of maps: re-indent the first key
                lines[i] = " " * (ind + 2) + item
                v, i = _node(lines, i, ind + 2)
            else:
                v, i = _value(item, lines, i + 1, ind)
            out.append(v)
            while i < len(lines) and not lines[i].strip():
                i += 1
        return out, i
    out_map: dict = {}
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if _indent(line) != ind:
            break
        m = re.match(r"\s*([\w-]+):(.*)$", line)
        if not m:
            break
        out_map[m.group(1)], i = _value(m.group(2), lines, i + 1, ind)
    return out_map, i


def load_yaml(path: Path) -> dict:
    lines = [l.rstrip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip() != "---"]
    return _node(lines, 0, 0)[0] if lines else {}


# --- import ---

def clone() -> None:
    if (WORK / ".git").exists():
        subprocess.run(["git", "-C", str(WORK), "pull", "-q", "--depth", "1"], check=False)
    else:
        WORK.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--depth", "1", REPO, str(WORK)], check=True)


def is_devpost_url(u) -> bool:
    return isinstance(u, str) and "devpost.com" in u.lower()


def entry_urls(e: dict, h: dict) -> list:
    src = e.get("source") or {}
    return [e.get("submission_url"), src.get("url"), h.get("website_url"), *(h.get("sources") or [])]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="max entries to examine")
    args = ap.parse_args()

    clone()
    data = WORK / "data"
    hacks = {d["id"]: d for d in map(load_yaml, sorted((data / "hackathons").rglob("*.yaml")))}
    projects = {d["id"]: d for d in map(load_yaml, sorted((data / "projects").glob("*.yaml")))}
    entry_files = sorted((data / "entries").glob("*.yaml"))
    if args.limit:
        entry_files = entry_files[: args.limit]
    log(f"{len(hacks)} hackathons, {len(projects)} projects, {len(entry_files)} entries")

    out: list[Project] = []
    platforms: dict[str, int] = {}
    skipped = 0
    for f in entry_files:
        e = load_yaml(f)
        h = hacks.get(e.get("hackathon_id")) or {}
        p = projects.get(e.get("project_id"))
        plat = ((e.get("source") or {}).get("platform") or h.get("platform") or "?").lower()
        platforms[plat] = platforms.get(plat, 0) + 1
        if plat == "devpost" or (h.get("platform") or "").lower() == "devpost" \
                or any(is_devpost_url(u) for u in entry_urls(e, h)):
            skipped += 1
            continue
        if not p or not h:
            log(f"  {f.name}: unresolved project/hackathon")
            continue
        summary = p.get("summary")
        desc = summary if summary and not PLACEHOLDER.search(summary) else None
        src = e.get("source") or {}
        links = [u for u in (p.get("website_url"), p.get("github_url"), p.get("demo_url"),
                             p.get("video_url")) if isinstance(u, str) and u.startswith("http")]
        orgs = h.get("organizer") or []
        out.append(Project(
            id=f"{SOURCE}:{p['id']}",
            source=SOURCE,
            url=e.get("submission_url") or src.get("url") or f"{REPO}/blob/main/data/entries/{f.name}",
            title=p.get("name") or p["id"],
            hackathon=Hackathon(
                id=f"{SOURCE}:{h['id']}",
                name=h.get("name") or h["id"],
                url=h.get("website_url") or (h.get("sources") or [None])[0],
                start=str(h["start_date"]) if h.get("start_date") else None,
                end=str(h["end_date"]) if h.get("end_date") else None,
                organizer=", ".join(orgs) if isinstance(orgs, list) and orgs else (orgs or None),
            ),
            tagline=p.get("tagline"),
            description=desc,
            tech=[t.lower() for t in p.get("technologies") or []],
            links=links,
            prizes=[a.get("title") or a.get("type") or "Winner" for a in e.get("awards") or []] or ["Winner"],
        ))

    log(f"entry platforms: {platforms}; skipped {skipped} Devpost entries")
    n = write_jsonl(RAW_DIR / f"{SOURCE}.jsonl", out)
    log(f"wrote {n} records, {len({p.hackathon.id for p in out})} hackathons")


if __name__ == "__main__":
    main()
