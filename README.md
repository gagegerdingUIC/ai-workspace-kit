# ai-workspace

A drop-in workspace kit for AI-assisted software development. It targets Claude Code
first, and its core files also work with Codex, Cursor, Copilot and other tools that read
`AGENTS.md`.

The kit has two goals:

- **Efficient sessions.** A fresh session orients itself from small committed files, so
  you do not explain the project again in every chat.
- **Automatable rituals.** Steps that must happen are hooks, scripts and typed commands,
  not prose that the model might forget.

The hooks are text-matching guardrails with documented limits. They are not a sandbox
and do not guarantee enforcement. See [Limits](#limits).

## Quick start

1. Download [`ai-workspace.zip`](ai-workspace.zip) and extract it into the root folder of
   your project. The zip holds the contents of [`template/`](template/) and
   [`INSTANTIATE.md`](INSTANTIATE.md), including the hidden `.claude/` folder and
   `.gitignore`.
2. Follow [`INSTANTIATE.md`](INSTANTIATE.md). It walks you through filling the
   `{{...}}` placeholders in `AGENTS.md`, choosing a repository kind, and configuring the
   hooks for your project.
3. Start a new Claude Code session in the project. The start hook prints the repository
   kind, any handoff for the current branch, and `git status`.

For a filled-in example, see [`examples/python-cli/`](examples/python-cli/).

To get the tests, the global policy and the docs too, clone the whole repository:

```bash
git clone https://github.com/gagegerdingUIC/ai-workspace-kit.git
```

Requirements: Git 2.31 or later and Python 3.10 or later. The hooks and scripts use only
the Python standard library. On older Git versions, some hook checks silently do nothing.

## What the kit contains

1. **Always-loaded core: `AGENTS.md`** (150 lines or fewer). It holds only what an agent
   cannot discover from the code: exact commands, hard rules ordered by blast radius,
   non-default conventions and a routing table into the docs. `CLAUDE.md` is one
   `@AGENTS.md` import plus Claude-specific notes.
2. **Handoffs for unfinished work.** An agent writes
   `docs/handoffs/<branch with "/" replaced by "--">.md` only when work stops unfinished or
   moves to another assistant. Finished work lives in commits. The `Repository kind:`
   line in `AGENTS.md` tells agents how to work:
   - **direct:** work on the default branch and push when checks pass.
   - **direct, from a worktree:** each session works in its own worktree and pushes to
     the default branch. Agents never edit the root checkout.
   - **reviewed:** work on task branches and open pull requests.

   `scripts/ai_context.py` prints the kind and any handoff for the current branch, for any
   tool. `docs/BACKLOG.md` is a parking lot for ideas.
3. **Session charters as slash skills:** `/feature-session`, `/data-ops-session`,
   `/deploy-session` and `/audit`, plus `/update-docs` and `/handoff`. The user invokes
   them explicitly, so the chosen workflow is visible. Check skill support in each client.
4. **A tiered docs knowledge base.** One `docs/ARCHITECTURE.md` while it fits, split by
   topic past about 300 lines. Every doc carries a
   `Last verified: <hash> · <date> · Scope: <files>` header, so doc maintenance is
   mechanical (`/update-docs`) and auditable (`/audit`).
5. **Claude Code hooks:**
   - SessionStart shows the repository kind's rule or this branch's handoff, plus
     `git status`.
   - Stop reminds you when source files changed but the docs did not, and, in a reviewed
     repository, when source changed on the default branch.
   - A PreToolUse guard denies or asks before edits to protected files and before
     dangerous commands, in both the Bash and PowerShell tools.
6. **Headless job profiles:** [`headless/PROFILES.md`](headless/PROFILES.md) classifies
   unattended jobs by the "lethal trifecta" before they are scheduled. Read-only jobs may
   run on the host. Jobs that write or read the web run in a container or WSL2.

## Optional: a global policy for every project

[`global/AGENTS.md`](global/AGENTS.md) is an example of a machine-wide policy for Codex
and Claude Code. [`scripts/global_instructions.py`](scripts/global_instructions.py)
installs it into the tools' native instruction files, keeps backups, detects local edits
and supports a guarded rollback. [`GLOBAL_SETUP.md`](GLOBAL_SETUP.md) explains how to
adapt and install it. This layer is separate from the project kit. You can use either one
alone.

[`STANDARDS.md`](STANDARDS.md) records the operating standards behind both layers and the
reasons for them.

## Evidence behind the design

- **Short core file.** Anthropic's documentation targets under 200 lines for a
  `CLAUDE.md` file. Adherence drops as the file grows, and content that the agent can
  discover from code is pure cost (code.claude.com/docs/en/memory; ETH AGENTbench,
  arXiv:2602.11988).
- **Mechanical checks alongside prose.** Instruction files guide behavior. Scripts and
  hooks give testable checks. Document their coverage and failure behavior separately
  from permission controls and OS containment.
- **Date-stamped state.** The main failure of every memory system is rot: "a verifier
  for the code, no verifier for the memory." Dated `Last verified` headers, a hook that
  notices when the docs lag the code, and the `/audit` sweep are the countermeasure.
- **Typed charters.** Explicit invocation makes the chosen workflow inspectable. Reports
  of missed automatic triggers are motivation, not a measured failure rate.
- **A promotion step.** `/handoff` triages every lesson into a rule, a hook, a doc or
  history, so lessons feed back into the system instead of piling up in a log.
- **Headless security floor.** Permission flags are gates, not containment. Claude
  Code's built-in shell sandbox is not available on native Windows (Anthropic sandboxing
  docs; Simon Willison's "lethal trifecta"; Microsoft's Claude Code GitHub Action
  postmortem).

