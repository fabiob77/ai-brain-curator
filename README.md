<p align="center"><img src="docs/images/banner.png" alt="AI Brain Curator: an AI agent that keeps your Obsidian vault filed, linked and current" width="100%"></p>

<p align="center">
<a href="https://github.com/fabiob77/ai-brain-curator/stargazers"><img src="https://img.shields.io/github/stars/fabiob77/ai-brain-curator?style=for-the-badge&color=5EEAD4&labelColor=0B1020" alt="GitHub stars"></a>
<img src="https://img.shields.io/badge/licence-MIT-A78BFA?style=for-the-badge&labelColor=0B1020" alt="MIT licence">
<img src="https://img.shields.io/badge/python-3.8%2B%20zero%20deps-FBBF24?style=for-the-badge&labelColor=0B1020" alt="Python 3.8+, zero dependencies">
<img src="https://img.shields.io/badge/model-Claude-5EEAD4?style=for-the-badge&labelColor=0B1020" alt="Model: Claude">
</p>

# AI Brain Curator

An AI agent that keeps an Obsidian vault filed, linked and up to date on its own, rolled out like a product: shadow mode first, measured accuracy, hard guardrails, then graduated autonomy.

> **If this is useful to you, please ⭐ star the repository.** It is free, takes one click, and helps other people find it.

<p align="center"><img src="docs/images/architecture.png" alt="Architecture: recorder, Obsidian vault, shared folder, agent runtime, Claude, Telegram, with guardrails" width="100%"></p>

Twice a day the curator reads what changed in the vault (new meetings, notes, saved articles, quick captures from Telegram), works out which project, person and decision each item belongs to, updates those notes, tracks action items, adds links and sends a short digest on Telegram. Every correction you give becomes a rule it reads on the next run.

## Results from shadow mode

| Week one, shadow mode | Result |
|---|---|
| Runs | 12, no safety undo |
| Proposals right | 7 of 8 (88%) |
| The miss | An action assigned to the wrong person. It became a permanent rule |
| Decision | Below the nine-in-ten bar, so shadow mode was extended. Assisted mode started after three weeks |

## Guardrails

<p align="center"><img src="docs/images/guardrails.png" alt="Guardrails" width="420"> <img src="docs/images/rollout.png" alt="Rollout: shadow, assisted, autonomous" width="420"></p>


- **Three modes** (`shadow`, `assisted`, `autonomous`) in a config file the agent cannot edit.
- **Autonomy per task type**: each kind of task (filing a meeting, extracting actions, creating a note) stays plan-only until its own record earns write access. `ops.py accuracy` reports accuracy per type and which types are ready; promotion stays your call.
- **Protected paths**: your profile, app settings, the recorder's own notes, the skill and the ops script.
- **No deletions, additive edits only.** Your prose is never rewritten, and your edits always win.
- **Snapshot before and after every run** in a git history outside the vault, with one-command undo.
- **Checks outside the model** after every run: protected paths, deletions, frontmatter, new broken links, house style, at most 25 changed notes. Any failure restores the snapshot and alerts you.
- **Confidential notes are never quoted** in chat.
- **Catch-up and health check**: a missed run is made up when the PC is back, and you are alerted after 24 hours with no successful run.

## What is in this repository

| Path | What |
|---|---|
| [`curator/SKILL.md`](curator/SKILL.md) | The procedure the agent follows on every run |
| [`curator/config.example.json`](curator/config.example.json) | Mode, limits, protected paths |
| [`curator/curator-rules.example.md`](curator/curator-rules.example.md) | Example of the rules file the agent learns into |
| [`ops/ops.py`](ops/ops.py) | Pre-flight checks, snapshots, safety checks, undo, catch-up, health check and accuracy per task type. Python standard library and git only |
| [`template-vault/`](template-vault/) | A starter vault with fictional projects, people and one recorded meeting |
| [`docs/architecture.md`](docs/architecture.md) | How the parts fit together |
| [`docs/setup.md`](docs/setup.md) | Step by step setup on a Raspberry Pi |
| [`docs/rollout-playbook.md`](docs/rollout-playbook.md) | Shadow, assisted, autonomous: exit criteria and scorecard |
| [`docs/lessons-learned.md`](docs/lessons-learned.md) | What went wrong and what changed because of it |

## Quick start

1. Copy `template-vault/` and open it in Obsidian (or use your own vault).
2. Copy the curator files into `AIOS/Agent/` as listed in [docs/setup.md](docs/setup.md).
3. On the Pi, mount the vault at `/mnt/aibrain` and run `python3 /mnt/aibrain/AIOS/Agent/ops.py init`.
4. Load `curator/` as a skill in your agent runtime, with Claude as the model.
5. Create the scheduled jobs and run a first manual test in shadow mode.

## Requirements

- Obsidian
- A Raspberry Pi (or any always-on Linux virtual machine) with Python 3.8+ and git
- An agent runtime that can run skills on a schedule, read and write files, run shell commands and message you. The docs use [Hermes](https://github.com/NousResearch/hermes-agent) with Telegram
- Claude as the model
- Optional: a meeting recorder like [Pocket AI](https://heypocket.com/) with an Obsidian sync plugin; a speech-to-text engine for voice notes . If you want the referral for the Pocket AI send me a message on Linkedin :)

## Why this exists

Most AI agents are built like demos: give the model access and hope. This one was built like a product launch, because the questions are the same ones every company deploying agents has to answer: what can it touch, how do you know it is right, and how do you undo it when it is not.

## More skills

Standalone skills built from the same project, for any Obsidian vault or agent (no Raspberry Pi or Hermes needed), are on [Agensi](https://www.agensi.io/r/FABIOB):

- **Obsidian Vault Health Check** (free): finds broken links, orphan notes, duplicates and stale projects, and fixes only what you approve
- **Obsidian Second Brain Pack**: meeting notes from transcripts, digests for saved articles, vault health check and an automatic weekly review
- **Agent Rollout Kit**: shadow mode, per-task accuracy and promote, hold or demote advice for any AI agent

They install into Claude Code, Cursor, Copilot and other agents that read SKILL.md files.

## Support the project

If AI Brain Curator saved you time or gave you ideas:

- ⭐ **Star the repository**, so more people find it
- 🐛 Open an issue when something breaks, or share how you adapted it
- 🔁 Share it with someone who is building their own agent

## Licence

MIT. Everything in `template-vault/` is fictional.
