# ai-workspace maintenance

This repository holds a reusable AI-workflow kit. `template/` is the project kit, not a
live configuration for this checkout. `global/AGENTS.md` is an example global policy, and
`STANDARDS.md` records the standards behind both.

- Read `STANDARDS.md` and `GLOBAL_SETUP.md` before changing the global policy or the
  installer. Keep decisions, proposals and verified behavior distinct.
- Repository kind: reviewed. Work on a task branch named `<type>/<topic>` and open a pull
  request. Merging needs the maintainer's approval.
- Installer checks: `python -m unittest discover -s tests -p test_global_instructions.py -v`.
  Tests use disposable home folders and never install into the real user's directories.
- Hook checks, required after any hook edit:
  `python tests/test_hooks.py template`,
  `python tests/guard_corpus.py template/.claude/hooks/guard.py` and
  `python tests/guard_false_positives.py template/.claude/hooks/guard.py`.
- After you edit `template/` or `INSTANTIATE.md`, rebuild the zip with
  `python make_zip.py` and commit it in the same change.
- Never change permissions, credentials, models, hooks or plugins through the global
  instruction installer.
- Show the actual validation and its limits. Never describe prose, text-matching guards
  or fail-open reminders as a sandbox or as guaranteed enforcement.
- Never commit secrets, personal paths, private project names or installer state
  (receipts and backups).
