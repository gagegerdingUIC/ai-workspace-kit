# Branch handoff

<!-- Write this file only when work stops unfinished or moves to another assistant.
     Finished work lives in commits. Copy it to docs/handoffs/<branch, with "/" replaced by
     "--">.md (fix/status-check -> fix--status-check.md) and fill every section (/handoff).
     It records facts and permissions already given. It never grants new ones. -->

## Identity

- Branch: `<branch>`
- Based on commit: `<sha the branch started from>`
- Head at last update: `<sha>`
- Updated: `<YYYY-MM-DD HH:MM timezone>`
- State: `<in progress / ready for review / blocked / merged>`
- Charter: `<feature / data-ops / deploy / audit / docs>`
- Scope owner: `<task; one writer for this checkout>`

## Objective

The user outcome, accepted constraints, and links to the plan or backlog item. No chat
transcript.

## Completed

Concrete changes with file paths. Distinguish implemented behaviour from proposals.

## Remaining and next action

The first command or bounded edit for the next session, then the remaining acceptance
criteria.

## Decisions and permissions

Accepted decisions, rejected approaches that matter, the user's authorisations, and any
unresolved approval blocks. Never include credentials.

## Verification

Command, working directory, time, result and limitations, tied to a commit. Never present
unrun checks or inherited results as fresh passes. For a user-interface change, add a
walkthrough: how it was launched, the steps taken, what was observed, console errors, and
what was not exercised.

## Learned and promoted

Each thing learned (tool limits, environment quirks, what broke) with its promotion
decision: AGENTS.md rule, guard or hook pattern, docs update, or history only.

## Working tree and transfer

Owned changed files, pre-existing dirty or untracked files, and commit and push status. Only
committed and pushed state transfers to another machine or session.

## Processes and data

Processes this task started and how to stop them, or none. Data effects, migrations, backups
and recovery paths, or none.
