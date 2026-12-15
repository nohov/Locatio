# TAIKAI

[TAIKAI](https://taikai.network/hackathons) is a Portugal-based hackathon platform
(ETHLisbon, ETHWarsaw, ETHTokyo, CASSINI EU-space hackathons, EUDIS defence,
OutSystems, corporate/university events). Challenge pages:
`taikai.network/<org>/hackathons/<challenge>`; projects:
`.../projects/<project id>/idea`; standings: `.../results`.

Module: `sources/taikai.py` → `data/raw/taikai.jsonl`

## Endpoint

Anonymous GraphQL at `https://api.taikai.network/api/graphql` (the frontend's
Apollo client; introspection disabled, queries copied from the site's JS bundles):

| Query | Use |
|---|---|
| `challenges(where:{publishInfo:{state:{equals:ACTIVE}}}, page, orderBy:{createdAt:asc})` | All 278 published challenges (20/page). Ordering by the unique `createdAt`; the site's own `order` field is non-unique and pages over it repeat/skip rows. |
| `challengeBalanceTables(where:{challenge:{id}}, orderBy:{position:asc})` | Final standings behind the "Results" tab (`CHALLENGE_BACKING_RESULTS`): one row per (voting track, project) with `position` and the jury's token/score `finalBalance`. |
| `project(id)` | name, teaser, HTML description, tags, demo/code/video URLs. |

Full run ≈ 15 + 278 + ~860 ≈ 1.2k requests.

## How winners are identified

TAIKAI has no explicit winner flag or prize→project mapping in its public API. The
results page ranks projects per voting track (sponsor bounties, main/global track).
A project is recorded as a winner when it finished **in the top 3 of a judged
track** (positions 1-3, plus projects tied with 3rd place's balance, since pooled
bounties are split evenly). Excluded: tracks named like screening / pre-selection /
shortlist / intermediate voting, and rows with zero balance. `prizes` =
`"<voting track> #<position>"`.

Consequence: in a track that awarded only 1st place, 2nd/3rd are also recorded
(they are podium finishers, i.e. finalists); in bounty tracks with >3 paid winners,
the 4th+ are missed unless tied.

## Fields

- `id` `taikai:<project id>`; `url` project idea page
- `hackathon.id` `taikai:<org slug>/<challenge slug>`; `start`/`end` = first/last challenge step date; `organizer` = organization name
- `tagline` = teaser; `description` = description HTML → text; `tech` = project tags; `links` = code/demo/video URLs

## Counts (run 2026-12-15)

- 278 challenges, 189 with published standings
- **859 records** across **182 hackathons** (2019-03 → 2026-09)
- 660 with description, 247 with tags, 562 with links

## Spot checks (live, 2026-12-15)

- `multiversx/hackathons/proof-of-hack/projects/clx4le9xg01b2v401t0r2l2ig/idea` "xHousing": title, hackathon, teaser on page; standings: Global Track #2.
- `labitconf/hackathons/hackathon22/projects/cl9zojhks46008101vtf2hqe6g6/idea` "IDeAR": title/hackathon/teaser on page; GT - Global Results #1.
- `ethtokyo/hackathons/hackathon-2025/projects/cmfjfizce0462gq91ojym96ij/idea` "Luft Deck": on page; standings row Bounty - ENS position 1.

## Gaps

- 89 challenges have no standings (judging done off-platform or not published); winners announced only in the prizes/overview HTML text are not parsed.
- Podium heuristic (above) rather than true prize assignments.

## robots / ToS

`taikai.network/robots.txt`: `Disallow: /auth` only; `Content-Signal: search=yes, ai-input=yes, ai-train=no`.
No login; 0.35 s between API requests. Main should note `ai-train=no` before using
this data to train models.
