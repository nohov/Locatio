# Hackaday.io contests and the Hackaday Prize

[Hackaday.io](https://hackaday.io/contests) runs themed hardware contests (Cyberdeck, One Hertz,
Tiny Games, Circuit Sculpture, …), and from 2014 to 2023 ran the **Hackaday Prize**, a year-long
hardware competition with five themed rounds whose winners became finalists. Entries are
hackaday.io project pages with long-form write-ups.

Scraper: `sources/hackaday.py` → `data/raw/hackaday.jsonl`.

```
python -m sources.hackaday            # every contest in CONTESTS
python -m sources.hackaday --limit 5  # first 5 contests only
```

## How winners are found

There is no structured winner flag. Project pages carry no badge, contest submission lists
(`/submissions/<slug>/list`) have no winner filter, and the contest pages' own winner sections
are free text. Winners are named in two places:

1. **hackaday.io contest logs** ("Congratulations to the Winners!", "Top 50 Finalists", …):
   short posts, often a table `Category | Project | Name` or `Project | Name | Place`.
2. **hackaday.com announcement articles** ("Congratulations to the 2025 Component Abuse Challenge
   Winners", "These 20 Projects Won $1000 in the Hackaday Prize", …): prose with headings, which
   also name the honourable mentions.

The `CONTESTS` table in the module lists, for each hackathon, the announcement pages that name its
winners. It was built once by hand on 2026-12-15 from:

- the contest index `https://hackaday.io/contests?page=N&sort=date` (56 contests),
- each contest's logs `https://hackaday.io/contest/<id>/logs?sort=newest&page=N` (titles matching
  winner/finalist/congratulations; random-draw "giveaway" logs excluded),
- the hackaday.com WordPress REST API: every post in the categories *The Hackaday Prize* (1,542
  posts) and *Contests* (686) — `GET /wp-json/wp/v2/posts?categories=<id>&per_page=100&_fields=…` —
  plus title searches (`?search=…`), filtered to winner/finalist announcements.

On each run the scraper re-reads the contest index and prints a `NOTE` for any contest that is not
in `CONTESTS` (so new contests are noticed), then for every page:

- hackaday.com posts are fetched as JSON: `GET https://hackaday.com/wp-json/wp/v2/posts?slug=<slug>&_fields=link,content`;
- hackaday.io logs as HTML (`.post-content`).

