import contextlib
from copy import deepcopy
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

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/long-running-agent/scripts"
sys.path.insert(0, str(SCRIPTS))
import lra
import review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="lra-review-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve() / "project with spaces"
        self.root.mkdir()
        self.source = self.root / "feature.txt"
        self.source.write_text("Accept a value and preserve the invariant.\n")
        lra.setup(SimpleNamespace(project=str(self.root), profile=None, upgrade=False, visibility="local"))
        self.profile_path = self.root / lra.STATE_DIR / "project.json"
        self.profile = lra.read_json(self.profile_path)
        self.profile["purpose"]["objective"] = "Review a small behavior change."
        self.profile["extensions"]["review"] = {
            "protocol": "multi-ring", "scope": ["feature.txt"],
            "lenses": [{"id": "behavior", "focus": "Follow the contract."},
                       {"id": "recovery", "focus": "Follow failures and repeated operations."}],
            "max_rounds": 2, "max_parallel": 1,
        }
        self.save_profile()

    def save_profile(self):
        self.profile_path.write_bytes(lra.encoded(self.profile))

    def plan(self, auto_triage=True, **values):
        args = dict(project=str(self.root), scope=None, baseline_ref=None, target_ref=None,
                    previous=None, reason=None)
        result = review.plan(SimpleNamespace(**(args | values)))
        if auto_triage:
            result = self.record(result, "triage", self.triage_payload(result))
        return result

    def triage_payload(self, result):
        run = lra.read_json(Path(result["run_file"]))
        passes = [{**lens, "areas": []} for lens in run["lenses"]]
        for index, area in enumerate(run["area_catalog"]):
            passes[index % len(passes)]["areas"].append(area["id"])
        return self.payload(result) | {
            "areas": [{"id": area["id"], "applicable": True,
                       "reason": "The isolated fixture explicitly includes this review responsibility."}
                      for area in run["area_catalog"]],
            "passes": passes}

    def payload(self, result):
        return {"source_digest": result["source_digest"], "reviewer": "coordinator",
                "summary": "A source-backed review result.",
                "coverage": ["feature.txt:1 input and failure path"], "gaps": []}

    def finding(self, key="C1", **overrides):
        return {"id": key, "title": "A concrete candidate", "file": "feature.txt", "line": 1,
                "cause_key": "invariant-loss", "quote": self.source.read_text().strip(),
                "trigger": "A concrete input or state", "impact": "A specific invariant is violated",
                "evidence": ["feature.txt:1 traced operation"],
                "counterevidence": ["Checked the actual caller guard"], "kind": "defect"} | overrides

    def record(self, result, key, value, **values):
        auto_coverage = values.pop("auto_coverage", True)
        if auto_coverage:
            run = lra.read_json(Path(result["run_file"]))
            lens = next((item for item in run["lenses"] if item["id"] == key), None)
            if lens and "area_catalog" in run and "area_coverage" not in value:
                value = value | {"area_coverage": [
                    {"id": area, "status": "reviewed", "evidence": ["feature.txt:1 traced fixture invariant"]}
                    for area in lens.get("areas", [])]}
        selected = self.root / "response.json"
        selected.write_bytes(lra.encoded(value))
        args = dict(project=str(self.root), run=result["run_id"], pass_id=key,
                    report_file=str(selected), expected_revision=result["revision"])
        return review.record(SimpleNamespace(**(args | values)))

    def first_passes(self, findings=None):
        result = self.plan()
        for key in ("behavior", "recovery"):
            value = self.payload(result)
            value["findings"] = (findings or []) if key == "behavior" else []
            result = self.record(result, key, value)
        return result

    def assess(self, result, key, decision="supported", **values):
        value = self.payload(result)
        value["assessments"] = [{"finding_id": "behavior/C1", "decision": decision,
                                 "method": "static", "evidence": ["Concrete code trace and counterevidence"]} | values]
        return self.record(result, key, value)

    def test_planning_is_optional_and_does_not_launch_models_or_change_task_state(self):
        state = (self.root / lra.STATE_DIR / "state.json").read_bytes()
        before = self.source.read_bytes()
        with patch.object(review.subprocess, "run", side_effect=lambda command, **kwargs: (
                SimpleNamespace(returncode=1, stdout=b"", stderr=b"") if command[0] == "git"
                else self.fail("No model or project command may run"))):
            result = self.plan(auto_triage=False)
        self.assertFalse(result["model_called"])
        self.assertEqual(result["ready_passes"], ["triage"])
        self.assertTrue(all(area["status"] == "unassessed" for area in result["area_coverage"]))
        self.assertEqual((self.root / lra.STATE_DIR / "state.json").read_bytes(), state)
        self.assertEqual(self.source.read_bytes(), before)
        self.profile["extensions"] = {}
        self.save_profile()
        with self.assertRaisesRegex(ValueError, "Select extensions"):
            self.plan()

    def test_completed_passes_resume_without_repeating_and_later_rings_do_not_start_early(self):
        result = self.plan()
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            self.record(result, "challenge", self.payload(result) | {"assessments": []})
        result = self.record(result, "behavior", self.payload(result) | {"findings": []})
        self.assertEqual(result["ready_passes"], ["recovery"])
        with self.assertRaisesRegex(ValueError, "already recorded"):
            self.record(result, "behavior", self.payload(result) | {"findings": []})
        result = self.record(result, "recovery", self.payload(result) | {"findings": []})
        self.assertEqual(result["ready_passes"], ["challenge"])
        result = self.record(result, "challenge", self.payload(result) | {"assessments": []})
        self.assertEqual(result["ready_passes"], ["verify"])
        result = self.record(result, "verify", self.payload(result) | {"assessments": []})
        self.assertEqual(result["status"], "reviewed_no_findings")
        self.assertFalse(result["auto_approval"])
        self.assertEqual(result["declared_reviewers"], ["coordinator"])

    def test_false_positive_is_preserved_and_not_promoted_by_reviewer_agreement(self):
        result = self.first_passes([self.finding()])
        with self.assertRaisesRegex(ValueError, "static or executed"):
            self.assess(result, "challenge", method="unresolved", evidence=["Two reviewers agree"])
        result = self.assess(result, "challenge", "dismissed")
        with self.assertRaisesRegex(ValueError, "new evidence"):
            self.assess(result, "verify")
        result = self.assess(result, "verify", "dismissed")
        self.assertEqual(result["status"], "reviewed_no_findings")
        path = Path(result["run_file"]).parent / "reports/challenge.json"
        self.assertEqual(lra.read_json(path)["assessments"][0]["decision"], "dismissed")

    def test_missing_candidate_and_duplicate_cycles_cannot_disappear_during_aggregation(self):
        result = self.first_passes([self.finding(), self.finding("C2")])
        with self.assertRaisesRegex(ValueError, "every candidate"):
            self.assess(result, "challenge")
        values = self.payload(result) | {"assessments": [
            {"finding_id": "behavior/C1", "decision": "duplicate", "duplicate_of": "behavior/C2",
             "method": "static", "evidence": ["Same cause"]},
            {"finding_id": "behavior/C2", "decision": "duplicate", "duplicate_of": "behavior/C1",
             "method": "static", "evidence": ["Same cause"]}]}
        with self.assertRaisesRegex(ValueError, "canonical"):
            self.record(result, "challenge", values)
        values["assessments"][1]["decision"] = "supported"
        result = self.record(result, "challenge", values)
        values = deepcopy(values)
        result = self.record(result, "verify", values)
        self.assertEqual(result["confirmed_candidates"], ["behavior/C2"])
        self.assertEqual(result["status"], "reviewed_with_findings")

    def test_questions_and_real_coverage_gaps_remain_incomplete(self):
        result = self.first_passes([self.finding(kind="question")])
        with self.assertRaisesRegex(ValueError, "design question"):
            self.assess(result, "challenge")
        result = self.assess(result, "challenge", "question", method="unresolved")
        value = self.payload(result) | {"assessments": [
            {"finding_id": "behavior/C1", "decision": "question", "method": "unresolved",
             "evidence": ["The specification does not define this transition"]}],
            "gaps": ["The actual downstream consumer was not available"]}
        result = self.record(result, "verify", value)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["unresolved_candidates"], ["behavior/C1"])
        self.assertTrue(result["coverage_gaps"])
        with contextlib.redirect_stdout(io.StringIO()):
            code = review.main(["status", "--project", str(self.root), "--run", result["run_id"], "--require-complete"])
        self.assertEqual(code, 2)

    def test_source_edits_invalidate_results_and_preserve_previous_rounds_with_a_bound(self):
        result = self.first_passes([self.finding()])
        original_run = Path(result["run_file"]).read_bytes()
        self.source.write_text("A revised behavior.\n")
        stale = review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))
        self.assertEqual(stale["status"], "stale")
        self.assertEqual(stale["ready_passes"], [])
        with self.assertRaisesRegex(ValueError, "source changed"):
            self.assess(result, "challenge")
        next_round = self.plan(previous=result["run_id"], reason="Recheck the revised behavior and prior concern")
        self.assertEqual(next_round["round"], 2)
        self.assertEqual(next_round["previous_run"], result["run_id"])
        self.assertEqual(Path(result["run_file"]).read_bytes(), original_run)
        with self.assertRaisesRegex(ValueError, "budget exhausted"):
            self.plan(previous=next_round["run_id"], reason="Do the same review again")

    def test_source_digest_stale_writers_and_report_tampering_are_rejected(self):
        result = self.plan()
        payload = self.payload(result) | {"findings": []}
        with self.assertRaisesRegex(ValueError, "source_digest"):
            self.record(result, "behavior", payload | {"source_digest": "wrong-source"})
        result = self.record(result, "behavior", payload)
        with self.assertRaisesRegex(ValueError, "Stale review"):
            self.record(result, "recovery", payload, expected_revision=0)
        path = Path(result["run_file"]).parent / "reports/behavior.json"
        path.write_bytes(lra.encoded(payload | {"summary": "Silently rewritten evidence"}))
        with self.assertRaisesRegex(ValueError, "changed after recording"):
            review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))

    def test_generated_packet_can_be_recovered_after_an_interrupted_write(self):
        result = self.first_passes()
        path = Path(result["requests"][0])
        path.unlink()
        recovered = review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))
        self.assertTrue(path.is_file())
        self.assertEqual(recovered["ready_passes"], ["challenge"])
        path.write_text("An unrelated user request must not be overwritten.")
        with self.assertRaisesRegex(ValueError, "modified"):
            review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))

    def test_scope_cannot_escape_through_paths_or_symlinks(self):
        outside = self.root.parent / "outside.txt"
        outside.write_text("An unrelated file.")
        (self.root / "link.txt").symlink_to(outside)
        for scope in (["../outside.txt"], ["link.txt"], [".long-running-agent/project.json"], ["."], ["missing.txt"]):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                self.plan(scope=scope)
        self.assertEqual(outside.read_text(), "An unrelated file.")

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_tracked_checkpoint_writes_do_not_invalidate_source_review(self):
        def git(*args):
            return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True)
        git("init", "-q")
        git("add", "feature.txt", ".long-running-agent/state.json", ".long-running-agent/handoff.md")
        git("-c", "user.name=Review Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "source and checkpoint")
        result = self.plan()
        lra.checkpoint(SimpleNamespace(project=str(self.root), status="running", summary="Review plan ready",
                                       next="Read the first packet", artifact=[result["run_file"]], blocker=None,
                                       expected_revision=0))
        current = review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))
        self.assertEqual(current["status"], "pending")
        self.source.write_text("Changed actual source.\n")
        current = review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))
        self.assertEqual(current["status"], "stale")

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_git_range_is_resolved_and_deleted_files_are_in_scope(self):
        def git(*args):
            return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True).stdout.strip()
        git("init", "-q")
        git("add", "feature.txt")
        git("-c", "user.name=Review Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "baseline")
        baseline = git("rev-parse", "HEAD")
        self.source.unlink()
        (self.root / "replacement.txt").write_text("New implementation.\n")
        git("add", "-u")
        git("add", "replacement.txt")
        git("-c", "user.name=Review Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "target")
        target = git("rev-parse", "HEAD")
        self.profile["extensions"]["review"]["scope"] = []
        self.save_profile()
        result = self.plan(baseline_ref=baseline, target_ref=target)
        starting_revision = result["revision"]
        run = lra.read_json(Path(result["run_file"]))
        self.assertEqual(run["source"]["versions"]["baseline"], baseline)
        self.assertIn({"path": "feature.txt", "deleted": True}, run["source"]["files"])
        old_finding = {
            "id": "C1", "title": "A baseline-side concern", "file": "feature.txt", "line": 1,
            "side": "old", "cause_key": "removed-invariant", "quote": "preserve the invariant",
            "trigger": "The removed behavior is needed", "impact": "A downstream invariant is lost",
            "evidence": ["Baseline feature.txt:1"], "counterevidence": [], "kind": "question"}
        result = self.record(result, "behavior", self.payload(result) | {"findings": [old_finding]})
        self.assertEqual(result["revision"], starting_revision + 1)
        with self.assertRaisesRegex(ValueError, "checked out"):
            self.plan(target_ref=baseline)
        (self.root / "replacement.txt").write_text("A dirty tracked edit.\n")
        self.assertEqual(review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))["status"], "stale")

    def test_custom_lenses_and_review_cli_are_portable_in_a_relocated_install(self):
        copied = self.root.parent / "relocated"
        shutil.copytree(lra.SKILL, copied, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        command = [sys.executable, str(copied / "scripts/review.py"), "plan", "--project", str(self.root)]
        result = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
        run = lra.read_json(Path(result["run_file"]))
        self.assertEqual(run["max_parallel"], 1)
        self.assertEqual([lens["id"] for lens in run["lenses"]], ["behavior", "recovery"])
        for path in result["requests"]:
            self.assertIn(self.profile["purpose"]["objective"], Path(path).read_text())
        self.assertNotIn(str(copied), self.profile_path.read_text())

    def test_solo_defaults_to_free_scope_and_collaboration_keeps_lenses_separate(self):
        self.profile["extensions"]["review"].pop("lenses")
        self.save_profile()
        solo = self.plan()
        self.assertEqual(solo["ready_passes"], ["free-scope"])
        self.profile["collaboration"]["enabled"] = True
        self.save_profile()
        collaborative = self.plan()
        self.assertIn("free-scope", collaborative["ready_passes"])
        self.assertGreater(len(collaborative["ready_passes"]), 1)

    def test_fabricated_file_line_and_quote_are_rejected_before_recording(self):
        result = self.plan()
        for changes in ({"file": "imaginary.txt"}, {"line": 500}, {"quote": "A fabricated quotation"},
                        {"side": "old"}, {"file": ".git/config"}):
            with self.subTest(changes=changes), self.assertRaises((ValueError, OSError)):
                self.record(result, "behavior", self.payload(result) | {"findings": [self.finding(**changes)]})
        self.assertEqual(lra.read_json(Path(result["run_file"]))["revision"], result["revision"])

    def test_deterministic_groups_preserve_provenance_and_distinct_causes(self):
        result = self.plan()
        _, run = review.load(self.root, result["run_id"])
        a, b = self.finding(), self.finding("C2", cause_key="different-cause")
        saved = {
            "behavior": self.payload(result) | {"reviewer": "codex-session", "findings": [a, b]},
            "recovery": self.payload(result) | {"reviewer": "claude-session", "findings": [
                self.finding(title="A differently phrased duplicate", file="./feature.txt")]}}
        first = review.merged_findings(run, saved)
        second = review.merged_findings(run, dict(reversed(list(saved.items()))))
        self.assertEqual(first, second)
        self.assertEqual(len(first), 2)
        merged = next(group for group in first if len(group["members"]) == 2)
        self.assertEqual({member["reviewer"] for member in merged["members"]},
                         {"codex-session", "claude-session"})

    def test_conflicting_final_assessments_of_the_same_cause_remain_incomplete(self):
        result = self.first_passes([self.finding(), self.finding("C2")])
        value = self.payload(result) | {"assessments": [
            {"finding_id": "behavior/C1", "decision": "supported",
             "method": "static", "evidence": ["Supporting trace"]},
            {"finding_id": "behavior/C2", "decision": "dismissed",
             "method": "static", "evidence": ["Conflicting control evidence"]}]}
        result = self.record(result, "challenge", value)
        result = self.record(result, "verify", value)
        self.assertEqual(result["status"], "incomplete")
        self.assertTrue(result["conflicting_groups"])

    def test_triage_requires_all_eight_areas_and_reasons_for_exclusions(self):
        result = self.plan(auto_triage=False)
        value = self.triage_payload(result)
        expected = {"correctness", "runtime-safety", "data-concurrency", "security-privacy",
                    "compatibility", "performance-resources", "design-maintainability", "tests-operations"}
        self.assertEqual({area["id"] for area in value["areas"]}, expected)
        missing = deepcopy(value)
        missing["areas"].pop()
        with self.assertRaisesRegex(ValueError, "every review area"):
            self.record(result, "triage", missing)
        excluded = deepcopy(value)
        excluded["areas"][0].update(applicable=False, reason="")
        with self.assertRaisesRegex(ValueError, "reason"):
            self.record(result, "triage", excluded)
        excluded["areas"][0]["reason"] = "The selected change does not touch this behavior."
        with self.assertRaisesRegex(ValueError, "excluded area"):
            self.record(result, "triage", excluded)
        self.assertEqual(lra.read_json(Path(result["run_file"]))["revision"], 0)

    def test_applicable_areas_need_a_pass_before_review_can_start(self):
        result = self.plan(auto_triage=False)
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            self.record(result, "behavior", self.payload(result) | {"findings": []})
        value = self.triage_payload(result)
        value["passes"][0]["areas"].pop()
        with self.assertRaisesRegex(ValueError, "needs an assigned pass"):
            self.record(result, "triage", value)
        value = self.triage_payload(result)
        value["passes"][0]["focus"] = "Silently replace the project owner's explicit review request."
        with self.assertRaisesRegex(ValueError, "explicitly configured"):
            self.record(result, "triage", value)

    def test_grouped_passes_track_coverage_separately_from_worker_count(self):
        self.profile["extensions"]["review"].pop("lenses")
        self.profile["collaboration"]["enabled"] = True
        self.save_profile()
        result = self.plan(auto_triage=False)
        value = self.triage_payload(result)
        excluded_reason = "The fixture changes no query, resource lifecycle or workload-dependent operation."
        for area in value["areas"]:
            if area["id"] == "performance-resources":
                area.update(applicable=False, reason=excluded_reason)
        value["passes"] = [
            {"id": "contracts", "focus": "Intent, failure behavior and compatibility.",
             "areas": ["correctness", "runtime-safety", "compatibility"]},
            {"id": "integrity", "focus": "State, trust, design and useful verification.",
             "areas": ["data-concurrency", "security-privacy", "design-maintainability", "tests-operations"]}]
        result = self.record(result, "triage", value)
        self.assertEqual(result["ready_passes"], ["contracts", "integrity", "free-scope"])
        self.assertEqual(result["max_parallel"], 1)
        for key in list(result["ready_passes"]):
            result = self.record(result, key, self.payload(result) | {"findings": []})
        result = self.record(result, "challenge", self.payload(result) | {"assessments": []})
        result = self.record(result, "verify", self.payload(result) | {"assessments": []})
        self.assertEqual(result["status"], "reviewed_no_findings")
        self.assertEqual(result["declared_reviewers"], ["coordinator"])
        self.assertEqual(len(result["area_coverage"]), 8)
        excluded = next(area for area in result["area_coverage"] if area["id"] == "performance-resources")
        self.assertEqual(excluded["status"], "not_applicable")
        self.assertEqual(excluded["reason"], excluded_reason)
        self.assertTrue(all(area["status"] == "reviewed" for area in result["area_coverage"] if area is not excluded))

    def test_area_coverage_requires_evidence_and_keeps_gaps_visible(self):
        result = self.plan()
        value = self.payload(result) | {"findings": []}
        with self.assertRaisesRegex(ValueError, "area_coverage"):
            self.record(result, "behavior", value, auto_coverage=False)
        run = lra.read_json(Path(result["run_file"]))
        assigned = next(item["areas"] for item in run["lenses"] if item["id"] == "behavior")
        value["area_coverage"] = [{"id": key, "status": "reviewed", "evidence": ["A fixture trace"]} for key in assigned]
        value["area_coverage"][0].update(status="gap", evidence=["Required consumer source was unavailable"])
        with self.assertRaisesRegex(ValueError, "gaps"):
            self.record(result, "behavior", value, auto_coverage=False)
        value["gaps"] = ["Required consumer source was unavailable"]
        result = self.record(result, "behavior", value, auto_coverage=False)
        result = self.record(result, "recovery", self.payload(result) | {"findings": []})
        result = self.record(result, "challenge", self.payload(result) | {"assessments": []})
        result = self.record(result, "verify", self.payload(result) | {"assessments": []})
        self.assertEqual(result["status"], "incomplete")
        self.assertIn(assigned[0], result["unreviewed_areas"])
        self.assertTrue(result["coverage_gaps"])

    def test_legacy_runs_resume_without_inserting_triage_or_rewriting_requests(self):
        result = self.plan(auto_triage=False)
        directory, run = review.load(self.root, result["run_id"])
        for key in ("area_catalog", "area_assessment", "lenses_explicit", "collaboration_enabled"):
            run.pop(key)
        review.write_packets(self.root, directory, run, {})
        lra.atomic_write(directory / "run.json", lra.encoded(run))
        request = directory / "requests/behavior.md"
        original = request.read_bytes()
        status = review.status(SimpleNamespace(project=str(self.root), run=result["run_id"]))
        self.assertEqual(status["ready_passes"], ["behavior", "recovery"])
        self.assertEqual(status["area_coverage"], [])
        self.assertEqual(request.read_bytes(), original)
        updated = self.record(status, "behavior", self.payload(status) | {"findings": []})
        self.assertEqual(updated["ready_passes"], ["recovery"])

    def test_project_can_extend_areas_without_replacing_the_shared_taxonomy(self):
        self.profile["extensions"]["review"]["extra_areas"] = [
            {"id": "accessibility", "name": "Accessibility", "focus": "Keyboard, focus and assistive-technology behavior."}]
        self.save_profile()
        result = self.plan(auto_triage=False)
        self.assertEqual(len(result["area_coverage"]), 9)
        self.assertIn("accessibility", {area["id"] for area in result["area_coverage"]})
        self.profile["extensions"]["review"]["extra_areas"][0]["id"] = "correctness"
        self.save_profile()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.plan(auto_triage=False)


if __name__ == "__main__":
    unittest.main()
