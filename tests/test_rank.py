"""Neighbour-exclusion and flag logic of locatio.rank, on hand-made vectors (no model)."""
import csv
import tempfile
import unittest
from pathlib import Path

import numpy as np

from scipy.stats import spearmanr

from locatio.rank import (
    NoveltyResult, aggregate, build_text, clean_description, length_expectation, normalize,
    novelty_scores, open_csv, quality_flags,
)
from locatio.report import curate, diversify, is_eligible, load, resolve_csv
from locatio.schema import Hackathon, Project


def unit(deg: float) -> list[float]:
    """2-D unit vector at ``deg`` degrees; cos(a - b) is the pair's similarity."""
    r = np.radians(deg)
    return [np.cos(r), np.sin(r)]


def rec(pid: str, hid: str, desc: str = "", prizes=()) -> Project:
    return Project(id=f"t:{pid}", source="t", url=f"https://x/{pid}", title=pid.upper(),
                   hackathon=Hackathon(id=f"t:{hid}", name=hid), description=desc,
                   prizes=list(prizes))


class NeighbourExclusion(unittest.TestCase):
    def test_same_hackathon_never_a_neighbour(self):
        # a and b are near-identical but won at the same hackathon; c is elsewhere.
        X = normalize(np.array([unit(0), unit(5), unit(60)]))
        res = novelty_scores(X, [["h1"], ["h1"], ["h2"]], k=1)
        self.assertEqual(res.nn_index.tolist(), [2, 2, 1])
        self.assertAlmostEqual(res.novelty[0], 1 - np.cos(np.radians(60)), places=5)

    def test_self_and_any_shared_hackathon_excluded(self):
        # Project 0 won at h1 and h2: neither 1 (h1) nor 2 (h2) may be its
        # neighbour, though both are closer than 3.
        X = normalize(np.array([unit(0), unit(20), unit(40), unit(80)]))
        res = novelty_scores(X, [["h1", "h2"], ["h1"], ["h2"], ["h3"]], k=1)
        self.assertEqual(res.nn_index[0], 3)
        self.assertEqual(res.nn_index[1], 2)       # different hackathons -> allowed
        self.assertEqual(res.n_near_dup.tolist(), [0, 0, 0, 0])

    def test_same_id_records_merge_into_one_project(self):
        rows = aggregate([
            rec("a", "h1", "short", prizes=["Best Hack"]),
            rec("a", "h2", "a much longer description", prizes=["Grand Prize"]),
            rec("b", "h1"),
        ])
        by_id = {r.id: r for r in rows}
        self.assertEqual(len(rows), 2)
        self.assertEqual(by_id["t:a"].hackathon_ids, ["t:h1", "t:h2"])
        self.assertEqual(by_id["t:a"].description, "a much longer description")
        self.assertEqual(by_id["t:a"].prizes, ["Best Hack @ h1", "Grand Prize @ h2"])

    def test_near_duplicates_excluded_and_counted(self):
        # 1 is a cross-hackathon resubmission of 0 (cos 1 deg ~ 0.9998).
        X = normalize(np.array([unit(0), unit(1), unit(30), unit(90)]))
        res = novelty_scores(X, [["h1"], ["h2"], ["h3"], ["h4"]], k=2)
        self.assertEqual(res.n_near_dup.tolist()[:2], [1, 1])
        self.assertEqual(res.nn_index[0], 2)
        expected = 1 - (np.cos(np.radians(30)) + np.cos(np.radians(90))) / 2
        self.assertAlmostEqual(res.novelty[0], expected, places=5)

    def test_fewer_candidates_than_k_averages_what_exists(self):
        X = normalize(np.array([unit(0), unit(40), unit(45)]))
        res = novelty_scores(X, [["h1"], ["h2"], ["h2"]], k=5)
        self.assertEqual(res.n_neighbours[0], 2)
        self.assertEqual(res.n_neighbours[1], 1)
        self.assertAlmostEqual(res.novelty[1], 1 - np.cos(np.radians(40)), places=5)

    def test_no_valid_neighbour_gives_nan(self):
        X = normalize(np.array([unit(0), unit(50)]))
        res = novelty_scores(X, [["h1"], ["h1"]], k=3)
        self.assertTrue(np.isnan(res.novelty).all())
        self.assertEqual(res.nn_index.tolist(), [-1, -1])

    def test_blocking_matches_brute_force(self):
        rng = np.random.default_rng(0)
        X = normalize(rng.normal(size=(57, 8)))
        X[5] = X[41]                                  # exact cross-hackathon duplicate
        hs = [[f"h{i % 7}"] for i in range(57)]
        hs[3].append("h6")
        k = 4
        res = novelty_scores(X, hs, k=k, block=5)
        S = X @ X.T
        for i in range(57):
            ok = [j for j in range(57)
                  if j != i and not set(hs[i]) & set(hs[j]) and S[i, j] < 0.97]
            sims = np.sort(S[i, ok])[::-1][:k]
            self.assertAlmostEqual(res.novelty[i], 1 - sims.mean(), places=5)
            self.assertEqual(res.nn_index[i], ok[int(np.argmax(S[i, ok]))])
        self.assertEqual(res.n_near_dup[5], 1)


