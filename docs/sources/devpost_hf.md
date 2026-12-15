# Devpost — Hugging Face dump backfill (`xenosaac/alphahack-devpost`)

Public dataset of Devpost project and event pages:
<https://huggingface.co/datasets/xenosaac/alphahack-devpost>. It was built for hackathon-outcome
prediction ("AlphaHack"). Project pages were crawled in March 2026 and event pages between 2019 and 2026.
We import only the winners as **Devpost records**: `source = "devpost"`, with the same ids as the live
crawler (`sources/devpost.py`, [devpost.md](devpost.md)). `read_all()` therefore merges the two by
`(id, hackathon.id)`. Only the file names say `devpost_hf`.

Scraper: `sources/devpost_hf.py` → `data/raw/devpost_hf-<YYYY>.jsonl.gz`. There is one shard per hackathon end year,
or start year when there is no end date. `devpost_hf-unknown.jsonl.gz` holds records without a date. A year over
80 MB would be split into `-<YYYY>a`, `-<YYYY>b`, …. Today the largest shard is 8.4 MB, about 48 MB in total.

```
python -m sources.devpost_hf                    # download + write
python -m sources.devpost_hf --stage download|write [--limit N] [--workers 2] [--interval 1.0]
```

## License and attribution

- License: **CC BY 4.0**. The card front-matter says `license: cc-by-4.0`, and the repo `LICENSE` file is
  "Creative Commons Attribution 4.0 International (CC BY 4.0)". That license covers the JSONL/Parquet
  data and the model artifacts. The source code in the companion GitHub repo is MIT.
