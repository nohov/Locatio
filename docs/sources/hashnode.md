# Hashnode hackathons

[Hashnode](https://hashnode.com) ran sponsored online hackathons (Vercel, AWS Amplify, Auth0,
PlanetScale, Hasura, Netlify, thirdweb, Appwrite, MindsDB, 1Password, Outerbase, Grafbase, …,
2020–2026). Participants built a project and published an article about it on their own
Hashnode blog; winners were announced on [Townhall](https://townhall.hashnode.com), Hashnode's
official blog.

Scraper: `sources/hashnode.py` → `data/raw/hashnode.jsonl`.

```
python -m sources.hashnode            # all winners posts
python -m sources.hashnode --limit 3  # first 3 posts only
```

## Endpoints

1. `GET https://townhall.hashnode.com/sitemap.xml` → `?page=1..5` (221 URLs). Posts whose slug
   contains `winners` are kept, minus writeathons, giveaways, Dev Retro, bootcamp, OSS-grant and
   referral posts → 26 posts.
2. `GET <post>.md` — every Hashnode post has a Markdown alternate (the "View as Markdown" link).
   `GET <post>` (HTML) only for `article:published_time`.
3. `GET <winning article>.md` on the winner's blog (`*.hashnode.dev` or a custom domain still on
   Hashnode) → `# title` + body. If that fails, `GET <article>` HTML → `og:title` and `<article>`
   text (or meta description).

Requests: 6 sitemaps + 2 per post + 1–2 per winning article (≈ 330–600); Townhall at 1 req/s,
other hosts ≤ 2 req/s; article fetches retry twice. A full uncached run took ≈ 15 min, mostly
waiting on dead blog domains.

**GraphQL API**: `https://gql.hashnode.com` now 301-redirects to
<https://hashnode.com/announcements/graphql-api>: reads "used to be free. They aren't anymore" and
require a paid (Pro) plan, so the API is not used.

## Winner identification

Winners are the article links (`%[url]` embeds or `[title](url)` links, excluding hashnode.com
profiles, GitHub, YouTube, sponsor sites, images) under the award headings of a winners post.
Sections are skipped (with their sub-sections) when their heading is about prize money ("Prizes"),
how to claim prizes, what's next/upcoming events, participation prizes, participants with a valid
project, swag for the first N submissions, or the event details. `prizes` = the nearest heading
("Grand Winner", "Runners Up", "Best Usage of CLI", "Special Mentions", "10 Special Category
Prizes", …).

Not included: participation prizes (AI for Tomorrow, AWS Amplify 2023) and "Swag for the first 100
submissions" (Breaking Apps) — not judged awards; the Airbyte hackathon (winners are contributors
ranked by number of connector contributions, no projects); "Live streaming with HarperDB Hackathon
Winners" (a live-stream announcement, no winners listed).

## Fields

| Field | Source |
|---|---|
| `id` | `hashnode:<article host><path>` |
| `hackathon.id` / `url` | `hashnode:<winners post slug>` / the winners post |
| `hackathon.name` | post title without "Winners (Announced)", plus the post's publication year ("AWS Amplify x Hashnode Hackathon 2022"); several sponsors ran twice |
| `hackathon.organizer` | `Hashnode`; no event dates (the posts give none) |
| `title` | the article's title; else the link text in the winners post; else the post's one-line project credit ("**Rec & Triv** is a web application…" → "Rec & Triv") |
| `description` | the article body as plain text (code blocks, images, embeds and `@[Name](@handle)` mentions removed); if the article is gone, the winners post's one-line summary |
| `links` | GitHub links listed with the entry in the winners post ("Repo: …") |
| `prizes` | the award heading |

Author names and handles from the winners posts ("by @[Name](@handle)", "Created by …") are not stored.

## Counts (run of 2026-12-15)

- 26 winners posts → 24 hackathons with winners (2021–2026; the year is the winners post's
  publication year, so the December 2020 Christmas Hackathon is labelled 2021).
- **269 records**. Largest prize groups: Runners Up 109, Winners 55, Runner-ups 24.
- 64 records have no description: the article was deleted or its blog domain expired (and the
  winners post gave no summary); 17 more carry only the winners post's one-line summary. Titles are
  still the published article/link titles. A redirect to an unrelated page (e.g. a parked domain or
  a company homepage) is detected by title-word overlap and discarded.

## Gaps

- Hackathons whose winners were announced only on hashnode.com/hackathons pages or social media
  are not covered; only Townhall posts are.
- Titles are article titles ("Introducing Popwola. Your no-code popup builder"), not bare project
  names.
- Older (2021) winners have the most dead links.

## Robots / terms

- `townhall.hashnode.com/robots.txt`: `User-agent: * / Allow: /`. The winners' blog checked
  (`geobrodas.hashnode.dev`) serves the same.
- `hashnode.com/robots.txt` disallows `/api/`, `/settings/`, … and carries Cloudflare content
  signals `search=yes, ai-input=yes, ai-train=no`. No request goes to hashnode.com itself; the
  signal applies to hashnode.com content and is noted here because downstream users of this dataset
  should not use the Hashnode-derived descriptions for model training.
- No login, no paid API. Articles belong to their authors.

## Spot-check (2026-12-15)

Re-fetched live (no cache) three random records with full descriptions — "Introducing Ed-Quiz…"
(HarperDB 2021, Runners Up), "Introducing Popwola…" (Appwrite 2023, Runner-ups Projects),
"Introducing lootle - buy it cheap" (Linode 2022, Winners): the article URL and the prize heading
appear in the winners post, and the title and description opening appear in the article's Markdown.
