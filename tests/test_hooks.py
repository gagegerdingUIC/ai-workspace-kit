"""Dry-run tests for the ai-workspace template hooks and scripts.

Builds throwaway git repos in a temp dir and feeds each hook realistic payloads. Prints
PASS/FAIL per case; exit code = number of failures.
Usage (from the kit root): python tests/test_hooks.py template
"""
import contextlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

# Hook subprocesses must not leave __pycache__ in template/ (it would reach the zip check).
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

sys.dont_write_bytecode = True     # importing template modules must not litter template/

TEMPLATE = os.path.abspath(sys.argv[1])
HOOKS = os.path.join(TEMPLATE, ".claude", "hooks")
PY = sys.executable
failures = 0
SID = "session-A"
REVIEWED = "# Project\n\n## Session protocol\n\nRepository kind: reviewed\n"
BOLD_REVIEWED = "# Project\n\n## Session protocol\n\n- **Repository kind:** reviewed\n"
STOP_OUTPUTS = []                  # every check_state.py reply, for the no-handoff sweep


def run(cmd, cwd, env=None, stdin=""):
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    r = subprocess.run(cmd, cwd=cwd, input=data, capture_output=True, env=env)
    return r.returncode, r.stdout.decode("utf-8", "replace").strip(), r.stderr.decode("utf-8", "replace")


def git(repo, *args):
    code, out, err = run(["git", *args], repo)
    assert code == 0, (args, err)
    return out


def write(base, rel, text, encoding="utf-8"):
    p = os.path.join(base, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding=encoding, newline="") as f:
        f.write(text)


def new_repo(subdir="", default="main", name="kit-hook-", agents=None):
    """A committed throwaway repo. `agents` is the project's AGENTS.md text (none: direct)."""
    root = tempfile.mkdtemp(prefix=name)
    git(root, "init", "-q", "-b", default)
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "core.autocrlf", "false")
    proj = os.path.join(root, subdir) if subdir else root
    write(proj, "docs/handoffs/TEMPLATE.md", "# Branch handoff\n")
    write(proj, "src/app.py", "x = 1\n")
    write(proj, "docs/ARCHITECTURE.md", "arch\n")
    if agents is not None:
        write(proj, "AGENTS.md", agents)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root, proj


def hook(name, proj, payload, cwd=None):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=proj)
    if isinstance(payload, dict):
        payload = dict(payload)
        payload.setdefault("session_id", SID)
        if cwd:
            payload["cwd"] = cwd
        payload = json.dumps(payload)
    code, out, _ = run([PY, os.path.join(HOOKS, name)], proj, env=env, stdin=payload)
    if name == "check_state.py":
        STOP_OUTPUTS.append(out)
    return code, out


def check(label, cond, detail=""):
    global failures
    print(f"{'PASS' if cond else 'FAIL'} {label}" + ("" if cond else f"  [{detail[:220]}]"))
    failures += 0 if cond else 1


def blocked(out):
    try:
        return json.loads(out).get("decision") == "block"
    except Exception:
        return False


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# =============================================================== repository kind
hooklib = load(os.path.join(HOOKS, "_hooklib.py"), "_hooklib")
ai_context = load(os.path.join(TEMPLATE, "scripts", "ai_context.py"), "ai_context")
KIND_READERS = (("_hooklib", hooklib), ("ai_context", ai_context))


def kind_of(module, root):
    try:
        return module.repo_kind(root)
    except Exception as exc:          # repo_kind must never raise
        return f"raised {exc!r}"


kind_dir = tempfile.mkdtemp(prefix="kit-kind-")
kind_cases = [
    ("no AGENTS.md", None, "utf-8", "direct"),
    ("AGENTS.md without the line", "# Project\n\nNo kind is set here.\n", "utf-8", "direct"),
    ("'Repository kind: direct'", "## Session protocol\n\nRepository kind: direct\n", "utf-8", "direct"),
    ("'Repository kind: reviewed'", REVIEWED, "utf-8", "reviewed"),
    ("bold '- **Repository kind:** reviewed'", BOLD_REVIEWED, "utf-8", "reviewed"),
    ("upper case 'REPOSITORY KIND: Reviewed'", "REPOSITORY KIND: Reviewed\n", "utf-8", "reviewed"),
    ("placeholder comment after the value",
     "Repository kind: direct  <!-- {{direct or reviewed}} -->\n", "utf-8", "direct"),
    ("a mid-sentence mention is not the line",
     "Ask before you change the repository kind: reviewed needs approval.\n", "utf-8", "direct"),
    ("UTF-16 file", REVIEWED, "utf-16", "reviewed"),
    ("CRLF line endings", REVIEWED.replace("\n", "\r\n"), "utf-8", "reviewed"),
]
for label, text, encoding, want in kind_cases:
    agents_path = os.path.join(kind_dir, "AGENTS.md")
    if os.path.exists(agents_path):
        os.remove(agents_path)
    if text is not None:
        write(kind_dir, "AGENTS.md", text, encoding=encoding)
    for reader, module in KIND_READERS:
        got = kind_of(module, kind_dir)
        check(f"kind: {reader}, {label} -> {want}", got == want, got)
unreadable = tempfile.mkdtemp(prefix="kit-kind-dir-")
os.makedirs(os.path.join(unreadable, "AGENTS.md"))        # a folder, so reading it fails
with open(os.path.join(TEMPLATE, "AGENTS.md"), encoding="utf-8") as f:
    template_agents = f.read()
