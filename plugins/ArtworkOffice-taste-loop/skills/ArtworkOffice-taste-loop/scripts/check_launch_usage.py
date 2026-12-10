"""Exercise local quota projection, decisions and evidence without opening a session."""

import argparse
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import four_team_roles as roles
import launch_usage as usage
import start_standard_worker as launcher
import workpacks


AT = 1_795_900_000_000
TREE = "local-worktree"
PLAN = {"work_level": "Fixture", "providers": {
    "claude": {"model": "claude-haiku-example", "effort": "low"},
    "codex": {"model": "gpt-fixture", "effort": "high"}}}


def window(used, minutes=10080, reset=AT + 10_000):
    return {"usedPercent": used, "windowMinutes": minutes, "resetsAt": reset}


def listing(left=22, right=41, family=42):
    result = {"rateLimits": {}}
    for name, used in zip(usage.AGENTS, (left, right)):
        account = "sensitive-fixture-id-" + name
        result[name] = {"activeAccountId": account, "accounts": [{"email": "test@example.invalid",
                        "organizationName": "sensitive-fixture-company"}]}
        result["rateLimits"][name] = {"status": "ok", "updatedAt": AT, "error": None,
            "session": None, "weekly": window(used), "monthly": None, "usageMetadata": {
                "readingAccount": {"accountId": account, "runtime": "host", "wslDistro": None}}}
        result["rateLimits"][name + "Target"] = {"runtime": "host", "wslDistro": None}
    if family is not None:
        result["rateLimits"]["claude"]["fableWeekly"] = window(family)
    return {"ok": True, "result": result}


def project(value):
    return usage.project_listing(json.dumps(value).encode(), usage.policy())


def run_decision(value, *, plan=PLAN, at=AT, excluded=None):
    candidates = usage.evaluate(project(value), usage.policy(), plan, at)
    return candidates, usage.choose(candidates, excluded)


