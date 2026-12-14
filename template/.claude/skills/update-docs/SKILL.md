---
name: update-docs
description: Update the docs to match code changes made this session, surgically
disable-model-invocation: true
---

# Update docs

Make the docs match reality, **surgically** — change only what actually drifted.

1. **Find what changed:** `git status --porcelain` + `git diff`, plus the edits made
   earlier this session.
2. **Map each changed file to its doc** via the `Scope:` headers (line 1 of every doc
   lists the files it covers). Nothing source-facing changed → say so and stop.
3. **For each affected doc**, update only the drifted parts. Verify claims against the
   actual source — don't copy stale wording, don't "improve" unrelated prose.
4. **Bump the `Last verified` header** on every doc touched:
   `> Last verified: <git rev-parse --short HEAD> · <YYYY-MM-DD> · Scope: <unchanged>`.
   (Change the Scope text only if the set of files the doc covers actually changed.)
5. **Report:** which docs changed and the one-line reason for each.

Keep it tight. The goal is docs a future session can trust, not a rewrite.
