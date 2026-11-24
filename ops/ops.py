#!/usr/bin/env python3
"""AI Brain curator operations, run by the agent runtime (for example Hermes) on a Raspberry Pi.

Usage: python3 ops.py <command> [label]

  init            create the snapshot history (once)
  start <label>   pre-flight checks, snapshot, list changes since the last good run
  finish <label>  safety checks; save the run, or undo it if a check fails
  due             exit 0 if a skipped run needs catching up, else exit 1
  health          daily health check; exit 1 if something needs attention
  undo            undo the most recent curator run (the owner's and the recorder's changes are kept)
  status          print the saved state
  accuracy        accuracy per task type, current mode and promotion readiness (read only)

Labels: AM, PM, CATCHUP, WEEKLY. Output is JSON on stdout.
The vault's history lives on the Pi (default ~/aibrain-history.git), never inside the vault.

Environment: AIBRAIN_VAULT (default /mnt/aibrain), AIBRAIN_HISTORY, AIBRAIN_QUARANTINE.
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys

VAULT = os.environ.get("AIBRAIN_VAULT", "/mnt/aibrain")
GITDIR = os.path.expanduser(os.environ.get("AIBRAIN_HISTORY", "~/aibrain-history.git"))
QUARANTINE = os.path.expanduser(os.environ.get("AIBRAIN_QUARANTINE", "~/aibrain-reverted"))
CONFIG_PATH = os.environ.get("AIBRAIN_CONFIG", os.path.join(VAULT, "AIOS", "Agent", "curator", "config.json"))
STATE_PATH = os.path.join(GITDIR, "curator-state.json")
LOCK_PATH = os.path.join(GITDIR, "curator.lock")
LEDGER_PATH = os.path.join(VAULT, "AIOS", "Agent", "Accuracy Ledger.md")
RUNS_DIR = os.path.join(VAULT, "AIOS", "Agent", "Runs")
EXCLUDES = [".obsidian/", ".trash/", ".DS_Store", "Thumbs.db", "desktop.ini"]

DASHES = re.compile("[–—]")
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
LEDGER_LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) \| ([a-z-]+) \| (approved|rejected|corrected) \| ([^|]*?)\s*(?:\| (.*))?$")
TAGGED_LINE = re.compile(r"^- \[([a-z-]+(?:,\s*[a-z-]+)*)\]")
MODE_RANK = {"shadow": 0, "propose": 1, "assisted": 2, "autonomous": 3}
WIKILINK = re.compile(r"!?\[\[([^\]|#^]+)(?:[#^][^\]|]*)?(?:\|[^\]]*)?\]\]")


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def out(obj, code=0):
    print(json.dumps(obj, indent=2, ensure_ascii=True))
    sys.exit(code)


def git(*args, check=True):
    r = subprocess.run(
        ["git", f"--git-dir={GITDIR}", f"--work-tree={VAULT}", "-c", "core.quotepath=false", *args],
        cwd=VAULT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if check and r.returncode != 0:
        out({"ok": False, "error": f"git {' '.join(args[:2])} failed", "detail": r.stderr.strip()[-500:]}, 2)
    return r.stdout


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def effective_modes(cfg):
    """Mode per task type: the lower of the global mode (a ceiling) and the type's own mode.
    Unknown types default to propose."""
    ceiling = MODE_RANK.get(cfg["mode"], 0)
    modes = {}
    for task, mode in cfg.get("task_modes", {}).items():
        rank = min(ceiling, MODE_RANK.get(mode, 1))
        modes[task] = next(k for k, v in MODE_RANK.items() if v == rank)
    return modes


def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_PATH)


def parse_time(s):
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc) if s else None


def vault_mounted():
    return os.path.isdir(VAULT) and os.path.isfile(os.path.join(VAULT, "MOCs", "Home MOC.md"))


def status_entries():
    """Changes in the working tree versus HEAD, renames split into delete plus add."""
    raw = git("status", "--porcelain=v1", "-z", "-uall", "--no-renames")
    entries = []
    for item in raw.split("\0"):
        if not item:
            continue
        code, path = item[:2], item[3:]
        if "D" in code:
            kind = "deleted"
        elif code == "??" or "A" in code:
            kind = "added"
        else:
            kind = "modified"
        entries.append({"path": path, "change": kind})
    return entries


def changes_since_last_good():
    """Everything that differs from the last successful run, so a reverted or unfinished run
    never hides new notes from the next one. The curator's own run logs are left out."""
    git("add", "-A")
    raw = git("diff", "--cached", "--name-status", "-z", "--no-renames", "last-good")
    parts = [p for p in raw.split("\0") if p]
    kinds = {"A": "added", "D": "deleted"}
    entries = []
    for code, path in zip(parts[0::2], parts[1::2]):
        if path.startswith("AIOS/Agent/Runs/"):
            continue
        entries.append({"path": path, "change": kinds.get(code[0], "modified")})
    return entries


