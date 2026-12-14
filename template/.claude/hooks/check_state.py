#!/usr/bin/env python3
"""Stop hook: remind once when source changed but the docs didn't.

Classifies changed paths into source and docs, then emits at most ONE Stop-blocking
reminder:
  - in a reviewed repository, uncommitted source changes on the default branch: that
    branch is not edited directly, so the work belongs on a task branch;
  - uncommitted source changes without an uncommitted docs change;
  - committed source on a non-default branch, since it left the default branch, that no
    committed docs change accompanies.
The repository kind comes from the "Repository kind:" line of AGENTS.md. No line means
direct. In a direct repository, work happens on the default branch, so edits there get
only the docs reminder.

Handoffs are written only when work stops unfinished or moves to another assistant, so
this hook never asks for one. Handoffs, docs/BACKLOG.md and docs/history/ are not docs.

Each reminder fires at most once per session and HEAD (the default-branch block once per
session, HEAD and set of changed files), so an ordinary question-and-answer turn is not
blocked again.

Inspects the worktree the session is in (payload "cwd"), not only CLAUDE_PROJECT_DIR.
Fails open: malformed payloads, git errors and anything unexpected -> exit 0, no output.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hooklib as hl  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# --- Config: adjust per project ---------------------------------------------
SOURCE_SUFFIXES = (".py",)            # {{ file extensions that count as source }}
SOURCE_PREFIXES = ()                  # {{ e.g. ("templates/", "static/", "migrations/") }}
IGNORE_PREFIXES = (".claude/",)       # harness config never counts as source
DOC_PATHS = ("docs/", "AGENTS.md", "CLAUDE.md")
NOT_DOCS = ("docs/BACKLOG.md", "docs/history/")   # parking lot and archives aren't docs
# -----------------------------------------------------------------------------


def classify(paths):
    """(source paths, docs changed?). Handoffs and NOT_DOCS count as neither."""
    source, docs = [], False
    for path in paths:
        if not path or path.startswith(hl.HANDOFF_DIR) or path.startswith(NOT_DOCS):
            continue
        if path.startswith(DOC_PATHS):
            docs = True
        elif path.startswith(IGNORE_PREFIXES):
            continue
        elif path.endswith(SOURCE_SUFFIXES) or (
                SOURCE_PREFIXES and path.startswith(SOURCE_PREFIXES)):
            source.append(path)
    return source, docs


def uncommitted(root):
    """Changed paths relative to the project dir, or None if git failed."""
    code, out, _ = hl.git(root, "status", "--porcelain", "-z", "--untracked-files=all", "--", ".")
    _, prefix, _ = hl.git(root, "rev-parse", "--show-prefix")
    if code:
        return None
    prefix, paths, fields, i = prefix.strip(), [], out.split("\0"), 0
    while i < len(fields):
        entry = fields[i]
        i += 1
        if len(entry) < 4:
            continue
        xy, path = entry[:2], entry[3:]
        if "R" in xy or "C" in xy:
            i += 1                        # -z puts the original path in the next field
        if prefix and path.startswith(prefix):
            path = path[len(prefix):]
        paths.append(path)
    return paths


def committed_since(root, rev):
    code, out, _ = hl.git(root, "diff", "--name-only", "--relative", "-z", rev, "HEAD", "--", ".")
    return [p for p in out.split("\0") if p] if code == 0 else []


def shown(paths):
    text = ", ".join(paths[:8])
    return text + (f", +{len(paths) - 8} more" if len(paths) > 8 else "")


def block(reason):
    print(json.dumps({"decision": "block", "reason": reason}))
    sys.exit(0)


DOCS_MSG = ("Run /update-docs, or edit the doc whose Scope covers these files and bump its "
            "'Last verified' line. If no update is warranted, say so briefly, then stop.")


def main():
    payload = hl.read_payload()
    if payload is None or payload.get("stop_hook_active"):
        sys.exit(0)
    root = hl.project_root(payload)
    ok, _ = hl.in_work_tree(root)
    if not ok:
        sys.exit(0)
    session = str(payload.get("session_id", ""))
    _, head, _ = hl.git(root, "rev-parse", "HEAD")
    head = head.strip() or "unborn"
    branch, how = hl.current_branch(root)
    defaults = hl.default_branch_names(root)

    paths = uncommitted(root)
    if paths is None:
        sys.exit(0)
    src, docs = classify(paths)

    if src:
        if how == "branch" and branch in defaults and hl.repo_kind(root) == "reviewed":
            if hl.first_time(root, f"main|{session}|{head}|{sorted(src)}"):
                block(f"Session-end check: source changed on '{branch}' ({shown(src)}). "
                      f"'{branch}' is not edited directly in this reviewed repository: move "
                      "this work to a task branch in its own worktree "
                      "(for example, fix/status-check). If this is deliberate, say so, "
                      "then stop.")
            sys.exit(0)
        if not docs and hl.first_time(root, f"docs|{session}|{head}"):
            block(f"Session-end check: source changed ({shown(src)}), but the docs did not. "
                  + DOCS_MSG)
        sys.exit(0)

    # No uncommitted source: check what this branch committed since it left the default branch.
    if not branch or branch in defaults:
        sys.exit(0)
    base = hl.branch_base(root, defaults)
    if not base:
        sys.exit(0)
    src_c, docs_c = classify(committed_since(root, base))
    if src_c and not docs_c and hl.first_time(root, f"committed|{session}|{head}"):
        block(f"Session-end check: this branch's commits change source ({shown(src_c)}), "
              "but none of them change the docs. " + DOCS_MSG)
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        pass
    sys.exit(0)