flipped = tempfile.mkdtemp(prefix="kit-kind-flip-")       # the template, set to reviewed
write(flipped, "AGENTS.md", template_agents.replace("Repository kind: direct",
                                                    "Repository kind: reviewed", 1))
check("kind: the template's AGENTS.md has a 'Repository kind: direct' line",
      "\nRepository kind: direct" in template_agents)
for reader, module in KIND_READERS:
    got = kind_of(module, unreadable)
    check(f"kind: {reader}, unreadable AGENTS.md -> direct, no exception", got == "direct", got)
    got = kind_of(module, TEMPLATE)
    check(f"kind: {reader}, the template's own AGENTS.md -> direct", got == "direct", got)
    got = kind_of(module, flipped)
    check(f"kind: {reader}, the template's AGENTS.md set to reviewed -> reviewed",
          got == "reviewed", got)

# =============================================================== check_state.py
# Direct repository (no "Repository kind:" line): work happens on the default branch.
root, proj = new_repo()
write(proj, "src/app.py", "x = 2\n")
_, out = hook("check_state.py", proj, {})
check("stop: direct, source changed on main -> docs reminder only",
      blocked(out) and "/update-docs" in out and "edited directly" not in out, out)
check("stop: direct, edits on main do not fall through to a handoff demand (no main.md)",
      "handoff" not in out.lower() and "main.md" not in out, out)
_, out = hook("check_state.py", proj, {})
check("stop: docs reminder fires once per session and HEAD", out == "", out)
_, out = hook("check_state.py", proj, {"session_id": "session-B"})
check("stop: docs reminder fires again in a new session", blocked(out), out)
_, out = hook("check_state.py", proj, {"stop_hook_active": True})
check("stop: stop_hook_active -> silent", out == "", out)
for bad in ("not json", "[1,2]", ""):
    _, out = hook("check_state.py", proj, bad)
    check(f"stop: payload {bad!r} -> fails open (silent)", out == "", out)
write(proj, "docs/handoffs/main.md", "a handoff is not a doc\n")
_, out = hook("check_state.py", proj, {"session_id": "session-C"})
check("stop: a handoff edit does not count as a docs update", blocked(out) and "/update-docs" in out, out)
os.remove(os.path.join(proj, "docs", "handoffs", "main.md"))
write(proj, "docs/BACKLOG.md", "- [IDEA] later\n")
_, out = hook("check_state.py", proj, {"session_id": "session-D"})
check("stop: a BACKLOG edit does not count as a docs update", blocked(out) and "/update-docs" in out, out)
write(proj, "docs/ARCHITECTURE.md", "arch v2\n")
_, out = hook("check_state.py", proj, {"session_id": "session-E"})
check("stop: direct, source + docs on main, no handoff anywhere -> silent", out == "", out)
git(root, "add", "-A")
git(root, "commit", "-q", "-m", "direct work on main")
_, out = hook("check_state.py", proj, {"session_id": "session-F"})
check("stop: direct, committed source on main -> silent", out == "", out)

# A non-default branch, e.g. a second session's worktree branch.
git(root, "switch", "-q", "-c", "claude/feat-x")
write(proj, "src/app.py", "x = 3\n")
_, out = hook("check_state.py", proj, {})
check("stop: branch, source only -> docs reminder, no handoff demand",
      blocked(out) and "/update-docs" in out and "handoff" not in out.lower(), out)
write(proj, "docs/handoffs/claude--feat-x.md", "handoff\n")
_, out = hook("check_state.py", proj, {"session_id": "session-G"})
check("stop: this branch's handoff does not count as a docs update",
      blocked(out) and "/update-docs" in out, out)
write(proj, "docs/ARCHITECTURE.md", "arch v3\n")
_, out = hook("check_state.py", proj, {"session_id": "session-H"})
check("stop: branch, source + docs -> silent", out == "", out)
os.remove(os.path.join(proj, "docs", "handoffs", "claude--feat-x.md"))
git(root, "add", "-A")
git(root, "commit", "-q", "-m", "branch work with docs, no handoff")
_, out = hook("check_state.py", proj, {"session_id": "session-I"})
check("stop: clean tree, committed source + docs, no handoff -> silent", out == "", out)
write(proj, "src/later.py", "y = 1\n")
git(root, "add", "-A")
git(root, "commit", "-q", "-m", "more source, still no handoff")
_, out = hook("check_state.py", proj, {"session_id": "session-J"})
check("stop: later source commits need no handoff update -> silent", out == "", out)

git(root, "switch", "-q", "-c", "claude/feat-y", "main")
write(proj, "src/y.py", "z = 1\n")
git(root, "add", "-A")
git(root, "commit", "-q", "-m", "source without docs")
_, out = hook("check_state.py", proj, {})
check("stop: clean tree, committed source without docs -> docs reminder",
      blocked(out) and "this branch's commits" in out and "src/y.py" in out
      and "/update-docs" in out, out)
_, out = hook("check_state.py", proj, {})
check("stop: same session, same commit -> not repeated (Q&A turns stay quiet)", out == "", out)
write(proj, "README.txt", "not source\n")
_, out = hook("check_state.py", proj, {"session_id": "session-K"})
check("stop: non-source uncommitted change + committed source without docs -> committed reminder",
      blocked(out) and "src/y.py" in out, out)
os.remove(os.path.join(proj, "README.txt"))

# Reviewed repository: the default branch is never edited directly.
rr, rp = new_repo(agents=REVIEWED)
write(rp, "src/app.py", "x = 2\n")
_, out = hook("check_state.py", rp, {})
check("stop: reviewed, source changed on main -> block",
      blocked(out) and "'main' is not edited directly in this reviewed repository" in out
      and "for example, fix/status-check" in out, out)
