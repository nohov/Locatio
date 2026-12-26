# HackWinnerDB

[HackWinnerDB](https://github.com/notsointresting/hackwinnerdb) is a community-maintained YAML
database of hackathon winners: `data/hackathons/<year>/*.yaml`, `data/projects/*.yaml`, and
`data/entries/*.yaml` (an entry links a project to a hackathon with its awards and a source URL).

Importer: `sources/hackwinnerdb.py` → `data/raw/hackwinnerdb.jsonl`.

```
python -m sources.hackwinnerdb            # clone/pull into data/work/hackwinnerdb, import
python -m sources.hackwinnerdb --limit 50 # examine the first 50 entries only
```

## Attribution and licence

> Data from HackWinnerDB (https://github.com/notsointresting/hackwinnerdb), licensed
> [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code is MIT.

Changes made when importing: only non-Devpost entries are kept; fields are mapped to the Kindling
schema (below); builders are dropped; auto-import placeholder summaries are dropped.

## What is imported

Only entries **not** from Devpost (Devpost is crawled separately by `sources/devpost.py`). An entry
is skipped when its `source.platform` or its hackathon's `platform` is `devpost`, or when any of its
URLs (submission, source, hackathon `website_url` / `sources`) contains `devpost.com`.

Mapping for kept entries: `id` = `hackwinnerdb:<project id>`, `hackathon.id` =
`hackwinnerdb:<hackathon id>`, `title` = project `name`, `tagline`, `description` = project
`summary` (None when it is the "imported automatically … still pending" placeholder), `tech` =
`technologies`, `links` = website/GitHub/demo/video URLs, `prizes` = award `title`s, `url` =
`submission_url` (else `source.url`). `builders` (personal names) are never read into records.

The YAML subset the dataset uses (maps, block lists, plain/quoted/folded scalars) is parsed by a
small parser in the module (PyYAML is not installed); all 4,174 entries and 3,936 projects parse.

## Counts (snapshot `dce17b1`, 2026-09-11; run of 2026-12-15)

| | Total | Devpost |
|---|---|---|
| hackathons | 658 | 658 (`platform: devpost`, every one auto-imported from a `*.devpost.com/project-gallery?filter=winner` page) |
| entries | 4,174 | 4,174 (`source.platform: devpost`, `submission_url` on devpost.com) |
| projects | 3,936 | — |

**0 records written**: at this snapshot every entry is a Devpost auto-import, so nothing is new
relative to the Devpost crawl. `data/raw/hackwinnerdb.jsonl` is empty. The `sources.yaml`
vocabulary allows DoraHacks, MLH, Unstop, HackerEarth, lablab, HackQuest, ETHGlobal, GitHub and
organizer announcements, so re-running the importer picks up any non-Devpost winners added later.

## Gaps

- Nothing beyond Devpost today (see above).
- 3,589 of 3,936 project summaries are auto-import placeholders; even the Devpost part carries no
  real write-up.

## Robots / terms

Data obtained with `git clone --depth 1` from GitHub (no API calls). Licence terms above.
