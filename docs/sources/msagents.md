# Microsoft AI Agents Hackathon 2025

Microsoft's free, virtual [AI Agents Hackathon](https://microsoft.github.io/AI_Agents_Hackathon/)
(April 8–30, 2025; 18,000 registrants, 570 submissions). Projects were submitted as GitHub issues in
[microsoft/AI_Agents_Hackathon](https://github.com/microsoft/AI_Agents_Hackathon); the winners page
lists the category winners and honorable mentions.

Scraper: `sources/msagents.py` → `data/raw/msagents.jsonl`.

```
python -m sources.msagents            # all winners
python -m sources.msagents --limit 3  # first 3 only
```

## Endpoints

1. `GET https://microsoft.github.io/AI_Agents_Hackathon/winners/` (MkDocs HTML). Each category
   winner is an `<h2>` "🥇 Best C# Agent – "Apollo" – Deep Research Meta Agent" followed by a
   write-up and a link to its submission issue. The "🤝 Honorable Mentions" `<h2>` is followed by
   a `<ul>` of `<strong>Name</strong>: blurb` items with no links.
2. `GET https://api.github.com/repos/microsoft/AI_Agents_Hackathon/issues/<n>` (unauthenticated)
   for each linked issue.
3. Honorable mentions: `GET https://api.github.com/search/issues?q=repo:microsoft/AI_Agents_Hackathon is:issue <name>`;
   the first issue whose title starts with "Project" or with the name and contains the name is used
   (all 9 matched on 2026-12-15).

About 25 requests in total; the GitHub host interval is 7 s (search API: 10 requests/min unauthenticated).

## Winner identification

Everything on the winners page is a winner: 7 category winners (`prizes` = the category, e.g.
`Best Overall`, `Best C# Agent`, `Best Use of Azure AI Agent Service`) and 9 honorable mentions
(`prizes` = `["Honorable Mention"]`).

## Fields

| Field | Source |
|---|---|
| `id` | `msagents:<issue number>` (`msagents:<slug>` if no issue were found) |
| `hackathon` | single event `msagents:ai-agents-hackathon-2025`, 2025-04-08 → 2025-04-30, organizer Microsoft |
| `title` / `tagline` | the winners-page name split at the first ` – ` or `: ` ("RiskWise" / "Supply Chain Risk Analysis System") |
| `description` | the issue form's `### Description` field as plain text (code blocks, images, HTML removed); the winners-page blurb if no issue |
| `tech` | ticked boxes of `### Language & Framework` plus the issue labels, lowercased |
| `links` | first URL of `Project Repository URL`, `Deployed Endpoint URL`, `Project Video` |
| `url` | the issue's GitHub URL |

The issue form's `### Team Members` field (names and GitHub handles) is never read into records.

## Counts (run of 2026-12-15)

**16 records**, 1 hackathon: 7 category winners + 9 honorable mentions, all matched to their issues.

## Gaps

- Descriptions are the teams' own submission write-ups and can be long (0.6–11 k characters).
- The winners page's own write-ups (partly speculative: "It likely uses…") are not stored when the
  issue has a description.

## Robots / terms

`microsoft.github.io` and `github.com` serve these pages publicly; the GitHub REST API is used
unauthenticated within its rate limits. No login. The repository's content is under its MIT
licence; project write-ups belong to their authors.

## Spot-check (2026-12-15)

Re-fetched live (no cache) the winners page and issues #510 (DocAssistant.Researchy, Honorable
Mention), #638 (Bit2Brain, Best Java Agent) and #645 (Konveyor, Best Python Agent): titles appear on
the winners page, and the description opening and repository link appear on each issue page.
