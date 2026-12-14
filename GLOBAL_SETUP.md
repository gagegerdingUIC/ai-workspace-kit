# Global instructions for Codex and Claude Code

This guide explains how to install one global policy file for both Codex and Claude Code.
It covers what the installer does, how to adopt it the first time, how to update, and how
to roll back. It also explains how to check that each client loads the policy.

## Scope

`global/AGENTS.md` is the canonical global policy. The copy in this repository is an
example. Edit it to match your own preferences before you install it. The design
decisions behind the policy are recorded in `STANDARDS.md`.

The installer copies the complete policy into each tool's native instruction file. Startup
then does not depend on a synced folder, a symlink, an import from outside the project, or
a synchronization hook.

This installs **instructions**, not equivalent enforcement:

- Codex and Claude Code have different permission models, hook contracts and supported
  execution environments. The same text does not give the same controls in both.
- Instructions guide the model. A matching file hash proves that the file was installed.
  It does not prove that the model obeys it.
- Host instructions, system instructions and enforced controls take precedence over this
  policy. Project instructions may refine its defaults.
- The installer does not cover web chat products, other computers, or sessions that are
  already running. On another computer, install the same reviewed source revision there
  and check native loading again.
- Start a fresh session after each install. A running session may keep the old text.

The installer never changes permissions, credentials, models, hooks, plugins, or other
client settings.

## Requirements

- Python 3.10 or later. The installer uses only the standard library.
- A Git checkout of this repository that contains the policy revision you reviewed.

`.gitattributes` turns off line-ending conversion for `global/AGENTS.md`. This keeps its
bytes, and so its SHA-256 hash, the same on Windows, macOS and Linux checkouts.

## Files and roles

| File | Role |
|---|---|
| `global/AGENTS.md` | Canonical source. Change it through a reviewed task in this repository. |
| `~/.codex/AGENTS.md` | Installed Codex copy. If `CODEX_HOME` is set, the target is `$CODEX_HOME/AGENTS.md`. |
| `~/.claude/CLAUDE.md` | Installed Claude Code copy. |
| `global/claude-agents/side-question.md` | Optional Claude Code agent for unrelated side questions. Copy it by hand (see below). |
| `~/.claude/agents/side-question.md` | Installed copy of the optional side-question agent. The installer does not manage it. |
| `AGENTS.md`, `CLAUDE.md` at this repository root | Instructions for maintaining the kit itself. They are not installed globally. |

Both installed copies receive the same bytes. Sections that name one client, such as the
Codex browser rule, are still present in the Claude Code copy.

### Codex override files

A nonempty `AGENTS.override.md` in the Codex home takes precedence over `AGENTS.md` there.
The installer stops with an error if it finds one, because the installed policy would be
hidden. Review that file, move its content into `global/AGENTS.md` if you want to keep it,
and then remove or empty it.

### Conflicts with host instructions

A client's own built-in instructions may conflict with the policy. For example, a desktop
app may tell the agent to offer a new session for unrelated work, or to create a branch
before it commits on the default branch. Host text wins in that case. After an install,
check such rules in a fresh session of each client that you use.

## Choose a private state directory

The installer keeps a receipt and backups of the files it replaced. Put this state
directory in a private location:

- outside every Git checkout, so that backups of personal instructions are never committed
- outside synced folders, such as Dropbox, iCloud Drive, or a Documents folder that a cloud
  service backs up
- in the same place for every later install and rollback

The installer rejects a state directory inside the source repository. It also rejects
symlinked or reparse-point paths for the state directory and the native targets,
including a linked parent folder anywhere above them. On macOS, `/var` and `/tmp` link to
`/private/...`, so pass the resolved path if you keep state there.

The examples below use these locations. Any private folder works.

```bash
# Linux or macOS
POLICY_STATE="$HOME/.local/state/ai-workspace/global-instructions"
```

```powershell
# Windows PowerShell
$policyState = Join-Path $env:USERPROFILE 'AppData\Local\ai-workspace\global-instructions'
```

On Windows, a packaged desktop app may redirect its writes under `AppData\Local` to a
private per-app folder. If you ran the installer from such an app's terminal, the receipt
may be in that redirected folder. If another shell reports no receipt, find the folder that
the app used and pass that folder as `--state-dir`.

## Commands

Run every command from the root of this repository. The general form is:

```text
python scripts/global_instructions.py [check|diff|install|rollback] --state-dir DIR
    [--expected-existing-sha256 HASH] [--codex-home DIR] [--home DIR]
```

| Mode | Effect |
|---|---|
| `check` | The default. Reads both targets and reports whether each matches the source. Writes nothing. |
| `diff` | Like `check`, and also prints a unified diff for each target that differs. Writes nothing. |
| `install` | Backs up the current targets, writes the source to both, and records a receipt. |
| `rollback` | Restores the files that the latest install replaced, and removes that install from the receipt. |

