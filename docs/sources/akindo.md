# AKINDO (`akindo`)

[AKINDO](https://app.akindo.io) is a Japan/Asia web3 builder platform. It hosts classic hackathons, and
**WaveHacks**: grant programmes that run in repeated "waves", where judges score each submission and
the wave's grant pool is split among the products they rate.

- Module: `sources/akindo.py` (`python -m sources.akindo [--limit N]`)
- Output: `data/raw/akindo.jsonl`: **1,537 records** (1,444 distinct products) across **64 hackathons**:
  - 90 prize winners from 13 hackathon events (2022–2023)
  - 1,447 WaveHack grantees from 51 WaveHacks (2024–2026)
- All 1,537 records have a description (median about 2.4k characters) and a tagline. 770 have tech tags or
  categories, and 477 have links.

## Endpoints

These are the public JSON endpoints the app.akindo.io Next.js frontend calls. The base is
`https://api.akindo.io/public`, and no auth is needed.

| Endpoint | Use |
|---|---|
| `GET /hackathons?page=N` | All 96 listed hackathons, 10 per page (`meta.totalPages`). Includes `openedAt`, `expiredAt`, `community`, `rewardDenomination` and the description. |
| `GET /hackathons/<id>/prizes` | Prize rows `[{id, amount, label, product}]`. A non-null `product.id` marks a winner. |
| `GET /hackathons/<id>/submissions` | Every submission, with the full `product`: `name`, `tagline`, markdown `description`, `deliverableUrl`, `liveDemoUrl`, `videoUrl`, `productTags`, `productCategories`. |
| `GET /wave-hacks?page=N` | All 74 WaveHacks (`hackathonCategory`, `grantDenomination`, community). |
| `GET /wave-hacks/<id>/waves` | The waves of a WaveHack (`waveCount`, `grantDistributionMode`, `completedAt`, deadlines). |
| `GET /wave-hacks/<id>/waves/<waveId>/submissions` | `{wave, submissions[]}`. Each submission has `earnedAmount`, judge `votes[]` (`point`, `fixedAmount`, comment) and the `product`. |

The scraper waits 0.5 s between requests (2 req/s). A full run takes about 550 requests, about 5 minutes
uncached. Listings are cached for 1 day, prize and submission lists for 7 days, and completed-wave
submissions indefinitely.

Project URL: `https://app.akindo.io/communities/<communityId>/products/<productId>`. This is the route
the frontend uses (Next.js page `/communities/[communityId]/products/[productId]`). The page is
client-rendered, so its HTML contains no project text. The same data is at
`/public/communities/<communityId>/products/<productId>`.

## How winners are identified

- **Hackathons**: a product is a winner when a `/prizes` row references its id. All 93 referenced ids
  matched a row in that hackathon's `/submissions`. 39 of 96 hackathons have filled prize rows; the
  others have none (the oldest ones, plus 2024–2026 events whose `/prizes` list is empty or unfilled,
  e.g. ETHTokyo 2024 with 10 unfilled rows).
  - Prize label: the row's `label` (`1st Place`, `KEKKAI Prize`). When the label is null (65 of 93 rows),
    the scraper writes `Prize <amount> <denom>`, e.g. `Prize 1,000 USDC`.
  - **Sponsor-track pages are merged.** Several events created one AKINDO "hackathon" per sponsor prize,
    all with the same open and close day: for example the eight "… Buidl idea pitch" pages of the
    ETHGlobal Tokyo Builders Session, the six OASYS / SoftBank / MCH … prizes, and the seven
    WEB3 x Entertainment prize pages. Pages with the same open and close day become one hackathon. Its
    id is the hub page, meaning the member whose description links to the most other members; if no
    member does, the first listed. When all members share one community, the hackathon is named after
    that community. Prizes become `<track page title>: <label>`. The 39 winning pages collapse into
    13 events.
- **WaveHacks**: one hackathon per WaveHack (`hackathon.id = akindo:wave-<waveHackId>`). This follows the
  brief's "one hackathon per wave-hack". A WaveHack's waves share one theme and mostly the same entrants,
  so per-wave hackathons would just repeat the same pool.
  - A product is a grantee (winner) if, in any **completed** wave, `earnedAmount > 0` (point mode, 309 of
    316 waves) or a judge vote has `fixedAmount > 0` (fixed-amount mode, 7 waves).
  - `prizes` lists one entry per granted wave: `Wave <n> grant (<amount> <denom>)`.
  - Grants are proportional to judge points, so a "winner" here can be one of many funded products.
    The median wave funds about half of its submissions. This is looser than a podium.
  - WaveHacks in the **Contents** (8) and **Design** (1) categories are skipped. Their grantees are
    articles, videos, doc translations or minted art, not builds; they made up 377 of the 1,824 grantees
    before filtering. The "Idea Wave" / "IdeaWave" programmes (idea pitches) are kept.
- One record per (product, hackathon). The 78 products that appear under several hackathons or WaveHacks
  get one record each.

## Fields

- `title` / `tagline`: product `name` / `tagline`.
- `description`: the product's markdown `description`, converted to plain text (images and link syntax
  removed, heading/emphasis markers removed, stray HTML tags dropped, whitespace collapsed).
