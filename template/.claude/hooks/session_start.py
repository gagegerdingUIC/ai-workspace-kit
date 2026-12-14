#!/usr/bin/env python3
"""SessionStart hook: orient every session from the repository kind and this branch's handoff.

stdout from a SessionStart hook is added to the model's context (Claude Code keeps at
most 10,000 characters of it, so the output is budgeted). On the default branch it states
the rule for the repository kind (the "Repository kind:" line of AGENTS.md; no line means
direct). On another branch it shows the branch's handoff
(docs/handoffs/<branch with "/" -> "--">.md) if one exists. Handoffs are written only
when work stops unfinished or moves to another assistant. In a "direct, from a worktree"
repository, the root checkout gets a note that agents do not work there, and a branch gets
a note on how to push. A short git status follows.
Output depends on how the session started (payload "source": startup | resume | clear |
compact):
  - startup/clear: full state (branch note or handoff + git status)
  - resume: light re-orientation (git status only — the conversation has context)
  - compact: re-ground after compaction (constraints reminder + branch note or handoff +
    git status, because only the root instruction file is re-injected automatically)
Outside a git work tree (a no-git project) it shows docs/handoffs/current.md instead.
For every source, the output starts with a one-line warning when the session runs the
hooks of a root checkout that lacks hook commits from the session's worktree. The Claude
Code desktop app runs a worktree session's hooks and settings from the root checkout.

Fails open: any error -> exit 0. Orientation must never wedge a session.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hooklib as hl  # noqa: E402

# Windows pipes default to cp1252 — a single "→" in a handoff would otherwise raise
# UnicodeEncodeError and silently blank the whole injection.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# --- Config ------------------------------------------------------------------
HANDOFF_BUDGET = 7000        # characters of handoff shown; the rest stays in the file
STATUS_LINES = 40            # lines of git status shown
NOGIT_HANDOFF = os.path.join("docs", "handoffs", "current.md")
# -----------------------------------------------------------------------------


def show_handoff(path, rel, label):
    text = hl.read_text(path).strip()
    print(f"=== {rel} ({label}) ===")
    print(hl.clip(text, HANDOFF_BUDGET, f"... (truncated; read {rel} for the rest)"))


def status_block(root):
    code, out, _ = hl.git(root, "status", "-sb")
    lines = out.rstrip().splitlines() if code == 0 else []
    if len(lines) > STATUS_LINES:
        lines = lines[:STATUS_LINES] + [f"... {len(lines) - STATUS_LINES} more lines (run git status)"]
    return "\n".join(lines)


def stale_hooks_warning(missing):
    """One line: the root checkout runs this session's hooks but lacks these commits."""
    n = len(missing)
    lacks, them = (("1 commit from this worktree that changes", "that commit is") if n == 1
                   else (f"{n} commits from this worktree that change", "those commits are"))
    return (f"[session_start] Warning: this session runs the hooks and settings of the root "
            f"checkout {os.path.normpath(hl.start_dir())}, not those of this worktree. The "
            f"root checkout lacks {lacks} {' or '.join(hl.HOOK_PATHS)} (newest {missing[0]}). "
            f"Tell the user to run git pull --ff-only in the root checkout once {them} on the "
            "remote default branch.")


def main():
    payload = hl.read_payload() or {}
    source = payload.get("source", "startup")
    root = hl.project_root(payload)

    missing = hl.missing_hook_commits(root)
    if missing:
        print(stale_hooks_warning(missing))

    ok, why = hl.in_work_tree(root)
    if not ok:
        nogit = os.path.join(root, NOGIT_HANDOFF)
        if source != "resume" and os.path.isfile(nogit):
            show_handoff(nogit, NOGIT_HANDOFF.replace("\\", "/"), "this project's handoff")
        elif source != "resume" and "not a git repository" not in why:
            print(f"[session_start] git could not read this folder: {why}")
        return

    status = status_block(root)
    if source == "resume":
        if status:
            print("=== git status -sb ===")
            print(status)
        return

    if source == "compact":
        print("[session_start] Context was compacted. The hard constraints and session "
              "protocol in AGENTS.md still apply in full. Current working state below.")

    branch, how = hl.current_branch(root)
    if how == "detached":
        print("[session_start] Detached HEAD: no branch handoff applies.")
    elif how == "branch" and branch in hl.default_branch_names(root):
        if hl.repo_kind(root) == "reviewed":
            print("[session_start] Reviewed repository: agent work belongs on a task branch "
                  f"in its own worktree; '{branch}' is never edited directly.")
        elif hl.from_worktree(root) and not hl.in_linked_worktree(root):
            print(f"[session_start] Direct repository, from a worktree. This is the root "
                  f"checkout on '{branch}': agents do not edit or pull here, and the user "
                  "updates it. To change files, ask the user to start a session with Worktree "
                  "turned on. See the Session protocol in AGENTS.md.")
        else:
            print(f"[session_start] Direct repository: work on '{branch}' lands here after "
                  "the checks pass. See the Session protocol in AGENTS.md.")
    else:
        rel = hl.handoff_rel(branch)
        path = os.path.join(root, rel)
        label = "this branch's handoff" + (" (rebase in progress)" if how == "rebase" else "")
        if os.path.isfile(path):
            show_handoff(path, rel, label)
        else:
            print(f"[session_start] No handoff for branch '{branch}'. Write one from "
                  "docs/handoffs/TEMPLATE.md only if this work stops unfinished or moves "
                  "to another assistant.")
        if hl.from_worktree(root):
            target = hl.default_branch_names(root)[0]
            print(f"[session_start] Direct repository, from a worktree: when the checks pass, "
                  f"rebase on origin/{target} and push with git push origin HEAD:{target}. "
                  "If this branch has an open pull request, push to its own branch instead.")
    if status:
        print("=== git status -sb ===")
        print(status)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
