# junction — Junction hackathons (hackjunction.com), from archived records

Module: `sources/junction.py` → `data/raw/junction.jsonl` (`python -m sources.junction`).

## What it is

Junction is Europe's largest hackathon series (Helsinki/Espoo, plus JunctionX city events). Its project galleries
are **no longer reachable live**:

| Gallery | Status (2026-12-15) |
|---|---|
| `app.hackjunction.com` (JunctionApp, 2019–2023) | DNS does not resolve (getaddrinfo failed) |
| `projects.hackjunction.com` (2018 gallery) | DNS does not resolve |
| `eu.junctionplatform.com` (JunctionApp, 2024) | TCP connect timeout |
| `hackjunction.app` (new platform, 2025+) | Public tRPC `event.getAllPastEvents` lists 31 events, but `event.getFinalists` returns **401 "You must be logged in"**. No public gallery route exists (`/hackathons/<slug>/gallery`, `/projects/...` → 404). Logging in is out of scope. |
| `blog.hackjunction.com` (Medium custom domain) | DNS does not resolve |

All records therefore come from **Internet Archive (Wayback Machine) captures** of public Junction pages and
public JunctionApp API responses.

## Endpoints and parts

1. **JunctionApp public API captures.** A CDX prefix query (`/cdx/search/cdx?url=<host>/api/&matchType=prefix`) runs on
   both JunctionApp hosts. Every archived `GET /api/events/public/<slug>` has a `finalists` list of project ids. It is joined
   with the archived `GET /api/projects/<slug>` gallery, which has full project JSON: `name`, `punchline`, `description`,
   `technologies`, `challenges`, and `source`/`demo`/`video` links. Results:
   - `junction-2024`: 10 finalists.
   - `hack-and-heal-hybrid-hackathon-2022`: 6 finalists.
   - `hack-the-arctic` (2021) and `hackathon-for-good-7` (2025) were archived with an empty `finalists` list and no
     project `achievements`, so they contribute nothing.
2. **`hackjunction.com/past-projects`** (2025 Webflow site, archived). Its "see the winning project" link points to
   `junction-2024/view/672e88146afb9482214df2ea`. The prize label comes from that project's own `challenges` field:
   KONE "BIM for any building, by anyone" challenge winner.
3. **Official winner announcements that list names only:**
   - `live.hackjunction.com/winners/` (Junction 2018, capture 20190112162425) lists the main prize, 11 track winners, and
     "the winning teams and runner-ups" of 46 challenges. The page does not separate winners from runners-up, so those
     records carry `Challenge winner or runner-up: <challenge> (<track> track)`.
   - "The winners of Junction 2019" (blog.hackjunction.com, capture 20191219094110) lists the main prize podium, track
     winners, and per-challenge Winner / First runner up / Second runner up / honourable mentions.
   - "A hackathon for a better world — the winners of Solve the SDGs" (blog, 2020, capture 20220814113658) lists 3 challenge
     winners and the main winner.

   A team named in several categories of one event is one record with all its prizes. These records have
   `description = null`, `tech = []` and `links = []`, because no writeup survives. `url` is the Wayback snapshot of the announcement.

## Counts

**182 records.**

| Hackathon | Records | Has description |
|---|---|---|
| junction-2024 | 11 (10 finalists + KONE challenge winner) | yes |
| hack-and-heal-hybrid-hackathon-2022 | 6 finalists | yes |
| junction-2018 | 102 | no (names only) |
| junction-2019 | 60 | no (names only) |
| solve-the-sdgs-2020 | 3 | no (names only) |

## Fields

- API records:
  - `id` is `junction:<JunctionApp project _id>`.
  - `url` is the original gallery URL (`https://<host>/projects/<slug>/view/<id>`), which is now dead.
  - `tagline` is `punchline` and `description` is the markdown description converted to plain text.
  - `tech` is `technologies` plus `challenge: <name>`.
  - Hackathon dates come from `startTime`/`endTime`.
- Name-only records: `id` is `junction:<event>/<slugified team name>`.

## Spot check (2026-12-15, against the archived pages, since the live pages are gone)

- `InsightGrid`: its id `672e47346afb9482214df224` is in `finalists` of the archived `api/events/public/junction-2024`.
- `Oneiro`: the 2018 page has `<p>Main Prize:</p><p>Oneiro</p>`.
- `YouRock` and `Big Spender`: the 2019 post has "Improving Your Financial Future — BlackRock · Winner: YouRock · Runner up: Big Spender".

## Known gaps / not attempted

- **Not captured anywhere public:**
  - challenge winners for 2020–2024;
  - every 2025+ result (behind login on hackjunction.app);
  - the JunctionX city editions.
- JunctionX city sites carry bespoke prose winner pages (e.g. https://lisbon.hackjunction.com/past-events/2026/winners/),
  each with only 1–3 winners. Those are not parsed here.
- 2018 and 2019 winners have no descriptions, and the archive did not capture the 2018/2019 galleries. The 2019 gallery is a
  client-side SPA whose `api/projects/junction-2019` response was never archived.
- Team names are matched by their exact (case/space-insensitive) spelling within one event. "Tassu Passu" and "TassuPassu"
  merge. Different spellings of one team would not.

## robots / ToS

The Wayback Machine is accessed politely: CDX plus `id_` raw captures, at a 1.5 s interval, with extra cool-down on 429.
The original pages were public. No login, private API or CAPTCHA was involved. About 30 requests in total.
