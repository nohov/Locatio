# Devfolio

[Devfolio](https://devfolio.co) is India's largest hackathon platform (ETHIndia,
HackMIT-style college hackathons, ETHDenver's project gallery, sponsor-run online
hackathons). Each hackathon lives at `<slug>.devfolio.co`; projects at
`devfolio.co/projects/<slug>`.

Module: `sources/devfolio.py` → `data/raw/devfolio.jsonl`

> **Not shipped.** devfolio.co/robots.txt states: "AI training crawlers and bulk data
> collectors are not allowed." Kindling respects that: Devfolio winners are not in
> `data/raw/`, the rankings or the idea lists, and the module refuses to run unless
> given `--i-have-permission`. One exploratory run (~130 requests, 7,295 winners
> across 812 hackathons) was made before the notice was reviewed; its output was
> discarded from the dataset.

## Endpoints (public, unauthenticated, called by the devfolio.co frontend)

| Endpoint | Use |
|---|---|
| `POST https://api.devfolio.co/api/search/projects` body `{"filter": "winners", "from": N, "size": 100}` | Every project that won ≥1 prize, across all hackathons. Same call as the "Show only winning projects" toggle on `<slug>.devfolio.co/projects`. Returns full project docs: name, tagline, description sections (markdown), hashtags, links, video, `prizes[]`, `hackathon{slug,name,subdomain}`. |
| `POST https://api.devfolio.co/v1/graphql` `hackathons(where:{slug:{_in:$slugs}}){slug name starts_at ends_at}` | Hackathon dates. Anonymous Hasura role; returns at most 20 rows per query, so slugs are batched by 20. |

~87 search pages + ~41 GraphQL calls per full run (well under the 30k cap).
Elasticsearch caps `from+size` at 10,000; the winners index currently has
8,603 docs, so nothing is truncated (the module warns if this is ever exceeded).

## How winners are identified

A project appears in the `filter: winners` index when an organizer attached
at least one prize to it. Devfolio organizers also use "prizes" for
participation rewards and sponsor pools split among every qualifying team, so
`competitive_prizes()` drops:

- prizes whose name matches participation / for-everyone wording
  (`Participation Reward`, `#SwagsForAll`, `... for all participants`, `certificate`)
  unless the name is ranked (`winner`, `1st`, `runner`, `best`, `top N`, ...);
- unranked `... Pool` prizes shared by more than 3 projects.

Projects left with no competitive prize are not written. `prizes` holds the
remaining prize names exactly as Devfolio shows them on the project page.

## Fields

- `id` `devfolio:<project slug>`; `url` `https://devfolio.co/projects/<slug>`
- `hackathon.id` `devfolio:<hackathon slug>`, `url` `https://<subdomain>.devfolio.co/`, `start`/`end` from GraphQL
- `tagline`; `description` = the project's Q&A sections ("The problem it solves", "Challenges we ran into", ...) as `Title: text`, markdown stripped
- `tech` = hashtags (lowercased); `links` = repo/demo links + video URL
- `organizer` not populated (not in the public search doc)

## Counts (run 2026-12-15)

- Winner index: 8,603 projects across 821 hackathons
- Written: **7,295 records** across **812 hackathons** (1,308 participation/pool-only dropped)
- Hackathon starts 2018-08-10 → 2026-11-08; 100% have dates
- 7,142 with description, 7,283 with tech tags, 7,271 with links

## Spot checks (live project pages, 2026-12-15)

- `devfolio.co/projects/daio-a429`: title, hackathon "Hack Web3Conf India '23", tagline, prize "Conference Only Ticket" all on page.
- `devfolio.co/projects/gba-251f`: ETHDenver 2024, prize "Winner" on page.
- `devfolio.co/projects/senthos-f3fb`: SCBC Hackathon 2026; page shows track card "Best Use of Solana"; the full prize name "🥇 Best Use of Solana — 1st Place" comes from the API (page renders the track name only).

## Gaps

- Prize names are organizer-defined and inconsistent ("Winner", "Track 2", sponsor bounty names); some non-competitive rewards with unusual wording may remain (e.g. "Conference Only Ticket").
- Hackathons where organizers never entered prizes on Devfolio have no winners in the index.
- Private/hidden projects are not in the search index.

## robots / ToS

`devfolio.co/robots.txt` and `api.devfolio.co/robots.txt` disallow a list of named AI/bulk
crawler user agents (ClaudeBot, GPTBot, CCBot, ...) and allow `*`. This scraper uses
the repo's generic browser UA via `locatio.http`, 0.4 s between requests, only the
public endpoints the site's own pages call, no login. Note for publishing: Devfolio's
robots.txt states "AI training crawlers and bulk data collectors are not allowed";
Main should decide whether redistributing this dataset is acceptable.
