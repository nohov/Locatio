# lablab — lablab.ai AI hackathons (now Starfield Labs), from Wayback captures

Module: `sources/lablab.py` → `data/raw/lablab.jsonl` (`python -m sources.lablab [--limit N] [--workers 2]`).

## What it is

lablab.ai ran about 150 online AI hackathons from 2022 to 2025, sponsored by OpenAI, Cohere, Meta, IBM and others.
Each event page listed its submissions and placed winners. In 2026 lablab.ai **rebranded to Starfield Labs**
(`starfieldlabs.ai`):

- Every `lablab.ai/event/...` URL, including project pages, now returns a 301 redirect to
  `https://starfieldlabs.ai/ai-hackathons?utm_source=lablab&utm_medium=redirect`. This was verified on
  2026-12-15 for `/event`, `/event/<slug>`, `/event/<slug>/<team>/<project>` and `/apps`.
- The new site keeps a short list of past events (30 in its sitemap), with prizes but **no submissions or winners**.
- `/help/coming-from-lablab` says accounts did not migrate and past events are only partly re-listed.

The old site was a Next.js app that embedded all page data in `__NEXT_DATA__`, and the Internet Archive
captured many of those pages. This source therefore reads **archived captures only**.

## Endpoints

1. `https://web.archive.org/cdx/search/cdx?url=lablab.ai/event/&matchType=prefix&collapse=urlkey&filter=statuscode:200`
   returns 21,443 archived URLs: 145 events and 3,958 project pages (`/event/<event>/<team>/<project>`).
2. For each event, CDX lists every capture of `lablab.ai/event/<slug>`. Captures are read newest first, up to 8 of
   them, via `https://web.archive.org/web/<ts>id_/<url>` (the raw capture). The first capture whose
   `pageProps.submissions` / `pageProps.topSubmissions` contain a placed submission is used.
3. Archived project pages (`pageProps.data`) add `repoLink`, `demoUrl`, `videoLink`, `presentationLink`, categories
   and the full writeup for winners that have a capture. For events whose event-page captures carry no placements,
   every archived project page of that event is checked for its own placement.

## How winners are identified

A submission is a winner if `eventPosition` is anything other than `OTHER`, or if it has a numeric `position`
(2022-era events). The label stored in `prizes` is:

| Field value | `prizes` label |
|---|---|
| `WINNERS` | `Winner` (1st place) |
| `TOP_2`, `TOP_3` | `2nd place`, `3rd place` |
| `FINALISTS` | `Finalist` |
| `position` "1", "2", "3" | `1st place`, `2nd place`, `3rd place` |

Many events had two podiums (online and on-site), so two `Winner`s per event is normal.

## Fields

- `id`: `lablab:<submission cuid>`.
- `url`: the canonical `https://lablab.ai/event/<event>/<team>/<project>`. It is dead now; prefix it with
  `https://web.archive.org/web/2025/` to view the archived page.
- `title` and `tagline` (`shortDescription`).
- `description`: the markdown writeup as plain text.
- `tech`: lowercased `techIn` names plus submission categories.
- `links`: repo, demo, video and slides.
- `hackathon`: `name`, `startAt`/`endAt` dates, organizer `lablab.ai`.

## Counts (run of 2026-12-15)

- **411 winner records** from **109 of 145** archived events (2021: 3, 2022: 31, 2023: 186, 2024: 127, 2025: 64).
- Placements: 115 Winner, 15 1st place, 104 2nd place, 90 3rd place, 87 Finalist.
- Field coverage: description 411/411, tagline 376, links 389, tech 402.
- Archive requests: roughly 1–2k (estimated, not counted), CDX plus captures, all disk-cached.

## Spot check (against the archived pages, since the live pages are gone)

- `GlucoGuide` (24h Claude Hackathon): the archived event page @20250322192334 has `eventPosition: TOP_3`. Recorded as `3rd place`.
- `Perfect Prompt` (Cohere classify hackathon, 2022): `position: "1"` @20250804060856. Recorded as `1st place`.
- `VHeal AI` (Raise Your Hack 2025): `eventPosition: FINALISTS` @20250812201106. Recorded as `Finalist`.

## Known gaps

- **36 events have no winners recoverable.** In these, every capture predates the results, or the page lists no
  submissions, or none of the project pages were archived. Examples: anthropic-ai-hackathon-2, openai-codex,
  agentic-ai-world-hack, internet-of-agents, launch-fund-ai-meets-robotics, deriv-ai-talent-sprint.
  `python -m sources.lablab` prints the full list at the end of each run.
- Some older events surface only their 1st-place submission (`ai21-labs-hackathon`, `cohere-hackathon`,
  `stable-diffusion-hackathon`, `ai-startup-hackathon`), because the archived page lists only that one in `topSubmissions`.
- Sponsor or track-specific prizes are not represented: lablab encoded only the overall podium and finalists.
- 16 project-page captures listed by CDX return 404 when replayed, so those winners keep the event-page data without links.
- lablab ran about 150+ events in total. Events never captured by the Archive are absent.

## robots / ToS

- The live `starfieldlabs.ai/robots.txt` (Cloudflare managed) allows `User-agent: *` with
  `Content-Signal: search=yes, ai-train=no`. This dataset is a research index of hackathon ideas, not model
  training data. Downstream users must not use it to train models, to respect that signal.
- No live lablab pages are scraped. Data comes from the public Wayback Machine at 1.5 s per request, 2 workers,
  with cool-down on 429.