## Repository map

```
README.md            ← you are here
INSTANTIATE.md       ← per-project setup checklist (also inside the zip)
STANDARDS.md         ← operating standards and the reasons for them
GLOBAL_SETUP.md      ← optional global policy: adapt, install, check, roll back
global/AGENTS.md     ← example global policy
global/claude-agents/side-question.md ← optional Claude Code agent for side questions
scripts/global_instructions.py        ← global policy installer (standard library)
make_zip.py          ← rebuilds ai-workspace.zip from template/ and INSTANTIATE.md
ai-workspace.zip     ← extract-here kit
template/            ← the kit itself; copy into a new repository's root
  AGENTS.md            canonical core ({{fill-ins}} marked)
  CLAUDE.md            @AGENTS.md import + Claude-specific notes
  docs/ARCHITECTURE.md · docs/BACKLOG.md · docs/handoffs/TEMPLATE.md
  scripts/ai_context.py   provider-neutral orientation (kind, branch, status, handoff)
  scripts/verify.py       runs every project check and shows each result
  .claude/settings.json   hook wiring
  .claude/hooks/          session_start.py · check_state.py · guard.py · _hooklib.py
                          check_state_nogit.py (variant for projects without Git)
  .claude/skills/         feature-session · data-ops-session · deploy-session
                          audit · update-docs · handoff
headless/PROFILES.md ← security profiles for unattended jobs
examples/python-cli/ ← worked example for a Python CLI project
tests/               ← checks for the hooks and the installer (not in the zip)
AGENTS.md, CLAUDE.md ← instructions for agents that maintain this repository
LICENSE              ← MIT
.github/workflows/   ← CI: the four test suites and a zip freshness check
```

## Tests

Run from the repository root. All suites use only the standard library and work in
throwaway folders.

```bash
python -m unittest discover -s tests -p test_global_instructions.py -v
python tests/test_hooks.py template
python tests/guard_corpus.py template/.claude/hooks/guard.py
python tests/guard_false_positives.py template/.claude/hooks/guard.py
```

`guard_corpus.py` holds 137 adversarial shell commands with the expected deny, ask or
allow decision. `guard_false_positives.py` holds ordinary development commands that must
stay allowed. After you edit anything in `template/` or `INSTANTIATE.md`, run
`python make_zip.py` to rebuild the zip.

## Limits

- The guard matches command text. A determined or obfuscated command can get past it.
  It is a guardrail against mistakes, not a security boundary.
- Hooks fail open when they cannot run, for example when Python is missing.
- Hooks, skills and permission models differ between clients. The hooks here are written
  for Claude Code. Other tools get the portable parts: `AGENTS.md`, the docs, the
  handoffs and the plain scripts.
- The Claude Code desktop app runs a worktree session's hooks and settings from the root
  checkout. The start hook warns when the root checkout lacks hook commits that the
  worktree has. See `INSTANTIATE.md` section 5.
- Prose rules in `AGENTS.md` and the global policy are guidance. No tool enforces them.

## Maintaining your copy

- Grow `AGENTS.md` only from observed failures. Never auto-generate it. Delete rules that
  stop changing behavior (test by reverting them).
- Review the whole harness against newer models from time to time. Scaffolding pays off
  less as model adherence improves, so be ready to delete process, not only add it.
- Once the `.claude/` layout is stable across a few projects, it maps directly onto a
  Claude Code plugin. A personal plugin marketplace in Git then updates every project from
  one place.

## License

[MIT](LICENSE).
