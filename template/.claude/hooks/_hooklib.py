"""Shared helpers for the session hooks. Standard library only; imported by
session_start.py and check_state.py (Python puts this directory first on sys.path when a
hook runs as `python .claude/hooks/<hook>.py`).

Design rules: never raise into a hook, never take git's optional index lock, decode git
output as UTF-8 regardless of the console code page, and keep paths unquoted.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time

DEFAULT_BRANCH_NAMES = ("main", "master")   # plus whatever origin/HEAD points at
HANDOFF_DIR = "docs/handoffs/"
MARKER_MAX_AGE_S = 7 * 24 * 3600            # gate markers older than this are pruned
HOOK_PATHS = (".claude/hooks/", ".claude/settings.json")   # the hook code and its wiring


def read_payload():
    """The hook payload as a dict, or None when stdin is empty, malformed or not an object."""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
        data = json.loads(raw) if raw.strip() else None
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def git(cwd, *args, timeout=10):
    """(returncode, stdout, stderr). UTF-8, unquoted paths, no optional locks; never raises."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    try:
        p = subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.quotePath=false", "-C", cwd, *args],
            capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
    except Exception as exc:                  # git missing, timeout, bad cwd
        return 1, "", str(exc)
    return p.returncode, p.stdout, p.stderr


