# Operating standards and design rationale

Last reviewed: December 2026.

This document explains the operating standards behind this kit and the reasons for them.
Read it to understand the rules before you adopt or change them. The rule text itself
lives in [global/AGENTS.md](global/AGENTS.md), which an installer copies into Codex and
Claude Code ([GLOBAL_SETUP.md](GLOBAL_SETUP.md)). The project kit applies the same ideas
per repository ([INSTANTIATE.md](INSTANTIATE.md), [README.md](README.md)).

Each section has a status. **Decided** means that the rule is in use and has a stated
reason. **Provisional** means that the direction is agreed, but details may change.
**Open** means that the question is not settled.

The Git, worktree and handoff rules apply to repository work. Ordinary questions and
standalone files keep the general safety, scope and verification rules. They do not need a
Git project or a branch handoff only because a file was written.

These standards are guidance for agents and people. Prose rules and text-matching hooks are
not enforcement and not a sandbox. Section 7 lists the known limits.

## 1. Vocabulary

- **Session**: one chat with one context window. The **owner** is the session that is
  responsible for a task and its checkout.
- **Sub-agent** or **worker**: a child agent with its own fresh context. It does a bounded
  job and returns a summary. A **keeper** is a sub-agent that owns one code area.
- **Branch**: a movable name for the newest commit of one line of work. The default branch
  (`main`, `master` or the configured default) is the trusted one.
- **Checkout**: the files on disk, on one branch at a time. The **root checkout** is the
  repository's original folder. A **worktree** is a second checkout in another folder. Git
  allows a branch in only one worktree at a time.
- **AGENTS.md**: the tool-neutral instruction file that many coding agents read. A
  **wrapper** is a thin tool-specific file, such as `CLAUDE.md`, that points at it.

## 2. Git workflow. Decided

### Why the workflow is light

An earlier version of these rules required a branch, a worktree, a pull request and a
handoff for every task. Measurement showed that most of those steps added work without
adding a check. Pull requests were rarely reviewed, most repositories had no continuous
integration (CI), and overlapping sessions in one repository were the exception rather
than the rule.

So the ceremony now applies only where it protects something. A pull request that nobody
reads is not a review. Your own numbers may differ, and you can choose more review.

### Repository kinds

- A **reviewed** repository uses a task branch, its own worktree and a pull request for
  every task. Only merges land on the default branch.
- A **direct** repository has agents commit to the default branch and push once the
  checks pass. Direct is the default.
- **Direct, from a worktree** is a variant of direct. Agents never edit or pull in the root
  checkout. Each session works in its own worktree and pushes with
  `git push origin HEAD:<default branch>`. Choose it when something depends on the root
  folder, such as an editable install in another project or a running service.

A project declares its kind with a `Repository kind:` line in its AGENTS.md
([template/AGENTS.md](template/AGENTS.md)). The kit's hooks and `scripts/ai_context.py`
read that line. Without it, they treat the project as direct.

Make a repository reviewed when one of these is true:

- It has CI or more than one human collaborator.
- Several sessions often write to it at the same time.
- Its rules reach other repositories, as this kit's rules do.
- A live service or real data runs from its main folder.

If a repository's own instructions or hooks conflict with these rules, the repository wins
until its rules change.

### Lifecycle of one task

| Step | Reviewed repository | Direct repository |
|---|---|---|
| Start | New worktree and task branch, install dependencies | Main folder, `git status`, then `git pull --ff-only` |
| Work and check | Commit on the branch, run checks | Commit on the default branch, run checks |
| Save | Push the branch, open a pull request | `git pull --rebase`, check again if needed, push |
| Merge | Only when the merge is authorized | Nothing extra |
| Clean up | Preserve needed state, remove the task's worktree | Nothing extra |

### A worktree is for a second writer

In a direct repository, the first session works in the main folder with no task branch. A
session that starts while another session writes to that repository uses a worktree on a
short branch. The user turns on the app's worktree option for that session.

In a reviewed repository, one task has one branch, one worktree and one active owning
session. The root checkout belongs to the human. A Codex "Local" chat counts as the root
checkout. A handoff may transfer a branch and its worktree to another assistant after the
previous writer stops. Concurrent tasks use separate worktrees.

Reason: worktrees cost setup time and disk space. They pay off only when two writers would
otherwise share one folder.

### Branch names

New task branches use `<type>/<topic>`, such as `fix/status-check`. The type is `feat`,
`fix`, `docs`, `chore` or `spike`. Names describe the work, not the tool. Do not use AI,
model, provider, tool or author prefixes. Rename an app-generated prefix on a branch you
just created, before you start work. Keep existing names during handoffs and in history.

### Commit and push authorization

