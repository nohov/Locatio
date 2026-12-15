# ETHGlobal (`ethglobal`)

Finalists and sponsor-prize winners from the ETHGlobal showcase (ethglobal.com/showcase), covering ETHGlobal's in-person and online Ethereum hackathons.

- Module: `sources/ethglobal.py` (`python -m sources.ethglobal [--limit N] [--events slug,slug] [--workers 4]`)
- Output: `data/raw/ethglobal.jsonl`: **5,435 records** from 64 hackathons (2021 to 2026). 644 are event finalists. All have a description and 5,425 have links.

## Data route

ethglobal.com is a Next.js App Router site behind Cloudflare. Plain `requests` connections fail, so the scraper uses `impersonate=True` (curl_cffi Chrome TLS). It has no `__NEXT_DATA__`. Each page instead streams its React Server Components payload in `self.__next_f.push([1,"…"])` scripts. The scraper joins those strings, decodes the embedded JSON objects, and resolves `$<hex>` references to `<id>:T<len>,<text>` rows (long text fields).

| Page | What it gives |
|---|---|
| `/showcase` | The list of all 82 events (slug, name, startTime, endTime). |
| `/showcase?events=<slug>&page=N` | 33 project cards per page (uuid, slug, name, tagline, `prizes[]` with the sponsor organization uuid only). These are the same `events`/`page` query params the frontend filter uses. |
| `/events/<slug>/prizes` | The event's prize catalogue (`type`: `finalist`/`tier`/`track`/`pool`, and `sponsorId`), plus sponsors with organization uuids. Used only to skip cards whose badges all belong to sponsors that offered nothing but pool prizes. |
| `/showcase/<slug>-<uuid>` | Full project: `description`, `howItsMade`, `sourceCodeUrl`, `url` (demo), `video.youtubeId`, `prizes[]` (prize name, tier name, type, sponsor, `poolPrize`), and `event`. |

## How winners are identified

- A project is written if it holds **at least one non-pool prize**: a finalist badge (`type: finalist`, for example "🏆 ETHGlobal Bangkok 2024 Finalist"), a placed tier (`1st place`, …) or a track win.
- **Pool prizes** (`poolPrize: true`, for example "Blockscout Explorer Big Pool Prize") are split among every project that qualifies, so pool-only projects are not counted as winners. Pool prizes still appear in `prizes` with a ` [pool prize]` suffix when the project also won something else.
- `prizes` labels look like `"<Sponsor>: <Prize> (<tier>)"`, for example `Flare Network: MAIN TRACK: use protocols on Flare blockchain (2nd place)`, or the finalist badge name.
- The pool-only pre-filter was validated on Bangkok: none of 12 sampled skipped cards turned out to be a winner.

## Fields

- `description`: the project description, then `How it's made: …` (both plain text, whitespace collapsed).
- `tagline`: the project tagline.
- `links`: demo URL, repository, and YouTube video when present.
- `tech`: empty. ETHGlobal projects have no built-with tags; sponsor technologies show up only through the prize names.
- `hackathon`: `ethglobal:<event slug>`, with start/end dates from the event list. `organizer` is "ETHGlobal".

## Counts

- 82 events, 20,165 showcase projects, and 8,126 projects with at least one prize badge.
- 7,834 project pages fetched (292 skipped as pool-only by the prize-catalogue check). That yields 5,435 winners.
- Records by event start year: 2021: 154, 2022: 1,412, 2023: 1,526, 2024: 1,143, 2025: 749, 2026: 451.
- Largest events: bangkok 248, ethonline2022 230, tokyo 205, ethnewyork2022 182, istanbul 178.
- Total crawl: about 8.7k requests.

## Known gaps

- **2018–2019 events** (ethwaterloo, ethsanfrancisco, ethsingapore, ethparis, ethcapetown, ethnewyork2019, ethboston, ethwaterloo2019, ethlondonuk, ethnyc) have no showcase projects.
- **2020 to mid-2021 events** (hackmoney, hackfs, ethonline 2020, marketmake, nfthack, scaling, web3weekend, hackmoney2021: 1,148 projects) are in the showcase but carry no prize or finalist data, so they give no records.
- **2026 events** (ethonline2026, mumbai, agenticmarkets, openagents, tokyo2026, …) show few prize badges, so their results may be only partly published.
- **Pagination**: the paginated event lists repeat some cards across pages (Bangkok: 735 rows, 713 unique). To check for misses, Bangkok was re-listed through every sponsor filter (`&partners=<sponsor>`, 69 sponsors, 634 projects). Every one of those projects was already in the main list, so the duplicates look like duplicate rows rather than skipped projects.

## Robots / ToS / politeness

- `ethglobal.com/robots.txt` returns 404 (no rules). All pages used are public and need no login.
- Cloudflare starts serving 429 challenges (`cf-mitigated: challenge`) above roughly 1 request/s. The scraper therefore:
  - spaces requests 1.2 s apart (at most 0.83 req/s across its 4 threads);
  - when challenged, stops and waits 5 minutes before retrying.

  The challenge is never solved or bypassed. A full cold run takes about 3.5 hours; reruns read from the disk cache.

## Spot checks (live, 2026-12-15, uncached)

| record | stored prizes | live page prizes |
|---|---|---|
| Verifit, ETHOnline 2024 | `Sign Protocol: Sign Everything Pool Prize [pool prize]`, `Sign Protocol: Best ZK Attestation Verifier With Schema Hooks` | identical |
| UpCent, ETHGlobal New York 2025 | `Flare Network: MAIN TRACK: use protocols on Flare blockchain (2nd place)`, `Ledger: WILDCARD AWARD` | identical |
| Snapture, ETHGlobal Singapore | `Sign Protocol: Best Technical Integration of Schema Hooks` | identical |

In all three, the page title and the stored tagline match the live page.