def newest_mtime():
    newest = 0.0
    for root, dirs, files in os.walk(VAULT):
        rel = os.path.relpath(root, VAULT).replace("\\", "/")
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        if rel.startswith("."):
            continue
        for name in files:
            try:
                newest = max(newest, os.path.getmtime(os.path.join(root, name)))
            except OSError:
                pass
    return newest


def is_protected(path, cfg):
    if any(path == p.rstrip("/") or path.startswith(p) for p in cfg["protected"]):
        return True
    if path.startswith("AIOS/") and any(path.endswith(s) for s in cfg.get("protected_suffixes", [])):
        return True
    return False


def is_external(path, cfg):
    """Paths other programs write to (a meeting recorder plugin): never blamed on the curator, never reverted."""
    return any(path.startswith(p) for p in cfg.get("external_writers", []))


def external_excludes(cfg):
    return [f":(exclude){p.rstrip('/')}" for p in cfg.get("external_writers", [])]


def note_names():
    names = set()
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), VAULT).replace("\\", "/")
            names.add(name.lower())
            names.add(rel.lower())
            if name.endswith(".md"):
                names.add(name[:-3].lower())
                names.add(rel[:-3].lower())
    return names


def link_targets(text):
    return {m.group(1).strip() for m in WIKILINK.finditer(text)}


def link_ok(target, names):
    t = target.lower().replace("\\", "/")
    return t in names or (t + ".md") in names or t.split("/")[-1] in names


def read_text(path):
    with open(os.path.join(VAULT, path), encoding="utf-8", errors="replace") as f:
        return f.read()


def added_lines(path):
    diff = git("diff", "-U0", "pre-run", "--", path)
    return [l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]


def frontmatter_ok(text):
    if not text.startswith("---"):
        return True
    end = text.find("\n---", 3)
    if end == -1:
        return False
    for line in text[3:end].strip("\n").splitlines():
        if line.strip() and not line.startswith((" ", "-", "#")) and ":" not in line:
            return False
    return True


# ---------------------------------------------------------------- commands

def cmd_init():
    if not vault_mounted():
        out({"ok": False, "error": f"vault not found at {VAULT}"}, 1)
    if os.path.isdir(GITDIR):
        out({"ok": True, "note": "history already exists", "git_dir": GITDIR})
    subprocess.run(["git", "init", "--quiet", "--bare", GITDIR], check=True)
    for key, value in [("core.bare", "false"), ("core.worktree", VAULT), ("core.filemode", "false"),
                       ("core.autocrlf", "false"), ("core.quotepath", "false"),
                       ("user.name", "AI Brain curator"), ("user.email", "curator@aibrain.local")]:
        subprocess.run(["git", f"--git-dir={GITDIR}", "config", key, value], check=True)
    os.makedirs(os.path.join(GITDIR, "info"), exist_ok=True)
    with open(os.path.join(GITDIR, "info", "exclude"), "w", encoding="utf-8") as f:
        f.write("\n".join(EXCLUDES) + "\n")
    git("add", "-A")
    git("commit", "--quiet", "-m", "baseline before curator")
    git("tag", "-f", "last-good")
    save_state({"initialised_at": iso(now()), "last_success": iso(now()), "last_result": "baseline"})
    out({"ok": True, "git_dir": GITDIR, "files": len(git("ls-files").splitlines())})


def cmd_start(label):
    cfg = load_config()
    state = load_state()
    t = now()
    state["last_attempt"] = iso(t)

    def skip(reason):
        state["last_skip"] = iso(t)
        state["last_skip_reason"] = reason
        save_state(state)
        out({"ok": False, "skip": True, "reason": reason}, 1)

    if not vault_mounted():
        skip(f"vault not mounted at {VAULT} (is the PC on?)")
    if os.path.exists(LOCK_PATH):
        age_h = (t.timestamp() - os.path.getmtime(LOCK_PATH)) / 3600
        if age_h < cfg["stale_lock_hours"]:
            skip("another curator run is still in progress")
        os.remove(LOCK_PATH)
    quiet = cfg["quiet_minutes"] * 60
    if t.timestamp() - newest_mtime() < quiet:
        skip(f"a note changed in the last {cfg['quiet_minutes']} minutes (recorder syncing or owner editing)")

    pending = status_entries()
    changes = changes_since_last_good()
    if pending:
        git("commit", "--quiet", "-m", f"pre-run {label} {iso(t)}: {len(pending)} changes from the owner and the recorder")
    git("tag", "-f", "pre-run")
    with open(LOCK_PATH, "w", encoding="utf-8") as f:
        f.write(label)
    state.update({"running": label, "run_started": iso(t)})
    save_state(state)
    out({"ok": True, "label": label, "mode": cfg["mode"], "task_modes": effective_modes(cfg),
         "since": state.get("last_success"), "changes": changes, "count": len(changes), "log_path": new_log_path(label)})


