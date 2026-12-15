# DoraHacks (`dorahacks`)

Winning BUIDLs (project submissions) from hackathons hosted on dorahacks.io. Most are web3/crypto, with a growing number of AI hackathons.

- Module: `sources/dorahacks.py` (`python -m sources.dorahacks [--limit N] [--workers 4]`)
- Output: `data/raw/dorahacks.jsonl`: **2,530 records** (2,480 distinct BUIDLs, 236 hackathons, 2023 to 2026). 2,526 have a description; 2,316 have tech tags.

## Endpoints

These are the public JSON endpoints the Nuxt frontend calls (base `https://dorahacks.io/api/v1/hub`, found in `/_nuxt/entry.*.js`). They need no auth.

| Endpoint | Use |
|---|---|
| `GET /hackathons?page=N&page_size=100` | All 852 listed hackathons, with `winner_announced`, timeline (unix), owner, ecosystem and tags. |
| `GET /hackathon-winner-assignments?hackathon=<id>` | The announced results: `award_list[].title`, `.prizes[].name` and `.prizes[].buidls` (BUIDL ids). |
| `GET /hackathons/<id>/bounty-winners` | Sponsor bounty results: `results[].name`, `.prizes[].buidls[]`, `is_announced`. |
| `GET /buidls/winning?page=N` | DoraHacks' global feed of winning BUIDLs (2,461). Used as a cross-check; it added no pairs the per-hackathon lists missed. |
| `GET /buidls/<id>` | BUIDL detail: `name`, `vision` (tagline), `description` (markdown), `github_url`, `demo_url`, `demo_video_url`, `links`, `tech_trees`, `infrastructure_tags`, `other_infrastructures`. |
| `/_nuxt/entry.*.js` | Name arrays for tag ids. `tech_trees` index into `["Crypto / Web3","Quantum Computing","Space","AI",...]` and `infrastructure_tags` index into `["Ethereum","BNB Chain","Solana",...]`. Checked against the rendered BUIDL page, which shows the same names. |

Requests are 0.4 s apart (2.5 req/s) with 4 threads, about 3.6k requests in total. Responses are disk-cached, so reruns are cheap.

## How winners are identified

- A BUIDL is a winner if any announced award prize or bounty prize lists its id.
- `prizes` holds `"<award title>: <prize name>"`, or just the award title when the prize name is generic (`Winners`). Bounty prizes are `"Bounty: <bounty name>"`.
- Some organizers publish shortlists as awards (`The Open League Hackathon: 100 Semi-Finalists`, `Qualified for 3rd Round`, `Top 30`). Those are kept, the same way the schema treats finalists.
- One record per (BUIDL, hackathon). A BUIDL that won at two hackathons gives two records.

## Fields

- `description`: the BUIDL's markdown writeup converted to plain text (images, link syntax, heading and emphasis markers removed; whitespace collapsed).
- `tagline`: `vision`.
- `tech`: the tech-tree domain (for example `ai`, `crypto / web3`), the infrastructure tags (for example `ethereum`, `defi`, `large language models`), and free-text `other_infrastructures` with their `category:`/`others:` prefix removed. All lowercased.
- `hackathon`: `start`/`end` from `timeline_start`/`timeline_end`; `organizer` from `owner.name`.

## Counts

- 852 hackathons listed; 246 have `winner_announced`.
- 2,540 winning (BUIDL, hackathon) pairs, giving 2,530 records. The other 10 pairs are BUIDLs that are deleted, private, or return 404 (ids 20442, 26770, 37870).
- Records by hackathon start year: 2023: 5, 2024: 931, 2025: 1,089, 2026: 505.

## Known gaps

- **Older hackathons (2020–2022)**: the winner-assignment system only appears from late 2023. For listed hackathons without `winner_announced`, `/hackathon-winner-assignments` returns an empty award list, so their results are not machine-readable and are not included. Checked on a sample of 60 ended, unflagged hackathons: every one had 0 BUIDLs.
- **Unlisted hackathons**: hackathon ids go up to about 2,500 but the public list has 852. Unlisted or private events are not crawled.
- Some award lists are qualification rounds rather than prizes (see above).

## Robots / ToS

- `dorahacks.io/robots.txt` returns 404 (no rules).
- Only public, unauthenticated GET endpoints that the site's own frontend calls are used. Nothing that needs a login token is touched (`/me`, `/buidls/<id>/invitation`, ...).

## Spot checks (live, 2026-12-15, uncached)

| record | live BUIDL page title | live award list |
|---|---|---|
| XBuddy AI @ YZiLabs: AI x Fintech Virtual Hackathon | "XBuddy AI \| Buidls \| DoraHacks" | `Honorable Mentions / Other Honorable Mentions` |
| On-Chain 2FA @ HackSecret 4 | "On-Chain 2FA \| Buidls \| DoraHacks" | `5,000 SCRT` |
| Colorsnap @ Somnia Mini Games Hackathon | "Colorsnap \| Buidls \| DoraHacks" | `Winners / Second Prize` |

In all three, the start of the stored description appears on the live page.
