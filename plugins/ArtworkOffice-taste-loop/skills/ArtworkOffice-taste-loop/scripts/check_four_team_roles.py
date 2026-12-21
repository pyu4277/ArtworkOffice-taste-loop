"""Verify retained four-team role lifecycle using only fake Orca and temporary state."""

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.dont_write_bytecode = True
import archive_worker
import four_team_roles as roles
import four_team_state as state
import standard_evidence as standard
import workpacks
import launch_usage as usage


class RoleLifecycle(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.project = self.root / "project"
        (self.project / ".git").mkdir(parents=True)
        self.lecture = self.project / "work"
        self.plan = {"work_level": "fixture", "providers": {
            "claude": {"model": "claude-fixture", "effort": "low"},
            "codex": {"model": "gpt-test", "effort": "medium"}}}
        ledger = workpacks.new_ledger(self.lecture)
        ledger["packages"] = [{"id": "W01", "owner": "work", "state": "open", "title": "Fixture",
                               "launch_plans": {role: self.plan for role in roles.ROLES},
                               "prompt": {"ready": True}, "handed": {"dispatch": "ctx_execution"},
                               "output_paths": ["work/results/", "work/result.md"]}]
        workpacks.save(self.lecture, ledger)
        (self.project / "AGENTS.md").write_bytes(b"Shared rules")
        (self.lecture / "materials" / "인터뷰").mkdir()
        self.lecture.joinpath(*workpacks.HEARD_REL).write_bytes(b"Interview record")
        self.spec = self.project / "input.txt"
        self.spec.write_bytes((archive_worker.INSTRUCTION + "ArtworkOffice four-team / situation"
                               + chr(10) + "Role scope: Fixture").encode("utf-8"))
        self.vault = self.root / "wiki"
        self.vault.mkdir()
        self.worktree = "tree::" + self.project.as_posix()
        self.env = {**os.environ, state.TEST_STATE_DIR: str(self.root), "ORCA_TERMINAL_HANDLE": "term_main",
                    "ORCA_WORKTREE_ID": self.worktree}
        self.env.pop("ORCA_AGENT_LAUNCH_TOKEN", None)
        env = patch.dict(os.environ, self.env, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.path = roles.registry_path(self.project)
        self.switch = state.state_path(self.project)
        self.run_id = "run_test"
        self.main = self.native_terminal("term_main", agent="claude")
        self.terminals = {self.main["handle"]: self.main}
        self.workers = {}
        self.releases = []
        self.calls = []
        self.serial = 0
        self.launcher = Mock(side_effect=self.launch)
        self.archive_root = lambda: self.vault
        verifier = patch.object(standard, "validate_archive", side_effect=self.standard_archive)
        verifier.start()
        self.addCleanup(verifier.stop)

    @staticmethod
    def standard_archive(root, receipt, expected, **kwargs):
        start = standard.read_json(standard.start_path(expected["dispatch"]).read_bytes(), "fixture start")
        return standard.verify_start(start, expected, **kwargs), {}

    def native_terminal(self, terminal, *, agent="codex"):
        return {"handle": terminal, "worktreePath": str(self.project), "worktreeId": self.worktree,
                "executionHostId": "local", "agentIdentity": agent, "incarnationId": "inc-" + terminal,
                "connected": True, "writable": True, "orphaned": False}

    def launch(self, project, options, tree, brief):
        self.assertEqual((project, tree), (self.project, self.worktree))
        self.assertTrue(brief.startswith(archive_worker.INSTRUCTION))
        self.serial += 1
        sid = f"{options.role}-{self.serial}"
        terminal, dispatch, task = "term_" + sid, "ctx_" + sid, "task_" + sid
        ledger = workpacks.load(self.lecture)
        plan = workpacks.package_launch_plan(ledger, ledger["packages"][0], options.role)
        agent = options.agent or "codex"
        selected = standard.select_launch(agent, options.model, options.effort, plan=plan)
        term = self.native_terminal(terminal, agent=agent)
        process = tree + "@@local:" + term["incarnationId"]
        d = {"id": dispatch, "taskId": task, "runId": self.run_id, "assigneeHandle": terminal,
             "hostScope": {"kind": "local", "hostId": "local"}, "processIncarnation": process,
             "status": "dispatched", "followUpOf": None, "creatorDispatchId": None,
             "dispatchedAt": "2026-11-28 15:18:35"}
        launch = {key: selected[key] for key in ("agent", "model", "effort")}
        worker = {"dispatchId": dispatch, "agentTerminalHandle": terminal, "worktreeId": tree,
                  "stage": "input_accepted", "state": "ready", "effects": [{"kind": "dispatch_input", "state": "accepted"}],
                  "startOptions": {"launch": {"requested": launch.copy(), "effective": launch.copy()}}}
        resource = {"terminalHandle": terminal, "originDispatchId": dispatch, "ownerDispatchId": dispatch,
                    "worktreeId": tree, "endpointIncarnation": process, "ownershipState": "owned",
                    "releaseState": "retained", "retainedReason": "user_requested"}
        obs = {"exactWorker": True, "status": "live", "agentWait": None}
        self.terminals[terminal] = term
        self.workers[dispatch] = {"dispatch": d, "worker": worker, "terminal": term, "terminalResource": resource,
                                  "observation": obs, "preamble": chr(10) + "=== TASK ===" + chr(10) + brief}
        _, _, digests = standard.brief_binding(brief, archive_worker.INSTRUCTION)
        binding = standard.identity(d, worker, "term_main", agent, digests)
        time_ms = int(standard.orca_stamp(d["dispatchedAt"]).timestamp() * 1000)
        readings = usage.Readings(usage.policy(), plan)
        readings.calls = 1
        readings.queried_at = readings.returned_at = time_ms - 100
        readings.data = {name: {"read_at_ms": time_ms - 100, "failure": None, "windows": [
            {"name": "weekly", "used": 30 if name == agent else 50, "minutes": 10080, "reset_at_ms": None}]}
            for name in usage.AGENTS}
        scope = dict(creator="term_main", package=options.package, role=options.role, lecture=options.lecture,
                     task=None, retry_of=None, **{key: binding[key] for key in
                     ("run", "workspace_sha256", "issued_sha256", "brief_sha256")})
        decision = readings.decision(options.attempt_id, scope, None, time_ms - 100)
        usage.publish(usage.record_path(project, options.attempt_id, "decision"), decision)
        proof = usage.bind(project, decision, binding, time_ms)
        if agent == "codex":
            archive_worker.atomic(standard.start_path(dispatch), standard.encoded(dict(
                binding, version=2, usage=proof, launch=selected, role=options.role, package=options.package,
                observed_at=standard.orca_stamp(d["dispatchedAt"]).isoformat(), method=standard.METHOD,
                verdict="standard", accepted_by=standard.ACCEPTANCE[0])))
        return {"ok": True, "status": "accepted", "dispatch": dispatch, "terminal": terminal,
                "incarnation": process, "launch": selected, "attempt": options.attempt_id,
                "decision_sha256": proof["decision_sha256"]}, 0

    def query(self, *args):
        self.calls.append(args)
        first, second, _, value, *_ = args
        if (first, second) == ("terminal", "list"):
            rows = list(self.terminals.values())
            return {"terminals": copy.deepcopy(rows), "truncated": False, "totalCount": len(rows),
                    "hostScope": {"hostIds": ["local"]}}
        if second == "run-show":
            return {"run": {"id": self.run_id, "coordinator_handle": getattr(self, "run_coordinator", "term_main")}}
        if second == "task-list":
            tasks = [{"id": w["dispatch"]["taskId"], "run_id": self.run_id,
                      "spec": w["preamble"].partition("=== TASK ===" + chr(10))[2]}
                     for w in self.workers.values()]
            return {"runId": self.run_id, "tasks": tasks + getattr(self, "extra_tasks", [])}
        if second == "worker-show":
            return copy.deepcopy(self.workers[value])
        if second == "worker-list":
            # As Orca does (2026-11-30): the concise view leaves the terminal empty; only --full names it.
            rows = [{"dispatchId": key, "agentTerminalHandle":
                     item["worker"]["agentTerminalHandle"] if "--full" in args else None}
                    for key, item in self.workers.items() if item["observation"]["status"] != "exited"]
            return {"scope": {"source": "flag", "run": self.run_id}, "workers": rows,
                    "page": {"hasMore": False, "nextCursor": None}}
        if (first, second) == ("terminal", "read"):
            return {"terminal": {"handle": value, "tail": list(getattr(self, "screens", {}).get(value, []))}}
        if second == "worker-stop":
            self.stops = [*getattr(self, "stops", []), value]
            self.exited(value)
            return {"processAction": "closed_agent_terminal"}
        if (first, second) == ("terminal", "send"):
            self.enters = [*getattr(self, "enters", []), value]
            return {"sent": True}
        if second == "worker-release":
            self.releases.append(value)
            self.exited(value, released=True)
            return {"status": "released"}
        if second == "dispatch-show":
            item = next(w for w in self.workers.values() if w["dispatch"]["taskId"] == value)
            row = item["dispatch"]
            return {"dispatch": {"id": row["id"], "assignee_handle": row["assigneeHandle"],
                                 "process_incarnation": row["processIncarnation"], "creator_handle": "term_main",
                                 "task_id": row["taskId"], "run_id": row["runId"]},
                    "preamble": item["preamble"]}
        raise AssertionError(args)

    def exited(self, dispatch, *, released=False):
        item = self.workers[dispatch]
        del self.terminals[item["terminal"]["handle"]]
        item["terminal"].update(connected=False, writable=False, orphaned=True)
        item["terminal"].pop("agentIdentity", None)
        item["observation"]["status"] = "exited"
        if released:
            item["terminalResource"].update(ownershipState="released", releaseState="released")

    def completed(self, dispatch, *, archive=True):
        item = self.workers[dispatch]
        item["dispatch"]["status"] = "completed"
        item["worker"].update(stage="settled", state="succeeded")
        if archive:
            folder = self.vault / "000_Raw" / "ArtworkOffice" / dispatch
            folder.mkdir(parents=True)
            data = b"archived native transcript"
            (folder / "conversation.jsonl").write_bytes(data)
            d = item["dispatch"]
            receipt = {"dispatch": dispatch, "task": d["taskId"], "run": d["runId"], "provider": "codex",
                       "session": "00000000-0000-0000-0000-000000000001", "report": {"outcome": "succeeded"},
                       "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "artifacts": []}
            (folder / "completion.md").write_bytes((chr(10) * 2 + json.dumps(receipt)).encode("utf-8"))
            return folder

    def call(self, action, *args):
        options = roles.command_parser().parse_args([action, *args])
        return roles.execute(options, self.project, self.query, self.launcher, self.archive_root)

    def start(self, *, role="situation", action="start", previous=None):
        args = ["--role", role, "--lecture", "work", "--run", self.run_id, "--package", "W01",
                "--output", "work/results/", "--spec-file", "input.txt", "--model", "gpt-test", "--effort", "medium"]
        if previous:
            args.extend(("--after-dispatch", previous))
        return self.call(action, *args)[0]

    def on(self):
        state._apply_prompt(self.switch, "4team1set 켜")

    def off(self):
        state._apply_prompt(self.switch, "4team1set 꺼")

    def completed_role_with_vault(self):
        self.on()
        dispatch = self.start()["dispatch"]
        self.completed(dispatch)
        usage.publish(usage.record_path(self.project, dispatch, "opening"),
                      {"dispatch": dispatch, "worktree_path": str(self.project), "vault": str(self.vault)})
        return dispatch

    def test_round4_kb3_close_uses_the_assignment_vault(self):
        self.completed_role_with_vault()
        self.off()
        with patch.object(self, "archive_root", side_effect=ValueError("fixture ambiguous wiki")):
            result, code = self.call("close")
        self.assertEqual((code, result["situation"]["status"]), (0, "closed"))

    def test_round4_kb3_recover_uses_the_assignment_vault(self):
        dispatch = self.completed_role_with_vault()
        self.exited(dispatch, released=True)
        with patch.object(self, "archive_root", side_effect=ValueError("fixture ambiguous wiki")):
            self.assertNotEqual(self.start(action="recover", previous=dispatch)["dispatch"], dispatch)

    def test_registration_keeps_completed_tab_and_refuses_another_assignment(self):
        with self.assertRaisesRegex(ValueError, "is off"):
            self.start()
        self.assertEqual(self.calls, [])
        self.on()
        entry = self.start()
        role = roles.read_registry(self.project)["roles"]["situation"]
        self.assertEqual(role["dispatches"], [entry["dispatch"]])
        self.assertEqual(role["process"], entry["process"])
        self.assertEqual(role["package"], "W01")
        self.assertEqual(role["output_paths"], ["work/results/"])
        self.assertEqual(roles.registry_path(self.project).parent, self.root)
        self.assertIn("AGENTS.md", self.launcher.call_args.args[-1])
        self.assertIn("/".join(workpacks.HEARD_REL), self.launcher.call_args.args[-1])
        self.assertIn("# Situation and request analysis", self.launcher.call_args.args[-1])
        self.assertEqual(self.call("status")[0]["roles"]["situation"]["status"], "active")
        self.completed(entry["dispatch"])
        self.assertIn(roles.NEXT_ASSIGNMENT, self.call("status")[0]["roles"]["situation"]["message"])
        with self.assertRaisesRegex(ValueError, "already registered"):
            self.start()
        self.launcher.assert_called_once()
        self.assertIn(entry["terminal"], self.terminals)

    def test_close_and_recovery_need_the_bound_coordinator(self):
        self.on()
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            with self.assertRaisesRegex(ValueError, "main session"):
                self.start()
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_elsewhere"):
            with self.assertRaisesRegex(ValueError, "does not coordinate"):
                self.start()
        with patch.dict(os.environ, ORCA_WORKTREE_ID="unrelated"):
            with self.assertRaisesRegex(ValueError, "foreign workspace"):
                self.start()
        self.launcher.assert_not_called()

    def test_registry_rejects_duplicate_terminal_process_dispatch_and_main(self):
        self.on()
        self.start()
        snapshot = roles.read_registry(self.project)
        original = snapshot["roles"]["situation"]
        for field in ("terminal", "process", "dispatches"):
            with self.subTest(field=field):
                second = {**original, "terminal": "term_other", "process": self.worktree + "@@local:inc-other",
                          "incarnation": "inc-other", "dispatches": ["ctx_other"], "dispatch": "ctx_other"}
                second[field] = original[field]
                if field == "dispatches":
                    second["dispatch"] = original["dispatch"]
                if field == "process":
                    second["incarnation"] = original["incarnation"]
                snapshot["roles"]["meta"] = second
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    roles.validate_registry(snapshot)
        snapshot["roles"]["meta"] = {**original, "terminal": "term_main"}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            roles.validate_registry(snapshot)

    def test_predecessors_use_owned_retained_process_and_allow_completed_situation(self):
        self.on()
        entry = self.start()
        snapshot = roles.read_registry(self.project)
        resource = self.workers[entry["dispatch"]]["terminalResource"]
        row = {"agentTerminalHandle": entry["terminal"], "dispatchId": entry["dispatch"],
               "dispatchStatus": "completed", "workerState": "succeeded", "resource": resource}
        self.assertTrue(roles.predecessors_available(snapshot, "meta", [row]))
        self.assertFalse(roles.predecessors_available(snapshot, "execution", [row]))
        self.assertFalse(roles.predecessors_available(snapshot, "meta", []))
        for field in ("endpointIncarnation", "worktreeId", "originDispatchId", "ownerDispatchId",
                      "ownershipState", "releaseState", "terminalHandle"):
            with self.subTest(field=field), patch.dict(resource, {field: "foreign"}):
                self.assertFalse(roles.predecessors_available(snapshot, "meta", [row]))

    def test_status_never_treats_query_failure_or_process_reuse_as_closed(self):
        self.on()
        entry = self.start()
        self.completed(entry["dispatch"])
        with patch.object(self, "query", side_effect=OSError("offline")):
            self.assertEqual(self.call("status")[0]["roles"]["situation"]["status"], "unknown")
            with self.assertRaisesRegex(OSError, "offline"):
                self.start(action="recover", previous=entry["dispatch"])
        with patch.dict(self.terminals[entry["terminal"]], incarnationId="another"):
            self.assertEqual(self.call("status")[0]["roles"]["situation"]["status"], "unknown")
        with patch.dict(self.workers[entry["dispatch"]]["terminalResource"], ownerDispatchId="ctx_other"):
            self.assertEqual(self.call("status")[0]["roles"]["situation"]["status"], "unknown")
        self.launcher.assert_called_once()
        self.exited(entry["dispatch"], released=True)
        self.assertEqual(self.call("status")[0]["roles"]["situation"]["status"], "closed")

    def test_recovery_replaces_only_confirmed_closed_archived_role(self):
        self.on()
        old = self.start()
        with self.assertRaisesRegex(ValueError, "confirmed closed"):
            self.start(action="recover", previous=old["dispatch"])
        self.completed(old["dispatch"], archive=False)
        self.exited(old["dispatch"], released=True)
        with self.assertRaisesRegex(ValueError, "current registered dispatch"):
            self.start(action="recover", previous="ctx_foreign")
        with self.assertRaises(FileNotFoundError):
            self.start(action="recover", previous=old["dispatch"])
        self.assertEqual(roles.read_registry(self.project)["roles"]["situation"]["dispatch"], old["dispatch"])
        self.launcher.assert_called_once()
        self.completed(old["dispatch"])
        replacement = self.start(action="recover", previous=old["dispatch"])
        self.assertNotEqual(replacement["terminal"], old["terminal"])
        self.assertNotEqual(replacement["dispatch"], old["dispatch"])
        self.assertNotEqual(replacement["process"], old["process"])
        self.assertEqual(roles.read_registry(self.project)["roles"]["situation"]["dispatch"], replacement["dispatch"])
        self.assertIn(self.main["handle"], self.terminals)

    def test_close_checks_archives_and_closes_only_registered_role_after_off(self):
        self.on()
        entry = self.start()
        with self.assertRaisesRegex(ValueError, "still on"):
            self.call("close")
        self.off()
        self.assertEqual(self.call("close")[1], 1)
        self.completed(entry["dispatch"], archive=False)
        self.assertEqual(self.call("close")[1], 1)
        archive_dir = self.completed(entry["dispatch"])
        transcript = archive_dir / "conversation.jsonl"
        original = transcript.read_bytes()
        transcript.write_bytes(b"changed")
        self.assertEqual(self.call("close")[1], 1)
        self.assertEqual(self.releases, [])
        transcript.write_bytes(original)
        unregistered = self.native_terminal("term_other")
        self.terminals["term_other"] = unregistered
        result, code = self.call("close")
        self.assertEqual(code, 0)
        self.assertEqual(result["situation"], {"status": "closed", "terminal": entry["terminal"]})
        self.assertEqual(self.releases, [entry["dispatch"]])
        self.assertEqual(set(self.terminals), {"term_main", "term_other"})
        self.assertIsNone(roles.read_registry(self.project))
        self.assertEqual(self.call("close"), ({}, 0))

    def test_three_roles_share_one_workspace_and_close_independently(self):
        self.on()
        situation = self.start()
        managed = archive_worker.INSTRUCTION + "ArtworkOffice four-team / meta" + chr(10) + "Role scope: Fixture"
        self.spec.write_bytes(managed.encode("utf-8"))
        meta = self.start(role="meta")
        canonical = archive_worker.INSTRUCTION + "ArtworkOffice work / W01" + chr(10) + "v3:digest"
        self.spec.write_bytes(canonical.encode("utf-8"))
        with patch.object(workpacks, "approved_assignment", return_value=(canonical, None, {})):
            execution = self.start(role="execution")
        snapshot = roles.read_registry(self.project)
        self.assertEqual(set(snapshot["roles"]), set(roles.ROLES))
        self.assertEqual(snapshot["worktree"], self.worktree)
        self.assertEqual({r["terminal"] for r in snapshot["roles"].values()},
                         {situation["terminal"], meta["terminal"], execution["terminal"]})
        self.completed(situation["dispatch"])
        self.completed(execution["dispatch"])
        self.off()
        self.assertEqual(self.call("close")[1], 1)
        self.assertEqual(self.releases, [situation["dispatch"], execution["dispatch"]])
        self.assertEqual(set(roles.read_registry(self.project)["roles"]), {"meta"})
        self.completed(meta["dispatch"])
        self.assertEqual(self.call("close")[1], 0)
        self.assertEqual(self.releases[-1], meta["dispatch"])
        self.assertEqual(set(self.terminals), {"term_main"})

    def test_launch_failure_remains_pending_and_prevents_duplicate_start(self):
        self.on()
        self.launcher.side_effect = None
        self.launcher.return_value = ({"ok": False, "dispatch": "ctx_uncertain", "terminal": "term_uncertain"}, 3)
        with self.assertRaisesRegex(ValueError, "not confirmed"):
            self.start()
        snapshot = roles.read_registry(self.project)
        self.assertEqual(snapshot["pending"]["situation"]["dispatch"], "ctx_uncertain")
        self.assertEqual(snapshot["roles"], {})
        with self.assertRaisesRegex(ValueError, "unresolved launch"):
            self.start()
        self.launcher.assert_called_once()
        self.off()
        self.assertEqual(self.call("close")[1], 1)

    def test_round4_kb3_role_start_reports_the_opening_write_failure_and_keeps_the_dispatch(self):
        self.on()

        def pending(*args):
            record, _ = self.launch(*args)
            return {**record, "ok": False, "status": "start_unknown", "error": roles.OPENING_PENDING}, 1

        self.launcher.side_effect = pending
        with self.assertRaisesRegex(ValueError, "열기 기록.*reconcile"):
            self.start()
        self.assertEqual(roles.read_registry(self.project)["pending"]["situation"]["dispatch"], "ctx_situation-1")

    def test_pending_resolution_requires_verified_terminal_or_settled_failure(self):
        self.on()

        def pending(*args):
            record, _ = self.launch(*args)
            return {**record, "ok": False}, 3

        self.launcher.side_effect = pending
        with self.assertRaisesRegex(ValueError, "not confirmed"):
            self.start()
        old = roles.read_registry(self.project)["pending"]["situation"]
        args = ("--role", "situation", "--dispatch", old["dispatch"])
        with self.assertRaisesRegex(ValueError, "still active or its termination is unknown"):
            self.call("resolve-pending", *args)
        with patch.dict(self.workers[old["dispatch"]]["observation"], status="unknown"):
            with self.assertRaisesRegex(ValueError, "still active or its termination is unknown"):
                self.call("resolve-pending", *args)
        self.exited(old["dispatch"], released=True)
        resolved, code = self.call("resolve-pending", *args)
        self.assertEqual((resolved["reason"], code), ("native-terminal-closed", 0))
        self.assertEqual(self.call("status")[0]["resolved"], [resolved])
        self.assertEqual(self.releases, [])
        self.launcher.side_effect = self.launch
        new = self.start()
        self.assertNotEqual(new["dispatch"], old["dispatch"])
        self.assertNotEqual(new["terminal"], old["terminal"])

    def test_pending_reconciliation_rechecks_brief_acceptance_and_standard(self):
        self.on()

        def launch_then_uncertain(*args):
            record, _ = self.launch(*args)
            return {**record, "ok": False}, 3

        self.launcher.side_effect = launch_then_uncertain
        with self.assertRaisesRegex(ValueError, "not confirmed"):
            self.start()
        snapshot = roles.read_registry(self.project)
        pending = snapshot["pending"]["situation"]
        dispatch = pending["dispatch"]
        # An old already-issued attempt still uses its original acceptance path.
        for key in ("launch", "attempt", "usage_sha256"):
            del pending[key]
        roles.write_registry(self.path, snapshot)
        args = ("--role", "situation", "--dispatch", dispatch)
        with self.assertRaisesRegex(ValueError, "pending dispatch"):
            self.call("reconcile", "--role", "situation", "--dispatch", "ctx_other")
        with patch.dict(self.workers[dispatch], preamble=chr(10) + "=== TASK ===" + chr(10) + "changed"):
            with self.assertRaisesRegex(ValueError, "brief does not match"):
                self.call("reconcile", *args)
        with patch("standard_tier.observe_terminal", return_value=("unverified", "no footer")):
            with self.assertRaisesRegex(ValueError, "not verified Standard"):
                self.call("reconcile", *args)
        worker = self.workers[dispatch]["worker"]
        with patch("standard_tier.observe_terminal", return_value=("standard", "verified")):
            with patch.dict(worker, stage="turn_start_unobserved"):
                with self.assertRaisesRegex(ValueError, "no observed accepted"):
                    self.call("reconcile", *args)
            row, code = self.call("reconcile", *args)
        self.assertEqual((code, row["dispatch"]), (0, dispatch))
        self.assertEqual(roles.read_registry(self.project)["pending"], {})

    def test_claude_pending_reconciles_only_after_the_bound_native_response(self):
        self.on()
        ledger = workpacks.load(self.lecture)
        package = workpacks.pack_map(ledger)["W01"]
        package["launch_plans"] = {"situation": {"work_level": "probe", "providers": {
            "claude": {"model": "claude-fixture", "effort": "low"}, "codex": {"model": "gpt-test", "effort": "low"}}}}
        workpacks.save(self.lecture, ledger)

        def pending(*args):
            record, _ = self.launch(*args)
            return ({**record, "ok": False, "status": "start_unknown"}, 1)

        self.launcher.side_effect = pending
        start = ("--role", "situation", "--lecture", "work", "--run", self.run_id, "--package", "W01",
                 "--output", "work/results/", "--spec-file", "input.txt", "--agent", "claude")
        with self.assertRaisesRegex(ValueError, "not confirmed"):
            self.call("start", *start)
        pending_entry = roles.read_registry(self.project)["pending"]["situation"]
        dispatch = pending_entry["dispatch"]
        args = ("--role", "situation", "--dispatch", dispatch)
        with patch("start_standard_worker.claude_runtime", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError, "evidence is pending"):
                self.call("reconcile", *args)
        self.assertFalse(standard.start_path(dispatch).exists())
        with patch("start_standard_worker.claude_runtime", return_value=("11111111-2222-3333-4444-555555555555",
                        {"source_sha256": "a" * 64, "at": "2026-11-28T15:18:38Z"})):
            row, code = self.call("reconcile", *args)
        self.assertEqual(code, 0)
        self.assertEqual(row["dispatch"], dispatch)
        self.assertEqual(row["launch"], pending_entry["launch"])
        self.assertEqual(self.call("status")[0]["roles"]["situation"]["status"], "active")
        self.assertEqual(roles.read_registry(self.project)["pending"], {})

    def test_role_wrapper_calls_the_standard_launcher_with_keep_open(self):
        received, spawned = [], []
        test = self

        class Spawn:
            def __init__(self, command, **kwargs):
                test.assertEqual(kwargs["cwd"], test.project)
                received.extend(command)
                test.assertEqual(Path(command[-1]).read_text(encoding="utf-8"), "exact brief")
                self.pid, self.returncode = 4242, 0

            def communicate(self, timeout=None):
                test.assertEqual(timeout, roles.LAUNCH_TIMEOUT)
                return '{"ok": true}', ""

        options = roles.command_parser().parse_args([
            "start", "--role", "situation", "--lecture", "work", "--run", self.run_id,
            "--package", "W01", "--output", "work/results/", "--spec-file", "input.txt",
            "--model", "gpt-test", "--effort", "medium"])
        options.record_launcher = spawned.append
        with patch.object(roles.subprocess, "Popen", Spawn):
            self.assertEqual(roles.launch_role(self.project, options, self.worktree, "exact brief"), ({"ok": True}, 0))
        self.assertEqual(spawned, [4242])
        self.assertEqual(Path(received[4]).name, "start_standard_worker.py")
        self.assertIn("--keep-open", received)
        self.assertIn("id:" + self.worktree, received)
        self.assertIn("gpt-test", received)
        self.assertIn("medium", received)
        self.assertEqual(received[received.index("--brief-base") + 1], str(self.project))

    def test_exited_claude_terminal_uses_native_requested_and_effective_identity(self):
        terminal = self.native_terminal("term_fixture", agent="claude")
        launch = {"agent": "claude", "model": "claude-fixture", "effort": "low"}
        worker = {"startOptions": {"launch": {"requested": launch.copy(), "effective": launch.copy()}}}
        terminal.pop("agentIdentity")
        exited = {"status": "exited"}
        self.assertIsNone(standard.terminal_provider(terminal, worker, {"status": "live"}))
        self.assertEqual(standard.terminal_provider(terminal, worker, exited), "claude")
        with patch.dict(worker["startOptions"]["launch"]["requested"], agent="codex"):
            with self.assertRaisesRegex(ValueError, "matching provider launch records"):
                standard.terminal_provider(terminal, worker, exited)
        with patch.dict(terminal, agentIdentity="codex"):
            with self.assertRaisesRegex(ValueError, "matching provider launch records"):
                standard.terminal_provider(terminal, worker, exited)

    def test_workpack_readiness_uses_existing_situation_and_handoff_checks(self):
        self.on()
        entry = self.start()
        snapshot = roles.read_registry(self.project)
        assignment = snapshot["roles"]["situation"]
        self.assertTrue(roles.ready_to_write(self.project, snapshot, "situation", assignment))
        self.assertFalse(roles.ready_to_write(self.project, snapshot, "meta", assignment))
        snapshot["roles"]["meta"] = assignment
        assignment = {key: value for key, value in assignment.items() if key != "launch"}
        snapshot["roles"]["meta"] = assignment
        with patch.object(workpacks, "situation_problems", return_value=["missing"]) as check:
            self.assertFalse(roles.ready_to_write(self.project, snapshot, "meta", assignment))
            check.assert_called_once()
        with patch.object(workpacks, "situation_problems", return_value=[]):
            self.assertTrue(roles.ready_to_write(self.project, snapshot, "meta", assignment))
            snapshot["roles"]["execution"] = assignment
            self.assertFalse(roles.ready_to_write(self.project, snapshot, "execution", assignment))
            assignment["dispatch"] = "ctx_execution"
            with patch.object(workpacks, "approval_errors", return_value=[]), patch.object(
                    workpacks, "delivery_errors", return_value=["missing receipt"]):
                self.assertFalse(roles.ready_to_write(self.project, snapshot, "execution", assignment))
            with patch.object(workpacks, "approval_errors", return_value=[]), patch.object(
                    workpacks, "delivery_errors", return_value=[]):
                self.assertTrue(roles.ready_to_write(self.project, snapshot, "execution", assignment))
        self.assertNotEqual(entry["dispatch"], assignment["dispatch"])

    # K-B5: a package made ready for one way of opening is never opened the other way.
    def test_kb5_a_package_ready_as_a_worker_is_not_started_as_the_execution_role(self):
        import start_standard_worker as launcher
        self.on()
        canonical = archive_worker.INSTRUCTION + "ArtworkOffice work / W01" + chr(10) + "v3:digest"
        self.spec.write_bytes(canonical.encode("utf-8"))
        ledger = workpacks.load(self.lecture)
        workpacks.pack_map(ledger)["W01"]["prompt"]["opened_as"] = "worker"
        workpacks.save(self.lecture, ledger)
        with patch.object(workpacks, "approved_assignment", return_value=(canonical, None, {})):
            with self.assertRaisesRegex(ValueError, "다시 준비"):
                self.start(role="execution")
        self.launcher.assert_not_called()
        self.assertNotIn("execution", (roles.read_registry(self.project) or {"pending": {}})["pending"])
        # The launcher compares the recorded way with the way it is about to open, too.
        work = workpacks.pack_map(workpacks.load(self.lecture))["W01"]
        argv = ["launcher", "--run", self.run_id, "--worktree", "id:" + self.worktree, "--spec-file", "input.txt",
                "--lecture", "work", "--evidence-package", "W01", "--evidence-role", "execution"]
        with (patch.object(sys, "argv", argv), patch.object(launcher.Path, "cwd", return_value=self.project),
              patch.object(launcher, "launch_approval", return_value=(self.lecture, ledger, work)),
              patch.object(launcher, "start_new", side_effect=AssertionError("opened"))):
            with self.assertRaisesRegex(ValueError, "다시 준비"):
                launcher.main()
        for recorded, way in (("execution", "worker"), ("worker", "execution")):
            work["prompt"]["opened_as"] = recorded
            self.assertTrue(workpacks.opening_way_problems(work, way))
        work["prompt"]["opened_as"] = "execution"
        self.assertEqual(workpacks.opening_way_problems(work, "execution"), [])
        work["prompt"].pop("opened_as")
        self.assertEqual(workpacks.opening_way_problems(work, "execution"), [])
        workpacks.pack_map(ledger)["W01"]["prompt"]["opened_as"] = "execution"
        workpacks.save(self.lecture, ledger)
        with patch.object(workpacks, "approved_assignment", return_value=(canonical, None, {})):
            self.start(role="execution")

    def test_execution_spec_keeps_exact_workpack_approval(self):
        self.on()
        canonical = archive_worker.INSTRUCTION + "ArtworkOffice work / W01" + chr(10) + "v3:digest"
        self.spec.write_bytes(canonical.encode("utf-8"))
        with patch.object(workpacks, "approved_assignment", return_value=(canonical, None, {})):
            self.start(role="execution")
            self.assertEqual(self.launcher.call_args.args[-1], canonical)
            self.spec.write_bytes((canonical + chr(10) + "changed text").encode("utf-8"))
            opts = roles.command_parser().parse_args(["start", "--role", "execution", "--lecture", "work",
                                                      "--run", self.run_id, "--package", "W01", "--output",
                                                      "work/result.md", "--spec-file", "input.txt", "--model",
                                                      "gpt-test", "--effort", "medium"])
            with self.assertRaisesRegex(ValueError, "exact approved"):
                roles.build_brief(self.project, opts)

    def test_role_command_route_and_raw_retained_tab_guards(self):
        self.on()
        entry = self.start()
        snapshot = roles.read_registry(self.project)
        op = ("four_team_roles.py", "close", [])
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project, op))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "execution", entry, self.project, op))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "main", None, self.lecture, op))
        commands = {
            "worker-start": ["--terminal", entry["terminal"]],
            "worker-release": ["--dispatch=" + entry["dispatch"]],
            "close": ["--terminal", entry["terminal"]],
        }
        for action, args in commands.items():
            self.assertTrue(roles.registered_tab_operation(snapshot, ("orca", action, args)))
        self.assertIsNone(roles.registered_tab_operation(snapshot, ("orca", "close", ["--terminal", "term_other"])))
        self.assertIsNone(roles.registered_tab_operation(snapshot, ("orca", "close",
                                                                  ["--worktree", "id:other", "--all"])))
        params = ["--run", self.run_id, "--worktree", "id:" + self.worktree,
                  "--lecture", "work", "--evidence-package", "W01"]
        temp = ("start_standard_worker.py", params[0], params[1:])
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project, temp))
        kept = ("start_standard_worker.py", params[0], [*params[1:], "--keep-open"])
        self.assertFalse(roles.allow_operation(self.project, snapshot, "main", None, self.project, kept))

    def test_retained_followup_replays_exact_archive_refusal(self):
        self.on()
        first = self.start()
        info = copy.deepcopy(self.workers[first["dispatch"]])
        info["dispatch"].update(id="ctx_next", followUpOf=first["dispatch"])
        info["worker"]["startOptions"] = {"terminal": first["terminal"]}
        info["worker"]["effects"] = [{"kind": "terminal", "role": "agent", "action": "reused", "id": first["terminal"]}]
        info["terminalResource"]["releaseState"] = "not_requested"
        with self.assertRaisesRegex(ValueError, "current exclusive, unretained reuse"):
            archive_worker.followup_chain(info, {"follow_up_of_dispatch_id": first["dispatch"]}, self.query, self.env)


    # W03-i: the next assignment of a finished, kept-open role tab in the same live session.
    def finished_role(self):
        self.on()
        first = self.start()
        self.completed(first["dispatch"])
        self.sent = []
        return first

    def followup_query(self, receipt=None, *, delivery="follow_up", terminal=None):
        def query(*args):
            if args[:2] != ("orchestration", "send"):
                return self.query(*args)
            self.sent.append(args)
            origin = args[3].partition(":")[2]
            item = copy.deepcopy(self.workers[origin])
            new = "ctx_next" + str(len(self.sent))
            handle = item["terminal"]["handle"]
            item["dispatch"].update(id=new, taskId="task_next" + str(len(self.sent)), followUpOf=origin,
                                    status="dispatched")
            item["worker"].update(dispatchId=new, stage="input_accepted", state="ready", startOptions={
                "terminal": handle, "launch": {"requested": {"agent": None, "model": None, "effort": None},
                                               "effective": {"agent": "codex", "model": None, "effort": None}}})
            item["terminalResource"]["ownerDispatchId"] = new
            item["preamble"] = chr(10) + "=== TASK ===" + chr(10) + "You have new orchestration messages."
            self.workers[new] = item
            return receipt or {"delivery": delivery, "followUpOf": origin, "dispatchId": new,
                               "taskId": item["dispatch"]["taskId"], "runId": self.run_id, "state": "ready",
                               "terminal": terminal or handle}
        return query

    def next(self, query, *, role="situation", spec="input.txt"):
        options = roles.command_parser().parse_args(["next", "--role", role, "--lecture", "work", "--run", self.run_id,
                                                     "--package", "W01", "--output", "work/results/",
                                                     "--spec-file", spec])
        with patch.dict(os.environ, {"ARTWORKOFFICE_WIKI_ROOT": str(self.vault)}):
            return roles.execute(options, self.project, query, self.launcher, self.archive_root)[0]

    def archive_continued(self, dispatch, origin):
        folder = self.completed(dispatch)
        intent = folder / "completion.md"
        receipt = json.loads(intent.read_text("utf-8").split(chr(10), 2)[2])
        receipt.update(originDispatch=origin)
        intent.write_bytes((chr(10) * 2 + json.dumps(receipt)).encode("utf-8"))

    def test_w03i_next_continues_the_live_role_tab_and_keeps_the_previous_dispatch(self):
        first = self.finished_role()
        entry = self.next(self.followup_query())
        self.assertEqual(len(self.sent), 1)
        sent = self.sent[0]
        self.assertEqual(sent[2:4], ("--to", "dispatch:" + first["dispatch"]))
        self.assertTrue(sent[sent.index("--body") + 1].startswith(archive_worker.INSTRUCTION))
        saved = roles.read_registry(self.project)["roles"]["situation"]
        self.assertEqual((saved["dispatch"], saved["terminal"], saved["process"]),
                         ("ctx_next1", first["terminal"], first["process"]))
        self.assertEqual(saved["previous"], [{"dispatch": first["dispatch"], "task": first["task"]}])
        self.assertEqual(saved["dispatches"], [first["dispatch"], "ctx_next1"])
        self.assertEqual(entry["dispatch"], "ctx_next1")
        opening = roles.opening_record(self.project, "ctx_next1")
        self.assertEqual((opening["opener"]["role"], opening["role"], opening["package"], opening["vault"]),
                         ("main", "situation", "W01", str(self.vault)))
        query = self.followup_query()
        row = roles.status(self.project, roles.read_registry(self.project), True, query)["roles"]["situation"]
        self.assertEqual((row["status"], row["dispatch"]), ("active", "ctx_next1"))
        self.assertEqual(row["previous"][0]["dispatch"], first["dispatch"])
        self.launcher.assert_called_once()
        snapshot = roles.read_registry(self.project)
        with patch.dict(self.workers["ctx_next1"]["dispatch"], {"followUpOf": "ctx_other"}), self.assertRaises(ValueError):
            roles.native_worker(self.project, snapshot, saved, query)
        # A continued archive of another origin is refused; its own archive lets the role take a third assignment.
        self.archive_continued("ctx_next1", "ctx_other")
        with self.assertRaisesRegex(ValueError, "another origin"):
            self.next(self.followup_query())
        intent = self.vault / "000_Raw" / "ArtworkOffice" / "ctx_next1" / "completion.md"
        receipt = json.loads(intent.read_text("utf-8").split(chr(10), 2)[2])
        intent.write_bytes((chr(10) * 2 + json.dumps({**receipt, "originDispatch": first["dispatch"]})).encode("utf-8"))
        self.sent = ["placeholder"]
        third = self.next(self.followup_query())
        self.assertEqual(third["dispatches"], [first["dispatch"], "ctx_next1", "ctx_next2"])
        self.assertEqual([item["dispatch"] for item in third["previous"]], [first["dispatch"], "ctx_next1"])

    def codex_followup_query(self, *, lost=False, staged=True, preamble_brief=True):
        """A Codex follow-up as measured on 2026-11-30: Orca pastes the full new preamble (with the brief) into the
        composer and leaves the turn unstarted; the send receipt may be lost to the 8-second query limit."""
        inner = self.followup_query()

        def query(*args):
            if args[:2] != ("orchestration", "send"):
                return inner(*args)
            receipt = inner(*args)
            new = receipt["dispatchId"]
            item = self.workers[new]
            brief = args[args.index("--body") + 1]
            item["preamble"] = chr(10) + "=== TASK ===" + chr(10) + (brief if preamble_brief else "Another brief")
            if staged:
                item["worker"].update(stage="turn_start_unobserved", state="start_unknown", effects=[])
                tail = item["preamble"].rstrip().splitlines()[-1]
                self.screens = {item["terminal"]["handle"]: ["› " + tail[: len(tail) // 2], tail[len(tail) // 2:]]}
            if lost:
                raise ValueError("orchestration send: inspection failed (TimeoutExpired)")
            return receipt
        return query

    def test_r20_lost_send_receipt_registers_the_follow_up_orca_created(self):
        # 2026-11-30: the send outlived the 8-second limit; Orca had made the follow-up but nothing was registered.
        first = self.finished_role()
        entry = self.next(self.codex_followup_query(lost=True))
        self.assertEqual((entry["dispatch"], entry["dispatches"]), ("ctx_next1", [first["dispatch"], "ctx_next1"]))
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(roles.read_registry(self.project)["roles"]["situation"]["dispatch"], "ctx_next1")

    def test_r20_next_adopts_an_existing_follow_up_instead_of_sending_again(self):
        first = self.finished_role()
        with self.assertRaises(ValueError):
            with patch.object(roles, "unregistered_followups", return_value=[]):
                self.next(self.codex_followup_query(lost=True))
        self.assertEqual(roles.read_registry(self.project)["roles"]["situation"]["dispatch"], first["dispatch"])
        entry = self.next(self.codex_followup_query())
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(entry["dispatch"], "ctx_next1")

    def test_r20_an_existing_follow_up_of_another_brief_is_refused(self):
        first = self.finished_role()
        with self.assertRaises(ValueError):
            with patch.object(roles, "unregistered_followups", return_value=[]):
                self.next(self.codex_followup_query(lost=True, preamble_brief=False))
        with self.assertRaisesRegex(ValueError, "brief"):
            self.next(self.codex_followup_query())
        self.assertEqual(roles.read_registry(self.project)["roles"]["situation"]["dispatch"], first["dispatch"])

    def test_r20_codex_follow_up_gets_one_enter_only(self):
        first = self.finished_role()
        self.next(self.codex_followup_query())
        self.assertEqual(self.enters, [first["terminal"]])
        snapshot = roles.read_registry(self.project)
        roles.submit_followup_once(self.project, snapshot["roles"]["situation"], self.query)
        self.assertEqual(self.enters, [first["terminal"]])

    def test_r20_no_enter_when_the_screen_does_not_hold_the_issued_text(self):
        self.finished_role()
        query = self.codex_followup_query()

        def blank_screen(*args):
            result = query(*args)
            if args[:2] == ("orchestration", "send"):
                self.screens = {}
            return result
        with self.assertRaisesRegex(ValueError, "Enter"):
            self.next(blank_screen)
        self.assertEqual(getattr(self, "enters", []), [])
        snapshot = roles.read_registry(self.project)
        self.assertEqual(snapshot["roles"]["situation"]["dispatch"], "ctx_next1")
        # Once the tab shows the issued text, the role's submit command presses Enter once.
        item = self.workers["ctx_next1"]
        tail = item["preamble"].rstrip().splitlines()[-1]
        self.screens = {item["terminal"]["handle"]: [tail]}
        options = roles.command_parser().parse_args(["submit", "--role", "situation", "--lecture", "work"])
        self.assertEqual(roles.submit_role(self.project, self.path, snapshot, options, self.query)["status"],
                         "submitted")
        self.assertEqual(self.enters, [item["terminal"]["handle"]])

    def test_r21_scrolled_composer_with_a_paste_placeholder_gets_one_enter(self):
        # 2026-12-01: a long follow-up left the Codex composer scrolled, a word split by the screen wrap and the
        # last paste folded into a placeholder, so the issued last line was not on screen.
        self.finished_role()
        query = self.codex_followup_query()

        def blank_screen(*args):
            result = query(*args)
            if args[:2] == ("orchestration", "send"):
                self.screens = {}
            return result
        with self.assertRaisesRegex(ValueError, "Enter"):
            self.next(blank_screen)
        snapshot = roles.read_registry(self.project)
        item = self.workers["ctx_next1"]
        head = chr(10).join("Line %02d of the assignment brief, written long enough to wrap on screen." % n
                            for n in range(40))
        tail = chr(10).join("Hidden line %02d" % n for n in range(30))
        item["preamble"] = head + chr(10) + tail + chr(10)
        rest = len(item["preamble"].rstrip()) - len(head)
        lines = head[-300:].split(chr(10))
        lines[1:1] = [lines[0][20:]]
        lines[0] = lines[0][:20]
        handle = item["terminal"]["handle"]
        options = roles.command_parser().parse_args(["submit", "--role", "situation", "--lecture", "work"])

        def show(count, *, after=""):
            body = ["  " + line for line in lines]
            body[0] = "› " + lines[0] + "   ↑"
            body[-1] += "[Pasted Content %d chars]" % count + after
            self.screens = {handle: ["› an earlier message", "  its answer"] + body
                                    + ["  model-x high · folder"]}
        for wrong in (rest - 1, rest + 1):
            show(wrong)
            with self.assertRaisesRegex(ValueError, "Enter"):
                roles.submit_role(self.project, self.path, snapshot, options, self.query)
        # Text typed after the paste on the composer line is not the issued text.
        show(rest, after=" typed after the paste")
        with self.assertRaisesRegex(ValueError, "Enter"):
            roles.submit_role(self.project, self.path, snapshot, options, self.query)
        self.assertEqual(getattr(self, "enters", []), [])
        show(rest)
        self.assertEqual(roles.submit_role(self.project, self.path, snapshot, options, self.query)["status"],
                         "submitted")
        self.assertEqual(self.enters, [handle])

    def test_r21_scrolled_draft_must_name_one_place_of_the_issued_text(self):
        from start_standard_worker import scrolled_draft_matches
        part = "a visible part of the issued brief that is long enough"
        issued = "start " + part + " and the hidden rest"
        rest = len(" and the hidden rest")
        self.assertTrue(scrolled_draft_matches(part + "[Pasted Content %d chars]" % rest, issued))
        # The same part twice in the issued text does not say where the composer stands.
        self.assertFalse(scrolled_draft_matches(part + "[Pasted Content %d chars]" % rest, part + " x " + issued))
        # A short visible part is too weak to place the composer.
        self.assertFalse(scrolled_draft_matches("hidden[Pasted Content 5 chars]", "the hidden rest"))

    def test_r20_close_stops_an_unregistered_follow_up_and_closes_the_role(self):
        # 2026-11-30: the stuck follow-up owned the tab, so close could read neither assignment and kept the role.
        first = self.finished_role()
        with self.assertRaises(ValueError):
            with patch.object(roles, "unregistered_followups", return_value=[]):
                self.next(self.codex_followup_query(lost=True))
        self.workers[first["dispatch"]]["terminalResource"] = None
        self.off()
        result, code = self.call("close")
        self.assertEqual((code, result["situation"]["status"]), (0, "closed"))
        self.assertEqual(self.stops, ["ctx_next1"])
        saved = roles.read_registry(self.project)
        self.assertEqual(saved["roles"], {})
        self.assertEqual([(item["dispatch"], item["status"]) for item in saved["history"]], [("ctx_next1", "stopped")])

    def test_r20_close_keeps_a_role_whose_old_assignment_has_no_archive(self):
        first = self.finished_role()
        with self.assertRaises(ValueError):
            with patch.object(roles, "unregistered_followups", return_value=[]):
                self.next(self.codex_followup_query(lost=True))
        shutil.rmtree(self.vault / "000_Raw" / "ArtworkOffice" / first["dispatch"])
        self.off()
        result, code = self.call("close")
        self.assertEqual((code, result["situation"]["status"]), (1, "kept"))
        self.assertEqual(getattr(self, "stops", []), [])

    def test_w03i_continued_role_whose_tab_exited_can_be_closed(self):
        # 2026-11-30: Orca records no requested agent for a follow-up, so the exited-tab provider check refused
        # every continued role and close kept all three entries. The first opening named the agent.
        first = self.finished_role()
        self.next(self.followup_query())
        self.archive_continued("ctx_next1", first["dispatch"])
        self.exited("ctx_next1")
        self.off()
        result, code = self.call("close")
        self.assertEqual((code, result["situation"]["status"]), (0, "closed"))
        self.assertNotIn("situation", (roles.read_registry(self.project) or {"roles": {}})["roles"])

    def test_w03i_exited_follow_up_naming_another_program_is_refused(self):
        first = self.finished_role()
        self.next(self.followup_query())
        self.archive_continued("ctx_next1", first["dispatch"])
        self.exited("ctx_next1")
        self.workers["ctx_next1"]["worker"]["startOptions"]["launch"]["requested"]["agent"] = "claude"
        self.off()
        result, code = self.call("close")
        self.assertEqual((code, result["situation"]["status"]), (1, "kept"))

    def test_exited_first_opening_without_a_requested_program_is_refused(self):
        # Only a follow-up may lack the requested program; the first opening always names it.
        first = self.finished_role()
        self.exited(first["dispatch"])
        self.workers[first["dispatch"]]["worker"]["startOptions"]["launch"]["requested"]["agent"] = None
        self.off()
        result, code = self.call("close")
        self.assertEqual((code, result["situation"]["status"]), (1, "kept"))

    def test_w03i_next_refuses_without_a_finished_archived_tab_or_the_approved_plan(self):
        with self.assertRaisesRegex(ValueError, "is off"):
            self.next(self.followup_query())
        self.on()
        with self.assertRaisesRegex(ValueError, "No registered role"):
            self.next(self.followup_query())
        first = self.start()
        self.sent = []
        with self.assertRaisesRegex(ValueError, "not a finished"):
            self.next(self.followup_query())
        self.completed(first["dispatch"], archive=False)
        with self.assertRaises(OSError):
            self.next(self.followup_query())
        folder = self.vault / "000_Raw" / "ArtworkOffice" / first["dispatch"]
        self.workers[first["dispatch"]]["dispatch"]["status"] = "dispatched"
        self.workers[first["dispatch"]]["worker"].update(stage="input_accepted", state="ready")
        self.completed(first["dispatch"])
        ledger = workpacks.load(self.lecture)
        ledger["packages"][0]["launch_plans"]["situation"] = {
            "work_level": "fixture", "providers": {"claude": {"model": "claude-fixture", "effort": "low"},
                                                   "codex": {"model": "gpt-test", "effort": "high"}}}
        workpacks.save(self.lecture, ledger)
        with self.assertRaisesRegex(ValueError, "recover"):
            self.next(self.followup_query())
        ledger["packages"][0]["launch_plans"]["situation"] = self.plan
        workpacks.save(self.lecture, ledger)
        self.spec.write_bytes((archive_worker.INSTRUCTION + "ArtworkOffice four-team / meta" + chr(10)
                               + "Role scope: Fixture").encode("utf-8"))
        with self.assertRaisesRegex(ValueError, "name the assigned role"):
            self.next(self.followup_query())
        self.assertEqual(self.sent, [])
        self.assertTrue(folder.is_dir())

    def test_w03i_a_receipt_other_than_a_same_tab_follow_up_registers_nothing(self):
        first = self.finished_role()
        before = roles.read_registry(self.project)
        with self.assertRaisesRegex(ValueError, "not registered"):
            self.next(self.followup_query(), role="meta")
        for query in (self.followup_query(delivery="queued"), self.followup_query(terminal="term_other")):
            # Each receipt must be refused by the receipt check itself, not by a follow-up the case before left behind.
            with self.subTest(), self.assertRaisesRegex(ValueError, "follow-up on the same role tab; nothing was registered"):
                self.next(query)
            for key in [key for key in self.workers if key.startswith("ctx_next")]:
                del self.workers[key]
        self.assertEqual(roles.read_registry(self.project), before)
        self.assertEqual(roles.read_registry(self.project)["roles"]["situation"]["dispatch"], first["dispatch"])

    def test_w03i_sub_workers_and_main_keep_working_under_a_continued_assignment(self):
        first = self.finished_role()
        self.next(self.followup_query())
        snapshot = roles.read_registry(self.project)
        entry = snapshot["roles"]["situation"]
        for opener in (first["dispatch"], "ctx_next1"):
            sub = "ctx_sub_" + opener[4:]
            usage.publish(usage.record_path(self.project, sub, "opening"), {
                "dispatch": sub, "worktree_path": str(self.project), "worktree": self.worktree, "run": self.run_id,
                "lecture": "work", "agent": "codex", "kind": "shared", "package": "W01", "task": "task_sub",
                "opener": {"terminal": first["terminal"], "dispatch": opener, "role": "situation"}})
            self.assertEqual(roles.opening_chain(self.project, snapshot, sub)[:2], ("situation", entry))
        row = {"agentTerminalHandle": first["terminal"], "dispatchId": "ctx_next1", "resource": {
            "terminalHandle": first["terminal"], "worktreeId": self.worktree, "endpointIncarnation": first["process"],
            "originDispatchId": first["dispatch"], "ownerDispatchId": "ctx_next1", "ownershipState": "owned",
            "releaseState": "retained"}}
        self.assertTrue(roles.cached_binding(snapshot, entry, row))
        self.assertFalse(roles.cached_binding(snapshot, entry, {**row, "resource": {
            **row["resource"], "originDispatchId": "ctx_next1"}}))
        args = ["--role", "situation", "--lecture", "work", "--run", self.run_id, "--package", "W01",
                "--output", "work/results/", "--spec-file", "input.txt"]
        operation = ("four_team_roles.py", "next", args)
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project, operation))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "situation", entry, self.project, operation))
        broken = copy.deepcopy(snapshot)
        broken["roles"]["situation"]["previous"] = []
        with self.assertRaisesRegex(ValueError, "Invalid role binding"):
            roles.validate_registry(broken)

    # R01 group R: states the user could not leave (R1, R2, R3) and the tab-ending commands (R4).
    def history(self, status):
        return [item for item in roles.read_registry(self.project).get("history", []) if item["status"] == status]

    def test_r2_role_whose_tab_died_before_archiving_can_be_recovered_and_closed(self):
        self.on()
        old = self.start()
        self.exited(old["dispatch"])
        replacement = self.start(action="recover", previous=old["dispatch"])
        self.assertNotEqual(replacement["dispatch"], old["dispatch"])
        lost = self.history("lost")
        self.assertEqual([(item["dispatch"], item["terminal"], item["reason"]) for item in lost],
                         [(old["dispatch"], old["terminal"], roles.LOST_REASON)])
        self.exited(replacement["dispatch"])
        self.off()
        result, code = self.call("close")
        self.assertEqual(code, 0)
        self.assertEqual(result["situation"]["reason"], roles.LOST_REASON)
        self.assertEqual([item["dispatch"] for item in self.history("lost")],
                         [old["dispatch"], replacement["dispatch"]])
        self.assertEqual(self.releases, [])

    def test_r2_settled_role_without_archive_still_refuses(self):
        self.on()
        old = self.start()
        self.completed(old["dispatch"], archive=False)
        self.exited(old["dispatch"])
        with self.assertRaises(FileNotFoundError):
            self.start(action="recover", previous=old["dispatch"])
        self.off()
        self.assertEqual(self.call("close")[1], 1)
        self.assertEqual(roles.read_registry(self.project).get("history", []), [])

    def test_r2_released_but_not_exited_role_is_not_called_lost(self):
        self.on()
        old = self.start()
        self.workers[old["dispatch"]]["terminalResource"].update(ownershipState="released", releaseState="released")
        del self.terminals[old["terminal"]]
        with self.assertRaisesRegex(ValueError, "not finished archiving"):
            self.start(action="recover", previous=old["dispatch"])

    def timed_out_after_issue(self, *, identity):
        def launch(project, options, tree, brief):
            self.launch(project, options, tree, brief)
            dispatch = "ctx_%s-%d" % (options.role, self.serial)
            if identity:
                usage.publish(usage.record_path(project, options.attempt_id, "identity"),
                              {"attempt": options.attempt_id, "dispatch": dispatch,
                               "terminal": "term_%s-%d" % (options.role, self.serial)})
            raise subprocess.TimeoutExpired(["launcher"], roles.LAUNCH_TIMEOUT)
        return launch

    def test_r1_dispatch_is_recorded_as_soon_as_the_launcher_learns_it(self):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=True)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        pending = roles.read_registry(self.project)["pending"]["situation"]
        self.assertEqual((pending["dispatch"], pending["terminal"], pending["launch_ended"]),
                         ("ctx_situation-1", "term_situation-1", True))

    def test_r1_resolve_pending_without_dispatch_binds_exactly_one_orca_dispatch(self):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=False)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        self.assertNotIn("dispatch", roles.read_registry(self.project)["pending"]["situation"])
        bound, code = self.call("resolve-pending", "--role", "situation")
        self.assertEqual((bound["status"], bound["dispatch"], code), ("bound", "ctx_situation-1", 0))
        self.assertEqual(roles.read_registry(self.project)["pending"]["situation"]["dispatch"], "ctx_situation-1")
        self.assertEqual(len(self.history("bound")), 1)
        self.exited("ctx_situation-1", released=True)
        resolved, _ = self.call("resolve-pending", "--role", "situation", "--dispatch", "ctx_situation-1")
        self.assertEqual(resolved["reason"], "native-terminal-closed")

    def test_r1_never_guesses_between_two_dispatches(self):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=False)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        first = self.workers["ctx_situation-1"]
        twin = copy.deepcopy(first)
        twin["dispatch"].update(id="ctx_twin", taskId="task_twin")
        self.workers["ctx_twin"] = twin
        with self.assertRaisesRegex(ValueError, "2개"):
            self.call("resolve-pending", "--role", "situation")
        self.assertNotIn("dispatch", roles.read_registry(self.project)["pending"]["situation"])

    def test_r1_clears_only_when_no_dispatch_exists_and_the_launcher_ended(self):
        self.on()

        def no_dispatch(project, options, tree, brief):
            raise subprocess.TimeoutExpired(["launcher"], roles.LAUNCH_TIMEOUT)

        self.launcher.side_effect = no_dispatch
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        snapshot = roles.read_registry(self.project)
        pending = snapshot["pending"]["situation"]
        del pending["launch_ended"]
        pending["launcher_pid"] = os.getpid()
        roles.write_registry(self.path, snapshot)
        with self.assertRaisesRegex(ValueError, "실행기가 아직"):
            self.call("resolve-pending", "--role", "situation")
        snapshot = roles.read_registry(self.project)
        snapshot["pending"]["situation"]["launch_ended"] = True
        roles.write_registry(self.path, snapshot)
        cleared, code = self.call("resolve-pending", "--role", "situation")
        self.assertEqual((cleared["status"], code), ("cleared", 0))
        self.assertEqual(roles.read_registry(self.project)["pending"], {})
        self.assertEqual(len(self.history("cleared")), 1)
        self.launcher.side_effect = self.launch
        self.start()

    def test_r1_a_finished_process_id_counts_as_ended(self):
        process = subprocess.Popen([sys.executable, "-c", "pass"])
        process.wait()
        self.assertFalse(roles.process_running(process.pid))
        self.assertTrue(roles.process_running(os.getpid()))
        self.assertTrue(roles.process_running(0))

    def lose_main(self):
        self.on()
        entry = self.start()
        del self.terminals["term_main"]
        self.terminals["term_new"] = self.native_terminal("term_new", agent="claude")
        return entry

    def test_r3_new_main_adopts_only_after_the_old_main_is_gone(self):
        self.on()
        entry = self.start()
        self.terminals["term_new"] = self.native_terminal("term_new", agent="claude")
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_new"):
            self.run_coordinator = "term_new"
            # 1.12.0: a tab of its own holds no set yet, so close has nothing of its own to close.
            self.assertEqual(self.call("close"), ({}, 0))
            self.assertEqual(roles.read_registry(self.project, "term_main")["coordinator"], "term_main")
            with self.assertRaisesRegex(ValueError, "이전 메인 탭이 아직 살아"):
                self.call("adopt", "--lecture", "work")
            del self.terminals["term_main"]
            with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="worker"):
                with self.assertRaisesRegex(ValueError, "일꾼이 아닌"):
                    self.call("adopt", "--lecture", "work")
            with self.assertRaisesRegex(ValueError, "작업 폴더"):
                self.call("adopt", "--lecture", "other")
            self.run_coordinator = "term_main"
            with self.assertRaisesRegex(ValueError, "run-use"):
                self.call("adopt", "--lecture", "work")
            self.run_coordinator = "term_new"
            event, code = self.call("adopt", "--lecture", "work")
            self.assertEqual((event["from"], event["to"], code), ("term_main", "term_new", 0))
            snapshot = roles.read_registry(self.project)
            self.assertEqual(snapshot["coordinator"], "term_new")
            self.assertEqual(self.history("adopted"), [event])
            self.completed(entry["dispatch"])
            self.off()
            result, code = self.call("close")
            self.assertEqual((result["situation"]["status"], code), ("closed", 0))

    def test_r3_role_tab_cannot_adopt(self):
        entry = self.lose_main()
        self.run_coordinator = entry["terminal"]
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE=entry["terminal"]):
            with self.assertRaisesRegex(ValueError, "역할 탭은"):
                self.call("adopt", "--lecture", "work")

    def test_r3_adopted_main_resolves_a_pending_launch_of_the_old_main(self):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=True)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        del self.terminals["term_main"]
        self.terminals["term_new"] = self.native_terminal("term_new", agent="claude")
        self.run_coordinator = "term_new"
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_new"):
            self.call("adopt", "--lecture", "work")
            self.exited("ctx_situation-1", released=True)
            resolved, _ = self.call("resolve-pending", "--role", "situation", "--dispatch", "ctx_situation-1")
        self.assertEqual(resolved["reason"], "native-terminal-closed")

    def test_r3_main_may_run_adopt_through_the_hook_route(self):
        self.on()
        self.start()
        snapshot = roles.read_registry(self.project)
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project,
                                              ("four_team_roles.py", "adopt", ["--lecture", "work"])))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "main", None, self.project,
                                               ("four_team_roles.py", "adopt", ["--lecture", "other"])))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "execution", None, self.project,
                                               ("four_team_roles.py", "adopt", ["--lecture", "work"])))

    def test_r22_new_main_tab_without_a_set_may_run_adopt_through_the_hook(self):
        # 2026-12-02: after a restart the new main tab holds no set, so the hook passes no snapshot.
        self.assertTrue(roles.allow_operation(self.project, None, "main", None, self.project,
                                              ("four_team_roles.py", "adopt", ["--lecture", "work"])))
        self.assertFalse(roles.allow_operation(self.project, None, "execution", None, self.project,
                                               ("four_team_roles.py", "adopt", ["--lecture", "work"])))
        self.assertFalse(roles.allow_operation(self.project, None, "main", None, self.project,
                                               ("four_team_roles.py", "submit", ["--role", "execution",
                                                                                 "--lecture", "work"])))

    def test_r5_role_output_must_lie_inside_the_ledger_approved_paths(self):
        self.on()
        for output in ("work/other/", "work/results-extra/", "work/result.md/", "work/"):
            with self.subTest(output=output):
                args = ["--role", "situation", "--lecture", "work", "--run", self.run_id, "--package", "W01",
                        "--output", output, "--spec-file", "input.txt", "--model", "gpt-test", "--effort", "medium"]
                with self.assertRaisesRegex(ValueError, "승인한 경로 밖"):
                    self.call("start", *args)
        self.launcher.assert_not_called()
        ledger = workpacks.load(self.lecture)
        del ledger["packages"][0]["output_paths"]
        workpacks.save(self.lecture, ledger)
        with self.assertRaisesRegex(ValueError, "output_paths"):
            self.start()
        self.launcher.assert_not_called()
        self.assertTrue(roles.within_approved("work/results/deck/", ["work/results/"]))
        self.assertTrue(roles.within_approved("work/result.md", ["work/result.md"]))

    def test_r4_every_command_that_ends_or_takes_a_role_tab_is_refused(self):
        self.on()
        entry = self.start()
        snapshot = roles.read_registry(self.project)
        refused = {
            "worker-stop": ["--dispatch", entry["dispatch"]],
            "worker-abandon": ["--dispatch=" + entry["dispatch"]],
            "worker-release": ["--dispatch", entry["dispatch"]],
            "dispatch": ["--task", "task_other", "--to", entry["terminal"]],
            "task-update": ["--id", entry["task"], "--status", "failed"],
            "reset": ["--tasks"],
            "worktree-rm": ["--worktree", "id:" + self.worktree],
            "close": ["--terminal", entry["terminal"], "--tab"],
        }
        for action, args in refused.items():
            with self.subTest(action=action):
                self.assertTrue(roles.registered_tab_operation(snapshot, ("orca", action, args)))
        allowed = {
            "worker-stop": ["--dispatch", "ctx_other"],
            "dispatch": ["--task", "task_other", "--to", "term_other"],
            "task-update": ["--id", "task_other", "--status", "completed"],
            "reset": ["--messages"],
            "worktree-rm": ["--worktree", "id:other"],
        }
        for action, args in allowed.items():
            with self.subTest(action=action, allowed=True):
                self.assertIsNone(roles.registered_tab_operation(snapshot, ("orca", action, args)))

    # R02 group R: K-1 a pending entry that knows its dispatch but not its launch and usage digest.
    def crashed_after_identity(self, *, agent):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=True)
        args = ["--role", "situation", "--lecture", "work", "--run", self.run_id, "--package", "W01",
                "--output", "work/results/", "--spec-file", "input.txt", "--agent", agent]
        with self.assertRaises(subprocess.TimeoutExpired):
            self.call("start", *args)
        pending = roles.read_registry(self.project)["pending"]["situation"]
        return pending

    def test_k1_claude_pending_restores_its_launch_from_the_usage_journal(self):
        pending = self.crashed_after_identity(agent="claude")
        self.assertEqual(pending["launch"]["agent"], "claude")
        self.assertTrue(standard.DIGEST.fullmatch(pending["usage_sha256"]))
        args = ("--role", "situation", "--dispatch", pending["dispatch"])
        with patch("standard_tier.observe_terminal", side_effect=AssertionError("older branch used")), \
                patch("start_standard_worker.claude_runtime", return_value=(
                    "11111111-2222-3333-4444-555555555555", {"source_sha256": "a" * 64, "at": "2026-11-28T15:18:38Z"})):
            row, code = self.call("reconcile", *args)
        self.assertEqual((code, row["launch"]["agent"], row["attempt"]), (0, "claude", pending["attempt"]))
        self.assertEqual(row["usage_sha256"], pending["usage_sha256"])

    def test_k1_codex_pending_never_takes_the_older_assignment_branch(self):
        pending = self.crashed_after_identity(agent="codex")
        self.assertEqual(pending["launch"]["agent"], "codex")
        args = ("--role", "situation", "--dispatch", pending["dispatch"])
        with patch("standard_tier.observe_terminal", side_effect=AssertionError("older branch used")):
            row, code = self.call("reconcile", *args)
        self.assertEqual((code, row["launch"]["agent"], row["usage_sha256"]), (0, "codex", pending["usage_sha256"]))

    def test_k1_reconcile_restores_a_pending_entry_written_without_its_launch(self):
        pending = self.crashed_after_identity(agent="codex")
        snapshot = roles.read_registry(self.project)
        for key in ("launch", "usage_sha256"):
            del snapshot["pending"]["situation"][key]
        roles.write_registry(self.path, snapshot)
        args = ("--role", "situation", "--dispatch", pending["dispatch"])
        with patch("standard_tier.observe_terminal", side_effect=AssertionError("older branch used")):
            row, code = self.call("reconcile", *args)
        self.assertEqual((code, row["launch"], row["usage_sha256"]), (0, pending["launch"], pending["usage_sha256"]))

    def test_k1_a_decision_filed_under_another_attempt_restores_nothing(self):
        # The decision file name and the attempt written inside it must agree; nothing else ties them together.
        pending = self.crashed_after_identity(agent="codex")
        decision = usage.read(usage.record_path(self.project, pending["attempt"], "decision"))
        other = "e" * 32 if pending["attempt"] != "e" * 32 else "f" * 32
        usage.publish(usage.record_path(self.project, other, "decision"), decision)
        moved = {key: value for key, value in pending.items() if key not in ("launch", "usage_sha256")}
        moved["attempt"] = other
        self.assertIsNone(roles.restore_launch(self.project, moved))
        self.assertNotIn("launch", moved)

    def test_k1_a_usage_opening_without_its_decision_is_refused_not_registered_the_old_way(self):
        pending = self.crashed_after_identity(agent="codex")
        snapshot = roles.read_registry(self.project)
        for key in ("launch", "usage_sha256"):
            del snapshot["pending"]["situation"][key]
        roles.write_registry(self.path, snapshot)
        usage.record_path(self.project, pending["attempt"], "decision").unlink()
        args = ("--role", "situation", "--dispatch", pending["dispatch"])
        with patch("standard_tier.observe_terminal", return_value=("standard", "verified")) as old:
            with self.assertRaisesRegex(ValueError, "옛 배정"):
                self.call("reconcile", *args)
        old.assert_not_called()
        self.assertEqual(roles.read_registry(self.project)["roles"], {})

    # K-3: a registry that holds only history must let the next run and work folder start.
    def history_only_registry(self):
        self.on()
        old = self.start()
        self.exited(old["dispatch"])
        self.off()
        self.assertEqual(self.call("close")[1], 0)
        snapshot = roles.read_registry(self.project)
        self.assertEqual((snapshot["roles"], snapshot["pending"]), ({}, {}))
        self.assertTrue(snapshot["history"])
        return old, snapshot

    def test_k3_history_only_registry_lets_a_new_run_and_work_folder_start(self):
        old, snapshot = self.history_only_registry()
        other = self.project / "work2"
        ledger = workpacks.new_ledger(other)
        ledger["packages"] = [{"id": "W01", "owner": "work", "state": "open", "title": "Next",
                               "launch_plans": {role: self.plan for role in roles.ROLES},
                               "output_paths": ["work2/results/"]}]
        workpacks.save(other, ledger)
        self.on()
        params = ["--role", "situation", "--lecture", "work2", "--run", "run_next", "--package", "W01",
                  "--output", "work2/results/", "--spec-file", "input.txt", "--model", "gpt-test", "--effort", "medium"]
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project,
                                              ("four_team_roles.py", "start", params)))
        launcher = ["--run", "run_next", "--worktree", "id:" + self.worktree, "--lecture", "work2",
                    "--evidence-package", "W01"]
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project,
                                              ("start_standard_worker.py", launcher[0], launcher[1:])))
        self.run_id = "run_next"
        self.call("start", *params)
        fresh = roles.read_registry(self.project)
        self.assertEqual((fresh["run"], fresh["lecture"]), ("run_next", "work2"))
        self.assertTrue(all(item.get("run") == "run_test" for item in fresh["history"]))
        self.assertIn(old["dispatch"], roles.known_dispatches(fresh))

    # K-9: the staged draft of a pending role tab is submitted once through the launcher's reservation.
    def staged_pending(self):
        pending = self.crashed_after_identity(agent="codex")
        item = self.workers[pending["dispatch"]]
        item["worker"].update(stage="turn_start_unobserved", state="start_unknown", effects=[])
        self.frame = {"draft": item["preamble"].rstrip(chr(10)), "handle": pending["terminal"]}
        self.sent = []
        return pending

    def submit_query(self, *args):
        if args[:2] == ("terminal", "read"):
            return {"terminal": copy.deepcopy(self.frame)}
        if args[:2] == ("terminal", "send"):
            self.sent.append(args)
            return {}
        return self.query(*args)

    def submit(self):
        options = roles.command_parser().parse_args(["submit", "--role", "situation", "--lecture", "work"])
        return roles.execute(options, self.project, self.submit_query, self.launcher, self.archive_root)

    def footer(self, frame, handle, *, metadata=None):
        metadata.update(model="gpt-test", effort="medium")
        return "standard", "verified"

    def test_k9_submit_sends_the_staged_draft_once_and_refuses_a_second_call(self):
        pending = self.staged_pending()
        with patch("start_standard_worker.staged_footer", side_effect=self.footer):
            row, code = self.submit()
            self.assertEqual((code, row["status"], row["dispatch"]), (0, "submitted", pending["dispatch"]))
            self.assertEqual(self.sent, [("terminal", "send", "--terminal", pending["terminal"], "--enter")])
            with self.assertRaisesRegex(ValueError, "이미 한 번"):
                self.submit()
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(len(self.history("submitted")), 1)

    def test_k9_submit_refuses_a_changed_draft_or_an_accepted_input(self):
        pending = self.staged_pending()
        with patch("start_standard_worker.staged_footer", side_effect=self.footer):
            self.frame["draft"] += " extra"
            with self.assertRaisesRegex(ValueError, "초안이"):
                self.submit()
            self.frame["draft"] = self.workers[pending["dispatch"]]["preamble"].rstrip(chr(10))
            self.workers[pending["dispatch"]]["worker"]["stage"] = "input_accepted"
            with self.assertRaisesRegex(ValueError, "이미 입력"):
                self.submit()
        self.assertEqual(self.sent, [])

    def test_k9_only_main_may_run_the_exact_submit_form(self):
        self.staged_pending()
        snapshot = roles.read_registry(self.project)
        op = ("four_team_roles.py", "submit", ["--role", "situation", "--lecture", "work"])
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project, op))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "execution", None, self.project, op))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "main", None, self.project,
                                               ("four_team_roles.py", "submit", ["--role", "situation", "--lecture", "x"])))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "main", None, self.project,
                                               ("four_team_roles.py", "submit", [*op[2], "--dispatch", "ctx_a"])))

    def test_k9_the_launcher_prints_the_role_submit_command_as_the_recovery(self):
        import start_standard_worker as launcher
        command = launcher.submit_command("ctx_a", "run_a", "id:tree", "codex", role="meta", lecture="work")
        self.assertTrue(command.endswith('four_team_roles.py" submit --role "meta" --lecture "work"'))
        frame = {"draft": "head [Pasted Content 12 chars] tail"}
        steps = launcher.manual_staged_steps(frame, "issued", "term_a", "task_a", "m", "e", command=command)
        self.assertIn(command, steps)
        self.assertNotIn("orca terminal send", steps)
        worker = launcher.submit_command("ctx_a", "run_a", "id:tree", "codex")
        self.assertIn('--submit-staged "ctx_a"', worker)

    def test_round4_b5_the_printed_recovery_command_keeps_each_value_one_argument(self):
        import shlex
        import start_standard_worker as launcher
        role = launcher.submit_command("ctx_a", "run_a", "id:tree", "codex", role="meta", lecture="my work")
        self.assertEqual(shlex.split(role)[-4:], ["--role", "meta", "--lecture", "my work"])
        worker = launcher.submit_command("ctx_a", "run_a", "id:tree one::path with space", "codex")
        self.assertEqual(shlex.split(worker)[-2:], ["--worktree", "id:tree one::path with space"])

    def test_k9_separate_workers_use_the_launcher_once_only_path_and_roles_cannot(self):
        import start_standard_worker as launcher
        pending = self.staged_pending()
        params = ["--submit-staged", pending["dispatch"], "--agent", "codex", "--run", self.run_id,
                  "--worktree", "id:" + self.worktree]
        snapshot = roles.read_registry(self.project)
        self.assertTrue(roles.allow_operation(self.project, snapshot, "main", None, self.project,
                                              ("start_standard_worker.py", params[0], params[1:])))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "situation", None, self.project,
                                               ("start_standard_worker.py", params[0], params[1:])))
        args = launcher.argparse.Namespace(submit_staged=pending["dispatch"], agent="codex", run=self.run_id,
                                           worktree="id:" + self.worktree, evidence_role=None, attempt_id=None,
                                           exclude_agent=None, exclude_code=None, exclude_reason=None)
        with self.assertRaisesRegex(ValueError, "four_team_roles.py submit"):
            launcher.submit_worker_draft(args, self.project)

    def test_k9_placeholder_drafts_must_account_for_the_issued_text(self):
        import start_standard_worker as launcher
        issued = "Header line" + chr(10) + "x" * 30 + chr(10) + "Final words here"
        good = "Header line [Pasted Content 31 chars] Final words here"
        self.assertTrue(launcher.placeholder_draft_matches(good, issued))
        self.assertFalse(launcher.placeholder_draft_matches("Header line [Pasted Content 20 chars] Final words here", issued))
        self.assertFalse(launcher.placeholder_draft_matches(good + " more", issued))
        self.assertFalse(launcher.placeholder_draft_matches("Other [Pasted Content 31 chars] Final words here", issued))

    # L-3 (E6): under the test override, real tabs are not closed, released or recovered while the REAL state is on.
    def test_l3_the_test_override_never_ends_real_tabs_while_the_real_state_is_on(self):
        self.on()
        entry = self.start()
        self.completed(entry["dispatch"])
        self.off()
        real = self.root / "real-home-state"
        real.mkdir()
        with patch.object(state, "private_state_dir", return_value=real):
            key = state.state_path(self.project).name
            state._apply_prompt(real / key, "4team1set 켜")
            with self.assertRaisesRegex(ValueError, "실제 상태"):
                self.call("close")
            with self.assertRaisesRegex(ValueError, "실제 상태"):
                self.start(action="recover", previous=entry["dispatch"])
            self.assertEqual(self.releases, [])
            state._apply_prompt(real / key, "4team1set 꺼")
            result, code = self.call("close")
        self.assertEqual((code, result["situation"]["status"]), (0, "closed"))

    # C7 / X6: the advised --dispatch is accepted when it is one of the candidates.
    def test_c7_resolve_pending_accepts_a_named_candidate_among_several(self):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=False)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        twin = copy.deepcopy(self.workers["ctx_situation-1"])
        twin["dispatch"].update(id="ctx_twin", taskId="task_twin")
        twin["worker"]["dispatchId"] = "ctx_twin"
        self.workers["ctx_twin"] = twin
        with self.assertRaisesRegex(ValueError, "2개"):
            self.call("resolve-pending", "--role", "situation")
        with self.assertRaisesRegex(ValueError, "후보"):
            self.call("resolve-pending", "--role", "situation", "--dispatch", "ctx_unknown")
        self.exited("ctx_situation-1", released=True)
        resolved, code = self.call("resolve-pending", "--role", "situation", "--dispatch", "ctx_situation-1")
        self.assertEqual((code, resolved["dispatch"], resolved["reason"]), (0, "ctx_situation-1", "native-terminal-closed"))
        self.assertEqual([item["dispatch"] for item in self.history("bound")], ["ctx_situation-1"])

    def test_round4_b4_binds_a_verified_live_candidate_and_directs_main_to_reconcile(self):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=False)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        dispatch = "ctx_situation-1"
        with patch.dict(self.workers[dispatch]["observation"], status="unknown"):
            with self.assertRaisesRegex(ValueError, "termination is unknown"):
                self.call("resolve-pending", "--role", "situation", "--dispatch", dispatch)
        self.assertNotIn("dispatch", roles.read_registry(self.project)["pending"]["situation"])
        resolved, code = self.call("resolve-pending", "--role", "situation", "--dispatch", dispatch)
        self.assertEqual((code, resolved["status"], resolved["dispatch"]), (0, "bound", dispatch))
        self.assertIn(f"reconcile --role situation --dispatch {dispatch}", resolved["next"])
        self.assertEqual(roles.read_registry(self.project)["pending"]["situation"]["dispatch"], dispatch)
        self.assertEqual([item["dispatch"] for item in self.history("bound")], [dispatch])

    # K-B4: a named candidate that fails a later check leaves the pending entry as it was.
    def test_kb4_a_refused_named_candidate_is_not_written_and_the_right_id_still_works(self):
        self.on()
        self.launcher.side_effect = self.timed_out_after_issue(identity=False)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        twin = copy.deepcopy(self.workers["ctx_situation-1"])
        twin["dispatch"].update(id="ctx_twin", taskId="task_twin")
        twin["worker"]["dispatchId"] = "ctx_twin"
        self.workers["ctx_twin"] = twin
        before = roles.read_registry(self.project)["pending"]["situation"]
        # The twin does not have an exact-worker observation; keep the entry without a dispatch.
        twin["observation"]["exactWorker"] = False
        with self.assertRaisesRegex(ValueError, "differs"):
            self.call("resolve-pending", "--role", "situation", "--dispatch", "ctx_twin")
        self.assertEqual(roles.read_registry(self.project)["pending"]["situation"], before)
        self.assertEqual(self.history("bound"), [])
        self.exited("ctx_situation-1", released=True)
        resolved, code = self.call("resolve-pending", "--role", "situation", "--dispatch", "ctx_situation-1")
        self.assertEqual((code, resolved["dispatch"]), (0, "ctx_situation-1"))
        self.assertEqual([item["dispatch"] for item in self.history("bound")], ["ctx_situation-1"])

    # L-8: on the launcher timeout the whole process tree is ended, or the launch is not called ended.
    def timed_out_launch(self, tree_ended):
        ended = []
        test = self

        class Spawn:
            def __init__(self, command, **kwargs):
                self.pid, self.returncode, self.calls = 4343, None, 0

            def communicate(self, timeout=None):
                self.calls += 1
                if self.calls == 1:
                    raise subprocess.TimeoutExpired(["launcher"], timeout)
                return "", ""

            def kill(self):
                test.fail("only the launcher would be killed")

        options = roles.command_parser().parse_args([
            "start", "--role", "situation", "--lecture", "work", "--run", self.run_id, "--package", "W01",
            "--output", "work/results/", "--spec-file", "input.txt", "--model", "gpt-test", "--effort", "medium"])
        with patch.object(roles.subprocess, "Popen", Spawn), \
                patch.object(roles, "end_process_tree", side_effect=lambda process: ended.append(process.pid) or tree_ended):
            with self.assertRaises(subprocess.TimeoutExpired):
                roles.launch_role(self.project, options, self.worktree, "exact brief")
        return options, ended

    def test_l8_a_launcher_timeout_ends_the_process_tree(self):
        options, ended = self.timed_out_launch(True)
        self.assertEqual(ended, [4343])
        self.assertFalse(getattr(options, "launch_unproved", False))
        options, ended = self.timed_out_launch(False)
        self.assertTrue(options.launch_unproved)

    def test_l8_the_wait_after_a_failed_tree_end_is_bounded_and_unproved(self):
        waits = []

        class Hanging:
            def __init__(self, command, **kwargs):
                self.pid, self.returncode, self.calls = 4545, None, 0

            def communicate(self, timeout=None):
                self.calls += 1
                waits.append(timeout)
                if timeout is None:
                    raise AssertionError("unbounded wait after the tree end")
                raise subprocess.TimeoutExpired(["launcher"], timeout)

        options = roles.command_parser().parse_args([
            "start", "--role", "situation", "--lecture", "work", "--run", self.run_id, "--package", "W01",
            "--output", "work/results/", "--spec-file", "input.txt", "--model", "gpt-test", "--effort", "medium"])
        for ended in (False, True):
            with self.subTest(ended=ended):
                waits.clear()
                options.launch_unproved = False
                with (patch.object(roles.subprocess, "Popen", Hanging),
                      patch.object(roles, "end_process_tree", return_value=ended)):
                    with self.assertRaises(subprocess.TimeoutExpired):
                        roles.launch_role(self.project, options, self.worktree, "exact brief")
                self.assertEqual(len(waits), 2)
                self.assertIsNotNone(waits[1])
                self.assertLessEqual(waits[1], 60)
                self.assertTrue(options.launch_unproved)

    def test_l8_the_real_tree_end_removes_the_child_process(self):
        code = ("import subprocess, sys, time; child = subprocess.Popen([sys.executable, '-c', 'import time; "
                "time.sleep(60)']); print(child.pid, flush=True); time.sleep(60)")
        process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, encoding="utf-8",
                                   **({} if os.name == "nt" else {"start_new_session": True}))
        child = int(process.stdout.readline())
        self.assertTrue(roles.process_running(child))
        self.assertTrue(roles.end_process_tree(process))
        process.wait(timeout=30)
        for _ in range(50):
            if not roles.process_running(child):
                break
            import time
            time.sleep(0.1)
        self.assertFalse(roles.process_running(child))

    def test_l8_an_unproved_tree_end_never_marks_the_pending_launch_ended(self):
        self.on()

        def unproved(project, options, tree, brief):
            options.launch_unproved = True
            raise subprocess.TimeoutExpired(["launcher"], roles.LAUNCH_TIMEOUT)

        self.launcher.side_effect = unproved
        with self.assertRaises(subprocess.TimeoutExpired):
            self.start()
        self.assertNotIn("launch_ended", roles.read_registry(self.project)["pending"]["situation"])

    # R152 (addendum sections 3 and 4): sub-workers through the launcher, the opening record and the chain.
    def sub_opening(self, dispatch, opener, *, kind="shared", report=None, frozen="f" * 64, agent="claude", **change):
        record = {"attempt": "a" * 32, "dispatch": dispatch, "vault": str(self.vault),
                  "worktree_path": str(self.project), "worktree": self.worktree, "run": self.run_id,
                  "agent": agent, "task": "task_" + dispatch[4:], "opener": opener, "kind": kind,
                  "package": "W01", "lecture": "work"}
        if kind == "independent":
            record.update(report=report, frozen={"folder": "x", "files": [], "sha256": frozen}, built_by=None,
                          same_vendor=False, other_unavailable=False)
        record.update(change)
        usage.publish(usage.record_path(self.project, dispatch, "opening"), record)
        return record

    def sub_row(self, handle, dispatch, **change):
        resource = {"terminalHandle": handle, "worktreeId": self.worktree, "originDispatchId": dispatch,
                    "ownerDispatchId": dispatch, "ownershipState": "owned", "releaseState": "retained",
                    "endpointIncarnation": "proc-" + handle}
        row = {"agentTerminalHandle": handle, "dispatchId": dispatch, "dispatchStatus": "dispatched",
               "workerState": "running", "resource": resource}
        resource.update(change.pop("resource", {}))
        row.update(change)
        return row

    def sub_chain(self):
        self.on()
        self.start()
        snapshot = roles.read_registry(self.project)
        entry = snapshot["roles"]["situation"]
        role = {"role": "situation", "terminal": entry["terminal"], "dispatch": entry["dispatch"]}
        self.sub_opening("ctx_one", {"role": "main", "terminal": "term_main", "dispatch": None})
        self.sub_opening("ctx_two", role)
        self.sub_opening("ctx_three", {"role": "worker", "terminal": "term_two", "dispatch": "ctx_two"})
        rows = [self.sub_row("term_one", "ctx_one"), self.sub_row("term_two", "ctx_two"),
                self.sub_row("term_three", "ctx_three")]
        return snapshot, entry, rows

    def test_r152_worker_scope_follows_the_openers_up_to_main_or_a_registered_role(self):
        snapshot, entry, rows = self.sub_chain()
        scope = roles.worker_scope(self.project, snapshot, "term_one", "claude", rows)
        self.assertEqual({k: scope[k] for k in ("root", "assignment", "kind", "report", "dispatch")},
                         {"root": "main", "assignment": None, "kind": "shared", "report": None, "dispatch": "ctx_one"})
        for handle, dispatch in (("term_two", "ctx_two"), ("term_three", "ctx_three")):
            with self.subTest(handle=handle):
                scope = roles.worker_scope(self.project, snapshot, handle, "claude", rows)
                self.assertEqual((scope["root"], scope["assignment"], scope["kind"], scope["dispatch"]),
                                 ("situation", snapshot["roles"]["situation"], "shared", dispatch))
                self.assertEqual((scope["package"], scope["lecture"], scope["task"]),
                                 ("W01", "work", "task_" + dispatch[4:]))
        # Any break of the chain or of the live binding gives None. A role tab opened by the launcher has an
        # opening record by main as well; it stays a registered role and is never a sub-worker.
        self.sub_opening(entry["dispatch"], {"role": "main", "terminal": "term_main", "dispatch": None})
        broken = {
            "other provider": ("term_one", "codex", rows),
            "no live row": ("term_one", "claude", rows[1:]),
            "settled row": ("term_one", "claude", [self.sub_row("term_one", "ctx_one", dispatchStatus="completed",
                                                               workerState="succeeded")]),
            "released row": ("term_one", "claude", [self.sub_row("term_one", "ctx_one",
                                                                resource={"releaseState": "released"})]),
            "foreign workspace": ("term_one", "claude", [self.sub_row("term_one", "ctx_one",
                                                                     resource={"worktreeId": "elsewhere"})]),
            "another owner": ("term_one", "claude", [self.sub_row("term_one", "ctx_one",
                                                                 resource={"ownerDispatchId": "ctx_x"})]),
            "two live dispatches": ("term_one", "claude", rows + [self.sub_row("term_one", "ctx_four")]),
            "two live dispatches with records": ("term_x", "claude", [self.sub_row("term_x", "ctx_two"),
                                                                     self.sub_row("term_x", "ctx_three")]),
            "registered role tab": (entry["terminal"], "claude", rows + [self.sub_row(entry["terminal"],
                                                                                      entry["dispatch"])]),
            "no record": ("term_five", "claude", [self.sub_row("term_five", "ctx_five")]),
        }
        for name, (handle, provider, given) in broken.items():
            with self.subTest(broken=name):
                self.assertIsNone(roles.worker_scope(self.project, snapshot, handle, provider, given))
        cases = {
            "main that is not the registry's main": ({"role": "main", "terminal": "term_other", "dispatch": None}, {}),
            "role dispatch that is not the registered one": (
                {"role": "situation", "terminal": entry["terminal"], "dispatch": "ctx_old"}, {}),
            "role terminal that is not the registered one": (
                {"role": "situation", "terminal": "term_other", "dispatch": entry["dispatch"]}, {}),
            "unregistered role": ({"role": "meta", "terminal": "term_meta", "dispatch": "ctx_meta"}, {}),
            "opener worker without a record": ({"role": "worker", "terminal": "term_x", "dispatch": "ctx_gone"}, {}),
            "opener worker is itself": ({"role": "worker", "terminal": "term_six", "dispatch": "ctx_six"}, {}),
            "unknown opener role": ({"role": "boss", "terminal": "term_main", "dispatch": None}, {}),
            "other run": ({"role": "main", "terminal": "term_main", "dispatch": None}, {"run": "run_other"}),
            "other lecture": ({"role": "main", "terminal": "term_main", "dispatch": None}, {"lecture": "other"}),
            "other workspace path": ({"role": "main", "terminal": "term_main", "dispatch": None},
                                     {"worktree_path": str(self.root)}),
        }
        for number, (name, (opener, change)) in enumerate(cases.items()):
            dispatch, handle = f"ctx_six{number}", f"term_six{number}"
            if opener.get("dispatch") == "ctx_six":
                opener = dict(opener, dispatch=dispatch)
            self.sub_opening(dispatch, opener, **change)
            with self.subTest(broken=name):
                self.assertIsNone(roles.worker_scope(self.project, snapshot, handle, "claude",
                                                     [self.sub_row(handle, dispatch)]))

    def test_r152_a_worker_of_an_independent_check_inherits_its_kind_frozen_copy_and_report(self):
        snapshot, entry, rows = self.sub_chain()
        role = {"role": "situation", "terminal": entry["terminal"], "dispatch": entry["dispatch"]}
        self.sub_opening("ctx_check", role, kind="independent", report="work/review/r.md")
        parent = {"role": "worker", "terminal": "term_check", "dispatch": "ctx_check"}
        self.sub_opening("ctx_same", parent, kind="independent", report="work/review/r.md")
        self.sub_opening("ctx_shared", parent)
        self.sub_opening("ctx_report", parent, kind="independent", report="work/review/other.md")
        self.sub_opening("ctx_frozen", parent, kind="independent", report="work/review/r.md", frozen="e" * 64)
        live = [self.sub_row("term_check", "ctx_check")]
        scope = roles.worker_scope(self.project, snapshot, "term_check", "claude", live)
        self.assertEqual((scope["root"], scope["kind"], scope["report"]), ("situation", "independent", "work/review/r.md"))
        scope = roles.worker_scope(self.project, snapshot, "term_same", "claude", [self.sub_row("term_same", "ctx_same")])
        self.assertEqual((scope["kind"], scope["report"]), ("independent", "work/review/r.md"))
        for name in ("shared", "report", "frozen"):
            with self.subTest(child=name):
                handle, dispatch = "term_" + name, "ctx_" + name
                self.assertIsNone(roles.worker_scope(self.project, snapshot, handle, "claude",
                                                     [self.sub_row(handle, dispatch)]))
        # An independent record without its report is no recognised worker.
        self.sub_opening("ctx_bare", role, kind="independent", report=None)
        self.assertIsNone(roles.worker_scope(self.project, snapshot, "term_bare", "claude",
                                             [self.sub_row("term_bare", "ctx_bare")]))

    def test_r05_a_ordinary_worker_scope_and_independent_inheritance(self):
        snapshot, entry, _ = self.sub_chain()
        role = {"role": "situation", "terminal": entry["terminal"], "dispatch": entry["dispatch"]}
        check = self.sub_opening("ctx_check", role, kind="independent", report="work/review/r.md")
        for worker_state in ("ready", "running"):
            with self.subTest(worker_state=worker_state):
                # Match the release state and owned resource of a launcher-started, ordinary Orca worker.
                row = self.sub_row("term_check", "ctx_check", workerState=worker_state,
                                   resource={"releaseState": "not_requested", "releaseRequestedAt": None})
                scope = roles.worker_scope(self.project, snapshot, "term_check", "claude", [row])
                self.assertIsNotNone(scope)
                self.assertEqual((scope["root"], scope["kind"], scope["report"]),
                                 ("situation", "independent", check["report"]))
                with patch.dict(os.environ, {"ORCA_AGENT_LAUNCH_TOKEN": "fixture"}):
                    for registry in (None, snapshot):
                        opener, inherited = roles.opener_of(self.project, registry, "term_check", "claude", [row])
                        self.assertEqual((opener["dispatch"], inherited["kind"], inherited["frozen"], inherited["report"]),
                                         ("ctx_check", "independent", check["frozen"], check["report"]))
                row["resource"]["releaseRequestedAt"] = "2026-11-29T03:20:00Z"
                self.assertIsNone(roles.live_worker_dispatch([row], "term_check", self.worktree))

    def test_r152_main_every_role_and_sub_workers_may_open_workers_of_their_own_task_and_package(self):
        snapshot, entry, rows = self.sub_chain()

        def allowed(role, assignment, *extra, parent=None, package="W01", lecture="work"):
            params = ["--run", self.run_id, "--worktree", "id:" + self.worktree, "--lecture", lecture,
                      "--evidence-package", package, "--spec-file", "x.txt"]
            if parent:
                params += ["--parent", parent]
            operation = ("start_standard_worker.py", params[0], [*params[1:], *extra])
            return roles.allow_operation(self.project, snapshot, role, assignment, self.project, operation)

        self.assertTrue(allowed("main", None))
        self.assertTrue(allowed("main", None, "--kind", "independent", "--built-by", "codex"))
        self.assertTrue(allowed("situation", entry))
        self.assertTrue(allowed("situation", entry, parent=entry["task"]))
        self.assertTrue(allowed("situation", entry, "--kind", "independent", "--target", "work/result.md",
                                "--report", "work/review/r.md", "--built-by", "claude", parent=entry["task"]))
        scope = roles.worker_scope(self.project, snapshot, "term_three", "claude", rows)
        self.assertTrue(allowed("worker", scope))
        self.assertTrue(allowed("worker", scope, parent="task_three"))
        refused = {
            "other parent": ("situation", entry, (), "task_other", "W01", "work"),
            "other parent equals form": ("situation", entry, ("--parent=task_other",), None, "W01", "work"),
            "other package": ("situation", entry, (), entry["task"], "W02", "work"),
            "other lecture": ("situation", entry, (), entry["task"], "W01", "other"),
            "an exclusion": ("situation", entry, ("--exclude-agent", "codex"), entry["task"], "W01", "work"),
            "an exclusion code": ("situation", entry, ("--exclude-code", "independent-check"), entry["task"], "W01",
                                  "work"),
            "a dedicated role": ("situation", entry, ("--evidence-role", "execution"), entry["task"], "W01", "work"),
            "keep open": ("situation", entry, ("--keep-open",), entry["task"], "W01", "work"),
            "from": ("situation", entry, ("--from", "term_main"), entry["task"], "W01", "work"),
            "a role that is not this entry": ("meta", entry, (), entry["task"], "W01", "work"),
            "a role without its entry": ("situation", None, (), entry["task"], "W01", "work"),
            "worker of other task": ("worker", scope, (), "task_two", "W01", "work"),
            "worker without a scope": ("worker", None, (), "task_three", "W01", "work"),
            "worker of an unknown root": ("worker", dict(scope, root=None), (), "task_three", "W01", "work"),
            "unknown role": ("boss", entry, (), entry["task"], "W01", "work"),
        }
        for name, (role, assignment, extra, parent, package, lecture) in refused.items():
            with self.subTest(refused=name):
                self.assertFalse(allowed(role, assignment, *extra, parent=parent, package=package, lecture=lecture))
        # Without a registry a sub-worker opens in the work folder of its own opening record.
        loose = ["--run", self.run_id, "--worktree", "id:" + self.worktree, "--evidence-package", "W01",
                 "--spec-file", "x.txt", "--parent", "task_three", "--lecture"]
        for lecture, expected in (("work", True), ("other", False)):
            with self.subTest(no_registry=lecture):
                operation = ("start_standard_worker.py", loose[0], [*loose[1:], lecture])
                self.assertIs(roles.allow_operation(self.project, None, "worker", scope, self.project, operation),
                              expected)
        # The roles themselves are still opened only by main through the role tool.
        start = ("four_team_roles.py", "start", ["--role", "meta", "--lecture", "work", "--run", self.run_id,
                                                 "--package", "W01", "--output", "work/x/", "--spec-file", "x.txt"])
        self.assertFalse(roles.allow_operation(self.project, snapshot, "situation", entry, self.project, start))
        self.assertFalse(roles.allow_operation(self.project, snapshot, "worker", scope, self.project, start))

    def test_r05_d_reads_equals_options_and_only_checks_an_explicit_parent(self):
        snapshot, entry, _ = self.sub_chain()
        base = (f"--run={self.run_id}", f"--worktree=id:{self.worktree}", "--lecture=work",
                "--evidence-package=W01", "--spec-file=x.txt")
        for extra, expected in (((), True), ((f"--parent={entry['task']}",), True),
                                (("--parent=task_wrong",), False), (("--parent=",), False),
                                ((f"--parent={entry['task']}", "--parent=task_wrong"), False),
                                (("--exclude-agent=codex",), False)):
            with self.subTest(extra=extra):
                command = ("start_standard_worker.py", base[0], [*base[1:], *extra])
                self.assertIs(roles.allow_operation(self.project, snapshot, "situation", entry,
                                                    self.project, command), expected)

    def test_r152_the_real_worker_scope_meets_the_hook_actor(self):
        import four_team_hook as hook

        snapshot, entry, rows = self.sub_chain()
        role = {"role": "situation", "terminal": entry["terminal"], "dispatch": entry["dispatch"]}
        self.sub_opening("ctx_check", role, kind="independent", report="work/review/r.md")
        rows.append(self.sub_row("term_check", "ctx_check"))
        archive = (hook.ENGINE / "archive_worker.py").as_posix()

        def tool(handle, name, data):
            with patch.dict(os.environ, {"ORCA_TERMINAL_HANDLE": handle}):
                return hook.handle({"hook_event_name": "PreToolUse", "cwd": str(self.project), "tool_name": name,
                                    "tool_input": data}, "claude", self.project)

        with patch.object(hook, "_live_terminal", return_value=True), \
                patch.object(hook, "_worker_rows", return_value=rows), \
                patch.object(hook, "_cache_generation", return_value=None), \
                patch.dict(os.environ, {"ORCA_TERMINAL_HANDLE": "term_three", "ORCA_AGENT_LAUNCH_TOKEN": "present"}):
            # Round 4 note: with the real worker_scope a shared and an independent sub-worker can finish while on.
            for handle, dispatch in (("term_three", "ctx_three"), ("term_check", "ctx_check")):
                with self.subTest(finish=handle):
                    command = f'python "{archive}" finish --dispatch {dispatch} --outcome succeeded'
                    self.assertEqual(tool(handle, "Bash", {"command": command}), {})
            # (This fixture keeps the project inside the test state folder, so file writes are refused as
            # protected for every session here; the write range of a scope is the hook's own test.)
            ledger = (hook.ENGINE / "workpacks.py").as_posix()
            denied = tool("term_check", "Bash", {"command": f'python "{ledger}" summary --lecture work'})
            self.assertEqual(denied["hookSpecificOutput"]["permissionDecision"], "deny")
            command = f'python "{archive}" finish --dispatch ctx_nobody --outcome succeeded'
            denied = tool("term_nobody", "Bash", {"command": command})["hookSpecificOutput"]
            self.assertEqual(denied["permissionDecision"], "deny")
            self.assertIn(hook.UNKNOWN_WORKER, denied["permissionDecisionReason"])
            actor, scope = hook._actor(self.project, "term_three", "claude", snapshot, roles)
            self.assertEqual((actor, scope["root"], scope["assignment"], scope["kind"], scope["dispatch"]),
                             ("worker", "situation", snapshot["roles"]["situation"], "shared", "ctx_three"))
            # The hook's own contract check passes the answer, and the launcher rule takes it as the assignment.
            params = ["--run", self.run_id, "--worktree", "id:" + self.worktree, "--lecture", "work",
                      "--evidence-package", "W01", "--spec-file", "x.txt", "--parent", "task_three"]
            self.assertTrue(roles.allow_operation(self.project, snapshot, actor, scope, self.project,
                                                  ("start_standard_worker.py", params[0], params[1:])))
            # A tab whose chain breaks is no recognised worker for the hook either.
            self.assertEqual(hook._actor(self.project, "term_nobody", "claude", snapshot, roles), (None, None))

    def test_k3_an_old_run_adoption_never_widens_the_new_run_creators(self):
        _, snapshot = self.history_only_registry()
        snapshot["history"].append({"status": "adopted", "from": "term_gone", "to": "term_main", "run": "run_test"})
        snapshot["run"] = "run_next"
        self.assertEqual(roles.coordinators(snapshot), {"term_main"})


if __name__ == "__main__":
    unittest.main()