- Attribution: *AlphaHack Devpost Dataset* by xenosaac,
  <https://huggingface.co/datasets/xenosaac/alphahack-devpost>, CC BY 4.0
  (<https://creativecommons.org/licenses/by/4.0/>). We used revision
  `31afb9462dc9cf92076b4bb25c7f17997422ffdb` (2026-04-30).
- **Changes made**: kept winner rows only. Attributed wins per hackathon (see below), with some
  rows dropped or corrected from live Devpost pages. Cleaned description text. Took hackathon
  names and dates from Devpost's listing. Mapped to our schema. Dropped every other column.
- The dataset says its text fields are "reproduced as originally posted by their respective authors".
  Those authors keep their rights to their writeups. The dump has already removed team-member fields
  (Devpost usernames), and we store no personal names.
- The download uses the public Hub endpoints, with no token: `GET https://huggingface.co/api/datasets/<repo>/tree/<rev>`
  and `GET https://huggingface.co/datasets/<repo>/resolve/<rev>/<path>`.

## Endpoints and stages

1. **download**: `events/events.jsonl` (18 MB) and `projects/projects_00…09.jsonl` (902 MB), 11 files
   saved to `data/work/devpost_hf/` (gitignored). A file whose size matches the Hub listing is skipped.
   A partial file is resumed with an HTTP `Range` request. These files are plain JSONL, so no
   `huggingface_hub`/`pyarrow` dependency is needed.
2. **write**: streams the 265,088 project rows and keeps the winner rows. It **skips every hackathon whose
   gallery the live crawler has read** (each line of `data/work/devpost/galleries.jsonl` with no `error`,
   matched after the subdomain remapping below). The crawler's gallery winners list, with prize names,
   is authoritative, and the crawler writes those records itself. If `galleries.jsonl` is missing, the
   stage logs a warning and filters nothing. It then checks some of the remaining rows on
   `devpost.com/software/<slug>` (see below) and writes the shards with `schema.write_jsonl`.

`load_dump_text(slugs=None) -> dict[slug, {description, tech, links, tagline}]` returns the same cleaned
text for any dump project (about 101k slugs, winners or not). The live crawler uses it to reuse the dump's text
for its gallery winners.

Fields per record:

| field | from |
|---|---|
| `id` | `devpost:<slug>` from the row's `source_url` (`https://devpost.com/software/<slug>`; every row has this form) |
| `hackathon.id` | `devpost:<event_id>`. `event_id` is the `<sub>.devpost.com` subdomain; it equals the subdomain of the event's `source_url` for all 11,972 events. Reused subdomains are remapped (see Gaps). |
| `hackathon.name/url/start/end/organizer` | Devpost's public hackathon listing (`/api/hackathons?status[]=ended`). The scraper reads the live crawler's `data/work/devpost/hackathons.jsonl`, or fetches the same pages through the shared HTTP cache. The dump's events have dates for only 4 of the 6,912 events with winners. If the listing lacks the subdomain, the dump's `event_name`/`host_institution` is used and dates are left empty. |
| `title`, `tagline` | dump `title`, `tagline` |
| `description` | dump `full_description`, cleaned. The dump's text has no separators between HTML elements. We cut the appended `Built With<tags>` / `Try it out<links>` tail (matched for 50,381 of 51,114 winner rows). We drop template headings glued to the next word (`Inspiration`, `What it does`, `How we built it`, `Challenges we ran into`, `Accomplishments that we're proud of`, `What we learned`, `What's next for <title>`). Then we collapse whitespace. |
| `tech` | dump `tech_tags`, lowercased |
| `links` | dump `github_url`, `live_demo_url`, `demo_video_url`. YouTube/Vimeo embeds are turned into watch URLs, as the crawler does. |
| `prizes` | `["Winner"]`. The dump's `prizes_won` has only `{"prize_name": "Winner"}` entries (64,502 of 64,502) and no `prize_amount`. Checked records carry the real prize names from the project page. |
| `fetched_at` | dump `scrape_timestamp` (March 2026, no timezone). For checked records, the time of the live check. |

## How winners are identified

A row is a candidate when `is_winner` is true. In all 265,088 rows, `is_winner` is true exactly
when `prizes_won` is non-empty, giving 51,114 rows, 47,974 project slugs and 6,912 events.

**The dump's winner flag is per project, not per hackathon.** The dump crawled each project page
and copied its "Winner" labels onto every event row of that project. So a project submitted to
several hackathons is flagged a winner at all of them, even where it won nothing. Example:
`hackeps2019-spahetti-team` won "Bonàrea" at `hackeps2019`, yet the dump marks it a winner at `hackeps2020` too.
Of the 31 multi-event dump winners at hackathons our crawler has covered, 22 were false. The scraper handles this as follows:

- **Slugs with several dump rows** (1,667 slugs, 4,807 rows): it fetches the live project page
  (`devpost.com/software/<slug>`, parsed by the crawler's `parse_project`). It keeps an event only if
  the page's "Submitted to" block shows a `Winner` label for that hackathon, and then uses the page's
  prize names, writeup, built-with tags and links. Result: 1,543 rows kept, 3,253 dropped (no win at that
  hackathon), 11 dropped because the page is gone (404).
- **Slugs with one dump row**: these are taken from the dump as they are. If the project page is
  already in the shared HTTP cache (fetched by the live crawler), it is checked the same way at no
  request cost: 320 slugs, 10 more rows dropped. A single row can still be wrong, when the project won at
  a hackathon whose gallery the dump did not crawl. Measured: **2 false of 80** in a random live sample, and
  **2 false of 234** among single-row dump winners at hackathons the crawler covered. That is
  **≈1–2.5 % false positives** among the 45,989 unchecked records. All four errors were wins at another
  hackathon.

The dump has no finalist-only marker, so non-winning finalists are not included.

## Result

**Expected output with the crawler filter.** This was tested offline on a partial `galleries.jsonl`: 9,436
of 14,364 hackathons, none with errors. 45,111 of the 51,114 winner rows sit at crawler-covered hackathons,
leaving 6,003 rows and **5,538 records at 1,585 hackathons**. Once the gallery stage has covered every listed
hackathon, only the dump's hackathons missing from Devpost's listing remain: **39 records at 6 hackathons**
(`appcelerator-iOS7`, `build-with-gemini-28738`, `cloud9`, `hacknomics`, `lavapunk`, `treelinev1`). Hackathons
whose gallery read fails also remain. With a complete crawl, the dump's main contribution is its text
(`load_dump_text`).

The figures below are from the run on 2026-12-15, **before the crawler filter**. That run kept the dump's winners
at every hackathon, and the shards in `data/raw/` are still from it until the write stage is rerun.

| metric | value |
|---|---|
| records | **47,840** (19 shards, ≈48 MB gzip) |
| distinct projects | 47,577 |
| distinct hackathons | **6,794** |
| hackathon dates | 2009-12-08 → 2026-04-05 (end date, else start date) |
| records without a date | 39 (6 hackathons no longer in Devpost's listing: `appcelerator-iOS7`, `lavapunk`, `build-with-gemini-28738`, `hacknomics`, `cloud9`, `treelinev1`) |
| with description / tech / links | 47,793 / 46,516 / 42,405 |
| real prize names (checked) | 1,851; the other 45,989 have `prizes = ["Winner"]` |
| requests | 12 to huggingface.co. About 1,760 to devpost.com (1,667 checks, plus spot checks), at 1 req/s (`--interval`), shared cache with the crawler |

Records per end year: 2009 10 · 2010 29 · 2011 106 · 2012 41 · 2013 244 · 2014 1,244 · 2015 1,860 ·
2016 2,458 · 2017 2,943 · 2018 3,227 · 2019 3,331 · 2020 4,005 · 2021 4,820 · 2022 5,166 · 2023 4,643 ·
2024 5,058 · 2025 6,377 · 2026 2,239 · unknown 39.

### Overlap with the live crawler sample (`data/raw/devpost-*.jsonl.gz`, 497 records, 34 hackathons)

- **241 of the 497 `(id, hackathon.id)` keys match exactly.** Every dump record at a crawled hackathon is
  also in the crawl (0 extra).
- 22 of the 34 crawled hackathons have dump winners. The other 12 (e.g. `hackmit`, `pennapps-xx`, `treehacks-2024`,
  `boost-hacks-ii`) are listed in the dump's `events.jsonl` but have no project rows: only 8,074 of the 11,972
  events have any. In the 22 shared hackathons the crawler has 244 records and the dump 241. The 3 extra
  crawler records (prizes "All Participants" / "Participant") are projects the dump holds only under other events.
- The 241 matching records were all checked from the shared cache, so the written fields are identical to
  the crawler's. A separate comparison of the **raw dump** fields with the crawler for those 241:
  - titles: 241/241 equal
  - tech: 241/241 equal
  - number of "Winner" entries equal to the crawler's number of prizes: 239/241
  - cleaned description against the crawler's description: token Jaccard median 0.96, 10th percentile 0.80
- Spot checks of 3 unchecked records against the live pages:

  | record | live prizes | title, tech | description Jaccard |
  |---|---|---|---|
  | `x-04g7rw` @ `developercircles2020` | "Global First Place – English Tutorial for Beginners", … | equal | 0.99 |
  | `bed-a-thon` @ `vthacks-13` | "[Deloitte \| Databricks] JBL Flip 5…" | equal | 0.70 (glued words) |
  | `flicks-3gplf4` @ `vichack` | "Runners Ups" | equal | 0.96 |

  All three are real wins at that hackathon.

## Gaps and caveats

- **Prize names** are only the label "Winner" for unchecked records. When a record also comes from the crawler,
  `read_all()` drops the bare "Winner" in favour of the real names.
- **Description noise**: the dump flattened HTML without separators. Inline elements run into the
  neighbouring words (`buildingRiffRoll`), and image captions are prepended (`Landing PageProfile Creation…`).
  After cleaning, the dump text is still longer than the crawler's in 144 of 241 overlapping records. When
  both exist, `read_all()` prefers the crawler's `devpost-*` copy over the `devpost_hf-*` one.
- **Coverage**: the dump has project rows for 8,074 events (6,912 with winners). Devpost lists 14,364 ended
  hackathons, and the dump has nothing after its March 2026 crawl.
- **Reused subdomains**: Devpost reassigns subdomains. After the dump's crawl, `openai` and `kiroween` became
  2026 hackathons, and their 2025 editions moved to `openai2025` / `kiroween-2025`. When the listing row for a
  subdomain starts after the dump crawled it, the scraper looks for a listing row whose subdomain extends it
  and whose name equals the dump's event name, and uses that id (70 records remapped). In general,
  `devpost:<sub>` ids are not stable across years, for the live crawler either.
- About 1–2.5 % of unchecked records are wins at a different hackathon (see above).
- robots.txt: huggingface.co has `User-agent: * / Allow: /`, and devpost.com has `User-agent: *` with an empty
  `Disallow:` (it blocks only specific bots). The Devpost checks use the crawler's rate limiter and cache,
  with no login.
