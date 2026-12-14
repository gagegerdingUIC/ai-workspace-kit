# {{PROJECT_NAME}} — Agent Workspace

<!-- Budget: 150 lines. Every line must pass: "Would removing it cause an agent to make a
     mistake?" If the agent can discover it by reading the code, delete it. Grow this file
     only from observed failures; delete rules that stop changing behavior. -->

{{One short paragraph: what this project is, who uses it, and what matters most.
3–4 sentences. Not a feature list — the things an agent would get wrong without it.}}

## Commands

<!-- Exact invocations an agent can't guess. Complete but minimal. -->

- Worktree environment (run once per worktree; never reuse or link the root checkout's):
  `{{e.g. py -3.11 -m venv .venv}}` then `{{.venv\Scripts\python -m pip install -e .[dev]}}`
- Test: `{{.venv\Scripts\python -m pytest -q}}`
- Lint/format: `{{ruff check . ; ruff format --check .}}`
- All checks: `{{.venv\Scripts\python scripts\verify.py}}` (with this worktree's interpreter:
  runs every check, shows each result, exit code ≠ 0 if any failed)
- Run: `{{python -m package ...}}`
- {{Build / package / deploy commands, if any}}

## Session protocol

Repository kind: direct  <!-- {{direct; direct, from a worktree; or reviewed. Keep direct unless the user chooses another kind for this project.}} -->

Agents follow these Git rules for this repository's kind:

- **Direct:** work in the main folder on the default branch. Start with `git status`, then
  `git pull --ff-only` if there is a remote. If the pull fails or the folder has changes
  you did not make, stop and ask. To finish, review the diff, run All checks, commit, run
  `git pull --rebase`, then push to the default branch. A session that starts while another
  one writes here works in a worktree on a short branch. It pushes with
  `git push origin HEAD:<default branch>` after a rebase on the remote default branch.
- **Direct, from a worktree:** like direct, but agents never edit or pull in the root
  checkout. Each session works in its own worktree. It finishes with a rebase on the remote
  default branch and `git push origin HEAD:<default branch>`. A branch with an open pull
  request keeps that route: it pushes to its own branch. The user updates the root checkout.
- **Reviewed:** work on a task branch in its own worktree, and never edit the default
  branch. Push the branch and open a pull request. Merge only with the user's approval.
- **Unfinished work:** if work stops unfinished or moves to another assistant, commit it on
  a task branch, push that branch and write a handoff.

Name new task branches `<type>/<topic>`, such as `fix/status-check`. Choose `feat`, `fix`,
`docs`, `chore` or `spike`. Keep the existing branch name when taking over a task.

State lives in files, not chat history:

- **Start:** `python scripts/ai_context.py` prints the repository kind, branch, HEAD,
  working tree and any handoff. Claude Code's SessionStart hook shows the kind's rule, any
  handoff and git status for you. Reconcile a handoff with git before editing: it can be
  stale, and it never grants permissions.
- **Handoff:** write `docs/handoffs/<branch, with "/" replaced by "--">.md` from
  [docs/handoffs/TEMPLATE.md](docs/handoffs/TEMPLATE.md) only when work stops unfinished or
  moves to another assistant. Finished work lives in commits.
- **Charters:** real work starts by invoking the matching charter skill. Trivial tasks
  (one-sentence diffs, quick questions) skip charters.

| Charter | Invoke | Non-negotiables |
|---|---|---|
| Feature / Fix | `/feature-session` | verifiable goal first; failing test; surgical diff; evidence shown |
| Data / Ops | `/data-ops-session` | backup → dry-run → read it → apply → verify |
| Deploy | `/deploy-session` | committed code only; hash-verify the target; health check |
| Audit / Upkeep | `/audit` | read-only: find, don't fix |

- [docs/BACKLOG.md](docs/BACKLOG.md) — parking lot. Check before proposing "new" ideas;
  some are [REJECTED] with reasons.

A Stop hook reminds you when source changed but the docs did not. In a reviewed repository,
it also warns when source changed on the default branch.

## Definition of done

Done means a check passed, not that the work looks finished:

- Turn the task into a verifiable goal **before coding** — a failing test to make pass, or
  a command with an expected output.
- Run the check and **show its output**. Never claim success without evidence.
- {{Project-specific verification, e.g. "smoke test: <command> against scratch data"}}

## Hard constraints

<!-- Ordered by blast radius. A text-matching PreToolUse guard catches some mechanical ones
     (a guardrail, not a sandbox) — if it blocks you, that's intentional: surface it to the user, don't route around it. -->

- NEVER commit `.env`, credentials, tokens, or data files.
- NEVER mutate real data without the Data/Ops ritual (backup → dry-run → apply → verify).
- NEVER deploy uncommitted code.
- NEVER perform external side-effects (publish, send, call paid APIs) without explicit
  user confirmation in this session.
- {{Project-specific NEVER/ALWAYS rules, added one at a time as failures reveal them.}}

## Conventions (non-defaults only)

<!-- Only what differs from language/framework defaults. -->

- {{e.g. "For timestamps use util.now() — never datetime.utcnow() (naive-UTC everywhere)."}}
- {{e.g. layout or naming rules that aren't inferable from existing code}}

## Docs

Read the doc before scraping source. If a doc is wrong or missing something you had to
discover from code, **fixing it is part of the task**, not extra.

| Working on… | Read first |
|---|---|
| How the system fits together, key decisions, config | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| {{Add rows as the docs split out: data model, subsystems, scripts…}} | |

Every doc starts with `> Last verified: <hash> · <date> · Scope: <files it covers>`
(except docs/BACKLOG.md, docs/handoffs/ and docs/history/, which are records, not docs).
Changed a file? Update the doc whose Scope covers it and bump its header — or run
`/update-docs`.
