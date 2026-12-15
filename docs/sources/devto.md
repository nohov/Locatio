# DEV Community challenges (dev.to)

[DEV](https://dev.to) has run sponsored build contests since 2018: "DEV hackathons" (Twilio,
GitHub Actions, MongoDB Atlas, Redis, …, 2018–2023) and, since 2024, "DEV challenges" (Frontend
Challenge editions, Cloudflare AI, Bright Data, AssemblyAI, Gemma 4, Hacktoberfest Open-Source AI
weeks, …). Submissions are DEV articles; winners are announced in posts by the `devteam` account
that embed each winning article.

Scraper: `sources/devto.py` → `data/raw/devto.jsonl`.

```
python -m sources.devto            # every winner announcement
python -m sources.devto --limit 5  # the 5 most recent announcements only
```

## Endpoints (public Forem API, no key)

1. `GET https://dev.to/api/articles?username=devteam&per_page=100&page=N` until an empty page
   (29 pages, 2,898 posts on 2026-12-15; cached 1 day).
2. Winner announcements = titles containing "winner" **and** starting with "Congrat…"/"Announcing"
   or containing "Winners, Announced", **excluding** titles with delay/update/"Big Thread"/"will be
   announced"/"extending"/"join"/"is now live". 106 posts match; the 12 writing contests among them
   (titles containing "Writing", plus the "Computer Science Challenge" explainers) are skipped,
   leaving **94**.
3. `GET https://dev.to/api/articles/<id>` → announcement `body_markdown`.
4. For every winner embed, `GET https://dev.to/api/articles/<user>/<slug>`. When the author renamed
   their account this 404s; the scraper then fetches the article page `https://dev.to/<user>/<slug>`
   (which 301-redirects to the new path), reads its `data-article-id`, and calls
   `GET https://dev.to/api/articles/<id>`.

The request interval for dev.to is 1 s (the API answered faster bursts with 429s).
≈ 800 requests per full run (cached in `.cache/http`).

## Winner identification

Inside an announcement, every `{% embed | link | post https://dev.to/<user>/<slug> %}` that is not
a `devteam` post and appears before the trailer (the first heading matching "What's next",
"Sponsor", "Prizes", "Participants", "Judges", …) is a winning submission.

`prizes` = the closest prize label above the embed, chosen from (most specific first) a
standalone bold line (`**Search No More: @user**` → `Search No More`), a `###` heading, a `##`
heading. Labels that are only "Congratulations to…", "Our Winners", "Without further ado…" are
skipped; `@handles`, emoji and trailing punctuation are removed; any label with "runner" becomes
`Runner-Up`, "honorable mention" becomes `Honorable Mention`; no label at all → `Winner`.
Inside a `{% card %}`, a heading without prize words (winner, prize, best, most, prompt, category,
track, award, …) is the project's own title and is not a prize. An article embedded under several
labels gets all of them.

Writing entries are dropped: any prize label, or the submission's own template line ("This is a
submission for the X Challenge: <prompt>"), matching write/writing/essay/explainer/blog/"Echoes
of Experience" (e.g. Gemma 4 "Write About Gemma 4", WeCoded "Echoes of Experience"). 17 entries
were dropped this way.

## Fields

| Field | Source |
|---|---|
| `id` | `devto:<article id>` |
| `url` | article URL |
| `title` | article title |
| `tagline` | article `description`, unless it is just the auto-excerpt of the submission template |
| `description` | `body_markdown` → plain text: front matter, code blocks, liquid tags (`{% … %}`), images, HTML and the "This is a submission for …" template line removed; links → their text; truncated to 8,000 characters |
| `tech` | article tags, lowercased, minus contest tags (`devchallenge`, `*challenge`, `*hackathon`, `*contest`, `showdev`) |
| `links` | GitHub/GitLab/Bitbucket, YouTube/Loom/Vimeo, Vercel/Netlify/Pages/GitHub Pages, Hugging Face, CodePen, Replit URLs in the body (≤ 20) |
| `hackathon.id` | `devto:<slug of the challenge name>`; the name comes from the announcement title ("Congrats to the **X** Winners!"). A repeated name gets `-YYYY-MM` of its announcement (`kendoreact-free-components-challenge-2025-10`). |
| `hackathon.url` / `start` | the challenge's launch post ("Join us for …"): among earlier devteam posts linked above the winners, the one sharing most title words with the challenge name; else the latest earlier "Join/Announcing/… is now live" post sharing a challenge-specific tag (≤ 40 devteam posts). `start` = its publish date (all 92 hackathons have one). |
| `hackathon.end` | `null` (deadlines are prose in the launch post) |
| `hackathon.organizer` | `DEV Community` (the sponsor is part of the name) |

Author names/usernames are not stored (the article's `user` object is discarded). Article bodies
are the authors' own write-ups and may mention teammates.

## Counts (run of 2026-12-15)

- 94 announcements processed → **617 records** across **92 hackathons** (2018-05 → 2026-11).
  Two announcements yield nothing: "Hack the Planet" (winners only on an external site) and the
  World's Largest Hackathon post (winners are on Devpost; it only embeds a devteam post).
- Prizes: `Runner-Up` 187, `Winner` 84 (no label in the post), the rest named categories
  (`Overall Prompt Winner`, `Best Use of ElevenLabs`, `Search No More`, …).
- 17 embedded articles are unavailable (deleted/unpublished; 404 on the API and the page), and
  17 writing entries were skipped.

## Gaps

- Challenges whose winners post title lacks "winner" (none found among devteam posts with
  "Congrat"/"Announcing" titles) would be missed; the full devteam list was checked by hand.
- Some challenges mix build and writing prompts; writing entries are filtered by keyword, so a
  writing prompt without those words (or a build prompt containing "blog") could be misfiled.
- "Summer Bug Smash" winners are bug-fix write-ups for open-source projects, and Frontend
  Challenge winners are CSS art / page designs: kept as builds, but thin on "idea" content.
- Descriptions are truncated at 8,000 characters; many winning articles are longer.

## Robots / terms

`dev.to/robots.txt` only disallows action panels, auth, search, mod/admin, reactions and similar
paths; `/api/articles` and article pages are allowed. The Forem API is public and keyless.
Article text is the authors' content on DEV (no licence granted beyond DEV's terms).

## Spot-check (2026-12-15)

Three random records re-fetched live: "DearBook: Create Magical Illustrated Children's Stories
with AI" (Open Source AI Challenge with pgai and Ollama, bold label `Open-source Models from
Ollama` directly above its `{% link %}`), "Building Bunny Brew Café…" (AI Challenge for
Cross-Platform Apps, `Hot Design & Hot Design Agent Showcase`), and "Job hunting became my side
hustle, so I built Deis…" (Hacktoberfest Open-Source AI Challenge Week 2, `### Overall Winner`
above its embed). Titles matched the live API, and each article was embedded in its announcement
under the recorded prize.
