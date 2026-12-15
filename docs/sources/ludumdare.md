# Ludum Dare

[Ludum Dare](https://ldjam.com) is a twice-yearly game jam on a shared theme. Each event has two
ranked divisions: the **Compo** (solo, 48 h, all assets made from scratch) and the **Jam**
(teams allowed, 72 h). Entrants rate each other's games; the site publishes a rank per category
(Overall, Fun, Innovation, Theme, Graphics, Audio, Humor, Mood) for each division.

Scraper: `sources/ludumdare.py` → `data/raw/ludumdare.jsonl`.

```
python -m sources.ludumdare            # every finished, graded event
python -m sources.ludumdare --limit 3  # the 3 most recent events only
```

## Endpoints

Public JSON API at `https://api.ldjam.com/vx` (the one ldjam.com's own front end uses). No key, no login.
Requests are spaced 1 s apart.

1. `GET /node/feed/9/all/event?limit=250` (node 9 = `/events/ludum-dare`) → 25 event node ids.
2. `GET /node2/get/<id>+<id>+…` → event nodes. `meta` holds `event-theme`, `event-start`,
   `event-end`, `event-finished`, the division names (`event-group-slug-N` / `event-group-name-N`)
   and the category names (`grade-01` = "Overall", `grade-02` = "Fun", …). Kept: events with a
   numeric slug, `event-finished = 1` and graded categories (LD 38–60; the "test" event and LD 37,
   which has no grades on this site, are skipped).
3. `GET /node/feed/<event>/grade-01-result+reverse+parent/item/game/<compo|jam>?limit=10` → games
   in Overall rank order, each with `value` = Overall rank.
4. `GET /node2/get/<game ids>` → game node: `name`, `path`, Markdown `body`, `meta.link-NN`
   (download / source / itch.io links), and `magic.grade-NN-result` (rank in every category).

About 70 requests in total; responses are cached in `.cache/http`.

## Winner identification

Only the Overall podium is kept: every game with Overall rank 1, 2 or 3 in the Compo and in the
Jam. Ties are kept (LD 54 Jam and LD 41 Compo each have two games at #3), so a division can have
four records. The "Extra" division (unranked, LD 47+) is not used.

`prizes` lists the podium places the game took in any category of its division, e.g.
`["Jam Overall #1", "Jam Fun #1", "Jam Innovation #1"]`; the Overall entry is always present.

## Fields

| Field | Source |
|---|---|
| `id` | `ludumdare:<game node id>` |
| `url` | `https://ldjam.com` + game `path` |
| `title` | game `name`; a trailing "by `<name>` - Ludum Dare NN" credit is removed (1 case) |
| `hackathon.id` | `ludumdare:<event number>-<compo\|jam>` |
| `hackathon.name` | e.g. `Ludum Dare 55 Compo (theme: Summoning)` |
| `hackathon.url` | `https://ldjam.com/events/ludum-dare/<n>` |
| `hackathon.start` / `end` | `event-start` (UTC date); end = start + 2 days for the Compo, `event-end` for the Jam (LD 60's `event-end` is a stale 2019 placeholder, so start + 3 days is used) |
| `hackathon.organizer` | `Ludum Dare` |
| `description` | game `body`, Markdown → plain text (images dropped, link text kept, markup, `:emoji:` codes and e-mail addresses removed) |
| `links` | `meta.link-01…` URLs (itch.io, GitHub, web builds, …) |
| `tech`, `tagline` | empty / null: the API has no tech tags (only platform link labels) |

## Counts (run of 2026-12-15)

- **134 records** across **44 hackathons** (22 events × Compo + Jam, LD 38 → LD 60, 2017-04 → 2026-10).
- 1 record has no description (LD 41 "DUNK EM UP!", empty body).

## Gaps

- **LD 1–37 (2002–2016)** ran on the old WordPress site `ludumdare.com/compo`, which now
  redirects to "ludumdare.com/compo data is offline"; those results are reachable only through
  the Wayback Machine and are not collected.
- **LD 59 (April 2026, theme "Signal")** has no published results: its rank feeds are empty and its
  game nodes carry no `grade-NN-result` values. Rerun once results appear.
- Descriptions are written by the entrants and often contain credits (team member names or
  handles), controls and patch notes; only e-mail addresses are removed.
- Games are entertainment projects rather than "products"; theme is stored in the hackathon name
  because it is the shared prompt every entry responds to.

## Robots / terms

`https://api.ldjam.com/robots.txt` is a Cloudflare content-signals preamble with no
`Content-Signal:` line and no `User-agent`/`Disallow` rules, i.e. no use is granted or restricted.
`ldjam.com/robots.txt` serves the SPA shell (no robots file). `ludumdare.com/robots.txt`: `Allow: /`.
Game pages belong to their authors; no licence is stated.

## Spot-check (2026-12-15)

Re-fetched live (uncached) via `node2/walk` + `node2/get`: LD 50 Jam "Different Strokes"
(Overall #3, Innovation #1), LD 54 Jam "Stretchmancer" (Overall/Fun/Innovation #1), LD 44 Jam
"Coin-Op Kid" (Overall/Fun/Theme #1). Names, ranks and body text matched the stored records.
