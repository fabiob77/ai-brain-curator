# Lessons learned

What went wrong while building and running the curator, and what changed because of it. Each one is now a rule, a check or a line of code.

## The agent

1. **88% is not good enough to act alone.** Week one of shadow mode got 7 of 8 proposals right. That sounds high, but the one miss would have put an action on the wrong person's list. Shadow mode was extended a week, and the miss became a rule.
2. **Never let it guess.** In the first assisted run the curator created a person note with a surname that appeared in no source. The skill now says: first name only until you confirm the surname.
3. **Owner-only means owner-only.** Action blocks on some notes kept collecting other people's actions. The rule existed but was worded loosely; it now names the notes and the curator checks it every run.
4. **Rules can silently drop out.** A rule was lost when two copies of the rules file drifted apart, and the curator went back to the old behaviour. Keep one copy as the source of truth and review it after every edit.
5. **Answers between runs wait.** A correction given on Telegram was only applied at the next scheduled run. Answers now trigger a catch-up run.
6. **Shadow mode can fall behind.** Approved proposals cannot be applied in shadow mode, so the vault starts lagging. When that happens it is a sign to move to assisted, not to extend shadow again.

## The operations

7. **Every run needs its own log.** Two catch-up runs on the same day wrote to the same log file name and the second one was refused. Log names now include the time and a counter.
8. **Compare with the last good run, not the last run.** A run that was undone had hidden a new meeting from the next one. Changes are now listed against a `last-good` tag.
9. **The health check must not live where the failure is.** When the network share dropped, the health check could not run, because it lived on the share. The gate now reads the last success time from the Pi's own disk and alerts after 24 hours.
10. **Mount permissions matter.** The Pi saw the shared folder as read only. The mount now sets the owner and write permissions explicitly.
11. **Never move files another tool owns.** The recorder's sync plugin recreates any note that is moved. The curator files meetings by linking to them, never by moving them.

## The design

12. **Additive beats clever.** The curator adds lines, links and fields; it never rewrites your prose. That makes every change easy to review and easy to undo.
13. **Put the limits outside the agent.** The mode and the protected paths live in a config file the curator cannot edit, and a script outside the model checks every run. The model is never the only control.