- `tech`: `productTags[].tag.name`, `productTechs[].productTech.name` and
  `productCategories[].productCategory.name`, lowercased. These are empty for most WaveHack submissions.
- `links`: `deliverableUrl` (usually GitHub), `liveDemoUrl`, `videoUrl`.
- `hackathon`: hackathons use `openedAt` and `expiredAt` (submission close) as dates, and the community
  name as `organizer`. WaveHacks use the first completed wave's `startedAt` and the last completed wave's
  `submissionDeadline`.

## Known gaps

- **2024–2026 classic hackathons** (ETHTokyo 2024, Tokyo AI Festival, SuperNova Hacks, XRPL Japan 2025, …)
  have no filled prize rows, so their winners are not machine-readable. The API has no other winner
  endpoint (`/winners`, `/results`, `/awards`, `/prize-winners` all return 404).
- WaveHack grantees are funded entries, not ranked winners (see above).
- 333 records have Japanese text in the first 300 characters of their description. Many are bilingual.
- 2 `probe-hack*` test hackathons (Nov 2026) exist in the listing. They have no filled prizes, so they
  produce nothing.
- Test-like product names were checked: only "ETH bridge to zkSync testnet" matched, and it is a real
  project.

## Robots / ToS

- `app.akindo.io/robots.txt` and `api.akindo.io/robots.txt` both return 404 (no rules).
- Only public, unauthenticated GET endpoints that the site's own frontend calls are used. No personal data
  is stored: no builder names, wallets or emails, and the submission `comment` and judge `votes` text are
  not kept.

## Spot checks (live, uncached, 2026-12-15)

| record | live check |
|---|---|
| EBCW @ Neo APAC Hackathon Seoul GAS Station | `/public/hackathons/vjnkQvZvGU3MwJGv/prizes` has a 1,000 USDC row referencing `gXOjmxBDPhoxd0wP`. Product name and tagline match `/public/communities/d8GQBN96wUVwNG3l/products/gXOjmxBDPhoxd0wP`, whose `hackathonProducts` lists this hackathon. |
| Beacon @ 0G Bridge by AKINDO | Wave 3 submissions show `earnedAmount` 337.5 for this product (stored `Wave 3 grant (338 USDC)`). Name and tagline match the live product endpoint. |
| MicroScribbl @ WaveHack | Wave 3 `earnedAmount` 718.63 (stored `Wave 3 grant (719 USDC)`); name and tagline match. |

A third check, "Kaia portalについて" (`earnedAmount` 61.2 → `Wave 1 grant (61 USDC)`), also matched. Its
WaveHack is a Contents programme, so the category filter later removed it.

The product pages on app.akindo.io load fine (200), but they are client-rendered, so there is no
server-side HTML to compare against.
