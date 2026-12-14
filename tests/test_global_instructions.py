"""Disposable integration tests: python tests/test_global_instructions.py."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "global_instructions.py"
POLICY = Path(__file__).resolve().parents[1] / "global" / "AGENTS.md"
SPEC = importlib.util.spec_from_file_location("global_instructions", SCRIPT)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class GlobalInstructionsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="global-instructions-", dir=os.environ.get("AI_WORKSPACE_TEST_TMP"))
        self.addCleanup(self.temp.cleanup)
        # Resolve links such as macOS /var -> /private/var: the installer rejects linked ancestors.
        self.root = Path(self.temp.name).resolve()
        self.home = self.root / "home"
        self.state = self.root / "state"
        self.source = self.root / "repo" / "global" / "AGENTS.md"
        self.source.parent.mkdir(parents=True)
        self.original = b"# Existing preferences\r\nKeep exact original bytes.\r\n"
        self.first = self.original + b"\n# Operating baseline\nTask branches and verified handoffs.\n"
        self.source.write_bytes(self.first)
        self.targets = {"codex": self.home / ".codex" / "AGENTS.md",
                        "claude": self.home / ".claude" / "CLAUDE.md"}
        for path in self.targets.values():
            path.parent.mkdir(parents=True)
            path.write_bytes(self.original)

    def call(self, mode="check", *extra, expected=None, state=None, source=None):
        args = [mode, "--home", str(self.home), "--state-dir", str(state or self.state), *extra]
        if expected is not None:
            args += ["--expected-existing-sha256", expected]
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = installer.main(args, source_path=source or self.source)
        return code, output.getvalue()

    def adopt(self):
        code, out = self.call("install", expected=installer.sha256(self.original))
        self.assertEqual(code, 0, out)

    def snapshot(self):
        return {r: p.read_bytes() if p.exists() else None for r, p in self.targets.items()}

    def payload(self):
        return json.loads((self.state / "receipt.json").read_bytes())["payload"]

    def rewrite_payload(self, payload):
        (self.state / "receipt.json").write_bytes(installer.receipt_bytes(payload))

    def test_default_check_and_diff_are_read_only(self):
        before = self.snapshot()
        self.assertEqual(self.call()[0], 1)
        code, out = self.call("diff")
        self.assertEqual(code, 1, out)
        self.assertIn("+# Operating baseline", out)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.state.exists())
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = installer.main(["--home", str(self.home), "--state-dir", str(self.state)], source_path=self.source)
        self.assertEqual(code, 1)
        self.assertFalse(self.state.exists())

    def test_adoption_preserves_original_bytes_and_is_idempotent(self):
        self.adopt()
        self.assertEqual(self.snapshot(), dict.fromkeys(installer.ROLES, self.first))
        receipt = self.payload()
        self.assertEqual(len(receipt["history"]), 1)
        entry = receipt["history"][0]
        self.assertEqual(entry["source_sha256"], installer.sha256(self.first))
        for role in installer.ROLES:
            self.assertEqual((self.state / "backups" / entry["id"] / f"{role}.bin").read_bytes(), self.original)
        manifest_before = (self.state / "receipt.json").read_bytes()
        self.assertEqual(self.call("install")[0], 0)
        self.assertEqual((self.state / "receipt.json").read_bytes(), manifest_before)
        self.assertEqual(self.call()[0], 0)

    def test_initial_adoption_rejects_unknown_files_before_writes(self):
        self.targets["claude"].write_bytes(b"Different existing preferences")
        before = self.snapshot()
        self.assertEqual(self.call("install", expected=installer.sha256(self.original))[0], 2)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.state / "receipt.json").exists())
        self.assertEqual(self.call("install")[0], 2)

    def test_missing_target_is_created_then_removed_by_rollback(self):
        self.targets["claude"].unlink()
        self.adopt()
        self.assertTrue(self.targets["claude"].exists())
        self.assertEqual(self.call("rollback")[0], 0)
        self.assertEqual(self.targets["codex"].read_bytes(), self.original)
        self.assertFalse(self.targets["claude"].exists())

    def test_both_missing_targets_need_no_existing_hash(self):
        for path in self.targets.values():
            path.unlink()
        self.assertEqual(self.call("install")[0], 0)
        self.assertEqual(self.call("rollback")[0], 0)
        self.assertEqual(self.snapshot(), dict.fromkeys(installer.ROLES, None))

    def test_install_and_rollback_reject_later_edits_before_any_restore(self):
        self.adopt()
        self.targets["claude"].write_bytes(b"Later user edit")
        self.source.write_bytes(self.first + b"An upgrade\n")
        before = self.snapshot()
        receipt = (self.state / "receipt.json").read_bytes()
        for mode in ("install", "rollback", "check"):
            self.assertEqual(self.call(mode)[0], 2)
            self.assertEqual(self.snapshot(), before)
            self.assertEqual((self.state / "receipt.json").read_bytes(), receipt)

    def test_deleted_managed_target_is_drift(self):
        self.adopt()
        self.targets["claude"].unlink()
        before = self.snapshot()
        self.assertEqual(self.call("install")[0], 2)
        self.assertEqual(self.call("rollback")[0], 2)
        self.assertEqual(self.snapshot(), before)

    def test_sequential_upgrades_and_rollbacks(self):
        self.adopt()
        second = self.first + b"\nSecond reviewed baseline\n"
        self.source.write_bytes(second)
        self.assertEqual(self.call()[0], 1)
        self.assertEqual(self.call("install")[0], 0)
        self.assertEqual(len(self.payload()["history"]), 2)
        self.assertEqual(self.call("rollback")[0], 0)
        self.assertEqual(self.snapshot(), dict.fromkeys(installer.ROLES, self.first))
        self.assertEqual(len(self.payload()["history"]), 1)
        self.assertEqual(self.call("rollback")[0], 0)
        self.assertEqual(self.snapshot(), dict.fromkeys(installer.ROLES, self.original))
        self.assertEqual(self.payload()["history"], [])
        self.assertEqual(self.call("rollback")[0], 2)
        self.assertEqual(self.call("install")[0], 2)
        self.assertEqual(self.call("install", expected=installer.sha256(self.original))[0], 0)

    def test_tampered_receipt_rejected(self):
        self.adopt()
        path = self.state / "receipt.json"
        envelope = json.loads(path.read_bytes())
        envelope["payload"]["history"][0]["source_sha256"] = "0" * 64
        path.write_text(json.dumps(envelope), encoding="utf-8")
        before = self.snapshot()
        for mode in ("check", "install", "rollback"):
            self.assertEqual(self.call(mode)[0], 2)
            self.assertEqual(self.snapshot(), before)

    def test_backup_tampering_blocks_all_mutation(self):
        self.adopt()
        entry = self.payload()["history"][0]
        (self.state / "backups" / entry["id"] / "claude.bin").write_bytes(b"Corrupted backup")
        before = self.snapshot()
        for mode in ("install", "rollback"):
            self.assertEqual(self.call(mode)[0], 2)
            self.assertEqual(self.snapshot(), before)

    def test_recomputed_receipt_cannot_redirect_targets_or_backups(self):
        self.adopt()
        good = self.payload()
        before = self.snapshot()
        bad = json.loads(json.dumps(good))
        bad["targets"]["codex"] = str(self.root / "unrelated.md")
        self.rewrite_payload(bad)
        self.assertEqual(self.call("rollback")[0], 2)
        bad = json.loads(json.dumps(good))
        bad["history"][0]["id"] = "../../outside"
        self.rewrite_payload(bad)
        self.assertEqual(self.call("rollback")[0], 2)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / "unrelated.md").exists())

    def test_invalid_receipt_shapes_and_history_chain(self):
        self.adopt()
        good = self.payload()
        for value in ([], None, {"version": 1}, {**good, "history": [None]}):
            self.rewrite_payload(value)
            self.assertEqual(self.call("rollback")[0], 2)
        self.rewrite_payload(good)
        self.source.write_bytes(self.first + b"Upgrade")
        self.assertEqual(self.call("install")[0], 0)
        bad = self.payload()
        bad["history"][0]["source_sha256"] = "0" * 64  # valid hash syntax, broken upgrade chain
        self.rewrite_payload(bad)
        self.assertEqual(self.call("rollback")[0], 2)

    def test_git_revision_is_read_only_provenance_and_absence_is_explicit(self):
        self.assertIsNone(installer.git_revision(self.source.parent.parent))
        (self.source.parent.parent / ".git").write_text("gitdir: unused-in-mock", encoding="utf-8")
        revision = "1" * 40
        with patch.object(installer.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=revision + "\n")) as run:
            self.adopt()
        self.assertEqual(self.payload()["history"][0]["source_git_revision"], revision)
        self.assertEqual(run.call_args.args[0][-3:], ["rev-parse", "--verify", "HEAD"])

    def test_state_directory_cannot_be_in_source_repository(self):
        before = self.snapshot()
        state = self.source.parent.parent / "state"
        self.assertEqual(self.call("install", state=state, expected=installer.sha256(self.original))[0], 2)
        self.assertFalse(state.exists())
        self.assertEqual(self.snapshot(), before)

    def test_native_target_cannot_overwrite_source(self):
        code, out = self.call("install", "--codex-home", str(self.source.parent),
                              expected=installer.sha256(self.original))
        self.assertEqual(code, 2, out)
        self.assertEqual(self.source.read_bytes(), self.first)
        self.assertEqual(self.snapshot(), dict.fromkeys(installer.ROLES, self.original))

    def test_reparse_source_is_read_but_reparse_native_target_is_rejected(self):
        original_stat = Path.lstat

        def with_reparse(marked):
            def get_stat(path, *args, **kwargs):
                result = original_stat(path, *args, **kwargs)
                if path == marked:
                    return SimpleNamespace(st_mode=result.st_mode, st_file_attributes=0x400)
                return result
            return get_stat

        with patch.object(Path, "lstat", with_reparse(self.source.parent.parent)):
            self.adopt()
            self.assertEqual(self.call()[0], 0)
        before = self.snapshot()
        with patch.object(Path, "lstat", with_reparse(self.targets["claude"])):
            for mode in ("check", "install", "rollback"):
                self.assertEqual(self.call(mode)[0], 2)
        self.assertEqual(self.snapshot(), before)

    def test_nonempty_override_blocks_check_install_and_rollback(self):
        override = self.home / ".codex" / "AGENTS.override.md"
        override.write_bytes(b" ")
        before = self.snapshot()
        for mode in ("check", "install", "rollback"):
            self.assertEqual(self.call(mode)[0], 2)
            self.assertEqual(self.snapshot(), before)
        override.write_bytes(b"")
        self.adopt()

    def test_explicit_codex_home_and_environment_selection(self):
        other = self.root / "other-codex"
        with patch.dict(os.environ, {"CODEX_HOME": str(self.root / "host-codex")}):
            self.adopt()  # --home must not touch the real environment's CODEX_HOME.
            self.assertFalse((self.root / "host-codex").exists())
        self.assertEqual(self.call("install", "--codex-home", str(other),
                                   state=self.root / "other-state", expected=installer.sha256(self.first))[0], 0)
        self.assertEqual((other / "AGENTS.md").read_bytes(), self.first)
        args = type("Args", (), {"home": None, "codex_home": None, "state_dir": str(self.root / "env-state")})()
        with patch.object(Path, "home", return_value=self.home), patch.dict(os.environ, {"CODEX_HOME": str(other)}):
            targets, _ = installer.paths(args, self.source)
        self.assertEqual(targets["codex"], other / "AGENTS.md")

    def test_symlink_target_is_rejected(self):
        external = self.root / "unrelated.md"
        external.write_bytes(b"Do not overwrite")
        self.targets["codex"].unlink()
        try:
            self.targets["codex"].symlink_to(external)
        except OSError:
            self.skipTest("Host does not permit creating symlinks")
        for mode in ("check", "install", "rollback"):
            self.assertEqual(self.call(mode)[0], 2)
        self.assertEqual(external.read_bytes(), b"Do not overwrite")

    def test_write_failure_restores_first_target(self):
        original_write = installer.atomic_write

        def fail_second(path, data):
            if path == self.targets["claude"] and data == self.first:
                raise OSError("Simulated second-target write failure")
            return original_write(path, data)

        before = self.snapshot()
        with patch.object(installer, "atomic_write", side_effect=fail_second):
            self.assertEqual(self.call("install", expected=installer.sha256(self.original))[0], 2)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.state / "receipt.json").exists())

    def test_policy_error_after_first_write_restores_it(self):
        original_write = installer.atomic_write

        def fail_second(path, data):
            if path == self.targets["claude"] and data == self.first:
                raise installer.PolicyError("Simulated newly linked target")
            return original_write(path, data)

        before = self.snapshot()
        with patch.object(installer, "atomic_write", side_effect=fail_second):
            self.assertEqual(self.call("install", expected=installer.sha256(self.original))[0], 2)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.state / "receipt.json").exists())

    def test_receipt_write_failure_restores_both_targets_and_previous_receipt(self):
        self.adopt()
        receipt = (self.state / "receipt.json").read_bytes()
        before = self.snapshot()
        self.source.write_bytes(self.first + b"Upgrade\n")
        original_write = installer.atomic_write

        def fail_receipt(path, data):
            if path == self.state / "receipt.json":
                raise OSError("Simulated receipt write failure")
            return original_write(path, data)

        with patch.object(installer, "atomic_write", side_effect=fail_receipt):
            self.assertEqual(self.call("install")[0], 2)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual((self.state / "receipt.json").read_bytes(), receipt)

    def test_post_write_verification_preserves_unexpected_later_bytes(self):
        original_write = installer.atomic_write
        later_edit = b"Unexpected later bytes, preserve them"

        def altered_second(path, data):
            original_write(path, data)
            if path == self.targets["claude"] and data == self.first:
                path.write_bytes(later_edit)

        with patch.object(installer, "atomic_write", side_effect=altered_second):
            code, out = self.call("install", expected=installer.sha256(self.original))
        self.assertEqual(code, 2, out)
        self.assertIn("manual recovery", out)
        self.assertEqual(self.targets["codex"].read_bytes(), self.original)
        self.assertEqual(self.targets["claude"].read_bytes(), later_edit)
        self.assertFalse((self.state / "receipt.json").exists())

    def test_rollback_does_not_require_current_source_file(self):
        self.adopt()
        self.source.unlink()
        self.assertEqual(self.call("rollback")[0], 0)
        self.assertEqual(self.snapshot(), dict.fromkeys(installer.ROLES, self.original))


class CanonicalPolicyTests(unittest.TestCase):
    """Check the real policy text. These tests do not measure how agents behave."""

    @staticmethod
    def communication_section():
        text = POLICY.read_text(encoding="utf-8")
        start = text.index("### Communication style\n")
        return text[start:text.index("\n### ", start)]

    def test_communication_rule_states_its_decisions(self):
        section = self.communication_section()
        for phrase in ("Use plain language", "No tool enforces it", "briefs to other agents",
                       "Messages sent in the user's voice", "Follow the venue's style",
                       "Keep every qualifier", "Do not claim STE compliance"):
            self.assertIn(phrase, section)

    def test_communication_rule_follows_its_checkable_limits(self):
        section = self.communication_section()
        self.assertNotIn(";", section)
        self.assertEqual(re.findall(r"[A-Za-z]/[A-Za-z]", section), [])
        lines = [line.strip().lstrip("- ") for line in section.splitlines()[1:]]
        sentences = re.split(r"(?<=[.:])\s+", " ".join(line for line in lines if line))
        self.assertEqual([s for s in sentences if len(s.split()) > 25], [])

    def test_policy_fits_codex_default_instruction_limit(self):
        self.assertLess(POLICY.stat().st_size, 32 * 1024)

    def test_delegation_rule_explicitly_allows_useful_parallel_work(self):
        # Check wording only. This does not establish routing behavior in either client.
        text = POLICY.read_text(encoding="utf-8")
        section = text.split("### Sub-agents and parallel work", 1)[1].split("\n### ", 1)[0]
        words = " ".join(section.split())
        for phrase in ("sub-agents", "delegation", "parallel agent work"):
            self.assertIn(phrase, words)

    def test_direct_rules_keep_their_safety_limits(self):
        words = " ".join(POLICY.read_text(encoding="utf-8").split())
        for phrase in ("A repository is **reviewed** if",
                       "follow the repository until they change",
                       "`git log origin/<default branch>..HEAD`",
                       "If a check fails or cannot finish",
                       "For a remote that another person owns",
                       "Only the main agent pushes",
                       "one that a service runs from"):
            self.assertIn(phrase, words)


if __name__ == "__main__":
    unittest.main(verbosity=2)