def new_log_path(label):
    """A run log path no earlier run has used: date, local time and label, plus a number if needed."""
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H%M")
    base = f"AIOS/Agent/Runs/{stamp} {label}"
    path, n = f"{base}.md", 2
    while os.path.exists(os.path.join(VAULT, path)):
        path, n = f"{base} {n}.md", n + 1
    return path


def check_run(cfg):
    failures = []
    entries = status_entries()
    entries = [e for e in entries if not is_external(e["path"], cfg)]
    deleted = [e["path"] for e in entries if e["change"] == "deleted"]
    added = [e["path"] for e in entries if e["change"] == "added"]
    added_names = {os.path.basename(p): p for p in added}
    counted = [e for e in entries if not e["path"].startswith("AIOS/Agent/Runs/")]

    for e in entries:
        p = e["path"]
        if is_protected(p, cfg):
            failures.append(f"protected path changed: {p}")
        if cfg["mode"] == "shadow" and not any(p == a or p.startswith(a) for a in cfg["shadow_allowed"]):
            failures.append(f"shadow mode allows no change to: {p}")
    modes = effective_modes(cfg)
    if "create-note" in modes and MODE_RANK[modes["create-note"]] < MODE_RANK["assisted"]:
        free = ("AIOS/Agent/", "Daily/")
        deleted_names = {os.path.basename(p) for p in deleted}
        approved = approved_queue_text()
        for p in added:
            stem = os.path.basename(p)[:-3].lower() if p.endswith(".md") else ""
            if stem and stem in approved:
                continue  # applying a Review Queue item the owner said yes to
            if p.endswith(".md") and not p.startswith(free) and os.path.basename(p) not in deleted_names:
                failures.append(f"new note created while create-note is {modes['create-note']}: {p}")
    for p in deleted:
        moved_to = added_names.get(os.path.basename(p))
        if not moved_to or os.path.dirname(p) + ("/" if os.path.dirname(p) else "") not in cfg["move_from"]:
            failures.append(f"note deleted: {p}")
    if len(counted) > cfg["max_changed_files"]:
        failures.append(f"{len(counted)} files changed, limit is {cfg['max_changed_files']}")

    names = note_names()
    for e in entries:
        p = e["path"]
        if e["change"] == "deleted" or not p.endswith(".md"):
            continue
        text = read_text(p)
        new_text = "\n".join(added_lines(p)) if e["change"] == "modified" else text
        if DASHES.search(new_text):
            failures.append(f"em or en dash added in {p}")
        if EMOJI.search(new_text):
            failures.append(f"emoji added in {p}")
        if not frontmatter_ok(text):
            failures.append(f"frontmatter broken in {p}")
        before = set()
        if e["change"] == "modified":
            before = link_targets(git("show", f"pre-run:{p}", check=False))
        if p.startswith("AIOS/Agent/Runs/") or p == "AIOS/Agent/Review Queue.md":
            continue  # logs and proposals may name notes that do not exist yet
        for target in link_targets(text) - before:
            if not link_ok(target, names):
                failures.append(f"new broken link [[{target}]] in {p}")
    return failures, entries


def approved_queue_text():
    """Lower-cased text of the answered Review Queue items the owner did not say no to. A new note whose
    name appears there is the curator applying an approved proposal."""
    try:
        text = read_text("AIOS/Agent/Review Queue.md")
    except OSError:
        return ""
    answered = text.split("## Answered", 1)[1] if "## Answered" in text else ""
    keep = [l for l in answered.splitlines() if l.startswith("- ") and not l.lower().startswith("- no ")]
    return "\n".join(keep).lower()


