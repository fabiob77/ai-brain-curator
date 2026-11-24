# Setup

Steps to set up the curator on a Raspberry Pi with Hermes as the agent runtime and Claude as the model. Do them once, in order. Any agent runtime that can run a skill on a schedule, read and write files, run a shell command and message you will work; the prompts below are written for Hermes.

## 0. On the PC: vault, Obsidian and the share

1. **Vault.** Copy `template-vault/` to where you keep your vault (or use your existing vault) and open it in Obsidian. Keep only one sync tool on this folder to avoid conflict copies.
2. **Core plugins** (Settings > Core plugins): Daily notes, Templates, Properties, Backlinks and Bases on.
3. **Files and links:** "Automatically update internal links" on.
4. **Daily notes:** new file location `Daily`.
5. **Meeting recorder (optional).** If your recorder has an Obsidian sync plugin, point it at `Meetings/Recorder/`. Never move or rename its notes. Many plugins store their API key in plain text under `.obsidian/`: never commit that folder.
6. **Web Clipper (optional):** save articles to `Clippings/`.
7. **Copy the curator files into the vault:**

```
AIOS/Agent/curator/SKILL.md         <- curator/SKILL.md
AIOS/Agent/curator/config.json      <- curator/config.example.json
AIOS/Agent/Curator Rules.md         <- curator/curator-rules.example.md (then make it yours)
AIOS/Agent/ops.py                   <- ops/ops.py
AIOS/Agent/Accuracy Ledger.md       <- template-vault/AIOS/Agent/Accuracy Ledger.md (keep the format, clear the examples)
```

8. **Share the vault folder** on your network so the Pi can mount it (Windows: folder Properties > Sharing > Advanced Sharing). Give your user Full Control.
9. **Keep the PC awake** at run times, or accept that runs happen as catch-ups when it wakes.

## 1. On the Pi: mount the vault

```
sudo apt install -y git cifs-utils
sudo mkdir -p /mnt/aibrain
```

Create `~/.smbcredentials` (then `chmod 600 ~/.smbcredentials`):

```
username=YOUR-PC-USER
password=YOUR-PC-PASSWORD
```

Add to `/etc/fstab`, with your PC name, share name and Pi user:

```
//PC-NAME/SHARE-NAME /mnt/aibrain cifs credentials=/home/PI-USER/.smbcredentials,uid=PI-USER,gid=PI-USER,file_mode=0664,dir_mode=0775,iocharset=utf8,nofail,x-systemd.automount 0 0
```

Then:

```
sudo systemctl daemon-reload && sudo mount /mnt/aibrain
touch /mnt/aibrain/Inbox/.write-test && rm /mnt/aibrain/Inbox/.write-test && echo writable
timedatectl | grep "Time zone"
```

`nofail,x-systemd.automount` remounts the share on next access after the PC comes back. Python 3.8 or later is enough; `ops.py` needs no extra packages. Set the Pi's time zone to yours so 07:30 means your 07:30.

If your vault is not at `/mnt/aibrain`, set `AIBRAIN_VAULT` for the user the runtime runs as.

## 2. Create the snapshot history

```
python3 /mnt/aibrain/AIOS/Agent/ops.py init
```

This creates `~/aibrain-history.git` on the Pi's own disk and saves the vault as the baseline. Nothing is written into the vault, and `.obsidian/` is excluded.

## 3. Give the runtime the skill

```
ln -s /mnt/aibrain/AIOS/Agent/curator ~/.hermes/skills/aibrain-curator
```

Ask Hermes "List your skills" and check `aibrain-curator` is there, with Claude as the model.

## 4. Standing rules

Send once on Telegram:

```
Standing rules for my AI Brain vault at /mnt/aibrain:
1. Messages that start with "note:" are quick capture. Save the text as a new file in /mnt/aibrain/Inbox/ named "YYYY-MM-DD HHMM <first few words>.md" with frontmatter "type: inbox", "source: telegram" and "date". Reply "Saved to Inbox". The curator files it.
2. When I answer a curator question (an id like Q-20260117-1), find it in /mnt/aibrain/AIOS/Agent/Review Queue.md. Yes: tick it. No: put "no" at the start. Anything else: add my words after the item. Reply "Noted".
3. "undo the last curator run" means: run python3 /mnt/aibrain/AIOS/Agent/ops.py undo and tell me what it printed.
4. Answer questions about my projects, people, meetings and actions from the vault notes. Never quote notes marked confidential.
5. "curator accuracy" means: run python3 /mnt/aibrain/AIOS/Agent/ops.py accuracy and send me one line per task type with its mode and right of total, then the types ready to promote. Never change the curator config yourself.
6. Never edit /mnt/aibrain/Me, /mnt/aibrain/CLAUDE.md, /mnt/aibrain/.obsidian or anything under /mnt/aibrain/Meetings/Recorder.
```

