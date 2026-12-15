"""Shared record schema for every source scraper.

One JSON object per line in ``data/raw/<source>.jsonl``. One record = one
winning project at one hackathon. A project that won at two hackathons is two
records with the same ``id`` and different ``hackathon.id``.
"""
from __future__ import annotations

import gzip
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Iterator

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"


@dataclass
class Hackathon:
    id: str                      # "<source>:<native id or slug>", e.g. "devpost:treehacks-2024"
    name: str
    url: str | None = None
    start: str | None = None     # "YYYY-MM-DD" when known
    end: str | None = None       # "YYYY-MM-DD" when known (submission deadline / end)
    organizer: str | None = None


@dataclass
class Project:
    id: str                      # "<source>:<native project id or slug>", stable across runs
    source: str                  # "devpost", "ethglobal", "devfolio", ...
    url: str
    title: str
    hackathon: Hackathon
    tagline: str | None = None
    description: str | None = None   # plain-text writeup, no HTML; None if unavailable
    tech: list[str] = field(default_factory=list)   # "built with" tags, lowercased
    links: list[str] = field(default_factory=list)  # repo / demo / video links
    prizes: list[str] = field(default_factory=list) # prize / track names won
    winner: bool = True          # only winners/finalists are written; keep True
    fetched_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def validate(self) -> None:
        src = self.source
        if not self.id.startswith(src + ":"):
            raise ValueError(f"id {self.id!r} must start with {src!r}:")
        if not self.hackathon.id.startswith(src + ":"):
            raise ValueError(f"hackathon.id {self.hackathon.id!r} must start with {src!r}:")
        if not self.title.strip():
            raise ValueError(f"{self.id}: empty title")
        if not self.url.startswith("http"):
            raise ValueError(f"{self.id}: bad url {self.url!r}")

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "Project":
        d = dict(d)
        d["hackathon"] = Hackathon(**d["hackathon"])
        return Project(**d)

    @property
    def key(self) -> tuple[str, str]:
        return (self.id, self.hackathon.id)


def _open(path: Path, mode: str):
    if path.suffix == ".gz":
        return gzip.open(path, mode + "t", encoding="utf-8")
    return open(path, mode, encoding="utf-8")


def write_jsonl(path: Path, projects: Iterable[Project]) -> int:
    """Write validated, (id, hackathon.id)-deduplicated records. Returns count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    seen: set[tuple[str, str]] = set()
    n = 0
    tmp = path.with_name(path.name.removesuffix(path.suffix) + ".tmp" + path.suffix)
    with _open(tmp, "w") as f:
        for p in projects:
            p.validate()
            if p.key in seen:
                continue
            seen.add(p.key)
            f.write(p.to_json() + "\n")
            n += 1
    tmp.replace(path)
    return n


def read_jsonl(path: Path) -> Iterator[Project]:
    with _open(path, "r") as f:
        for line in f:
            if line.strip():
                yield Project.from_dict(json.loads(line))


def read_all(raw_dir: Path = RAW_DIR) -> list[Project]:
    """All records from every source file, deduplicated by (id, hackathon.id).

    Two files may cover the same record (e.g. a live crawl and a public dataset
    dump). Live-crawl files beat dataset dumps (file names containing ``_hf``);
    within the same tier the longer description wins. Prizes are unioned, and a
    bare "Winner" label is dropped when real prize names exist.
    """
    best: dict[tuple[str, str], tuple[int, Project]] = {}
    for path in sorted(raw_dir.glob("*.jsonl")) + sorted(raw_dir.glob("*.jsonl.gz")):
        tier = 0 if "_hf" in path.name else 1
        for p in read_jsonl(path):
            old = best.get(p.key)
            if old is None:
                best[p.key] = (tier, p)
                continue
            old_tier, q = old
            if (tier, len(p.description or "")) > (old_tier, len(q.description or "")):
                keep, other, keep_tier = p, q, tier
            else:
                keep, other, keep_tier = q, p, old_tier
            prizes = list(dict.fromkeys(keep.prizes + other.prizes))
            if len(prizes) > 1:
                prizes = [x for x in prizes if x != "Winner"]
            keep.prizes = prizes
            best[p.key] = (keep_tier, keep)
    return [p for _, p in best.values()]
