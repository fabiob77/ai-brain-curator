---
type: reference
tags: [reference, aios, agents, curator]
---

# Accuracy Ledger

One line for every verdict the owner gives on the curator's work, so each kind of task earns autonomy on its own record instead of one overall number. The curator adds lines; `ops.py accuracy` reads them together with the tagged run logs and reports accuracy per task type. Promotion is the owner's call: they change `task_modes` in `curator/config.json`, which the curator cannot edit.

## How to read it
- Format: `- YYYY-MM-DD | task-type | verdict | ref | note`
- Verdicts: `approved` (yes as proposed), `rejected` (no), `corrected` (right idea, wrong detail, or a direct change the owner fixed or undid).
- Ref: the Review Queue id (`Q-...`) for a proposal. For a direct change the owner corrected: the run log name, `chat` or `Curator Rules`.
- Direct changes the owner leaves alone count as right. They are counted from the tags in each run log's `## Changed` section, not listed here.

## Task types
| Type | Covers |
|---|---|
| file-meeting | Linking a meeting into project, person and company notes |
| extract-actions | Adding, ticking or reassigning open actions |
| update-status | Status log lines and the `status:` field |
| log-decision | Decision log entries and decision notes |
| add-fact | New dated facts on person, company and knowledge notes |
| digest-clipping | Key points, Use for me and Related blocks on Knowledge clippings |
| file-inbox | Filing Inbox notes and moving root notes to Daily/ or Inbox/ |
| links-tidy | Links, MOC lines and frontmatter fixes |
| create-note | New notes, new sections in existing notes, new MOCs |
| restructure | Renames, moves, merges and deletions |

## Verdicts
<!-- The curator adds one line per verdict here, newest at the bottom. Examples: -->
- 2026-01-13 | create-note | approved | Q-20260112-1 | People/Alex.md
- 2026-01-14 | extract-actions | corrected | 2026-01-13 1900 PM | the design review action belongs to Jane, not the owner