class TextAndFlags(unittest.TestCase):
    def test_devpost_template_headings_removed(self):
        desc = ("## Inspiration\nWe love bees.\n## What it does\nCounts bees.\n"
                "## How we built it\nPython.\n## Challenges we ran into\nWasps.\n"
                "## Accomplishments that we're proud of\nIt works.\n## What we learned\n"
                "Bees are fast.\n## What's next for BeeCount\nMore bees. See https://x.y/z")
        out = clean_description(desc, "BeeCount")
        self.assertEqual(out, "We love bees. Counts bees. Python. Wasps. It works. "
                              "Bees are fast. More bees. See")
        # Lower-case phrases inside sentences are content, not headings.
        self.assertIn("what it does", clean_description("Nobody knows what it does."))

    def test_build_text_truncates_and_skips_repeated_tagline(self):
        t = build_text("Bee", "bee", " ".join(["w"] * 50), max_words=10)
        self.assertEqual(len(t.split()), 10)
        self.assertTrue(t.startswith("Bee. w w"))

    def test_short_text_flagged(self):
        rows = aggregate([rec("a", "h1", " ".join(["word"] * 60)), rec("b", "h2", "tiny")])
        res = NoveltyResult(np.zeros(2), np.zeros(2, int), np.zeros(2), np.zeros(2, int),
                            np.array([10, 10]))
        flags = quality_flags(rows, res, k=10)
        self.assertEqual(flags, ["", "short_text"])
        self.assertEqual(quality_flags(rows, res, k=11), ["few_neighbours", "short_text;few_neighbours"])


class LengthAdjustment(unittest.TestCase):
    def test_planted_length_trend_removed(self):
        rng = np.random.default_rng(1)
        words = np.exp(rng.uniform(np.log(40), np.log(3000), 4000)).round()
        novelty = 0.45 - 0.04 * np.log(words) + rng.normal(0, 0.01, len(words))
        novelty[:5] = np.nan                                  # unscored rows are tolerated
        fit = np.ones(len(words), bool)
        adj = novelty - length_expectation(words, novelty, fit)
        ok = ~np.isnan(novelty)
        self.assertLess(spearmanr(words[ok], novelty[ok]).statistic, -0.8)
        self.assertLess(abs(spearmanr(words[ok], adj[ok]).statistic), 0.05)
        # Among equally long texts the ordering is unchanged.
        same = ok & (words == np.bincount(words[ok].astype(int)).argmax())
        self.assertGreater(same.sum(), 2)
        self.assertEqual(np.argsort(novelty[same]).tolist(), np.argsort(adj[same]).tolist())

    def test_fit_ignores_unflagged_rows(self):
        words = np.array([10, 10, 100, 100, 1000, 1000])
        novelty = np.array([0.9, 0.9, 0.3, 0.3, 0.1, 0.1])
        fit = np.array([False, False, True, True, True, True])   # short rows don't shape the curve
        exp = length_expectation(words, novelty, fit, bins=2)
        self.assertAlmostEqual(exp[0], 0.3)                    # flat extrapolation below the fit
        self.assertAlmostEqual(exp[4], 0.1)


