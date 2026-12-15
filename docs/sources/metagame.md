# Metagame (`metagame`)

A hand-curated dataset of notable hackathon winners, mostly from 2024–2026. It covers AI-lab hackathons
(OpenAI, Anthropic, Mistral, xAI, …), big-prize competitions (DARPA AIxCC, ARC Prize, AIMO), Indian
college, corporate and government hackathons, and VC/community events. Many of these events have no
platform gallery: their winners were announced only in blog posts or on X.

- Module: `sources/metagame.py` (`python -m sources.metagame [--limit N]`)
- Output: `data/raw/metagame.jsonl`: **301 records** from **122 hackathons**. 300 have a description.
- Upstream: <https://github.com/shoryabansalgithub/hack-ideas->, file `data/events.json`
  (176 events, 412 winners; last commit 2026-08-12).

## License and attribution

The upstream repository is **MIT-licensed**: "MIT License, Copyright (c) 2026 Metagame contributors"
(<https://raw.githubusercontent.com/shoryabansalgithub/hack-ideas-/main/LICENSE>). Redistribution is
allowed if the copyright and permission notice are kept, so any published copy of these records must
credit **Metagame contributors** and link the repository and its MIT license.

## Endpoint

One request: `GET https://raw.githubusercontent.com/shoryabansalgithub/hack-ideas-/main/data/events.json`
(cached for 1 day).

Each event has `id`, `name`, `organizer`, `category`, `region`,
`date{start,end,approx}`, `links[]` and `winners[]`. Each winner has `rank`, `team`, `members[]`,
`project`, `idea`, `sources[]` and `verified` (`official` 399, `self-reported` 10, `unverified` 3).

## How winners are identified

Every `winners[]` item is a winner. The dataset contains only winners, by design. `prizes` is the
`rank`: integers become `1st place` / `2nd place` / `3rd place`, and strings are kept as written
(`Winner`, `honorable-mention`, `Global Winner`, `Finalist`, `Runner-up ($100K)`, …).

**Devpost overlap is dropped**, because the Devpost crawl covers those projects:

- 26 events have a `links` entry on devpost.com (a `<sub>.devpost.com` hackathon site, its `/updates`
  winner post, or Devpost's own recap page). Their 90 winners are dropped. 50 of those 90 winners
  also cite a `devpost.com` URL in their own `sources`.
- No winner outside those events cites devpost.com, so none is dropped for that reason.
- That leaves 412 − 90 = 322 winners. 21 of them have `project: null` and are skipped, giving
  **301 records**. These 21 are winners named only by team, person or institute, whose `idea` says no
  build was published. Examples: DRDO Dare to Dream startups, Inter-IIT overall champions
  ("IIT Kharagpur"), and TCS CodeVita individual coders. Several are individual people's names, which
  the schema forbids storing anyway.
- Of the 150 non-Devpost events, 21 have an empty `winners[]` and 7 have only `project: null` winners,
  so 122 events produce records.

## Fields

- `id`: `metagame:<event id>/<slug of project>`. The event id disambiguates projects that share a
  generic name across events. A repeated title within one event gets `-2`, `-3`, ….
- `hackathon`: `id = metagame:<event id>`, `name`, and `organizer`. `url` is the event's first `links`
  entry. `start`/`end` are kept only when the upstream date is a full `YYYY-MM-DD`. Month-only dates
  (`2024-10`) and approximate dates are stored as null: 186 records have no date.
- `url`: the winner's first `sources` URL, falling back to the event link, then to the upstream file.
- `links`: the winner's `sources` URLs.
- `description`: the curator's `idea` text. **This is a third-party paraphrase, not the team's own
  write-up**, which the ranker should keep in mind.
  - Sentences that only say the build was never published ("…the specific build was never described
    publicly") are removed. One record (Proxis AI) has nothing left, so its description is null.
  - Participants' names from `members[]` are replaced with "the team". A scan for member full names in
    the output finds none. Public figures named as judges, such as "awarded by Andrej Karpathy", are not
    participants and are kept.
- `tagline`, `tech`: not available, so empty.

## Known gaps

- Small, editorial and skewed toward AI-lab and Indian events. Selection reflects the curator's choices,
  not a complete census.
- Descriptions are short (one to four sentences).
- Projects can also appear in other sources (Cerebral Valley, ETHGlobal, DoraHacks, lablab, Colosseum)
  under different ids. Only Devpost overlap is removed here.

## Spot checks (2026-12-15)

| record | check |
|---|---|
| `metagame:solana-breakout/trepa` (`Winner`) | Matches the live `events.json`. The cited Colosseum winners post (<https://blog.colosseum.com/announcing-the-winners-of-the-solana-breakout-hackathon/>) names Trepa. |
| `metagame:arc-prize-2025/nvarc-25k` (`1st place`) | Matches `events.json` rank 1. The cited ARC Prize results post names NVARC. |
| `metagame:darpa-aixcc/roboduck` (`3rd place`) | Matches `events.json` rank 3. The cited AIxCC announcement page names the team (Theori) rather than the system name "RoboDuck". |
