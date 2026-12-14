#!/usr/bin/env python3
"""Stop hook, NO-GIT variant: remind when source changed but the docs didn't.

For projects that deliberately aren't git repos (e.g. OneDrive/Dropbox-synced folders,
where git metadata gets corrupted by sync). Instead of git status this compares file
modification times: if the newest source file is newer than the newest doc, emit ONE
Stop-blocking reminder. Self-clears the moment /update-docs (or any doc edit) touches a
doc. Without branches there is one handoff file, docs/handoffs/current.md. Write it only
when work stops unfinished or moves to another assistant. It is not a docs update, and
this hook never asks for it.

To use: replace check_state.py's contents with this file (keep the name check_state.py
so settings.json needs no change), and use dates instead of git hashes in the docs'
'Last verified' headers.

Fails open: any error -> exit 0.
"""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# --- Config: adjust per project ----------------------------------------------
SOURCE_DIRS = ("src",)                # {{ dirs whose files count as source }}
SOURCE_SUFFIXES = (".py",)            # {{ extensions that count as source }}
SKIP_DIRS = {"__pycache__", ".venv", "node_modules", ".claude"}
DOC_TARGETS = ("docs", "AGENTS.md", "CLAUDE.md")
NOT_DOCS = ("docs/handoffs/", "docs/history/", "docs/BACKLOG.md")   # not docs updates
# ------------------------------------------------------------------------------


def newest(root, targets, suffixes=None, exclude=()):
    """(mtime, relpath) of the newest matching file among targets (files or dirs).
    `exclude` holds project-relative path prefixes (forward slashes) to ignore."""
    best, best_path = 0.0, ""
    for t in targets:
        p = os.path.join(root, t)
        if os.path.isfile(p):
            try:
                m = os.path.getmtime(p)
            except OSError:
                continue
            if m > best:
                best, best_path = m, t
        elif os.path.isdir(p):
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
                for f in filenames:
                    if suffixes and not f.endswith(suffixes):
                        continue
                    fp = os.path.join(dirpath, f)
                    rel = os.path.relpath(fp, root).replace("\\", "/")
                    if rel.startswith(exclude):
                        continue
                    try:
                        m = os.path.getmtime(fp)
                    except OSError:
                        continue
                    if m > best:
                        best, best_path = m, rel
    return best, best_path


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    if payload.get("stop_hook_active"):
        sys.exit(0)

    root = os.environ.get("CLAUDE_PROJECT_DIR", ".")
    src_m, src_p = newest(root, SOURCE_DIRS, SOURCE_SUFFIXES)
    if not src_m:
        sys.exit(0)
    docs_m, _ = newest(root, DOC_TARGETS, exclude=NOT_DOCS)
    if src_m <= docs_m:
        sys.exit(0)

    reason = (
        f"Session-end check: source changed (newest: {src_p}) more recently than the docs. "
        "Run /update-docs, or edit the covering doc and bump its 'Last verified' date. "
        "If no update is warranted, say so briefly, then stop."
    )
    print(json.dumps({"decision": "block", "reason": reason}))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        pass
    sys.exit(0)
