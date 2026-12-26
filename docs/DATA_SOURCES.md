# Hackathon winner data sources — survey

> The code described here is no longer in this repo; see [an earlier version](https://github.com/nohov/kindling/tree/a963ce7).

> **Implementation status (2026-12-15).** Built from this survey:
> - **P1 sources:** Space Apps, Congressional App Challenge, AI Tinkerers, Cerebral Valley, DEV, AKINDO, Metagame and the Devpost HF dump.
> - **P2 sources:** HackQuest, Hashnode, Microsoft AI Agents, Imagine Cup, Hackaday and Ludum Dare.
> - **Not scraped:** Technovation (its robots.txt blocks AI bots, and participants are minors).
> - **Imported but empty:** hackwinnerdb (every entry is from Devpost).
> - **Collected and then withdrawn:** Devfolio, which was assigned in §1 (its robots.txt rejects bulk collectors).
>
> Per-source results are in `docs/sources/<name>.md`. The rows below are the survey as written, before implementation.

Survey of every public source of **winning hackathon project** data found beyond the ten sources already assigned to scrapers. All checks were run on **2026-12-15** from this machine with `curl_cffi` (Chrome TLS), unauthenticated, no browser.

## How to read this

**Status markers** (every row has one):

| Marker | Meaning |
|---|---|
| ✅ **V** | Verified: the cited endpoint was fetched live and the stated fields/counts were observed in the response. |
| ◐ **P** | Partially verified: site/endpoint fetched, but the winner path was not confirmed, was flaky, or needs auth. Details in the row. |
| ⚠ **U** | Unverified: not fetched, fetch failed, or the claim comes from a third-party list / prior knowledge. Treat as a lead only. |

**Priority**: **P1** implement now · **P2** later · **P3** skip (reason given).

**Scope of the robots/ToS column**: only `robots.txt` was read. **Terms of Service were not reviewed for any source.** Redistribution rights for project text in a *public* dataset are an open question for every scraped source (see [Open questions](#open-questions)).

`[INFERENCE]` marks a conclusion that was reasoned, not observed.

---

## 1. Being implemented (assigned — not surveyed here)

Owned by other scrapers; listed only so the picture is complete. Not re-verified in this survey except where a cross-check resource was found.

| Source | URL | Status | Cross-check / backfill found in this survey |
|---|---|---|---|
| Devpost | <https://devpost.com/hackathons> | ⚠ U (owned by DevpostScraper) | Large ready-made dumps with prize fields exist — see [§2.6](#26-existing-datasets-download-not-scrape). Hack the North is on Devpost: <https://hackthenorth2025.devpost.com/project-gallery> returned 200 with 188 "winner" matches ✅. |
| ETHGlobal | <https://ethglobal.com/showcase> | ⚠ U (owned by Web3Scraper) | `https://ethglobal.com/robots.txt` → 404 (no robots file) ✅. Existing scrape: <https://github.com/Marcussy34/ethglobal> — README states 18,693 projects / 69 events / 7,995 prize winners; `ethglobal-showcase.csv` 12.6 MB; **no licence** (GitHub API `license: null`) ✅ → use for count cross-checks only. |
| Colosseum / Solana | <https://colosseum.com> | ⚠ U (owned by Web3Scraper) | Sponsor side-tracks live on Superteam Earn ([§2.1](#21-platforms-and-programmes-with-structured-winner-data)). |
| DoraHacks | <https://dorahacks.io/hackathon> | ⚠ U (owned) | — |
| Devfolio | <https://devfolio.co/hackathons> | ⚠ U (owned) | — |
| TAIKAI | <https://taikai.network> | ⚠ U (owned) | `robots.txt`: only `Disallow: /auth` ✅ |
| HackerEarth | <https://www.hackerearth.com/challenges/hackathon/> | ⚠ U (owned) | — |
| lablab.ai | <https://lablab.ai/ai-hackathons> | ⚠ U (owned) | — |
| Junction | <https://www.hackjunction.com> | ⚠ U (owned) | — |
| Hugging Face hackathons | <https://huggingface.co> | ⚠ U (owned) | Gradio winners page exists: <https://gradio.app/hackathon-winners> (200, 26 KB) ✅ |

---

## 2. New sources

### 2.1 Platforms and programmes with structured winner data

| Source | Access (endpoint actually fetched) | Winners machine-identifiable? | Scale | robots | Status | Priority — why |
|---|---|---|---|---|---|---|
| **NASA Space Apps Challenge** | Public GraphQL `POST https://api.spaceappschallenge.org/graphql` (no auth; introspection disabled, query shapes taken from the site's JS bundle). `teams(first, after, filtering:[{field:"nomination", value:<base64 "id:N">, compare:"id"}])`. Site: <https://www.spaceappschallenge.org/2025/awards/> | **Yes.** `nominationBadges` (`Global Nominee`, `Global Finalist`, `Honorable Mention`, `2025 Global Winner`) and `awardBadges` (e.g. `Galactic Impact`). Each *Global Nominee* is a local-event winner. | `teams.totalCount` = 76,774 across 2023–2026. Global Nominees: 587 (2023) + 943 (2024) + 1,294 (2025) + 2,171 (2026) = **4,995**; Global Winners 10/yr; finalists 40–45/yr. Full write-up in `projectDetails{name summary details solution projectLink demoLink}`. | `www` host: `Disallow: /private/`, `/api/`. `api.` host has **no robots.txt** (404). | ✅ V | **P1.** Largest new pool of winners behind a single endpoint, very different idea space (space/earth science). Local events map naturally to separate hackathons. |
| **Congressional App Challenge** (US, high-school) | WordPress REST: `https://www.congressionalappchallenge.us/wp-json/wp/v2/posts?categories=6&per_page=100&page=N` (category 6 = BLOG, 2,580 posts / 26 pages) for the narrative winner posts; `…?categories=<id>` for per-year winner cards. | **Yes, two ways.** (a) Narrative posts titled "*App* wins Rep. *X*'s 2025 Congressional App Challenge in *District*" (title regex). (b) Card categories `CACWinners25` id 514 (362), `CacWinners24` 451 (344), `CACWinners23` 395 (344), `CACWinners22` 337 (283), `CACWinners21` 271 (275), `CACWinners20` 143 (249), `Winners19` 92 (269): posts titled by district code (`HI02-25`) holding the representative, app title and a link to the narrative post (`/25-HI02/`). | **2,080** narrative winner posts matched across all 26 BLOG pages: 2018: 200, 2020: 248, 2021: 275, 2022: 311, 2023: 340, 2024: 352, 2025: 354 (2019: 0 matched — different title pattern). 2,126 cards for 2019–2025. Year index pages `/2015-winners/`…`/2025-winners/` also exist. | Only `/wp-admin/` disallowed. | ✅ V | **P1.** Cheapest large source found (26 requests). Each district-year is its own contest. Caveats: months-long app challenge rather than a weekend hackathon; text is the student's narrative; authors are minors → drop names. |
| **AI Tinkerers hackathons** | Server-rendered HTML: index <https://aitinkerers.org/hackathons?page=N> (pager shows up to page 11; page 1 says "28 hackathons shown"); per event `/hackathons/h_<id>/results`, `/all_entries`, `/entries/ht_<id>` (city subdomains, e.g. <https://nyc.aitinkerers.org/hackathons/h_Y-vxS47Mi6I/results>) | **Yes.** Results page has `Winners` / `1st Place` / `2nd Place` / `3rd Place` / `Finalists` sections; entry page shows "1st Place Winner" plus a full "Project Description". | `[INFERENCE]` ≈300 hackathons (11 pages × ~28), 2025–2027, many cities. Winners per event not counted. | `Allow: /`; `Disallow: /api/` and account paths. A keyed "Agent API" exists (<https://aitinkerers.org/.well-known/api-catalog>) — **do not use**, needs keys. | ✅ V | **P1.** Hundreds of distinct small AI hackathons — exactly the "many different hackathons" shape novelty ranking needs. HTML parsing only. |
| **Cerebral Valley** (AI-lab launch hackathons: Anthropic, OpenAI, Google DeepMind, Meta, Mistral…) | Markdown alternates of gallery pages: `https://cerebralvalley.ai/e/<slug>/hackathon/gallery.md?offset=N` (60 per page) and `…/gallery/<n>.md` for the full write-up. Gallery URLs enumerated from <https://cerebralvalley.ai/sitemap.xml>. | **Yes.** Header line `**Projects:** 227 (8 placed)`; each placed project has `- **Awards:** 1st Place` / `Finalist`; placed projects are listed first. | **79** hackathon galleries in the sitemap. Sample of 12 galleries: 6,433 projects, 78 placed → `[INFERENCE]` ≈500 placed projects overall. | `Allow: /`; `Disallow: /api/`, `/*.json$`, `/auth/`, some query params. `.md` is not disallowed and `sitemap-md.xml` + `llms.txt` advertise it. | ✅ V | **P1.** This is where the "Microsoft/OpenAI/Anthropic/Meta/Google hackathon winners" actually live in structured form. Small but high-signal. |
| **DEV Community challenges** (dev.to) | Public Forem API, no key: `https://dev.to/api/articles?username=devteam&per_page=100&page=N` → winner posts; `https://dev.to/api/articles/<id>` → `body_markdown`; `https://dev.to/api/articles/<user>/<slug>` → a winner's own article (200, 12 KB `body_markdown` for the sampled winner). | **Yes, via announcement posts.** Winner posts are titled "Congrats to the … Winners!"; body has `##` prize headings followed by `{% embed https://dev.to/<user>/<slug> %}` per winner. | `devteam` has 2,898 posts back to 2018-04; **142** winner-titled posts (oldest 2018-06). One sampled post had 6 embeds → `[INFERENCE]` ≈800 winners. | Only action/search/admin paths disallowed. | ✅ V | **P1.** Covers dozens of sponsor challenges (Twilio, Redis, AssemblyAI, Neon, Kaggle, Sentry, GitHub…) that have no other structured home. |
| **AKINDO** (WaveHack / web3 buildathons, Japan/Asia) | Public JSON API: `https://api.akindo.io/public/hackathons?page=N`, `/public/hackathons/<id>`, `/public/hackathons/<id>/prizes`, `/public/hackathons/<id>/submissions`; `/public/wave-hacks?page=N`, `/public/wave-hacks/<id>/waves`, `/public/wave-hacks/<id>/waves/<waveId>/submissions`; `/public/products?page=N` | **Yes.** `/prizes` returns `[{amount, label, product:{id}}]` (a filled `product` = winner); `/submissions` returns each product with `name`, `tagline`, markdown `description`. Wave submissions carry grant distribution (`grantDistributionMode: "point"`). | 96 hackathons, 74 wave-hacks, 4,991 products. | `app.akindo.io/robots.txt` and `api.akindo.io/robots.txt` both 404 (none). | ✅ V | **P1.** Clean REST, winners joined by product id. Note: list contains test rows (e.g. title `probe-hack2-i3292`, community URL `example.com`) — filter; some text is Japanese. |
| **HackQuest** (web3; absorbed BuidlBox — <https://app.buidlbox.io/> title reads "BuidlBox - Now part of HackQuest") | GraphQL `POST https://api.hackquest.io/graphql`. `listProjects(page,limit)` → `total` 5,671; `listHackathons` → `total` 115 with `rewards{id name}`. | **Flaky.** Frontend query `HackathonListProjects` selects `winner{place id name}`; it resolved once (limit 2) and then failed on all 8 later attempts with limits 1–100 (503s, one timeout, one non-JSON body), while the same query without `winner` returned 200. `findHackathonWinner` → `"No auth token"`. Hackathon HTML pages do not embed winners. | 115 hackathons / 5,671 projects. | `www`: `Disallow: /api/`, `/auth/`…; `api.` host robots 404. | ◐ P | **P2.** Good data but the only public winner path was unreliable today. Retry with `limit ≤ 2`, low rate; drop if still 503. |
| **ProtoPedia** (Japan, prototypes tied to hackathons/contests) | HTML: <https://protopedia.net/event/c/hackathon> → `/event/<id>` → `/prototype/<id>` | **Yes, as text.** Prototype page carries award lines such as "LINE DC賞 by LINE Developer Community … ヒーローズ・リーグ 2024". | 52 hackathon events on the first listing page; 16 prototypes on the sampled event. | `Disallow:` (empty — everything allowed). | ✅ V | **P2.** Japanese-language; only worth it if the embedding model is multilingual. `[INFERENCE]` an official API exists but needs a token → not allowed (not checked). |
| **Microsoft Imagine Cup** | One HTML page: <https://imaginecup.microsoft.com/winners> (→ `/en-us/finalists/team`, 1.3 MB) | **Yes.** "23 Years of Imagine Cup — Winning Team List", year + team + country + `Winner`/`World Champion` labels. | 2003–2025; one page. | Not fetched. | ✅ V (page) | **P2.** One fetch, but mostly team names with short blurbs → thin descriptions. |
| **Technovation Girls** | HTML: <https://technovationchallenge.org/results/2025-season/> (817 KB), `/results/2026-season-results/` | **Yes, by section** (Grand Prize Winners, Finalists, Regional Honorees, Special Award Winners, Semifinalists) with one-line app descriptions. | 2 season pages found in `page-sitemap.xml`. | `User-agent: * Crawl-delay: 1`; file comments mention blocking AI-training bots. | ✅ V | **P2.** One-liners only; respect crawl-delay. |
| **Hackaday.io contests / Hackaday Prize** (hardware) | HTML: <https://hackaday.io/contests> → `/contest/<id>-<slug>` → `/list/<id>` winner lists | `[INFERENCE]` Yes — 2023 Prize page had 34 winner/finalist matches and a `/list/159729` link; the list page itself was not parsed. | ≥15 contests on the index page. | Only `/project/*/event/*` and follow paths disallowed. | ◐ P | **P2.** Hardware builds; long-form project logs. |
| **Hackster.io contests** (hardware) | <https://www.hackster.io/contests> is SSR but shows only 5 active contests; past contests and submissions load through `/api/graphql`. | Not confirmed (all visible contests are still open; `/contests/<slug>/winners` → 404). | Unknown. | **`Disallow: /api/graphql/*`** — the only route to past contests. | ◐ P | **P3.** Robots blocks the needed endpoint. |
| **Unstop** (India) | `https://unstop.com/api/public/opportunity/search-result?opportunity=hackathons&oppstatus=expired` (`total` 6,944); detail `https://unstop.com/api/public/competition/<id>` | **No project data.** Detail JSON has `result_flag`, `result_info`, leaderboard keys only; `/winners`, `/result` → 404. | 6,944 expired "hackathons" (the sampled one was a coding quiz). | `Allow: /api/public/*`. | ✅ V (listing) | **P3.** Winners are team names, not project write-ups. |
| **Superteam Earn** (Solana) | `https://superteam.fun/api/listings/?context=all&tab=all&category=All&status=completed&sortBy=Date&order=desc` (2,074 rows); `https://superteam.fun/api/listings/submissions/<slug>/` | **Yes**: `isWinner`, `winnerPosition`. But a submission is only a `link` (video/tweet), no description. | 1,863 bounties, 208 projects, **3** hackathon tracks. | `Disallow: /earn/dashboard/`, `/auth/`… | ✅ V | **P3.** Almost all bounties; no text to embed. |
| **Avalanche Builder Hub** | <https://build.avax.network/api/events> → 20 hackathons (public). `/api/projects` → **401** "Authentication required". | No public project/winner endpoint. | 20 events. | `Disallow: /api/trace/`. | ◐ P | **P3.** Projects are behind login. |
| **hack2skill** (India) | <https://hack2skill.com/sitemap.xml> lists 348 `/event/<slug>` pages; event page is a 9 KB SPA shell. | Not in HTML. | 348 events. | `Allow: /`, dashboards disallowed. | ✅ V (shell) | **P3.** Needs a browser; winners not exposed. |
| **AngelHack / StackUp** | <https://hackathon.angelhack.com/web/events> (SPA; `earn.stackup.dev` now redirects to `earn.angelhack.com`) | Not visible ("No hackathons here - yet"). | Unknown. | Not fetched. | ◐ P | **P3.** |
| **dribdat instances** (e.g. Opendata.ch) | <https://hack.opendata.ch/api/events.json> (61 events), `/api/event/<id>/projects.json` | **No winner field** seen (fields include `phase`, `excerpt`, `category_name`). | 61 events on this instance. | Not fetched. | ✅ V | **P3.** `[INFERENCE]` non-competitive hackdays. |
| **bolt.fun** (Bitcoin/Nostr) | Static site; <https://bolt.fun/sitemap-0.xml> lists 5 tournaments, e.g. <https://bolt.fun/tournaments/nostr-hack/> | Page says "Winners announced!"; no structured winner list found in HTML. | 5 tournaments. | `Allow: /`. | ◐ P | **P3.** Tiny. |
| **Kaggle hackathon write-ups** (Gemma 3n Impact Challenge etc.) | <https://www.kaggle.com/competitions/google-gemma-3n-hackathon/writeups> returns a 6 KB JS shell; `https://www.kaggle.com/api/v1/competitions/list` → 401. | Unknown. | Unknown. | `robots.txt` → 404. | ⚠ U | **P2.** `[INFERENCE]` needs Kaggle's internal API or a browser; revisit only if a public JSON route is found. |
| **ChallengeRocket** | <https://challengerocket.com/nvidia/results> (200, winners block in HTML) | Yes on that page. | Single contest checked. | Not fetched. | ✅ V (one page) | **P3.** Platform size unknown, low volume. |
| **Smart India Hackathon** | <https://www.sih.gov.in/> → **403** | — | — | — | ⚠ U | **P3.** Blocked; `[INFERENCE]` winners solve government-assigned problem statements (little idea novelty). A cleaned third-party dump exists: <https://www.kaggle.com/datasets/aryanprajapati33/smart-india-hackathon-2025-team-outcomes> (CC BY 4.0). |
| **Google Solution Challenge** | <https://developers.google.com/community/gdsc-solution-challenge/winners> now redirects to `/community` | — | — | — | ⚠ U | **P3.** Winners page gone. |
| **Gitcoin hackathons** (legacy) | <https://gitcoin.co/hackathon/list> → **404** | — | — | — | ✅ V (dead) | **P3.** Removed; Wayback only. |
| **DeepSurge** (linked to Sui Overflow — from prior knowledge) | <https://www.deepsurge.xyz/> → **503 `DEPLOYMENT_PAUSED`** | — | — | — | ✅ V (dead) | **P3.** Offline. |
| **Hackdash** | <https://hackdash.org/api/v2/projects?limit=2> → timeout after 25 s | — | — | — | ⚠ U | **P3.** Unreachable. |
| **AGI House** | <https://www.agihouse.org/events> returns a 1.7 KB SPA shell | — | — | — | ◐ P | **P3.** No server-rendered data. |
| **Sundai Club** | <https://www.sundai.club/projects> (client-rendered, no project links in HTML) | `[INFERENCE]` not a competition (weekly builds). | — | — | ◐ P | **P3.** No winners. |
| HeroX · Agorize · Zindi · Topcoder · Challenge.gov · Eventornado · Garage48 · HackZurich · raptors.dev | <https://www.herox.com/robots.txt> (`Crawl-delay: 1`) · <https://www.agorize.com/robots.txt> · <https://zindi.africa/robots.txt> (404) · `https://api.topcoder.com/v5/challenges` (404) · <https://www.challenge.gov/robots.txt> (404) · <https://eventornado.com/> · <https://garage48.org/events> · <https://hackzurich.com/> (5 KB landing page) · <https://www.raptors.dev/hackathons> (404) | Not found on the pages fetched. | — | See links. | ⚠ U | **P3.** `[INFERENCE]` either not project-showcase platforms (prize challenges, ML leaderboards, private event tooling) or no winner data on reachable pages. |

### 2.2 AI-lab and big-tech winner announcements

These are mostly **single blog posts per hackathon**. They are machine-readable only with per-site parsing, and in most cases the underlying projects already sit on a platform covered elsewhere.

| Source | URL | Access / winner flag | Scale | Status | Priority — why |
|---|---|---|---|---|---|
| Anthropic "Built with Opus" / Claude Code hackathons | <https://cerebralvalley.ai/e/claude-code-hackathon/hackathon/gallery.md> | Structured on Cerebral Valley (`Awards:` line): 227 projects, 8 placed ✅. Blog recaps at `claude.com/blog/…` not fetched. | 2+ events | ✅ V (via CV) | Covered by **Cerebral Valley (P1)**. |
| OpenAI (GPT-5, Codex hackathons; Build Week) | <https://openai.com/build-week> (200, 410 KB) | CV lists the OpenAI hackathons it produced (<https://cerebralvalley.ai/llms.txt>). Build Week page structure not analysed. | — | ◐ P | Covered by CV; Build Week page **P3**. |
| Google Gemini API Developer Competition (2024) | Live URL <https://ai.google.dev/competition> now redirects to AI Studio. Wayback copy: <https://web.archive.org/web/20251217235404id_/https://ai.google.dev/competition> — title "Google Gemini Winners", `/competition/projects/<slug>` links present. | Winners page only via Wayback. | 1 event, 9 distinct project slugs seen | ◐ P | **P3.** One event, archive-only. |
| Microsoft AI Agents Hackathon 2025 | <https://microsoft.github.io/AI_Agents_Hackathon/winners/>; submissions are GitHub issues in <https://github.com/microsoft/AI_Agents_Hackathon> (`open_issues_count` 561; sampled issue title "Project: AI Research Agent, Python, Semantic Kernel") | Winners page lists category winners with issue links (7 issue URLs matched). | 1 event, 7 category winners + honorable mentions | ✅ V | **P2.** Small; unauthenticated GitHub API is rate-limited. |
| Microsoft Tech Community winner posts (Agents League, SharePoint Hackathon, Power Platform…) | <https://techcommunity.microsoft.com/> (links collected in <https://github.com/dripston/hackathon-winners>) | Free-text blog posts. | 9 links in that list | ⚠ U | **P3.** Heterogeneous prose. |
| Meta Llama Impact hackathons | <https://cerebralvalley.ai/llms.txt> lists "Llama 3 Impact Hackathon"; lablab.ai summaries are assigned | — | — | ◐ P | Covered by CV + lablab.ai. |
| AWS hackathons | — (no AWS-hosted gallery found; see <https://github.com/dripston/hackathon-winners>) | `[INFERENCE]` run on Devpost (not verified here). | — | ⚠ U | Covered by Devpost. |
| NVIDIA developer contests | <https://forums.developer.nvidia.com/> (links in the dripston list) | Forum posts. | 3 links in that list | ⚠ U | **P3.** |
| Supabase Launch Week hackathons | <https://supabase.com/blog/lw15-hackathon-winners> (200; 27 GitHub links) | Winners as prose + repo links. | 6 posts in the dripston list | ✅ V (one post) | **P3.** Little descriptive text. |
| Hashnode hackathons | <https://townhall.hashnode.com/hashnode-ai-for-tomorrow-hackathon-winners-announced> (200). Public GraphQL `gql.hashnode.com` returned **522** today. | Winner posts link to each builder's article. | 14 posts in the dripston list | ◐ P | **P2.** Same shape as DEV challenges but smaller; retry the GraphQL API later. |
| ElevenLabs Worldwide Hackathon | <https://hackathon.elevenlabs.io/> (200, no winners in HTML) | The dripston list points to AI Tinkerers for its entries (`/hackathons/h_X_WXp4d33gk/results`, not fetched). | — | ◐ P | `[INFERENCE]` covered by **AI Tinkerers (P1)**. |
| Product Hunt | <https://www.producthunt.com/robots.txt> | Not a hackathon host; nothing structured found. | — | ⚠ U | **P3.** |

### 2.3 Web3 ecosystem sources

| Ecosystem | URL checked | Finding | Status | Priority |
|---|---|---|---|---|
| Sui (Overflow) | <https://overflow.sui.io/> | Winners are blog posts: `blog.sui.io/2024-sui-overflow-hackathon-winners/`, `…/2025-…` (linked from the page; not fetched). | ✅ V (links) | **P3** — two prose posts. |
| Chainlink | <https://chain.link/hackathon> | Links to `/hackathon/winners` (not fetched). `[INFERENCE]` earlier editions' projects are on Devpost. | ✅ V (page) | **P3** — covered by Devpost if the inference holds. |
| Polkadot | <https://github.com/OneBlockPlus/polkadot-hackathon-2024> | Repos `polkadot-hackathon-2024` / `-2025` / `polkadot-mini-hackathon-2026-03` exist; contents not inspected. | ◐ P | **P3** — `[INFERENCE]` main events run on DoraHacks. |
| Encode Club | <https://archive.encode.club/ai-hackathon> | Archive pages are prose with links to Medium winner summaries. `encode.club/hackathons` → 404. | ◐ P | **P3.** |
| Avalanche | see §2.1 | Projects behind login. | ◐ P | **P3.** |
| Solana side-tracks | see Superteam Earn, §2.1 | Links only. | ✅ V | **P3.** |
| NEAR · Aptos · Base · Stellar · Hedera · TON | not fetched; recap links in <https://github.com/dripston/hackathon-winners> | `[INFERENCE]` these ecosystems run hackathons on DoraHacks / Devfolio / Devpost / AKINDO, already covered. | ⚠ U | **P3** — no separate source identified. |

### 2.4 Indexes (hackathon discovery, no winners)

| Source | URL | What it gives | Status | Priority |
|---|---|---|---|---|
| Hack Club hackathons | <https://hackathons.hackclub.com/api/events/all> | 1 MB JSON of hackathons with `website`, dates. No projects. | ✅ V | **P3** (could seed Devpost subdomain discovery). |
| MLH season schedule | <https://www.mlh.com/seasons/2026/events> | Event list (226 KB HTML). No winners. | ✅ V | **P3** (discovery). |
| Wikipedia | <https://en.wikipedia.org/wiki/Category:Hackathons>, <https://en.wikipedia.org/wiki/Imagine_Cup> | Article lists only. | ✅ V (pages load) | **P3.** |

### 2.5 Adjacent contests (not hackathons — include only if scope widens)

| Source | URL | Access / winner flag | Scale | Status | Priority |
|---|---|---|---|---|---|
| itch.io game jams | <https://itch.io/jams/past>, <https://itch.io/jam/gmtk-2024/results> | HTML; results pages rank every entry ("Ranked 1st with 30 ratings"). | Pager shows **448 pages × 50** past jams. | ✅ V | **P2** — huge, but games, not software ideas. |
| Ludum Dare | <https://api.ldjam.com/vx/node2/walk/1/events/ludum-dare/55>, `…/vx/node/feed/<event>/grade-01-result+reverse+parent/item/game/compo+jam` | Public JSON API with graded result feeds. | Numbered events up to at least 55. | ✅ V | **P2** — same caveat. |
| WWDC Swift Student Challenge | <https://github.com/wwdc> (repos `2014`…`2027`), e.g. <https://raw.githubusercontent.com/wwdc/2025/main/README.md> | README tables with a status column; no project descriptions. | 14 yearly repos | ✅ V | **P3** — no text to embed. |
| iGEM | <https://api.igem.org/v1/teams> (API responds) | Not explored. | — | ◐ P | **P3** — synthetic-biology competition. |

### 2.6 Existing datasets (download, not scrape)

| Dataset | URL | Contents (as stated by the card / observed) | Winner field | Licence | Status | Priority — why |
|---|---|---|---|---|---|---|
| `xenosaac/alphahack-devpost` | <https://huggingface.co/datasets/xenosaac/alphahack-devpost> | 265,088 project rows (101,682 unique ids) across 11,972 Devpost events; `projects/projects_00…09.jsonl` ≈926 MB; project pages crawled March 2026. | `is_winner`, `prizes_won[{prize_name, prize_amount}]`, `event_id`, `full_description`, `tech_tags`. | CC BY 4.0 | ✅ V (card + file listing; rows not downloaded) | **P1 as backfill/cross-check for DevpostScraper**, not a separate source (same projects → same ids). |
| `alvanlii/devpost-hackathon-projects` | <https://huggingface.co/datasets/alvanlii/devpost-hackathon-projects> | 261,940 rows, 6,700+ hackathons, updated Jan 2025. First rows observed. | `prize` list (e.g. `['1st Place']`), `hackathon_id`, `full_desc`, `tags`. | **None stated** | ✅ V | **P2** — older and unlicensed; use only to check coverage. |
| `twangodev/devpost-hacks` | <https://huggingface.co/datasets/twangodev/devpost-hacks> | 2,222 projects / 363 winners from 9 university hackathons, plus GitHub READMEs. | `is_winner`, `results`. | "other — research use only" | ✅ V | **P3** — subset of Devpost, restrictive licence. |
| Kaggle Devpost dumps | <https://www.kaggle.com/datasets/aahuang/devpost-project-data> (CC0, 140k projects, 2020) · <https://www.kaggle.com/datasets/aceeedev/430000-software-and-hackathon-projects> (MIT, Dec 2024) · <https://www.kaggle.com/datasets/itzgauurab/top-50-hackathons-with-projects> (MIT, `is_winner`) · <https://www.kaggle.com/datasets/aceeedev/hackathons> (MIT, 10k hackathon index) | Metadata via `https://www.kaggle.com/api/v1/datasets/list?search=devpost` (works unauthenticated). Unauthenticated download verified for `aceeedev/hackathons` (`/api/v1/datasets/download/<ref>` → 446 KB zip, `hackathons_dataset.csv`). | Only `itzgauurab/…` documents `is_winner`; others not inspected. | See each | ✅ V (listing + one download) | **P3** — superseded by the HF dump; the hackathon index CSV can seed Devpost discovery. |
| `notsointresting/hackwinnerdb` | <https://github.com/notsointresting/hackwinnerdb> | `data/hackathons` 658 YAML, `data/projects` 3,936, `data/entries` 4,174. Sampled hackathon file is a Devpost auto-import (`…/project-gallery?filter=winner`). | Winners only, by design. | Data CC BY 4.0, code MIT | ✅ V | **P2** — `[INFERENCE]` largely duplicates Devpost; check non-Devpost `platform` values before importing. |
| Metagame (`shoryabansalgithub/hack-ideas-`) | <https://github.com/shoryabansalgithub/hack-ideas-> → `data/events.json` (299 KB) | 176 events (observed); README says 412 winners. Each winner has `rank`, `team`, `project`, `idea` text; events carry source `links`. First record is the OpenAI x YC o1 Hackathon, sourced from an X post — an event with no platform gallery. | Winners only. | MIT | ✅ V | **P1 (cheap).** One file; hand-curated winners, including announcement-only events no scraper will reach. Summaries are third-party paraphrases — label the source accordingly. |
| `dripston/hackathon-winners` | <https://github.com/dripston/hackathon-winners> | README with 211 links to winners pages across AI / web3 / student / corporate events. | Link directory, no project data. | CC0 (per README badge; GitHub API shows no licence file) | ✅ V | **P2** — best lead list for further sources; several leads above came from it. |
| `unicorn-mafia/awesome-hackathon-winners` · `Olanetsoft/awesome-hackathon-projects` | <https://github.com/unicorn-mafia/awesome-hackathon-winners> (MIT, 77 links) · <https://github.com/Olanetsoft/awesome-hackathon-projects> (MIT, 1,914★, 203 links) | Link lists; the second is not winner-specific. | No. | MIT | ✅ V | **P3.** |
| Zenodo: HackRep · TrackHack | <https://doi.org/10.5281/zenodo.17572684> (100,356 hackathon GitHub repos, 2.46 GB parquet) · <https://doi.org/10.5281/zenodo.6591666> (725 MB CSV of blob hashes) | Code-reuse research datasets. | `[INFERENCE]` none — abstracts describe repositories/blobs, not outcomes. | CC BY 4.0 | ✅ V (metadata) | **P3.** |
| LeRobot Worldwide Hackathon submissions | <https://huggingface.co/datasets/LeRobot-worldwide-hackathon/submissions> | Video files only. | No. | CC BY-SA 4.0 | ✅ V | **P3** (HF hackathons are assigned anyway). |

---

## 3. Ranked P1 shortlist

Ranked by (distinct winning ideas × distinctness of hackathons) ÷ implementation effort.

### 1. NASA Space Apps Challenge — `sources/spaceapps.py`

- **Endpoint**: `POST https://api.spaceappschallenge.org/graphql`, JSON body `{query, variables}`; worked with no auth and no extra headers.
- **Query** (verified):
  ```graphql
  query Teams($first: Int!, $after: String, $filtering: [Filter!]) {
    teams(first: $first, after: $after, filtering: $filtering) {
      totalCount
      pageInfo { hasNextPage endCursor }
      edges { node {
        id title event meta { htmlUrl }
        nominationBadges awardBadges
        challengeDetails { title }
        locationDetails { displayName country }
        projectDetails { name summary details solution projectLink demoLink }
      } }
    }
  }
  ```
- **Winner flag**: filter `{"field":"nomination","value":"<base64('id:N')>","compare":"id"}`. Observed nomination ids:

  | id | year | teams | badge common to the sampled teams |
  |---|---|---|---|
  | 2 | 2023 | 587 | Global Nominee |
  | 4 / 3 / 5 | 2023 | 40 / 62 / 10 | Global Finalist / Global Finalist Honorable Mention / Global Winner |
  | 39 | 2024 | 943 | 2024 Global Nominee |
  | 72 / 73 / 74 | 2024 | 40 / 19 / 10 | 2024 Global Finalist / 2024 Honorable Mention / 2024 Global Winner |
  | 76 | 2024 | 237 | 2024 People's Choice |
  | 78 | 2025 | 1,294 | Global Nominee |
  | 79 / 80 / 81 | 2025 | 45 / 23 / 10 | Global Finalist / Honorable Mention / 2025 Global Winner |
  | 83 | 2026 | 2,171 | Global Nominee (finalists not yet announced) |
  | 1, 38, 77, 82 | 2023–2026 | 393 / 684 / 1,112 / 2,363 | none — meaning unknown |

  Only ids 1–110 were probed, three teams sampled per id. Finalists, honorable mentions and winners also carried the nominee badge, so `[INFERENCE]` fetching the nominee ids (2, 39, 78, 83) and reading `nominationBadges`/`awardBadges` covers those tiers; People's Choice (76) must be fetched separately.
- **Mapping**: `prizes` = badges; `[INFERENCE]` model each local event as its own hackathon (`spaceapps:<year>-<location>`), because a Global Nominee is by definition a local winner — otherwise ~5,000 winners collapse into four hackathons and the cross-hackathon novelty metric degenerates.
- **Caveats**: the `www` robots file disallows `/api/`, but the API is a different host with no robots file — flagged in [Open questions](#open-questions). `compare: "eq"` on `nomination` returns an `INTERNAL_SERVER_ERROR` GraphQL error; use `id`. Team titles in several languages were seen. 2019–2022 archive hosts (`https://2022.spaceappschallenge.org/` etc.) respond but their structure was not explored.

### 2. Congressional App Challenge — `sources/cac.py`

- **Endpoint**: `GET https://www.congressionalappchallenge.us/wp-json/wp/v2/posts?categories=6&per_page=100&page=N&_fields=id,slug,date,link,title,content` for N = 1…`X-WP-TotalPages` (26 today).
- **Winner flag**: title matches `wins? .*(20\d\d) Congressional App Challenge` (2,080 posts matched; per-year counts in §2.1). Optional cross-check and 2019 coverage: the card categories (ids 514, 451, 395, 337, 271, 143, 92), whose posts link to the narrative post.
- **Mapping**: title → app name (text before " wins "); district + year → hackathon; `content.rendered` → description; YouTube embed → `links`.
- **Caveats**: winners are minors — do not store student names. 2019 narrative posts did not match the regex (their title pattern was not examined); 2015–2017 exist only as year pages.

### 3. AI Tinkerers — `sources/aitinkerers.py`

- **Endpoints**: `GET https://aitinkerers.org/hackathons?page=1..N` → hackathon ids `h_…`; `GET https://aitinkerers.org/hackathons/<h_id>/results` (redirected to the city subdomain in the sampled case) → placed entries; `GET …/hackathons/<h_id>/entries/<ht_id>` → description.
- **Winner flag**: section headings on the results page (`Winners` → `1st Place`/`2nd Place`/`3rd Place`; `Finalists`), repeated on the entry page ("1st Place Winner").
- **Caveats**: HTML only; hosts vary per city, so set the politeness interval per subdomain. `[INFERENCE]` not every hackathon has announced results.

### 4. Cerebral Valley — `sources/cerebralvalley.py`

- **Endpoints**: `GET https://cerebralvalley.ai/sitemap.xml` → URLs ending `/hackathon/gallery`; `GET <gallery>.md?offset=0,60,…`; `GET <gallery>/<n>.md` for the full description.
- **Winner flag**: `- **Awards:** …` line under a project heading. Placed projects came first in the one gallery read in full, so `[INFERENCE]` paging can stop at the first page with no `Awards:` line.
- **Caveats**: do not touch `/api/` or `*.json` (robots). The gallery heading is sometimes the builder's name, not the project name (e.g. "### 1. Mike" for the project CrossBeam) — derive titles from the description/GitHub link where needed. Dates in the markdown omit the year; get it elsewhere (event page not checked for this).

### 5. DEV Community challenges — `sources/devto.py`

- **Endpoints**: `GET https://dev.to/api/articles?username=devteam&per_page=100&page=N` (29 pages); filter titles matching `winner`; `GET https://dev.to/api/articles/<id>` → `body_markdown`; for each `{% embed https://dev.to/<user>/<slug> %}` call `GET https://dev.to/api/articles/<user>/<slug>` (verified on one winner).
- **Winner flag**: being embedded in a winner post; the nearest preceding `##` heading is the prize category.
- **Caveats**: "Join the … Challenge" posts also contain "Winners" in the title — exclude titles starting with "Join". Some challenges are writing contests (e.g. "MLH x DEV Writing Challenge"), not builds — filter or tag.

### 6. AKINDO — `sources/akindo.py`

- **Endpoints**: listed in §2.1. Flow: page `/public/hackathons` → for each id fetch `/prizes` and `/submissions`; join on `product.id`.
- **Winner flag**: a prize row with a non-null `product`. For wave-hacks, the per-wave submissions endpoint (grant fields not inspected in detail).
- **Caveats**: `/submissions` can be large (1.1 MB for one hackathon); filter obvious test rows; `winnersAnnouncedAt` may be in the future.

### 7. Metagame `events.json` — `sources/metagame.py`

- **Endpoint**: `GET https://raw.githubusercontent.com/shoryabansalgithub/hack-ideas-/main/data/events.json`.
- **Winner flag**: every `winners[]` item (`rank`, `project`, `idea`).
- **Caveats**: `idea` is a curator's paraphrase, not the team's own write-up; dates can be approximate (`"approx": true`); `[INFERENCE]` will overlap with Devpost/ETHGlobal/CV events → dedupe by hackathon name + project title downstream.

### 8. Devpost dump as backfill — for DevpostScraper, not a new module

- **Endpoint**: `https://huggingface.co/datasets/xenosaac/alphahack-devpost/resolve/main/projects/projects_0N.jsonl` (N = 0–9) and `events/events.jsonl`.
- **Winner flag**: `is_winner` / `prizes_won`.
- **Use**: seed list of event ids and winner URLs, and a coverage check against the live scrape. Rows were not downloaded in this survey, so field quality is unconfirmed.

---

## Recommendations for the build stage

1. **Build 2 → 7 → 6 first** (CAC, Metagame, AKINDO): pure JSON, no HTML parsing. CAC and Metagame together are 27 requests for 2,080 + 412 winners; AKINDO adds a few hundred requests. Tradeoff: CAC is not a classic hackathon and may skew the corpus toward student apps; keep `source` distinct so the ranker can down-weight or exclude it.
2. **Then 1 (Space Apps)**, after Main decides the robots question below. It is the biggest single win, but the hackathon-granularity choice changes the novelty maths, so settle that before writing records.
3. **Then 4 and 5** (Cerebral Valley, DEV): moderate parsing, high-quality AI-era winners.
4. **Then 3 (AI Tinkerers)**: most HTML work, many hosts, but the largest number of distinct hackathons.
5. **Hand item 8 to DevpostScraper** rather than building a module.
6. **P2 in order if time remains**: HackQuest (retry gently) → Hashnode → Microsoft AI Agents → Imagine Cup → ProtoPedia (only with a multilingual embedder).

I would pick this order over "largest first" because the first two land ~2,500 winners almost for free and, with AKINDO, exercise the schema on three very different shapes before the larger Space Apps import.

## Open questions

- **Space Apps API vs robots**: is calling `api.spaceappschallenge.org` acceptable when `www`'s robots file says `Disallow: /api/`? The awards pages are client-rendered, so no HTML alternative was found. Needs a decision from Main.
- **Finalists**: the contract says winners "or prize-winning / finalist". Space Apps "Global Nominee" and CV/AI Tinkerers "Finalist" are included above on that basis — confirm.
- **Unbadged Space Apps nomination groups** (ids 1, 38, 77, 82): thousands of teams with no common badge. Possibly local awards; not determined.
- **Redistribution**: no ToS was read. Publishing third-party project descriptions in a public dataset may need per-source review; the unlicensed dumps (`alvanlii/…`, `Marcussy34/ethglobal`) should not be redistributed.
- **Language**: Space Apps, AKINDO and ProtoPedia contain non-English text; the installed embedder's language coverage was not checked.
- **Scope**: are game jams (itch.io, Ludum Dare) and hardware contests (Hackaday, Hackster) "hackathon project ideas"? They are parked at P2/P3 pending that call.
- **HackQuest**: was the `winner` resolver failure a temporary fault or a block on unauthenticated use?

## Method and limits

- Probes used `curl_cffi` with Chrome impersonation and TLS verification off (the local CA bundle rejected `spaceappschallenge.org`). Nothing was logged into; no keys were used.
- Counts are what the endpoints returned on 2026-12-15; "≈" figures are extrapolations and are marked `[INFERENCE]`.
- Not checked at all: Chinese-language platforms, Korean platforms, individual university showcase sites outside Devpost, TechCrunch Disrupt archives, YC-run hackathons, BeWarned (named in the brief; no hackathon-winner data source by that name was identified).
- One HackQuest `listProjects` query with `limit: 100` and three with `limit: 30` (all selecting `winner`) were sent as the failures began; whether they contributed is unknown.