class UsageDecisions(unittest.TestCase):
    def test_r05_g_stale_unconfirmed_account_preserves_the_previous_fresh_reading(self):
        first = listing()
        first["result"]["rateLimits"]["claude"]["status"] = "error"
        first["result"].pop("codex")
        first["result"]["rateLimits"]["codex"].pop("usageMetadata")
        second = copy.deepcopy(first)
        second["result"]["rateLimits"]["codex"].update(updatedAt=AT - usage.MAX_AGE_MS - 1, weekly=window(99))
        with patch.object(usage, "fetch", side_effect=[json.dumps(value).encode() for value in (first, second)]):
            readings = usage.Readings(usage.policy(), PLAN, env={}, clock=lambda: AT, monotonic=lambda: 0,
                                      wait=lambda seconds: None)
            readings.first()
        self.assertEqual(readings.calls, 2)
        self.assertEqual(readings.candidates(AT)["codex"]["remaining"], 59)
        self.assertEqual(readings.candidates(AT + usage.MAX_AGE_MS + 1)["codex"]["failure"], "stale")

    def test_round4_b6_preserves_a_fresh_reading_when_the_same_account_returns_stale_data(self):
        first = listing()
        first["result"]["rateLimits"]["claude"]["status"] = "error"
        second = copy.deepcopy(first)
        second["result"]["rateLimits"]["codex"].update(updatedAt=AT - usage.MAX_AGE_MS - 1, weekly=window(99))
        for same_account in (True, False):
            with self.subTest(same_account=same_account):
                later = copy.deepcopy(second)
                if not same_account:
                    later["result"]["codex"]["activeAccountId"] = "another-account"
                    later["result"]["rateLimits"]["codex"]["usageMetadata"]["readingAccount"]["accountId"] = "another-account"
                with patch.object(usage, "fetch", side_effect=[json.dumps(value).encode() for value in (first, later)]):
                    readings = usage.Readings(usage.policy(), PLAN, env={}, clock=lambda: AT, monotonic=lambda: 0,
                                              wait=lambda seconds: None)
                    readings.first()
                candidate = readings.candidates(AT)["codex"]
                self.assertEqual(candidate["remaining"], 59 if same_account else None)
                self.assertEqual(readings.candidates(AT + usage.MAX_AGE_MS + 1)["codex"]["failure"], "stale")

    def test_the_two_measured_pairs_switch_with_model_family(self):
        family_plan = copy.deepcopy(PLAN)
        family_plan["providers"]["claude"]["model"] = "claude-fable-5-5"
        for weekly, special, normal, family in [(22, 42, 78, 58), (24, 46, 76, 54)]:
            data = listing(weekly, 41, special)
            for plan, score, agent in [(PLAN, normal, "claude"), (family_plan, family, "codex")]:
                candidates, selected = run_decision(data, plan=plan)
                self.assertEqual(candidates["claude"]["remaining"], score)
                self.assertEqual(candidates["codex"]["remaining"], 59)
                self.assertEqual(selected["agent"], agent)

    def test_windows_include_session_monthly_and_unknown_and_project_privately(self):
        raw = listing()
        entry = raw["result"]["rateLimits"]["claude"]
        entry.update(session=window(45, 300), monthly=window(52, 43200))
        entry["sensitive-fixture-unknown-window"] = window(71)
        entry["extraUsage"] = {"private": "sensitive-fixture-extra"}
        candidates, decision = run_decision(raw)
        self.assertEqual(decision["agent"], "codex")
        self.assertEqual(candidates["claude"]["remaining"], 29)
        opaque = [item for item in candidates["claude"]["windows"] if item["name"].startswith("unknown-")]
        self.assertEqual(len(opaque), 1)
        self.assertEqual((opaque[0]["applies"], opaque[0]["scope"]), (True, "unmapped_applies_to_all"))
        self.assertEqual(candidates["claude"]["general_remaining"], 48)
        self.assertNotIn(b"sensitive-fixture", usage.encoded(candidates))
        self.assertNotIn(b"@example.invalid", usage.encoded(candidates))

    def test_expiry_window_dates_and_invalid_ratings(self):
        for age, cause in [(360001, "stale"), (360000, None), (-60000, None), (-60001, "future_read_time")]:
            raw = listing()
            raw["result"]["rateLimits"]["claude"]["updatedAt"] = AT - age
            candidates, _ = run_decision(raw)
            self.assertEqual(candidates["claude"]["failure"], cause)
        for unhealthy in [None, "20", True, -1, 101, float("nan"), float("inf")]:
            raw = listing()
            raw["result"]["rateLimits"]["claude"]["weekly"]["usedPercent"] = unhealthy
            candidates, winner = run_decision(raw)
            self.assertEqual(candidates["claude"]["failure"], "invalid_usage")
            self.assertEqual(winner["agent"], "codex")
        raw = listing()
        raw["result"]["rateLimits"]["claude"]["weekly"] = None
        self.assertEqual(run_decision(raw)[0]["claude"]["failure"], "no_applicable_window")
        del raw["result"]["rateLimits"]["claude"]["updatedAt"]
        self.assertEqual(run_decision(raw)[0]["claude"]["failure"], "invalid_read_time")

    def test_reset_does_not_refill_a_quota_without_a_new_read(self):
        raw = listing(100, 100)
        for instant in (AT, AT + 10_001):
            candidates, decision = run_decision(raw, at=instant)
            self.assertEqual(candidates["claude"]["status"], "exhausted")
            self.assertEqual(decision["reason"], "quota_exhausted")
        before = run_decision(raw)[1]
        after = run_decision(raw, at=AT + 10_001)[1]
        self.assertEqual((before["retry_at_ms"], after["retry_at_ms"]), (AT + 10_000, None))
        raw["result"]["rateLimits"]["claude"].update(updatedAt=AT + 10_001, weekly=window(1))
        self.assertEqual(run_decision(raw, at=AT + 10_001)[1]["agent"], "claude")

    def test_profile_disagreement_and_unreadable_reasons_are_sanitized(self):
        raw = listing()
        limits = raw["result"]["rateLimits"]
        limits["claude"]["usageMetadata"]["readingAccount"]["accountId"] = "sensitive-fixture-other-profile"
        self.assertEqual(run_decision(raw)[0]["claude"]["failure"], "profile_mismatch")
        for state in ("error", "unavailable", "sensitive-fixture-state"):
            limits["claude"]["usageMetadata"] = {}
            limits["claude"].update(status=state, error="sensitive-fixture-error @example.invalid")
            limits["codex"]["weekly"]["usedPercent"] = 100
            candidates, decision = run_decision(raw)
            self.assertEqual(decision["reason"], "unreadable_and_exhausted")
            self.assertNotIn(b"sensitive-fixture", usage.encoded(candidates))
        limits["codex"]["status"] = "error"
        self.assertEqual(run_decision(raw)[1]["reason"], "no_reading")

    def test_ties_and_exclusion(self):
        raw = listing(41, 41, None)
        self.assertEqual(run_decision(raw)[1]["reason"], "provider_order")
        limits = raw["result"]["rateLimits"]
        limits["codex"]["weekly"]["resetsAt"] = AT + 1
        self.assertEqual(run_decision(raw)[1]["reason"], "earlier_limiting_reset")
        self.assertEqual(run_decision(raw)[1]["agent"], "codex")
        limits["claude"]["weekly"]["resetsAt"] = None
        limits["claude"]["monthly"] = window(10, 10080, None)
        limits["codex"]["monthly"] = window(13, 10080, None)
        self.assertEqual(run_decision(raw)[1]["reason"], "higher_longest_general")
        self.assertEqual(run_decision(raw)[1]["agent"], "claude")
        excluded = usage.exclusion({"agent": "claude", "code": "needs_attention", "reason": "A modal may interrupt the task."})
        self.assertEqual(run_decision(raw, excluded=excluded)[1]["agent"], "codex")
        self.assertEqual(run_decision(raw)[1]["agent"], "claude")
        for changed in ({"code": ""}, {"reason": ""}, {"reason": "contact x@example.invalid"}, {"agent": "all"}):
            with self.assertRaisesRegex(ValueError, "Exclusion needs"):
                usage.exclusion({**excluded, **changed})

    def test_k8_exclusions_store_a_code_of_the_closed_table_with_its_fixed_description(self):
        table = usage.exclusion_codes()
        self.assertTrue({"cross-review", "long-start", "provider-unavailable", "owner-instruction"} <= table.keys())
        stored = usage.new_exclusion("claude", "long-start")
        self.assertEqual(stored, {"agent": "claude", "code": "long-start", "description": table["long-start"]})
        self.assertEqual(usage.exclusion(stored), stored)
        with self.assertRaisesRegex(ValueError, "자유"):
            usage.new_exclusion("claude", "long-start", "Contact the person named Kim about it.")
        with self.assertRaisesRegex(ValueError, "정해진"):
            usage.new_exclusion("claude", "modal")
        for changed in ({"description": "a free note"}, {"code": "unknown-code"}, {"agent": "all"},
                        {"code": "unknown-code", "description": None}, {"code": "unknown-code", "description": ""}):
            with self.assertRaises(ValueError):
                usage.exclusion({**stored, **changed})
        # Decisions archived before the table keep verifying with their free reason.
        legacy = {"agent": "claude", "code": "modal", "reason": "Unattended task could stall."}
        self.assertEqual(usage.exclusion(legacy), legacy)

    def test_retry_replaces_both_readings_and_uses_a_local_bounded_command(self):
        raw = listing()
        raw["result"]["rateLimits"]["claude"]["status"] = "error"
        first = project(raw)
        raw = listing()
        raw["result"]["rateLimits"]["codex"]["status"] = "error"
        second = project(raw)
        with patch.object(usage, "lookup", side_effect=[first, second]) as lookup:
            readings = usage.Readings(usage.policy(), PLAN, env={}, clock=lambda: AT, monotonic=lambda: 0, wait=lambda x: None)
            readings.first()
            self.assertEqual(readings.calls, 2)
            self.assertFalse(readings.refresh())
            self.assertEqual(lookup.call_count, 2)
            # K-7: the failed second reading of Codex does not discard its still fresh first reading.
            self.assertEqual(readings.candidates(AT)["codex"]["status"], "available")
            self.assertEqual(readings.candidates(AT)["claude"]["status"], "available")
        for failure in ("timed_out", "command_failed", "invalid_listing"):
            with self.subTest(failure=failure), patch.object(
                    usage, "lookup", side_effect=[first, {a: usage.unavailable(failure) for a in usage.AGENTS}]):
                readings = usage.Readings(usage.policy(), PLAN, env={}, clock=lambda: AT, monotonic=lambda: 0,
                                          wait=lambda x: None)
                readings.first()
                self.assertEqual(readings.candidates(AT)["codex"]["status"], "available")
                self.assertEqual(readings.candidates(AT + usage.MAX_AGE_MS + 1)["codex"]["failure"], "stale")
        # K-7: a later lookup that answers ok but holds no usable usage is judged like a failed one.
        for empty in ({"weekly": None}, {"weekly": window(None)}):
            raw = listing()
            raw["result"]["rateLimits"]["claude"]["status"] = "error"
            raw["result"]["rateLimits"]["codex"].update(empty)
            with self.subTest(empty=empty), patch.object(usage, "lookup", side_effect=[first, project(raw)]):
                readings = usage.Readings(usage.policy(), PLAN, env={}, clock=lambda: AT, monotonic=lambda: 0,
                                          wait=lambda x: None)
                readings.first()
                self.assertEqual(readings.candidates(AT)["codex"]["status"], "available")
        raw = listing()
        raw["result"]["rateLimits"]["codex"]["usageMetadata"]["readingAccount"]["accountId"] = "changed-profile"
        raw["result"]["rateLimits"]["claude"]["status"] = "error"
        changed = project(raw)
        with patch.object(usage, "lookup", side_effect=[first, changed]):
            readings = usage.Readings(usage.policy(), PLAN, env={}, clock=lambda: AT, monotonic=lambda: 0,
                                      wait=lambda x: None)
            readings.first()
            # A changed profile is never covered by the earlier reading.
            self.assertEqual(readings.candidates(AT)["codex"]["failure"], "profile_mismatch")
        def run(command, **options):
            self.assertEqual(command, ["orca", "account", "list", "--json"])
            self.assertLessEqual(options["timeout"], 5)
            self.assertNotIn("ORCA_ENVIRONMENT", options["env"])
            self.assertNotIn("ORCA_PAIRING_CODE", options["env"])
            raise subprocess.TimeoutExpired(command, options["timeout"], output=b"sensitive-fixture-error")
        result = usage.lookup(5, usage.policy(), None, {"ORCA_ENVIRONMENT": "other", "ORCA_PAIRING_CODE": "other"}, run)
        self.assertEqual(result["codex"]["failure"], "timed_out")
        self.assertNotIn(b"sensitive-fixture", usage.encoded(result))


