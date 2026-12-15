# Colosseum / Solana Foundation hackathons (`colosseum`)

Winners of the global online Solana hackathons, 2020 to 2026. Since Renaissance (2024), Colosseum runs them; before that the Solana Foundation ran them.

- Module: `sources/colosseum.py` (`python -m sources.colosseum [--no-archive]`)
- Output: `data/raw/colosseum.jsonl`: **716 records** (407 prize winners, 309 honorable mentions), 12 hackathons, 615 with a description

## Endpoints

| What | URL | Notes |
|---|---|---|
| Colosseum hall of fame | `https://api.colosseum.com/api/hackathon/hall-of-fame` | The public JSON that `colosseum.com/arena/hackathon/hall-of-fame` loads in the browser. No auth. One request returns every finished Colosseum hackathon with `prizeGroups` (Grand Prize, Track Winners, Awards, Honorable Mentions), and each winner's full project submission. |
| Solana Foundation recaps | `https://solana.com/news/<post>` | The winner announcement posts listed on `solana.com/hackathons`. Parsed from the `<article>` HTML. |
| Retired project pages | `https://web.archive.org/web/<year>id_/https://solana.com/{riptide/voting,summercamp/voting,grizzlython/projects}/<slug>` | solana.com now redirects these pages to its archive page. The Wayback snapshot's `__NEXT_DATA__.props.pageProps.hackathonProject` holds the original submission (description, repo, presentation). The scraper waits 2 s between Wayback requests. |

`/api/projects/directories` lists the Colosseum hackathons (ids 2 to 7). Crypto World's Fair is still running (phase 3) and has no announced winners yet.

## How winners are identified

- **Colosseum API**: every entry in `prizeGroups[].winners[]`. `prizes` takes `prize.name`, for example `Grand Prize`, `1st Place - DePin`, `Honorable Mention - Gaming`, or `University Award`. Frontier's track prizes are only named `Winner`, so those records get the group name `Track Winners`.
- **Recaps with project links** (Riptide, Summer Camp, Grizzlython, Hyperdrive): every link to a project page inside the `<p>`/`<li>` under each `<h2>` track heading.
  - The placement comes from the surrounding text (`first prize goes to`, `Second:`, ...).
  - Sponsor prizes come from `<strong>X Prize:</strong>` list items.
  - Projects listed after the "honorable mentions" sentence become `<Track> - Honorable Mention`.
  - The recap's one-line blurb becomes `tagline` and the archived submission becomes `description`. If no snapshot exists, the blurb is the description.
- **Older heading-style recaps** (Wormhole/inaugural 2020, Serum DeFi 2021, Season 2021): `<p><strong>Name</strong></p>` or `<h3>` followed by a description paragraph and a link list. The prize is the enclosing `<h2>` (for example `First Place Winners`, `DeFi Track - #1`, `Serum Prize`). Season's honorable mentions only have names.

A project that won several prizes at one hackathon is one record that lists all of them.

## Fields

- `id`: `colosseum:<numeric project id>` for API records; `colosseum:<hackathon>/<project slug>` for recap records.
- `url`: the arena project page (API records) or the recap post (recap records; the original project pages are gone).
- `hackathon.start/end`: only known for the Colosseum-run events (from the API). The older events have none.
- `tech`: empty. Neither source has built-with tags: `technologies` is null in every hall-of-fame record, and the recaps don't list any.
- `links`: repo, website, presentation and demo links when available.

## Counts

| hackathon | records | prize winners | honorable mentions only | with description |
|---|---|---|---|---|
| renaissance (2024) | 85 | 34 | 51 | 85 |
| radar (2024) | 58 | 39 | 19 | 58 |
| breakout (2025) | 85 | 46 | 39 | 85 |
| cypherpunk (2025) | 65 | 33 | 32 | 65 |
| frontier (2026) | 44 | 28 | 16 | 44 |
| wormhole / inaugural (2020) | 14 | 14 | 0 | 14 |
| serum-defi (2021) | 10 | 10 | 0 | 10 |
| season (2021) | 67 | 39 | 28 | 39 |
| riptide (2022) | 77 | 53 | 24 | 77 |
| summercamp (2022) | 55 | 34 | 21 | 55 |
| grizzlython (2023) | 67 | 38 | 29 | 44 |
| hyperdrive (2023) | 89 | 39 | 50 | 39 |

## Known gaps

- **Ignition (2021) is skipped on purpose**: its winners link to `devpost.com/software/...`, so the Devpost source covers it.
- **Hyperdrive**: `hyperdrive.solana.com` no longer resolves (DNS), and its archived explorer page is rendered client-side. Prize winners only have the recap's one-sentence blurb; honorable mentions only have names.
- **Wayback 404s**: some Grizzlython honorable mentions were never archived, so they have no description.
- **Recap parsing**: the recaps are prose, so the parser can miss some prizes:
  - Riptide's Jupiter prize lists `mtnPay [$15k]` without a link, so mtnPay's record lacks that prize.
  - The Serum DeFi "Torus Award" (Sushi Warrior) is described only in prose and isn't recorded as a prize.
- **Not included**: Colosseum "Eternal" awards (a rolling program, not a hackathon, with empty descriptions) and regional side tracks that aren't in the hall of fame.

## Robots / ToS

- `colosseum.com/robots.txt` allows `/arena/projects/` and `/arena/hackathon/hall-of-fame`. The API host has no robots.txt (404). The scraper calls only the one public read endpoint that the hall-of-fame page uses, without auth.
- `solana.com/robots.txt` is `Allow: /`.
- Wayback snapshots are read at 0.5 req/s.

## Spot checks (live, 2026-12-15)

1. `colosseum:12382` Sudont (Frontier): the live page `colosseum.com/arena/projects/explore/sudont` shows the same description text, hackathon Frontier, and prize `Winner` (stored as `Track Winners`).
2. `colosseum:riptide/cronos`: the recap lists Cronos as Grand Champion and under "Jet Protocol Prize". The Wayback submission text matches the stored description.
3. `colosseum:grizzlython/tap`: the recap says "For the Mobile track, first prize goes to Tap". The stored prize is `Mobile Track - 1st Place`, and the repo is `github.com/austinmilt/tap-cash` (from the archived submission).
