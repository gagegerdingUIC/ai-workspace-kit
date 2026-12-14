"""Install reviewed global instructions in native Codex and Claude Code locations.

Standard library only. Check (the default) and diff never write. Exit status is 0
for success, 1 for a content mismatch, and 2 for an unsafe state or another error.
Receipts detect corruption, not a malicious user who can rewrite the whole state
directory. Keep that directory private and use the same one for every update.
Replacements are atomic per file, not across both files: process termination or
power loss can require recovery from the retained backups.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import uuid


SOURCE = Path(__file__).resolve().parents[1] / "global" / "AGENTS.md"
ROLES = ("codex", "claude")
HASH = re.compile(r"[0-9a-f]{64}\Z")


class PolicyError(Exception):
    """An operation cannot safely continue."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def absolute(path) -> Path:
    return Path(os.path.abspath(os.path.expanduser(os.fspath(path))))


def plain_path(path: Path) -> None:
    """Reject links and Windows reparse points, including existing ancestors."""
    for part in reversed((path, *path.parents)):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise PolicyError(f"Refusing a linked or reparse path: {part}")


def read_optional(path: Path) -> bytes | None:
    plain_path(path)
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def canonical_json(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def receipt_bytes(payload) -> bytes:
    envelope = {"payload": payload, "sha256": sha256(canonical_json(payload))}
    return (json.dumps(envelope, indent=2, ensure_ascii=True) + "\n").encode()


def atomic_write(path: Path, data: bytes) -> None:
    plain_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    plain_path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.",
                                         suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        plain_path(path)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def write_optional(path: Path, data: bytes | None) -> None:
    if data is None:
        plain_path(path)
        path.unlink(missing_ok=True)
    else:
        atomic_write(path, data)


@contextmanager
def state_lock(state: Path):
    plain_path(state)
    state.mkdir(parents=True, exist_ok=True)
    lock = state / "install.lock"
    plain_path(lock)
    try:
        handle = lock.open("x", encoding="ascii")
    except FileExistsError:
        raise PolicyError("State directory is locked. Check for another installer before removing install.lock.") from None
    try:
        handle.close()
        yield
    finally:
        lock.unlink()


def git_revision(repo: Path) -> str | None:
    # Do not accidentally attribute an exported source folder to an ancestor repo.
    if not (repo / ".git").exists():
        return None
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(repo), "rev-parse", "--verify", "HEAD"],
            capture_output=True, text=True, timeout=5, check=False,
        )
        value = result.stdout.strip()
        if result.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
            return value
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def paths(args, source: Path):
    home = absolute(args.home or Path.home())
    # --home deliberately selects a disposable environment and ignores the host's
    # CODEX_HOME; --codex-home can still override it explicitly.
    codex = args.codex_home or (None if args.home else os.environ.get("CODEX_HOME"))
    codex = absolute(codex) if codex else home / ".codex"
    targets = {"codex": codex / "AGENTS.md", "claude": home / ".claude" / "CLAUDE.md"}
    state = absolute(args.state_dir)
    repo = absolute(source.parent.parent)
    if state.is_relative_to(repo):
        raise PolicyError("The state directory must be outside the source repository.")
    if len(set(targets.values())) != len(ROLES) or state in targets.values():
        raise PolicyError("State and native instruction targets must be distinct paths.")
    if any(target.is_relative_to(repo) for target in targets.values()):
        raise PolicyError("Native global instruction targets must be outside the source repository.")
    # The source checkout may sit under a reparse point or a synced folder. Its content
    # is read only and identified by SHA-256; writable targets/state must be plain paths.
    for path in (state, *targets.values()):
        plain_path(path)
    override = codex / "AGENTS.override.md"
    if read_optional(override):
        raise PolicyError(f"Nonempty {override} shadows Codex global instructions; resolve it before continuing.")
    return targets, state


