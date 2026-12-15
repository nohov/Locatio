# HackQuest (`hackquest`)

[HackQuest](https://www.hackquest.io) is a web3 developer-education platform that hosts hackathons. It
absorbed BuidlBox: <https://app.buidlbox.io/> is titled "BuidlBox - Now part of HackQuest".

- Module: `sources/hackquest.py` (`python -m sources.hackquest [--limit N]`)
- Output: `data/raw/hackquest.jsonl`: **165 records** (165 distinct projects) from **20 hackathons**
  (Aug 2024 – Oct 2026). 164 have a description; all 165 have tech/track tags and at least one link.

## Endpoints

GraphQL: `POST https://api.hackquest.io/graphql`, JSON `{query, variables}`, no auth. The query shapes
come from the site's own Next.js bundle (`/_next/static/chunks/1237-*.js`).

| Query | Use |
|---|---|
| `listHackathons(page, limit)` | All 115 hackathons: `id`, `alias`, `name`, `winnerCount`, `timeline{submissionOpen submissionClose}`, `info{host}`. 3 pages of 50. |
| `findHackathonReward(hackathonId)` | The hackathon's prize tracks (`id`, `name`, `announce`). Each lists its candidate `projects` with `name`, `alias`, `oneLineIntro`, HTML `description`, `teachStack`, `tracks`, `openSourceLink`, `demoVideo`, `pitchVideo`, `projectLinks`, and `winner{id rewardId place announce}`. This is the frontend's `FindHackathonReward` query (the hackathon page's prize/winner tab). |

A full run is about 120 requests. Requests are **2 s apart** (`set_interval("api.hackquest.io", 2.0)`),
so it takes about 4.5 minutes. Responses are disk-cached.

## The flaky `winner` field: what was tried

The survey found that `listProjects { … winner { place id name } }` (the gallery query
`HackathonListProjects`) resolved once and then returned 503 on every later try. The retry, at
1 request every 2–3 s with page sizes of 1–20, found:

- `listProjects` **without** `winner` returns 200 in about 1 s (`total` 5,671; 4,915 submitted).
- `listProjects(limit: 1) { data { winner { id } } }` returns **503 Service Unavailable after about 20 s**.
  This happened 6 times in a row across different `winner` sub-selections, while plain `listHackathons`
  and `listProjects` calls in between returned 200 in under 1 s. One `limit: 2` call did return 200
  with `"winner": []`. So the resolver itself times out on that path; it is not rate limiting.
- `ProjectV3WhereInput` has no `winner` filter, so the gallery cannot be narrowed to winners.
- `findHackathonWinner` needs auth (`"No auth token"`), as the survey found.

**Workaround used**: `findHackathonReward(hackathonId)` resolves `projects { winner { … } }` per prize
track without errors. A project won a track when its `winner[]` has an entry whose `rewardId` equals
that track's id. The resulting per-hackathon counts match `listHackathons.winnerCount` for 17 of the 20
hackathons with winners.

The resolver also sometimes returns every track with `projects: []`. Three re-queries 15 s later
returned the same empty lists for 0G APAC, Hack4Bengal 4.0 and Arbitrum X EDU Chain, while an earlier
cached response had their winners. `[INFERENCE]` This is server-side flakiness, as with `listProjects`.
The scraper keeps the first non-empty response, and when a hackathon has `winnerCount > 0` but every
track comes back empty, it re-asks up to 3 times (15 s apart, overwriting the cache).

## How winners are identified

- Winner = a (project, prize track) pair where `winner[].rewardId == track.id`. `prizes` = the track
  names, e.g. `Best use of Starknet`, `Honorable mentions`, `🏅 The FastPass Access`. 10 projects won
  two tracks at one hackathon, so their records list both.
- `winner.place` is **not** used. Its values are not ranks: 132 for all 8 winners of the single HackOdisha
  4.0 track, and 25/4/8/6 within one "General Track". `winner.name` is a placeholder (`"x"`).
- Winners with `announce: false` are skipped. Only one hackathon, 0G APAC, has an unannounced track
  (Excellence Awards), and that track had no winners yet.

## Fields

- `id` / `url`: `hackquest:<project alias>` and `https://www.hackquest.io/projects/<alias>`.
- `title` / `tagline`: `name` / `oneLineIntro`.
- `description`: the HTML `description` converted to text with BeautifulSoup, whitespace collapsed.
- `tech`: `teachStack` (the API's spelling) plus `tracks` (`DeFi`, `AI`, `NFT`, …), lowercased.
- `links`: `openSourceLink`, `demoVideo`, `pitchVideo` and `projectLinks`.
- `hackathon`: `id = hackquest:<alias>`, `url = https://www.hackquest.io/hackathons/<alias>`,
  `start`/`end` = `submissionOpen`/`submissionClose`, `organizer` = `info.host`.

## Known gaps

- **Linea August Dev Cook-off** (`winnerCount` 2): `findHackathonReward` fails with
  `"Cannot read properties of null (reading 'announce')"` (a server-side bug), so its 2 winners are
  missing. A `listProjects` call filtered to this hackathon shows `winner: []` on the 5 projects it
  returned.
- **Starknet Re{ignite}** 17 of 22, **Forte Hacks** 15 of 18, **Move on Sui** 14 of 17: `winnerCount`
  counts (project, track) wins, and records merge a project's multiple tracks. Counting tracks, the
  numbers match exactly (22 / 18 / 17).
- Only 21 of 115 hackathons have `winnerCount > 0`. The rest either have no winners set on the platform
  or are still running.
- BuidlBox-era hackathons are not in `listHackathons`.

## Robots / ToS

- `www.hackquest.io/robots.txt`: `Disallow: /api/`, `/auth/`, … (the website's own `/api/` path, not used).
  `api.hackquest.io/robots.txt` returns 404 (no rules). The scraper only calls the GraphQL host the
  frontend itself calls, with no token, and never uses queries that need login.
- No personal data is stored: `teamLead`, `members` and wallet fields are not requested.

## Spot checks (live HTML, uncached, 2026-12-15)

| record | live project page |
|---|---|
| StableUPI @ Arbitrum Open House India | `<title>StableUPI - HackQuest</title>`. The page's embedded data contains the prize track "Honorable mentions" and the start of the stored description. |
| Vested Token Market @ Move on Sui | Title matches. The embedded data has `"winner":[{"id":66,…},{"id":52,…}]` (two wins), matching the 2 stored prizes `General Track`, `Scallop Track`. |
| Alertify @ HackOdisha 4.0 | Title matches. Embedded `"winner":[{"id":97,"name":"x","hackathonName":"HackOdisha 4.0"}]`. |
| (negative) Blind Box | Not a winner. Its page embeds `"winner":[]`, and it is not in the output. |
