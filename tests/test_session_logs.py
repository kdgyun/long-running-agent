import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/long-running-agent/scripts"
sys.path.insert(0, str(SCRIPTS))
import lra
import session_logs
import peer


class NativeSessionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="lra-native-fixtures-")
        self.base = Path(self.temporary.name).resolve()
        self.project = self.base / "project"
        self.project.mkdir()
        self.storage = {provider: self.base / ("native-" + provider) for provider in ("codex", "claude")}
        mock = patch.object(session_logs, "storage_root", side_effect=self.storage.__getitem__)
        mock.start()
        self.addCleanup(mock.stop)
        lra.setup(SimpleNamespace(project=str(self.project), profile=None, upgrade=False, visibility="tracked"))

    def tearDown(self):
        self.temporary.cleanup()

    def write_jsonl(self, path, records):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"".join(json.dumps(row, ensure_ascii=False).encode() + b"\r\n" for row in records))
        return path

    def codex(self, sid, parent=None, records=(), family=None):
        payload = {"id": sid, "cwd": str(self.project), "session_id": family or sid}
        if parent:
            payload["parent_thread_id"] = parent
        return self.write_jsonl(self.storage["codex"] / "sessions/2026/10/31" / ("rollout-" + sid + ".jsonl"),
                                [{"type": "session_meta", "payload": payload}, *records])

    def claude(self, sid, records=(), agent=None):
        base = self.storage["claude"] / "projects/encoded-project"
        path = base / (sid + ".jsonl") if not agent else base / sid / "subagents" / ("agent-" + agent + ".jsonl")
        header = {"type": "user", "sessionId": sid, "cwd": str(self.project),
                  "message": {"role": "user", "content": [{"type": "text", "text": "Native fixture"}]}}
        if agent:
            header.update({"agentId": agent, "isSidechain": True})
        return self.write_jsonl(path, [header, *records])

    def pair(self, *, parent_witness=True, child_witness=True, status="completed"):
        call_id = "test-cross-cli-call"
        parent = session_logs.endpoint("codex", "main")
        tool = {"type": "response_item", "payload": {"type": "function_call_output",
                "call_id": "native-exec", "output": json.dumps({"call_id": call_id, "session_id": "peer"})}}
        p = self.codex("main", records=[tool] if parent_witness else [])
        marker = session_logs.marker(call_id, parent) if child_witness else "No invocation linkage"
        c = self.claude("peer", [{"type": "user", "sessionId": "peer",
            "message": {"role": "user", "content": [{"type": "text", "text": marker + "\nReview request"}]}}])
        session_logs.register(self.project, "codex", "main")
        session_logs.record_call(self.project, {"call_id": call_id, "parent": parent,
                                 "child": session_logs.endpoint("claude", "peer"), "status": status})
        return p, c

    def native_snapshot(self):
        return {str(path): path.read_bytes() for root in self.storage.values() if root.exists()
                for path in root.rglob("*") if path.is_file()}

    def test_registration_reads_native_id_and_refuses_project_reconstructions(self):
        path = self.codex("main")
        before = path.read_bytes()
        selected = session_logs.register(self.project, "codex", native_file=str(path))
        self.assertEqual(selected["session_id"], "main")
        self.assertEqual(path.read_bytes(), before)
        fake = self.project / "pretend-original.jsonl"
        fake.write_bytes(before)
        with self.assertRaisesRegex(ValueError, "not a supported native"):
            session_logs.register(self.project, "codex", native_file=str(fake))

    def test_registered_parent_is_used_and_requires_no_newest_session_guessing(self):
        self.codex("main")
        self.codex("unrelated-newer")
        session_logs.register(self.project, "codex", "main")
        self.assertEqual(session_logs.parent_for(self.project)["session_id"], "main")
        with self.assertRaises(ValueError):
            session_logs.parent_for(self.project, provider="claude")

    def test_recursive_codex_and_claude_subagents_are_collected(self):
        self.pair()
        self.codex("child", parent="main", family="main")
        self.codex("grandchild", parent="child", family="main")
        self.claude("peer", agent="worker-one")
        self.claude("peer", agent="worker-two")
        # A matching directory or session-family ID must not pull another task in.
        self.codex("unrelated", family="main")
        self.claude("another-task")
        before = self.native_snapshot()
        report = session_logs.inventory(self.project)
        self.assertTrue(report["complete"], report["issues"])
        selected = {(row["provider"], row["session_id"], row["agent_id"]) for row in report["files"]}
        self.assertEqual(len(selected), 6)
        self.assertNotIn(("codex", "unrelated", None), selected)
        self.assertNotIn(("claude", "another-task", None), selected)
        self.assertEqual(self.native_snapshot(), before)

    def test_cross_cli_links_require_witnesses_in_both_native_transcripts(self):
        for parent_seen, child_seen in ((False, True), (True, False), (False, False)):
            with self.subTest(parent=parent_seen, child=child_seen):
                self.pair(parent_witness=parent_seen, child_witness=child_seen)
                report = session_logs.inventory(self.project)
                self.assertFalse(report["complete"])
                self.assertIn("unverified_cross_cli_link", {issue["kind"] for issue in report["issues"]})
        self.pair()
        self.assertTrue(session_logs.inventory(self.project)["complete"])

    def test_project_index_tampering_cannot_replace_the_native_link(self):
        self.pair()
        self.claude("unrelated")
        import lra
        path = self.project / lra.STATE_DIR / session_logs.INDEX_NAME
        index = json.loads(path.read_bytes())
        index["calls"]["test-cross-cli-call"]["child"]["session_id"] = "unrelated"
        path.write_bytes(lra.encoded(index))
        report = session_logs.inventory(self.project)
        self.assertFalse(report["complete"])
        self.assertIn("unverified_cross_cli_link", {row["kind"] for row in report["issues"]})

    def test_missing_claude_agent_is_reported_from_the_parent_tool_result(self):
        self.claude("main", [
            {"type": "assistant", "sessionId": "main", "message": {"content": [
                {"type": "tool_use", "id": "agent-call", "name": "Agent", "input": {}}]}},
            {"type": "user", "sessionId": "main", "toolUseResult": {"agentId": "missing"},
             "message": {"content": [{"type": "tool_result", "tool_use_id": "agent-call", "content": "Started"}]}}
        ])
        session_logs.register(self.project, "claude", "main")
        report = session_logs.inventory(self.project)
        self.assertFalse(report["complete"])
        self.assertIn("missing_claude_subagent", {issue["kind"] for issue in report["issues"]})

    def test_missing_codex_agent_is_reported_from_native_spawn_output(self):
        self.codex("main", records=[
            {"type": "response_item", "payload": {"type": "function_call", "name": "spawn_agent",
                                                "call_id": "spawn", "arguments": "{}"}},
            {"type": "response_item", "payload": {"type": "function_call_output", "call_id": "spawn",
                                                "output": json.dumps({"agent_id": "missing"})}}
        ])
        session_logs.register(self.project, "codex", "main")
        report = session_logs.inventory(self.project)
        self.assertFalse(report["complete"])
        self.assertIn("native_lookup_or_parse_failed", {issue["kind"] for issue in report["issues"]})
        self.assertFalse(any("missing" in p.name for root in self.storage.values() if root.exists()
                             for p in root.rglob("*.jsonl")))

    def test_failed_calls_are_kept_but_unfinished_calls_are_not_certified(self):
        self.pair(status="failed")
        self.assertTrue(session_logs.inventory(self.project)["complete"])
        self.pair(status="running")
        report = session_logs.inventory(self.project)
        self.assertFalse(report["complete"])
        self.assertIn("unfinished_peer_call", {issue["kind"] for issue in report["issues"]})

    def test_original_zip_includes_the_graph_unchanged_and_excludes_supplemental_traces(self):
        self.pair()
        self.codex("worker", parent="main")
        self.claude("peer", agent="reviewer")
        before = self.native_snapshot()
        result = lra.bundle(SimpleNamespace(project=str(self.project), session_file=None,
                                             allow_incomplete=False, include_peer_traces=False))
        self.assertTrue(result["native_graph_verified"])
        with zipfile.ZipFile(result["zip"]) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(len(manifest["files"]), 4)
            self.assertTrue(manifest["native_inventory"]["complete"])
            self.assertFalse(any(name.startswith("peer-traces/") for name in archive.namelist()))
            for record in manifest["files"]:
                self.assertEqual(archive.read(record["member"]), before[record["source"]])
                self.assertEqual(record["sha256"], hashlib.sha256(before[record["source"]]).hexdigest())
        self.assertEqual(self.native_snapshot(), before)

    def test_default_bundle_blocks_missing_links_and_explicit_partial_export_is_labeled(self):
        self.pair(child_witness=False)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            lra.bundle(SimpleNamespace(project=str(self.project), session_file=None,
                                      allow_incomplete=False, include_peer_traces=False))
        self.assertFalse((self.project / lra.STATE_DIR / "exports").exists())
        result = lra.bundle(SimpleNamespace(project=str(self.project), session_file=None,
                                           allow_incomplete=True, include_peer_traces=False))
        with zipfile.ZipFile(result["zip"]) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["selection_mode"], "incomplete_native_graph_explicitly_allowed")
            self.assertFalse(manifest["native_inventory"]["complete"])

    def test_export_rejects_a_transcript_changed_after_native_verification(self):
        parent, _ = self.pair()
        original_inventory = session_logs.inventory
        def changed_after_inspection(project):
            result = original_inventory(project)
            with parent.open("ab") as stream:
                stream.write(b'{"type":"event_msg","payload":{"type":"new_work"}}\n')
            return result
        with patch.object(session_logs, "inventory", side_effect=changed_after_inspection):
            with self.assertRaisesRegex(ValueError, "changed after verification"):
                lra.bundle(SimpleNamespace(project=str(self.project), session_file=None,
                                           allow_incomplete=False, include_peer_traces=False))
        self.assertEqual(list((self.project / lra.STATE_DIR / "exports").glob("*.zip")), [])

    def test_legacy_unlinked_adapter_logs_are_not_silently_ignored(self):
        self.codex("main")
        session_logs.register(self.project, "codex", "main")
        path = self.project / lra.STATE_DIR / "logs/claude/old/metadata.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"session_id":"older-peer","provider":"claude"}')
        report = session_logs.inventory(self.project)
        self.assertFalse(report["complete"])
        self.assertIn("unlinked_adapter_run", {issue["kind"] for issue in report["issues"]})

    def test_adapter_records_real_parent_and_child_markers_then_native_verification_closes(self):
        profile_path = self.project / lra.STATE_DIR / "project.json"
        profile = lra.read_json(profile_path)
        profile["collaboration"].update({"enabled": True, "peers": ["codex", "claude"]})
        profile_path.write_bytes(lra.encoded(profile))
        state_path = self.project / lra.STATE_DIR / "state.json"
        state = lra.read_json(state_path)
        state["status"] = "running"
        state_path.write_bytes(lra.encoded(state))
        request = self.project / "request.md"
        request.write_text("Review this isolated native-log fixture.")
        for provider in ("claude", "codex"):
            with self.subTest(provider=provider):
                parent_provider = "codex" if provider == "claude" else "claude"
                parent_id = parent_provider + "-main"
                parent_file = self.codex(parent_id) if parent_provider == "codex" else self.claude(parent_id)
                session_logs.register(self.project, parent_provider, parent_id)
                def fake_cli(command, **kwargs):
                    prompt = kwargs["input"].decode()
                    if provider == "claude":
                        child_id = command[command.index("--session-id") + 1]
                        self.claude(child_id, [{"type": "user", "sessionId": child_id,
                            "message": {"role": "user", "content": [{"type": "text", "text": prompt}]}}])
                        output = [{"type": "result", "is_error": False, "result": "Review evidence", "session_id": child_id}]
                    else:
                        child_id = "codex-peer"
                        self.codex(child_id, records=[{"type": "response_item", "payload": {
                            "type": "message", "role": "user", "content": [{"type": "input_text", "text": prompt}]}}])
                        output = [{"type": "thread.started", "thread_id": child_id},
                                  {"type": "item.completed", "item": {"type": "agent_message", "text": "Review evidence"}},
                                  {"type": "turn.completed"}]
                    kwargs["stdout"].write(b"".join(json.dumps(row).encode() + b"\n" for row in output))
                    return SimpleNamespace(returncode=0)
                args = SimpleNamespace(project=str(self.project), provider=provider, prompt_file=str(request),
                                       timeout=5, dry_run=False)
                with patch.object(peer.shutil, "which", return_value="/mock/" + provider), \
                     patch.object(peer.subprocess, "run", side_effect=fake_cli), \
                     contextlib.redirect_stderr(io.StringIO()):
                    result = peer.run(args)
                self.assertEqual(result["parent"]["session_id"], parent_id)
                self.assertTrue(result["native_session"]["input_link_matched"])
                metadata = json.loads((Path(result["logs"]) / "metadata.json").read_bytes())
                self.assertEqual(metadata["parent_provider"], parent_provider)
                self.assertEqual(metadata["parent_session_id"], parent_id)
                before_parent_result = session_logs.inventory(self.project)
                pending = [edge for edge in before_parent_result["edges"]
                           if edge.get("call_id") == result["call_id"]][0]
                self.assertFalse(pending["parent_native_tool_witness"])
                # Simulate the host writing the finished tool result to its native log.
                record = ({"type": "response_item", "payload": {
                    "type": "function_call_output", "call_id": "tool-run", "output": json.dumps(result)}}
                    if parent_provider == "codex" else
                    {"type": "user", "sessionId": parent_id, "message": {"content": [
                        {"type": "tool_result", "tool_use_id": "tool-run", "content": json.dumps(result)}]}})
                with parent_file.open("ab") as stream:
                    stream.write(json.dumps(record).encode() + b"\n")
                verified = session_logs.inventory(self.project)
                self.assertTrue(verified["complete"], verified["issues"])

    def test_project_can_explicitly_disable_tracking_without_disabling_native_cli_persistence(self):
        path = self.project / lra.STATE_DIR / "project.json"
        profile = lra.read_json(path)
        profile["logging"].update({"keep_native_sessions": False, "submission_required": False})
        profile["collaboration"].update({"enabled": True, "peers": ["claude"]})
        path.write_bytes(lra.encoded(profile))
        state_path = self.project / lra.STATE_DIR / "state.json"
        state = lra.read_json(state_path)
        state["status"] = "running"
        state_path.write_bytes(lra.encoded(state))
        request = self.project / "request.md"
        request.write_text("Review without project-level native indexing.")
        args = SimpleNamespace(project=str(self.project), provider="claude", prompt_file=str(request),
                               timeout=5, dry_run=False)
        def fake_cli(command, **kwargs):
            self.assertNotIn("--no-session-persistence", command)
            kwargs["stdout"].write(json.dumps({"type": "result", "is_error": False,
                "session_id": "untracked", "result": "Review evidence"}).encode() + b"\n")
            return SimpleNamespace(returncode=0)
        with patch.object(peer.shutil, "which", return_value="/mock/claude"), \
             patch.object(peer.subprocess, "run", side_effect=fake_cli), \
             patch.object(session_logs, "locate", side_effect=AssertionError("Native discovery must be opt-out")), \
             contextlib.redirect_stderr(io.StringIO()):
            result = peer.run(args)
        self.assertEqual(result["status"], "completed")
        self.assertIsNone(result["parent"])
        self.assertEqual(result["native_session"]["tracking"], "disabled_by_project")
        self.assertFalse((self.project / lra.STATE_DIR / session_logs.INDEX_NAME).exists())

    def test_required_transcript_submission_still_requires_a_verified_parent(self):
        path = self.project / lra.STATE_DIR / "project.json"
        profile = lra.read_json(path)
        profile["logging"].update({"keep_native_sessions": False, "submission_required": True})
        profile["collaboration"].update({"enabled": True, "peers": ["claude"]})
        path.write_bytes(lra.encoded(profile))
        state_path = self.project / lra.STATE_DIR / "state.json"
        state = lra.read_json(state_path)
        state["status"] = "running"
        state_path.write_bytes(lra.encoded(state))
        request = self.project / "request.md"
        request.write_text("Original transcripts are required.")
        args = SimpleNamespace(project=str(self.project), provider="claude", prompt_file=str(request),
                               timeout=5, dry_run=False)
        with patch.object(peer.shutil, "which", return_value="/mock/claude"), \
             patch.object(peer.subprocess, "run") as model:
            with self.assertRaisesRegex(ValueError, "Register the current coordinator"):
                peer.run(args)
            model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