Exit status 0 means success or a match. Exit status 1 means a target differs from the
source. Exit status 2 means an unsafe state or another error. On exit status 2, no target
was changed, unless the message asks for manual recovery.

Other options:

- `--expected-existing-sha256 HASH` is accepted only by `install`. It is needed only for the
  first adoption, when native files already exist.
- `--codex-home DIR` selects a Codex home explicitly. Without it, the installer uses
  `CODEX_HOME`, or `~/.codex` if that variable is not set. Use the Codex home that your
  client actually uses, not an unrelated second installation.
- `--home DIR` selects a different home directory. It also ignores `CODEX_HOME`. Use it
  for disposable tests.

On Linux and macOS, use `python3` if `python` is not Python 3.

### 1. Check and review

```bash
python scripts/global_instructions.py check --state-dir "$POLICY_STATE"
python scripts/global_instructions.py diff --state-dir "$POLICY_STATE"
```

```powershell
python scripts/global_instructions.py check --state-dir $policyState
python scripts/global_instructions.py diff --state-dir $policyState
```

Before the first install, `check` reports that there is no receipt and that existing files
need a reviewed hash. Read the diff, and read both native files.

### 2. First adoption

The first install must not overwrite instructions that you have not reviewed. The rules are:

- If neither native file exists, run `install` without a hash.
- If one or both files exist, every existing file must have the same SHA-256 hash, and you
  must pass that hash with `--expected-existing-sha256`.
- If the two existing files differ, reconcile them first. Copy the preferences that you
  want to keep into `global/AGENTS.md`. Save your own copy of both files. Then make the two
  native files identical before you compute the hash.

Compute the hash of the existing files. Check the Codex file in `$CODEX_HOME` if that
variable is set.

```bash
# Linux (on macOS, use: shasum -a 256)
sha256sum ~/.codex/AGENTS.md ~/.claude/CLAUDE.md
```

```powershell
Get-FileHash -Algorithm SHA256 -Path "$HOME\.codex\AGENTS.md", "$HOME\.claude\CLAUDE.md"
```

PowerShell prints the hash in upper case. The installer accepts either case.

Install with the reviewed hash:

```bash
python scripts/global_instructions.py install --state-dir "$POLICY_STATE" --expected-existing-sha256 <64-hex-hash>
python scripts/global_instructions.py check --state-dir "$POLICY_STATE"
```

```powershell
python scripts/global_instructions.py install --state-dir $policyState --expected-existing-sha256 <64-hex-hash>
python scripts/global_instructions.py check --state-dir $policyState
```

### 3. Later updates

After you review and commit a change to `global/AGENTS.md`, review the diff and install
again. Later installs use the receipt, so they need no hash.

```bash
python scripts/global_instructions.py diff --state-dir "$POLICY_STATE"
python scripts/global_instructions.py install --state-dir "$POLICY_STATE"
python scripts/global_instructions.py check --state-dir "$POLICY_STATE"
```

```powershell
python scripts/global_instructions.py diff --state-dir $policyState
python scripts/global_instructions.py install --state-dir $policyState
python scripts/global_instructions.py check --state-dir $policyState
```

If the source has not changed, `install` reports that there is nothing to do.

### 4. Roll back

To undo the latest install, run `rollback` as a separate step. Run it again to undo the
install before that.

```bash
python scripts/global_instructions.py rollback --state-dir "$POLICY_STATE"
```

```powershell
python scripts/global_instructions.py rollback --state-dir $policyState
```

A rollback of the first install restores the original files. If a native file did not
exist before the first install, the rollback removes it. `rollback` does not need the
current source file.

### How the installer protects your files

- An install records the source hash, the Git revision if available, and the hash of
  each backed-up original. It backs up the originals before it writes.
- Before an install, a rollback or a check, the installer compares both targets with the
  hash of the last install. If either file changed since then, it stops and reports the
  difference. It never overwrites a local edit silently.
- A rollback runs only if both targets still match the last install and the backups are
  intact.
- Do not edit the receipt or the backups by hand. Do not switch to a new state directory to
  get past a mismatch. Instead, reconcile the edited file with the source.
- The source hash identifies the exact content. A recorded Git revision alone does not
  prove that the checkout was clean.
- Each file is replaced atomically, but the two files are not replaced together as one
  step. A power loss or a killed process during an install can leave one file changed. If
  that happens, recover from the retained backups.
- Receipt checks detect accidental corruption. They do not stop an attacker who can
  rewrite the whole state directory.
- The receipt and the backups contain your personal instructions. Do not commit them.

## Optional side-question agent

`global/claude-agents/side-question.md` defines a small Claude Code agent. The policy's
sub-agent section refers to it. The installer does not manage this file. To install it:

