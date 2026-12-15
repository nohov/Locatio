# NASA Space Apps Challenge

[NASA Space Apps Challenge](https://www.spaceappschallenge.org/) is an annual hackathon held as
hundreds of simultaneous local events. The judges at each local event pick that event's
**Global Nominees**, which are its local winners. Many events also give a **Local People's Choice**
award. Global judging then names Global Finalists, Honorable Mentions and Global Winners in award
categories (Galactic Impact, Best Use of Data, …).

Scraper: `sources/spaceapps.py` → `data/raw/spaceapps.jsonl`

```
python -m sources.spaceapps [--limit N] [--years 2019 2020 ...]
```

## Granularity

Each record is one team or project that won something. It is filed under **its local event**:
`hackathon.id = spaceapps:<year>-<location-slug>` (for example `spaceapps:2022-colombo`). Global
awards are added to `prizes`. If all ~9,000 winners were filed under 14 yearly hackathons, the
cross-hackathon novelty metric would be meaningless. A global nominee is a local winner by
definition, so the local event is the natural unit.

## Sources by era

The site has been rebuilt several times. The scraper reads each generation separately.

### 2023–2026: public GraphQL API

`POST https://api.spaceappschallenge.org/graphql`. This is the API the www site's own frontend
calls. No auth is needed. Introspection is disabled, so the query shapes were taken from the site's
JS bundle.

- **Nominations.** The scraper runs `pages(q: "Awards")` to find the `AWARDSINDEX` pages, then
  `pages(filtering: [{field: "child_of", …}])` to list the award pages under each index. For each
  award page it calls `page(id) { ... on AwardPage { nominationDetails { id name badgeLabel event } } }`.
  The API returns 13 nominations: Global Nomination, Global Finalist, Honorable Mention and Global
  Winner for 2023, 2024 and 2025, 2024 People's Choice, and the 2026 Global Nomination. 2026
  finalists are not announced yet.
- **Teams.** `teams(first: 100, after, filtering: [{field: "nomination", value: <id>, compare: "id"}])`.
  Each team carries `nominationBadges`, `awardBadges`, `challengeDetails`, `locationDetails` and
  `projectDetails`.
- **Event dates.** `event(id) { startDate endDate }`.
- **Headers.** `pageByPath` resolves the site from the `Origin` header, so the scraper sends
  `Origin: https://www.spaceappschallenge.org`, as the browser does.
- **TLS.** Plain `requests` verified the certificate fine, so no impersonation or `verify=False`
  was needed.
- **Project write-ups.** `projectDetails` is public only where the site sets `canViewProject`.
  In practice that is the 45 Global Finalists and Winners of 2025. For every other 2023–2026
  team, the project text is null even on the public team page. Those records have
  `description = null`. The team's "about us" blurb is not used, because it describes the people,
  not the project.
- **Fields.**
  - `title`: the project name, or the team name when no project is visible.
  - `tagline`: `Challenge: <challenge title>`.
  - `description`: summary + details + solution, HTML stripped.
  - `links`: the project and demo links.
  - `prizes`: nomination badges + award badges, for example
    `["Global Nominee", "Global Finalist", "2025 Global Winner", "Best Use of Data"]`.
- **Locations.** `locationDetails.meta.slug` gives the hackathon slug, and its `htmlUrl` gives the
  hackathon URL. Virtual participation appears as its own location ("Anywhere in the World").

### 2016–2022: static archive sites (`<year>.spaceappschallenge.org`)

1. **Challenges.** The scraper fetches `/challenges` and each category page. Every
   `/challenges/<category>/<challenge>` link found there is a challenge.
2. **Listings.** It then fetches each challenge's `/teams` listing (`/projects` in 2016). The
   listing is server-rendered and complete: for example "Teams (121)" with 121 cards.
3. **Winner flag.** A team card carries its awards as icon tooltips (`data-tip="Global Award Nominee"`,
   `"Local People's Choice Winner"`, `"Global Finalist (Best Use of Data)"`). In 2016, 2021 and
   2022 the awards are visible text badges. Only cards with an award are followed.
4. **Team page.** The awards block ("… has received the following awards and nominations") gives
   `prizes`. The location link `/locations/<slug>` gives the hackathon. When it is absent (2017,
   2022, 2016), the card's location name, slugified, is used instead. The project section gives:
   - `title`: the project title (`h2`), or the team name if no project was published.
   - `description`: the write-up blocks after the title. The following sections are dropped:
     "Link to …", "Global Judging", "References", "Hackathon Journey", "Space Agency Data",
     "Resources" and team/credits sections. The challenge statement, URL-only lines and e-mails
     are dropped too.
   - `tech`: the "Tags" section (2021–2022).
   - `links`: outbound links and video embeds.
5. **Repairs.**
   - The archives send no charset, so bodies are re-decoded from Latin-1 to UTF-8.
   - Lines shared by 5 or more records are removed as boilerplate (for example "SpaceApps is a NASA
     incubator innovation program.").
   - Credit lists ("Team Members: …" followed by name lines) are removed.

### 2013–2015: older archive sites

`/awards` (2013), `/awards/` (2014) and `/award/` (2015) list "Global Nominations & Local Awards"
grouped by location heading. Each entry is a project link with a label:

- 2015: "Global Nominee #1", "People's choice".
- 2014: local category awards such as "Best Use of Data" or "First Place".
- An entry with no label sits under the nominations heading and is recorded as "Global Nominee".

The same page's "Global Awards Finalists", "Global Winners" and "People's Choice Finalists" tabs
(the last one is a `window.DATA` JSON) add prizes such as `Global Finalist – Most Inspirational`.

The project page `/project/<slug>/` (no trailing slash in 2013) gives:

- `description`: the summary (`<em>`) plus the write-up up to "Project Information".
- `tagline`: the challenge.
- `links`: source and resource links.

A project listed under two headings (a city and its venue, such as "Bangalore, IN" and
"Bangalore", or the two cities of a joint team) becomes one record. It is filed under the heading
that gave the global nomination, otherwise the "City, CC" heading, and the labels are unioned.

### Dates

- 2023+: from the API.
- Archive years: only where an archive page states them, as listed in `ARCHIVE_DATES` with the
  page quoted. For example, the 2015 site says "April 22nd - 24th, 2016".
- 2014: no page found, so null.

## Counts (2026-12-15 run)

| year | records | local events (hackathons) | with description | median description chars |
|---|---|---|---|---|
| 2013 | 234 | 70 | 234 | 919 |
| 2014 | 258 | 111 | 258 | 1,385 |
| 2015 | 313 | 135 | 313 | 1,237 |
| 2016 | 361 | 143 | 360 | 1,006 |
| 2017 | 418 | 160 | 389 | 1,599 |
| 2018 | 402 | 174 | 368 | 1,432 |
| 2019 | 505 | 214 | 472 | 2,032 |
| 2020 | 491 | 205 | 481 | 3,735 |
| 2021 | 365 | 248 | 365 | 2,525 |
| 2022 | 424 | 267 | 422 | 2,298 |
| 2023 | 587 | 340 | 0 | – |
| 2024 | 1,106 | 406 | 0 | – |
| 2025 | 1,294 | 460 | 45 | – |
| 2026 | 2,171 | 586 | 0 | – |
| **all** | **8,929** | **3,519** | **3,707** | |

`[INFERENCE]` The run took about 4,400 HTTP requests, counted from the pages fetched rather than
logged: about 80 GraphQL calls, about 240 listing and category pages, about 3,000 team pages,
about 1,040 project pages for 2013–2015 (including 234 trailing-slash 404s in 2013) and 3 awards
pages. It is fully cached and resumable.

## Spot checks

Each record below was compared with its live page.

- `spaceapps:2019/spot-fire-v20/aipajar` (2019, Yerevan): the title, the "Global Nominee" badge
  and the description opening are all on the team page.
- `spaceapps:2014/force-of-nature-failure-analyzer-for-individual-system-components` ("LeadMe!",
  2014, Making Awesome, Tallahassee's Makerspace): the title and description are on the project
  page. On the awards page the entry sits under that heading with an empty label, which is
  recorded as "Global Nominee".
- `spaceapps:2025/resonant-exoplanets` (2025, Mountain View): the title, the description and all
  four prizes (`Global Nominee`, `Global Finalist`, `2025 Global Winner`, `Best Use of Data`)
  appear on the team page.
- `spaceapps:2024/nebula80` (2024, Vitória da Conquista): the title and the "2024 People's
  Choice" badge are on the page. The project is private.

## Gaps and caveats

- **2023–2026 have almost no write-ups.** 5,113 of the 5,158 records have only the title,
  challenge and prizes, because the site hides project pages (`canViewProject: false`). This
  includes 2023 and 2024 global winners. The titles are often team names rather than project
  names. The ranker should treat these as low-text records.
- **2012** (`2012.spaceappschallenge.org`) shows only about 30 global winners and finalists via
  shortlinks, with no local-event breakdown. It is not scraped.
- **16 nominated 2016 projects are missing.** Their slugs contain dots (`/projects/h.o.p.s`), and
  those URLs return 404 on the static archive with or without a trailing slash.
- **11 listing cards were skipped as false positives.** Their team names merely look like badges
  ("Winners", "Best Coast"), and the team page confirms no award.
- 2024 "People's Choice" (237 teams) is included. Its exact scope is not explained on the site.
  The API nomination groups without a badge (ids 1, 38, 77, 82) are not award pages and are not
  used.
- Prize labels differ by year ("Global Finalists Honorable Mentions", "Global Finalist ( Best Use
  of Data )", "Global Winner (undefined)" in 2020). They are stored verbatim.
- Write-ups are user-authored, and many are in Spanish, Portuguese or another language other than
  English.
- **Personal names.** Team member lists are not fetched (the `/members` pages are never requested),
  and credit sections and "Team Members:" lists inside write-ups are removed. A name mentioned in
  free prose can still remain.

## Robots / ToS / licence

- `www.spaceappschallenge.org/robots.txt` has `Disallow: /api/` for the www host only.
  `api.spaceappschallenge.org` has no robots file. Main approved using the API, gently, at 1
  request/s. The year archive hosts have no robots file (404). Every host is limited to 1 request/s.
- No login, keys or private endpoints are used. Only what the public pages display is read.
- No licence is stated for project write-ups. They are team-authored content on a NASA-funded site.
  Redistribution terms were not reviewed.