The global policy gives standing authorization for the save step in the table above, so
that work is available from other machines. Unfinished work is pushed on a branch. A task
can opt out. The limits are:

1. Before a push to the default branch, run `git log origin/<default branch>..HEAD`. Push
   only this task's reviewed and checked commits. If the log lists anything else, stop and
   report it.
2. If a check fails or cannot finish, do not push to the default branch.
3. For a remote that another person owns, commit on a branch and ask before any push.
4. Never force-push, change remotes or rewrite unrelated history under this authorization.
5. Never commit credentials, tokens, `.env` files, private transcripts, unrelated edits or
   project data files.

Report failed checks, unrun checks and failed uploads honestly. An uploaded branch is not
evidence that a change is ready to merge or deploy. Rule 1 exists because a main folder can
hold older local commits, which a rebase and a push would send along with the task.

A sub-agent commits on its own branch and stops. Only the main agent pushes. Unrelated
sub-agent work starts from the remote default branch, so it carries no unfinished local
commits. In a direct repository, it reaches the default branch after review and checks.

### Merging

A reviewed repository merges through a pull request, and a direct repository uses none. A
push does not authorize a merge. A push never authorizes a deployment, a release or a
message to other people. Squash-merge ordinary branches. Use a merge commit when another
branch is stacked on the one being merged. A repository without a remote merges locally.

### Cleanup

Cleanup is part of finishing a task. First confirm that needed changes are preserved and
that no other session uses the checkout. Leave worktrees that the app created to its
auto-archive. Use `git worktree remove` only for a worktree that your task created. Never
remove a worktree that has unpreserved changes or active users, or one that a service or
scheduled job runs from. Such worktrees can look finished.

### Worktree dependencies and one writer per checkout

Every worktree installs its own dependencies. Never junction or symlink `node_modules` or
`.venv` from another checkout. A shared environment makes tests pass or fail for reasons
that are not in the worktree.

Only one session edits a checkout at a time. Handoff files record state and ownership.
They are not locks, and nothing stops a second session from editing the same folder.

### Recovery

If a bad change reaches the default branch, undo it with a new commit:

1. Run `git revert <commit>`.
2. For a merge commit, run `git revert -m 1 <commit>`.
3. For several commits, run `git revert --no-commit <oldest>^..<newest>`, then commit once.
4. Run the checks and push. No force push is needed.

If a push is rejected because the remote moved, fetch, rebase on the remote default branch,
run the checks again and push. A rehearsal on a throwaway repository with a local bare
remote confirmed these steps.

A revert does not remove a secret or private data. The old commit stays readable. If either
is committed, the agent stops before any revert or push and tells the user. The secret must
be replaced. Rewriting history needs the user's approval.

## 3. Sessions, handoffs and sub-agents

### One outcome per session. Decided

Each session aims at one coherent outcome. Finished work lives in commits. A per-branch
handoff is written only when work stops unfinished or moves to another assistant. Its
default path is `docs/handoffs/<branch with / replaced by -->.md`. Reason: one shared state
file cannot describe several branches worked in parallel worktrees. A handoff records
authorization already given. It cannot grant new permissions.

### Selective delegation. Decided

Delegate when the benefit justifies the overhead. An earlier rule asked for heavy
sub-agent use with no count limit. In practice it handed dependent steps to workers that
one owner could do faster. A small command-line trial of that rule reported 1.6 to 3.6 times
the estimated usage and usually longer runs. Those results do not establish current
desktop-app behavior.

- Keep small tasks and dependent steps with one owner. A large read or a named plan step
  alone does not justify a worker.
- Delegate substantial independent work, required independent judgment, or a bounded task
  with a clear context benefit.
- Allow nested workers when a child has useful independent subtasks. Avoid workers that
  only relay another worker's output.
- Check available usage before expanding a tree of workers. Serializing workers when
  concurrency is limited does not reduce total usage.
- Keep one writer per checkout and the Git rules in section 2.

### Side questions with a small model. Decided

A bounded question that is unrelated to the current task can go to a small-model worker
while the owner continues. In Claude Code, the kit provides a `side-question` agent
definition. It selects the `haiku` model and allows only reading and web lookup tools. It
gets a short fresh brief, not a fork of the whole conversation. Corrections, scope changes
and questions that affect the current task stay with the owner. In other clients, use an
available small model. If none fits, say so and use a fallback.

### Blind test and implementation work. Decided

When a task asks for independent tests, the test author and the implementer share only the
requirements, the interface and an agreed baseline. Neither sees the other's new work
before integration. Freeze both outputs first. Then an integrator runs the combined checks
against the requirements. Resolve failures against the requirements, not by weakening
tests. Separate prompts alone do not prove isolation. If allowance cannot cover the
required work, defer it rather than drop its independence.

### Session sizing and compaction checkpoints. Provisional