1. Check that `~/.claude/agents/side-question.md` does not exist.
2. If the target exists, stop and compare it with the source. Do not overwrite it.
3. Copy the committed source file to the target.
4. Compare the SHA-256 hashes of the source and the target.
5. Record the revision and the hash next to your installer state, outside Git.

To remove it, delete the target only if it still matches the recorded hash. If it has
changed, keep it and reconcile the difference first. This copy changes no settings,
permissions, hooks, plugins or model choices.

## Check that each client loads the policy

Each check gives a different level of evidence. Report which levels you checked. Do not
report a planned check as a result.

1. **File check:** `check` reports that both native files match the source bytes.
2. **Codex CLI:** in a disposable folder, run a fresh `codex debug prompt-input --disable hooks`.
   Confirm that the rendered model input contains the policy identifier
   `ai-workspace-global-v2`. Repeat in a folder that has its own project `AGENTS.md` with a
   unique marker. This confirms that project and global guidance load together. Keep the
   full prompt output private, and report only the relevant findings.
3. **Claude Code:** run a fresh print-mode probe with no tools. Ask for the global policy
   identifier and a project marker without giving the expected answers. Confirm that it
   reports both, with no tool-use events. Keep normal instruction discovery. Options such
   as `--bare` or `--safe-mode` change discovery and make the test invalid. Turn off hooks
   for the probe, and first check for managed hooks or managed settings. This is
   behavioral evidence, not a complete dump of Claude's prompt.
4. **Desktop apps:** ask a fresh desktop chat about the policy. A CLI check is not an
   end-to-end test of a desktop app.

For the Claude Code probe, these separate arguments have worked in the past. Check each
one against `claude --help` for your version, because options change between versions:
`-p`, `--no-session-persistence`, `--output-format stream-json`, `--verbose`,
`--disallowedTools *`, `--strict-mcp-config`, `--disable-slash-commands`, and `--settings`
with the JSON object `{"disableAllHooks":true,"autoMemoryEnabled":false}`.

These probes test instruction discovery. They do not test real worktree editing, and they
do not show that the two clients have the same security controls.

## Automated tests

The installer tests use disposable home directories. They never install into your real
home directory.

```bash
python -m unittest discover -s tests -p test_global_instructions.py -v
```

The tests cover original-file backups, identical native outputs, repeated installs,
rejection of unexpected local edits, protected rollback, backup integrity, override
detection, and a repeated upgrade and rollback sequence. Some tests also check the policy
text itself: section headings, a few safety phrases, the communication-style limits and a
size under 32 KiB, which the suite treats as the default Codex instruction size limit. When
you adapt `global/AGENTS.md`, update the matching assertions at the end of
`tests/test_global_instructions.py` too. One test needs permission to create symlinks.
Hosts that do not permit symlinks skip it. After a real install, inspect both targets.

## Why this implementation

Native Markdown loading and Git remain the shared mechanisms. Rulesync supports global
Codex and Claude targets and drift checks. It adds its own source format, and it does not
document the guarded rollback needed here. Ruler supports backup and revert. Its inspected
v0.3.44 restore copies backups over targets without comparing their current installed
hash. A small standard-library installer supplies only installation, drift checks and
guarded rollback. No upstream implementation code was copied. Both evaluated projects are
MIT licensed. Their documentation and test inventories are upstream evidence, not local
validation.

Sources reviewed in October 2026:

- [Codex instruction loading](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Codex prompt diagnostics](https://learn.chatgpt.com/docs/developer-commands?surface=cli#codex-debug-prompt-input)
- [Codex approvals and security](https://learn.chatgpt.com/docs/agent-approvals-security)
- [Codex hook contract](https://learn.chatgpt.com/docs/hooks): notably, an unsupported
  `permissionDecision: "ask"` is not a portable Claude-to-Codex approval control.
- [Claude shared instructions](https://code.claude.com/docs/en/memory#share-one-file-with-other-coding-tools)
- [Claude CLI](https://code.claude.com/docs/en/cli-reference) and
  [sandbox boundaries](https://code.claude.com/docs/en/sandboxing)
- [Rulesync global mode](https://rulesync.dyoshikawa.com/guide/global-mode.html),
  [checks](https://rulesync.dyoshikawa.com/guide/dry-run),
  [Windows installation](https://rulesync.dyoshikawa.com/getting-started/installation);
  evaluated release v38.0.0.
- [Ruler](https://github.com/intellectronica/ruler) and
  [v0.3.44 restore source](https://github.com/intellectronica/ruler/blob/v0.3.44/src/core/revert-engine.ts#L133).

## Not covered

- Skills and hook adapters for each client. The project template in `template/` has its
  own hooks, and the global installer does not install them.
- Proof that Codex and Claude Code give the same permissions or containment.
- Scheduled reviews or automatic changes to the policy. Change the policy through a
  focused, reviewed task in this repository, and keep proposed changes with their evidence.
