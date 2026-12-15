# Technovation Girls — not collected

[Technovation Girls](https://technovationchallenge.org/) is a global competition in which girls
aged 8–18 build mobile/AI apps for community problems. Results pages
(`/results/2025-season/`, `/results/2026-season-results/`, listed in `page-sitemap.xml` and in the
site's `llms.txt`) group teams by Grand Prize Winners, Finalists, Special Award Winners, Regional
Honorees and Semifinalists, each with a one-line app description (per `docs/DATA_SOURCES.md`).

**No scraper and no records.** Only `robots.txt` and `llms.txt` were fetched (2026-12-15).

## Why

`https://technovationchallenge.org/robots.txt` (338 bytes, fetched 2026-12-15), verbatim:

```
Crawl-delay: 600

# START YOAST BLOCK
# ---------------------------
User-agent: *
Crawl-delay: 1
# Block AI training bots specifically

# Allow search engines
User-agent: Googlebot
Allow: /
User-agent: Bingbot
Allow: /

Sitemap: https://technovationchallenge.org/sitemap.xml
# ---------------------------
# END YOAST BLOCK
```

- The comment `# Block AI training bots specifically` states the site's wish that AI-training
  collectors stay out, even though no `User-agent`/`Disallow` lines follow it. This dataset is a
  bulk collection published for idea search and embedding-based ranking and can be used for model
  training, so under the project rule (honour robots/ToS text asking bulk or AI collectors not to
  collect) the site is not scraped.
- A stray `Crawl-delay: 600` (one request per 10 minutes) precedes every group.
- Only search engines (`Googlebot`, `Bingbot`) are explicitly allowed.
- The participants are minors; team pages and result listings are about children's teams, which is
  a further reason not to bulk-copy them.

The site does publish an `llms.txt` (200) listing the results pages, which suggests LLM *reading*
(answering questions) is welcome; that does not override the stated block on AI-training bots.

## What would be needed

Written permission from Technovation (e.g. a data-sharing agreement or an explicit allowance for
research datasets), or an official export. With permission, the work is one HTML page per season,
parsed by section headings, ≥ 1 s between requests (10 min if the top-level `Crawl-delay: 600` is
meant to apply).
