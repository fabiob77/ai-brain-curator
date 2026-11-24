# Architecture

How a meeting recorder, Obsidian, an agent runtime and Claude work together so an Obsidian vault becomes a single source of truth that keeps itself up to date.

## In one paragraph

Every meeting you record is synced into `Meetings/Recorder/` as complete meeting notes (summary, action items, mind map, transcript). Twice a day, an agent runtime on a Raspberry Pi runs a "curator" job: using Claude as its brain, it reads everything new or changed in the vault, works out which project, company and people each meeting belongs to, updates those notes (status, decisions, action items, new facts), adds the links between notes and keeps the maps of the vault current. It then sends a short digest on Telegram with what changed and anything that needs your call. Your answers become rules the curator reads on every run, so it gets more accurate the longer it runs.

## Diagram

```
  Meeting recorder + app
        |  (vendor cloud)
        v
  Obsidian + recorder sync plugin
  writes complete meeting notes to Meetings/Recorder/<year>/<month>/<title>/
        |
        |  vault folder on the PC, shared over SMB = /mnt/aibrain on the Pi
        v
  Raspberry Pi
    Agent runtime (Hermes, always on)
      model: Claude          -> reads, reasons, writes the notes
      scheduler (cron)       -> 07:30 and 19:00 runs, Sunday review
      file + terminal tools  -> works directly in /mnt/aibrain
      skills                 -> the curator procedure (curator/SKILL.md)
      memory                 -> Curator Rules (what it has learned)
      Telegram               -> digest, questions, quick capture
      speech to text         -> voice notes: cloud Whisper, local Whisper as fallback
    git snapshot history on the Pi's own disk, outside the vault
        |
        v
  Changes appear in Obsidian straight away (same folder)
```

**The recorder is the ears, Obsidian is the memory, Claude is the brain, the agent runtime is the hands and the voice.**

## Who does what

| Part | Where | Its job | It does not |
|---|---|---|---|
| Recorder + sync plugin | Vendor cloud, Obsidian plugin | Records the meeting and writes the meeting note: summary, action items, mind map, transcript | Know which project or person a meeting is about |
| Agent runtime (Hermes) | Raspberry Pi | The operator. Runs the schedule, edits files, runs the safety checks, takes snapshots, talks to you on Telegram | Do the thinking; it hands that to Claude |
| Claude | Called by the runtime as its model | The analyst and writer. Decides where things belong, writes the updates and links | Run on its own; it only acts when the runtime asks |

## Components

| Component | Where | Purpose |
|---|---|---|
| Curator skill | `AIOS/Agent/curator/SKILL.md` | The step by step procedure each run follows |
| Config | `AIOS/Agent/curator/config.json` | Mode (shadow, assisted, autonomous) and limits. The curator cannot edit it |
| Curator Rules | `AIOS/Agent/Curator Rules.md` | What it has learned: aliases, project keywords, your corrections |
| Review Queue | `AIOS/Agent/Review Queue.md` | Proposals waiting for your yes or no, each tagged with its task type |
| Accuracy Ledger | `AIOS/Agent/Accuracy Ledger.md` | Every yes, no and correction by task type, so each kind of task earns autonomy on its own record |
| Run log | `AIOS/Agent/Runs/` | What each run read, changed and skipped |
| Operations script | `AIOS/Agent/ops.py` | Pre-flight checks, snapshots, post-run validation, undo, catch-up, health check |
| Inbox | `Inbox/` | Quick capture from Telegram |
| Snapshot history | `~/aibrain-history.git` on the Pi | Undo for every run |

## The run, step by step

1. **Find what is new**: compare the vault with the last good snapshot.
2. **Understand each meeting**: read the summary, action items and mind map; open the transcript only when names, numbers or decisions are unclear.
3. **File it without touching the recorder's notes**: link the meeting from the project, the people and the company. The sync plugin rewrites its own notes, so they stay read only.
4. **Update what the meeting touched**: project status log, people facts, company history, decision log, knowledge.
5. **Track actions**: copy action items with owner and due date into the right project, tick them when a later note shows they are done.
6. **Connect**: add `[[links]]`, keep the maps of content current, spot links between projects.
7. **Tidy**: move stray notes, fix frontmatter and broken links.
8. **Report**: run log, a section in today's Daily note, Review Queue items, and a Telegram digest.

A weekly review on Sunday evening looks at the whole vault (stale projects, overdue actions, contradictions, orphans) and drafts the agenda for a Monday review.

## Safeguards

| Safeguard | How |
|---|---|
| Protected paths | Profile, settings, the recorder's notes, the skill and the ops script cannot be changed. A run that touches them is undone |
| No deletions | A note it thinks should go becomes a Review Queue item |
| Additive editing | Adds lines, sections, links and fields; never rewrites your prose. Your edits always win |
| Snapshots | git commit before and after every run, on the Pi, outside the vault. One command undoes a run |
| Post-run checks | Protected paths, deletions, frontmatter, new broken links, house style. Any failure restores the snapshot and alerts you |
| Autonomy per task type | Each kind of task (filing a meeting, extracting actions, creating a note, and so on) has its own mode. New notes stay proposals until you promote that type; a run that creates one anyway is undone |
| Size limit | At most 25 changed notes per run; the rest waits for the next run |
| Confidential notes | Never quoted on Telegram |
| Quiet period | Skips a run if anything changed in the last 10 minutes (sync in progress or you are editing) |
| Catch-up | A run skipped while the PC was off runs within 30 minutes of it coming back; alert after 24 hours with no successful run |

## Schedule

| When | What |
|---|---|
| 07:30 daily | Morning run, digest led by actions due today |
| 19:00 daily | Evening run, digest led by what changed |
| Every 30 minutes, only after a skipped run | Catch-up |
| Sunday 19:30 | Weekly review and Monday agenda draft |
| 09:00 daily | Health check, silent unless something is wrong |
