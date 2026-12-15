"""Render RANKINGS.md, IDEAS.md and data/ideas.csv from data/rankings.csv.gz.

    python -m locatio.report [--top 300] [--ideas 150]
    python -m locatio.report --candidates 1500     # write curation candidates and exit

Steps (see docs/METHOD.md):

1. Start from the ranked projects (rank order = length-adjusted novelty).
2. Curation: if ``data/curation.jsonl`` exists, keep only projects judged to be
   a clear software / hardware / data-science / game idea that is not just a
   persona; projects without a judgement are dropped.
3. Diversity: walk in rank order and fold any project with cosine >= 0.80 to
   an already-listed one into it as "(+N similar)"; skip projects from a
   hackathon that already has --max-per-hackathon (3) listed entries.

Every sentence about a project is copied from its record (title, tagline or
first description sentence, hackathon, prizes); nothing is generated.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np

from .rank import FINAL_EMB, RANKINGS_CSV, clean_description, open_csv
from .schema import ROOT, read_all

RANKINGS_MD = ROOT / "RANKINGS.md"
IDEAS_MD = ROOT / "IDEAS.md"
IDEAS_CSV = ROOT / "data" / "ideas.csv"
CURATION = ROOT / "data" / "curation.jsonl"
CANDIDATES = ROOT / "data" / "work" / "curation_candidates.jsonl"
SEP = " | "

DIVERSITY_SIM = 0.80
MAX_PER_HACKATHON = 3
ELIGIBLE_KINDS = frozenset({"software", "hardware", "data_science", "game"})
CANDIDATE_CHARS = 1200

IDEAS_FIELDS = [
    "position", "rank", "novelty_adj", "novelty", "id", "title", "pitch", "kind", "source",
    "hackathons", "prizes", "url", "nn_title", "nn_hackathon", "nn_sim", "similar_count",
    "similar_ids",
]


def log(msg: str) -> None:
    print(f"[report] {msg}", file=sys.stderr, flush=True)


def resolve_csv(path: Path) -> Path:
    """``path`` if it exists, else its gzipped / plain counterpart."""
    if path.exists():
        return path
    alt = path.with_suffix("") if path.suffix == ".gz" else path.with_name(path.name + ".gz")
    if alt.exists():
        return alt
    sys.exit(f"{path} not found: run `python -m locatio.rank` first")


def load(path: Path = RANKINGS_CSV) -> list[dict]:
    """Rows of a rankings CSV, plain or gzipped (decided by the .gz suffix)."""
    with open_csv(path) as f:
        return list(csv.DictReader(f))


def ranked_rows(rows: list[dict]) -> list[dict]:
    """Ranked projects in rank order."""
    return sorted((r for r in rows if r["rank"]), key=lambda r: int(r["rank"]))


def _split(s: str) -> list[str]:
    return [x for x in s.split(SEP) if x] if s else []


def _cell(s: str, limit: int | None = None) -> str:
    """Make a string safe for a single markdown table cell."""
    s = " ".join((s or "").split())
    if limit and len(s) > limit:
        s = s[: limit - 1].rsplit(" ", 1)[0] + "\u2026"
    return s.replace("|", "\\|")


def _link(title: str, url: str) -> str:
    t = _cell(title).replace("[", "\\[").replace("]", "\\]")
    return f"[{t}]({url})" if url else t


def pitch(row: dict) -> str:
    return row["tagline"] or row["summary"]


# ---------------------------------------------------------------------- curation

def load_curation(path: Path = CURATION) -> dict[str, dict] | None:
    """Judgements by project id, or None when no curation file exists."""
    if not path.exists():
        return None
    out: dict[str, dict] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                out[d["id"]] = d
    return out


def is_eligible(entry: dict | None) -> bool:
    """A judged project is listed iff it is a clear, buildable tech idea, not a persona."""
    return (
        entry is not None
        and entry.get("kind") in ELIGIBLE_KINDS
        and float(entry.get("clear", 0)) >= 0.5
        and float(entry.get("persona_only", 1)) < 0.5
    )


def curate(ranked: list[dict], curation: dict[str, dict] | None) -> list[dict]:
    """Ranked rows that pass curation (all of them when there is no curation file)."""
    if curation is None:
        return list(ranked)
    return [r for r in ranked if is_eligible(curation.get(r["id"]))]


def write_candidates(ranked: list[dict], n: int, out: Path = CANDIDATES,
                     raw_dir: Path | None = None) -> int:
    """Top-``n`` ranked projects with their cleaned writeup, for LLM judgement."""
    top = ranked[:n]
    want = {r["id"] for r in top}
    desc: dict[str, str] = {}
    for rec in (read_all(raw_dir) if raw_dir else read_all()):
        if rec.id in want and len(rec.description or "") > len(desc.get(rec.id, "")):
            desc[rec.id] = rec.description or ""
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in top:
            f.write(json.dumps({
                "id": r["id"], "title": r["title"], "tagline": r["tagline"],
                "description": clean_description(desc.get(r["id"]), r["title"])[:CANDIDATE_CHARS],
                "source": r["source"], "hackathons": _split(r["hackathons"]),
            }, ensure_ascii=False) + "\n")
    return len(top)


# --------------------------------------------------------------------- diversity

def load_embeddings(ids: list[str], path: Path = FINAL_EMB) -> np.ndarray:
    """Unit vectors for ``ids`` (in that order) from rank.py's final.npz."""
    if not path.exists():
        sys.exit(f"{path} not found: run `python -m locatio.rank` first")
    with np.load(path) as z:
        index = {k: i for i, k in enumerate(z["ids"].tolist())}
        missing = [i for i in ids if i not in index]
        if missing:
            sys.exit(f"{len(missing)} ranked ids missing from {path} (e.g. {missing[0]}): "
                     "rankings.csv and the embeddings come from different runs")
        X = z["vecs"][[index[i] for i in ids]].astype(np.float32)
    n = np.linalg.norm(X, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return X / n


@dataclass
class Listed:
    index: int                                   # position in the input order
    similar: list[int] = field(default_factory=list)   # folded positions


def diversify(X: np.ndarray, threshold: float = DIVERSITY_SIM, block: int = 512,
              groups: list[list[str]] | None = None, max_per_group: int = 0,
              ) -> tuple[list[Listed], list[int]]:
    """Greedy de-duplication of rows already in rank order.

    Row i is folded into the most similar listed row if their cosine is >=
    ``threshold``. Otherwise, when ``max_per_group`` > 0 and any of row i's
    ``groups`` (hackathon ids) already has that many listed rows, it is skipped
    (returned in the second list, not folded). Otherwise it is listed.
    Processed in blocks so N rows cost one (block x listed) matmul per block.
    """
    N, d = X.shape
    L = np.empty((N, d), dtype=np.float32)      # vectors of listed rows
    listed: list[Listed] = []
    capped: list[int] = []
    per_group: Counter[str] = Counter()
    for s in range(0, N, block):
        Xb = X[s:s + block]
        if listed:
            Sp = Xb @ L[: len(listed)].T
            prev_best = Sp.argmax(axis=1)
            prev_max = Sp[np.arange(len(Xb)), prev_best]
        else:
            prev_best = np.zeros(len(Xb), dtype=np.int64)
            prev_max = np.full(len(Xb), -np.inf, dtype=np.float32)
        Sb = Xb @ Xb.T
        local: list[int] = []                    # block offsets listed in this block
        local_pos: list[int] = []                # their positions in ``listed``
        for t in range(len(Xb)):
            best_sim, best_pos = prev_max[t], int(prev_best[t])
            if local:
                sims = Sb[t, local]
                j = int(sims.argmax())
                if sims[j] > best_sim:
                    best_sim, best_pos = sims[j], local_pos[j]
            if best_sim >= threshold:
                listed[best_pos].similar.append(s + t)
                continue
            if max_per_group > 0 and groups is not None:
                g = groups[s + t]
                if any(per_group[h] >= max_per_group for h in g):
                    capped.append(s + t)
                    continue
                per_group.update(g)
            L[len(listed)] = Xb[t]
            local.append(t)
            local_pos.append(len(listed))
            listed.append(Listed(s + t))
    return listed, capped


@dataclass
class Item:
    row: dict
    kind: str
    similar: list[dict]
    position: int


def build_list(rows: list[dict], curation: dict[str, dict] | None, emb: Path,
               threshold: float = DIVERSITY_SIM, max_per_hackathon: int = MAX_PER_HACKATHON,
               ) -> tuple[list[Item], dict]:
    ranked = ranked_rows(rows)
    eligible = curate(ranked, curation)
    X = load_embeddings([r["id"] for r in eligible], emb) if eligible else np.zeros((0, 1), np.float32)
    listed, capped = diversify(X, threshold, groups=[_split(r["hackathon_ids"]) for r in eligible],
                               max_per_group=max_per_hackathon)
    items = [
        Item(row=eligible[x.index],
             kind=(curation or {}).get(eligible[x.index]["id"], {}).get("kind", ""),
             similar=[eligible[j] for j in x.similar], position=p + 1)
        for p, x in enumerate(listed)
    ]
    stats = {
        "ranked": len(ranked), "eligible": len(eligible), "listed": len(items),
        "judged": None if curation is None else sum(1 for r in ranked if r["id"] in curation),
        "threshold": threshold, "max_per_hackathon": max_per_hackathon, "capped": len(capped),
        "csv": "data/rankings.csv.gz",
    }
    return items, stats


# ----------------------------------------------------------------------- render

def _similar(item: Item) -> str:
    return f" (+{len(item.similar)} similar)" if item.similar else ""


def header(rows: list[dict], stats: dict, title: str, intro: str) -> list[str]:
    ranked = [r for r in rows if r["rank"]]
    projects = Counter(r["source"] for r in rows)
    records = Counter()
    hackathons: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        hs = _split(r["hackathon_ids"])
        records[r["source"]] += len(hs)
        hackathons[r["source"]].update(hs)
    ranked_by = Counter(r["source"] for r in ranked)
    if stats["judged"] is None:
        curated = ("**Not curated**: no `data/curation.jsonl`, so every ranked project is a candidate "
                   "(including non-software entries such as film or marketing contests).")
    else:
        curated = (f"**Curated**: the top {stats['judged']:,} ranked projects were classified by an LLM "
                   f"from their own text; {stats['eligible']:,} are clear software, hardware, "
                   "data-science or game ideas that are not just a persona, and only those are listed.")
    cap = ""
    if stats["max_per_hackathon"] > 0:
        cap = (f" At most {stats['max_per_hackathon']} ideas per hackathon are listed "
               f"({stats['capped']:,} further ones skipped).")
    out = [
        f"# {title}", "",
        f"Generated {date.today().isoformat()} from `{stats['csv']}`. {intro}", "",
        curated + f" Near-identical ideas (cosine \u2265 {stats['threshold']:.2f} to a higher-ranked "
        f"listed one) are folded into it as \u201c(+N similar)\u201d.{cap} "
        f"{stats['listed']:,} distinct ideas remain.",
        "Method, formulas and limitations: [docs/METHOD.md](docs/METHOD.md).", "",
        "| Source | Winning entries | Projects | Hackathons | Ranked |",
        "|---|---:|---:|---:|---:|",
    ]
    for src in sorted(projects, key=lambda s: -projects[s]):
        out.append(f"| {src} | {records[src]:,} | {projects[src]:,} | {len(hackathons[src]):,} | {ranked_by[src]:,} |")
    all_h = set().union(*hackathons.values()) if hackathons else set()
    out.append(f"| **total** | **{sum(records.values()):,}** | **{len(rows):,}** | **{len(all_h):,}** | **{len(ranked):,}** |")
    out.append("")
    out.append("*Ranked* excludes projects whose text is too short to judge (< 40 words) "
               "or that have too few cross-hackathon neighbours; they remain in the CSV with a `flag`.")
    out.append("")
    return out


def rankings_md(rows: list[dict], items: list[Item], stats: dict, top: int) -> str:
    by_id = {r["id"]: r for r in rows}
    shown = items[:top]
    lines = header(
        rows, stats, "Most novel winning hackathon projects",
        f"Top {len(shown)} winners by length-adjusted semantic novelty: how unlike they are to the "
        "closest winning projects from *other* hackathons, relative to projects with similarly long "
        "writeups (raw novelty: 1 = nothing similar, 0 = identical). *Rank* is the position among all ranked projects.",
    )
    lines += [
        "| # | Rank | Project | Hackathon | Source | Novelty adj (raw) | Closest winner elsewhere (sim) |",
        "|---:|---:|---|---|---|---:|---|",
    ]
    for it in shown:
        r = it.row
        proj = _link(r["title"], r["url"]) + _similar(it)
        p = pitch(r)
        if p:
            proj += f"<br>{_cell(p, 160)}"
        nb = by_id.get(r["nn_id"])
        if r["nn_id"]:
            nh = ", ".join(_split(r["nn_hackathon"]))
            near = f"{_link(r['nn_title'], nb['url'] if nb else '')} ({_cell(nh, 60)}, {float(r['nn_sim']):.2f})"
        else:
            near = ""
        hs = ", ".join(_split(r["hackathons"]))
        lines.append(
            f"| {it.position} | {r['rank']} | {proj} | {_cell(hs, 80)} | {r['source']} | "
            f"{float(r['novelty_adj']):+.3f} ({float(r['novelty']):.3f}) | {near} |"
        )
    return "\n".join(lines) + "\n"


def _proven(r: dict) -> str:
    where = ", ".join(_cell(h) for h in _split(r["hackathons"]))
    prizes = _split(r["prizes"])   # multi-hackathon projects carry "prize @ hackathon" labels
    return f"{where} ({_cell('; '.join(prizes))})" if prizes else where


def ideas_md(rows: list[dict], items: list[Item], stats: dict, n: int) -> str:
    shown = items[:n]
    groups: dict[str, list[Item]] = defaultdict(list)
    for it in shown:
        groups[it.row["cluster_label"] or "other"].append(it)
    order = sorted(groups, key=lambda g: groups[g][0].position)
    lines = header(
        rows, stats, "Hackathon project ideas that already won, and are unlike the rest",
        f"The {len(shown)} most novel winning projects, reframed as ideas and grouped into "
        f"{len(order)} themes (embedding clusters labelled by their top TF-IDF terms). "
        "Pitches are the projects' own taglines or first description sentence.",
    )
    lines += ["## Themes", ""]
    for g in order:
        lines.append(f"- [{_cell(g)}](#theme-{groups[g][0].row['cluster']}) ({len(groups[g])})")
    lines.append("")
    for g in order:
        lines.append(f'<a id="theme-{groups[g][0].row["cluster"]}"></a>')
        lines.append(f"## {_cell(g)}")
        lines.append("")
        for it in groups[g]:
            r = it.row
            lines.append(f"### {_cell(r['title'])}{_similar(it)}")
            p = pitch(r)
            if p:
                lines.append(_cell(p, 300))
                lines.append("")
            lines.append(
                f"Proven at {_proven(r)} \u00b7 novelty {float(r['novelty_adj']):+.3f} adj / "
                f"{float(r['novelty']):.3f} raw (#{r['rank']}) \u00b7 [project page]({r['url']})"
            )
            lines.append("")
    return "\n".join(lines) + "\n"


def write_ideas_csv(items: list[Item], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=IDEAS_FIELDS)
        w.writeheader()
        for it in items:
            r = it.row
            w.writerow({
                "position": it.position, "rank": r["rank"], "novelty_adj": r["novelty_adj"],
                "novelty": r["novelty"], "id": r["id"], "title": r["title"], "pitch": pitch(r),
                "kind": it.kind, "source": r["source"], "hackathons": r["hackathons"],
                "prizes": r["prizes"], "url": r["url"], "nn_title": r["nn_title"],
                "nn_hackathon": r["nn_hackathon"], "nn_sim": r["nn_sim"],
                "similar_count": len(it.similar), "similar_ids": SEP.join(s["id"] for s in it.similar),
            })
    tmp.replace(out)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", type=Path, default=RANKINGS_CSV, help="rankings from locatio.rank")
    ap.add_argument("--emb", type=Path, default=FINAL_EMB, help="final.npz from locatio.rank")
    ap.add_argument("--curation", type=Path, default=CURATION, help="optional LLM judgements (jsonl)")
    ap.add_argument("--top", type=int, default=300, help="rows in RANKINGS.md")
    ap.add_argument("--ideas", type=int, default=150, help="projects in IDEAS.md")
    ap.add_argument("--diversity", type=float, default=DIVERSITY_SIM, help="fold ideas at this cosine or above")
    ap.add_argument("--max-per-hackathon", type=int, default=MAX_PER_HACKATHON,
                    help="list at most M ideas per hackathon id (0 = no cap)")
    ap.add_argument("--rankings-out", type=Path, default=RANKINGS_MD)
    ap.add_argument("--ideas-out", type=Path, default=IDEAS_MD)
    ap.add_argument("--ideas-csv", type=Path, default=IDEAS_CSV)
    ap.add_argument("--candidates", type=int, default=None, metavar="N",
                    help="only write the top-N ranked projects to --candidates-out for curation, then exit")
    ap.add_argument("--candidates-out", type=Path, default=CANDIDATES)
    ap.add_argument("--raw-dir", type=Path, default=None, help="records for --candidates (default data/raw)")
    args = ap.parse_args(argv)

    csv_path = resolve_csv(args.csv)
    rows = load(csv_path)
    if args.candidates is not None:
        n = write_candidates(ranked_rows(rows), args.candidates, args.candidates_out, args.raw_dir)
        log(f"wrote {n} curation candidates to {args.candidates_out}")
        return
    curation = load_curation(args.curation)
    items, stats = build_list(rows, curation, args.emb, args.diversity, args.max_per_hackathon)
    try:
        stats["csv"] = csv_path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        stats["csv"] = csv_path.as_posix()
    args.rankings_out.write_text(rankings_md(rows, items, stats, args.top), encoding="utf-8")
    args.ideas_out.write_text(ideas_md(rows, items, stats, args.ideas), encoding="utf-8")
    write_ideas_csv(items, args.ideas_csv)
    log(f"{stats['ranked']} ranked, {stats['judged'] if stats['judged'] is not None else 'no'} judged, "
        f"{stats['eligible']} eligible, {stats['listed']} listed after diversity "
        f"({stats['capped']} skipped by the per-hackathon cap) -> "
        f"{args.rankings_out.name}, {args.ideas_out.name}, {args.ideas_csv.name}")


if __name__ == "__main__":
    main()
