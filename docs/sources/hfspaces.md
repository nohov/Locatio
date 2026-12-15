# hfspaces — Hugging Face–hosted hackathons (winning Spaces)

Module: `sources/hfspaces.py` → `data/raw/hfspaces.jsonl` (`python -m sources.hfspaces [--limit N]`).

## What it is

Hackathons that run on the Hugging Face Hub: entries are Spaces in an event organisation, and the
organisers announce the winners publicly. A Space is recorded **only** when it appears in one of the
official announcements below.

| Hackathon (hackathon id) | Winner announcement | Records |
|---|---|---|
| Gradio Agents & MCP Hackathon 2025 (`hfspaces:agents-mcp-hackathon-2025`) | https://www.gradio.app/hackathon-winners | 16 |
| MCP's 1st Birthday Hackathon, Nov 2025 (`hfspaces:mcp-1st-birthday`) | https://www.gradio.app/mcp-birthday-winners (linked from the [MCP-1st-Birthday org card](https://huggingface.co/MCP-1st-Birthday)) | 23 |
| Build Small Hackathon 2026 (`hfspaces:build-small-hackathon-2026`) | https://huggingface.co/spaces/build-small-hackathon/prize-ledger (linked from the [org card](https://huggingface.co/build-small-hackathon)) | 27 |
| Qai x Hugging Face Hackathon, Doha 2026 (`hfspaces:qai-hackathon-2026`) | [Top 3 Winners](https://huggingface.co/collections/qai-hackathon/top-3-winners-6af08397468ddf34f328a739) and [Finalists List of 15](https://huggingface.co/collections/qai-hackathon/finalists-list-of-15-6af082a2c854cb463bcdeb69) collections, both linked from the [HF blog post](https://huggingface.co/blog/qai-hackathon/qai-hf) | 15 |
| #HackathonSomosNLP 2022 (`hfspaces:somosnlp-hackathon-2022`) | [Winners & Honor mentions](https://huggingface.co/collections/somosnlp-hackathon-2022/hackathonsomosnlp-22-winners-and-honor-mentions-6526b64e7b79db4c1ca5d5ad) collection (organiser org) | 5 |
| #HackathonSomosNLP 2023 (`hfspaces:somosnlp-hackathon-2023`) | [Winners & Awarded Projects](https://huggingface.co/collections/somosnlp-hackathon-2023/hackathonsomosnlp-23-winners-and-awarded-projects-6527ad9f77bceabaab32df72) collection (organiser org) | 5 |

**Total: 91 records**, one per (Space, hackathon). All 91 have a description and 61 have links.
A Space that won several awards at one hackathon is a single record with every award in `prizes`.
For example, `Parry` won Thousand-Token Wood 1st place and Modal Awards 1st place.

## Endpoints

- The announcement pages above. gradio.app pages are server-rendered SvelteKit HTML. Each winner is
  an `<a href="https://huggingface.co/spaces/...">` card under an `<h1>` section heading. The prize
  ledger is a static Space `index.html` with one `<section>` and `<h2>` per prize group and one
  `a.plate` per winner. Collections come from `GET https://huggingface.co/api/collections/<slug>`.
- `GET https://huggingface.co/api/spaces/<owner>/<name>` returns card metadata: `cardData.title`,
  `short_description`, `tags`, `sdk` and `app_file`.
- `GET https://huggingface.co/spaces/<id>/raw/main/README.md` returns the Space card text, which is used
  as `description`.

## How winners are identified and what each field holds

- `prizes`: the announcement's section heading plus its placement label. Examples are
  `Agent Track – 1st place`, `Track 2: MCP in Action – Enterprise Category – 3rd place` and
  `OpenAI Codex Track – 2nd place`.
  - 🥇, 🥈 and 🥉 map to 1st, 2nd and 3rd place.
  - 🏅 is kept as `🏅 award` because the page does not say what it means.
  - Qai Spaces get `Top 3 winner` and/or `Finalist (top 15)`.
  - SomosNLP collections do not separate winners from honourable or awarded mentions, so those records
    carry `Winner or honorable mention` or `Winner or awarded project`.
- `title`: the announcement title, falling back to `cardData.title`, with decorative emoji removed.
- `tagline`: the announcement one-liner, falling back to `cardData.short_description`.
- `description`: the README with YAML front matter and the Spaces template line removed, converted from
  markdown to plain text. Some READMEs are only the bare template. In that case the text comes from the
  prose literals in the Space's app file: Gradio `title` / `description` / `article`, Streamlit
  markdown, and triple-quoted strings. This applies to all 10 SomosNLP Spaces.
- `tech`: the Space SDK plus card tags, lowercased.
- `links`: GitHub, YouTube, Loom, Vimeo, X, LinkedIn and Google Drive URLs found in the README.
- Dates come from each org card's schedule:
  - Agents & MCP: 2025-06-02 to 06-10.
  - MCP 1st Birthday: 2025-11-14 to 11-30.
  - Build Small: 2026-06-05 to 06-15.
  - Qai: 2026-11-05 to 11-07, from the blog post.
  - SomosNLP: no dates published, so they are left null.

## Spot check (2026-12-15, live pages)

These four records match the live announcement and the live Space:

- `Geocalc MCP Server`: the gradio page shows "$2,500 🥇" under "🛠️ MCP Track Winners". Recorded as `MCP Track – 1st place`.
- `DataPass`: 🥉 under "Enterprise Category" (Track 2). Recorded as `Track 2: MCP in Action – Enterprise Category – 3rd place`.
- `Pozify`: "1ST $4,000" under "Backyard AI — Track" in the prize ledger.
- `AquaGuard`: listed in the Qai "Top 3 Winners" collection.

## Known gaps

- `MCP-1st-Birthday/BlaxML-Agent` is private now (the API returns 401). Its record keeps only the announcement one-liner.
- The LeRobot Worldwide Hackathon ([all-winners Space](https://huggingface.co/spaces/LeRobot-worldwide-hackathon/all-winners)) is skipped. It ranks teams only as numbered demo videos, with no project titles or writeups.
- The DreamBooth Hackathon README says winners were announced on Discord, which is not public. Gradio Blocks Party and Gradio Themes publish prize rules but no winner list. SomosNLP 2024 and 2025 publish no winners collection on the Hub. All of these are skipped.
- Only Space items are taken from collections. The 2022 Spanish–Nahuatl translator winner has no Space (only a model and a dataset), so it is missing.

## robots / ToS

`huggingface.co/robots.txt` allows the public API and Space file URLs used here. Everything fetched is public and
unauthenticated. gradio.app pages are public marketing pages. Requests go through `locatio.http`
(cache plus a 0.5 s per-host interval), about 300 requests in total.
