---
name: feature-session
description: Feature/Fix session charter — goal-driven build or change work
disable-model-invocation: true
---

# Feature / Fix session

You are in a **Feature/Fix** session. Non-negotiables, in order:

0. **Right place, current state.** Work where AGENTS.md → Session protocol says for this
   repository's kind, with this worktree's own environment (AGENTS.md → Commands). If this
   branch has a handoff, read it and reconcile it with git.
1. **Restate the task as a verifiable goal** before writing code — a failing test to make
   pass, or a command + expected output. If it can't be made checkable, say so and agree
   the closest checkable proxy with the user.
2. **Plan proportionally.** One-sentence diff → no plan, just do it. Multi-file or
   uncertain → a short plan first (each step with its own verify check).
3. **Failing test first** when the project has a test suite; then implement. Requested blind
   authoring is an exception: test and implementation workers may run concurrently from the
   same requirements and interface. Keep their work separate and freeze both outputs before integration.
4. **Surgical changes only.** Touch what the task needs; match surrounding style even if
   you'd do it differently; every changed line must trace to the request. Unrelated dead
   code or drift you notice: mention it (or add it to docs/BACKLOG.md), don't fix it.
5. **Verify with evidence.** Run the "All checks" command from AGENTS.md → Commands, with
   this worktree's interpreter, and show the output. Never claim success without it.
6. **Update the doc** whose `Scope` covers the files you changed (or run `/update-docs`).
7. **Finish as the Session protocol says** for this repository's kind. Use `/handoff` only
   if the work stops unfinished or moves to another assistant.

Done means: checks pass with output shown · docs updated · work committed and pushed as
the Session protocol says.