class Diversity(unittest.TestCase):
    def test_planted_near_duplicate_folded_into_higher_ranked(self):
        # 1 is 20 deg from 0 (cos .94) -> folded into 0; 2 is 60 deg from 0 and
        # 40 from 1 (cos .77) -> listed; 3 is 10 deg from 2 -> folded into 2.
        X = normalize(np.array([unit(0), unit(20), unit(60), unit(70)]))
        listed, capped = diversify(X, 0.80)
        self.assertEqual([x.index for x in listed], [0, 2])
        self.assertEqual([x.similar for x in listed], [[1], [3]])
        self.assertEqual(capped, [])

    def test_per_hackathon_cap_skips_without_folding(self):
        X = np.eye(6, dtype=np.float32)                     # all mutually dissimilar
        X[5] = normalize(np.array([[1, 0.1, 0, 0, 0, 0]]))  # near-copy of row 0
        groups = [["h1"], ["h1"], ["h1"], ["h2", "h1"], ["h2"], ["h1"]]
        listed, capped = diversify(X, 0.80, groups=groups, max_per_group=2)
        self.assertEqual([x.index for x in listed], [0, 1, 4])
        self.assertEqual(capped, [2, 3])                    # 3 is skipped because h1 is full
        self.assertEqual(listed[0].similar, [5])            # similarity folds before the cap
        uncapped, none = diversify(X, 0.80, groups=groups, max_per_group=0)
        self.assertEqual(([x.index for x in uncapped], none), ([0, 1, 2, 3, 4], []))

    def test_blocking_matches_unblocked(self):
        rng = np.random.default_rng(2)
        X = normalize(rng.normal(size=(300, 6)))
        X[150:] = normalize(X[:150] + rng.normal(0, 0.15, size=(150, 6)))   # planted near-copies
        a = [(x.index, x.similar) for x in diversify(X, 0.8, block=7)[0]]
        b = [(x.index, x.similar) for x in diversify(X, 0.8, block=1000)[0]]
        self.assertEqual(a, b)
        self.assertLess(len(a), 300)


class GzipCsv(unittest.TestCase):
    def test_gz_roundtrip_is_byte_stable_and_found_from_plain_name(self):
        rows = [{"rank": "1", "title": "Caf\u00e9, \"quoted\"\nline"}, {"rank": "", "title": "b"}]
        with tempfile.TemporaryDirectory() as d:
            blobs = []
            for name in ("a.csv.gz", "b.csv.gz"):
                p = Path(d) / name
                with open_csv(p, "w") as f:
                    w = csv.DictWriter(f, fieldnames=["rank", "title"])
                    w.writeheader()
                    w.writerows(rows)
                blobs.append(p.read_bytes())
            self.assertEqual(blobs[0], blobs[1])            # no name/mtime in the gzip header
            p = resolve_csv(Path(d) / "a.csv")              # plain name falls back to .gz
            self.assertEqual(p.name, "a.csv.gz")
            self.assertEqual(load(p), rows)


class Curation(unittest.TestCase):
    def test_eligibility_rules(self):
        ok = {"kind": "software", "clear": 0.5, "persona_only": 0.49}
        self.assertTrue(is_eligible(ok))
        for kind in ("hardware", "data_science", "game"):
            self.assertTrue(is_eligible({**ok, "kind": kind}))
        for kind in ("creative_media", "business_marketing", "security_report", "other"):
            self.assertFalse(is_eligible({**ok, "kind": kind}))
        self.assertFalse(is_eligible({**ok, "clear": 0.49}))
        self.assertFalse(is_eligible({**ok, "persona_only": 0.5}))
        self.assertFalse(is_eligible(None))

    def test_unjudged_projects_dropped_only_when_curating(self):
        ranked = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
        cur = {"a": {"id": "a", "kind": "game", "clear": 0.9, "persona_only": 0.0},
               "b": {"id": "b", "kind": "creative_media", "clear": 0.9, "persona_only": 0.0}}
        self.assertEqual([r["id"] for r in curate(ranked, cur)], ["a"])
        self.assertEqual([r["id"] for r in curate(ranked, None)], ["a", "b", "c"])


if __name__ == "__main__":
    unittest.main()