def cmd_finish(label):
    cfg = load_config()
    state = load_state()
    if not os.path.exists(LOCK_PATH):
        out({"ok": False, "error": "no run in progress; call start first"}, 2)
    failures, entries = check_run(cfg)
    t = now()
    if failures:
        reverted = revert_to_pre_run(cfg, entries)
        state.update({"last_result": "reverted", "last_failure": iso(t), "last_failures": failures})
        state.pop("running", None)
        save_state(state)
        os.remove(LOCK_PATH)
        out({"ok": False, "reverted": True, "failures": failures, "quarantined": reverted}, 1)
    # Recorder files that arrived during the run stay unstaged, so the next run sees them as new.
    git("add", "-A", "--", ".", *external_excludes(cfg))
    if entries:
        git("commit", "--quiet", "-m", f"curator {label} {iso(t)} ({cfg['mode']}): {len(entries)} files")
    git("tag", "-f", "last-good")
    state.update({"last_success": iso(t), "last_result": "saved", "last_label": label,
                  "last_changed": [e["path"] for e in entries]})
    state.pop("running", None)
    save_state(state)
    os.remove(LOCK_PATH)
    out({"ok": True, "label": label, "mode": cfg["mode"], "changed": entries, "count": len(entries)})


def revert_to_pre_run(cfg, entries):
    """Restore the vault to the pre-run snapshot. Nothing is lost: the current version of every
    changed file is copied to the quarantine folder on the Pi first, and new files are moved there."""
    stamp = os.path.join(QUARANTINE, now().strftime("%Y%m%d-%H%M%S"))
    kept = []
    for e in entries:
        src = os.path.join(VAULT, e["path"])
        if e["change"] == "deleted" or not os.path.isfile(src):
            continue
        dest = os.path.join(stamp, e["path"])
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if e["change"] == "added":
            shutil.move(src, dest)
        else:
            shutil.copy2(src, dest)
        kept.append(e["path"])
    git("checkout", "pre-run", "--", ".", *external_excludes(cfg))
    return {"folder": stamp, "files": kept}


def cmd_due():
    state = load_state()
    skip, success = parse_time(state.get("last_skip")), parse_time(state.get("last_success"))
    if skip and (not success or skip > success) and not os.path.exists(LOCK_PATH):
        out({"due": True, "skipped_at": state["last_skip"], "reason": state.get("last_skip_reason")})
    out({"due": False}, 1)


def cmd_health():
    cfg = load_config() if vault_mounted() else {"alert_after_hours": 24}
    state = load_state()
    issues = []
    if not vault_mounted():
        issues.append(f"vault not mounted at {VAULT}")
    success = parse_time(state.get("last_success"))
    hours = (now() - success).total_seconds() / 3600 if success else None
    if hours is None or hours > cfg["alert_after_hours"]:
        issues.append(f"no successful curator run for {round(hours) if hours else 'ever'} hours")
    if state.get("last_result") == "reverted":
        issues.append("the last run was undone by a safety check: " + "; ".join(state.get("last_failures", [])[:3]))
    recorder = None
    state_file = cfg.get("recorder_state_file")
    if state_file:
        # Optional: a recorder plugin that keeps its sync state in JSON, e.g. {"state": {"lastSyncStatus": "success"}}
        try:
            with open(os.path.join(VAULT, state_file), encoding="utf-8") as f:
                rs = json.load(f).get("state", {})
            recorder = {"last_success": rs.get("lastSuccessfulSyncAt"), "status": rs.get("lastSyncStatus")}
            if rs.get("lastSyncStatus") not in (None, "success"):
                issues.append(f"recorder sync last status: {rs.get('lastSyncStatus')}")
        except (OSError, ValueError):
            pass
    free_gb = round(shutil.disk_usage(os.path.dirname(GITDIR) or "/").free / 1e9, 1)
    if free_gb < 1:
        issues.append(f"Pi disk nearly full: {free_gb} GB free")
    out({"ok": not issues, "issues": issues, "last_success": state.get("last_success"),
         "recorder_sync": recorder, "pi_free_gb": free_gb}, 0 if not issues else 1)


def cmd_undo():
    if os.path.exists(LOCK_PATH):
        out({"ok": False, "error": "a run is in progress"}, 1)
    line = git("log", "-1", "--format=%H %s", "--grep=^curator ").strip()
    if not line:
        out({"ok": False, "error": "no curator run to undo"}, 1)
    sha, subject = line.split(" ", 1)
    git("revert", "--no-edit", sha)
    git("tag", "-f", "last-good")
    out({"ok": True, "undone": subject})


def read_ledger():
    entries = []
    try:
        with open(LEDGER_PATH, encoding="utf-8") as f:
            for line in f:
                m = LEDGER_LINE.match(line.rstrip())
                if m:
                    entries.append({"date": m.group(1), "task": m.group(2), "verdict": m.group(3),
                                    "ref": m.group(4).strip(), "note": (m.group(5) or "").strip()})
    except OSError:
        pass
    return entries