check("stop: reviewed main block does not mention a handoff", "handoff" not in out.lower(), out)
_, out = hook("check_state.py", rp, {})
check("stop: reviewed main block fires once per session, HEAD and file set", out == "", out)
write(rp, "src/new.py", "n = 1\n")
_, out = hook("check_state.py", rp, {})
check("stop: reviewed main block fires again when the changed files change",
      blocked(out) and "src/new.py" in out, out)
_, out = hook("check_state.py", rp, {"session_id": "session-B"})
check("stop: reviewed main block fires again in a new session",
      blocked(out) and "reviewed repository" in out, out)
write(rp, "docs/ARCHITECTURE.md", "arch v2\n")
_, out = hook("check_state.py", rp, {"session_id": "session-C"})
check("stop: reviewed, source + docs on main -> still blocks",
      blocked(out) and "reviewed repository" in out, out)
git(rr, "switch", "-q", "-c", "claude/feat-r")
_, out = hook("check_state.py", rp, {"session_id": "session-D"})
check("stop: reviewed, the same edits on a task branch with docs -> silent", out == "", out)
git(rr, "checkout", "-q", "--", "docs/ARCHITECTURE.md")
_, out = hook("check_state.py", rp, {"session_id": "session-E"})
check("stop: reviewed, task branch without docs -> docs reminder only",
      blocked(out) and "/update-docs" in out and "reviewed repository" not in out, out)

# session moved into another worktree (CLAUDE_PROJECT_DIR stays at the root checkout)
wt = tempfile.mkdtemp(prefix="kit-wt-")
os.rmdir(wt)
git(root, "worktree", "add", "-q", "-b", "claude/feat-w", wt, "main")
write(wt, "src/app.py", "x = 99\n")
_, out = hook("check_state.py", proj, {"session_id": "session-W"}, cwd=wt)
check("stop: follows the session into a worktree (payload cwd)",
      blocked(out) and "source changed (src/app.py)" in out, out)
_, out = hook("session_start.py", proj, {"source": "compact"}, cwd=wt)
check("start: follows the session into a worktree", "No handoff for branch 'claude/feat-w'" in out, out)

# rebase in progress (detached HEAD)
r2, p2 = new_repo()
git(r2, "switch", "-q", "-c", "claude/feat-c")
write(p2, "src/app.py", "x = 'branch'\n")
git(r2, "commit", "-qam", "branch change")
git(r2, "switch", "-q", "main")
write(p2, "src/app.py", "x = 'main'\n")
git(r2, "commit", "-qam", "main change")
git(r2, "switch", "-q", "claude/feat-c")
run(["git", "rebase", "main"], r2)
write(p2, "src/app.py", "x = 'resolved'\n")
write(p2, "docs/ARCHITECTURE.md", "arch rebase\n")
write(p2, "docs/handoffs/claude--feat-c.md", "handoff\n")
_, out = hook("check_state.py", p2, {})
check("stop: rebase in progress, source + docs -> silent", out == "", out)
_, out = hook("session_start.py", p2, {"source": "startup"})
check("start: rebase in progress shows the branch handoff", "rebase in progress" in out, out)
run(["git", "rebase", "--abort"], r2)

# non-ASCII project directory and branch name
r3, p3 = new_repo(subdir="projé")
git(r3, "switch", "-q", "-c", "claude/fix-café")
write(p3, "src/ρho.py", "z = 1\n")
write(p3, "docs/ARCHITECTURE.md", "arch é\n")
_, out = hook("check_state.py", p3, {})
check("stop: non-ASCII dir, branch and file, docs updated -> silent", out == "", out)
write(p3, "docs/ARCHITECTURE.md", "arch\n")        # back to the committed text
_, out = hook("check_state.py", p3, {})
reason = json.loads(out).get("reason", "") if blocked(out) else ""
check("stop: non-ASCII names appear unmangled in the reminder", "src/ρho.py" in reason, out)
_, out = hook("session_start.py", p3, {"source": "startup"})
check("start: non-ASCII branch name appears unmangled",
      "No handoff for branch 'claude/fix-café'" in out, out)

# default branch is master, with a leftover stale 'main'
r4, p4 = new_repo(default="master")
git(r4, "branch", "main")
for i in range(3):
    write(p4, f"src/mod{i}.py", "pass\n")
    git(r4, "add", "-A")
    git(r4, "commit", "-qm", f"master work {i}")
git(r4, "switch", "-q", "-c", "claude/docs-only")
write(p4, "docs/ARCHITECTURE.md", "docs only\n")
git(r4, "commit", "-qam", "docs only")
_, out = hook("check_state.py", p4, {})
check("stop: base is the nearest default branch (master's commits not blamed)", out == "", out)

# a 'trunk' default branch known through origin/HEAD, in a reviewed repository
r5, p5 = new_repo(default="trunk", agents=REVIEWED)
bare = tempfile.mkdtemp(prefix="kit-bare-")
git(bare, "init", "-q", "--bare")
git(r5, "remote", "add", "origin", bare)
git(r5, "push", "-q", "-u", "origin", "trunk")
git(r5, "remote", "set-head", "origin", "trunk")
write(p5, "src/app.py", "x = 5\n")
_, out = hook("check_state.py", p5, {})
check("stop: origin/HEAD default ('trunk') is treated as the default branch",
      blocked(out) and "'trunk' is not edited directly in this reviewed repository" in out, out)
