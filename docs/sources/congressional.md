# Congressional App Challenge

The [Congressional App Challenge](https://www.congressionalappchallenge.us/) (CAC) is an official
initiative of the U.S. House of Representatives. Each participating Member of the House runs an app
contest for middle- and high-school students in their district and names a winning app. The program's
site publishes one narrative post per district winner, for example "JourneyKeep wins Rep. Emily
Randall's 2025 Congressional App Challenge in Washington 6th District".

Scraper: `sources/congressional.py` → `data/raw/congressional.jsonl`

```
python -m sources.congressional [--limit N]
```

## Endpoint

`GET https://www.congressionalappchallenge.us/wp-json/wp/v2/posts?categories=6&per_page=100&page=N&_fields=id,slug,date,link,title,content`

This is the site's public WordPress REST API. Category 6 is the blog, which holds the winner posts.
The scraper pages until it gets a short page: 2,580 posts in 26 requests. The listing cache expires
after a day. Requests go out at most once per second.

## Winner identification and mapping

- **Winner post:** the title matches `<app> wins … Congressional App Challenge …`. Seven 2019 posts
  use `<app> Rep. X's (ST-NN) 2019 Congressional App Challenge` instead, and those match too. That
  gives 2,360 winner posts.
- **Year:** taken from `20YY Congressional App Challenge` in the title. If the title has no year,
  the slug prefix is used (`25-wa06` → 2025). If neither is available, the post date is used:
  posts from September onward count as that year, earlier posts as the year before.
- **District → hackathon:** each (year, district) contest is its own hackathon,
  `congressional:<year>-<state><NN>`, for example `congressional:2025-wa06`. At-large districts
  use `00`. The district comes from the slug (`25-wa06`, `2018-oh6`). If the slug lacks it, the
  scraper parses `(NJ-01)` or "in California's 32nd / Fourth District" from the title.
  - `name`: `2025 Congressional App Challenge – WA-06`.
  - `organizer`: the hosting office, for example `Office of Rep. Emily Randall`. This is a public
    official, not a participant.
  - Dates are not published per district, so `start` and `end` are null.
- **Record:**
  - `id`: `congressional:<post slug>`.
  - `url`: the post.
  - `title`: the app name, the text before " wins ".
  - `prizes`: `["District winner"]`.
  - `links`: the YouTube demo embed (as a watch URL) plus any app or repo links in the post. Links
    to the CAC site, house.gov and social networks are dropped.
  - `tech`: empty, because posts do not list a stack.
- **Duplicates:** 43 winners were posted twice (slug suffix `-2`, or `24-pa-03` next to `24-pa03`).
  Records are collapsed on (hackathon, normalised title), and the copy with the longer description
  is kept. Some districts legitimately list two different winning apps for the same year (7 cases);
  both are kept.

## Description and student names

The winners are minors, so no participant names are stored. Each post's description is built like
this:

1. **Drop boilerplate.** Any paragraph whose first 60 characters appear in 4 or more winner posts is
   removed. This covers the program statistics and the "The Congressional App Challenge is an
   official initiative…" paragraphs.
2. **Collect name tokens.** Student names are taken from the announcement phrases: "has named …
   as the winner(s)", "app created by …", "<School>'s … submitted …", "Congratulations to …". Every
   capitalised word of those names becomes a token.
3. **Clean sentence by sentence.** Abbreviations and initials ("Rep.", "M.") are protected from the
   sentence splitter. A sentence is rescued or dropped if it contains a name token, is an
   announcement ("has named", "attends", "grader", "Rep. …"), or starts with "When asked …". Rescue
   keeps only the app part:
   - "Their app X helps …" → "X helps …" (applied to every sentence that starts "Their app")
   - "… submitted X, an app that …" → "X, an app that …"
   - "… created this app to …" → "The app was created to …"
   - "When asked what inspired the creation of X, the students said, "…"" → the quote.

   Anything that still contains a name token is dropped. So is any sentence that introduces someone
   by name ("his name is …", "I'm …").
4. **Strict mode when no names were found** (9 posts). Sentences containing a capitalised word pair,
   which could be a person, are kept only in their rescued form.

If a post's title is itself a student's name ("<First Last> wins …"), the app name is taken from
"inspired the creation of X," or "Their app X …" (25 cases). Some app names contain the student's own
name, for example "All About <Name>", "<Name>'s Places" or "Gematria by <Name>". Those cannot be
separated from the name, so those **5 posts are skipped**.

## Counts (2026-12-15 run)

- **2,312 records** in **2,305 hackathons** (year × district).
- Per year: 2018: 197 · 2019: 269 · 2020: 246 · 2021: 273 · 2022: 280 · 2023: 341 · 2024: 349 ·
  2025: 357.
- 2,292 records have a description (median 536 characters); 2,058 have at least one link.
- Skipped: 5 (name-bearing app titles) and 43 (duplicate posts).

## Spot checks

Three random records (`22-fl19` VisionBound, `24-tn03` Fangzi, `20-ct03` Mona: Climate Change
Advocate) were compared with the live posts. Titles matched the post headings, and each
description's opening sentence appears verbatim on the page.

## Gaps and caveats

- 2015–2017 winners exist only as year pages, not as per-winner posts, so they are not covered.
  2018 posts exist for 200 of the districts.
- The per-year winner-card categories (`CACWinners25` id 514 … `Winners19` id 92) were not used.
  They hold a district code, an app title and a link to the same narrative post, so they add no
  text. Their counts are within a few dozen of the narrative-post counts.
- Descriptions are mostly the students' own answer to "what inspired you", so they often describe
  the motivation more than the features.
- Name scrubbing is heuristic. Participant names given in the announcement are removed. A
  third-party first name mentioned inside a quote (a friend, a relative) can survive unless it is
  introduced with "name is".
- This is a K-12 student contest, not a classic hackathon. `source` is distinct, so the ranker can
  down-weight it.

## Robots / ToS / licence

- `robots.txt` disallows only `/wp-admin/`. The REST API is public and unauthenticated.
- The site states no licence for post text. The posts are press releases from a U.S. House
  programme. Descriptions are stored for research ranking, and redistribution terms were not
  reviewed.
