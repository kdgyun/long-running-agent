import contextlib
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/long-running-agent/scripts"
sys.path.insert(0, str(SCRIPTS))
import lra
import peer
import session_logs


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="long-running-agent-test-")
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "project with spaces"
        self.root.mkdir()
        self.args = SimpleNamespace(project=str(self.root), profile=None,
                                    upgrade=False, visibility="tracked")
        native = patch.object(session_logs, "storage_root",
                              side_effect=lambda provider: self.base / ("native-" + provider))
        native.start()
        self.addCleanup(native.stop)

    def tearDown(self):
        self.temporary.cleanup()

    def profile(self):
        return lra.read_json(self.root / lra.STATE_DIR / "project.json")

    def state(self):
        return lra.read_json(self.root / lra.STATE_DIR / "state.json")

    def checkpoint(self, **overrides):
        values = dict(project=str(self.root), status="running", summary="A verified work unit",
                      next="Inspect the next artifact", artifact=None, blocker=None,
                      expected_revision=0)
        return lra.checkpoint(SimpleNamespace(**(values | overrides)))

    def test_setup_preserves_existing_instructions_and_is_idempotent(self):
        original = b"# Existing rules\r\n\r\nKeep the current architecture.\r\n"
        (self.root / "AGENTS.md").write_bytes(original)
        claude = b"# Existing Claude notes\n\n@AGENTS.md\n\nKeep this note.\n"
        (self.root / "CLAUDE.md").write_bytes(claude)
        first = lra.setup(self.args)
        self.assertFalse(first["state_preserved"])
        self.assertTrue((self.root / "AGENTS.md").read_bytes().startswith(original))
        self.assertTrue((self.root / "CLAUDE.md").read_bytes().startswith(claude))
        before = {str(p.relative_to(self.root)): p.read_bytes()
                  for p in self.root.rglob("*") if p.is_file()}
        second = lra.setup(self.args)
        self.assertTrue(second["state_preserved"])
        self.assertEqual(second["changed_files"], 0)
        after = {str(p.relative_to(self.root)): p.read_bytes()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertFalse(self.profile()["logging"]["submission_required"])
        self.assertFalse(self.profile()["collaboration"]["enabled"])
        self.assertEqual(self.state()["status"], "prepared")

    def test_new_claude_import_survives_reinstallation(self):
        lra.setup(self.args)
        before = (self.root / "CLAUDE.md").read_bytes()
        lra.setup(self.args)
        self.assertEqual((self.root / "CLAUDE.md").read_bytes(), before)
        self.assertIn(b"@AGENTS.md", before)

    def test_custom_runtime_ignore_rules_survive_setup(self):
        folder = self.root / lra.STATE_DIR
        folder.mkdir()
        ignore = folder / ".gitignore"
        custom = b"private-research-notes/\n"
        ignore.write_bytes(custom)
        lra.setup(self.args)
        self.assertTrue(ignore.read_bytes().startswith(custom))
        self.assertIn(b"logs/", ignore.read_bytes())
        before = ignore.read_bytes()
        lra.setup(self.args)
        self.assertEqual(ignore.read_bytes(), before)

    def test_custom_purpose_and_progress_survive_profile_changes(self):
        task_skill = self.root / ".agents/skills/reporting/SKILL.md"
        task_skill.parent.mkdir(parents=True)
        task_skill.write_text("Project-owned reporting procedure\n")
        custom = self.base / "custom.json"
        custom.write_bytes(lra.encoded({
            "project": {"skills": ["reporting"]},
            "purpose": {"objective": "Analyze a dataset", "deliverables": ["Analysis report"]},
            "execution": {"verification": [{"name": "project-owned check",
                                           "command": "this-command-must-not-run"}]},
            "extensions": {"research": {"dataset_version": "v7"}}
        }))
        self.args.profile = str(custom)
        lra.setup(self.args)
        self.checkpoint(artifact=["reports/analysis.md"])
        state_before = (self.root / lra.STATE_DIR / "state.json").read_bytes()
        plan = self.root / lra.STATE_DIR / "plan.md"
        plan.write_text("Project-owned plan and completed work\n")
        custom.write_bytes(lra.encoded({"execution": {"checkpoint_minutes": 10}}))
        lra.setup(self.args)
        self.assertEqual(self.profile()["purpose"]["objective"], "Analyze a dataset")
        self.assertEqual(self.profile()["execution"]["checkpoint_minutes"], 10)
        self.assertEqual(self.profile()["extensions"]["research"]["dataset_version"], "v7")
        self.assertEqual(self.profile()["project"]["skills"], ["reporting"])
        self.assertEqual(task_skill.read_text(), "Project-owned reporting procedure\n")
        self.assertEqual((self.root / lra.STATE_DIR / "state.json").read_bytes(), state_before)
        self.assertEqual(plan.read_text(), "Project-owned plan and completed work\n")
        self.assertIn("Inspect the next artifact", (self.root / lra.STATE_DIR / "handoff.md").read_text())

    def test_only_skill_folder_is_needed_in_a_different_project(self):
        copied = self.base / "relocated-skill"
        shutil.copytree(lra.SKILL, copied, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        result = subprocess.run([sys.executable, str(copied / "scripts/lra.py"), "setup",
                                 "--project", str(self.root), "--visibility", "tracked"],
                                capture_output=True, text=True, check=True)
        self.assertFalse(json.loads(result.stdout)["model_called"])
        profile = self.profile()
        self.assertNotIn(str(lra.SKILL), json.dumps(profile))
        installed = self.root / ".claude/skills/long-running-agent/scripts/lra.py"
        doctor = subprocess.run([sys.executable, str(installed), "doctor", "--project", str(self.root)],
                                capture_output=True, text=True, check=True)
        self.assertTrue(json.loads(doctor.stdout)["healthy"])

    def test_malformed_managed_region_stops_before_installing(self):
        original = "# Keep this\n" + lra.BEGIN + "\nUnfinished user content\n"
        (self.root / "AGENTS.md").write_text(original)
        with self.assertRaisesRegex(ValueError, "Malformed"):
            lra.setup(self.args)
        self.assertEqual((self.root / "AGENTS.md").read_text(), original)
        self.assertFalse((self.root / ".agents").exists())
        self.assertFalse((self.root / lra.STATE_DIR).exists())

    def test_invalid_profile_is_rejected_before_writes(self):
        custom = self.base / "invalid.json"
        custom.write_bytes(lra.encoded({"execution": {"checkpoint_minutes": 0}}))
        self.args.profile = str(custom)
        with self.assertRaises(ValueError):
            lra.setup(self.args)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_symlink_cannot_redirect_an_instruction_write(self):
        outside = self.base / "outside.md"
        outside.write_text("Do not modify this file.")
        (self.root / "AGENTS.md").symlink_to(outside)
        with self.assertRaises(ValueError):
            lra.setup(self.args)
        self.assertEqual(outside.read_text(), "Do not modify this file.")
        self.assertFalse((self.root / ".agents").exists())

    def test_upgrade_requires_opt_in_and_backs_up_customized_skill(self):
        lra.setup(self.args)
        installed = self.root / ".agents/skills/long-running-agent/references/runtime.md"
        original_customization = b"Local customization must survive an upgrade.\n"
        installed.write_bytes(original_customization)
        with self.assertRaisesRegex(ValueError, "Existing skill differs"):
            lra.setup(self.args)
        self.assertEqual(installed.read_bytes(), original_customization)
        self.args.upgrade = True
        lra.setup(self.args)
        backups = list((self.root / lra.STATE_DIR / "backups").rglob("runtime.md"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), original_customization)
        self.assertEqual(installed.read_bytes(), (lra.SKILL / "references/runtime.md").read_bytes())

    def test_checkpoint_rejects_stale_or_concurrent_writers(self):
        lra.setup(self.args)
        self.checkpoint()
        before = (self.root / lra.STATE_DIR / "state.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.checkpoint(expected_revision=0)
        self.assertEqual((self.root / lra.STATE_DIR / "state.json").read_bytes(), before)
        lock = self.root / lra.STATE_DIR / "checkpoint.lock"
        lock.write_text('{"pid": 123456, "created_at": "test owner"}')
        with self.assertRaisesRegex(ValueError, "locked"):
            self.checkpoint(expected_revision=1)
        self.assertTrue(lock.exists())
        self.assertEqual(self.state()["revision"], 1)
        journal = (self.root / lra.STATE_DIR / "journal.jsonl").read_text().splitlines()
        self.assertEqual(len(journal), 1)

    def test_checkpoint_rejects_symlink_targets_without_advancing_state(self):
        lra.setup(self.args)
        before = (self.root / lra.STATE_DIR / "state.json").read_bytes()
        outside = self.base / "outside-checkpoint.txt"
        outside.write_bytes(b"Unrelated file must not change.\n")
        for name in ("handoff.md", "journal.jsonl"):
            with self.subTest(target=name):
                target = self.root / lra.STATE_DIR / name
                original = target.read_bytes() if target.exists() else None
                target.unlink(missing_ok=True)
                target.symlink_to(outside)
                try:
                    with self.assertRaises(ValueError):
                        self.checkpoint()
                    self.assertEqual((self.root / lra.STATE_DIR / "state.json").read_bytes(), before)
                    self.assertEqual(outside.read_bytes(), b"Unrelated file must not change.\n")
                finally:
                    target.unlink()
                    if original is not None:
                        target.write_bytes(original)
                    (self.root / lra.STATE_DIR / "state.json").write_bytes(before)

    def test_checkpoint_rejects_directory_targets_without_advancing_state(self):
        lra.setup(self.args)
        before = (self.root / lra.STATE_DIR / "state.json").read_bytes()
        for name in ("handoff.md", "journal.jsonl"):
            with self.subTest(target=name):
                target = self.root / lra.STATE_DIR / name
                original = target.read_bytes() if target.exists() else None
                target.unlink(missing_ok=True)
                target.mkdir()
                try:
                    with self.assertRaises(ValueError):
                        self.checkpoint()
                    self.assertEqual((self.root / lra.STATE_DIR / "state.json").read_bytes(), before)
                    self.assertEqual(list(target.iterdir()), [])
                finally:
                    target.rmdir()
                    if original is not None:
                        target.write_bytes(original)
                    (self.root / lra.STATE_DIR / "state.json").write_bytes(before)

    def test_doctor_rejects_reversed_managed_sections(self):
        lra.setup(self.args)
        for name in ("AGENTS.md", "CLAUDE.md"):
            with self.subTest(instructions=name):
                target = self.root / name
                original = target.read_bytes()
                text = original.decode()
                target.write_text(text.replace(lra.BEGIN, "__LRA_BEGIN__")
                                  .replace(lra.END, lra.BEGIN)
                                  .replace("__LRA_BEGIN__", lra.END), encoding="utf-8")
                try:
                    with self.assertRaisesRegex(ValueError, "Invalid managed section"):
                        lra.doctor(self.args)
                finally:
                    target.write_bytes(original)

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_local_install_can_be_switched_to_tracked_without_changing_gitignore(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, capture_output=True)
        (self.root / ".gitignore").write_text("existing-output/\n")
        self.args.visibility = "local"
        lra.setup(self.args)
        command = ["git", "check-ignore", ".long-running-agent/project.json"]
        self.assertEqual(subprocess.run(command, cwd=self.root, capture_output=True).returncode, 0)
        self.args.visibility = "tracked"
        lra.setup(self.args)
        self.assertEqual(subprocess.run(command, cwd=self.root, capture_output=True).returncode, 1)
        self.assertEqual((self.root / ".gitignore").read_text(), "existing-output/\n")

    def test_bundle_preserves_original_bytes_and_verifiable_hashes(self):
        lra.setup(self.args)
        original = self.base / "native-session.jsonl"
        data = '{"type":"user","text":"원본"}\r\n{"type":"assistant","text":"응답"}\n'.encode()
        original.write_bytes(data)
        result = lra.bundle(SimpleNamespace(project=str(self.root), session_file=[str(original)]))
        self.assertFalse(result["uploaded"])
        with zipfile.ZipFile(result["zip"]) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(len(manifest["files"]), 1)
            record = manifest["files"][0]
            self.assertEqual(archive.read(record["member"]), data)
            self.assertEqual(record["sha256"], hashlib.sha256(data).hexdigest())
        with self.assertRaisesRegex(ValueError, "Select actual native"):
            lra.bundle(SimpleNamespace(project=str(self.root), session_file=None))

    def enable_peers(self):
        lra.setup(self.args)
        path = self.root / lra.STATE_DIR / "project.json"
        profile = self.profile()
        profile["collaboration"].update({"enabled": True, "peers": ["codex", "claude"]})
        path.write_bytes(lra.encoded(profile))
        self.checkpoint()
        original = self.base / "native-codex/sessions/2026/10/31/rollout-test-parent.jsonl"
        original.parent.mkdir(parents=True, exist_ok=True)
        original.write_text(json.dumps({"type": "session_meta", "payload": {
            "id": "test-parent", "cwd": str(self.root)}}) + "\n")
        session_logs.register(self.root, "codex", "test-parent")
        request = self.root / "request.md"
        request.write_text("Independently inspect the specified artifact.\n")
        return request

    def test_peer_adapter_records_exact_inputs_and_results_for_both_hosts(self):
        request = self.enable_peers()
        for provider in ("codex", "claude"):
            with self.subTest(provider=provider):
                captured = {}
                def fake_run(command, **kwargs):
                    captured["input"] = kwargs["input"]
                    events = ([{"type": "result", "is_error": False, "result": "Evidence returned",
                                "session_id": "claude-test-session"}] if provider == "claude" else [
                        {"type": "thread.started", "thread_id": "codex-test-session"},
                        {"type": "item.completed", "item": {"type": "agent_message", "text": "Evidence returned"}},
                        {"type": "turn.completed"}])
                    kwargs["stdout"].write(b"".join(json.dumps(e).encode() + b"\n" for e in events))
                    return SimpleNamespace(returncode=0)
                args = SimpleNamespace(project=str(self.root), provider=provider,
                                       prompt_file=str(request), timeout=10, dry_run=False)
                with patch.object(peer.shutil, "which", return_value="/mock/" + provider), \
                     patch.object(peer.subprocess, "run", side_effect=fake_run), \
                     contextlib.redirect_stderr(io.StringIO()):
                    result = peer.run(args)
                self.assertEqual(result["status"], "completed")
                output = Path(result["logs"])
                self.assertEqual((output / "prompt.txt").read_bytes(), captured["input"])
                self.assertEqual((output / "result.md").read_text().strip(), "Evidence returned")
                self.assertFalse(result["native_export_included"])

    def test_peer_setup_and_timeout_are_not_reported_as_completion(self):
        lra.setup(self.args)
        request = self.root / "request.md"
        request.write_text("Read the requested artifact.")
        args = SimpleNamespace(project=str(self.root), provider="claude",
                               prompt_file=str(request), timeout=1, dry_run=True)
        with patch.object(peer.shutil, "which", return_value="/mock/claude"), \
             patch.object(peer.subprocess, "run") as call:
            result = peer.run(args)
            self.assertFalse(result["model_called"])
            call.assert_not_called()
            args.dry_run = False
            with self.assertRaisesRegex(ValueError, "Enable this peer"):
                peer.run(args)
        self.enable_peers()
        def timeout(command, **kwargs):
            kwargs["stdout"].write(b'{"type":"assistant","partial":"kept"}\n')
            kwargs["stderr"].write(b"partial error evidence\n")
            raise subprocess.TimeoutExpired(command, 1)
        with patch.object(peer.shutil, "which", return_value="/mock/claude"), \
             patch.object(peer.subprocess, "run", side_effect=timeout), \
             contextlib.redirect_stderr(io.StringIO()):
            result = peer.run(args)
        self.assertEqual(result["exit_code"], 124)
        self.assertEqual(result["status"], "timed_out")
        self.assertIn(b"partial", (Path(result["logs"]) / "events.jsonl").read_bytes())


if __name__ == "__main__":
    unittest.main()