def _same_path(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def start_dir():
    """The folder where the session started: CLAUDE_PROJECT_DIR, else the current directory.

    The hook commands in settings.json run the hooks in this folder. A worktree session
    started from the Claude Code desktop app starts in the root checkout, so its hooks and
    settings come from there, not from the worktree.
    """
    return os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def project_root(payload):
    """The directory to inspect.

    CLAUDE_PROJECT_DIR stays where the session started, while the payload's cwd follows
    the session into another worktree. When cwd is a worktree of the same repository,
    inspect the matching project directory inside that worktree instead.
    """
    proj = start_dir()
    cwd = (payload or {}).get("cwd")
    if not cwd or not os.path.isdir(cwd) or _same_path(cwd, proj):
        return proj
    c1, common_p, _ = git(proj, "rev-parse", "--path-format=absolute", "--git-common-dir")
    c2, common_c, _ = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if c1 or c2 or not _same_path(common_p.strip(), common_c.strip()):
        return proj
    c3, top_c, _ = git(cwd, "rev-parse", "--show-toplevel")
    c4, prefix, _ = git(proj, "rev-parse", "--show-prefix")
    if c3 or c4:
        return proj
    root = os.path.join(top_c.strip(), prefix.strip())
    return root if os.path.isdir(root) else proj


def missing_hook_commits(root):
    """Short hashes, newest first, of the commits in root's HEAD that change HOOK_PATHS
    and that the HEAD of start_dir() lacks.

    root is the session's own checkout, from project_root(). A worktree session started
    from the desktop app runs the hooks and settings of the root checkout (start_dir()).
    If that checkout lacks these commits, the session runs older hooks than its worktree
    holds. Returns [] when both HEADs hold the same hook files (after a squash merge or a
    revert, for example), in the root checkout itself and on any failure. Never raises.
    """
    try:
        start = start_dir()
        if _same_path(root, start):
            return []
        code, head, _ = git(start, "rev-parse", "--verify", "--quiet", "HEAD")
        head = head.strip()
        if code or not head:
            return []
        code, out, _ = git(root, "rev-list", "--abbrev-commit", head + "..HEAD",
                           "--", *HOOK_PATHS)
        missing = out.split() if code == 0 else []
        if not missing:
            return []
        code, _, _ = git(root, "diff-tree", "--quiet", head, "HEAD", "--", *HOOK_PATHS)
        return missing if code == 1 else []      # 0: same hook files, other: git failed
    except Exception:
        return []


def in_work_tree(root):
    """(True, '') inside a git work tree, else (False, first line of git's complaint)."""
    code, out, err = git(root, "rev-parse", "--is-inside-work-tree")
    if code == 0 and out.strip() == "true":
        return True, ""
    return False, (err.strip().splitlines() or ["not a git work tree"])[0]


def current_branch(root):
    """(branch, how): how is 'branch', 'rebase' (branch being rebased) or 'detached'."""
    code, out, _ = git(root, "branch", "--show-current")
    if code == 0 and out.strip():
        return out.strip(), "branch"
    for name in ("rebase-merge/head-name", "rebase-apply/head-name"):
        c, path, _ = git(root, "rev-parse", "--path-format=absolute", "--git-path", name)
        try:
            with open(path.strip(), encoding="utf-8") as f:
                ref = f.read().strip()
        except OSError:
            continue
        if c == 0 and ref.startswith("refs/heads/"):
            return ref[len("refs/heads/"):], "rebase"
    return "", "detached"


def default_branch_names(root):
    """origin/HEAD's target first (when known), then main and master."""
    names = []
    code, out, _ = git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if code == 0 and "/" in out.strip():
        names.append(out.strip().split("/", 1)[1])
    names.extend(n for n in DEFAULT_BRANCH_NAMES if n not in names)
    return names


def branch_base(root, names):
    """The merge-base of HEAD with the nearest local or origin/ default branch, or ''."""
    best, best_n = "", None
    for name in names:
        for ref in (name, "origin/" + name):
            c, out, _ = git(root, "merge-base", "HEAD", ref)
            if c or not out.strip():
                continue
            c2, n, _ = git(root, "rev-list", "--count", out.strip() + "..HEAD")
            if c2:
                continue
            if best_n is None or int(n.strip() or 0) < best_n:
                best, best_n = out.strip(), int(n.strip() or 0)
    return best


def handoff_rel(branch):
    return HANDOFF_DIR + branch.replace("/", "--") + ".md" if branch else ""


def read_text(path):
    """Decode a text file whatever editor wrote it: UTF-8 (with or without BOM), UTF-16
    with BOM, or the Windows ANSI code page as a last resort."""
    with open(path, "rb") as f:
        data = f.read()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


KIND_RE = r"(?im)^\W*repository kind\W*(direct|reviewed)\b([ \t]*,?[ \t]*from a worktree\b)?"


def _kind_match(root):
    try:
        return re.search(KIND_RE, read_text(os.path.join(root, "AGENTS.md")))
    except Exception:
        return None


def repo_kind(root):
    """'reviewed' or 'direct', from the 'Repository kind:' line of AGENTS.md in root.

    A missing or unreadable file, or a file without that line, means 'direct'.
    'Repository kind: direct, from a worktree' is direct too (see from_worktree).
    Never raises.
    """
    m = _kind_match(root)
    return m.group(1).lower() if m else "direct"


def from_worktree(root):
    """True for 'Repository kind: direct, from a worktree': agents work only in linked
    worktrees and never edit or pull in the root checkout. Never raises."""
    m = _kind_match(root)
    return bool(m and m.group(1).lower() == "direct" and m.group(2))


def in_linked_worktree(root):
    """True in a linked worktree; False in the root checkout or when git cannot tell."""
    c1, git_dir, _ = git(root, "rev-parse", "--path-format=absolute", "--git-dir")
    c2, common, _ = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if c1 or c2 or not git_dir.strip() or not common.strip():
        return False
    return not _same_path(git_dir.strip(), common.strip())


def clip(text, max_chars, pointer):
    """Cut text at a line boundary below max_chars, appending a pointer line if cut."""
    if len(text) <= max_chars:
        return text
    cut = text.rfind("\n", 0, max_chars)
    return text[:cut if cut > 0 else max_chars] + "\n" + pointer


def first_time(root, key):
    """True the first time `key` is seen in this repository (marker under the git dir)."""
    c, d, _ = git(root, "rev-parse", "--path-format=absolute", "--git-path", "claude-hooks")
    if c or not d.strip():
        return True
    d = d.strip()
    marker = os.path.join(d, hashlib.sha1(key.encode("utf-8")).hexdigest()[:20])
    if os.path.exists(marker):
        return False
    try:
        os.makedirs(d, exist_ok=True)
        now = time.time()
        for old in os.listdir(d):
            p = os.path.join(d, old)
            if now - os.path.getmtime(p) > MARKER_MAX_AGE_S:
                os.remove(p)
        with open(marker, "w", encoding="utf-8") as f:
            f.write(key)
    except OSError:
        pass
    return True