## 5. The five scheduled jobs

Send each as a separate message:

```
Create a scheduled job "AI Brain AM" every day at 07:30: use the aibrain-curator skill with label AM. Send me the digest. If the run was skipped, send nothing.
```
```
Create a scheduled job "AI Brain PM" every day at 19:00: use the aibrain-curator skill with label PM. Send me the digest. If the run was skipped, send nothing.
```
```
Create a scheduled job "AI Brain catch-up" every 30 minutes between 07:00 and 23:30: run "python3 /mnt/aibrain/AIOS/Agent/ops.py due". Only if it exits 0, use the aibrain-curator skill with label CATCHUP and send me the digest. Otherwise send nothing.
```
```
Create a scheduled job "AI Brain weekly" every Sunday at 19:30: use the aibrain-curator skill with label WEEKLY. Send me the one line digest pointing to the Monday review draft.
```
```
Create a scheduled job "AI Brain health" every day at 09:00: run "python3 /mnt/aibrain/AIOS/Agent/ops.py health". If it exits 1, send me the issues in one short message. If it exits 0, send nothing.
```

Health gate for when the share drops (the health check lives on the share, so it cannot run while the share is down):

```
Write a gate for the health job: if /mnt/aibrain/AIOS/Agent/ops.py is missing, run "ls /mnt/aibrain > /dev/null" to trigger the automount and check again. If still missing, read last_success from ~/aibrain-history.git/curator-state.json. If it is more than 24 hours old, send me: "AI Brain: vault share not mounted, no curator run for N hours. Is the PC on?" Otherwise send nothing.
```

## 6. First test

With nothing edited in the vault for 10 minutes:

```
Use the aibrain-curator skill now with label MANUAL and send me the digest.
```

Expected in shadow mode: a digest on Telegram, a new log in `AIOS/Agent/Runs/`, and no change anywhere else. "A note changed in the last 10 minutes" means the quiet-period check is working; wait and retry.

## 7. Optional: voice notes

Hermes transcribes Telegram voice notes once a speech-to-text engine is installed.

```
hermes update
sudo apt install -y ffmpeg
hermes tools post-setup faster_whisper
hermes config set stt.provider local
hermes config set stt.local.model base
hermes config set stt.language ""        # or en, it, ... for a single language
```

To use Groq's cloud Whisper as the main engine, with the local model as automatic fallback, put your key in `~/.hermes/.env` (see `.env.example`), `chmod 600` it, then:

```
hermes config set stt.provider groq
hermes gateway restart
```

Recordings sent to a cloud engine leave your device; keep the local model if that matters to you. Teach the voice version of quick capture:

```
Standing rule: if a voice message starts with the word "note", treat its transcript like a "note:" message and save it to /mnt/aibrain/Inbox/ with "source: telegram-voice".
```

## Day to day

| You want to | Do this |
|---|---|
| Add a fact | Telegram: `note: Jane confirmed the launch date is 3 March` |
| Answer a question | Telegram: `Q-20260117-1 yes`, or tick it in the Review Queue |
| Ask about your work | Telegram: "What is open on the website relaunch?" |
| Undo the last run | Telegram: "undo the last curator run" |
| See what a run did | Open the newest note in `AIOS/Agent/Runs/` |
| Change mode | Edit `"mode"` in `config.json` and add a line to `mode_history` (see [rollout-playbook.md](rollout-playbook.md)) |
| See accuracy per task type | Telegram: "curator accuracy", or the weekly review |
| Promote one task type | Edit its entry in `"task_modes"` in `config.json` when the weekly review lists it as ready |

## If something goes wrong

- A run that breaks a safety rule is undone automatically. What it wrote is kept on the Pi in `~/aibrain-reverted/<date-time>/`.
- Full history: `git --git-dir ~/aibrain-history.git log --oneline | head -20`.
- Runs only happen while the PC is on; missed runs are caught up within 30 minutes of it coming back.

## It works? Star it

If you got this far and the curator is filing your notes, please [star the repository](https://github.com/fabiob77/ai-brain-curator). It is the simplest way to say thanks and it helps others find it.
