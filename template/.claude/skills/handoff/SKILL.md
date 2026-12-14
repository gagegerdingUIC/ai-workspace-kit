---
name: handoff
description: Unfinished or transferred work — write this branch's handoff and promote learnings
disable-model-invocation: true
---

# Handoff

Record where this branch stands so the next session (any tool, any machine) starts oriented.
Use it only when work stops unfinished or moves to another assistant. Finished work lives in
commits and needs no handoff. Four steps, in order:

1. **This branch's handoff** — `docs/handoffs/<branch, "/" replaced by "--">.md`
   (`python scripts/ai_context.py` prints the path). Unfinished work goes on a task branch:
   if you are on the default branch, create a task branch named for the work (for example,
   `git switch -c fix/status-check`). Keep the name of an existing task branch. If the
   handoff file is missing, copy `docs/handoffs/TEMPLATE.md` there. Update each changed section:
   - **Identity:** Updated (date, time, timezone), State, Head at last update.
   - **Completed / Remaining and next action:** facts with file paths; the next action is
     a first command or a bounded edit, not a vague intention.
   - **Decisions and permissions:** what the user decided or authorised this session, and
     what still needs their approval. A handoff never grants permissions.
   - **Verification:** only checks actually run this session, with command, result and
     commit. Inherited or unrun checks are labelled as such. UI changes get a walkthrough.
   - **Working tree / Processes and data:** dirty files, push status, running processes,
     data effects.
   - **Transfer:** the intended successor and first action. Stop the previous writer before
     ownership changes. When authorized and supported, deliver the handoff and verify receipt.
     Otherwise give the user a continuation prompt and identify the step still needed.
   Keep it current, not cumulative: rewrite stale lines instead of appending contradictions.

2. **Promote** — for each item in "Learned and promoted", decide and record:
   - Recurred, or high blast radius → a hard-constraint line in **AGENTS.md** (respect the
     150-line budget — something may have to come out to make room).
   - Mechanically checkable → a pattern in **.claude/hooks/guard.py** or **check_state.py**.
   - Deepens "how X works" → fold into the matching **docs/** file (bump Last verified).
   - None of the above → mark **"history only"**.
   An append-only log that never feeds back never improves anything.

3. **Park ideas** — anything noticed but out of scope goes to **docs/BACKLOG.md** with a
   marker (`[IDEA]`, `[DEFERRED]`, `[REJECTED: <why>]`, `[DONE <date>]`), not into this
   branch's work.

4. **Docs check** — if source changed and no doc was updated, run `/update-docs` now (the
   Stop hook will catch it anyway, but don't make it).

Then commit and push as the Session protocol in AGENTS.md says, with no extra question:
that is standing authorization. The handoff and the code together tell one story.
