# Method: ranking winning hackathon projects by novelty

> The code described here is no longer in this repo; see [an earlier version](https://github.com/nohov/kindling/tree/a963ce7).

The question we answer for every winning project: **how unlike is it to the
winning projects of *other* hackathons?** A project that won by doing what
dozens of winners elsewhere also did scores low; one with no close analogue
anywhere else in the dataset scores high.

```
python -m locatio.rank   [--k 10] [--model BAAI/bge-small-en-v1.5] [--limit N]
python -m locatio.report --candidates 3000   # top-N ranked → data/work/curation_candidates.jsonl
#   … LLM judges the candidates → data/curation.jsonl (§8)
python -m locatio.report [--top 300] [--ideas 150] [--max-per-hackathon 3]
```

`locatio.rank` writes `data/rankings.csv.gz` (every project, scored; gzip,
since the plain CSV was already 37 MB at 68k projects) and
`data/work/emb/final.npz` (the project embeddings). `locatio.report` curates
and de-duplicates the ranked list and writes `RANKINGS.md`, `IDEAS.md` and
`data/ideas.csv`.

## 1. Records → projects

`schema.read_all()` loads every `data/raw/*.jsonl[.gz]` record (one record =
one winning project at one hackathon). Records sharing a project `id` are the
same submission entered at several hackathons, so they are merged into one
**project** row:

- hackathons = union of the records' hackathons; prizes = union, labelled
  `prize @ hackathon` when there is more than one hackathon;
- title, tagline, description and URL come from the record with the longest
  description;
- `date` = latest known hackathon end (or start) date.

Novelty is computed per project, not per record (see §4 for why this is the
right aggregation).

## 2. Text

```
text = title + ". " + tagline + ". " + clean(description)      (truncated to 300 words)
```

The tagline is skipped when it merely repeats the title. `clean()` removes the
Devpost submission template, which every Devpost writeup shares and which would
otherwise pull all projects together: the headings *Inspiration*, *What it
does*, *How we/I built it*, *Challenges we/I ran into*, *Accomplishments that
we're/I'm proud of*, *What we/I learned*, *What's next for &lt;title&gt;*,
*Built With*, *Try it out*; plus URLs and markdown residue (`#`, `*`, `|`,
checkboxes, images). Headings are matched in their capitalised heading form
only, so the same words inside a sentence ("nobody knows what it does") are
kept. Whitespace is collapsed.

300 words keeps the text inside the 512-token window of `bge-small` after
sub-word tokenisation (the tokenizer truncates anything beyond); the opening of
a writeup is where the idea is stated.

`text_words` = word count of the final text (title included).

## 3. Embeddings

`fastembed.TextEmbedding("BAAI/bge-small-en-v1.5")` (384 dims, ONNX on CPU,
~55 texts/s for 250-word texts on a 24-thread laptop). Vectors are
L2-normalised, so the dot product is the cosine similarity.

Cache: `data/work/emb/<model>/part-*.npz`, each holding `keys` =
`sha1(text)` and `vecs`. Only texts whose hash is missing are embedded, in
length-sorted batches flushed every 2,048 texts, so an interrupted run resumes
and a rerun after new scrapes embeds only new or changed projects. Changing
the model uses a separate cache directory.

## 4. Novelty

Let $x_i$ be the unit vector of project $i$ and $H_i$ its set of hackathons.
The candidate neighbours of $i$ are

$$C_i = \{\, j \ne i \;:\; H_i \cap H_j = \varnothing \;\text{ and }\; x_i\cdot x_j < 0.97 \,\}$$

- **Self / same id** is excluded (records with one id are already one project).
- **Same hackathon** is excluded: projects that won alongside it at the same
  event are not "other hackathons". For a project that won at several
  hackathons, projects from *any* of them are excluded. This is why we
  aggregate *before* searching: computing per record and then taking the
  mean or min across records would let a multi-hackathon project be compared
  with its co-winners at its other event, understating its novelty; taking the
  max per record is only a lower bound of this union exclusion.
- **Cross-hackathon near-duplicates** ($\text{sim} \ge 0.97$) are excluded and
  counted in `n_near_dup`. Such pairs are almost always the same project
  resubmitted under a different id (another Devpost entry, another platform,
  a team's repeat entry). Counting them as "an idea done elsewhere" would
  punish a project for being re-entered, so they are treated as the same
  project.

With $N_k(i)$ the $\min(k, |C_i|)$ most similar members of $C_i$ (default
$k = 10$):

$$\text{novelty}_i = 1 - \frac{1}{|N_k(i)|}\sum_{j \in N_k(i)} x_i \cdot x_j$$

Averaging $k$ neighbours instead of using only the nearest makes the score
about the *density* of similar winners rather than a single coincidental
match. The nearest member of $C_i$ is kept as the explanation
(`nn_id`, `nn_title`, `nn_hackathon`, `nn_sim`).

**Computation.** Exact brute force, no ANN index: rows are processed in blocks
of 256, $S = X_{\text{block}} X^\top$ in float32 (a 256 × N matrix, ~150 MB at
N = 150k). Excluded pairs are set to $-\infty$: shared hackathons via a sparse
project×hackathon incidence matrix ($M_{\text{block}} M^\top$ is non-zero
exactly where hackathons are shared), self on the diagonal, near-duplicates by
threshold. `np.argpartition` then picks the top $k$. Measured on random data:
30k × 384 takes 4 s, so 150k (25× the pairs) takes about 2 min. Memory is
dominated by $X$ (150k × 384 × 4 B ≈ 230 MB).

## 5. Length bias: exclusion and adjustment

Embeddings of short texts are generic and land far from everything, so they
look spuriously novel. Two measures, in order:

**Exclusion.** Texts under 40 words (a title and a five-word tagline) carry
too little content to judge at all; they get no rank.

| flag | rule | effect |
|---|---|---|
| `short_text` | `text_words < 40` | no headline rank |
| `few_neighbours` | fewer than $k$ valid candidates | no headline rank (score would rest on too few comparisons) |

Flagged projects remain in `data/rankings.csv.gz` with their novelty and an empty
`rank`, sorted after all ranked projects.

**Adjustment.** Above 40 words the bias persists: on the first full run (68,205
projects) Spearman$(\text{text\_words}, \text{novelty}) = -0.33$ among ranked
projects, and the top of the list was dominated by 40–130-word writeups. So
ranking uses novelty *relative to projects of similar length*:

$$\text{novelty\_adj}_i = \text{novelty}_i - E\left[\text{novelty} \mid \log \text{words}_i\right]$$

$E[\cdot]$ is fitted on the ranked projects only (flagged rows don't shape the
curve): split $\log(\text{text\_words})$ into 20 quantile bins, take each bin's
median log-length and median novelty, and interpolate linearly between those
points (constant outside the fitted range). Medians make the curve robust to
the outliers we are looking for; binning needs no assumed functional form;
everything is deterministic. On that run the adjustment brought the
correlation to $-0.004$, and the length distribution of the top 300 (median 300
words) now matches that of all ranked projects (median 302). Because texts are
truncated at 300 words, most long writeups share the same length and their
order is unchanged by the adjustment.

`rank` orders by `novelty_adj`; the raw `novelty` column is kept.
`locatio.rank` logs the Spearman correlation of both scores with
`text_words` on every run.

## 6. Topics

KMeans on the embeddings ($\approx\sqrt{N/4}$ clusters, clamped to 2–60;
MiniBatchKMeans above 20k projects, fixed seed). Each cluster is labelled with
the four highest-weight terms of its mean TF-IDF vector (sublinear tf, English
stop words plus hackathon boilerplate such as *app, users, built, team*).
Stored as `cluster` / `cluster_label`; `IDEAS.md` groups ideas by it.

## 7. Outputs of `locatio.rank`

`data/rankings.csv.gz`, one row per project, ranked projects first by descending
`novelty_adj` (UTF-8 CSV, gzip with no file name or timestamp in the header,
so an unchanged ranking reproduces identical bytes; `--out x.csv` writes plain
CSV, and `locatio.report --csv` accepts either form):

| column | meaning |
|---|---|
| `rank` | headline rank (empty when flagged) |
| `novelty_adj` | §5 length-adjusted score (≈ 0 = typical for its length) |
| `novelty` | §4 raw score, 4 decimals |
| `id`, `title`, `tagline`, `source`, `url` | from the record |
| `summary` | first sentence of the cleaned description, verbatim (clipped at 240 chars) |
| `hackathons`, `hackathon_ids`, `prizes` | ` \| `-joined lists |
| `text_words`, `flag` | §5 |
| `nn_id`, `nn_title`, `nn_hackathon`, `nn_sim` | nearest other-hackathon winner |
| `n_near_dup` | near-duplicates excluded from the neighbours |
| `cluster`, `cluster_label` | §6 |
| `date` | latest hackathon date |

`data/work/emb/final.npz`: `ids` and the float16 unit vectors of every project,
in the same run as the CSV, for the report's diversity pass.

## 8. Headline lists (`locatio.report`)

Novelty finds projects unlike other *winners*, which includes things that are
not project ideas at all: Devpost film, music-video and marketing contests, a
bug-bounty writeup, a sponsor track whose winners are celebrity chat personas.
The headline lists are therefore built in three steps from the ranked projects
in `rank` order.

**Curation (LLM classification of the top N).**
`python -m locatio.report --candidates N` writes the top N ranked projects to
`data/work/curation_candidates.jsonl` (`id`, `title`, `tagline`, `source`,
`hackathons`, and the first 1,200 characters of the cleaned description). An
LLM answers three atomic questions per candidate from that text alone, and the
answers are committed as `data/curation.jsonl`, one line per id:

| field | question | values |
|---|---|---|
| `kind` | what was built? | `software`, `hardware`, `data_science`, `game`, `creative_media`, `business_marketing`, `security_report`, `other` |
| `clear` | how clearly does the text say what it does? | 0–1 |
| `persona_only` | is it just a character/persona/avatar of a person or IP? | 0–1 |

A project is **eligible** iff `kind` ∈ {software, hardware, data_science,
game}, `clear` ≥ 0.5 and `persona_only` < 0.5. When `data/curation.jsonl`
exists, projects without an entry are not eligible (the file covers the top
N, so the lists never reach unjudged projects). Without the file every ranked
project is eligible and the documents say they are not curated.

The shipped `data/curation.jsonl` covers 3,369 projects: the top 3,000 of the
final ranking, plus projects judged in an earlier run before ETHGlobal and
Hackaday were added. The judge was `anthropic/claude-opus-5-5`, which saw only
the candidate's title, tagline and first 1,200 description characters.
Ten candidates got no answer because the model's cyber-safety filter refused
security-themed text. They have no entry, so they are not eligible.

**Diversity.** Walking the eligible projects in rank order, a project whose
cosine similarity to an already-listed one is ≥ 0.80 is not listed; it is
folded into the most similar listed project, which shows "(+N similar)". This
is greedy and exact (blocked matmul against the listed set). It catches
repeated ideas phrased alike (e.g. "Clockwrit — an agent that knows what time
it is" folds into the higher-ranked "Alberta stopped changing its clocks… 19
of 19 frontier models still put Calgary on standard time"). It does *not*
catch entries that share a template
but differ in subject: the celebrity-avatar winners of one sponsor track have
pairwise cosine 0.48–0.65 because each describes a different person. Those are
removed by `persona_only`.

**Per-hackathon cap.** Some events contribute a run of high-ranked winners
(the same sponsor track, a themed contest). After the similarity check, a
project is skipped (counted, not folded) once any of its hackathons already
has `--max-per-hackathon` listed ideas (default 3; 0 disables). Similarity is
checked first, so a near-copy is still shown as "(+N similar)" on its listed
twin even when that hackathon is full. On a 15k-record subset without
curation, the cap skipped 4,265 of 9,214 ranked projects and kept the
avatar track to 3 of the top 25.

**Rendering.** `data/ideas.csv` holds the full curated, de-duplicated, capped list
(`position`, `rank`, `novelty_adj`, `novelty`, `id`, `title`, `pitch`, `kind`,
`source`, `hackathons`, `prizes`, `url`, `nn_title`, `nn_hackathon`, `nn_sim`,
`similar_count`, `similar_ids`). `RANKINGS.md` shows its first 300 with the
closest winner elsewhere; `IDEAS.md` its first 150, grouped by topic (§6).
Both start with the generation date, per-source counts and the curation,
folding and cap counts. The pitch is the project's own tagline, or its first description
sentence when it has none; "proven at" lists its hackathons and prizes. No
text is generated.

## Limitations

- **Novelty is relative to this dataset**, not to all hackathons ever held. A
  source with poor coverage makes its typical ideas look rarer; conversely a
  heavily-sampled event family (e.g. one recurring hackathon series) shares
  vocabulary and depresses its members' scores.
- **Different from other winners ≠ good or original in the world.** Niche
  domains (a specific sport, a local language, hardware for a lab instrument)
  score high because few winners touch them, which is the intended signal for
  idea-hunting but not a quality judgement.
- **Writing style leaks into embeddings.** Non-English writeups, unusual
  formats (poems, single long lists of features), or sponsor-API-heavy texts
  can sit apart for stylistic reasons. Template stripping only covers Devpost.
- **The 0.97 near-duplicate threshold** is a heuristic: genuinely distinct
  projects with near-identical boilerplate descriptions can be merged, and
  lightly-edited resubmissions below 0.97 still count as neighbours.
- **Same project, different id** across sources is only caught by the
  near-duplicate rule, not by identity resolution.
- **Text truncation** at 300 words ignores the rest of long writeups.
- **Length adjustment** assumes length itself carries no real novelty signal;
  a genuinely unusual project with a short writeup is compared with other
  short writeups, which are on average more novel-looking, so it can drop.
- **Curation is an LLM judgement** on at most 1,200 characters of each
  writeup; misclassifications are possible, and only the top N candidates are
  ever judged.
- **Diversity threshold 0.80** folds paraphrases, not template-sharing
  entries about different subjects (see §8). The per-hackathon cap can hide a
  fourth genuinely novel idea from a large event; it remains in
  `data/rankings.csv.gz`.
- **Winner definitions differ per source** (grand prize vs. sponsor track vs.
  finalist); novelty does not weight by prize level.
- Records with no description are judged from title + tagline and are
  usually flagged `short_text`.
