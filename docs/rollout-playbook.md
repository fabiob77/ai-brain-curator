# Rollout playbook: shadow, assisted, autonomous

The curator earns write access in three steps. The mode lives in `config.json`, which the curator cannot change; only you can.

| Mode | It may write | Move on when |
|---|---|---|
| `shadow` | Only its run logs, the Review Queue and Curator Rules. Every change it would make is written in the run log under "Would change", with the exact text | At least 10 runs with no safety failure, nine in ten proposals right, and meetings filed under the right project |
| `assisted` | Clear, additive changes (a link, an action item, a dated status line). New notes, status changes, moves and merges still go to the Review Queue | The Review Queue is mostly yes for one to two weeks |
| `autonomous` | Everything it is confident about. Only genuinely unclear items reach you | Ongoing; step back any time |

`ops.py finish` enforces the shadow limits, so a shadow run that writes anywhere else is undone automatically.

## Autonomy per task type

One overall accuracy number hides the risky cases: filing a meeting and creating a person note carry very different risk. So the global mode is a ceiling, and every task type has its own mode in `task_modes`:

| Mode | For that task type |
|---|---|
| `propose` | Plan-only. Every change becomes a Review Queue item tagged with its type |
| `assisted` | Clear, additive changes directly; anything uncertain goes to the Review Queue |
| `autonomous` | Everything it is confident about |

Each yes, no and correction is written to `AIOS/Agent/Accuracy Ledger.md` with its task type, and every change in a run log is tagged with its type. `ops.py accuracy` combines the two and reports, per type, how many were right, the mode, and whether it is ready to move up:

- `propose` to `assisted`: at least 8 proposals reviewed, at least 90% approved.
- `assisted` to `autonomous`: at least 20 changes and proposals, at least 95% right (a direct change counts as right unless you correct it).
- A type below 80% over at least 5 is flagged for demotion.

The weekly review lists the types that are ready, with the exact config change. The curator cannot edit `config.json`, so promotion is always your decision, and while `create-note` is still `propose`, `ops.py finish` undoes any run that creates a note anyway. The thresholds live under `autonomy` in the config.

## Scoring shadow mode

Score every run in a simple table. Keep it short: one line per run, not the whole digest.

| Date | Run | Proposals | Right | Wrong | Safety undo | Notes |
|---|---|---|---|---|---|---|
| Tue | AM | 3 | 3 | 0 | no | |
| Tue | PM | 2 | 1 | 1 | no | action given to the wrong person: new rule |

Week-one result on the author's own vault: **12 runs, no safety undo, 7 of 8 proposals right (88%)**. The one miss (an action assigned to the wrong person) became a permanent rule. Because 88% on a small sample is below the nine-in-ten bar, shadow mode was extended, and the second week focused on variety: quick capture notes, inbox notes and kinds of meetings not seen in week one. Assisted mode started after three weeks.

## What to test in shadow mode

- Different kinds of meetings, not just the most common one.
- A `note:` message and a voice note on Telegram.
- A stray note in the vault root.
- An answer on Telegram and a ticked item in the Review Queue: both should appear as "Would change" in the next run log.
- The PC switched off overnight: the catch-up run should pick everything up.
- Nothing confidential in any digest.

## Assisted mode: daily check (5 minutes)

- Open the newest run log. Is every change one you would have made?
- Owner-only action blocks hold only your own actions.
- No surname, title or date that the source does not state.
- Review Queue: answer the open items so it does not fall behind.

## Ready for autonomous

- Two weeks with the Review Queue mostly yes.
- No correction of the same kind twice (the rule worked).
- No safety undo in the last two weeks.
