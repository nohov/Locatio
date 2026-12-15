# Microsoft Imagine Cup

[Imagine Cup](https://imaginecup.microsoft.com/winners) is Microsoft's student technology
competition (2003–). Each year national/regional finals, online semifinals and the World
Championship award teams; the winners page and public team pages describe the projects.

Scraper: `sources/imaginecup.py` → `data/raw/imaginecup.jsonl`.

```
python -m sources.imaginecup            # all award-winning teams
python -m sources.imaginecup --limit 20 # 20 newest teams only
```

## Endpoints

1. `GET https://imaginecup.microsoft.com/winners` (1.3 MB HTML, cached 7 days). Two JSON literals in
   its scripts:
   - `var YearlyHeroContent = [...]` — the World Champion of every year 2003–2026 (`teamName`,
     `teamUrl` = `Team/Index/<guid>`);
   - `function cacheData() { return {"success":true,"data":[...]} }` — the winners map: 1,142 awards
     with `TeamGUID`, `TeamName`, `TeamWinnerAttributeName` (the award, e.g. "National Finals
     Winner", "2023 Americas World Finals Winner - Earth Category", "2019 Asia Final – First Place"),
     `CompetitionName`, `CompetitionYear`. Its `TeamDescription` is the "About Team" bio (member
     names, schools) and is **not** used.
2. The per-year finalist pages linked from the winners page: `/winners/2015WorldChampions` …
   `/winners/2021WorldChampions`, `/winners/2016WorldFinalists`, `/en-us/winners/2022WorldFinalists`.
   Each `<h2>` section ("2022 Asia World Finals") lists `div[data-teamid]` blocks with team name
   and project write-up.
3. `GET https://imaginecup.microsoft.com/Team/Index/<guid>` — public team page: "Project Overview"
   text and "Technologies we are looking to use" tags. 3 requests in parallel at ≤ 2 req/s.

≈ 835 requests in total; the site answers slowly (1–5 s per page). No `robots.txt` exists (the URL
redirects to a 404 page).

## Winner identification

Every award on the winners map counts except semifinalist-only labels (`…Semifinalist`,
`2022 Online Semifinals - <X> Category`): 70 awards dropped. Kept: World Champions, world/regional
finals placements and finalists ("World Finalist", "Regional Finalist", "Runner-up"), national
finals winners, online finals winners, special awards. `prizes` holds the award labels; generic ones
("National Finals Winner", "First place", "Winner", …) are prefixed with their competition
("2016 Nigeria Games Round 2 - National Finals Winner"). Year-page section headings
("2018 World Finals") and `World Champion` (hero list) are added for the same team/year.

The 2023 hero entry ("TAWI") links to REWEBA's team page (2021 champion). When a hero link's team
page belongs to a differently named team, the World Champion award goes to the team with the hero's
name in that year's awards (TAWI, `af33c180…`), and the mis-linked page gets nothing.

## Fields

| Field | Source |
|---|---|
| `id` | `imaginecup:<team guid>` |
| `hackathon` | one per competition year: `imaginecup:<year>`, "Imagine Cup <year>", organizer Microsoft; no dates |
| `title` | project name (see below) |
| `description` | team page "Project Overview" (Markdown headings removed); the year-page write-up when longer |
| `tech` | team page technology tags, lowercased (on 138 records) |
| `links` | the year finalist page the team appears on, if any |
| `url` | the team page |

### Titles

The data has team names, not project names. `title` is the project name when the write-up opens
with one: `<Name> is/helps/uses/…` ("Argus is a device…", "Healthcare 360 is…", `"Nana Shilpa" is…`)
or `Our project(,) <Name>` / `The project "<Name>"` ("Clothes For Me" for team eFitFashion). A lone
Title-case word ("Water is one of…", "Depression is…") is accepted only if quoted, part of the team
name, or used capitalised mid-sentence other than after a preposition. Otherwise the team name is
used (often the product name: "SmartARM", "EasyGlucose"). 67 of 336 titles differ from the team name.
One team named after its single member and introducing itself as "<Name> from Dimen Draw" is titled
"Dimen Draw" and the name is replaced by "the team" in the description. Member names are never stored.

## Counts (run of 2026-12-15)

- 1,142 awards: 70 semifinalist-only dropped, 249 pre-2013 awards without a team page dropped
  (their `TeamName` is usually a person's name and there is no project text).
- 824 team/year pairs with a team page; 488 pages are private ("The team page you are trying to
  visit is private") or say "No project description has been provided" and are skipped.
- **336 records** across **13 hackathons** (2014–2026): 2018 54, 2017 53, 2023 47, 2021 44, 2022 35,
  2019 32, 2020 24, 2015 16, 2016 15, 2014 7, 2025 4, 2024 3, 2026 2. 10 World Champions (2015–2025
  except 2016) have project text.

## Gaps

- No records before 2014 (no team pages) and few for 2014–2016 (most pages private).
- World Champions 2003–2013 and 2016, 2026 are missing (no project text).
- Descriptions are the teams' own pitch text; some are in Chinese/Portuguese/Spanish.
- No event dates (the data has competition years only).
- Tech tags are truncated at the source ("app services (mobile & web").

## Robots / terms

No `robots.txt`. Only public pages are requested (no login). Microsoft's site terms apply; project
text belongs to the teams.

## Spot-check (2026-12-15)

Re-fetched live (no cache) the winners page and three random team pages: SmartARM (2018 World
Champion, Canada 1st place), Heart Sound (2017 Singapore National Finals Winner), Pengram (2018
US National Finals first place). Title and description opening appear on each team page; the
GUID and award labels appear in the winners page data.