- Plan one deliverable per owning session, usually with 2 to 4 verifiable sub-milestones.
- Mark possible compaction points in the plan, preferably after a verified sub-milestone.
- Before a planned compaction, save a checkpoint: constraints, decisions, completed checks,
  unresolved failures, active workers and the next action.
- After two compactions, reassess the session's scope.
- A handoff names its successor and is complete only when the successor receives it.

These numbers are starting heuristics, not limits or measured optima. Prose cannot enforce
blindness or exact compaction timing. Client controls decide when compaction happens, and
model availability depends on the client.

No behavioral evaluation of these delegation and sizing rules has been run. Only static
installation checks exist. Section 8 describes the planned evaluation.

## 4. Model-agnostic layout. Provisional

### Canonical content and thin wrappers

Canonical content lives in the repository. A short root `AGENTS.md` holds commands, hard
rules and a routing table into the docs. Tool-specific files are wrappers:

- `CLAUDE.md` is an `@AGENTS.md` import plus Claude-specific notes. Claude Code loads the
  AGENTS.md content through this import. Keep the import even if a client version
  discovers AGENTS.md on its own, because a CLAUDE.md file can suppress that discovery.
- `.claude/rules/*.md` files with `paths:` patterns can load area context on demand.
- `.claude/agents/*.md` and `.codex/agents/*.toml` can point at shared charters.

Codex reads nested AGENTS.md files only down to the working directory, so the root
routing table is the portable fallback.

### What is portable

- **Portable**: AGENTS.md, skill folders, plain scripts such as `scripts/ai_context.py`
  and `scripts/verify.py`, handoffs and Git.
- **Not portable**: hooks, worktree locations, sub-agent file formats, permissions and
  app-specific session features.

Use testable scripts and supported client controls for mechanical checks. Document the
actual client and environment, and test allowed and blocked cases.

### Keepers

The keeper design has not been piloted yet. Each code area gets a shared charter in
`docs/ai/keepers/<area>.md`: scope, invariants, how to verify, and a "Learned" section that
the keeper appends to. Each tool gets a thin wrapper. AGENTS.md holds a routing map in
CODEOWNERS syntax, such as `src/<package>/engine/** @engine-keeper`, where the last match
wins. A keeper starts read-only and may edit only after its area has tests.

Heavier orchestration, such as agent teams or scripted workflows, stays out of scope until
plain sub-agents are routine.

### Wrapper generators