_, out = hook("session_start.py", p5, {"source": "startup"})
check("start: origin/HEAD default ('trunk') gets the reviewed note",
      "Reviewed repository" in out and "'trunk' is never edited directly" in out, out)

# project as a subdirectory of a larger repo, with the bold kind line in its own AGENTS.md
r6, p6 = new_repo(subdir="pkg", agents=BOLD_REVIEWED)
write(p6, "src/app.py", "x = 3\n")
_, out = hook("check_state.py", p6, {})
check("stop: subdirectory project reads its own AGENTS.md (bold form) -> reviewed block",
      blocked(out) and "reviewed repository" in out, out)
git(r6, "switch", "-q", "-c", "claude/fix-y")
write(p6, "docs/ARCHITECTURE.md", "arch v3\n")
_, out = hook("check_state.py", p6, {})
check("stop: subdirectory project, docs updated -> silent", out == "", out)
write(p6, "docs/ARCHITECTURE.md", "arch\n")        # back to the committed text
_, out = hook("check_state.py", p6, {})
check("stop: subdirectory project, docs not updated -> docs reminder",
      blocked(out) and "/update-docs" in out and "src/app.py" in out, out)

check(f"stop: none of the {len(STOP_OUTPUTS)} Stop replies above asks for a handoff",
      all("handoff" not in o.lower() for o in STOP_OUTPUTS),
      next((o for o in STOP_OUTPUTS if "handoff" in o.lower()), ""))

# =============================================================== session_start.py
r7, p7 = new_repo()
_, out = hook("session_start.py", p7, {"source": "startup"})
check("start: direct, on main -> direct note + status",
      "[session_start] Direct repository: work on 'main' lands here after the checks pass. "
      "See the Session protocol in AGENTS.md." in out and "git status" in out, out)
check("start: direct note asks for no handoff", "handoff" not in out.lower(), out)
r7r, p7r = new_repo(agents=REVIEWED)
_, out = hook("session_start.py", p7r, {"source": "startup"})
check("start: reviewed, on main -> reviewed note + status",
      "[session_start] Reviewed repository: agent work belongs on a task branch in its own "
      "worktree; 'main' is never edited directly." in out and "git status" in out, out)
_, out = hook("session_start.py", p7r, {"source": "compact"})
check("start: compact on main -> reminder + kind note",
      "compacted" in out and "Reviewed repository" in out, out)
git(r7r, "switch", "-q", "--detach")
_, out = hook("session_start.py", p7r, {"source": "startup"})
check("start: detached HEAD -> unchanged note", "Detached HEAD: no branch handoff applies." in out, out)
git(r7, "switch", "-q", "-c", "feat/startup-context")
_, out = hook("session_start.py", p7, {"source": "startup"})
check("start: branch without handoff -> write-only-if-unfinished note",
      "[session_start] No handoff for branch 'feat/startup-context'. Write one from "
      "docs/handoffs/TEMPLATE.md only if this work stops unfinished or moves to another "
      "assistant." in out, out)
write(p7, "docs/handoffs/feat--startup-context.md", "# Branch handoff\n\nNext: do the thing →\n")
_, out = hook("session_start.py", p7, {"source": "startup"})
check("start: branch with handoff -> injected (unicode ok)",
      "feat--startup-context.md (this branch's handoff)" in out and "do the thing →" in out, out)
_, out = hook("session_start.py", p7, {"source": "resume"})
check("start: resume -> status only", "git status" in out and "this branch's handoff" not in out, out)
_, out = hook("session_start.py", p7, {"source": "compact"})
check("start: compact -> reminder + handoff", "compacted" in out and "do the thing" in out, out)
write(p7, "docs/handoffs/feat--startup-context.md", "— cp1252 dash and café\n", encoding="cp1252")
_, out = hook("session_start.py", p7, {"source": "startup"})
check("start: non-UTF-8 handoff is shown, not reported missing",
      "this branch's handoff" in out and "café" in out and "No handoff" not in out, out)
write(p7, "docs/handoffs/feat--startup-context.md", "utf16 handoff\n", encoding="utf-16")
_, out = hook("session_start.py", p7, {"source": "startup"})
check("start: UTF-16 handoff is shown", "utf16 handoff" in out, out)
write(p7, "docs/handoffs/feat--startup-context.md", "\n".join("x" * 78 for _ in range(400)))
for i in range(200):
    write(p7, f"src/bulk{i}.py", "pass\n")
_, out = hook("session_start.py", p7, {"source": "startup"})
check("start: output stays under 10,000 characters", len(out) < 10000 and "truncated" in out and "more lines" in out, str(len(out)))
_, out = hook("session_start.py", p7, "garbage")
check("start: malformed payload -> still orients, no crash", "git status" in out, out)

nogit = tempfile.mkdtemp(prefix="kit-nogit-")
write(nogit, "docs/handoffs/current.md", "no-git handoff\n")
_, out = hook("session_start.py", nogit, {"source": "startup"})
check("start: no-git project shows docs/handoffs/current.md", "no-git handoff" in out and "Detached" not in out, out)
nogit2 = tempfile.mkdtemp(prefix="kit-nogit2-")
_, out = hook("session_start.py", nogit2, {"source": "startup"})
check("start: plain non-git folder -> silent", out == "", out)

