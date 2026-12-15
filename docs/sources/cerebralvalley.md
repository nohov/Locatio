# Cerebral Valley

[Cerebral Valley](https://cerebralvalley.ai) produces the in-person and virtual launch hackathons
of AI labs and tools companies (Anthropic "Built with Opus", OpenAI Codex/GPT-5, Google Gemini,
Mistral, MongoDB, Meta, ...). Each event has a public project gallery that marks placed projects.

Scraper: `sources/cerebralvalley.py` → `data/raw/cerebralvalley.jsonl`.

```
python -m sources.cerebralvalley            # all galleries in the sitemap
python -m sources.cerebralvalley --limit 5  # first 5 galleries only
```

## Endpoints

The site publishes a Markdown alternate of every page (advertised in `llms.txt` and
`sitemap-md.xml`), so no HTML parsing is needed for project data.

1. `GET https://cerebralvalley.ai/sitemap.xml` (cached for 1 day) → every URL ending
   `/e/<slug>/hackathon/gallery` (79 galleries on 2026-12-15).
2. `GET <gallery>.md`, then `GET <gallery>.md?offset=60,120,…` (60 projects per page). The header
   line `**Projects:** 227 (8 placed)` gives the number of placed projects. Placed projects are
   listed first, so paging stops as soon as that many `- **Awards:** …` lines have been seen
   (or the gallery is exhausted).
3. `GET <gallery>/<n>.md` per placed project → heading, metadata list (`Awards`, `Team`, `GitHub`,
   `Demo video`, …) and the full project description.
4. `GET https://cerebralvalley.ai/e/<slug>` (event HTML) → only to read the year: the gallery's
   `**When:**` line has month/day but no year, and the page's embedded `startDateTime`
   (UTC, e.g. `2026-02-10 17:00:00`) supplies it.

## Winner identification

A project is written only if its gallery entry has a `- **Awards:**` line. `prizes` is that line
split on commas (e.g. `["1st Place"]`, `["Finalist"]`, `["Peak Power", "Total Energy",
"1st Best Engineering", "Crowd Favorite"]`), with leading emoji removed. Finalists are included
(the contract counts finalists as winners).

## Fields

| Field | Source |
|---|---|
| `id` | `cerebralvalley:<event slug>/<gallery number>` |
| `hackathon.id` | `cerebralvalley:<event slug>` |
| `hackathon.name` | gallery `**Event:**` link text |
| `hackathon.start` / `end` | local month/day from `**When:**` + year from the event page |
| `hackathon.organizer` | the gallery's `**Hosts:**` names (companies, and sometimes Cerebral Valley staff) |
| `title` | the project heading (see "Titles" below) |
| `tagline` | first sentence of the description |
| `description` | the project page's Markdown body, links and emphasis stripped |
| `links` | URLs from the metadata list (GitHub, demo video, …), excluding cerebralvalley.ai |
| `tech` | empty: the site has no tech tags |

### Titles

Galleries use a free-text name field, and some teams entered a person's name (e.g. `### 1. Mike`
for the project CrossBeam). To avoid publishing participant names, when the heading equals a
team member's display name (or a subset of it) the scraper derives a title instead:
1. the longest run of capitalised description words that also appears in the GitHub repo name
   (`CrossBeam` ↔ `cc-crossbeam`, `PostVisit.ai` ↔ `postvisit`);
2. a leading "`<Name>` is/turns/tackles…/—/:" phrase in the description (`FenceFlow eliminates …`);
3. the repo name, else the first ~80 characters of the description.
When the heading equals a member's profile *handle*, rules 1–2 apply and the heading is otherwise kept.
On the 2026-12-15 run this changed 20 of 417 titles. Team member names are never stored.

## Counts (run of 2026-12-15)

- 79 galleries in the sitemap; 71 have placed projects, 8 have none (test events, workshops,
  galleries with 0 placed).
- **417 records** across **71 hackathons** (2025-08 → 2026-12).
- Prizes: Finalist 195, 1st Place 65, 2nd Place 64, 3rd Place 64, plus sponsor/special awards.
- ≈ 650 requests in total (cache in `.cache/http`; reruns are free).

## Gaps

- Only galleries listed in `sitemap.xml` are covered. Older CV events without a gallery page
  (pre-2025) are not reachable this way.
- A few galleries are Japanese-language (e.g. Tokyo events); text is stored as published.
- Derived titles (above) are heuristics; 2 fall back to the opening words of the description.
- Placed projects are assumed to be listed first (true on every gallery checked); if a gallery
  ever lists them later, paging continues until the placed count is reached anyway.

## Robots / terms

`robots.txt` allows `/` and disallows `/api/`, `/auth/`, `/*.json$` and some query parameters
(`autoMessage`, `invitation`, `teamId`, …). The scraper only requests the sitemap, `.md`
alternates (with `?offset=`, which is not disallowed) and event HTML pages, at ≤ 2 requests/s.
No login. Project text belongs to its authors; no licence is stated on the site.

## Spot-check (2026-12-15)

Three random records re-fetched live (`rosewood-hospitality-2030/57` "Ucha", `mongodb-sftw-hackathon/15`
"Muscle Memory", `openai-hackathon-sanfrancisco/19` "Blank Metal"): title, `Awards` value
(`Finalist`), description opening and event date all matched the live pages.
