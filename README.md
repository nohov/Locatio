# Locatio: hackathon project ideas that won and stand apart

Locatio collects **winning hackathon projects from public sources**: Devpost plus 20 other platforms, contests and archives. It then ranks every winner by **how unlike it is to the winners of _other_ hackathons**. The result is an idea bank of projects that have already convinced judges and don't repeat what everyone else builds.

- **[IDEAS.md](IDEAS.md)**: 150 of the most novel winners, recast as project ideas and grouped by theme.
- **[RANKINGS.md](RANKINGS.md)**: the top 300 by novelty, each with the closest winner from another hackathon.
- **`data/ideas.csv`**: the full curated, de-duplicated list behind those two pages.
- **`data/rankings.csv.gz`**: every ranked project, with novelty score, nearest neighbour, topic cluster and flags.
- **`data/raw/*.jsonl[.gz]`**: the winner records themselves, one schema across all sources.

**Snapshot (2026-12-15):**
- **105,362** winning entries: 103,902 distinct projects from **16,459 hackathons** across **22 sources**.
- **93,463** projects have enough text to rank.
- 3,369 of the top-ranked were LLM-curated. 2,594 are clear tech ideas, and **2,211 distinct ideas** remain after folding near-duplicates and capping each hackathon at 3.

## How novelty is scored

1. Each project's text (title, tagline and the writeup with template headings stripped) is embedded with `BAAI/bge-small-en-v1.5` (via fastembed).
2. For every project, we find its 10 nearest winners among projects from **other hackathons**. Its own hackathon(s), itself and near-identical resubmissions (cosine ≥ 0.97) are excluded.
3. `novelty = 1 − mean cosine similarity` to those 10.
4. Short writeups look spuriously novel. We therefore remove the length trend: `novelty_adj = novelty − median novelty of projects with similar writeup length`. Projects with fewer than 40 words aren't ranked.
5. The headline lists add three filters:
   - An LLM classification of the top 3,000 candidates keeps only clear software, hardware, data-science or game projects. Films, marketing plans, bug reports and celebrity-persona bots are dropped. The labels are committed in `data/curation.jsonl`.
   - Near-duplicates (cosine ≥ 0.80) are folded together.
   - No hackathon contributes more than 3 entries.

Full details, formulas and limitations: [docs/METHOD.md](docs/METHOD.md).

## Data sources

Every source has its own page under [`docs/sources/`](docs/sources/) covering endpoints, how winners are identified, field coverage, gaps and robots/licence notes. The full survey of candidate sources, including ones we skipped and why, is in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

| Source | What it is | Winning entries | Hackathons | How winners are identified |
|---|---|---:|---:|---|
| [Devpost](docs/sources/devpost.md) | Largest hackathon platform: MLH, university and corporate events | 78,254 | 9,385 | Gallery winners JSON-LD with prize names, plus project pages. The [CC BY dump](docs/sources/devpost_hf.md) supplies text for 47k projects |
| [NASA Space Apps](docs/sources/spaceapps.md) | Global Space Apps Challenge, one hackathon per local event, 2013–2026 | 8,929 | 3,519 | Global/local award and nominee badges (GraphQL API plus yearly archives) |
| [ETHGlobal](docs/sources/ethglobal.md) | Ethereum hackathons, 2021–2026 | 5,435 | 64 | Finalist badges and placed sponsor prizes; pool-only prizes excluded |
| [DoraHacks](docs/sources/dorahacks.md) | Web3/AI BUIDL hackathons | 2,530 | 236 | Announced award lists and bounty winners (public hub API) |
| [Congressional App Challenge](docs/sources/congressional.md) | US House district student app contest | 2,312 | 2,305 | District winner posts (WordPress API), student names removed |
| [AKINDO](docs/sources/akindo.md) | Japan/APAC hackathons and wave-hacks | 1,537 | 64 | Prize rows and funded wave grants |
| [Hackaday](docs/sources/hackaday.md) | Hackaday Prize and hardware contests | 1,132 | 55 | Winner and finalist announcements |
| [TAIKAI](docs/sources/taikai.md) | European hackathon platform | 859 | 182 | Top 3 of judged tracks |
| [Colosseum / Solana](docs/sources/colosseum.md) | Solana global hackathons, 2020–2026 | 716 | 12 | Hall-of-fame API plus solana.com winner posts |
| [DEV](docs/sources/devto.md) | dev.to community challenges | 617 | 92 | Winner announcement posts |
| [HackerEarth](docs/sources/hackerearth.md) | Indian and global corporate hackathons | 501 | 80 | Public Winners widget |
| [Cerebral Valley](docs/sources/cerebralvalley.md) | SF AI hackathons | 417 | 71 | Gallery `Awards:` lines |
| [lablab.ai](docs/sources/lablab.md) | Online AI hackathons, via the Wayback Machine | 411 | 109 | Placings on archived event pages |
| [Imagine Cup](docs/sources/imaginecup.md) | Microsoft student tech competition | 336 | 13 | World, regional and national finals awards |
| [Metagame](docs/sources/metagame.md) | Curated non-Devpost winners list (MIT) | 301 | 122 | `winners[]` entries |
| [Hashnode](docs/sources/hashnode.md) | Blog-platform hackathons | 269 | 24 | Townhall winner posts |
| [AI Tinkerers](docs/sources/aitinkerers.md) | Global AI meetup hackathons | 218 | 50 | Results pages: places and finalists |
| [Junction](docs/sources/junction.md) | Junction (Helsinki), via the Wayback Machine | 182 | 5 | Official winner and finalist lists |
| [HackQuest](docs/sources/hackquest.md) | Web3 hackathon platform | 165 | 20 | Prize-track winner ids |
| [Ludum Dare](docs/sources/ludumdare.md) | Game jam, LD38–LD60 | 134 | 44 | Top 3 Overall in Compo and Jam |
| [Hugging Face](docs/sources/hfspaces.md) | Gradio/HF hackathons | 91 | 6 | Spaces named in official winner announcements |
| [MS AI Agents](docs/sources/msagents.md) | Microsoft AI Agents Hackathon 2025 | 16 | 1 | Winners page plus GitHub submission issues |