Hand-written wrappers are fine until a second repository needs the same set. Two
open-source generators are options at that point:
[rulesync](https://github.com/dyoshikawa/rulesync), which can import an existing
CLAUDE.md, and [ruler](https://github.com/intellectronica/ruler), which is simpler and has
a revert command. Both are MIT licensed. Neither was chosen for the global installer, for
the reasons in [GLOBAL_SETUP.md](GLOBAL_SETUP.md).

### Global policy. Decided

[global/AGENTS.md](global/AGENTS.md) is canonical. A standard-library installer copies
complete snapshots into `~/.codex/AGENTS.md` and `~/.claude/CLAUDE.md`. It preserves
existing preferences, refuses unexpected drift and keeps rollback backups. It never
changes permissions, credentials, models, hooks or plugins. A change to global behavior
is a focused, reviewed task, not a side effect of an ordinary project session.

## 5. Communication style. Decided

The rule text is the "Communication style" section of [global/AGENTS.md](global/AGENTS.md).
This section records the reasons and limits.

- **Base:** plain language, the approach of ISO 24495-1:2023, for all text in scope.
- **Add-on:** sentence rules from ASD-STE100 Issue 9, for instructions only. The rule does
  not use the ASD-STE100 dictionary, so writers must not claim STE compliance.
- **Added limit:** writers keep every qualifier, number, unit and limit. A shorter style
  can remove statements of uncertainty by accident, and this limit protects them.
- **In scope:** chat replies, questions to the user, commit messages, pull request text,
  handoffs, documentation, code comments and briefs to other agents. The rule applies to
  new and changed text. It does not call for a rewrite of existing text.
- **Out of scope:** messages sent in the user's voice, writing that follows an external
  venue's style, code and other literal text, and quoted text.
- **Application:** a prose rule only. No tool enforces it.

Alternatives that were not chosen:

- **Strict ASD-STE100.** A short rule cannot hold its dictionary, and agents cannot check
  the dictionary from memory. Public summaries also report that it was not written as a
  general writing standard.
- **Google developer documentation style guide.** It suits software documentation but fits
  other technical writing less well. Its
  [global-audience page](https://developers.google.com/style/translation) (CC BY 4.0) is a
  useful free reference for similar sentence advice.
- **Several standards, chosen by the agent per message.** The standards conflict on details
  such as contractions, and one reply often mixes explanation and steps. In the chosen
  rule, the type of text decides, so the agent makes no style choice.

Evidence, licensing and limits:

- The ASD-STE100 limits of 20 words per step and three stacked nouns come from public
  summaries, including the
  [Wikipedia article](https://en.wikipedia.org/wiki/Simplified_Technical_English). The
  Issue 9 text was not used.
- [ASD](https://www.asd-europe.org/standards-specifications/simplified-technical-english/faq-simplified-technical-english-ste/)
  says that the standard is free to download, but it names no license. Third-party sources
  quote a requirement for ASD's written authority to copy it. That quote was not verified.
  This kit therefore holds no ASD-STE100 text or dictionary.
- The paid text of [ISO 24495-1](https://www.iso.org/standard/78907.html) was not used. The
  rule's first sentence paraphrases public summaries.
- Sample plain-language rewrites of the kit's own text grew noticeably longer and read
  flatter. The style was chosen after reading a sample.
- No test measures how well agents follow the rule.

## 6. Desktop control in Codex. Decided

Codex can control the keyboard, the mouse and foreground windows. The policy requires
explicit permission before each period of such control. Approval to implement, install or
verify a change does not authorize a desktop takeover. Each request names the app and the
actions and waits for a yes. Permission ends when control stops or returns to the user.
Read-only inspection and background work that leave focus and input alone can continue.

Reason: during one approved task, an agent brought an unrelated window to the foreground
without a separate request. A takeover interrupts the person at the machine, so it needs
its own consent.

For browser work, Codex chooses its in-app browser first. In a representative check, the
in-app browser completed live interaction checks through a local preview. If a task cannot
be done there, the agent explains the limitation and asks before it uses an external
browser or desktop control. This is a routing preference, not a permission change.

Both rules are instruction guidance, not mechanical enforcement. In Claude Code's copy of
the policy, the wording limits them to Codex sessions.

## 7. Known limitations

- **Worktree sessions in the Claude Code desktop app run the root checkout's hooks.** A
  worktree session started from the desktop app reads its settings, hooks, skills, agents,
  commands and `.mcp.json` servers from the root checkout
  ([code.claude.com/docs/en/worktrees](https://code.claude.com/docs/en/worktrees)). So a
  root checkout that is behind runs old hooks in every worktree session. The kit's start
  hook warns when the root checkout lacks hook commits that the worktree has. The warning
  watches only `.claude/hooks/` and `.claude/settings.json`, and it works only after the
  root checkout has the warning code. See [INSTANTIATE.md](INSTANTIATE.md) section 5.
- **Hooks are guardrails, not a sandbox.** The guard in
  [template/.claude/hooks/guard.py](template/.claude/hooks/guard.py) matches command text.
  Its docstring lists what it cannot see. Hooks can fail open. Permission flags are gates,
  not containment. Unattended jobs need a reviewed profile
  ([headless/PROFILES.md](headless/PROFILES.md)).
- **Nothing mechanical protects the default branch by default.** The kit's guard blocks
  force pushes, but not a push to `main`. Branch protection and rulesets may be unavailable
  for private repositories on some GitHub plans. Claude Code's auto mode allows pushes to
  the default branch by default. Its documentation says the classifier reads `CLAUDE.md`,
  so the written rule may be what stops a direct push. That was read in the documentation
  and not tested.
- **The worktree rule depends on a person.** A forgotten worktree toggle can still put two
  sessions in one folder.
- **Synced folders.** Never put a `.git` directory inside a file-sync folder
  ([INSTANTIATE.md](INSTANTIATE.md) section 3).
- **Vale is an optional advisory check.** It can check surface features of repository
  documents. It cannot check chat replies or meaning.
- **Instruction length.** Claude's documentation sets a target of under 200 lines for each
  CLAUDE.md file, and adherence tends to drop as the file grows. Check the global policy
  against that target whenever it grows. Keep project AGENTS.md files under about 150
  lines.

## 8. Open questions

- **Behavioral evaluation of selective delegation. Open.** First, seven short cases with
  tools disabled would screen the routing choices. Then four small disposable workflows
  would compare the previous policy with the current one, on the same baseline, model and
  client version. Measures include correctness, usage across all workers, wall time and
  user interventions. The assistant's narration does not count as evidence of spawning or
  compaction. Set a usage ceiling before any model trial.
- **Project hook and skill parity for Codex. Open.** The project kit's hooks target Claude
  Code. Codex adapters, coverage tests, actual environment permissions and checks for
  simultaneous worktrees are not implemented. Contributions are welcome. The global installation does not claim
  hook or skill parity.
- **Keeper and wrapper pilot. Open.** The keeper overlay and a wrapper generator have not
  been tried on a real project.