def load_receipt(state: Path, targets):
    """Validate the entire history and every backup before trusting any entry."""
    raw = read_optional(state / "receipt.json")
    if raw is None:
        return {"version": 1, "targets": {r: str(targets[r]) for r in ROLES}, "history": []}
    try:
        envelope = json.loads(raw)
        if set(envelope) != {"payload", "sha256"}:
            raise ValueError()
        payload = envelope["payload"]
        if envelope["sha256"] != sha256(canonical_json(payload)):
            raise ValueError()
        if set(payload) != {"version", "targets", "history"} or type(payload["version"]) is not int or payload["version"] != 1:
            raise ValueError()
        if payload["targets"] != {r: str(targets[r]) for r in ROLES}:
            raise PolicyError("Receipt belongs to different native targets; use their original state directory.")
        if not isinstance(payload["history"], list):
            raise ValueError()
        previous = None
        identifiers = set()
        for entry in payload["history"]:
            if set(entry) != {"id", "source_sha256", "source_git_revision", "originals"}:
                raise ValueError()
            identifier = entry["id"]
            if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier) or identifier in identifiers:
                raise ValueError()
            identifiers.add(identifier)
            if not isinstance(entry["source_sha256"], str) or not HASH.fullmatch(entry["source_sha256"]):
                raise ValueError()
            revision = entry["source_git_revision"]
            if revision is not None and (not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision)):
                raise ValueError()
            if set(entry["originals"]) != set(ROLES):
                raise ValueError()
            for role in ROLES:
                original = entry["originals"][role]
                if set(original) != {"present", "sha256"} or type(original["present"]) is not bool:
                    raise ValueError()
                digest = original["sha256"]
                if original["present"]:
                    if not isinstance(digest, str) or not HASH.fullmatch(digest):
                        raise ValueError()
                    backup = read_optional(state / "backups" / identifier / f"{role}.bin")
                    if backup is None or sha256(backup) != digest:
                        raise PolicyError(f"Backup integrity check failed for {role}; no targets changed.")
                elif digest is not None:
                    raise ValueError()
                if previous is not None and (not original["present"] or digest != previous):
                    raise ValueError()
            previous = entry["source_sha256"]
        return payload
    except (TypeError, KeyError, ValueError, UnicodeError):
        raise PolicyError("Receipt is invalid or changed; no targets changed.") from None


def require_current(current, history, expected):
    if history:
        required = history[-1]["source_sha256"]
        for role in ROLES:
            if current[role] is None or sha256(current[role]) != required:
                raise PolicyError(f"Unknown local change at {role} target; no targets changed.")
    else:
        for role in ROLES:
            if current[role] is not None and (expected is None or sha256(current[role]) != expected):
                raise PolicyError(f"Initial adoption of {role} requires its reviewed --expected-existing-sha256; no targets changed.")


def replace_targets(targets, before, after, state, payload):
    """Preflight both targets, then replace files; recover ordinary write failures."""
    for role in ROLES:
        if read_optional(targets[role]) != before[role]:
            raise PolicyError(f"The {role} target changed during preparation; no targets changed.")
    written = []
    try:
        for role in ROLES:
            if read_optional(targets[role]) != before[role]:
                raise PolicyError(f"The {role} target changed during replacement.")
            if before[role] != after[role]:
                write_optional(targets[role], after[role])
                written.append(role)
        for role in ROLES:
            if read_optional(targets[role]) != after[role]:
                raise PolicyError(f"Post-write verification failed for {role}.")
        atomic_write(state / "receipt.json", receipt_bytes(payload))
    except (OSError, PolicyError) as exc:
        failed_recovery = []
        for role in reversed(written):
            try:
                if read_optional(targets[role]) != after[role]:
                    failed_recovery.append(role)
                    continue
                write_optional(targets[role], before[role])
                if read_optional(targets[role]) != before[role]:
                    failed_recovery.append(role)
            except (OSError, PolicyError):
                failed_recovery.append(role)
        if failed_recovery:
            raise PolicyError("Write failed; retained backups require manual recovery for: "
                              + ", ".join(failed_recovery) + ". Unknown later edits were preserved.") from exc
        raise PolicyError("Write failed; completed target writes were restored. Backups were retained.") from exc


