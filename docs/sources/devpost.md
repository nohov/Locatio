# Devpost

[Devpost](https://devpost.com) hosts the largest public archive of hackathons (14,364 ended
hackathons as of 2026-12-15, from 2009 on). Each hackathon has a subdomain
(`<sub>.devpost.com`) with a public project gallery; each project has a public page at
`devpost.com/software/<slug>`.

Scraper: `sources/devpost.py` → `data/raw/devpost-<YYYY>.jsonl.gz` (one shard per hackathon end
year; `devpost-unknown.jsonl.gz` when the year is unknown).

```
python -m sources.devpost                       # full crawl: all stages, then write
python -m sources.devpost --limit-hackathons 40 --spread   # 40 hackathons evenly spaced across eras
python -m sources.devpost --hackathon treehacks-2024 --hackathon hackmit
python -m sources.devpost --stage hackathons|galleries|projects|write [--workers 4] [--interval 0.3]
python -m sources.devpost --announced-only      # skip hackathons with winners_announced=false
python -m sources.devpost --stage projects --fetch-all   # fetch every winner's page, ignoring the dump
```

## Endpoints and stages

Intermediate output lives in `data/work/devpost/` (gitignored). Every stage resumes: finished
hackathons and projects are skipped, and the HTTP disk cache makes reruns cheap.

1. **hackathons**: `GET https://devpost.com/api/hackathons?status[]=ended&per_page=40&page=N`
   (JSON that devpost.com's own hackathon listing calls; 40 is the per-page maximum, so the
   full listing takes 360 requests). This yields `hackathons.jsonl` with the subdomain, title, organizer,
   `submission_period_dates` (parsed into `start`/`end`), themes, registrations and the
   `winners_announced` flag. The listing cache expires after 1 day, because newly ended hackathons shift
   the page boundaries.
2. **galleries**: `GET https://<sub>.devpost.com/project-gallery?page=1`. The page embeds
   `<script id="challenge-winners-json-ld">`, a schema.org `ItemList` that lists **every** winner
   (name, project URL, and awards such as `"Winner, <prize> — <hackathon name>"`), not only the
   winners on page 1. On TreeHacks 2024 (60 winners), World's Largest Hackathon (64) and
   RevenueCat Shipaton 2025 (30), the list matched what you get by paging the gallery's winner ribbons.
   So one request per hackathon is enough. When the ItemList is missing, the scraper falls back
   to paging the gallery and collecting entries that carry the winner ribbon
   (`aside.entry-badge img[alt=Winner]`). Devpost lists winners first, so paging stops at the
   first non-winner. Output: `galleries.jsonl`, one line per hackathon (zero-winner hackathons included).
3. **projects**: `GET https://devpost.com/software/<slug>`. Project text is the same at every hackathon
   a project entered, so the stage fetches a page only when the CC-BY Hugging Face dump
   ([devpost_hf.md](devpost_hf.md), `sources.devpost_hf.load_dump_text`, about 101k dumped projects,
   winners or not) has no text for the slug. Two exceptions: it also fetches pages for gallery winners without
   prize names (the ribbon fallback), because their prizes come from the page, and it parses pages that
   are already in the HTTP cache, since those cost nothing. `--fetch-all` restores the old behaviour of
   fetching every winner. The scraper parses:
   - `description`: the text of the `#app-details-left` writeup sections, excluding the media gallery,
     "Built With" and "Try it out". Short template headings ("Inspiration", "What it does", …;
     ≤ 60 chars) are dropped. Long headings are kept, because some authors write their whole text
     inside headings. Whitespace is collapsed.
   - `tech`: the `#built-with .cp-tag` values, lowercased.
   - `links`: the "Try it out" links (`.app-links a`) plus embedded YouTube/Vimeo videos, normalized to
     watch URLs.
   - `submissions`: the "Submitted to" block (`#submissions`). For each hackathon subdomain listed, the
     scraper keeps the names of its `Winner <prize>` items.
   - `tagline`: the project page header.
   Output: `projects.jsonl.gz`. To re-parse after a parser change, delete this file. The pages come back from cache.
4. **write**: writes one `Project` record per gallery winner, for every gallery crawled so far.
   `id = devpost:<software slug>` and `hackathon.id = devpost:<subdomain>`. If a project won at
   several Devpost hackathons, it gets one record per hackathon.
   - `prizes`: the gallery ItemList awards for this hackathon (authoritative). If there are none,
     it uses the project page's "Submitted to" entry for this subdomain.
   - `title` / `tagline`: from the gallery entry, then the project page, then the dump.
   - `description` / `tech` / `links`: from the project page if it was fetched, otherwise from the dump.
     Page text is cleaner, because the dump glues inline elements together and prepends image captions. With neither source
     (page 4xx and not in the dump), `description` is `None` and the record is still written.
   Records are sharded by hackathon end year (falling back to the start year) and written with `schema.write_jsonl`.
   The full output is larger than GitHub's 100 MB file limit, so any year whose shard would exceed
   80 MB is split evenly into `devpost-<YYYY>a`, `-<YYYY>b`, …; the scraper adds parts until each is ≤ 80 MB.
   Duplicates are removed before the split. Each write removes the legacy single `devpost.jsonl.gz` and any
   `devpost-*.jsonl.gz` shard it did not write in that run. `read_all()` picks up every shard.

