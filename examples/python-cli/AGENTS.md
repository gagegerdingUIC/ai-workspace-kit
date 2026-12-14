# mytool — Agent Workspace

<!-- Budget: 150 lines. Every line must pass: "Would removing it cause an agent to make a
     mistake?" Grow only from observed failures; delete rules that stop changing behavior. -->

mytool is a Python CLI that syncs records from the Acme REST API into local JSON/SQLite
caches and generates reports. Solo-maintained, published to PyPI. The things agents get
wrong without being told: the sync is destructive by default on `--live`, the Acme API is
rate-limited (429s are normal, retry with backoff), and the cache format is versioned.

## Commands

- Worktree environment (once per worktree): `uv sync` (creates this worktree's own `.venv`)
- Test: `uv run pytest -q`
- Lint/format: `uv run ruff check . && uv run ruff format --check .`
- All checks: `uv run python scripts/verify.py`
- Run (safe): `uv run mytool sync --dry-run` (never `--live` without the Data/Ops ritual)
- Build: `uv build` · Publish: `uv publish` (release ritual only — guard will ask)

## Session protocol

Repository kind: direct

This repository follows the kit's Git rules for a direct repository. Work
in the main folder on `main`. Start with `git status`, then `git pull --ff-only`. If the
pull fails or the folder has changes you did not make, stop and ask. To finish, review the
diff, run All checks, commit, run `git pull --rebase`, then push to `main`. A session that
starts while another one writes here works in a worktree on a short branch. It pushes with
`git push origin HEAD:main` after a rebase on `origin/main`. Work that stops unfinished
goes on a task branch with a handoff. State lives in files, not chat history:

- **Start:** `python scripts/ai_context.py` prints the repository kind, branch and any
  handoff. Reconcile a handoff with git before editing.
- **Handoff:** `docs/handoffs/<branch, "/" → "--">.md`, from `docs/handoffs/TEMPLATE.md`,
  only when work stops unfinished or moves to another assistant.
- **Charters:** `/feature-session`, `/data-ops-session`, `/deploy-session` (releases),
  `/audit`. Trivial tasks skip them.
- [docs/BACKLOG.md](docs/BACKLOG.md) — parking lot. Check before proposing "new" ideas.

A Stop hook reminds you when source changed but the docs did not. Data/Ops writes to
gitignored caches are invisible to it, so recording them in the commit message and your
final report is on you.

## Definition of done

- Turn the task into a verifiable goal before coding — a failing test, or a command with
  expected output.
- Run the check and show its output. Never claim success without evidence.
- Smoke: `uv run mytool sync --dry-run --fixture tests/fixtures/small.json` exits 0 and
  reports the expected record count.

## Hard constraints

- NEVER commit `.env`, `ACME_API_KEY`, or cache files (`*.sqlite3`).
- NEVER run `mytool sync --live` without the Data/Ops ritual (backup → dry-run → apply →
  verify). The user's caches are their production data.
- NEVER publish (`uv publish` / `twine upload`) without explicit user confirmation in this
  session — releases are `/deploy-session` work.
- NEVER hit the real Acme API in tests — use the fixtures; the API is metered.

## Conventions (non-defaults only)

- Cache schema changes bump `CACHE_VERSION` in `mytool/cache.py` and get a migration
  function — old caches in the wild must keep loading.
- CLI output goes through `mytool/console.py` helpers (respects `--json` mode); never
  bare `print()`.

## Docs

| Working on… | Read first |
|---|---|
| How sync/caching/reporting fit together, API gotchas, config | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |

Every doc starts with `> Last verified: <hash> · <date> · Scope: <files>`. Changed a file?
Update the covering doc and bump its header — or run `/update-docs`.
