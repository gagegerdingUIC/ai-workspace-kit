> Last verified: {{hash}} · {{YYYY-MM-DD}} · Scope: {{everything — narrow as docs split out}}

# Architecture

<!-- Tier rule: one doc while it fits. Past ~300 lines, split by topic (DATA_MODEL.md,
     SUBSYSTEMS.md, SCRIPTS.md…), give each its own `Last verified · Scope:` header, and
     add rows to the AGENTS.md routing table. Same conventions either way.
     Content rule: only what the code doesn't make obvious. No directory listings, no
     dependency lists — agents can discover those faster than they rot here. -->

## How it runs

{{Entry points, runtime, how to start/stop it. Only the non-obvious.}}

## Shape

{{The moving parts and how they talk — the mental model, not the file tree.}}

## Key decisions & gotchas

{{Deliberate quirks a helpful agent might try to "fix". For each: what it is and WHY it is
that way. This section earns the doc its keep.}}

## Config

{{Knobs, env vars, where they live, which matter.}}