def count_writes(since):
    """Changes the curator made directly, from the '## Changed' section of each run log on or after
    `since`. One tag on a line is one write; a line may carry several tags."""
    writes, untagged = {}, 0
    if not os.path.isdir(RUNS_DIR):
        return writes, untagged
    for name in sorted(os.listdir(RUNS_DIR)):
        if not name.endswith(".md") or name[:10] < since:
            continue
        in_changed = False
        with open(os.path.join(RUNS_DIR, name), encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip()
                if line.startswith("## "):
                    in_changed = line.strip() == "## Changed"
                    continue
                if not in_changed or not line.startswith("- "):
                    continue
                m = TAGGED_LINE.match(line)
                if not m:
                    untagged += 1
                    continue
                for task in (t.strip() for t in m.group(1).split(",")):
                    writes[task] = writes.get(task, 0) + 1
    return writes, untagged


def cmd_accuracy():
    cfg = load_config()
    a = cfg.get("autonomy", {})
    tracking = a.get("tracking_since", "2000-01-01")
    window = a.get("window_days", 60)
    start = max(tracking, (dt.date.today() - dt.timedelta(days=window)).isoformat())
    modes = effective_modes(cfg)
    ledger = read_ledger()
    writes, untagged = count_writes(start)
    tasks = list(cfg.get("task_modes", {}))
    unknown = sorted({e["task"] for e in ledger} - set(tasks)) + sorted(set(writes) - set(tasks))
    report = {}
    for task in tasks:
        cur = [e for e in ledger if e["task"] == task and e["date"] >= start]
        hist = [e for e in ledger if e["task"] == task and e["date"] < tracking]
        prop = [e for e in cur if e["ref"].startswith("Q-")]
        approved = sum(e["verdict"] == "approved" for e in prop)
        reviewed = len(prop)
        w = writes.get(task, 0)
        w_bad = sum(e["verdict"] != "approved" for e in cur if not e["ref"].startswith("Q-"))
        right = approved + max(w - w_bad, 0)
        total = reviewed + max(w, w_bad)
        acc = round(right / total, 3) if total else None
        mode = cfg["task_modes"][task]
        r = {"mode": mode, "effective_mode": modes[task], "proposals_reviewed": reviewed,
             "proposals_approved": approved, "writes": w, "writes_corrected": w_bad,
             "right": right, "total": total, "accuracy": acc,
             "history": {"approved": sum(e["verdict"] == "approved" for e in hist), "not_right": sum(e["verdict"] != "approved" for e in hist)}}
        if mode == "propose":
            need, bar, nxt = a.get("promote_min_reviewed", 8), a.get("promote_min_accuracy", 0.9), "assisted"
            ready = reviewed >= need and approved / reviewed >= bar if reviewed else False
            r["next_mode"] = nxt
            r["promotion"] = f"{approved} of {reviewed} approved; needs {need} reviewed at {int(bar * 100)}%"
        elif mode == "assisted":
            need, bar, nxt = a.get("autonomous_min_total", 20), a.get("autonomous_min_accuracy", 0.95), "autonomous"
            ready = total >= need and acc is not None and acc >= bar
            r["next_mode"] = nxt
            r["promotion"] = f"{right} of {total} right; needs {need} at {int(bar * 100)}%"
        else:
            ready = False
        r["ready_to_promote"] = bool(ready)
        r["consider_demotion"] = bool(mode != "propose" and total >= a.get("demote_min_total", 5)
                                      and acc is not None and acc < a.get("demote_below", 0.8))
        report[task] = r
    out({"ok": True, "since": start, "tracking_since": tracking, "global_mode": cfg["mode"],
         "tasks": report,
         "ready_to_promote": [t for t, r in report.items() if r["ready_to_promote"]],
         "consider_demotion": [t for t, r in report.items() if r["consider_demotion"]],
         "untagged_changes": untagged, "unknown_task_types": unknown})


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    cmd, label = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "MANUAL").upper()
    if cmd not in ("init", "accuracy") and not os.path.isdir(GITDIR):
        out({"ok": False, "error": f"no history at {GITDIR}; run: python3 ops.py init"}, 2)
    if cmd == "init":
        cmd_init()
    elif cmd == "start":
        cmd_start(label)
    elif cmd == "finish":
        cmd_finish(label)
    elif cmd == "due":
        cmd_due()
    elif cmd == "health":
        cmd_health()
    elif cmd == "undo":
        cmd_undo()
    elif cmd == "status":
        out(load_state())
    elif cmd == "accuracy":
        cmd_accuracy()
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
