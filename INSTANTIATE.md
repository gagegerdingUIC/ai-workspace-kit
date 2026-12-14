# Instantiating a project

Get the files in, fill the blanks, verify — about 30 minutes. Commands are given for Git
Bash; PowerShell forms follow where they differ.

## 1. Get the files in

**Preferred: the zip.** Extract `ai-workspace.zip` directly into the project's root
("extract here" — its contents sit at the zip root, including the hidden `.claude/`
and `.gitignore`). Then check that `.claude/` and `.gitignore` arrived: `ls -a`
(PowerShell: `Get-ChildItem -Force`).

**Or copy from this repo** — the `/.` form matters; glob copies like
`cp -r template/*` silently skip dot-files:

```bash
cp -r template/. /path/to/newrepo/
```

(PowerShell: `robocopy template C:\path\to\newrepo /E /XD __pycache__`. Robocopy exit
codes below 8 mean success; 1 means files were copied.)
The repo's `examples/python-cli/` shows a filled result for comparison.

## 2. Existing project? Merge, don't clobber

- **Existing CLAUDE.md** — move its project-specific content into the matching
  AGENTS.md sections (commands, constraints, conventions), then make CLAUDE.md the
  template's version: the `@AGENTS.md` import + Claude-specific notes only.
- **Existing `.claude/settings.json`** — merge the `hooks` blocks into it rather than
  replacing the file; your existing hooks and these run side by side.
- **Existing docs** — keep them; add the `Last verified · Scope:` header line to each
  and add routing rows in AGENTS.md's Docs table. Don't rewrite content that's true.
- **Existing .gitignore** — append the template's entries you're missing.

## 3. Synced folder (OneDrive/Dropbox/Syncthing)?

**Never put a `.git/` directory inside a synced folder** — sync corrupts it.

**Preferred: keep git, store the repository outside the synced tree.** In the folder, run
`git init --separate-git-dir <path outside the synced tree>` (for an existing repo, the
same command moves its `.git/` there). Only a one-line `.git` pointer file stays in the
folder. Everything else in this guide then applies unchanged.

**Only if the project has no git at all:**

- Replace `check_state.py`'s contents with `check_state_nogit.py` (keep the filename
  `check_state.py` so settings.json needs no change) — it compares file timestamps
  instead of git status.
- Without branches there is one handoff file, `docs/handoffs/current.md`. Write it from
  `docs/handoffs/TEMPLATE.md` only when work stops unfinished or moves to another
  assistant. The start hook shows it automatically outside a git repo. In
  `handoff/SKILL.md` step 1, replace the per-branch path, the `ai_context.py` mention and
  the task-branch step with `docs/handoffs/current.md`.
- Delete `scripts/ai_context.py` (it reads git). The `Repository kind:` line and the branch
  rules in AGENTS.md's Session protocol don't apply, so delete them.
- Use dates, not hashes, in every doc's `Last verified` header.
- In `guard.py`, drop the git deny rules and add `r"git\s+init\b"` to `DENY_SHELL` so a
  future session can't "helpfully" break this.
- Delete `.gitignore`. In `handoff`'s closing step, replace "commit and push" with
  "saved files are the record."

## 4. Fill AGENTS.md

