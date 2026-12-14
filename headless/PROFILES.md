# Headless Job Profiles

Unattended runs get **classified before they get scheduled**. Classify each job by which
legs of the *lethal trifecta* it holds — **private data · untrusted content · external
comms** — and design every job to break at least one leg. A job holding all three is an
exfiltration attack waiting for a prompt injection (this is proven, not theoretical: the
Claude Code GitHub Action exploit Microsoft documented, and the nx "s1ngularity" attack
that drove locally installed AI CLIs to harvest ~2,300 secrets).

Two facts frame everything below:

- **Permission flags are pre-execution gates, not containment.** `--allowedTools` limits
  what the agent may invoke; it does not constrain what an allowed command does.
- **Native Windows has no OS sandbox for Claude Code.** Isolation on a Windows machine
  means WSL2 or a container, or it doesn't exist.

## Profile R — read-only: may run on the host

For: `/audit` drift sweeps, report generation, log summaries.

Rules: read-only tools only — **no Bash, no web tools, no MCP**. Host-safe precisely
because the job cannot write or reach out (it drops the external-comms leg).

```bash
claude -p "/audit" --allowedTools "Read,Grep,Glob" --max-turns 40 --output-format json
```

Note: with no Bash there is no git, so this profile covers only the audit checks
satisfiable from file contents — the audit skill is written to mark git-based staleness
checks "not run" rather than guess. (Don't be tempted to allowlist git "read" commands:
`git log`/`git diff` accept `--output=<file>` and can write files.)

- `-p` **silently disables folder-trust verification** — the job directory's `.claude/`
  (settings, hooks, MCP config) becomes trusted with no human gate. Pin jobs to fixed,
  version-controlled directories and review their `.claude/` like production code.
- **Output and logs can contain verbatim secrets the agent read** (.env contents, DB
  rows, PII). Route output to a restricted location; never commit transcripts.
- Windows scheduling: Task Scheduler → run the command with output redirected to a file
  only the job owner can read. Start with a weekly cadence; review output for a few runs
  before trusting the summary line.

## Profile W — write-capable or web-reading: contained only

For: doc-fix PRs, dependency bumps, batch migrations, anything using web tools.

- Runs in **WSL2 or a devcontainer with default-deny egress** (allowlist only the domains
  the job needs). Never on the native-Windows host.
- **The container protects the host, not what's inside it.** Do not mount production
  data, host `.env`, or `~/.ssh` into the job. Short-lived, minimally-scoped tokens only.
  If using the sandbox runtime, explicitly deny/mask credentials — the default read
  policy does not exclude `~/.ssh`/`~/.aws`.
- **Writes land as branches/PRs** — never direct pushes to the default branch. The PR is
  the human approval step.
- `--max-turns` and budget caps on every job; a Notification hook on permission prompts
  so a stalled run doesn't impersonate a working one.
- **Pilot on 2–3 items** before scaling any batch job.

## Host hardening (once per machine that holds real data)

- Set `permissions.disableBypassPermissionsMode` in managed settings — the nx attack
  specifically weaponized `--dangerously-skip-permissions` on developer machines. Model
  refusal blunted it; refusal is a bonus, never a control.
- Keep long-lived credentials off disk where avoidable; prefer short-lived tokens minted
  per job.
- Review the allowlist/denylist pair together after every change — a widened allow on one
  side can silently undo a restriction on the other.