class OpeningEvidence(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.wiki = self.root / "wiki"
        (self.wiki / "000_Raw").mkdir(parents=True)
        self.env = patch.dict(os.environ, {usage.state.TEST_STATE_DIR: str(self.root),
                                           "ORCA_TERMINAL_HANDLE": "term_main",
                                           "ARTWORKOFFICE_WIKI_ROOT": str(self.wiki)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.spec = launcher.INSTRUCTION + "ArtworkOffice usage fixture"
        self.args = argparse.Namespace(agent=None, model=None, effort=None, exclude_agent=None, exclude_code=None,
            exclude_reason=None, spec_file=None, task="task_a", retry_of=None, run="run_a",
            worktree="id:" + TREE, lecture=Path("school"), evidence_package="W01", evidence_role=None, attempt_id=None)

    def call(self, args=None, *, readings=None, lock_error=None, transport_error=None, clock=None):
        out = io.StringIO()
        raw = readings or [project(listing())]
        dispatch = "ctx_next" if usage.record_path(self.root, "ctx_test", "opening").exists() else "ctx_test"
        receipt = {"result": {"status": "ready", "dispatchId": dispatch, "terminalHandle": "term_test"}}
        with contextlib.redirect_stdout(out), patch.object(usage, "lookup", side_effect=raw) as lookup, \
                patch.object(usage, "account_lookup", return_value={}), \
                patch.object(usage, "now_ms", side_effect=clock or (lambda: AT)), \
                patch.object(usage.Readings, "first", autospec=True, side_effect=self.first), \
                patch.object(launcher, "require_standard", side_effect=lock_error) as require, \
                patch.object(launcher, "existing_task_spec", return_value=self.spec), \
                patch.object(launcher, "run_json", side_effect=transport_error, return_value=(0, receipt)) as start, \
                patch.object(launcher, "recover_staged_start",
                             return_value={"status": "accepted", "dispatch": dispatch, "terminal": "term_test"}):
            code = launcher.start_new(copy.deepcopy(args or self.args), self.root, PLAN)
        return code, json.loads(out.getvalue()), lookup, require, start

    @staticmethod
    def first(readings):
        readings.clock = lambda: AT
        readings.wait = lambda seconds: None
        return ORIGINAL_FIRST(readings)

    def test_round4_kb3_failed_opening_write_is_pending_and_reconcile_uses_the_saved_decision(self):
        path = usage.record_path(self.root, "ctx_test", "opening")
        publish = usage.publish

        def fail_opening(destination, value):
            if destination == path:
                raise PermissionError("fixture opening write failure")
            publish(destination, value)

        with patch.object(usage, "publish", side_effect=fail_opening):
            code, outcome, _, _, start = self.call()
        self.assertNotEqual(code, 0)
        self.assertEqual((outcome["status"], outcome["dispatch"]), ("start_unknown", "ctx_test"))
        self.assertIn("reconcile", outcome["error"])
        self.assertFalse(path.exists())
        start.assert_called_once()

        lecture = self.root / "school"
        ledger = workpacks.new_ledger(lecture)
        ledger["packages"] = [{"id": "W01", "launch_plans": {"worker": PLAN}}]
        workpacks.save(lecture, ledger)
        worker = {"dispatch": {"id": "ctx_test", "taskId": "task_a", "assigneeHandle": "term_test"}}
        issued = {"preamble": "Native" + chr(10) + "=== TASK ===" + chr(10) + self.spec}
        args = ["launcher", "--agent", "claude", "--run", "run_a", "--worktree", "id:" + TREE,
                "--reconcile", "ctx_test"]

        with patch.object(sys, "argv", args), patch.object(Path, "cwd", return_value=self.root), \
                patch.object(launcher, "orca_query", side_effect=[worker, issued]), \
                patch.dict(os.environ, {"ARTWORKOFFICE_WIKI_ROOT": str(self.root / "other-wiki")}), \
                patch.object(launcher, "require_standard"), contextlib.redirect_stdout(io.StringIO()), \
                patch.object(launcher, "recover_staged_start", return_value={"status": "accepted"}) as recover:
            self.assertEqual(launcher.main(), 0)
        recover.assert_called_once()
        self.assertEqual(recover.call_args.kwargs["decision"]["attempt"], outcome["attempt"])
        draft = usage.read(usage.record_path(self.root, outcome["attempt"], "opening-draft"))
        self.assertEqual(draft["vault"], str(self.wiki))

    def test_round4_kb3_a_failed_draft_write_prevents_dispatch(self):
        publish = usage.publish

        def fail_draft(path, value):
            if path.name.endswith(".opening-draft.json"):
                raise PermissionError("fixture draft write failure")
            publish(path, value)

        with patch.object(usage, "publish", side_effect=fail_draft):
            code, result, _, _, start = self.call()
        self.assertEqual((code, result["status"]), (1, "not_issued"))
        start.assert_not_called()

    def test_round4_kb3_a_pending_decision_has_one_exact_receipt_and_an_unchanged_account(self):
        _, result, _, _, _ = self.call()
        attempt, dispatch, terminal = (result[key] for key in ("attempt", "dispatch", "terminal"))
        account = usage.record_path(self.root, attempt, "account")
        self.assertIsNone(launcher.pending_opening_decision(self.root, dispatch, "term_other"))
        saved = usage.read(account)
        account.unlink()
        usage.publish(account, {**saved, "account": "changed"})
        with self.assertRaisesRegex(ValueError, "계정이 달라"):
            launcher.pending_opening_decision(self.root, dispatch, terminal)
        other = "c" * 32
        usage.publish(usage.record_path(self.root, other, "identity"),
                      {"attempt": other, "dispatch": dispatch, "terminal": terminal})
        usage.publish(usage.record_path(self.root, other, "opening-draft"), {})
        with self.assertRaisesRegex(ValueError, "여러 개"):
            launcher.pending_opening_decision(self.root, dispatch, terminal)

    def test_round4_kb3_reconcile_preserves_legacy_records_and_refuses_a_conflicting_record(self):
        launcher.restore_opening_record(self.root, "c" * 32, "ctx_old", "task_old")
        self.assertFalse(usage.record_path(self.root, "ctx_old", "opening").exists())
        self.assertIsNone(launcher.pending_opening_decision(self.root, "ctx_old", "term_old", attempt="c" * 32))
        code, result, _, _, _ = self.call()
        self.assertEqual(code, 0)
        path = usage.record_path(self.root, "ctx_test", "opening")
        opening = usage.read(path)
        path.unlink()
        conflicting = {**opening, "vault": str(self.root / "other-wiki")}
        usage.publish(path, conflicting)
        with self.assertRaisesRegex(ValueError, "처음 준비한 내용과 다릅니다"):
            launcher.restore_opening_record(self.root, result["attempt"], "ctx_test", "task_a")
        self.assertEqual(usage.read(path), conflicting)

    def test_new_openings_read_again_and_pending_does_not_fallback(self):
        first = self.call(transport_error=ValueError("uncertain start"))
        second = self.call(readings=[project(listing(80, 41))])
        self.assertEqual((first[0], second[0]), (3, 0))
        self.assertNotEqual(first[1]["attempt"], second[1]["attempt"])
        self.assertEqual((first[1]["launch"]["agent"], second[1]["launch"]["agent"]), ("claude", "codex"))
        self.assertEqual((first[2].call_count, second[2].call_count), (1, 1))
        self.assertEqual(first[4].call_count, 1)
        saved = usage.read(usage.record_path(self.root, first[1]["attempt"], "decision"))
        self.assertEqual(first[1]["decision_sha256"], usage.digest(saved))
        same = copy.deepcopy(self.args)
        same.attempt_id = saved["attempt"]
        with self.assertRaisesRegex(ValueError, "already been used"):
            self.call(same)

    def test_kb3_the_wiki_is_settled_before_orca_opens_anything_and_written_into_the_opening(self):
        code, result, _, _, start = self.call()
        self.assertEqual((code, result["status"]), (0, "accepted"))
        opening = usage.read(usage.record_path(self.root, "ctx_test", "opening"))
        self.assertEqual(opening["vault"], str(self.wiki.resolve()))
        # Two registered vaults and no choice: refused in plain words before worker-start, nothing opened.
        config = self.root / "config"
        (config / "obsidian").mkdir(parents=True)
        second = self.root / "second"
        (second / "000_Raw").mkdir(parents=True)
        (config / "obsidian/obsidian.json").write_text(json.dumps({"vaults": {
            "a": {"path": str(self.wiki)}, "b": {"path": str(second)}}}), encoding="utf-8")
        for env in ({"APPDATA": str(config), "XDG_CONFIG_HOME": str(config)},
                    {"APPDATA": str(self.root / "absent"), "XDG_CONFIG_HOME": str(self.root / "absent")}):
            with self.subTest(env=sorted(env.values())[0]), patch.dict(os.environ, env):
                os.environ.pop("ARTWORKOFFICE_WIKI_ROOT")
                try:
                    with patch.object(Path, "home", return_value=config):
                        code, result, _, _, start = self.call()
                finally:
                    os.environ["ARTWORKOFFICE_WIKI_ROOT"] = str(self.wiki)
                self.assertEqual((code, result["status"]), (1, "not_issued"))
                start.assert_not_called()
                self.assertIn("wiki_choice.py set", result["error"])   # 정하지 않았으면 사용자에게 물어 정하라는 안내(R179)
                self.assertIn("위키", result["error"])
                self.assertIn("열리지 않았습니다", result["error"])

    def account_call(self, before, after, *, reading_account=True, dispatch="ctx_test"):
        out = io.StringIO()
        receipt = {"result": {"status": "ready", "dispatchId": dispatch, "terminalHandle": "term_test"}}
        raw = listing()
        for agent in usage.AGENTS:
            raw["result"][agent]["activeAccountId"] = before
            raw["result"]["rateLimits"][agent]["usageMetadata"]["readingAccount"]["accountId"] = before
            if not reading_account:
                del raw["result"]["rateLimits"][agent]["usageMetadata"]["readingAccount"]["accountId"]
        data = json.dumps(raw).encode()
        reread = {agent: after for agent in usage.AGENTS}
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()) as err, \
                patch.object(usage, "fetch", return_value=data), \
                patch.object(usage, "account_lookup", return_value=reread), \
                patch.object(usage, "now_ms", side_effect=lambda: AT), \
                patch.object(usage.Readings, "first", autospec=True, side_effect=self.first), \
                patch.object(launcher, "require_standard"), \
                patch.object(launcher, "existing_task_spec", return_value=self.spec), \
                patch.object(launcher, "run_json", return_value=(0, receipt)), \
                patch.object(launcher, "recover_staged_start",
                             return_value={"status": "accepted", "dispatch": dispatch, "terminal": "term_test"}):
            code = launcher.start_new(copy.deepcopy(self.args), self.root, PLAN)
        return code, json.loads(out.getvalue()), err.getvalue()

    def test_k6_the_account_is_read_again_after_the_opening_and_only_its_sameness_is_kept(self):
        code, result, _ = self.account_call("synthetic-account-1", "synthetic-account-1")
        self.assertEqual((code, result["status"], result["account"]), (0, "accepted", "same"))
        code, result, err = self.account_call("synthetic-account-1", "synthetic-account-2", dispatch="ctx_changed")
        self.assertEqual((code, result["status"], result["account"]), (1, "start_unknown", "changed"))
        self.assertEqual(result["stop_command"], "orca orchestration worker-stop --dispatch ctx_changed")
        self.assertIn(result["stop_command"], err)
        code, result, _ = self.account_call("synthetic-account-1", None, dispatch="ctx_unverified")
        self.assertEqual((code, result["account"]), (0, "unverified"))
        for path in usage.journal(self.root).iterdir():
            data = path.read_bytes()
            self.assertNotIn(b"synthetic-account", data, path.name)
            for value in ("synthetic-account-1", "synthetic-account-2"):
                self.assertNotIn(hashlib.sha256(value.encode()).hexdigest().encode(), data)

    def test_k6_a_reading_without_its_reading_account_is_unverified_never_same(self):
        code, result, _ = self.account_call("synthetic-account-1", "synthetic-account-1", reading_account=False)
        self.assertEqual((code, result["account"]), (0, "unverified"))
        recorded = usage.read(usage.record_path(self.root, result["attempt"], "account"))
        self.assertEqual(recorded["account"], "unverified")

    def test_r14_header_role_disagreement_is_refused_before_any_reading_or_orca_call(self):
        cases = (("ArtworkOffice four-team / execution", None, "execution", "worker"),
                 ("ArtworkOffice four-team / meta", "situation", "meta", "situation"),
                 ("ArtworkOffice work / W01" + chr(10) + "no approval line", "execution", "선언 없음", "execution"))
        for header, role, named, shown in cases:
            with self.subTest(header=header, role=role):
                brief = self.root / ("brief-" + str(role) + ".txt")
                brief.write_bytes((launcher.INSTRUCTION + header + chr(10) + "Role scope: x").encode("utf-8"))
                args = copy.deepcopy(self.args)
                args.spec_file, args.task, args.evidence_role = brief, None, role
                calls = []
                record = lambda *a, **k: calls.append(a)
                with (patch.object(launcher, "orca_query", side_effect=record),
                      patch.object(roles, "orca_query", side_effect=record),
                      patch.object(usage, "lookup", side_effect=record),
                      patch.object(launcher, "run_json", side_effect=record)):
                    with self.assertRaisesRegex(ValueError, named + ".*" + shown):
                        launcher.start_new(args, self.root, PLAN)
                self.assertEqual(calls, [])
                folder = usage.journal(self.root)
                self.assertEqual(list(folder.glob("*.decision.json")) if folder.exists() else [], [])

    def test_r14_agreeing_role_headers_still_open(self):
        for header, role in (("ArtworkOffice four-team / situation", "situation"),
                             ("ArtworkOffice usage fixture", None),
                             ("ArtworkOffice work / W01" + chr(10) + "v3:" + "a" * 64, "execution")):
            with self.subTest(role=role):
                self.assertEqual(launcher.opening_role(launcher.INSTRUCTION + header, role, "W01"), role)

    def test_r14_a_tab_that_can_never_be_accepted_gets_the_exact_stop_command(self):
        out, err = io.StringIO(), io.StringIO()
        receipt = {"result": {"status": "ready", "dispatchId": "ctx_test", "terminalHandle": "term_test"}}
        refusal = ValueError("Issued usage proof differs from this approved launch")
        with (contextlib.redirect_stdout(out), contextlib.redirect_stderr(err),
              patch.object(usage, "lookup", side_effect=[project(listing())]),
              patch.object(usage, "account_lookup", return_value={}),
              patch.object(usage, "now_ms", side_effect=lambda: AT),
              patch.object(usage.Readings, "first", autospec=True, side_effect=self.first),
              patch.object(launcher, "require_standard"),
              patch.object(launcher, "existing_task_spec", return_value=self.spec),
              patch.object(launcher, "run_json", return_value=(0, receipt)),
              patch.object(launcher, "recover_staged_start", side_effect=refusal)):
            code = launcher.start_new(copy.deepcopy(self.args), self.root, PLAN)
        result = json.loads(out.getvalue())
        self.assertEqual((code, result["status"]), (1, "start_unknown"))
        self.assertEqual(result["stop_command"], "orca orchestration worker-stop --dispatch ctx_test")
        self.assertIn(result["stop_command"], err.getvalue())
        identity = usage.read(usage.record_path(self.root, result["attempt"], "identity"))
        self.assertEqual(identity["dispatch"], "ctx_test")

    def test_explicit_agent_standard_lock_and_eligibility_cannot_be_bypassed(self):
        args = copy.deepcopy(self.args)
        args.agent = "codex"
        code, result, lookup, require, start = self.call(args)
        self.assertEqual((code, result["status"], lookup.call_count), (1, "not_issued", 1))
        self.assertIn("Explicit provider", result["error"])
        require.assert_not_called()
        start.assert_not_called()
        code, result, lookup, require, start = self.call(lock_error=ValueError("Fast lock"))
        self.assertEqual(code, 1)
        self.assertIn("Fast lock", result["error"])
        require.assert_called_once_with("claude", self.root)
        start.assert_not_called()
        for raw, reason in ((listing(100, 100, None), "quota_exhausted"), ({}, "no_reading")):
            code, result, _, require, start = self.call(readings=[project(raw)] * 2)
            self.assertEqual((code, result["selection"]["reason"]), (1, reason))
            start.assert_not_called()

    def test_prelaunch_expiration_rereads_then_refuses(self):
        expired = AT + usage.MAX_AGE_MS + 1
        code, result, lookup, require, start = self.call(
            readings=[project(listing())] * 2, clock=iter((AT, expired, expired, expired)).__next__)
        self.assertEqual(code, 1)
        self.assertEqual(lookup.call_count, 2)
        start.assert_not_called()
        self.assertIn(result["selection"]["reason"], ("no_reading", "higher_remaining"))

    def test_exclusion_needs_the_live_coordinator_and_is_single_use(self):
        args = copy.deepcopy(self.args)
        args.exclude_agent, args.exclude_code = "claude", "long-start"
        with patch.object(roles, "coordinator", return_value=("term_other", TREE)):
            with self.assertRaisesRegex(ValueError, "Only the main"):
                self.call(args)
        with patch.object(roles, "coordinator", return_value=("term_main", TREE)):
            result = self.call(args)[1]
            args.exclude_reason = "A free sentence the coordinator wrote."
            with self.assertRaisesRegex(ValueError, "자유"):
                self.call(args)
        self.assertEqual(result["launch"]["agent"], "codex")
        self.assertEqual(self.call()[1]["launch"]["agent"], "claude")
        recorded = usage.exclusions(self.root, "school")[0]
        self.assertEqual((recorded["code"], recorded["description"]),
                         ("long-start", usage.exclusion_codes()["long-start"]))
        for path in usage.journal(self.root).iterdir():
            self.assertNotIn("free sentence".encode(), path.read_bytes())

    # R152 (addendum sections 3 and 4): the opening record and the two kinds.
    def brief_call(self, criteria="Criteria: check the numbers.", readings=None, **fields):
        spec = self.root / "brief.txt"
        spec.write_bytes((launcher.INSTRUCTION + "ArtworkOffice Lecture / W01" + chr(10) + criteria).encode("utf-8"))
        args = copy.deepcopy(self.args)
        args.task, args.spec_file = None, spec
        for key, value in fields.items():
            setattr(args, key, value)
        with patch.object(Path, "home", return_value=self.root):
            code, result, lookup, require, start = self.call(args, readings=readings)
        issued = None
        if start.call_args:
            pointer = start.call_args.kwargs["brief"]
            location = pointer.partition("Read the complete UTF-8 brief at ")[2].partition(".txt")[0] + ".txt"
            issued = Path(location).read_bytes().decode("utf-8")
        return code, result, issued, start

    def project_files(self):
        lecture = self.root / "school"
        ledger = workpacks.new_ledger(lecture)
        ledger["packages"] = [{"id": "W01", "owner": "work", "state": "open", "title": "fixture",
                               "summary": "materials/작업별_정리/01_fixture.md"}]
        workpacks.save(lecture, ledger)
        for name in ("materials/작업별_정리/01_fixture.md", "materials/상황정리/W01_상황묘사.md",
                     "out/a.md", "out/sub/b.md", "out/node_modules/x.js", "out/old_report.md"):
            (lecture / name).parent.mkdir(parents=True, exist_ok=True)
            (lecture / name).write_bytes(name.encode("utf-8"))

    def test_r152_the_opening_record_names_the_opener_kind_package_and_lecture(self):
        code, result, _, _, _ = self.call()
        self.assertEqual(code, 0)
        record = usage.read(usage.record_path(self.root, "ctx_test", "opening"))
        self.assertEqual({key: record[key] for key in ("opener", "kind", "package", "lecture", "run", "worktree",
                                                       "agent", "dispatch")},
                         {"opener": {"terminal": "term_main", "dispatch": None, "role": "main"}, "kind": "shared",
                          "package": "W01", "lecture": "school", "run": "run_a", "worktree": TREE,
                          "agent": result["launch"]["agent"], "dispatch": "ctx_test"})
        self.assertNotIn("report", record)

    def test_r152_a_shared_opening_names_the_situation_document_and_the_summary_first(self):
        self.project_files()
        code, _, issued, _ = self.brief_call()
        self.assertEqual(code, 0)
        head = launcher.SHARED_HEAD
        self.assertTrue(issued.startswith(launcher.INSTRUCTION + "ArtworkOffice Lecture / W01" + chr(10) + head))
        self.assertIn("- school/materials/상황정리/W01_상황묘사.md", issued)
        self.assertIn("- school/materials/작업별_정리/01_fixture.md", issued)
        self.assertTrue(issued.endswith("Criteria: check the numbers."))
        self.assertNotIn(launcher.INDEPENDENT_HEAD, issued)
        # Nothing is added when the ledger names no such file.
        for name in ("materials/작업별_정리/01_fixture.md", "materials/상황정리/W01_상황묘사.md"):
            (self.root / "school" / name).unlink()
        code, _, issued, _ = self.brief_call(criteria="Second.")
        self.assertEqual((code, issued), (0, launcher.INSTRUCTION + "ArtworkOffice Lecture / W01" + chr(10) + "Second."))

    def test_r152_an_independent_opening_judges_a_frozen_copy_and_gets_only_the_fixed_block_and_criteria(self):
        self.project_files()
        usage.publish(usage.record_path(self.root, "ctx_old", "opening"),
                      {"dispatch": "ctx_old", "kind": "independent", "report": "school/out/old_report.md"})
        code, result, issued, _ = self.brief_call(kind="independent", target=["school/out", "school/materials"],
                                                  report="school/review/r.md")
        self.assertEqual(code, 0)
        record = usage.read(usage.record_path(self.root, "ctx_test", "opening"))
        frozen = record["frozen"]
        names = [item["path"] for item in frozen["files"]]
        self.assertIn("school/out/a.md", names)
        self.assertIn("school/out/sub/b.md", names)
        self.assertNotIn("school/out/node_modules/x.js", names)
        self.assertNotIn("school/out/old_report.md", names)  # another checker's report is never given
        self.assertEqual(frozen["sha256"], usage.digest(frozen["files"]))
        folder = Path(frozen["folder"])
        self.assertNotIn(self.root / "school", folder.parents)
        self.assertEqual(usage.state.state_path(self.root).with_suffix(".frozen"), folder.parent.parent)
        for item in frozen["files"]:
            data = (folder / item["path"]).read_bytes()
            self.assertEqual((len(data), hashlib.sha256(data).hexdigest()), (item["size"], item["sha256"]))
        self.assertEqual((record["kind"], record["report"], record["built_by"], record["same_vendor"]),
                         ("independent", "school/review/r.md", None, False))
        block, _, criteria = issued.partition(chr(10) + "Criteria: check the numbers.")
        self.assertEqual(criteria, "")
        for text in (launcher.INDEPENDENT_HEAD, frozen["folder"], frozen["sha256"], "school/review/r.md",
                     "nothing else", "No report of another checker", "no conversation of the builders"):
            self.assertIn(text, block)
        self.assertNotIn(launcher.SHARED_HEAD, issued)
        self.assertNotIn("상황묘사", issued)
        (self.root.parent / (self.root.name + "-outside")).mkdir()
        self.addCleanup((self.root.parent / (self.root.name + "-outside")).rmdir)
        refused = {
            "a target outside the workspace": (dict(kind="independent", target=["../" + self.root.name + "-outside"],
                                                    report="school/r.md"), "작업공간 밖"),
            "no target": (dict(kind="independent", target=None, report="school/r.md"), "필요합니다"),
            "no report": (dict(kind="independent", target=["school/out"], report=None), "필요합니다"),
            "a report folder": (dict(kind="independent", target=["school/out"], report="school/out"), "파일 하나"),
            "a missing target": (dict(kind="independent", target=["school/absent"], report="school/r.md"), "없습니다"),
            "a target with the shared kind": (dict(kind="shared", target=["school/out"]), "함께만"),
            "a builder with the shared kind": (dict(built_by="claude"), "함께만"),
            "the check code with the shared kind": (dict(exclude_agent="claude", exclude_code="independent-check"),
                                                    "independent-check"),
            "a builder beside an exclusion": (dict(kind="independent", target=["school/out"], report="school/r.md",
                                                   built_by="claude", exclude_agent="codex", exclude_code="long-start"),
                                              "함께 쓸 수 없습니다"),
            "a builder beside an agent": (dict(kind="independent", target=["school/out"], report="school/r.md",
                                               built_by="claude", agent="codex"), "--agent 없이"),
        }
        for name, (fields, text) in refused.items():
            with self.subTest(refused=name):
                with self.assertRaisesRegex(ValueError, text):
                    self.brief_call(**fields)
        args = copy.deepcopy(self.args)
        args.kind, args.target, args.report = "independent", ["school/out"], "school/r.md"
        with self.assertRaisesRegex(ValueError, "새 지시문 파일"):
            self.call(args)

    def test_r152_built_by_opens_the_other_program_or_records_the_same_one(self):
        self.project_files()
        fields = dict(kind="independent", target=["school/out"], report="school/review/r.md")
        code, result, _, _ = self.brief_call(built_by="claude", **fields)
        self.assertEqual((code, result["launch"]["agent"]), (0, "codex"))
        record = usage.read(usage.record_path(self.root, "ctx_test", "opening"))
        self.assertEqual((record["built_by"], record["same_vendor"], record["other_unavailable"]),
                         ("claude", False, False))
        decision = usage.read(usage.record_path(self.root, result["attempt"], "decision"))
        self.assertEqual(decision["exclusion"], {"agent": "claude", "code": "independent-check",
                                                 "description": usage.exclusion_codes()["independent-check"]})
        usage.record_path(self.root, "ctx_test", "opening").unlink()
        raw = listing()
        raw["result"]["rateLimits"]["codex"]["status"] = "error"
        code, result, _, _ = self.brief_call(built_by="claude", readings=[project(raw), project(raw)], **fields)
        self.assertEqual((code, result["launch"]["agent"]), (0, "claude"))
        record = usage.read(usage.record_path(self.root, "ctx_test", "opening"))
        self.assertEqual((record["built_by"], record["same_vendor"], record["other_unavailable"]),
                         ("claude", True, True))
        decision = usage.read(usage.record_path(self.root, result["attempt"], "decision"))
        self.assertIsNone(decision["exclusion"])

    def test_r152_a_worker_of_an_independent_check_inherits_the_frozen_copy_and_the_report(self):
        self.project_files()
        frozen = {"folder": "frozen", "files": [], "sha256": "c" * 64}
        inherited = {"kind": "independent", "report": "school/review/r.md", "frozen": frozen, "root": "situation"}
        opener = {"role": "worker", "terminal": "term_main", "dispatch": "ctx_parent"}
        code, _, issued, _ = self.brief_call(inherited=inherited, opener=opener)
        self.assertEqual(code, 0)
        record = usage.read(usage.record_path(self.root, "ctx_test", "opening"))
        self.assertEqual((record["kind"], record["report"], record["frozen"], record["opener"]),
                         ("independent", "school/review/r.md", frozen, opener))
        self.assertIn("c" * 64, issued)
        self.assertNotIn(launcher.SHARED_HEAD, issued)
        for fields in (dict(kind="shared"), dict(report="school/other.md"), dict(target=["school/out"])):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "물려받습니다"):
                self.brief_call(inherited=inherited, opener=opener, **fields)

    def test_r152_sub_worker_rules_and_plan(self):
        self.project_files()
        folder = self.root / "school"
        opener = {"role": "worker", "terminal": "term_w", "dispatch": "ctx_w", "task": "task_w", "package": "W01",
                  "lecture": "school"}
        args = copy.deepcopy(self.args)
        args.parent, args.keep_open = None, False
        launcher.sub_worker_rules(args, self.root, opener, folder)
        self.assertEqual(args.parent, "task_w")
        for change, text in ((dict(parent="task_other"), "--parent"), (dict(evidence_package="W02"), "묶음"),
                             (dict(exclude_agent="codex"), "--exclude"), (dict(keep_open=True), "--keep-open"),
                             (dict(evidence_role="execution"), "--evidence-role")):
            refused = copy.deepcopy(args)
            for key, value in change.items():
                setattr(refused, key, value)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, text):
                launcher.sub_worker_rules(refused, self.root, opener, folder)
        ledger = workpacks.load(folder)
        work = workpacks.pack_map(ledger)["W01"]
        self.assertIsNone(launcher.sub_worker_plan(ledger, work, opener, {"root": "situation"}))
        role_plan = dict(PLAN, work_level="Role")
        work["launch_plans"] = {"situation": role_plan}
        self.assertEqual(launcher.sub_worker_plan(ledger, work, opener, {"root": "situation"}), role_plan)
        self.assertIsNone(launcher.sub_worker_plan(ledger, work, opener, {"root": "main"}))
        self.assertEqual(launcher.sub_worker_plan(ledger, work, dict(opener, role="situation"), None), role_plan)
        work["launch_plans"]["worker"] = PLAN
        self.assertEqual(launcher.sub_worker_plan(ledger, work, opener, {"root": "situation"}), PLAN)

    def test_issued_identity_must_use_the_selected_provider_and_one_dispatch(self):
        result = self.call()[1]
        attempt = result["attempt"]
        decision = usage.read(usage.record_path(self.root, attempt, "decision"))
        scope = decision["scope"]
        binding = {key: scope[key] for key in ("run", "creator", "workspace_sha256", "issued_sha256", "brief_sha256")}
        binding.update(dispatch="ctx_one", task="task_a", terminal="term_one", process_sha256="a" * 64,
                       provider="claude", model=PLAN["providers"]["claude"]["model"], effort="low")
        correct = usage.bind(self.root, decision, binding, AT)
        self.assertEqual(usage.issued_proof(self.root, "ctx_one", required=True), correct)
        with self.assertRaises(FileExistsError):
            usage.bind(self.root, decision, {**binding, "dispatch": "ctx_two"}, AT)
        with self.assertRaisesRegex(ValueError, "is missing"):
            usage.issued_proof(self.root, "ctx_two", required=True)
        other = dict(binding, provider="codex", model=PLAN["providers"]["codex"]["model"], effort="high")
        with self.assertRaisesRegex(ValueError, "actual fresh launch"):
            usage.verify_proof({**correct, "identity": other}, other)
        with self.assertRaisesRegex(ValueError, "actual fresh launch"):
            usage.verify_proof({**correct, "dispatched_at_ms": AT + 75_001}, binding)
        bad = dict(decision, version=99)
        with self.assertRaisesRegex(ValueError, "version"):
            usage.validate_decision(bad)

    def bound_identity(self):
        result = self.call()[1]
        decision = usage.read(usage.record_path(self.root, result["attempt"], "decision"))
        scope = decision["scope"]
        binding = {key: scope[key] for key in ("run", "creator", "workspace_sha256", "issued_sha256", "brief_sha256")}
        binding.update(dispatch="ctx_one", task="task_a", terminal="term_one", process_sha256="a" * 64,
                       provider="claude", model=PLAN["providers"]["claude"]["model"], effort="low")
        return decision, binding

    def test_k2_an_interruption_between_the_two_publications_still_leaves_one_proof(self):
        decision, binding = self.bound_identity()
        original, calls = usage.publish, []

        def interrupted(path, value):
            calls.append(path.name)
            if len(calls) == 2:
                raise OSError("interrupted between the two publications")
            return original(path, value)

        with patch.object(usage, "publish", side_effect=interrupted):
            with self.assertRaises(OSError):
                usage.bind(self.root, decision, binding, AT)
        self.assertFalse(usage.record_path(self.root, "ctx_one", "issued").exists())
        # The attempt record is the authoritative one; the dispatch index is rebuilt from it.
        proof = usage.issued_proof(self.root, "ctx_one", required=True)
        self.assertEqual(proof["identity"], binding)
        # A second publication with the same evidence completes the index instead of refusing.
        self.assertEqual(usage.bind(self.root, decision, binding, AT), proof)
        self.assertEqual(usage.read(usage.record_path(self.root, "ctx_one", "issued")), proof)
        with self.assertRaises(FileExistsError):
            usage.bind(self.root, decision, {**binding, "dispatch": "ctx_two"}, AT)

    def test_k2_two_attempts_claiming_one_dispatch_are_never_guessed(self):
        decision, binding = self.bound_identity()
        proof = usage.bind(self.root, decision, binding, AT)
        usage.record_path(self.root, "ctx_one", "issued").unlink()
        other = dict(decision, attempt="b" * 32)
        usage.publish(usage.record_path(self.root, other["attempt"], "decision"), other)
        twin = dict(proof, decision=other, decision_sha256=usage.digest(other))
        usage.publish(usage.record_path(self.root, other["attempt"], "issued"), twin)
        with self.assertRaisesRegex(ValueError, "differ|여러"):
            usage.issued_proof(self.root, "ctx_one", required=True)

    def test_standalone_reconcile_reads_issued_claude_options_without_reading_usage_again(self):
        outcome = self.call()[1]
        attempt = outcome["attempt"]
        value = usage.read(usage.record_path(self.root, attempt, "decision"))
        scope = value["scope"]
        binding = {key: scope[key] for key in ("run", "creator", "workspace_sha256", "issued_sha256", "brief_sha256")}
        binding.update(dispatch="ctx_one", task="task_a", terminal="term_one", process_sha256="a" * 64,
                       provider="claude", model=PLAN["providers"]["claude"]["model"], effort="low")
        evidence = usage.bind(self.root, value, binding, AT)
        lecture = self.root / "school"
        ledger = workpacks.new_ledger(lecture)
        ledger["packages"] = [{"id": "W01", "launch_plans": {"worker": PLAN}}]
        workpacks.save(lecture, ledger)
        worker = {"dispatch": {"id": "ctx_one", "taskId": "task_a", "assigneeHandle": "term_one"}}
        issued = {"preamble": "Native" + chr(10) + "=== TASK ===" + chr(10) + self.spec}
        args = ["launcher", "--agent", "claude", "--run", "run_a", "--worktree", "id:" + TREE,
                "--reconcile", "ctx_one"]
        with patch.object(sys, "argv", args), patch.object(Path, "cwd", return_value=self.root), \
                patch.object(launcher, "orca_query", side_effect=[worker, issued]), \
                patch.object(usage, "lookup", side_effect=AssertionError("reconcile reread usage")), \
                patch.object(launcher, "require_standard") as lock, contextlib.redirect_stdout(io.StringIO()), \
                patch.object(launcher, "recover_staged_start", return_value={"status": "accepted"}) as recover:
            self.assertEqual(launcher.main(), 0)
        lock.assert_called_once_with("claude", self.root)
        self.assertEqual(recover.call_args.kwargs["selection"], outcome["launch"])
        self.assertEqual(recover.call_args.kwargs["package"], "W01")
        self.assertEqual(evidence, usage.issued_proof(self.root, "ctx_one", required=True))


ORIGINAL_FIRST = usage.Readings.first


if __name__ == "__main__":
    unittest.main()