Every link to `hackaday.io/project/<id>` in the page body is a winner, with these exceptions:
site features linked from posts (project 37 "feedback", 80 "Supplyframe Design Lab", 16353
conference chat), passages outside per-page `start`/`stop` markers (e.g. the 2019 Gears contest's
"didn't make it into the prize pool" section, the PSoC contest's "Contest Finishers"), and, for
Hackaday Prize round posts, links inside prose: only the projects listed one per line count, which
drops the 2017/2018 posts' "These projects are fantastic" paragraphs about non-finalists.

### Prize labels (`prizes`)

Each linked project gets the closest label found, in this order:

1. table column headed *Category / Place / Prize / Award* (hackaday.io logs);
2. a place phrase in the heading holding the link, the words just before the link, the link text,
   or the paragraph right after a stand-alone link ("Second Place ($25,000): …"); phrases are
   normalised to `Grand Prize`, `1st Place` … `5th Place`, `Honorable Mention`, `Runner-up`, or a
   named award (`Supernova Award`, `WTF Award`);
3. the last short line that names a tier or category (`Best Design:`, `2nd Place:`);
4. the current section heading (`Honorable Mentions`, `Special Categories: Icebreaker`; a heading
   that is just "The Winners"/"Our Top Three" means `Winner`);
5. the page's default label — `Finalist: <round>` for each Hackaday Prize round, `Semifinalist`,
   `Best Product Finalist`, `Bootstrap Winner`, … or `Winner`.

Labels from all pages of a hackathon are merged per project (a generic `Winner` is dropped when a
more specific label exists). Honourable mentions and Prize semifinalists/finalists are included:
they are named as winners/finalists by the organiser. Not included: random-draw giveaways
(Halloween Hackfest poster draws, Trinket EDC drawings), participation lists ("Contest
Finishers"), and projects the posts mention but say did not place.

## Hackathons

- `hackaday:prize-<year>` for the Hackaday Prize 2014–2023 (2016–2023 link to the hackaday.io
  contest page, which supplies name and dates; 2014 and 2015 have no contest page, so `url` is the
  first announcement post and dates are null).
- `hackaday:contest-<contest id>` for every other contest; name and start/end dates come from the
  contest page header (`Tuesday, June 26, 2025 10:00 am PDT - …`).
- `organizer` = `Hackaday`.

## Fields

| Field | Source |
|---|---|
| `id` | `hackaday:<hackaday.io project id>` |
| `url` | project page canonical URL |
| `title` | project page `<h1>` (not the announcement's link text, which is often prose such as "this mind-bending timer") |
| `tagline` | project summary (`<meta name="description">`) |
| `description` | summary + "Description" + "Details" sections, plain text; e-mail addresses removed |
| `tech` | project tags, lowercased, minus status tags (`ongoing project`, `hardware`, …) and contest tags (`2019hackadayprize`, …) |
| `links` | the project's "Links" sidebar (GitHub, website, video, …) |
| `prizes` | labels above |

## Counts (run of 2026-12-15)

- **1,132 records** (1,117 distinct projects) across **55 hackathons**:
  - Hackaday Prize 2014–2023: 627 records in 10 hackathons (semifinalists, round finalists,
    Best Product finalists, bootstrap/community-vote winners, top-5/top-10 and the grand prize);
  - 45 hackaday.io contests (2014-11 → 2026-10): 505 records.
- Most common labels: Honorable Mention 163, Semifinalist 138, Winner 78, Finalist 68,
  Runner-up 64, Free Flexible PCB Winner 56, `Finalist: <round>` (≈ 10–20 per round).
- 45 linked projects no longer exist and are skipped: 28 answer 410, 15 answer 404 (after 3 retries),
  2 show "This project does not exist anymore" — among them the 2017 grand-prize winner
  (Open Source Underwater Glider, project 20458).
- Every record has a description (median ≈ 3,100 characters); 157 have no tags, 375 no links.
- Requests: one per project page (1,162 incl. gone ones) plus ≈ 110 contest/log/index pages on
  hackaday.io and ≈ 110 hackaday.com API calls `[INFERENCE: from page counts, not metered]`. With
  the 3 s interval and 62 back-offs after 403s the first full run took about 2 hours. Reruns use the
  cache in `.cache/http`.

## Gaps

- No winner announcement found for Hot Camera (2018) or the Belgrade Badge Demoscene (2016);
  the Caption CERN contest awarded captions, not projects. These three contests have no records.
- Winners named without a link to their hackaday.io project are lost (e.g. the Beautiful Hardware
  log lists names only; its hackaday.com post supplies the links). Deleted or private projects
  (404 on hackaday.io) are skipped.
- hackaday.com posts sometimes describe the top three only in prose ("At the top of our judges'
  list was …"); those get `Winner` rather than a place.
- Hackaday Prize China (2019) and the 2015 "best use of sponsor parts" awards are not included.
- hackaday.io intermittently answers 404 for live pages (retried up to 3 times) and answers 403
  for a while after sustained ~1 request/s; the scraper requests it every 3 s, backs off on 403
  (60 s, 3 min, 10 min, 20 min) and exits if the block persists.
- 2014 and 2015 Prize hackathons have no start/end dates; the 2016 contest page gives a start date only.
- Descriptions are the authors' text and can mention team members by name; only e-mail addresses
  are removed.

## Robots / terms

- `hackaday.io/robots.txt`: `Disallow: /project/*/event/*`, `/hacker/*/follow`, `/hacker/*/unfollow`
  only — contest, log, list and project pages are allowed. No AI/bulk-collection clause.
- `hackaday.com/robots.txt`: only `/wp-admin/` disallowed; the REST API (`/wp-json/`) is allowed.
- No login. Project text belongs to its authors (many projects state open-source licences on the
  page; none is assumed here).

## Spot-check

2026-12-15, three random records re-fetched live:

- `hackaday:184992` "R2-D2" (Sci-Fi Contest 2022, `["Star Star"]`) and `hackaday:184859`
  "Star Wars Mouse Droid (Tatooine Edition)" (same contest, `["Star Star"]`): title and summary match
  the live project pages; both are named in the "Star Star" section of the hackaday.com post
  *2022 Sci-Fi Contest: The Winners are In* (the contest log lists that section under
  "Honorable Mentions").
- `hackaday:187191` "Mini-Deck" (2022 Cyberdeck Contest, `["Honorable Mention"]`): title and
  summary match; it is in the "Honorable Mentions" section of *2022 Cyberdeck Contest: Picking the
  Best of the Best*.

Also checked by hand against their announcement posts: the Grand Prize record of every Prize year
except 2017 (whose winner is deleted) — SatNOGS 2014 … Electromechanical Refreshable Braille Module
2023 — and the Second Prize of the 2017 Sci-Fi contest ("Paul", a ball-balancing robot).
