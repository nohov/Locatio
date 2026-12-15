# AI Tinkerers

[AI Tinkerers](https://aitinkerers.org) is a network of ~285 city chapters that run AI
hackathons (often co-hosted with ElevenLabs, Neo4j, Redis, MongoDB, MIT/Harvard groups, …).
Each hackathon has a public portal with a results page and one page per entry.

Scraper: `sources/aitinkerers.py` → `data/raw/aitinkerers.jsonl`.

```
python -m sources.aitinkerers            # every hackathon in the index
python -m sources.aitinkerers --limit 5  # first 5 hackathons of the index
```

## Endpoints (all server-rendered HTML)

1. `GET https://aitinkerers.org/hackathons?page=N` (N = 1…, cached 1 day) → one `<article>`
   card per hackathon: city, date (`Dec 1, 2026`), name, link to `/hackathons/h_<id>/showcase`.
   Paging stops at the first page with no new hackathon or an error (page 12 returns HTTP 500;
   pages 1–11 hold all 246 hackathons on 2026-12-15). Cards without an `h_` link are open/upcoming
   events hosted on chapter pages and are skipped. Neither the main sitemap nor the city
   sitemaps list hackathons, so the index is the only enumeration route.
2. `GET https://aitinkerers.org/hackathons/h_<id>/results` → `Results` section with
   `<h3>Winners</h3>` and `<h3>Finalists</h3>`. Each placed entry is a card: a badge `<span>`
   (`1st Place`, `2nd Place`, `3rd Place`, `Finalist`, or custom awards such as
   `Demos winner`, `Best n8n`, `Jury's choice`) followed by
   `<h4><a href="/hackathons/h_<id>/entries/ht_<id>">Title</a></h4>`. Unpublished results show
   "Results Coming Soon" and yield nothing.
3. `GET https://aitinkerers.org/hackathons/h_<id>/entries/ht_<id>` → `<h1>` title, one-liner
   `<p>`, sections `Project Description`, `Products & Tools`, `Additional Links`, demo video
   links (`data-project-video-url`).

## Winner identification

Every entry linked from a results-page card is written. `prizes` = the card badge texts for
that entry, deduplicated (an entry that placed and was a finalist gets e.g.
`["1st Place", "Finalist"]`). If a card has no badge, the section name is used (`Winner` /
`Finalist`). Finalists are included (contract: finalists count as winners).

## Fields

| Field | Source |
|---|---|
| `id` | `aitinkerers:ht_<id>` (entry token) |
| `hackathon.id` | `aitinkerers:h_<id>` |
| `hackathon.name` / `start` | index card name and date (the hackathon day; `end` unknown) |
| `hackathon.organizer` | `AI Tinkerers <city>` from the card |
| `title` | entry `<h1>` |
| `tagline` | entry one-liner, **dropped** when it is the site's auto-generated team bio ("Team led by …", "Team consisting of …": 133 of 218), and with any "led by / built by <name>" clause removed |
| `description` | `Project Description` text (headings, paragraphs, list items); falls back to the tagline |
| `tech` | `Products & Tools` tags, lowercased; free-text tags > 40 chars or containing `*`, `:`, or a trailing `.` (pasted sentences/markdown) are dropped, as is "AI Tinkerers" |
| `links` | demo video URLs + `Additional Links`, excluding aitinkerers.org (hosted media) |

Team member names on entry pages are never stored. Two entries titled with a member's name
are retitled: "`<Name>` is …" from the description (`Duet`), else the GitHub repo name
(`nomeetingseveragain`), else the description's first words.

## Counts (run of 2026-12-15)

- 246 hackathons in the index (2025-04 → 2027 incl. upcoming); **50** have published results.
- **218 records** across **50 hackathons** (2025-04-25 → 2026-12-08).
- Prizes: Finalist 136, 1st Place 41, 2nd Place 35, 3rd Place 30, plus ~20 sponsor/special awards.
- ≈ 480 requests (12 index pages, 246 results pages, 218 entry pages), 0.5 s interval per host.

## Gaps

- Most hackathons (196 of 246) never published results ("Results Coming Soon"); their entries are
  not winners and are not recorded.
- `hackathon.end` is not on the index; multi-day events only have the start date.
- `tech` is user-entered and noisy (company names such as "stealth startup" appear).
- Entry descriptions are the team's own submission text; some are short or templated
  ("Title: … Description: …").

## Robots / terms

`robots.txt` allows `/` and disallows `/api/`, `/admin/`, `/signin`, job-visit and RSVP paths.
A keyed "Agent API" exists (`/.well-known/api-catalog`) and is **not** used. Only public HTML
pages are fetched, without login. No licence is stated for entry text.

## Spot-check (2026-12-15)

Three random records re-fetched live: `h_VX1czfEIeZU/ht_Gt9CnZfmZH4` "NullPointerException"
(`Best n8n`, ElevenLabs Worldwide Hackathon), `h_VYA_jW6dGkk/ht_YDQyUkyU--0` "r(ed)izz"
(`3rd Place`, Redis Mini Hack Dubai), `h_bC5QnI6_8-c/ht_wy6zRq_RAxE` "CreditGoose" (`2nd Place`,
Structured Finance Hackathon 2025). Title, results-page badge and description text matched.