## How winners are identified

A record is written only for projects that Devpost marks as winners of a hackathon prize:
the gallery's winners ItemList or the winner ribbon, confirmed by the "Winner" labels on the
project page. Devpost has no separate finalist marker in these pages, so finalists without
a prize are not included.

## Sample run (2026-12-15)

There were two runs:
- `--limit-hackathons 40 --spread` (40 hackathons evenly spaced over the listing, 2013–2026)
- `--hackathon` for treehacks-2024, hackmit (2013), pennapps-xx, hack-mit-2023,
  worldslargesthackathon and mobilityintegration (2014)

| metric | value |
|---|---|
| hackathons crawled | 46 (34 with winners) |
| records | 497 |
| with description | 99.8% (median 2,270 chars) |
| with prizes | 100% (80 with more than one prize) |
| with tech tags | 95.2% |
| with links | 89.1% |
| with tagline | 95.2% |
| gallery requests per hackathon | 1.0 (ItemList present on every gallery with winners) |
| project page errors | 0 |

In the spread sample, the 12 hackathons with no winners all had `winners_announced=false`, and
all 28 with winners had it `true`. However, the flag is not reliable. In an earlier 25-hackathon probe,
`hack-the-blue-hackathon` had `false` but one ribboned winner, and `hackmit-2018` also has `false` but a
full winners list. So the default crawls every ended hackathon. `--announced-only` skips the
5,335 with the flag off, which saves about 27 minutes and loses a small number of winners.

### Full-run estimate

- Sample yield: 291 winners from 40 evenly spaced hackathons, or 7.3 per hackathon (10.4 per hackathon that has winners).
- Galleries measured partway through the full crawl (9,601 of 14,364 hackathons):
  - 7,510 hackathons with winners, 71,682 winner records and 70,509 unique winner slugs.
  - The dump has text for 43,737 of those slugs (62%).
  - The projects stage would fetch 28,164 pages. About 1.4k of them are already cached, and 57 are needed for ribbon-fallback prizes.
  - `--fetch-all` would fetch about 70k pages.
- Requests: 360 (listing) + about 14.4k (one gallery page each) + an estimated 35–40k project pages for all hackathons.
  With `--fetch-all`, it would be about 100k project pages.
- Time: live requests take about 0.5 s. With 4 workers and the global 0.3 s limiter
  (`--interval`), throughput is about 3.3 req/s. The projects stage therefore takes about 3–3.5 hours, against about 8.5 hours with
  `--fetch-all`. A crash or a rerun resumes where it stopped.
- Size: about 100k records, roughly 120 MB of gzipped output in total (sample: 497 records = 0.58 MB).
  Scaling the per-year hackathon counts, the largest year (2026, about 17k records) comes to roughly
  20 MB, so splitting is not expected. The HTTP cache
  grows by about 25 KB per page, about 2.9 GB in total.

## Politeness, robots, ToS

- `robots.txt` on devpost.com and on hackathon subdomains is `User-agent: * / Disallow:`, so it allows everything
  (it blocks only a few named bots).
- Galleries are spread across thousands of subdomains, so per-host spacing alone wouldn't cap the overall
  rate. The scraper therefore adds a process-wide limiter that spaces **live** requests across all
  devpost hosts (default 0.3 s, about 3.3 req/s). Cache hits skip it. `locatio.http` also enforces
  0.3 s per host and backs off on 429/5xx.
- The scraper uses only public, unauthenticated pages and the JSON endpoint behind devpost.com's own listing. It does not log in.
- Project text belongs to its authors. The dataset stores the URL of every record for attribution.

## Known gaps

- Hackathons whose gallery is hidden or private (4xx) produce no records. `galleries.jsonl` records the status in `error`.
- Hackathons that never marked winners on Devpost, such as many 2014–2015 ChallengePost-era events and
  in-person events that judged offline, have no winner data.
- `prizes` keeps Devpost's prize names verbatim, often including the reward, e.g.
  `"Grand Prize ($10k Cash)"`.
- Descriptions are empty when the author wrote nothing (1 of 497 in the sample).
- If a hackathon is renamed, its award strings (`… — <old name>`) no longer match, and the ItemList yields no prize
  names. That happened for 57 of 71,682 winners so far. Those winners' project pages are always fetched, and the prizes are
  matched there by subdomain.
- `software/search` JSON (which has winner flags but no hackathon) is not used.
- For slugs not fetched, the text is the dump's March 2026 snapshot. Edits made after that are missing, and the dump's text glues
  inline elements together (e.g. "buildingRiffRoll").
- Devpost reuses subdomains. `openai` and `kiroween` now point to 2026 events, and their 2025 editions moved to
  `openai2025` / `kiroween-2025`. This crawler always uses the subdomain as the listing shows it today, so
  `devpost:openai` means the current event. The `devpost_hf` importer remaps the dump's old ids to the
  new subdomains. A subdomain reused before the listing was fetched cannot be told apart.
