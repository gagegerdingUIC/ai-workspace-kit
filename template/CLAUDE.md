@AGENTS.md

<!-- Claude Code layer. Canonical rules live in AGENTS.md (portable across tools) — do not
     duplicate them here, and do not remove the import above: Claude Code does not read
     AGENTS.md natively. Budget: 25 lines. -->

## Automated for you (don't redo manually)

- A SessionStart hook shows the rule for this repository's kind (on the default branch) or
  this branch's handoff (docs/handoffs/, if one exists), plus git status — no need to
  re-read them at start.
- A Stop hook blocks the end of a turn once per session and commit if source changed but
  the docs did not. In a reviewed repository, it also blocks when source changed on the
  default branch. It never asks for a handoff.
- A PreToolUse guard (.claude/hooks/guard.py) denies/asks on protected files and dangerous
  shell commands, in both the Bash and PowerShell tools. If it blocks you: that's
  intentional — tell the user, don't route around it.

## Skills (human-invoked — never wait for auto-trigger)

`/feature-session` · `/data-ops-session` · `/deploy-session` · `/audit` · `/update-docs` · `/handoff`
