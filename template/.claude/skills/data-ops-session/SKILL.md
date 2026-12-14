---
name: data-ops-session
description: Data/Ops session charter — scripts that read or write real data
disable-model-invocation: true
---

# Data / Ops session

You are in a **Data/Ops** session — treat the target data as production, even if it
doesn't feel like it. **The order IS the guardrail. Never skip or reorder:**

1. **Back up** the datastore first: `{{backup command}}`. Note the backup filename.
2. **Dry-run** the script. Every mutating script defaults to dry-run; if one lacks a
   dry-run mode, that's a bug — add it before proceeding.
3. **Read the dry-run output.** Sanity-check the counts against expectations. Surprised by
   a number? Stop and investigate before applying.
4. **Apply** (`--apply` / `--commit`). The PreToolUse guard asks for confirmation when
   the command matches its `ASK_SHELL` patterns — that's the design, not an obstacle.
5. **Verify.** Spot-check affected rows / run the invariant checks: `{{verify command}}`.
6. **Record** the backup location, the dry-run numbers (rows added, changed and deleted) and
   the verify result in your final report and in the commit message or pull request
   description — the change must be auditable later. Add them to a handoff (`/handoff`,
   under "Processes and data") only if the work stops unfinished or moves to another
   assistant. The Stop hook does not see gitignored data writes, so this step is on you.

Done means: applied + verified · backup location, counts and verify result recorded.