- Replace every `{{...}}` — **Commands first** (exact test/lint/run invocations the
  agent can't guess). Delete sections that don't apply.
- **Choose the repository kind** in the Session protocol, then delete the line's
  `{{...}}` comment. Keep `Repository kind: direct` unless the user chooses
  `direct, from a worktree` or `reviewed` for this project. Direct: agents work on the
  default branch and push once the checks pass. Direct, from a worktree: like direct, but
  agents never edit or pull in the root checkout. Choose it when something depends on that
  folder, such as an editable install in another project or a running service. Each
  session works in its own worktree and pushes with `git push origin HEAD:<default branch>`.
  Reviewed: agents work on task branches in their own worktrees and merge through pull
  requests. The hooks and `scripts/ai_context.py` read this line. Without it, they treat
  the project as direct.
- The **worktree environment** and **All checks** commands matter most: every worktree
  builds its own environment, and checks run with that worktree's interpreter, never
  the root checkout's or the system Python. Test both from a fresh worktree; if tests
  only pass from the root checkout, the commands are wrong. Windows PowerShell 5.1 has
  no `&&`; write such commands as separate steps.
- Keep it **under 150 lines**. Don't add rules speculatively: grow the file only when
  a session actually makes a mistake its absence caused. Never generate it from a
  codebase scan.
- The per-line test: *"Can the agent find this by reading the code? If yes, delete it."*

## 5. Configure the hooks

- `.claude/hooks/check_state.py` — set what counts as source in this project
  (`SOURCE_SUFFIXES` / `SOURCE_PREFIXES`, or `SOURCE_DIRS` in the no-git variant).
- `.claude/hooks/guard.py` — extend `PROTECTED_WRITE`, `DENY_SHELL`, `ASK_SHELL` with
  this project's dangerous operations (deploy/publish commands, mutating-script
  flags, write-once data directories). Defaults cover `.env`/db files, force pushes
  (including `--force-with-lease` and `--mirror`), deleting a drive root or the home
  folder in common Bash, PowerShell and cmd spellings, and `--apply`/`--commit`. Shell
  rules apply to both the Bash and the PowerShell tool. The guard is a text matcher: its
  docstring lists what it cannot see.
- `.claude/settings.json` — the hook commands invoke `python`; on macOS/Linux change
  all three to `python3`. Keep the braces in `${CLAUDE_PROJECT_DIR}` (the bare form
  breaks when hooks run under PowerShell), and keep `PowerShell` in the guard's
  matcher: without it the shell rules silently skip every PowerShell command.
- `scripts/verify.py` — list the project's checks in `CHECKS`.
- **Keep the root checkout's hooks current.** A worktree session started from the Claude
  Code desktop app reads its settings, hooks, skills, agents, commands and `.mcp.json`
  servers from the root checkout. Its `CLAUDE.md` files and `.claude/rules/` still load
  from the worktree. The app also runs the hook commands in the root checkout.
  `CLAUDE_PROJECT_DIR` points there, and only the `cwd` field of the hook input names the
  worktree. A session that moves into a worktree keeps its `CLAUDE_PROJECT_DIR` too.
  (Source: code.claude.com/docs/en/worktrees, sections "What worktrees share with the
  main checkout" and "Ask Claude to create a worktree", checked December 2026.) So a root checkout that is behind runs old hooks in every worktree session,
  whatever the worktree holds. When the worktree has commits that change `.claude/hooks/`
  or `.claude/settings.json` and that the root checkout lacks, the start hook begins with
  a one-line warning. The warning names the root checkout, the number of those commits and
  the newest one. It stays quiet when both checkouts hold the same hook files, for example
  after a squash merge. Once those commits are on the remote default branch, run
  `git pull --ff-only` in the root checkout. This advice assumes that the root checkout is
  on the default branch. The warning asks the agent to tell the user, because the root
  checkout belongs to the user or to another session. Limits: the warning compares the two
  checkouts, not the remote, so a worktree made from an old local branch gets no warning.
  It does not watch skills, agents, commands or `.mcp.json`. It runs from the root checkout
  too, so it works only after that checkout has this version of the hooks.

## 6. Fill the charter skills

- `data-ops-session`: the backup command and verify command.
- `deploy-session`: the runbook steps, hash-verify command, health check, and where
  deploy records go.
- `audit`: the project's greppable constraint checks.
- Delete charters the project can't use yet (no deploys → delete `deploy-session/`,
  its row in AGENTS.md's charter table, **and** its mention in CLAUDE.md's Skills
  line — an agent must never be told to invoke a skill that doesn't exist).
  Rename/repurpose freely: for example, a batch-processing project might rename
  Data/Ops → Batch and Deploy → Publish.

## 7. Seed state and docs

- Do the instantiation itself the way the chosen kind says. **Direct:** work on the
  default branch, commit, and push after the checks pass. **Reviewed:**
  work on a branch (for example, `chore/workspace-setup`) in its own worktree, push it
  and open a pull request. Write a handoff only if the instantiation stops unfinished or
  moves to another assistant.
- `docs/BACKLOG.md`: move in any known "later" items, or delete the placeholder line.
- `docs/ARCHITECTURE.md`: fill only non-obvious content (decisions, gotchas, config).
  Set its `Last verified` header to the current short hash (`git rev-parse --short
  HEAD`) + date — or just the date (no-git), or `unreleased` if the repo has no
  commits yet.
- Sweep for unfilled markers before the first session — zero hits means every fill-in
  was resolved or deleted:
  `grep -rn "{{" AGENTS.md CLAUDE.md docs/ scripts/ .claude/`
  (PowerShell: `Get-ChildItem AGENTS.md, CLAUDE.md, docs, scripts, .claude -Recurse -File | Select-String -SimpleMatch '{{'`).

## 8. Verify the machinery

Run `claude` in the project, then:

- `/context` — confirm AGENTS.md content appears under memory (loaded via CLAUDE.md's
  `@AGENTS.md` import), and eyeball the context budget. If it doesn't appear, the
  core file isn't loading at all.
- The start hook: a new session on the default branch should print the line for the
  project's kind (`Direct repository: ...`, `Direct repository, from a worktree. ...` or
  `Reviewed repository: ...`).
