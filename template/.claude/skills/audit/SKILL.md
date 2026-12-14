---
name: audit
description: Read-only drift audit — verify docs, handoffs and git practice match reality, report only
disable-model-invocation: true
---

# Audit (read-only)

Verify the workspace's claims against reality and produce a prioritized drift report.
**Read-only — do not fix anything here.** Fixes go through `/update-docs` (docs) or a
follow-up Feature session (code). Run small audits inline. Delegate independent audit areas
only when their size or need for independent judgment justifies the coordination cost.
Agent availability alone does not justify four workers. Follow the global delegation rule.

**A — docs accuracy.** For each doc under `docs/` (except `docs/handoffs/`,
`docs/history/` and `docs/BACKLOG.md`): verify its countable claims (counts, tables, listed
files, line anchors) against the code its `Scope` header covers. Record each doc's
`Last verified` date; flag any doc whose Scope files changed after that date.

**B — handoff health.** Handoffs exist only for unfinished or transferred work, so a branch
without one is normal. Find each existing handoff: in `docs/handoffs/` on the default
branch, on each unmerged branch (`git show <branch>:docs/handoffs/<branch with "/" ->
"--">.md`) and in each worktree (`git worktree list`). Check that each one is still
current: Is its `Updated` line older than its branch's last commit? Does its "next action"
still make sense against the code? If its branch is merged, is its State `merged`?
"Learned" items without a promotion decision? docs/BACKLOG.md items already shipped but
unmarked?

**C — git practice.** Find the default branch (`git symbolic-ref --short
refs/remotes/origin/HEAD`, else `main` or `master`) and the repository kind (AGENTS.md →
Session protocol). In a direct repository, commits on the default branch are normal. In a
reviewed repository, list direct commits on it: `git log --first-parent --no-merges
<default>`, excluding pull-request squash merges (subjects ending in `(#N)`, or
`gh pr list --state merged`). In both kinds: merged branches or worktrees not cleaned up:
`git branch --merged <default>`, plus branches whose pull request is merged (squash merges
don't show as merged to git), and `git worktree list`. Check newly created task branches for the `<type>/<topic>` form.
Leave existing handoff branches and historical names as recorded.

**D — constraint compliance.** Grep the source for violations of AGENTS.md hard
constraints and conventions: {{the project's greppable rules — banned APIs, mutating
scripts missing a dry-run default, etc.}}

**Report:** findings grouped High / Medium / Low, each with `file:line` and a one-line
"why it matters", ending with a recommended next step (e.g. "run /update-docs",
"Feature session for findings 1–2"). Nothing drifted? Say so plainly.

Cadence: before every deploy, and roughly weekly. Also runnable as a scheduled read-only
headless job (see [`headless/PROFILES.md`](https://github.com/gagegerdingUIC/ai-workspace-kit/blob/main/headless/PROFILES.md) in the
ai-workspace kit repository) — but a
read-only run has no git access: cover only the checks satisfiable without git history,
and explicitly mark the git-based checks as **"not run"**. Never guess them.
