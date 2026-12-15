# HackerEarth

[HackerEarth hackathons](https://www.hackerearth.com/challenges/hackathon/): corporate
and college hackathons, mostly India, from 2015 on. Event pages live at
`hackerearth.com/challenges/hackathon/<slug>/` (often redirected to `<sub>.hackerearth.com`).

Module: `sources/hackerearth.py` → `data/raw/hackerearth.jsonl`

## Discovering events

The site has no public archive of past hackathons. `/api/community/challenges/compete/`
returns only about 45 current or recent events (13 hackathons) and ignores paging
params. The sitemap.xml has no event URLs. Slugs therefore come from the **Internet
Archive CDX index** (`web.archive.org/cdx/search/cdx`, prefix queries on
`hackerearth.com/challenges/hackathon/`, `/sprints/`, `/challenges/sprints/`) combined
with the live compete API. An exploratory run found about 547 candidate slugs.
CDX responses are cached for a week. CDX is slow: each page takes 30 s to several minutes.

## Endpoints per event (public JSON the frontend calls)

| Endpoint | Use |
|---|---|
| `/challengesapp/api/events/<slug>/widgets/winner/` | "Winners" widget: `list[{rank, prizes[{prize_title}], handle, team_slug, submission_url}]`. Returns 404 when the organizer declared no winners. |
| `/challengesapp/api/events/<slug>/` | title, organizer |
| `/challenges/hackathon/<slug>/` (HTML) | `start_date`/`end_date` taken from embedded Next.js flight data |
| winner `submission_url` (HTML) → `/challenges/hackathon/<event_id>/teams/<team_id>/submission/` (JSON pagelet) | lists the team's submission(s) |
| `/challenges/hackathon/<slug>/teams/<team>/submission/<sub>/` (JSON, `X-Requested-With`) | title, theme, description, tags, video/demo links |

Each event costs about 3 requests, plus about 3 per winner. The cap is roughly 547 events × ~15, or about 8k requests.

## How winners are identified

Winners come only from the organizer-declared Winners widget. `prizes` = the widget's
prize titles for that team. A widget entry with no prize titles (for example a ranked
team without a named prize) is still a declared winner.

Some events hide submissions from the public: the pagelet returns "You do not have access
to the submissions." This happened on `lyzr`. Those winners are skipped because no
project title is public. The run counts them in its `private` stat.

## Fields

- `id` `hackerearth:<event slug>/<team slug>/<submission slug>`; `url` = the public winner submission page
- `hackathon.id` `hackerearth:<slug>`; `organizer` from event API; dates from the event page
- `description` = "Project Description" text; `tech` = project tags; `links` = video iframe + demo links. Signed S3 presentation links expire, so they are dropped.
- `tagline` not available

## Counts

Full run on 2026-12-15 (`python -m sources.hackerearth`): 549 candidate events checked,
258 with a public Winners widget, 1,196 winner slots, 703 skipped because the
submission is private, 5 with no page. Output: **501 records** across 80 hackathons
(`[hackerearth] wrote 501 records; {'events': 258, 'winners': 1196, 'private': 703, 'no_page': 5}`).

Exploratory probe of 12 archived slugs: 6 had a declared Winners widget (3–4 winners
each), and 6 had `widget.winner=false` (404).

## Spot checks done during development (live, 2026-12-15)

- `hackcbs-40` (hackCBS 4.0, 2021-10-29): widget rank 6 "NFT.Minters", prize "First Prize" → submission "Musixverse- An NFT Marketplace for Musicians and Fans", tags reactjs/solidity/web3/bootstrap 3, demo youtu.be/HUONGPOYTwU. Matches the public submission page.
- `0feetaway-hackathon` (Grindr, 2016-05-07): rank 1 "DextrousInc", "1st Prize" → "LetsDate"; rank 2 "Masc4Masc", "2nd Prize" → "DTF".
- `nec-hackathon-transport`: "Hacksters" → "Vehiculum", "Tulip" → "Travel Sync" (both "3rd Prize").

## Gaps

- Coverage depends on which event URLs the Wayback Machine captured.
- Events that never filled the Winners widget have no winner data. Older events often announced winners only in a blog post.
- Events with private submissions yield no records.
- `/challenges/sprints/<slug>/leaderboard/` (the widget's `leaderboard_url`) returns HTTP 500 and is not used.

## robots / ToS

`robots.txt` allows `/` and disallows `/*AJAX`, `?login=` and locale prefixes. The endpoints used here
are not `/AJAX` paths. The submission pagelets are the `/challenges/hackathon/.../submission/`
JSON views the public submission page loads. No login is used. Requests are spaced 0.4 s apart on
www.hackerearth.com and 1 s apart on web.archive.org.