def install(source_data, source, targets, state, payload, current, expected):
    require_current(current, payload["history"], expected)
    digest = sha256(source_data)
    if payload["history"] and payload["history"][-1]["source_sha256"] == digest:
        print("Both native targets already match the installed source; no changes.")
        return 0
    identifier = uuid.uuid4().hex
    originals = {}
    for role in ROLES:
        data = current[role]
        originals[role] = {"present": data is not None, "sha256": sha256(data) if data is not None else None}
        if data is not None:
            atomic_write(state / "backups" / identifier / f"{role}.bin", data)
    entry = {"id": identifier, "source_sha256": digest,
             "source_git_revision": git_revision(source.parent.parent), "originals": originals}
    payload["history"].append(entry)
    replace_targets(targets, current, dict.fromkeys(ROLES, source_data), state, payload)
    print("Installed reviewed instructions for Codex and Claude Code; originals and receipt saved.")
    return 0


def rollback(targets, state, payload, current):
    if not payload["history"]:
        raise PolicyError("No installed generation is available to roll back.")
    require_current(current, payload["history"], None)
    entry = payload["history"][-1]
    restored = {}
    for role in ROLES:
        restored[role] = (read_optional(state / "backups" / entry["id"] / f"{role}.bin")
                          if entry["originals"][role]["present"] else None)
        digest = sha256(restored[role]) if restored[role] is not None else None
        if digest != entry["originals"][role]["sha256"]:
            raise PolicyError("Backup changed during preparation; no targets changed.")
    payload["history"].pop()
    replace_targets(targets, current, restored, state, payload)
    print("Rolled back the latest installation for both native targets; backups retained.")
    return 0


def main(argv=None, *, source_path=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=("check", "diff", "install", "rollback"), default="check")
    parser.add_argument("--state-dir", required=True, help="Private receipt/backup directory outside this repository")
    parser.add_argument("--home", help="Home directory; overrides CODEX_HOME for isolated testing")
    parser.add_argument("--codex-home", help="Explicit Codex home; otherwise CODEX_HOME or HOME/.codex")
    parser.add_argument("--expected-existing-sha256", help="Reviewed SHA-256 of existing files for first adoption only")
    args = parser.parse_args(argv)
    try:
        expected = args.expected_existing_sha256
        if expected is not None:
            expected = expected.lower()
            if not HASH.fullmatch(expected):
                raise PolicyError("Expected SHA-256 must contain exactly 64 hexadecimal characters.")
            if args.mode != "install":
                raise PolicyError("--expected-existing-sha256 applies only to initial install.")
        source = absolute(source_path or SOURCE)
        targets, state = paths(args, source)

        def run():
            payload = load_receipt(state, targets)
            current = {r: read_optional(targets[r]) for r in ROLES}
            if args.mode == "rollback":
                return rollback(targets, state, payload, current)
            try:
                source_data = source.read_bytes()
            except FileNotFoundError:
                source_data = None
            if not source_data or not source_data.strip():
                raise PolicyError("Canonical global/AGENTS.md is missing or empty.")
            if args.mode == "install":
                return install(source_data, source, targets, state, payload, current, expected)
            if payload["history"]:
                require_current(current, payload["history"], None)
            different = False
            for role in ROLES:
                matches = current[role] == source_data
                different |= not matches
                print(f"{role}: {'matches source' if matches else 'differs from source' if current[role] is not None else 'missing'}")
                if args.mode == "diff" and not matches:
                    old = (current[role] or b"").decode("utf-8", errors="replace").splitlines(keepends=True)
                    new = source_data.decode("utf-8", errors="replace").splitlines(keepends=True)
                    for line in difflib.unified_diff(old, new, fromfile=f"{role} installed instructions", tofile="global/AGENTS.md"):
                        print(line, end="" if line.endswith("\n") else "\n")
            if not payload["history"]:
                print("No active installation receipt; existing files require reviewed hashes before adoption.")
            return int(different)

        if args.mode in ("install", "rollback"):
            with state_lock(state):
                return run()
        return run()
    except (PolicyError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
