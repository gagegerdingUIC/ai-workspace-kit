# Example instantiation — Python CLI project

A filled-in `AGENTS.md` for a hypothetical Python CLI tool ("mytool") that talks to an
external API and publishes to PyPI — chosen because it exercises all three risk surfaces
(data writes, deploys/publishes, external side-effects) in a small project.

What changed from the template, beyond filling `{{...}}`:

- **AGENTS.md** — commands filled for a `uv` + `pytest` + `ruff` project; a real
  Definition-of-done check; the template NEVER-rules specialized (API key, `--live`
  sync, publish) plus one genuinely new constraint (never hit the real Acme API in
  tests); the deploy-uncommitted rule folded into the release ritual; the docs table
  trimmed to the single ARCHITECTURE.md row (tier 1); the Session protocol kept as
  `Repository kind: direct` (solo-maintained, no reviewer) and shortened to that kind.
- **guard.py config** (not shown — same file, edited config block):
  - `ASK_SHELL` += `r"uv\s+publish|twine\s+upload"` (publishing is an external
    side-effect), `r"mytool\s+[^&|;]*--live\b"` (the CLI's own non-dry-run flag).
  - `PROTECTED_WRITE` unchanged (defaults already cover `.env`, db files, keys).
- **check_state.py config** — `SOURCE_SUFFIXES = (".py", ".toml")` so `pyproject.toml`
  changes also trigger the docs reminder.
- **scripts/verify.py** — `CHECKS` lists tests, ruff check and ruff format.
- **deploy-session skill** — repurposed as the *release* ritual (version bump → tag →
  build → `uv publish` behind the guard's ask → verify on PyPI).

Everything else (handoff template, docs/BACKLOG.md, hooks, remaining skills) is used
verbatim.