# =============================================================== direct, from a worktree
FROM_WT = "# Project\n\n## Session protocol\n\nRepository kind: direct, from a worktree\n"
fw_cases = [
    ("'Repository kind: direct, from a worktree'", FROM_WT, "utf-8", ("direct", True)),
    ("plain 'Repository kind: direct'", "Repository kind: direct\n", "utf-8", ("direct", False)),
    ("bold '- **Repository kind:** direct, from a worktree'",
     "- **Repository kind:** direct, from a worktree\n", "utf-8", ("direct", True)),
    ("'reviewed, from a worktree' stays reviewed",
     "Repository kind: reviewed, from a worktree\n", "utf-8", ("reviewed", False)),
    ("placeholder comment naming the variant",
     "Repository kind: direct  <!-- {{direct; direct, from a worktree; or reviewed}} -->\n",
     "utf-8", ("direct", False)),
    ("UTF-16 file with CRLF", FROM_WT.replace("\n", "\r\n"), "utf-16", ("direct", True)),
]
for label, text, encoding, want in fw_cases:
    write(kind_dir, "AGENTS.md", text, encoding=encoding)
    for reader, module in KIND_READERS:
        got = (kind_of(module, kind_dir), module.from_worktree(kind_dir))
        check(f"from_worktree: {reader}, {label} -> {want}", got == want, str(got))
for reader, module in KIND_READERS:
    check(f"from_worktree: {reader}, unreadable AGENTS.md -> False, no exception",
          module.from_worktree(unreadable) is False)

ROOT_NOTE = ("[session_start] Direct repository, from a worktree. This is the root checkout on "
             "'main': agents do not edit or pull here, and the user updates it. To change files, "
             "ask the user to start a session with Worktree turned on. See the Session protocol "
             "in AGENTS.md.")
PUSH_NOTE = ("[session_start] Direct repository, from a worktree: when the checks pass, rebase "
             "on origin/main and push with git push origin HEAD:main. If this branch has an open "
             "pull request, push to its own branch instead.")
rw, pw = new_repo(agents=FROM_WT)
shutil.copytree(os.path.join(TEMPLATE, "scripts"), os.path.join(pw, "scripts"))
git(rw, "add", "-A")
git(rw, "commit", "-q", "-m", "scripts")
_, out = hook("session_start.py", pw, {"source": "startup"})
check("start: from a worktree, root checkout on main -> root note + status",
      ROOT_NOTE in out and "lands here" not in out and "git status" in out, out)
check("start: root note asks for no handoff", "handoff" not in out.lower(), out)
_, out = hook("session_start.py", pw, {"source": "compact"})
check("start: compact in the root -> reminder + root note",
      "compacted" in out and ROOT_NOTE in out, out)
wtw = tempfile.mkdtemp(prefix="kit-wtw-")
os.rmdir(wtw)
git(rw, "worktree", "add", "-q", "-b", "claude/feat-wt", wtw, "main")
_, out = hook("session_start.py", wtw, {"source": "startup"})
check("start: from a worktree, session in a linked worktree -> no-handoff note + push note",
      "No handoff for branch 'claude/feat-wt'" in out and PUSH_NOTE in out
      and "root checkout" not in out, out)
_, out = hook("session_start.py", pw, {"source": "startup"}, cwd=wtw)
check("start: follows a session from the root into its worktree (payload cwd)",
      PUSH_NOTE in out and "root checkout" not in out, out)
code, out, err = run([PY, "scripts/ai_context.py"], pw)
check("ai_context: from a worktree, root checkout -> kind line + root note",
      "Repository kind: direct, from a worktree" in out
      and "On main (direct repository, from a worktree): this is the root checkout. Agents do "
          "not edit or pull here, and the user updates it. Work in a worktree." in out, out + err)
code, out, err = run([PY, "scripts/ai_context.py"], wtw)
check("ai_context: from a worktree, linked worktree -> kind line + push note, no root note",
      "Repository kind: direct, from a worktree" in out
      and "No handoff for claude/feat-wt" in out and "root checkout" not in out
      and "Direct repository, from a worktree: when the checks pass, rebase on origin/main "
          "and push with git push origin HEAD:main. If this branch has an open pull request, "
          "push to its own branch instead." in out, out + err)
write(pw, "src/app.py", "x = 'root edit'\n")
_, out = hook("check_state.py", pw, {"session_id": "session-FW"})
check("stop: from a worktree reads as direct -> docs reminder only",
      blocked(out) and "/update-docs" in out and "edited directly" not in out, out)
git(rw, "checkout", "-q", "--", "src/app.py")
git(rw, "switch", "-q", "--detach")
wtm = tempfile.mkdtemp(prefix="kit-wtm-")
os.rmdir(wtm)
git(rw, "worktree", "add", "-q", wtm, "main")
_, out = hook("session_start.py", wtm, {"source": "startup"})
check("start: from a worktree, a linked worktree on main -> plain direct note",
      "Direct repository: work on 'main' lands here" in out and "root checkout" not in out, out)
r9, p9 = new_repo(default="master", agents=FROM_WT)
bare9 = tempfile.mkdtemp(prefix="kit-bare9-")
git(bare9, "init", "-q", "--bare")
git(r9, "remote", "add", "origin", bare9)
git(r9, "push", "-q", "-u", "origin", "master")
git(r9, "remote", "set-head", "origin", "master")
wt9 = tempfile.mkdtemp(prefix="kit-wt9-")
os.rmdir(wt9)
git(r9, "worktree", "add", "-q", "-b", "claude/feat-m", wt9, "master")
_, out = hook("session_start.py", wt9, {"source": "startup"})
check("start: from a worktree, origin/HEAD 'master' -> push note names master",
      "rebase on origin/master and push with git push origin HEAD:master." in out, out)