- Make a trivial source edit, then let Claude finish a turn — the Stop hook fires
  when Claude finishes responding; the pass condition is Claude *acknowledging the
  reminder* rather than stopping silently.
- Ask for `git add .env` — the guard should deny it. Check the PowerShell path without
  running anything destructive by feeding the guard a payload. It should print a
  `deny` decision; no output means allow, or an unreadable payload.
  Git Bash: `echo '{"tool_name":"PowerShell","tool_input":{"command":"git add .env"}}' | python .claude/hooks/guard.py`
  PowerShell: `'{"tool_name":"PowerShell","tool_input":{"command":"git add .env"}}' | python .claude/hooks/guard.py`
- `/doctor` — confirm the install and settings (including hooks) are healthy.

## 9. First session

Follow the Session protocol for the project's kind. That's the loop.

- **Direct:** start in the main folder on the default branch with `git status` and
  `git pull --ff-only`. Invoke a charter (`/feature-session` etc.), work, run All checks,
  commit, run `git pull --rebase`, then push.
- **Reviewed:** start a task branch in its own worktree and build that worktree's
  environment. Invoke a charter, work, run All checks, push the branch and open a pull
  request. Merge only with the user's approval.

Use `/handoff` only when work stops unfinished or moves to another assistant.

---

**Cross-tool note.** AGENTS.md is the canonical file: Cursor, Codex, and most other
tools read it natively. Claude Code does **not** read AGENTS.md directly — only via
the `@AGENTS.md` import that is CLAUDE.md's first line. Don't remove that line.

**Where the rules come from.** The machine-wide Git rules (ai-workspace-global-v2) live in
`global/AGENTS.md` in the [ai-workspace kit repository](https://github.com/gagegerdingUIC/ai-workspace-kit), which installs them for Codex and
Claude Code. STANDARDS.md there records the decisions behind them. Each project states
what it needs directly in AGENTS.md's Session protocol: its repository kind and that
kind's workflow.

**Rebuilding the zip** after template edits: `python make_zip.py` in this repo.

**Plugin conversion (later).** Official path: iterate as plain `.claude/` files,
convert when stable. The layout maps 1:1 onto a plugin (hooks → `hooks/hooks.json`,
skills copy over). Distribute via `.claude-plugin/marketplace.json` in a personal git
repo, **omitting** the version field so every push updates all projects. Per-repo
install is then two keys in checked-in `.claude/settings.json`
(`extraKnownMarketplaces` + `enabledPlugins`).
