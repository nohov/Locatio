"""Rank winning hackathon projects by cross-hackathon semantic novelty.

    python -m locatio.rank [--k 10] [--model BAAI/bge-small-en-v1.5] [--limit N]

Pipeline (details and formulas in docs/METHOD.md):

1. Load every record from ``data/raw`` and merge records sharing a project id
   into one project (it may have won at several hackathons).
2. Build text = title + tagline + cleaned description (template headings,
   URLs and boilerplate removed), truncated to roughly the model window.
3. Embed with fastembed; vectors are cached in ``data/work/emb/<model>/`` keyed
   by text hash, so reruns only embed new or changed texts.
4. For each project, take its k nearest neighbours by cosine similarity among
   projects that share no hackathon with it, skipping near-duplicates
   (sim >= 0.97, the same project resubmitted under another id).
   novelty = 1 - mean(top-k sims).
5. Flag short texts (< 40 words), which look spuriously novel; they stay in the
   CSV but get no headline rank. Rank the rest by novelty_adj = novelty minus
   the median novelty of projects with similar text length.
6. Cluster embeddings (KMeans) and label clusters by top TF-IDF terms.
7. Write ``data/rankings.csv.gz`` and ``data/work/emb/final.npz`` (embeddings for
   locatio.report's diversity pass).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import re
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import sparse

from .schema import ROOT, Project, read_all

DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
EMB_DIR = ROOT / "data" / "work" / "emb"
MODEL_CACHE = ROOT / ".cache" / "fastembed"
RANKINGS_CSV = ROOT / "data" / "rankings.csv.gz"
FINAL_EMB = EMB_DIR / "final.npz"
LENGTH_BINS = 20

NEAR_DUP_SIM = 0.97
SHORT_TEXT_WORDS = 40
# bge-small has a 512-token window; ~300 English words stays inside it after
# WordPiece splitting and keeps CPU embedding time reasonable.
MAX_WORDS = 300

CSV_FIELDS = [
    "rank", "novelty_adj", "novelty", "id", "title", "tagline", "summary", "source", "hackathons", "prizes",
    "url", "text_words", "flag", "nn_id", "nn_title", "nn_hackathon", "nn_sim",
    "n_near_dup", "cluster", "cluster_label", "hackathon_ids", "date",
]


def log(msg: str) -> None:
    print(f"[rank] {msg}", file=sys.stderr, flush=True)


@contextmanager
def open_csv(path: Path, mode: str = "r", gz: bool | None = None):
    """Open a CSV for text I/O ("r" or "w"); gzip when ``gz`` (default: path ends in .gz).

    Written gzip members carry no name and mtime 0, so identical content gives
    identical bytes (clean git diffs across reruns).
    """
    if not (path.suffix == ".gz" if gz is None else gz):
        with open(path, mode, encoding="utf-8", newline="") as f:
            yield f
        return
    with open(path, mode + "b") as raw, \
            gzip.GzipFile(filename="", mode=mode + "b", fileobj=raw, mtime=0) as z, \
            io.TextIOWrapper(z, encoding="utf-8", newline="") as f:
        yield f


# --------------------------------------------------------------------------- text

_APOS = "['\u2019]"
# Devpost's submission template headings (and their first-person variants).
_HEADINGS = [
    r"Inspiration",
    r"What (?:it|It) (?:does|Does)",
    r"How (?:we|I|We) (?:built|Built) (?:it|It)",
    rf"Challenges (?:we|I|We) (?:ran|Ran) (?:into|Into)",
    rf"Accomplishments (?:that )?(?:we{_APOS}re|we are|I{_APOS}m|I am|We{_APOS}re) (?:proud|Proud) (?:of|Of)",
    r"What (?:we|I|We) (?:learned|Learned|learnt)",
    r"Built (?:With|with)",
    r"Try (?:it|It) (?:out|Out)",
]
_HEADING_RE = re.compile(
    r"(?:^|(?<=[\s#*>:.!?]))#*\s*(?:" + "|".join(_HEADINGS) + r")\s*[:#*]*(?=\s|$)",
)
_NEXT_RE = re.compile(rf"What{_APOS}?s [Nn]ext(?: for)?", re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MD_RE = re.compile(r"[#*_`>|]+|\[(?:x| )?\]|!\[[^\]]*\]\([^)]*\)")
_WS_RE = re.compile(r"\s+")
_WORD_RE = re.compile(r"\w+", re.UNICODE)


def clean_description(text: str | None, title: str = "") -> str:
    """Strip template headings, URLs and markdown residue; collapse whitespace."""
    if not text:
        return ""
    if title.strip():
        # "What's next for <project title>" -> drop the whole heading.
        text = re.sub(_NEXT_RE.pattern + r"\s+" + re.escape(title.strip()), " ", text, flags=re.IGNORECASE)
    text = _NEXT_RE.sub(" ", text)
    text = _URL_RE.sub(" ", text)
    text = _HEADING_RE.sub(" ", text)
    text = _MD_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text))


def build_text(title: str, tagline: str | None, description: str | None, max_words: int = MAX_WORDS) -> str:
    parts = [title.strip()]
    tag = (tagline or "").strip()
    if tag and tag.lower() != title.strip().lower():
        parts.append(tag)
    desc = clean_description(description, title)
    if desc:
        parts.append(desc)
    text = _WS_RE.sub(" ", ". ".join(p.rstrip(". ") for p in parts if p))
    words = text.split(" ")
    if len(words) > max_words:
        text = " ".join(words[:max_words])
    return text


_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")


def first_sentence(description: str | None, title: str = "", max_chars: int = 240) -> str:
    """First sentence of the cleaned description (verbatim, clipped with an ellipsis)."""
    desc = clean_description(description, title)
    if not desc:
        return ""
    s = _SENT_RE.split(desc, maxsplit=1)[0]
    return s if len(s) <= max_chars else s[: max_chars - 1].rsplit(" ", 1)[0] + "\u2026"


# ----------------------------------------------------------------------- projects

@dataclass
class ProjectRow:
    id: str
    source: str
    url: str
    title: str
    tagline: str | None
    description: str | None
    hackathon_ids: list[str] = field(default_factory=list)
    hackathon_names: list[str] = field(default_factory=list)
    prizes: list[str] = field(default_factory=list)
    date: str | None = None          # latest known hackathon end/start date
    text: str = ""
    text_words: int = 0


def aggregate(records: list[Project], max_words: int = MAX_WORDS) -> list[ProjectRow]:
    """Merge records with the same project id into one row.

    Text fields come from the record with the longest description; hackathons
    and prizes are the union (prizes annotated with the hackathon when a
    project won at more than one).
    """
    groups: dict[str, list[Project]] = {}
    for r in records:
        groups.setdefault(r.id, []).append(r)
    rows: list[ProjectRow] = []
    for pid, recs in groups.items():
        best = max(recs, key=lambda r: (len(r.description or ""), len(r.tagline or "")))
        multi = len({r.hackathon.id for r in recs}) > 1
        row = ProjectRow(
            id=pid, source=best.source, url=best.url, title=best.title.strip(),
            tagline=(best.tagline or "").strip() or None, description=best.description,
        )
        for r in recs:
            if r.hackathon.id in row.hackathon_ids:
                continue
            row.hackathon_ids.append(r.hackathon.id)
            row.hackathon_names.append(r.hackathon.name)
            for p in r.prizes:
                label = f"{p} @ {r.hackathon.name}" if multi else p
                if label not in row.prizes:
                    row.prizes.append(label)
            d = r.hackathon.end or r.hackathon.start
            if d and (row.date is None or d > row.date):
                row.date = d
        row.text = build_text(row.title, row.tagline, row.description, max_words)
        row.text_words = word_count(row.text)
        rows.append(row)
    return rows


# --------------------------------------------------------------------- embeddings

def text_key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _model_dir(model: str) -> Path:
    return EMB_DIR / re.sub(r"[^A-Za-z0-9._-]+", "_", model)


def embed_texts(texts: list[str], model: str = DEFAULT_MODEL, batch_size: int = 64,
                part_size: int = 2048) -> np.ndarray:
    """Return L2-normalised float32 embeddings, reusing the on-disk cache.

    Cache layout: ``data/work/emb/<model>/part-*.npz`` each holding ``keys``
    (sha1 of the text) and ``vecs``. New vectors are flushed every
    ``part_size`` texts so an interrupted run keeps its progress.
    """
    mdir = _model_dir(model)
    mdir.mkdir(parents=True, exist_ok=True)
    keys = [text_key(t) for t in texts]
    need = set(keys)
    cache: dict[str, np.ndarray] = {}
    for part in sorted(mdir.glob("part-*.npz")):
        with np.load(part) as z:
            for k, v in zip(z["keys"].tolist(), z["vecs"]):
                if k in need:
                    cache[k] = v
    todo: dict[str, str] = {}
    for k, t in zip(keys, texts):
        if k not in cache and k not in todo:
            todo[k] = t
    log(f"embeddings: {len(set(keys)) - len(todo)} cached, {len(todo)} to embed with {model}")
    if todo:
        from fastembed import TextEmbedding

        m = TextEmbedding(model, cache_dir=str(MODEL_CACHE))
        # Sort by length so batches pad less.
        items = sorted(todo.items(), key=lambda kv: len(kv[1]))
        start = time.time()
        next_part = len(list(mdir.glob("part-*.npz")))
        for i in range(0, len(items), part_size):
            chunk = items[i:i + part_size]
            vecs = np.asarray(list(m.embed([t for _, t in chunk], batch_size=batch_size)), dtype=np.float32)
            ck = np.array([k for k, _ in chunk])
            stamp = f"{next_part:05d}-{int(time.time() * 1000)}"
            np.savez(mdir / f"part-{stamp}.npz", keys=ck, vecs=vecs)
            next_part += 1
            for k, v in zip(ck.tolist(), vecs):
                cache[k] = v
            done = i + len(chunk)
            rate = done / max(time.time() - start, 1e-9)
            log(f"  embedded {done}/{len(items)} ({rate:.0f}/s, eta {(len(items) - done) / rate / 60:.1f} min)")
    X = np.stack([cache[k] for k in keys]).astype(np.float32, copy=False)
    return normalize(X)


def normalize(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=np.float32)
    n = np.linalg.norm(X, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return X / n


# ------------------------------------------------------------------------ novelty

@dataclass
class NoveltyResult:
    novelty: np.ndarray     # (N,) 1 - mean of top-k valid neighbour sims; nan if no valid neighbour
    nn_index: np.ndarray    # (N,) index of the nearest valid neighbour; -1 if none
    nn_sim: np.ndarray      # (N,) its cosine similarity; nan if none
    n_near_dup: np.ndarray  # (N,) count of excluded cross-hackathon near-duplicates
    n_neighbours: np.ndarray  # (N,) number of sims averaged (min(k, valid candidates))


def membership_matrix(hackathons: list[list[str]]) -> sparse.csr_matrix:
    """Sparse 0/1 matrix (projects x hackathons)."""
    index: dict[str, int] = {}
    rows, cols = [], []
    for i, hs in enumerate(hackathons):
        for h in hs:
            rows.append(i)
            cols.append(index.setdefault(h, len(index)))
    data = np.ones(len(rows), dtype=np.float32)
    return sparse.csr_matrix((data, (rows, cols)), shape=(len(hackathons), max(len(index), 1)))


def novelty_scores(X: np.ndarray, hackathons: list[list[str]], k: int = 10,
                   near_dup: float = NEAR_DUP_SIM, block: int = 256) -> NoveltyResult:
    """Cross-hackathon k-NN novelty over L2-normalised rows of ``X``.

    Row i may not use as a neighbour: itself (same project id), any project
    sharing at least one hackathon with it, or any project with
    sim >= ``near_dup`` (the same project resubmitted under another id; these
    are counted in ``n_near_dup``). Similarities are computed in row blocks of
    ``block`` so memory stays at O(block * N).
    """
    X = np.ascontiguousarray(X, dtype=np.float32)
    N = X.shape[0]
    M = membership_matrix(hackathons)
    MT = M.T.tocsc()
    novelty = np.full(N, np.nan, dtype=np.float32)
    nn_index = np.full(N, -1, dtype=np.int64)
    nn_sim = np.full(N, np.nan, dtype=np.float32)
    n_dup = np.zeros(N, dtype=np.int64)
    n_nb = np.zeros(N, dtype=np.int64)
    kk = max(1, min(k, N))
    neg = np.float32(-np.inf)
    t0 = time.time()
    for s in range(0, N, block):
        e = min(s + block, N)
        S = X[s:e] @ X.T                                   # (b, N) float32
        shared = (M[s:e] @ MT).tocoo()                     # pairs sharing a hackathon
        S[shared.row, shared.col] = neg
        S[np.arange(e - s), np.arange(s, e)] = neg         # self
        dup = S >= near_dup
        n_dup[s:e] = dup.sum(axis=1)
        S[dup] = neg
        if kk < N:
            idx = np.argpartition(S, N - kk, axis=1)[:, N - kk:]
        else:
            idx = np.broadcast_to(np.arange(N), (e - s, N))
        top = np.take_along_axis(S, idx, axis=1)           # (b, kk), may hold -inf
        valid = np.isfinite(top)
        cnt = valid.sum(axis=1)
        sums = np.where(valid, top, 0).sum(axis=1)
        has = cnt > 0
        novelty[s:e][has] = 1.0 - sums[has] / cnt[has]
        n_nb[s:e] = cnt
        best = np.argmax(top, axis=1)
        bi = idx[np.arange(e - s), best]
        bs = top[np.arange(e - s), best]
        nn_index[s:e] = np.where(has, bi, -1)
        nn_sim[s:e] = np.where(has, bs, np.nan)
        if (s // block) % 50 == 0 and s:
            done = e / N
            log(f"  novelty {e}/{N} ({(time.time() - t0) / done * (1 - done) / 60:.1f} min left)")
    return NoveltyResult(novelty, nn_index, nn_sim, n_dup, n_nb)


def quality_flags(rows: list[ProjectRow], res: NoveltyResult, k: int,
                  min_words: int = SHORT_TEXT_WORDS) -> list[str]:
    """Reasons a project is kept out of the headline ranking ('' = eligible)."""
    flags = []
    for i, r in enumerate(rows):
        f = []
        if r.text_words < min_words:
            f.append("short_text")
        if res.n_neighbours[i] < k:
            f.append("few_neighbours")
        flags.append(";".join(f))
    return flags


def length_expectation(words: np.ndarray, novelty: np.ndarray, fit: np.ndarray,
                       bins: int = LENGTH_BINS) -> np.ndarray:
    """Expected novelty given text length, for every row.

    Fitted on the rows where ``fit`` is true: split log(words) into ``bins``
    quantile bins, take the median log-length and median novelty of each bin,
    and interpolate linearly between those points (constant beyond the first
    and last). Deterministic; robust to outliers through the medians.
    """
    x = np.log(np.maximum(np.asarray(words, dtype=np.float64), 1.0))
    y = np.asarray(novelty, dtype=np.float64)
    fit = np.asarray(fit, dtype=bool) & ~np.isnan(y)
    xs, ys = x[fit], y[fit]
    if len(xs) == 0:
        return np.zeros_like(x)
    edges = np.unique(np.quantile(xs, np.linspace(0, 1, bins + 1)))
    if len(edges) < 2:
        return np.full_like(x, np.median(ys))
    b = np.clip(np.searchsorted(edges, xs, side="right") - 1, 0, len(edges) - 2)
    px = [np.median(xs[b == i]) for i in range(len(edges) - 1) if (b == i).any()]
    py = [np.median(ys[b == i]) for i in range(len(edges) - 1) if (b == i).any()]
    return np.interp(x, px, py)


# ----------------------------------------------------------------------- clusters

_EXTRA_STOP = {
    "app", "application", "project", "projects", "hackathon", "team", "built", "build",
    "building", "use", "used", "using", "uses", "user", "users", "make", "makes", "made",
    "able", "allow", "allows", "want", "wanted", "help", "helps", "like", "new", "way",
    "time", "learned", "learn", "proud", "challenges", "inspiration", "does", "did", "just",
    "also", "really", "lot", "work", "working", "worked", "create", "created", "creating",
    "platform", "tool", "idea", "first", "next", "get", "one", "well", "many", "people",
    "allowing", "simple", "easy", "easily", "provide", "provides", "based", "different",
    "need", "needs", "would", "could", "will", "can", "within", "through", "something",
}


def cluster_labels(X: np.ndarray, texts: list[str], n_clusters: int, seed: int = 0) -> tuple[np.ndarray, dict[int, str]]:
    """KMeans on embeddings; label each cluster by its top TF-IDF terms."""
    from sklearn.cluster import KMeans, MiniBatchKMeans
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

    N = X.shape[0]
    n_clusters = max(1, min(n_clusters, N))
    if N > 20000:
        km = MiniBatchKMeans(n_clusters=n_clusters, random_state=seed, batch_size=4096, n_init=3)
    else:
        km = KMeans(n_clusters=n_clusters, random_state=seed, n_init=4)
    assign = km.fit_predict(X)
    stop = list(ENGLISH_STOP_WORDS | _EXTRA_STOP)
    vec = TfidfVectorizer(stop_words=stop, max_features=50000, min_df=min(3, N),
                          max_df=0.5 if N >= 10 else 1.0, sublinear_tf=True,
                          token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9+#.-]{2,}\b")
    try:
        T = vec.fit_transform(texts)
    except ValueError:  # vocabulary empty (tiny inputs)
        return assign, {c: f"cluster {c}" for c in range(n_clusters)}
    vocab = np.array(vec.get_feature_names_out())
    labels: dict[int, str] = {}
    for c in range(n_clusters):
        members = np.flatnonzero(assign == c)
        if not len(members):
            continue
        centroid = np.asarray(T[members].mean(axis=0)).ravel()
        top = vocab[np.argsort(-centroid)[:4]]
        labels[c] = ", ".join(t for t, w in zip(top, np.sort(-centroid)[:4]) if w < 0) or f"cluster {c}"
    return assign, labels


# --------------------------------------------------------------------------- main

def run(rows: list[ProjectRow], X: np.ndarray, k: int, out: Path = RANKINGS_CSV,
        n_clusters: int | None = None, final_emb: Path | None = FINAL_EMB) -> list[dict]:
    log(f"novelty: {len(rows)} projects, k={k}, near-dup >= {NEAR_DUP_SIM}")
    res = novelty_scores(X, [r.hackathon_ids for r in rows], k=k)
    flags = quality_flags(rows, res, k)
    words = np.array([r.text_words for r in rows])
    ranked_mask = np.array([not f for f in flags]) & ~np.isnan(res.novelty)
    adj = res.novelty - length_expectation(words, res.novelty, ranked_mask)
    if n_clusters is None:
        n_clusters = int(np.clip(round(np.sqrt(len(rows) / 4)), 2, 60))
    log(f"clustering into {n_clusters} topics")
    assign, labels = cluster_labels(X, [r.text for r in rows], n_clusters)

    out_rows = []
    for i, r in enumerate(rows):
        j = int(res.nn_index[i])
        nb = rows[j] if j >= 0 else None
        nov, nadj = float(res.novelty[i]), float(adj[i])
        out_rows.append({
            "rank": "",
            "novelty_adj": "" if np.isnan(nadj) else f"{nadj:.4f}",
            "novelty": "" if np.isnan(nov) else f"{nov:.4f}",
            "id": r.id, "title": r.title, "tagline": r.tagline or "",
            "summary": first_sentence(r.description, r.title), "source": r.source,
            "hackathons": " | ".join(r.hackathon_names), "prizes": " | ".join(r.prizes),
            "url": r.url, "text_words": r.text_words, "flag": flags[i],
            "nn_id": nb.id if nb else "", "nn_title": nb.title if nb else "",
            "nn_hackathon": " | ".join(nb.hackathon_names) if nb else "",
            "nn_sim": "" if nb is None else f"{float(res.nn_sim[i]):.4f}",
            "n_near_dup": int(res.n_near_dup[i]),
            "cluster": int(assign[i]), "cluster_label": labels.get(int(assign[i]), ""),
            "hackathon_ids": " | ".join(r.hackathon_ids), "date": r.date or "",
            "_nov": -np.inf if np.isnan(nadj) else nadj,
        })
    # Eligible projects first by length-adjusted novelty (ranked), flagged ones after (unranked).
    out_rows.sort(key=lambda d: (d["flag"] != "", -d["_nov"], d["id"]))
    rank = 0
    for d in out_rows:
        del d["_nov"]
        if not d["flag"]:
            rank += 1
            d["rank"] = rank
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with open_csv(tmp, "w", gz=out.suffix == ".gz") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(out_rows)
    tmp.replace(out)

    if final_emb is not None:
        final_emb.parent.mkdir(parents=True, exist_ok=True)
        np.savez(final_emb, ids=np.array([r.id for r in rows]), vecs=X.astype(np.float16))
        log(f"wrote {final_emb}")

    if ranked_mask.sum() > 2:
        from scipy.stats import spearmanr
        for name, v in (("novelty", res.novelty), ("novelty_adj", adj)):
            rho = spearmanr(words[ranked_mask], v[ranked_mask]).statistic
            log(f"spearman(text_words, {name}) among ranked projects: {rho:.3f}")
    log(f"wrote {out} ({rank} ranked, {len(out_rows) - rank} flagged)")
    return out_rows


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--k", type=int, default=10, help="neighbours averaged per project (default 10)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="fastembed model name")
    ap.add_argument("--limit", type=int, default=None, help="use only the first N records (smoke runs)")
    ap.add_argument("--max-words", type=int, default=MAX_WORDS, help="truncate texts to N words")
    ap.add_argument("--clusters", type=int, default=None, help="number of topic clusters (default ~sqrt(N/4))")
    ap.add_argument("--raw-dir", type=Path, default=None, help="read records from here instead of data/raw")
    ap.add_argument("--out", type=Path, default=RANKINGS_CSV)
    ap.add_argument("--final-emb", type=Path, default=FINAL_EMB,
                    help="where to save the project embedding matrix used by locatio.report")
    args = ap.parse_args(argv)

    records = read_all(args.raw_dir) if args.raw_dir else read_all()
    if args.limit:
        records = records[: args.limit]
    if not records:
        sys.exit("no records found")
    rows = aggregate(records, args.max_words)
    log(f"{len(records)} records -> {len(rows)} projects across "
        f"{len({h for r in rows for h in r.hackathon_ids})} hackathons")
    X = embed_texts([r.text for r in rows], args.model)
    run(rows, X, args.k, args.out, args.clusters, args.final_emb)


if __name__ == "__main__":
    main()