_, out = hook("session_start.py", p9, {"source": "startup"})
check("start: from a worktree, root checkout on master -> root note names master",
      "This is the root checkout on 'master'" in out, out)
_, out = hook("session_start.py", p7, {"source": "startup"})
check("start: plain direct repository on a branch -> no push note",
      "from a worktree" not in out, out)

# =============================================================== stale root-checkout hooks
# A worktree session started from the Claude Code desktop app runs the hooks and settings
# of the root checkout: CLAUDE_PROJECT_DIR is the root, and only the payload's cwd names the
# worktree. So these cases run the root checkout's own copy of session_start.py.
WARNING = "[session_start] Warning:"
PULL_ONE = ("Tell the user to run git pull --ff-only in the root checkout once that commit "
            "is on the remote default branch.")
PULL_MANY = ("Tell the user to run git pull --ff-only in the root checkout once those commits "
             "are on the remote default branch.")
SOURCES = ("startup", "resume", "clear", "compact", "fork")


@contextlib.contextmanager
def environ(**values):
    """Set environment variables in this process for the duration of a with block."""
    saved = {k: os.environ.get(k) for k in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def kit_repo(subdir=""):
    """A committed throwaway repo whose project folder holds the template's .claude/."""
    root, proj = new_repo(subdir=subdir, name="kit-stale-")
    shutil.copytree(os.path.join(TEMPLATE, ".claude"), os.path.join(proj, ".claude"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "kit hooks")
    return root, proj


def add_worktree(root, branch):
    path = tempfile.mkdtemp(prefix="kit-stale-wt-")
    os.rmdir(path)
    git(root, "worktree", "add", "-q", "-b", branch, path, "main")
    return path


def commit_append(repo, rel, text):
    """Append text to repo/rel, commit it and return the commit's short hash."""
    with open(os.path.join(repo, rel), "a", encoding="utf-8", newline="") as f:
        f.write(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"change {rel}")
    return git(repo, "log", "-1", "--format=%h")


def root_start(proj, source, cwd=None, path=None):
    """Run proj's own session_start.py the way the desktop app runs a worktree session's
    hooks: from the root checkout, with CLAUDE_PROJECT_DIR set to it."""
    env = dict(os.environ, CLAUDE_PROJECT_DIR=proj, PYTHONDONTWRITEBYTECODE="1")
    if path is not None:
        env["PATH"] = path
    payload = {"session_id": SID, "source": source}
    if cwd:
        payload["cwd"] = cwd
    return run([PY, os.path.join(proj, ".claude", "hooks", "session_start.py")], proj,
               env=env, stdin=json.dumps(payload))


def missing_commits(root, **env):
    """hooklib.missing_hook_commits(root) with env set. It must never raise, so an
    exception comes back as a string that fails the check."""
    with environ(**env):
        try:
            return hooklib.missing_hook_commits(root)
        except Exception as exc:
            return f"raised {exc!r}"


def has_warning(out):
    return any(line.startswith(WARNING) for line in out.splitlines())


def first_line(out):
    return out.splitlines()[0] if out else ""


SR, SP = kit_repo()
wt_a = add_worktree(SR, "claude/stale-a")
code, out, err = root_start(SP, "startup", wt_a)
check("stale hooks: the root has every hook commit -> no warning, normal orientation",
      code == 0 and not has_warning(out) and "No handoff for branch 'claude/stale-a'" in out,
      out + err)
commit_append(wt_a, "src/app.py", "y = 2\n")
code, out, err = root_start(SP, "startup", wt_a)
check("stale hooks: a worktree commit that touches no hook file -> no warning",
      code == 0 and not has_warning(out) and "No handoff for branch 'claude/stale-a'" in out,
      out + err)

h_guard = commit_append(wt_a, ".claude/hooks/guard.py", "# a newer guard\n")
for source in SOURCES:
    code, out, err = root_start(SP, source, wt_a)
    line = first_line(out)
    check(f"stale hooks: a hook commit in the worktree -> warning first ({source})",
          code == 0 and line.startswith(WARNING) and f"the root checkout {SP}," in line
          and "lacks 1 commit from this worktree that changes" in line
          and f"(newest {h_guard})" in line and line.endswith(PULL_ONE)
          and "=== git status -sb ===" in out, out + err)
code, out, _ = root_start(SP, "startup", wt_a)
check("stale hooks: the warning is one line and the orientation still follows",
      sum(line.startswith(WARNING) for line in out.splitlines()) == 1
      and "No handoff for branch 'claude/stale-a'" in out, out)
h_stop = commit_append(wt_a, ".claude/hooks/check_state.py", "# a newer Stop hook\n")
code, out, err = root_start(SP, "resume", wt_a)
line = first_line(out)
check("stale hooks: two hook commits -> count 2 and the newest hash only",
      "lacks 2 commits from this worktree that change" in line and f"(newest {h_stop})" in line
      and h_guard not in line and line.endswith(PULL_MANY), out + err)
got = missing_commits(wt_a, CLAUDE_PROJECT_DIR=SP)
check("stale hooks: missing_hook_commits lists only hook commits, newest first",
      got == [h_stop, h_guard], str(got))

for label, cwd in (("payload cwd is the root", SP), ("no payload cwd", None)):
    code, out, err = root_start(SP, "startup", cwd)
    check(f"stale hooks: in the root checkout itself -> no warning ({label})",
          code == 0 and not has_warning(out)
          and "Direct repository: work on 'main' lands here" in out, out + err)
got = missing_commits(SP, CLAUDE_PROJECT_DIR=SP)
check("stale hooks: missing_hook_commits in the root checkout itself -> []", got == [], str(got))

wt_s = add_worktree(SR, "claude/stale-settings")
settings_path = os.path.join(wt_s, ".claude", "settings.json")
with open(settings_path, encoding="utf-8") as f:
    settings = json.load(f)
settings["hooks"]["SessionStart"][0]["hooks"][0]["timeout"] = 20
write(wt_s, ".claude/settings.json", json.dumps(settings, indent=2) + "\n")
git(wt_s, "commit", "-q", "-am", "longer SessionStart timeout")
h_settings = git(wt_s, "log", "-1", "--format=%h")
changed = git(wt_s, "show", "--name-only", "--format=", "HEAD")
code, out, err = root_start(SP, "startup", wt_s)
line = first_line(out)
check("stale hooks: a commit that changes only .claude/settings.json -> warning",
      changed == ".claude/settings.json" and line.startswith(WARNING)
      and "lacks 1 commit from this worktree" in line and f"(newest {h_settings})" in line,
      changed + " | " + out + err)

wt_b = add_worktree(SR, "claude/stale-behind")
commit_append(wt_b, "src/app.py", "z = 3\n")
commit_append(SP, ".claude/hooks/guard.py", "# a guard change only the root has\n")
code, out, err = root_start(SP, "startup", wt_b)
check("stale hooks: only the root checkout has newer hook commits -> no warning",
      code == 0 and not has_warning(out) and "No handoff for branch 'claude/stale-behind'" in out,
      out + err)

# The same hook files under other hashes: a pull cannot bring those commits, and the
# root checkout already runs the same hooks.
SQUASHED = ((".claude/hooks/guard.py", "# squashed guard change\n"),
            (".claude/hooks/check_state.py", "# squashed Stop hook change\n"))
wt_q = add_worktree(SR, "claude/stale-squash")
for rel, text in SQUASHED:
    commit_append(wt_q, rel, text)
code, out, err = root_start(SP, "startup", wt_q)
check("stale hooks: a branch with two hook commits, before its squash merge -> warning",
      "lacks 2 commits from this worktree" in first_line(out), out + err)
for rel, text in SQUASHED:
    with open(os.path.join(SP, rel), "a", encoding="utf-8", newline="") as f:
        f.write(text)
git(SR, "commit", "-q", "-am", "Squash merge claude/stale-squash (#1)")
code, out, err = root_start(SP, "resume", wt_q)
check("stale hooks: the squash merge is in the root, same hook files -> no warning",
      code == 0 and not has_warning(out) and "=== git status -sb ===" in out, out + err)
wt_r = add_worktree(SR, "claude/stale-revert")
commit_append(wt_r, ".claude/hooks/guard.py", "# a change that gets reverted\n")
git(wt_r, "revert", "--no-edit", "HEAD")
code, out, err = root_start(SP, "startup", wt_r)
check("stale hooks: a hook commit and its revert -> no warning",
      code == 0 and not has_warning(out) and "No handoff for branch 'claude/stale-revert'" in out,
      out + err)

SUBR, SUBP = kit_repo(subdir="pkg")
wt_p = add_worktree(SUBR, "claude/stale-pkg")
h_pkg = commit_append(os.path.join(wt_p, "pkg"), ".claude/hooks/guard.py", "# newer\n")
code, out, err = root_start(SUBP, "startup", wt_p)
line = first_line(out)
check("stale hooks: a project in a subdirectory watches its own .claude/ -> warning",
      line.startswith(WARNING) and f"the root checkout {SUBP}," in line
      and f"(newest {h_pkg})" in line, out + err)

nopath = tempfile.mkdtemp(prefix="kit-nopath-")
code, out, err = root_start(SP, "startup", wt_a, path=nopath)
check("stale hooks: git missing from PATH -> exit 0, no traceback, still orients",
      code == 0 and "Traceback" not in err and not has_warning(out)
      and "git could not read this folder" in out, f"exit {code}: {out} {err}")
with environ(PATH=nopath):
    try:
        subprocess.run(["git", "--version"], capture_output=True)
        git_gone = False
    except OSError:
        git_gone = True
got = missing_commits(wt_a, CLAUDE_PROJECT_DIR=SP, PATH=nopath)
check("stale hooks: precondition, git cannot start with the test PATH", git_gone)
check("stale hooks: missing_hook_commits with git missing -> [], no exception",
      got == [], str(got))

# =============================================================== guard.py
def decision(out):
    try:
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"]
    except Exception:
        return "allow"


cases = [
    ("Bash", "git add .env", "deny"), ("PowerShell", "git add .env", "deny"),
    ("PowerShell", "git add .env.example", "allow"), ("Bash", "git add data/live.db", "deny"),
    ("Bash", "git push --force origin main", "deny"), ("PowerShell", "git push -f origin main", "deny"),
    ("PowerShell", "git push --force-with-lease origin feat", "deny"),
    ("Bash", "git push --force-if-includes --force-with-lease origin feat", "deny"),
    ("PowerShell", "git push origin '+HEAD:main'", "deny"),
    ("Bash", "git push --mirror origin", "deny"), ("PowerShell", "git push --mirror origin", "deny"),
    ("Bash", "git push origin main", "allow"), ("PowerShell", "git push origin HEAD:main", "allow"),
    ("PowerShell", "git push origin claude/feat-x", "allow"),
    ("Bash", "rm -rf ~", "deny"), ("Bash", "rm -rf /", "deny"), ("Bash", "rm ~/notes.txt", "allow"),
    ("PowerShell", "Remove-Item C:\\ -Recurse -Force", "deny"),
    ("PowerShell", "remove-item ~ -recurse", "deny"),
    ("PowerShell", "Remove-Item C:\\Users\\alice\\scratch\\build -Recurse -Force", "allow"),
    ("PowerShell", "Get-ChildItem C:\\", "allow"),
    ("PowerShell", "python migrate.py --apply", "ask"), ("Bash", "python migrate.py --commit", "ask"),
]
for tool, cmd, want in cases:
    _, out = hook("guard.py", p7, {"tool_name": tool, "tool_input": {"command": cmd}})
    check(f"guard: {tool} `{cmd}` -> {want}", decision(out) == want, out or "allow")
for tool, path, want in [("Write", "C:/proj/.env", "deny"), ("Edit", "C:\\proj\\data\\live.db", "deny"),
                         ("Edit", "C:/proj/.env.example", "allow"), ("Edit", "C:/proj/src/app.py", "allow")]:
    _, out = hook("guard.py", p7, {"tool_name": tool, "tool_input": {"file_path": path}})
    check(f"guard: {tool} {path} -> {want}", decision(out) == want, out or "allow")
bom = "\ufeff" + json.dumps({"tool_name": "PowerShell", "tool_input": {"command": "git add .env"}})
_, out = hook("guard.py", p7, bom)
check("guard: payload with a UTF-8 BOM is still read (deny)", decision(out) == "deny", out)
_, out = hook("guard.py", p7, "not json")
check("guard: malformed payload -> fails open", out == "", out)

# =============================================================== scripts
r8, p8 = new_repo()
shutil.copytree(os.path.join(TEMPLATE, "scripts"), os.path.join(p8, "scripts"))
_, out, _ = run([PY, "scripts/ai_context.py"], p8)
check("ai_context: direct, on main -> kind line + direct note",
      "Repository kind: direct" in out
      and "On main (direct repository): work lands on main after the checks pass." in out, out)
check("ai_context: direct note asks for no handoff", "handoff" not in out.lower(), out)
r8r, p8r = new_repo(agents=REVIEWED)
shutil.copytree(os.path.join(TEMPLATE, "scripts"), os.path.join(p8r, "scripts"))
_, out, _ = run([PY, "scripts/ai_context.py"], p8r)
check("ai_context: reviewed, on main -> kind line + reviewed note",
      "Repository kind: reviewed" in out
      and "On main (reviewed repository): agent work belongs on a task branch in its own "
          "worktree. main is never edited directly." in out, out)
git(r8, "switch", "-q", "-c", "claude/docs-w")
write(p8, "docs/ARCHITECTURE.md", "dirty\n")
_, out, _ = run([PY, "scripts/ai_context.py"], p8)
check("ai_context: branch without handoff -> write-only-if-unfinished note, unstaged line keeps its space",
      "No handoff for claude/docs-w. Write docs/handoffs/claude--docs-w.md from "
      "docs/handoffs/TEMPLATE.md only if this work stops unfinished" in out
      and " M docs/ARCHITECTURE.md" in out, out)
write(p8, "docs/handoffs/claude--docs-w.md", "h\n")
_, out, _ = run([PY, "scripts/ai_context.py"], p8)
check("ai_context: branch with handoff -> read pointer",
      "Read handoff: docs/handoffs/claude--docs-w.md" in out, out)
empty = tempfile.mkdtemp(prefix="kit-empty-")
git(empty, "init", "-q", "-b", "claude/chore-ai-workspace")
shutil.copytree(os.path.join(TEMPLATE, "scripts"), os.path.join(empty, "scripts"))
code, out, err = run([PY, "scripts/ai_context.py"], empty)
check("ai_context: repo with no commits -> no crash",
      code == 0 and "no commits yet" in out and "Repository kind: direct" in out, out + err)

# =============================================================== check_state_nogit.py
import time  # noqa: E402

ng = tempfile.mkdtemp(prefix="kit-nogit3-")
write(ng, "docs/handoffs/current.md", "h\n")
write(ng, "docs/ARCHITECTURE.md", "a\n")
write(ng, "src/handoffs/core.py", "x = 1\n")
now = time.time()
for rel, age in (("docs/handoffs/current.md", 30), ("docs/ARCHITECTURE.md", 30),
                 ("src/handoffs/core.py", 10)):
    os.utime(os.path.join(ng, rel), (now - age, now - age))


def nogit():
    env = dict(os.environ, CLAUDE_PROJECT_DIR=ng)
    _, out, _ = run([PY, os.path.join(HOOKS, "check_state_nogit.py")], ng, env=env, stdin="{}")
    return out


out = nogit()
check("nogit: a source package named 'handoffs' still counts as source -> docs reminder",
      blocked(out) and "src/handoffs/core.py" in out and "/update-docs" in out, out)
check("nogit: no demand to update docs/handoffs/current.md",
      "current.md" not in out and "run /handoff" not in out, out)
os.utime(os.path.join(ng, "docs/handoffs/current.md"), (now, now))
out = nogit()
check("nogit: a handoff edit does not count as a docs update",
      blocked(out) and "/update-docs" in out, out)
write(ng, "docs/BACKLOG.md", "- [IDEA] x\n")
out = nogit()
check("nogit: a BACKLOG edit does not count as a docs update",
      blocked(out) and "/update-docs" in out, out)
os.utime(os.path.join(ng, "docs/ARCHITECTURE.md"), (now, now))
out = nogit()
check("nogit: docs newer than source -> silent", out == "", out)

print(f"\n{failures} failure(s)")
sys.exit(failures)