**Not included, on purpose:**
- **Devfolio**: its robots.txt asks bulk data collectors not to crawl.
- **Technovation Girls**: its robots.txt blocks AI bots, and the participants are minors.
- **Hackster.io**: winners are only reachable through a robots-disallowed API.
- **Unstop, Kaggle write-ups, hack2skill**: none of them expose winner projects publicly.

## Record schema

One JSON object per line. One record is one winning project at one hackathon (`locatio/schema.py`):

```json
{"id": "devpost:<slug>", "source": "devpost", "url": "...", "title": "...",
 "hackathon": {"id": "devpost:<subdomain>", "name": "...", "url": "...", "start": "YYYY-MM-DD", "end": "YYYY-MM-DD", "organizer": "..."},
 "tagline": "...", "description": "plain text writeup", "tech": ["python", "..."], "links": ["https://github.com/..."],
 "prizes": ["Grand Prize", "..."], "winner": true, "fetched_at": "..."}
```

"Winner" means a project that won a prize, placed, or was named a finalist or nominee, as each source defines it. Participant names are not stored.

## Reproduce

```bash
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt   # bin/python on macOS/Linux
python -m sources.devpost --workers 4          # stages: hackathons → galleries → projects → write (resumable)
python -m sources.devpost_hf --stage write     # CC BY dump, only for hackathons the crawl did not cover
python -m sources.<name>                       # any other module in sources/
python -m locatio.rank                         # embeddings + novelty → data/rankings.csv.gz
python -m locatio.report --candidates 3000     # candidates for LLM curation
python -m locatio.report                       # RANKINGS.md, IDEAS.md, data/ideas.csv
python -m unittest tests.test_rank
```

All network access goes through `locatio/http.py`. It caches pages on disk, rate-limits each host and backs off on 429/5xx. Each source's robots.txt was checked by hand; the result is in its `docs/sources/` page.

## Licences and attribution

- **Code**: MIT (see `LICENSE`).
- **Project text**: belongs to the original authors and platforms. It is redistributed here for research and idea discovery, with links back to each original page. Some sources (TAIKAI, Hashnode, lablab/Starfield) publish `ai-train=no` content signals, so **don't use this data to train models**.
- **Devpost backfill**: [`xenosaac/alphahack-devpost`](https://huggingface.co/datasets/xenosaac/alphahack-devpost), CC BY 4.0. It is used only for hackathons the live crawl didn't cover and as a text source for projects whose pages weren't re-fetched.
- **Metagame `events.json`**: [`shoryabansalgithub/hack-ideas-`](https://github.com/shoryabansalgithub/hack-ideas-), MIT, © 2026 Metagame contributors.
- **hackwinnerdb**: [`notsointresting/hackwinnerdb`](https://github.com/notsointresting/hackwinnerdb), CC BY 4.0. The importer is in place, but every current entry comes from Devpost, so it contributes nothing yet.

If you are a platform owner and want your data removed, open an issue.
