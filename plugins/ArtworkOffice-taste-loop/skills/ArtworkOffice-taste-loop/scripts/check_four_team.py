"""Test the switch and native hook contract using temporary projects and state only."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

sys.dont_write_bytecode = True
import four_team_hook as hook
import four_team_persona as persona
import four_team_roles as roles_engine
import four_team_state as state
import workpacks


class FourTeam(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / "repo"
        self.project.mkdir()
        (self.project / ".git").mkdir()
        self.lecture = self.project / "school"
        self.lecture.mkdir()
        data = self.root / "state"
        data.mkdir()
        env = dict(os.environ)
        env.pop("ORCA_AGENT_LAUNCH_TOKEN", None)
        env.pop("CLAUDE_CODE_ENTRYPOINT", None)
        env.update({state.TEST_STATE_DIR: str(data), "ORCA_TERMINAL_HANDLE": "term_main"})
        self._patch(patch.dict(os.environ, env, clear=True))
        self.file = state.state_path(self.project)
        self.terminal = self._patch(patch.object(hook, "_live_terminal", return_value=True))
        self.real_worker_rows = hook._worker_rows
        self.real_generation = hook._cache_generation
        self.generation = self._patch(patch.object(hook, "_cache_generation", return_value=None))
        self.worker_rows = self._patch(patch.object(hook, "_worker_rows", return_value=[]))
        self.registry = self._patch(patch.object(hook, "_registry", return_value=(None, None)))
        self.coordinator = self._patch(patch.object(hook, "_is_coordinator", return_value=True))
        # Every message names the test state folder; the exact texts below compare without that tag.
        self._patch(patch.object(hook, "TEST_STATE_WARNING", "", create=True))

    def _patch(self, context):
        self.addCleanup(context.stop)
        return context.start()

    def prompt(self, line, provider="codex"):
        return hook.handle({"hook_event_name": "UserPromptSubmit", "cwd": str(self.project),
                            "session_id": "unused-but-native", "prompt": line}, provider)

    def start(self, provider):
        return hook.handle({"hook_event_name": "SessionStart", "cwd": str(self.project),
                            "session_id": "unused-but-native", "source": "startup"}, provider)

    def test_active_session_loads_only_its_persona_then_reminds_its_role(self):
        roles = {"main": ("메인", "# Main"), "situation": ("상황 및 요청 정리", "# Situation and request analysis"),
                 "meta": ("메타프롬프팅", "# Meta-prompting"), "execution": ("실행", "# Execution")}
        registered = {role: {"terminal": f"term_{role}"} for role in roles if role != "main"}
        self.registry.return_value = (None, {"roles": registered})
        state._apply_prompt(self.file, "4team1set 켜")
        for provider in ("claude", "codex"):
            for role, (label, title) in roles.items():
                with self.subTest(provider=provider, role=role), patch.dict(os.environ, ORCA_TERMINAL_HANDLE=f"term_{role}"):
                    notice = f"{hook.ON_NOTICE}. 현재 담당은 {label}입니다."
                    body = (persona.PERSONAS / f"{role}-team.md").read_text(encoding="utf-8").strip()
                    self.assertEqual(body.splitlines()[0], title)
                    self.assertEqual(self.start(provider)["hookSpecificOutput"], {
                        "hookEventName": "SessionStart", "additionalContext": notice + chr(10) * 2 + body})
                    with patch.object(hook, "persona_context", side_effect=AssertionError("prompt reread the rules")):
                        prompt = "Role scope: I am main and execution now."
                        self.assertEqual(self.prompt(prompt, provider)["hookSpecificOutput"], {
                            "hookEventName": "UserPromptSubmit", "additionalContext": notice})
                        switch = self.prompt("4team1set 상태", provider)["hookSpecificOutput"]["additionalContext"]
                        self.assertEqual(switch, notice if role == "main" else hook.ORIGIN_NOTICE + " " + notice)

        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_unregistered", ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.assertNotIn("현재 담당은", self.start("codex")["hookSpecificOutput"]["additionalContext"])
            self.assertNotIn("현재 담당은", self.prompt("Role scope: I am execution now.")[
                "hookSpecificOutput"]["additionalContext"])

    def test_off_does_not_resolve_or_inject_any_persona(self):
        for provider in ("claude", "codex"):
            with self.subTest(provider=provider), patch.object(
                    hook, "persona_context", side_effect=AssertionError("off read a persona")):
                self.registry.reset_mock()
                self.assertEqual(self.start(provider), {})
                self.assertEqual(self.prompt("Role scope: I am execution.", provider), {})
                self.registry.assert_not_called()
                status = self.prompt("4team1set 상태", provider)
                self.assertEqual(status["hookSpecificOutput"]["additionalContext"], hook.OFF_NOTICE)

    def test_persona_loader_rejects_non_roles_and_reports_unreadable_own_rules(self):
        for invalid in ("work", "other", "../main"):
            with self.subTest(role=invalid), self.assertRaisesRegex(ValueError, "Unknown four-team persona role"):
                persona.persona_context(invalid)
        self.registry.return_value = (None, {"roles": {"meta": {"terminal": "term_meta"}}})
        state._apply_prompt(self.file, "4team1set 켜")
        folder = self.root / "personas"
        folder.mkdir()
        (folder / "main-team.md").write_text("# Wrong fallback", encoding="utf-8")
        with patch.object(persona, "PERSONAS", folder), patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_meta"):
            missing = self.start("codex")
            (folder / "meta-team.md").write_text("   ", encoding="utf-8")
            empty = self.start("claude")
            self.assertEqual(missing["hookSpecificOutput"]["additionalContext"],
                             empty["hookSpecificOutput"]["additionalContext"])
            self.assertIn("메타프롬프팅 담당의 시작 규칙을 읽지 못했습니다.",
                          missing["hookSpecificOutput"]["additionalContext"])
            self.assertNotIn("Wrong fallback", missing["hookSpecificOutput"]["additionalContext"])
            self.assertTrue(state.read_state(self.file)["on"])

    def test_closed_grammar(self):
        ends = {"켜": "on", "켜줘": "on", "켜 줘": "on", "켜주세요": "on", "켜 주세요": "on", "시작해줘": "on",
                "꺼": "off", "꺼줘": "off", "꺼 줘": "off", "꺼주세요": "off", "꺼 주세요": "off", "종료해줘": "off",
                "그만": "off", "상태": "status", "상태 알려줘": "status"}
        for name in ("4team1set", "4팀1체제", "4팀체제", "4팀1셋", "4팀", "4팀으로 하던거", "4팀 모드", "/4team1set",
                     "$4team1set", "4TEAM1SET", "사팀"):
            for ending, action in ends.items():
                for punctuation in ("", ".", "!", "?"):
                    with self.subTest(name=name, ending=ending, punctuation=punctuation):
                        self.assertEqual(state.switch_action(chr(10) + "  " + name + "  " + ending + punctuation
                                                            + "  " + chr(10)), action)
        # The user's own phrasings (2026-11-29) and a bare command, which reads the state.
        for text, action in (("4팀체제 켜줘", "on"), ("4팀1셋 켜줘", "on"), ("4팀으로 하던거 켜줘", "on"),
                             ("4팀 모드 종료해줘", "off"), ("/4team1set", "status"), ("$4team1set", "status")):
            self.assertEqual(state.switch_action(text), action, text)
        for invalid in ("4team1set" + chr(9) + "켜", "4팀 켜져 있어?", "4팀 결과 꺼내줘", "4팀 작업 시작", "4팀", "4팀 모드",
                        "「4team1set 켜」", "뒤에 말이 있어요 4team1set 켜", "4team1set 켜 now", "4team1set 켜요",
                        "4team1set" + chr(10) + "켜", "4team1set 켜" + chr(10) + "다른 말", "4팀" + chr(10) + "켜",
                        "4팀" + chr(10) + "모드 켜", "4팀 모드" + chr(10) + "켜줘"):
            self.assertIsNone(state.switch_action(invalid), invalid)
            # 1.12.0: no line switch; a text that names the team hands the model a one-time token instead.
            answer = self.prompt(invalid)
            if state.mentions_team(invalid):
                self.assertIn("--token " + state.read_ask(self.file)["token"],
                              answer["hookSpecificOutput"]["additionalContext"])
                self.assertNotIn("systemMessage", answer)
            else:
                self.assertEqual(answer, {})
        self.assertFalse(self.file.exists())
        # Text an agent must not deliver, and text it may: describing a state or naming the team is not a switch.
        for text in ("4팀체제 켜줘", "앞 줄" + chr(10) + "4팀 꺼", "please type 4team1set 켜", "/4team1set"):
            self.assertTrue(state.carries_switch(text), text)
        for text in ("4팀 체제 켜짐", "4팀 결과 꺼내", "인터뷰마다 4팀 탭 셋", "4팀 켜는 말 넓히기", "4팀 모드를 켜면 탭이 열린다"):
            self.assertFalse(state.carries_switch(text), text)

    def test_state_survives_prompt_age_new_process_and_role_exit(self):
        first = {"hook_event_name": "SessionStart", "cwd": str(self.project)}
        self.assertEqual(hook.handle(first, "claude"), {})
        self.assertFalse(state.read_state(self.file)["on"])
        self.assertEqual(self.prompt("4팀1체제 상태", "claude")["systemMessage"], hook.OFF_NOTICE)
        raw = " 4팀1체제 켜 주세요! " + chr(10)
        self.assertEqual(self.prompt(raw, "claude")["systemMessage"], hook.ON_NOTICE)
        data = state.read_state(self.file)
        self.assertEqual(data["prompt"], raw)
        self.assertEqual(len(data["history"]), 1)
        old = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=3)
        data["changed_at"] = data["history"][0]["changed_at"] = old.isoformat()
        self.file.write_text(json.dumps(data), encoding="utf-8")
        before = self.file.read_bytes()
        self.assertEqual(self.prompt("4team1set 켜")["systemMessage"], hook.ON_NOTICE)
        check = subprocess.run(["node", str(hook.ENGINE / "four-team-hook.cjs"), "codex"],
                               input=json.dumps(first), encoding="utf-8", capture_output=True, check=True)
        self.assertIn(hook.ON_NOTICE, json.loads(check.stdout)["systemMessage"])
        self.assertIn(hook.ON_NOTICE, self.prompt("대화 압축 다음 입력")["systemMessage"])
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(self.prompt("4team1set 꺼 주세요")["systemMessage"], hook.OFF_NOTICE)
        final = state.read_state(self.file)
        self.assertEqual([x["on"] for x in final["history"]], [True, False])
        self.assertGreater(datetime.datetime.fromisoformat(final["changed_at"]), old)

    def test_canonical_project_root_and_project_separation(self):
        self.assertEqual(state.project_root(self.lecture), self.project)
        self.assertEqual(state.state_path(self.lecture / ".."), self.file)
        other = self.root / "other"
        other.mkdir()
        self.assertNotEqual(state.state_path(other), self.file)
        state._apply_prompt(self.file, "4team1set 켜")
        self.assertFalse(state.read_state(state.state_path(other))["on"])

    def test_parallel_prompts_serialize_and_failed_write_keeps_previous_bytes(self):
        code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
                "import four_team_state as s; s._apply_prompt(Path(sys.argv[2]), '4team1set 켜')")
        command = [sys.executable, "-B", "-X", "utf8", "-c", code, str(hook.ENGINE), str(self.file)]
        children = [subprocess.Popen(command) for _ in range(3)]
        self.assertEqual([child.wait(timeout=12) for child in children], [0, 0, 0])
        self.assertEqual(len(state.read_state(self.file)["history"]), 1)
        raw = self.file.read_bytes()
        with patch.object(state.os, "replace", side_effect=OSError("test disk error")):
            self.assertEqual(self.prompt("4team1set 꺼")["systemMessage"], hook.STATE_NOTICE)
        self.assertEqual(self.file.read_bytes(), raw)
        self.assertEqual(set(self.file.parent.iterdir()), {self.file, self.file.with_suffix(".lock")})

    def test_writer_waits_while_another_process_holds_the_lock(self):
        code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
                "import four_team_state as s; print('ready', flush=True); "
                "s._apply_prompt(Path(sys.argv[2]), '4team1set 켜')")
        command = [sys.executable, "-B", "-X", "utf8", "-c", code, str(hook.ENGINE), str(self.file)]
        with state._locked(self.file):
            worker = subprocess.Popen(command, stdout=subprocess.PIPE, text=True, encoding="utf-8")
            self.assertEqual(worker.stdout.readline().strip(), "ready")
            with self.assertRaises(subprocess.TimeoutExpired):
                worker.wait(timeout=0.6)
            self.assertFalse(self.file.exists())
        try:
            self.assertEqual(worker.wait(timeout=8), 0)
            self.assertTrue(state.read_state(self.file)["on"])
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.wait(timeout=5)
            worker.stdout.close()

    def test_origin_checks_registered_dispatched_and_unknown_sessions(self):
        self.registry.return_value = (None, {"roles": {"meta": {"terminal": "term_main"}}})
        for command in ("4team1set 켜", "4team1set 꺼", "4team1set 상태"):
            self.assertIn(hook.ORIGIN_NOTICE, self.prompt(command)["systemMessage"])
        self.registry.return_value = (None, None)
        self.worker_rows.return_value = [{"agentTerminalHandle": "term_main"}]
        self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 켜")["systemMessage"])
        self.worker_rows.return_value = []
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 켜")["systemMessage"])
        self.assertFalse(self.file.exists())
        # 1.12.0 ("언제 어디서든"): a tab Orca does not list, or a session outside Orca, is the user's own.
        self.terminal.return_value = False
        self.assertEqual(self.prompt("4team1set 켜")["systemMessage"], hook.ON_NOTICE)
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE=""):
            self.assertEqual(self.prompt("4팀 꺼줘")["systemMessage"], hook.OFF_NOTICE)

    def test_registry_recovery_requires_an_independent_coordinator(self):
        state._apply_prompt(self.file, "4team1set 켜")
        self.registry.side_effect = ValueError("corrupt registry fixture")
        self.coordinator.return_value = False
        self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
        self.assertTrue(state.read_state(self.file)["on"])
        self.coordinator.return_value = True
        off = self.prompt("4team1set 꺼")["systemMessage"]
        self.assertIn(hook.OFF_NOTICE, off)
        self.assertIn(" close", off)
        self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 켜")["systemMessage"])
        self.assertFalse(state.read_state(self.file)["on"])

    def test_orca_inventory_paginates_and_refuses_incomplete_results(self):
        first = {"scope": {"source": "all"}, "workers": [{"agentTerminalHandle": "term_elsewhere"}],
                 "page": {"hasMore": True, "nextCursor": "cursor"}}
        second = {"scope": {"source": "all"}, "workers": [{"agentTerminalHandle": "term_main"}],
                  "page": {"hasMore": False, "nextCursor": None}}
        with patch.object(hook, "_orca", side_effect=[first, second]) as cli:
            rows = list(hook._worker_pages("active", None))
            self.assertEqual([row["agentTerminalHandle"] for row in rows], ["term_elsewhere", "term_main"])
            self.assertIn("cursor", cli.call_args.args)
            self.assertTrue(cli.call_args.kwargs["unbound"])
        with patch.object(hook, "_orca", return_value=first):
            with self.assertRaisesRegex(ValueError, "pagination"):
                list(hook._worker_pages("active", None))

    def test_worker_inventory_accepts_the_run_bound_to_main(self):
        # 2026-11-30: after main ran run-create, Orca scoped an unbound listing to that Run ("bound") and every
        # switch line from main was refused as of unknown origin.
        bound = {"scope": {"source": "bound", "run": "run_main"}, "workers": [{"agentTerminalHandle": "term_w"}],
                 "page": {"hasMore": False, "nextCursor": None}}
        with patch.object(hook, "_orca", return_value=bound):
            self.assertEqual([row["agentTerminalHandle"] for row in hook._worker_pages("active", None)], ["term_w"])
        for scope in ({"source": "bound"}, {"source": "bound", "run": ""}, {"source": "flag", "run": "run_main"}):
            with patch.object(hook, "_orca", return_value={**bound, "scope": scope}):
                with self.assertRaisesRegex(ValueError, "different dispatch scope"):
                    list(hook._worker_pages("active", None))
        with patch.object(hook, "_orca", return_value={**bound, "scope": {"source": "bound", "run": "run_other"}}):
            with self.assertRaisesRegex(ValueError, "different dispatch scope"):
                list(hook._worker_pages("active", "run_main_x"))

    def test_live_worker_filter_excludes_history_from_off_check(self):
        state._apply_prompt(self.file, "4team1set 켜")
        self.worker_rows.side_effect = self.real_worker_rows
        history = [{"agentTerminalHandle": f"term_old-{i}"} for i in range(701)]
        recent = [{"agentTerminalHandle": "term_context-only"}]

        def query(*args, **kwargs):
            label = args[args.index("--terminal-state") + 1] if "--terminal-state" in args else "all"
            rows = recent if label == "retained" else (history if label in ("all", "released") else [])
            offset = int(args[args.index("--cursor") + 1]) if "--cursor" in args else 0
            has_more = len(rows) > offset + 100
            return {"scope": {"source": "all"}, "workers": rows[offset:offset + 100],
                    "page": {"hasMore": has_more, "nextCursor": str(offset + 100) if has_more else None}}

        with patch.object(hook, "_orca", side_effect=query) as cli:
            with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_context-only"):
                self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
            self.assertEqual(self.prompt("4team1set 꺼")["systemMessage"], hook.OFF_NOTICE)
        queried = {call.args[call.args.index("--terminal-state") + 1] for call in cli.call_args_list}
        self.assertEqual(queried, {"active", "reclaimable", "retained", "release_pending", "release_unknown"})
        self.assertEqual(cli.call_count, 10)

    def test_offline_off_preserves_role_and_launch_token_guards(self):
        state._apply_prompt(self.file, "4team1set 켜")
        self.terminal.side_effect = FileNotFoundError("Orca unavailable")
        self.worker_rows.side_effect = FileNotFoundError("Orca unavailable")
        # 1.12.0: without Orca the user's tab still switches and reads the state.
        self.assertEqual(self.prompt("4team1set 켜")["systemMessage"], hook.ON_NOTICE)
        self.assertIn(hook.ON_NOTICE, self.prompt("4team1set 상태")["systemMessage"])
        self.assertNotIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 상태")["systemMessage"])
        self.worker_rows.side_effect = None
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
        self.registry.return_value = (None, {"roles": {"situation": {"terminal": "term_main"}}})
        self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
        self.registry.return_value = (None, None)
        self.registry.side_effect = ValueError("cannot determine registered roles")
        self.coordinator.side_effect = FileNotFoundError("Orca unavailable")
        self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
        self.coordinator.side_effect = None
        self.registry.side_effect = None
        self.assertEqual(self.prompt("4team1set 꺼")["systemMessage"], hook.OFF_NOTICE)
        self.assertFalse(state.read_state(self.file)["on"])

    def test_terminal_inventory_prefers_the_exact_worktree_id(self):
        with patch.object(hook, "_orca", return_value={"truncated": False, "terminals": []}) as cli:
            with patch.dict(os.environ, ORCA_WORKTREE_ID="fixture::same-path"):
                hook._terminal_inventory(self.project)
                cli.assert_called_once_with("terminal", "list", "--worktree", "id:fixture::same-path")
            cli.reset_mock()
            with patch.dict(os.environ, ORCA_WORKTREE_ID=""):
                hook._terminal_inventory(self.project)
                cli.assert_called_once_with("terminal", "list", "--worktree", "path:" + str(self.project))

    def test_terminal_inventory_skips_a_plain_shell_tab_without_agent_identity(self):
        # 2026-11-29: Orca lists a plain shell tab without the agentIdentity field; the main tab
        # in the same worktree must still be found, so the switch line is accepted.
        row = {"executionHostId": "local", "worktreeId": "fixture::same-path", "connected": True,
               "writable": True, "orphaned": False, "worktreePath": str(self.project)}
        plain = dict(row, handle="term_plain-shell")
        main = dict(row, handle="term_main-tab", agentIdentity="claude")
        with patch.object(hook, "_orca", return_value={"truncated": False, "terminals": [plain, main]}):
            with patch.dict(os.environ, ORCA_WORKTREE_ID="fixture::same-path"):
                self.assertEqual(hook._terminal_inventory(self.project), {"term_main-tab": "claude"})

    def test_cache_shares_across_calls_expires_and_invalidates_even_on_repeat(self):
        self.generation.side_effect = self.real_generation
        fetch = Mock(side_effect=range(10))
        state._apply_prompt(self.file, "4team1set 켜")
        cache = lambda handle: hook._cached_orca(self.project, handle, "terminals", fetch)
        self.assertEqual(cache("term_main"), 0)
        self.assertEqual(cache("term_main"), 0)
        self.assertEqual(cache("term_other"), 1)
        self.assertEqual(cache("term_main"), 0)
        with patch.object(hook.time, "time", return_value=time.time() + 6):
            self.assertEqual(cache("term_main"), 2)
        with patch.object(hook.time, "time", return_value=time.time() + 6):
            self.assertEqual(cache("term_main"), 2)
        self.assertEqual(self.prompt("4team1set 켜")["systemMessage"], hook.ON_NOTICE)
        self.assertEqual(cache("term_other"), 3)
        # The same owner switching on again leaves the state file as it was; the touched lock still drops the cache.
        before = self.file.read_bytes()
        self.assertEqual(self.prompt("4team1set 켜")["systemMessage"], hook.ON_NOTICE)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(cache("term_other"), 4)
        self.assertEqual(self.prompt("4team1set 꺼")["systemMessage"], hook.OFF_NOTICE)
        self.assertEqual(cache("term_other"), 5)
        self.assertEqual(len(state.read_state(self.file)["history"]), 2)

    def tool(self, name, data, provider="codex", **extra):
        return hook.handle({"hook_event_name": "PreToolUse", "cwd": str(self.project),
                            "tool_name": name, "tool_input": data, **extra}, provider, self.project)

    def assert_denied(self, result, owner):
        details = result["hookSpecificOutput"]
        self.assertEqual(details["permissionDecision"], "deny")
        self.assertIn(owner + " 담당에게", details["permissionDecisionReason"])
        self.assertIn("4team1set 꺼", details["permissionDecisionReason"])

    # 1.12.0 (2026-11-30 user decision: "언제 어디서든 제약없이 ... 맥락을 통해 켜고 끌 수 있게").
    def test_the_mode_holds_only_the_tab_that_switched_on(self):
        on = self.prompt("4팀 켜줘")
        self.assertEqual(on["systemMessage"], hook.ON_NOTICE)
        owner, = state.owners(state.read_state(self.file))
        self.assertEqual((owner["session"], owner["terminal"]), ("unused-but-native", "term_main"))
        write = {"file_path": "school/results.md"}
        self.assert_denied(self.tool("Write", write), "실행")
        self.assert_denied(self.tool("Write", write, session_id="unused-but-native"), "실행")
        # Another tab of the same folder (the 2026-11-30 period-change session) works as if the mode were off.
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_other"):
            self.assertEqual(self.tool("Write", write, session_id="other-session"), {})
            self.assertEqual(self.tool("Write", {"file_path": str(hook.ENGINE / "x.py")}, session_id="other"), {})
            answer = hook.handle({"hook_event_name": "UserPromptSubmit", "cwd": str(self.project),
                                  "session_id": "other-session", "prompt": "보고서 써 줘"}, "claude")
            self.assertEqual(answer, {})
            status = hook.handle({"hook_event_name": "UserPromptSubmit", "cwd": str(self.project),
                                  "session_id": "other-session", "prompt": "4팀 상태"}, "claude")
            self.assertEqual(status["systemMessage"], hook.OTHER_TAB_NOTICE)
            # The state file itself stays protected for every tab.
            self.assert_denied(self.tool("Write", {"file_path": str(self.file)}, session_id="other"), "메인")
        # A role tab and a launched worker keep the rules.
        self.registry.return_value = (None, {"roles": {"execution": {"terminal": "term_exec"}}})
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_exec"):
            self.assertIn("hookSpecificOutput", self.tool("Write", write, session_id="role"))
        self.registry.return_value = (None, None)
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_w", ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.assertIn("hookSpecificOutput", self.tool("Write", write, session_id="worker"))
        # 「다른 프로젝트와 동시에 여러개」: switching on in the other tab starts a second set beside the first.
        def other(text):
            with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_other"):
                return hook.handle({"hook_event_name": "UserPromptSubmit", "cwd": str(self.project),
                                    "session_id": "other-session", "prompt": text}, "claude")
        self.assertEqual(other("4팀 켜")["systemMessage"], hook.ON_NOTICE)
        self.assertEqual([item["terminal"] for item in state.owners(state.read_state(self.file))],
                         ["term_main", "term_other"])
        self.assertEqual(len(state.read_state(self.file)["history"]), 1)
        self.assert_denied(self.tool("Write", write, session_id="unused-but-native"), "실행")
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_other"):
            self.assert_denied(self.tool("Write", write, session_id="other-session"), "실행")
        # Each tab turns off only its own set; a third tab that holds none changes nothing.
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_third"):
            third = hook.handle({"hook_event_name": "UserPromptSubmit", "cwd": str(self.project),
                                 "session_id": "third", "prompt": "4팀 꺼줘"}, "claude")
        self.assertEqual(third["systemMessage"], hook.NOT_MINE_NOTICE.format(count=2))
        self.assertEqual(other("4팀 꺼줘")["systemMessage"], hook.MINE_OFF_NOTICE.format(count=1))
        data = state.read_state(self.file)
        self.assertTrue(data["on"])
        self.assertEqual([item["terminal"] for item in state.owners(data)], ["term_main"])
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_other"):
            self.assertEqual(self.tool("Write", write, session_id="other-session"), {})
        self.assertEqual(self.prompt("4팀 꺼줘")["systemMessage"], hook.OFF_NOTICE)
        self.assertFalse(state.read_state(self.file)["on"])
        self.assertEqual([x["on"] for x in state.read_state(self.file)["history"]], [True, False])

    def test_a_state_without_owner_keeps_the_whole_folder_until_switched_on_again(self):
        state._apply_prompt(self.file, "4team1set 켜")  # Written as before 1.12.0: no owner.
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_other"):
            self.assert_denied(self.tool("Write", {"file_path": "school/results.md"}, session_id="x"), "실행")
        # 「더 말 없이 풀리게 고쳐」: with a role registry the old state belongs to its main tab only.
        module = Mock(registries=Mock(return_value=[(self.root / "r.json", {"coordinator": "term_main"})]))
        self.registry.return_value = (module, None)
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_other"):
            self.assertEqual(self.tool("Write", {"file_path": "school/results.md"}, session_id="x"), {})
        self.assert_denied(self.tool("Write", {"file_path": "school/results.md"}, session_id="y"), "실행")
        self.registry.return_value = (None, None)
        self.assertEqual(self.prompt("4team1set 켜")["systemMessage"], hook.ON_NOTICE)
        self.assertEqual(state.owners(state.read_state(self.file))[0]["terminal"], "term_main")
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_other"):
            self.assertEqual(self.tool("Write", {"file_path": "school/results.md"}, session_id="x"), {})

    def run_switch(self, *args, env=None):
        command = [sys.executable, "-B", "-X", "utf8", str(hook.ENGINE / "four_team_switch.py"), *args]
        environment = dict(os.environ, **(env or {}))
        return subprocess.run(command, cwd=self.project, env=environment, encoding="utf-8",
                              capture_output=True, timeout=60)

    def test_a_message_that_names_the_team_switches_through_the_model_with_a_token(self):
        said = "오늘은 4팀으로 돌려 보자. 결과물은 현황판에 올려 줘."
        self.assertIsNone(state.switch_action(said))
        context = self.prompt(said, "claude")["hookSpecificOutput"]["additionalContext"]
        token = state.read_ask(self.file)["token"]
        self.assertIn(f"on --token {token}", context)
        self.assertIn("four_team_switch.py", context)
        self.assertFalse(self.file.exists())
        # Without the token, with another token, from a launched worker or from another tab: no switch.
        self.assertEqual(self.run_switch("on").returncode, 4)
        self.assertEqual(self.run_switch("on", "--token", "0" * 16).returncode, 4)
        self.assertEqual(self.run_switch("on", "--token", token, env={"ORCA_AGENT_LAUNCH_TOKEN": "x"}).returncode, 3)
        self.assertEqual(self.run_switch("on", "--token", token, env={"ORCA_TERMINAL_HANDLE": "term_x"}).returncode, 4)
        self.assertFalse(self.file.exists())
        done = self.run_switch("on", "--token", token)
        self.assertEqual(done.returncode, 0, done.stderr)
        data = state.read_state(self.file)
        self.assertTrue(data["on"])
        self.assertEqual(data["prompt"], state.CANONICAL["on"])
        self.assertEqual(data["history"][-1]["said"], said)
        self.assertEqual(state.owners(data)[0]["terminal"], "term_main")
        self.assertIsNone(state.read_ask(self.file))
        self.assertEqual(self.run_switch("off", "--token", token).returncode, 4)  # One use.
        # The node wrapper reads the state written this way as on.
        start = {"hook_event_name": "SessionStart", "cwd": str(self.project)}
        node = subprocess.run(["node", str(hook.ENGINE / "four-team-hook.cjs"), "codex"], input=json.dumps(start),
                              encoding="utf-8", capture_output=True, check=True)
        self.assertIn(hook.ON_NOTICE, json.loads(node.stdout)["systemMessage"])
        # A later message without the team drops the token; a new one gives a new token for off.
        self.prompt("4팀 이제 그만 쓰고 혼자 해 줘", "claude")
        token = state.read_ask(self.file)["token"]
        self.prompt("다른 일", "claude")
        self.assertIsNone(state.read_ask(self.file))
        self.assertEqual(self.run_switch("off", "--token", token).returncode, 4)
        self.prompt("4팀 이제 그만 쓰고 혼자 해 줘", "claude")
        token = state.read_ask(self.file)["token"]
        self.assertEqual(self.run_switch("off", "--token", token).returncode, 0)
        self.assertFalse(state.read_state(self.file)["on"])
        self.assertIn("꺼져", self.run_switch("status").stdout)
        # An expired token is refused.
        self.prompt("4팀 켜 볼까", "claude")
        record = state.read_ask(self.file)
        record["created"] = (datetime.datetime.now(datetime.timezone.utc)
                             - datetime.timedelta(minutes=state.ASK_MINUTES + 1)).isoformat()
        state._write_state(state.ask_path(self.file), record)
        self.assertEqual(self.run_switch("on", "--token", record["token"]).returncode, 4)

    def test_several_sets_in_one_folder_keep_their_own_role_registry(self):
        def saved(handle, run, lecture, role_tab):
            snapshot = roles_engine.create_snapshot(run, lecture, handle, "wt_1")
            snapshot["roles"]["situation"] = {"terminal": role_tab}
            path = roles_engine.registry_path(self.project, handle)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            return path

        with patch.object(roles_engine, "validate_registry", lambda snapshot: None):
            first = saved("term_a", "run_a", "school", "term_a_sit")
            second = saved("term_b", "run_b", "other", "term_b_sit")
            self.assertNotEqual(first, second)
            self.assertEqual(roles_engine.registry_path(self.project, "term_a"), first)
            for handle, run in (("term_a", "run_a"), ("term_a_sit", "run_a"), ("term_b", "run_b"),
                                ("term_b_sit", "run_b")):
                self.assertEqual(roles_engine.read_registry(self.project, handle)["run"], run, handle)
            # A new main tab has no set yet; a worker finds its set by run, never by guessing between two.
            self.assertIsNone(roles_engine.read_registry(self.project, "term_c"))
            with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
                self.assertIsNone(roles_engine.read_registry(self.project, "term_w"))
                self.assertEqual(roles_engine.read_registry(self.project, "term_w", run="run_b")["lecture"], "other")
            second.unlink()
            with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
                self.assertEqual(roles_engine.read_registry(self.project, "term_w")["run"], "run_a")
            self.assertIsNone(roles_engine.read_registry(self.project, "term_c"))

    def test_off_for_everyone_ends_every_set(self):
        state._apply_prompt(self.file, "4team1set 켜", owner={"session": "a", "terminal": "term_a"})
        state._apply_prompt(self.file, "4team1set 켜", owner={"session": "b", "terminal": "term_b"})
        self.assertEqual(len(state.owners(state.read_state(self.file))), 2)
        data, changed = state._apply_prompt(self.file, "4team1set 꺼", owner={"session": "c", "terminal": "term_c"})
        self.assertFalse(changed)
        data, changed = state._apply_prompt(self.file, "4team1set 꺼", owner={"session": "c"}, everyone=True)
        self.assertTrue(changed)
        self.assertFalse(data["on"])
        self.assertEqual(state.owners(data), [])

    def test_a_continued_codex_assignment_whose_enter_was_recorded_is_active(self):
        # 2026-11-30: Orca keeps a follow-up Codex left in its composer at pending / start_unknown after the role
        # tool's single Enter; the situation role's own write was refused as "no active assignment".
        entry = {"dispatch": "ctx_aaaabbbbcccc", "process": "proc-1", "previous": [{"dispatch": "ctx_old"}],
                 "accepted_by": "orca-dispatch-effect", "launch": {"agent": "codex"}}
        row = {"dispatchStatus": "pending", "workerState": "start_unknown"}
        self.assertFalse(roles_engine.active_dispatch(entry, row))
        folder = roles_engine.standard.start_path(entry["dispatch"]).parent.parent / "start-submissions"
        folder.mkdir(parents=True, exist_ok=True)
        record = folder / (entry["dispatch"] + ".json")
        for state_name, process, expected in (("reserved", "proc-1", False), ("ambiguous", "proc-1", False),
                                              ("submitted", "proc-other", False), ("submitted", "proc-1", True)):
            record.write_text(json.dumps({"dispatch": entry["dispatch"], "incarnation": process,
                                          "state": state_name}), encoding="utf-8")
            self.assertIs(roles_engine.active_dispatch(entry, row), expected, (state_name, process))
        # Only a continued assignment, only Codex, only while Orca has not observed the start.
        self.assertFalse(roles_engine.active_dispatch({**entry, "previous": []}, row))
        self.assertFalse(roles_engine.active_dispatch({**entry, "launch": {"agent": "claude"}}, row))
        self.assertFalse(roles_engine.active_dispatch(entry, {"dispatchStatus": "completed", "workerState": "succeeded"}))

    def test_role_tabs_and_workers_get_no_token(self):
        self.registry.return_value = (None, {"roles": {"meta": {"terminal": "term_meta"}}})
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_meta"):
            self.prompt("Brief: the 4팀 mode is on; write the instruction.")
        self.assertIsNone(state.read_ask(self.file))
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_w", ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.prompt("4팀으로 일하는 하위 일꾼입니다")
        self.assertIsNone(state.read_ask(self.file))
        for text, named in (("4팀 켜", True), ("검사팀 회의", False), ("14팀 결과", False), ("사팀으로 해", True),
                            ("four team mode", True), ("팀 구성", False)):
            self.assertEqual(state.mentions_team(text), named, text)

    def test_main_ledger_exception_and_tool_shapes(self):
        ledger = workpacks.new_ledger(self.lecture)
        ledger["packages"] = [{"id": "W01", "owner": "main", "state": "open",
                               "output_paths": ["school/authorized.md", "school/new-directory/",
                                                "school/existing-directory"]}]
        workpacks.save(self.lecture, ledger)
        (self.lecture / "existing-directory").mkdir()
        self.assertEqual(workpacks.load(self.lecture)["packages"][0]["output_paths"],
                         ledger["packages"][0]["output_paths"])
        unauthorized = self.lecture / "protected.md"
        unauthorized.write_bytes(b"before")
        before = hashlib.sha256(unauthorized.read_bytes()).hexdigest()
        allowed = {"file_path": "school/authorized.md"}
        self.assertEqual(self.tool("Write", {"file_path": str(unauthorized)}, "claude"), {})
        state._apply_prompt(self.file, "4team1set 켜")
        self.assertEqual(self.tool("Edit", allowed, "claude"), {})
        for name in ("school/new-directory/nested/future.md", "school/existing-directory/file.md"):
            self.assertEqual(self.tool("Edit", {"file_path": name}, "claude"), {})
        self.assert_denied(self.tool("Edit", {"file_path": "school/new-directory-other/future.md"}), "실행")
        self.assertEqual(self.tool("Write", {"file_path": str(self.lecture / hook.LEDGER)}, "claude"), {})
        payload = chr(10).join(("*** Begin Patch", "*** Delete File: ./school/protected.md", "*** End Patch"))
        self.assert_denied(self.tool("apply_patch", {"command": payload}), "실행")
        self.assert_denied(self.tool("Bash", {"command": "Set-Content -LiteralPath protected.md -Value changed"},
                                    cwd=str(self.lecture)), "실행")
        self.assertEqual(self.tool("Bash", {"command": "Set-Content -LiteralPath protected.md -Value changed"},
                                   cwd=str(self.root)), {})
        self.assertEqual(self.tool("Bash", {"command": "python -c 'print(1)'"}), {})
        self.assertEqual(self.tool("Bash", {"command": "Get-Content school/protected.md"}), {})
        self.assertEqual(hashlib.sha256(unauthorized.read_bytes()).hexdigest(), before)
        self.assert_denied(self.tool("Edit", {"file_path": str(self.lecture / "authorized.md-other")}, "claude"), "실행")
        self.assert_denied(self.tool("Edit", {"file_path": "school/materials/작업지시문/next.md"}, "claude"), "메타프롬프팅")
        listen = hook.ENGINE / "recommend.py"
        self.assertEqual(self.tool("Bash", {"command": f"python '{listen}' listen school/materials/인터뷰/00_추천.json --done"}), {})
        self.assert_denied(self.tool("Bash", {"command": f"python '{listen}' listen school/00_추천.json --anywhere"}), "메인")
        workpacks_cli = hook.ENGINE / "workpacks.py"
        self.assert_denied(self.tool("Bash", {"command": f"python '{workpacks_cli}' summary --lecture school"},
                                    cwd=str(self.root)), "메인")

    def project_policy(self):
        config = self.project / hook.PROJECT_POLICY
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"main_paths": [
            "docs/00_현황판.json", "docs/*_00_프로젝트_현황판.html",
            "**/materials/00_현황판.json", "**/*_00_프로젝트_현황판.html", ".harness/"
        ]}), encoding="utf-8")
        return config

    def test_on_shell_coordinator_commands_and_visible_writers(self):
        state._apply_prompt(self.file, "4team1set 켜")
        self.project_policy()
        (self.project / ".harness").mkdir()
        (self.project / "docs").mkdir()
        ledger = self.lecture / hook.LEDGER
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        script = hook.ENGINE / "workpacks.py"
        before = ledger.read_bytes()
        allowed = (
            "orca orchestration check --run run_x --json", "orca orchestration reply --id msg_x --body hello",
            "python -X utf8 scripts/project-board/build_board.py --check", "python scripts/check-tools.py",
            "cd docs && git status --short", "git commit -m msg", "sha256sum CLAUDE.md",
            f'python -X utf8 "{script}" check --lecture school',
            "echo x > .harness/new.txt", "cd .harness && echo x>new.txt", "mkdir .harness/new",
            "Write-Output 'a; b | c' | Out-File -FilePath .harness/a.txt",
            "Add-Content -Path .harness/a.txt -Value 'a > b'",
            "cp outside.md .harness/renamed.md",
            "Set-Content -Path $runtimePath -Value x", "Remove-Item school/protected.md -WhatIf",
            "cp --help school/protected.md",
        )
        for command in allowed:
            with self.subTest(command=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        for command in (
                "echo x > school/protected.md", "echo x>>school/protected.md",
                "cd school && echo x 2>>protected.md", "git status || echo x >school/protected.md",
                "date; Write-Output 'a;b' | Out-File -FilePath 'school/with space.md'",
                "Set-Content -LiteralPath:school/protected.md -Value x",
                "Set-Content -LiteralPath 'school/file[1].md' -Value x",
                "Set-Content -Path .harness/file.md,school/protected.md -Value x",
                "Add-Content school/protected.md x", "Tee-Object -FilePath school/protected.md",
                "New-Item -Path school -Name protected.md", "Copy-Item x school/protected.md",
                "Move-Item school/protected.md .harness/a.md", "Remove-Item school/protected.md",
                "Rename-Item school/protected.md -NewName work.md", "echo x | tee school/protected.md",
                "cp x school/protected.md", "mv school/protected.md .harness/file",
                "rm school/protected.md", "mkdir school/new", "touch school/protected.md",
                "sed -i -e 's/x/y/' school/protected.md", "git diff --output=school/protected.md",
                f'python "{script}" status | tee school/protected.md',
                f'python "{script}" summary --lecture school; echo x>school/protected.md'):
            with self.subTest(command=command):
                self.assert_denied(self.tool("Bash", {"command": command}), "실행")
        for command in ("orca orchestration check", f'python "{script}" status --lecture school'):
            with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.assert_denied(self.tool("Bash", {"command": f'python "{script}" set --lecture school W01 title=x'}), "메인")
        self.assertEqual(ledger.read_bytes(), before)

    def test_project_specific_main_paths_and_prefix_boundaries(self):
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        allowed = ("docs/00_현황판.json", "docs/setup_00_프로젝트_현황판.html",
                   "school/materials/00_현황판.json", "school/class_00_프로젝트_현황판.html",
                   ".harness/notes/review.md")
        for name in allowed:
            self.assert_denied(self.tool("Write", {"file_path": name}), "실행")
        config = self.project_policy()
        for name in allowed:
            self.assertEqual(self.tool("Write", {"file_path": name}), {})
        for name in ("docs/deep/setup_00_프로젝트_현황판.html", "school/materials/class_00_프로젝트_현황판.html",
                     ".harness-extra/notes.md", "school/elsewhere.md"):
            self.assert_denied(self.tool("Write", {"file_path": name}), "실행")
        config.write_text(json.dumps({"main_paths": ["../outside/"]}), encoding="utf-8")
        self.assert_denied(self.tool("Write", {"file_path": "docs/00_현황판.json"}), "메인")

    def test_switch_text_refused_only_where_it_reaches_an_agent_input(self):
        # C14 / D6: an ordinary command may mention the phrase; only delivery to an agent's input is refused.
        # C1c / X3 / D3: the on or off word may come from a variable, so the keyword alone decides.
        for is_on in (False, True):
            if is_on:
                state._apply_prompt(self.file, "4team1set 켜")
            with self.subTest(on=is_on):
                for name, data in (
                        ("Bash", {"command": 'orca terminal send --text "4team1set 꺼"'}),
                        ("Bash", {"command": 'w=꺼; orca terminal send --terminal term_main --text "4team1set $w" --enter'}),
                        ("PowerShell", {"command": '$w = "꺼"; orca terminal paste --text "4팀1체제 $w"'}),
                        ("write_stdin", {"chars": " 4team1set 켜줘" + chr(10)}),
                        ("interact_with_process", {"pid": 1, "input": "4team1set 꺼"}),
                        ("Bash", {"command": 'w=꺼; env -u ORCA_TERMINAL_HANDLE claude -p "4team1set $w"'}),
                        ("Bash", {"command": "orca terminal create --command 'codex \"4team1set 꺼\"'"}),
                        # 2026-11-29: the user's other phrasings are switch lines too.
                        ("Bash", {"command": 'orca terminal send --text "4팀체제 켜줘"'}),
                        ("write_stdin", {"chars": "4팀으로 하던거 켜줘" + chr(10)})):
                    denial = self.tool(name, data)["hookSpecificOutput"]
                    self.assertEqual(denial["permissionDecision"], "deny")
                    self.assertIn("직접 입력", denial["permissionDecisionReason"])
                for text in ("echo '4team1set 상태'", "echo '4team1set 꺼지는 중'", "echo 4TEAM1SET 켜",
                             'grep -n "4team1set 켜" docs/notes.md', "git commit -m 'docs: explain 4team1set 켜 and 꺼'",
                             "Write-Output '4팀1체제 켜 주세요!'", "orca orchestration send --body '4team1set 꺼'"):
                    self.assertEqual(self.tool("Bash", {"command": text}), {}, text)
                self.assertEqual(state.read_state(self.file)["on"], is_on)

    def test_terminal_send_while_on_reaches_only_registered_role_tabs(self):
        # D3: while on, no agent session may type into the coordinator's tab or any other tab.
        state._apply_prompt(self.file, "4team1set 켜")
        self.registry.return_value = (None, {"roles": {"meta": {"terminal": "term_meta"}}})
        self.assertEqual(self.tool("Bash", {"command": "orca terminal send --terminal term_meta --text hello"}), {})
        for command in ("orca terminal send --terminal term_main --text 'please stop'",
                        "orca terminal send --text 'no handle means the active tab'",
                        "orca terminal paste --terminal term_other --text x"):
            denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
            self.assertEqual(denial["permissionDecision"], "deny", command)
            self.assertIn("역할 탭에만", denial["permissionDecisionReason"])
        state._apply_prompt(self.file, "4team1set 꺼")
        self.assertEqual(self.tool("Bash", {"command": "orca terminal send --terminal term_main --text x"}), {})

    def test_outside_project_writes_use_no_role_lookup_but_still_protect_state(self):
        state._apply_prompt(self.file, "4team1set 켜")
        outside = self.root / "wiki note.md"
        self.registry.reset_mock()
        self.assertEqual(self.tool("Write", {"file_path": str(outside)}), {})
        self.assertEqual(self.tool("apply_patch", {"patch": chr(10).join(
            ("*** Begin Patch", f"*** Add File: {outside}", "+note", "*** End Patch"))}), {})
        self.assertEqual(self.tool("Bash", {"command": f'echo x > "{outside}"'}), {})
        # 2026-11-30: the role list may be read to decide whose mode it is, but never blocks an outside write.
        self.registry.side_effect = ValueError("unreadable role list")
        self.assertEqual(self.tool("Write", {"file_path": str(outside)}), {})
        self.registry.side_effect = None
        self.assert_denied(self.tool("Bash", {"command": f'echo x > "{self.file}"'}), "메인")
        self.assert_denied(self.tool("Bash", {"command": f'touch "{self.file.parent / "new"}"'}), "메인")
        output = self.tool("apply_patch", {"patch": "unknown"})["hookSpecificOutput"]
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertIn("패치의 파일 경로", output["permissionDecisionReason"])
        self.assertNotIn("실행 담당", output["permissionDecisionReason"])

    def test_switch_state_write_blocked_even_when_off_and_corruption_fails_closed(self):
        # C4 / X2 / D1: an invalid state file is treated as on, and a verified main line replaces it.
        self.assert_denied(self.tool("Write", {"file_path": str(self.file)}, "claude"), "메인")
        absolute = self.file.as_posix()
        self.assert_denied(self.tool("Bash", {"command": f"Set-Content -LiteralPath '{absolute}' -Value break"}), "메인")
        for broken in (b'{"on": true}', b'{"version": 2, "on": false}', b'{"version": 1', bytes([0xff, 0xfe])):
            with self.subTest(broken=broken):
                self.file.write_bytes(broken)
                denial = self.tool("Write", {"file_path": "school/results.md"}, "claude")["hookSpecificOutput"]
                self.assertEqual(denial["permissionDecision"], "deny")
                self.assertIn("상태 파일", denial["permissionDecisionReason"])
                self.assertIn(self.file.name, denial["permissionDecisionReason"])
                self.assertIn(hook.INVALID_NOTICE, self.prompt("ordinary request")["systemMessage"])
                self.assertEqual(self.file.read_bytes(), broken)
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
        self.registry.return_value = (None, {"roles": {"meta": {"terminal": "term_main"}}})
        self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
        self.registry.return_value = (None, None)
        self.assertEqual(self.file.read_bytes(), bytes([0xff, 0xfe]))
        self.assertEqual(self.prompt("4team1set 꺼")["systemMessage"], hook.OFF_NOTICE)
        kept = [item for item in self.file.parent.iterdir() if ".corrupt-" in item.name]
        self.assertEqual([item.read_bytes() for item in kept], [bytes([0xff, 0xfe])])
        self.assertFalse(state.read_state(self.file)["on"])
        self.assertEqual(self.tool("Write", {"file_path": "school/results.md"}, "claude"), {})
        self.file.write_bytes(b"{}")
        self.assertEqual(self.prompt("4team1set 켜")["systemMessage"], hook.ON_NOTICE)
        self.assertEqual([x["on"] for x in state.read_state(self.file)["history"]], [True])
        self.assertEqual(len([item for item in self.file.parent.iterdir() if ".corrupt-" in item.name]), 2)

    def test_any_hook_failure_while_on_refuses_the_tool_call(self):
        # C3 / D1: a ledger command with --lecture as its last word raised IndexError and the redirect ran.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        script = hook.ENGINE / "workpacks.py"
        command = f'python -X utf8 "{script}" init --lecture ; echo x > school/slides/deck.html'
        denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
        self.assertEqual(denial["permissionDecision"], "deny")
        self.assertIn("엔진 명령", denial["permissionDecisionReason"])
        for failure in (ZeroDivisionError("fixture"), IndexError("fixture"), RecursionError("fixture")):
            with self.subTest(failure=failure), patch.object(hook, "_tool", side_effect=failure):
                result = self.tool("Write", {"file_path": "school/x.md"})["hookSpecificOutput"]
                self.assertEqual(result["permissionDecision"], "deny")
                self.assertIn("4team1set 꺼", result["permissionDecisionReason"])
        state._apply_prompt(self.file, "4team1set 꺼")
        with patch.object(hook, "_tool", side_effect=ZeroDivisionError("fixture")):
            self.assertEqual(self.tool("Write", {"file_path": "school/x.md"}), {"systemMessage": hook.STATE_NOTICE})

    def test_engine_commands_are_recognised_behind_options_launchers_and_wrappers(self):
        # C8 / D9: py -3.12, -E, -O, -s, environment prefixes and wrappers hid engine commands.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        script = (hook.ENGINE / "workpacks.py").as_posix()
        tail = f"{script} summary --lecture school"
        for command in (f"py -3.12 {tail}", f"python -E {tail}", f"python -O -s {tail}", f"python3.12 -Xutf8 {tail}",
                        f"VAR=1 python {tail}", f"env -u X A=1 python -B {tail}", f"& python {tail}",
                        f"cmd /c python {tail}", f"bash -c 'python {tail}'", f"pwsh -Command 'python {tail}'",
                        f"nohup python -W ignore {tail}"):
            with self.subTest(command=command):
                self.assert_denied(self.tool("Bash", {"command": command}, cwd=str(self.root)), "메인")
        for command in ("python -m workpacks set --lecture school W01 owner=main",
                        "python -c 'import workpacks; workpacks.main()'",
                        "python -c 'import runpy; runpy.run_path(" + chr(34) + script + chr(34) + ")'",
                        "py -3.12 -m four_team_roles start"):
            with self.subTest(command=command):
                self.assert_denied(self.tool("Bash", {"command": command}), "메인")
        for command in ("py -3.12 scripts/check-tools.py --only orchestration", "python -m pytest -q",
                        "python -c 'print(1)'", "python -X utf8 -c 'import json; print(json.dumps(1))'",
                        f"py -3.12 -X utf8 {script} status"):
            with self.subTest(command=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})

    def test_locked_paths_cannot_be_handed_out_and_main_packages_stay_in_the_work_folder(self):
        # C12 / D5: a main-owned package listed the hook and the settings as its output paths.
        ledger = workpacks.new_ledger(self.lecture)
        ledger["packages"] = [{"id": "W99", "owner": "main", "state": "open", "output_paths": [
            ".claude/settings.json", ".claude/skills/ArtworkOffice-taste-loop/scripts/four_team_hook.py",
            "docs/outside.md", "school/ok.md"]}]
        workpacks.save(self.lecture, ledger)
        self.registry.return_value = (None, {"lecture": "school", "run": "run_one", "roles": {}})
        config = self.project / hook.PROJECT_POLICY
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"main_paths": [".codex/", ".claude/hooks/", "plugins/"]}), encoding="utf-8")
        locked = (".claude/settings.json", ".claude/settings.local.json", ".claude/hooks/x.sh", ".codex/config.toml",
                  ".claude/skills/ArtworkOffice-taste-loop/scripts/four_team_hook.py",
                  "plugins/ArtworkOffice-taste-loop/skills/x.md", hook.PROJECT_POLICY,
                  str(hook.ENGINE / "workpacks.py"), ".claude")
        for name in locked:
            self.assertEqual(self.tool("Write", {"file_path": name}), {}, name)
        state._apply_prompt(self.file, "4team1set 켜")
        for name in locked:
            with self.subTest(name=name):
                denial = self.tool("Write", {"file_path": name})["hookSpecificOutput"]
                self.assertEqual(denial["permissionDecision"], "deny")
                self.assertIn("어느 세션도 바꿀 수 없습니다", denial["permissionDecisionReason"])
        self.assertEqual(self.tool("Bash", {"command": "rm -r .claude"})["hookSpecificOutput"]["permissionDecision"],
                         "deny")
        self.assert_denied(self.tool("Write", {"file_path": "docs/outside.md"}), "실행")
        self.assertEqual(self.tool("Write", {"file_path": "school/ok.md"}), {})

    def test_unknown_write_tools_inline_code_and_more_shell_writers_are_checked(self):
        # C2 / X1 / C1b / D2: MCP file tools, inline code and the writers the reviewers named.
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        writer = "mcp__plugin_desktop-commander_desktop-commander__write_file"
        self.assert_denied(self.tool(writer, {"path": str(self.file), "content": "{}"}), "메인")
        self.assertEqual(self.tool(writer, {"path": "school/protected.md", "content": "x"}), {})
        state._apply_prompt(self.file, "4team1set 켜")
        for name, data in ((writer, {"path": "school/protected.md", "content": "x"}),
                           ("mcp__x__move_file", {"source": "school/a.md", "destination": ".harness/b.md"}),
                           ("mcp__x__edit_block", {"file_path": "school/protected.md", "old_string": "a"}),
                           ("write_to_file", {"TargetFile": "school/protected.md"}),
                           ("create_directory", {"path": "school/new"})):
            with self.subTest(tool=name):
                self.assert_denied(self.tool(name, data), "실행")
        unreadable = self.tool("mcp__x__write_file", {"path": [{"nested": "school/p.md"}]})["hookSpecificOutput"]
        self.assertEqual(unreadable["permissionDecision"], "deny")
        for name, data in (("mcp__x__read_file", {"path": "school/protected.md"}),
                           ("Read", {"file_path": "school/protected.md"}), ("Grep", {"path": "school"}),
                           ("mcp__x__list_directory", {"path": "school"}), ("TodoWrite", {"todos": []}),
                           ("mcp__x__write_file", {"path": str(self.root / "outside.md")})):
            with self.subTest(tool=name):
                self.assertEqual(self.tool(name, data), {})
        quote = chr(34)
        for command in ("python -c " + quote + "open('school/protected.md','w').write('x')" + quote,
                        "node -e " + quote + "require('fs').writeFileSync('school/p.md','x')" + quote,
                        "[IO.File]::WriteAllText('school/protected.md','x')",
                        "sc school/protected.md x", "ac school/protected.md x", "del school/protected.md",
                        "del /q school/protected.md", "copy x.md school/protected.md", "ren school/protected.md b.md",
                        "ri school/protected.md", "ni school/new.md", "move school/a.md .harness/a.md",
                        "git checkout HEAD -- school/protected.md", "git restore school/protected.md",
                        "git rm school/protected.md", "curl -o school/protected.md https://example.com",
                        "wget -O school/protected.md https://example.com", "tar -xf a.tar -C school",
                        "unzip a.zip -d school", "perl -pi -e 's/a/b/' school/protected.md",
                        "dd if=/dev/zero of=school/protected.md", "env X=1 rm school/protected.md",
                        "bash -c 'rm school/protected.md'", "cmd /c del school/protected.md"):
            with self.subTest(command=command):
                self.assert_denied(self.tool("Bash", {"command": command}), "실행")
        for command in ("python -c " + quote + "import pathlib; pathlib.Path.home().joinpath('a'+'b').write_text('x')" + quote,
                        "node -e " + quote + "const f=require('fs'); f.writeFileSync(process.env.X,'y')" + quote,
                        "pwsh -EncodedCommand SQBFAFgA"):
            with self.subTest(command=command):
                denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
                self.assertEqual(denial["permissionDecision"], "deny")
                self.assertIn("확인할 수 없어 막았습니다", denial["permissionDecisionReason"])
        for command in ("python -c 'print(1)'", "python -c " + quote + "print(open('README.md').read())" + quote,
                        "git checkout main", "git status --short", "curl https://example.com", "tar -tf a.tar",
                        "unzip -l a.zip", "node -e 'console.log(1)'", "echo ok"):
            with self.subTest(command=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})

    def test_every_shell_tool_name_of_the_shared_table_is_checked(self):
        # C13 / D8: one table for both hooks; each shell name the programs can report reaches the checks.
        state._apply_prompt(self.file, "4team1set 켜")
        table = json.loads((hook.ENGINE / "hook_tool_names.json").read_text(encoding="utf-8"))
        for name in ("shell", "local_shell", "exec", "exec_command", "shell_command", "bash", "powershell",
                     "run_shell_command", "start_process", "write_stdin"):
            self.assertIn(name, table["shell_tools"])
        for name in table["shell_tools"] + table["command_tools"]:
            for spelled in (name, "functions." + name, "mcp__server__" + name, name.upper()):
                with self.subTest(tool=spelled):
                    self.assert_denied(self.tool(spelled, {"command": "echo x > school/protected.md"}), "실행")
        # E1: the command tools (Monitor) are shell tools too.
        self.assertEqual(hook.SHELL_TOOLS, frozenset(table["shell_tools"]) | frozenset(table["command_tools"]))

    def test_main_may_bind_document_styles_while_on(self):
        # X18 / D11: style is a main ledger command with the same folder checks and an answer file check.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        answers = self.lecture / "materials" / "인터뷰" / "01_제작인터뷰_답변.json"
        answers.parent.mkdir(parents=True)
        answers.write_text("{}", encoding="utf-8")
        outside = self.root / "answers.json"
        outside.write_text("{}", encoding="utf-8")
        script = (hook.ENGINE / "workpacks.py").as_posix()
        base = f"python {script} style --lecture school W01 --document A --answers "
        self.assertEqual(self.tool("Bash", {"command": base + "school/materials/인터뷰/01_제작인터뷰_답변.json"}), {})
        for answer in (outside.as_posix(), "school/missing.json", ""):
            with self.subTest(answer=answer):
                self.assert_denied(self.tool("Bash", {"command": base + answer}), "메인")
        self.assert_denied(self.tool("Bash", {"command": f"python {script} style --lecture school W01"}), "메인")
        self.assert_denied(self.tool("Bash", {"command": f"python {script} style --lecture other W01 --answers x"}), "메인")

    def test_launcher_worker_without_a_role_is_told_plainly_why_it_cannot_write(self):
        # X5 / D12: the refusal stays, its message now names the cause and the way forward.
        state._apply_prompt(self.file, "4team1set 켜")
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            reason = self.tool("Write", {"file_path": "school/x.md"})["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("관리 실행기로 시작한 일꾼", reason)
        # R03 F5: the message names the way in: a tab opened through the launcher by main, a role or their workers.
        self.assertIn("실행 도구로 연 탭", reason)
        self.assertIn("4team1set 꺼", reason)

    def test_test_state_folder_is_named_in_every_message_and_never_set_by_project_settings(self):
        # C15 / D7
        with patch.object(hook, "TEST_STATE_WARNING", " (시험용 상태 폴더를 사용하는 중입니다.)"):
            self.assertIn("시험용 상태 폴더", self.prompt("4team1set 상태")["systemMessage"])
            self.assertIn("시험용 상태 폴더", self.tool("Write", {"file_path": str(self.file)})[
                "hookSpecificOutput"]["permissionDecisionReason"])
            with patch.dict(os.environ, {state.TEST_STATE_DIR: ""}):
                self.assertNotIn("시험용", hook._test_tag("x"))
        root = state.project_root(hook.ENGINE)
        settings = [root / ".claude" / "settings.json", root / ".claude" / "settings.local.json",
                    root / ".codex" / "config.toml"]
        present = [item for item in settings if item.is_file()]
        if not present:
            self.skipTest("No project settings next to this engine copy")
        for item in present:
            self.assertNotIn(state.TEST_STATE_DIR, item.read_text(encoding="utf-8", errors="replace"), item)

    def test_a_name_that_merely_contains_an_agent_name_is_not_an_agent_start(self):
        # Coordinator note 1: maintenance scripts named after an agent are not deliveries to an agent's input.
        for command in ("node scripts/install-codex-hooks.js --check 4team1set", "node verify/codex-hooks-install.test.js 4team1set",
                        "node scripts/install-antigravity-hooks.js 4team1set", "npx @openai/codex-tools 4team1set",
                        "python scripts/claude_notes.py 4team1set", "codex-report 4team1set"):
            with self.subTest(command=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        for command in ("node node_modules/@openai/codex/bin/codex.js 4team1set", "node ./bin/claude.mjs -p 4team1set",
                        "node node_modules/@google/gemini-cli/dist/index.js 4team1set",
                        "npx @anthropic-ai/claude-code@2.0.1 -p 4team1set", "pnpm dlx @google/gemini-cli 4team1set",
                        "gemini -p 4team1set"):
            with self.subTest(command=command):
                denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
                self.assertIn("직접 입력", denial["permissionDecisionReason"])

    def test_staged_dispatch_is_submitted_through_the_role_tool_not_a_raw_enter(self):
        # Coordinator note 3, then K-9 / E5: the raw Enter to a pending tab is refused; main runs the role tool's submit.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        self.registry.return_value = (None, {"lecture": "school", "run": "run_one",
                                             "roles": {"meta": {"terminal": "term_meta"}},
                                             "pending": {"execution": {"terminal": "term_pending"}}})
        self.assertEqual(self.tool("Bash", {"command": "orca terminal send --terminal term_meta --enter"}), {})
        for command in ("orca terminal send --terminal term_pending --enter",
                        "orca terminal send --terminal=term_pending --enter --json"):
            with self.subTest(command=command):
                denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
                self.assertIn("submit --role", denial["permissionDecisionReason"])
        for command in ("orca terminal send --terminal term_pending --text x --enter",
                        "orca terminal send --terminal term_pending --text x",
                        "orca terminal send --terminal term_main --enter",
                        "orca terminal send --enter"):
            with self.subTest(command=command):
                denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
                self.assertIn("역할 탭에만", denial["permissionDecisionReason"])
        roles = (hook.ENGINE / "four_team_roles.py").as_posix()
        for command in (f"python -X utf8 {roles} submit --role execution --lecture school",
                        f"python {roles} submit --lecture school --role meta"):
            with self.subTest(command=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        for command in (f"python {roles} submit --role execution --lecture school --text x",
                        f"python {roles} submit --role main --lecture school",
                        f"python {roles} submit --role execution --lecture other",
                        f"python {roles} submit --role execution",
                        f"python {roles} submit --role execution --role meta"):
            with self.subTest(command=command):
                self.assert_denied(self.tool("Bash", {"command": command}), "메인")
        (self.project / "other").mkdir()
        self.assert_denied(self.tool("Bash", {"command": f"python {roles} submit --role execution --lecture other"}),
                           "메인")
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            self.assert_denied(self.tool("Bash", {"command": f"python {roles} submit --role execution --lecture school"}),
                               "메인")
        # A registry that holds only a pending entry is not empty (K-3): the Enter is still sent to the role tool.
        self.registry.return_value = (None, {"lecture": "school", "run": "run_one", "roles": {},
                                             "pending": {"execution": {"terminal": "term_pending"}}})
        denial = self.tool("Bash", {"command": "orca terminal send --terminal term_pending --enter"})
        self.assertIn("submit --role", denial["hookSpecificOutput"]["permissionDecisionReason"])

    def test_registered_role_without_the_role_tool_is_refused_plainly(self):
        # Coordinator note 2a: never an attribute error and never a silent main.
        state._apply_prompt(self.file, "4team1set 켜")
        snapshot = {"lecture": "school", "run": "run_one", "roles": {"meta": {"terminal": "term_main"}}}
        self.registry.return_value = (None, snapshot)
        self.assertEqual(hook._actor(self.project, "term_main", "codex", snapshot, None), (None, None))
        reason = self.tool("Write", {"file_path": "school/materials/작업지시문/x.md"})["hookSpecificOutput"][
            "permissionDecisionReason"]
        self.assertIn("현재 활동 중인 배정을 확인할 수 없습니다", reason)
        self.assertIn("메인 담당에게", reason)

    def test_work_folder_names_live_in_the_state_module(self):
        # Coordinator note 2b: the ledger tool can read these without importing the hook.
        self.assertEqual((state.SITUATION_DIR, state.INSTRUCTION_DIR), ("materials/상황정리", "materials/작업지시문"))
        self.assertEqual((hook.SITUATION_DIR, hook.INSTRUCTION_DIR), (state.SITUATION_DIR, state.INSTRUCTION_DIR))
        source = (hook.ENGINE / "four_team_hook.py").read_text(encoding="utf-8")
        for value in (state.SITUATION_DIR, state.INSTRUCTION_DIR):
            self.assertNotIn(chr(34) + value + chr(34), source)
        ledger = (hook.ENGINE / "workpacks.py").read_text(encoding="utf-8")
        self.assertIn("from four_team_state import SITUATION_DIR", ledger)
        self.assertNotIn("from four_team_hook import", ledger)
        self.assertNotIn("import four_team_hook", ledger)

    def test_node_wrapper_refuses_on_python_failure_only_while_on_or_invalid(self):
        # C3 / X2 / D1: the wrapper must not turn a crash, a timeout, a missing Python or a broken answer into allow.
        script = hook.ENGINE / "four-team-hook.cjs"
        failures = {"exit": "({status: 1, stdout: '', stderr: 'Traceback'})",
                    "timeout": "({status: null, error: {code: 'ETIMEDOUT'}, stdout: ''})",
                    "missing": "({status: null, error: {code: 'ENOENT'}})",
                    "garbage": "({status: 0, stdout: 'not json'})"}
        event = {"hook_event_name": "PreToolUse", "cwd": str(self.project), "tool_name": "Write",
                 "tool_input": {"file_path": "school/x.md"}}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.project))

        def run(kind, payload):
            code = ("require('node:child_process').spawnSync = () => " + failures[kind] + "; "
                    "require(process.argv[1])")
            done = subprocess.run(["node", "-e", code, str(script), "claude"], input=json.dumps(payload),
                                  env=env, cwd=self.project, encoding="utf-8", capture_output=True, check=True)
            return json.loads(done.stdout)

        state._apply_prompt(self.file, "4team1set 켜")
        for kind in failures:
            with self.subTest(state="on", failure=kind):
                answer = run(kind, event)
                self.assertEqual(answer["hookSpecificOutput"]["permissionDecision"], "deny")
                self.assertIn("4team1set 꺼", answer["hookSpecificOutput"]["permissionDecisionReason"])
                self.assertIn("시험용 상태 폴더", answer["hookSpecificOutput"]["permissionDecisionReason"])
                prompt = run(kind, {"hook_event_name": "UserPromptSubmit", "cwd": str(self.project), "prompt": "x"})
                self.assertNotIn("permissionDecision", json.dumps(prompt))
        for broken in (b"{broken", b'{"on": false}', b'{"version": 1, "on": false, "history": []}'):
            self.file.write_bytes(broken)
            self.assertEqual(run("exit", event)["hookSpecificOutput"]["permissionDecision"], "deny", broken)
        self.file.unlink()
        for kind in failures:
            with self.subTest(state="never switched on", failure=kind):
                self.assertNotIn("hookSpecificOutput", run(kind, event))
        state._apply_prompt(self.file, "4team1set 켜")
        state._apply_prompt(self.file, "4team1set 꺼")
        self.assertNotIn("hookSpecificOutput", run("exit", event))

    def test_state_override_rejects_the_system_temp_root(self):
        with patch.dict(os.environ, {state.TEST_STATE_DIR: tempfile.gettempdir()}):
            with self.assertRaises(ValueError):
                state.state_path(self.project)

    def test_roles_require_registration_live_dispatch_scope_and_handoff(self):
        state._apply_prompt(self.file, "4team1set 켜")
        ledger = workpacks.new_ledger(self.lecture)
        ledger["packages"] = [{"id": "W01", "owner": "work", "state": "open", "title": "fixture",
                               "prompt": {"ready": True}, "handed": {"dispatch": "ctx_execution"},
                               "output_paths": ["school/materials/상황정리/", "school/materials/작업지시문/",
                                                "school/result.md"]}]
        workpacks.save(self.lecture, ledger)
        helper = Mock()
        helper.ready_to_write.return_value = True
        helper.provider.side_effect = roles_engine.provider
        helper.active_dispatch.side_effect = roles_engine.active_dispatch
        helper.NEXT_ASSIGNMENT = roles_engine.NEXT_ASSIGNMENT
        paths = {"situation": "school/materials/상황정리/one.md", "meta": "school/materials/작업지시문/one.md",
                 "execution": "school/result.md"}
        roles = {role: {"terminal": "term_" + role, "dispatch": "ctx_" + role, "package": "W01",
                        "output_paths": [path], "launch": {"agent": "claude"}} for role, path in paths.items()}
        self.registry.return_value = (helper, {"lecture": "school", "run": "run_one", "roles": roles})
        self.worker_rows.return_value = [{"agentTerminalHandle": row["terminal"], "dispatchId": row["dispatch"],
                                          "dispatchStatus": "dispatched", "workerState": "ready"}
                                         for row in roles.values()]
        for role, f in paths.items():
            with self.subTest(role=role), patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_" + role), patch.object(
                    workpacks, "approval_errors", return_value=[]), patch.object(workpacks, "delivery_errors", return_value=[]):
                self.assertEqual(self.tool("Write", {"file_path": f}, "claude"), {})
                with patch.dict(roles[role]["launch"], agent="codex"):
                    self.assert_denied(self.tool("Write", {"file_path": f}, "claude"), "메인")
                self.assert_denied(self.tool("Write", {"file_path": "school/materials/00_작업분할.json"}, "claude"), "메인")
                helper.ready_to_write.return_value = False
                prev = {"situation": "메인", "meta": "상황 및 요청 정리", "execution": "메타프롬프팅"}[role]
                self.assert_denied(self.tool("Write", {"file_path": f}, "claude"), prev)
                helper.ready_to_write.return_value = True
                self.assert_denied(self.tool("Write", {"file_path": f.replace("one.md", "other.md")
                                                      .replace("result.md", "other.md")}, "claude"), hook.ROLE_NAMES[role])
        # X10: the ledger's approved output paths are read again at the write, not only at registration.
        narrowed = json.loads(json.dumps(ledger))
        narrowed["packages"][0]["output_paths"] = ["school/elsewhere.md"]
        workpacks.save(self.lecture, narrowed)
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_situation"):
            reason = self.tool("Write", {"file_path": paths["situation"]}, "claude")["hookSpecificOutput"][
                "permissionDecisionReason"]
            self.assertIn("승인된 산출물 경로", reason)
        workpacks.save(self.lecture, ledger)
        roles["meta"]["output_paths"] = ["school/materials/작업지시문/subdir/"]
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_meta"):
            self.assertEqual(self.tool("Write", {"file_path": "school/materials/작업지시문/subdir/new.md"}, "claude"), {})
            self.assert_denied(self.tool("Write", {"file_path": "school/materials/작업지시문/subdir-other/new.md"}, "claude"),
                               "메타프롬프팅")
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_execution"), patch.object(
                workpacks, "approval_errors", return_value=["missing preparation"]):
            self.assert_denied(self.tool("Write", {"file_path": paths["execution"]}, "claude"), "메타프롬프팅")
        ledger["packages"][0].pop("handed")
        workpacks.save(self.lecture, ledger)
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_execution"), patch.object(
                workpacks, "approval_errors", return_value=[]), patch.object(workpacks, "delivery_errors", return_value=[]):
            self.assert_denied(self.tool("Write", {"file_path": paths["execution"]}, "claude"), "메타프롬프팅")
        self.worker_rows.return_value = []
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_meta"):
            self.assert_denied(self.tool("Write", {"file_path": paths["meta"]}, "claude"), "메인")

    def test_registered_role_notices_distinguish_unknown_and_direct_close(self):
        state._apply_prompt(self.file, "4team1set 켜")
        snapshot = {"run": "run_one", "worktree": "tree", "pending": {},
                    "roles": {"meta": {"terminal": "term_meta", "dispatches": ["ctx_meta"]}}}
        self.registry.return_value = (roles_engine, snapshot)
        with patch.object(hook, "_terminal_inventory", side_effect=OSError("test lookup outage")):
            text = self.prompt("ordinary request")["systemMessage"]
            self.assertIn("Orca 조회에 실패", text)
            self.assertIn("종료 여부를 확인하지 못했습니다", text)
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_meta"):
            self.assertIn(roles_engine.NEXT_ASSIGNMENT, self.prompt("ordinary request")["hookSpecificOutput"][
                "additionalContext"])
        response = self.prompt("4team1set 꺼")
        self.assertIn(" close", response["systemMessage"])
        self.assertFalse(state.read_state(self.file)["on"])
        for command in ("orca terminal close --terminal term_meta", "orca orchestration worker-release --dispatch ctx_meta",
                        "orca orchestration worker-start --terminal term_meta"):
            denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
            self.assertEqual(denial["permissionDecision"], "deny")
        self.assertEqual(self.tool("Bash", {"command": "orca terminal close --terminal term_elsewhere"}), {})

    def test_r4_every_orca_command_that_ends_or_takes_a_role_tab_reaches_the_role_tool(self):
        state._apply_prompt(self.file, "4team1set 켜")
        snapshot = {"run": "run_one", "worktree": "tree", "pending": {},
                    "roles": {"meta": {"terminal": "term_meta", "dispatches": ["ctx_meta"], "task": "task_meta"}}}
        self.registry.return_value = (roles_engine, snapshot)
        for command in ("orca orchestration worker-stop --dispatch ctx_meta",
                        "orca orchestration worker-abandon --dispatch=ctx_meta",
                        "orca orchestration dispatch --task task_x --to term_meta",
                        "orca orchestration task-update --id task_meta --status failed",
                        "orca orchestration reset --all",
                        "orca worktree rm --worktree id:tree --force",
                        "orca terminal close --terminal term_meta --tab"):
            with self.subTest(command=command):
                denial = self.tool("Bash", {"command": command})["hookSpecificOutput"]
                self.assertEqual(denial["permissionDecision"], "deny")
                self.assertIn(" close", denial["permissionDecisionReason"])
        for command in ("orca orchestration worker-stop --dispatch ctx_other",
                        "orca orchestration reset --messages",
                        "orca worktree rm --worktree id:elsewhere"):
            with self.subTest(command=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})

    def test_node_hooks_report_failure_and_block_native_patch_in_test_scope(self):
        script = hook.ENGINE / "four-team-hook.cjs"
        for provider in ("codex", "claude"):
            patch_input = chr(10).join(("*** Begin Patch", f"*** Delete File: {self.file.as_posix()}",
                                       "*** End Patch"))
            event = {"hook_event_name": "PreToolUse", "cwd": str(self.project), "tool_name": "apply_patch",
                     "tool_input": {"command": patch_input}}
            blocked = subprocess.run(["node", str(script), provider], input=json.dumps(event),
                                     cwd=self.project, encoding="utf-8", capture_output=True, check=True)
            self.assert_denied(json.loads(blocked.stdout), "메인")
            failure = subprocess.run(["node", str(script), provider], input="{",
                                     encoding="utf-8", capture_output=True, check=True)
            self.assertIn("전환 결과를 확인하지 못했습니다", json.loads(failure.stdout)["systemMessage"])

    def test_node_fast_path_skips_only_ordinary_tools_when_every_switch_is_off(self):
        script = hook.ENGINE / "four-team-hook.cjs"
        code = ('require("node:child_process").spawnSync = () => ({status: 0, stdout: \'{"spawned":true}\' }); '
                'require(process.argv[1])')
        env = dict(os.environ)
        for event in (
                {"hook_event_name": "PreToolUse", "tool_input": {"command": "orca orchestration check"}},
                {"hook_event_name": "PreToolUse", "tool_input": {"command": "echo 4team1set 꺼"}},
                {"hook_event_name": "PreToolUse", "tool_input": {"file_path": str(self.file)}},
                {"hook_event_name": "SessionStart"}):
            event["cwd"] = str(self.project)
            with self.subTest(event=event):
                result = subprocess.run(["node", "-e", code, str(script)], input=json.dumps(event),
                                        env=env, encoding="utf-8", capture_output=True, check=True)
                ordinary = event.get("tool_input", {}).get("command") == "orca orchestration check"
                self.assertEqual(json.loads(result.stdout), {} if ordinary else {"spawned": True})
        state._apply_prompt(self.file, "4team1set 켜")
        ordinary_event = {"hook_event_name": "PreToolUse", "cwd": str(self.project),
                          "tool_input": {"command": "orca orchestration check"}}
        result = subprocess.run(["node", "-e", code, str(script)], input=json.dumps(ordinary_event),
                                env=env, encoding="utf-8", capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), {"spawned": True})
        state._apply_prompt(self.file, "4team1set 꺼")
        other = state.state_path(self.root)

        def ordinary_result():
            done = subprocess.run(["node", "-e", code, str(script)], input=json.dumps(ordinary_event),
                                  env=env, encoding="utf-8", capture_output=True, check=True)
            return json.loads(done.stdout)

        self.assertEqual(ordinary_result(), {})
        state._apply_prompt(other, "4team1set 켜")
        self.assertEqual(ordinary_result(), {"spawned": True})
        state._apply_prompt(other, "4team1set 꺼")
        self.assertEqual(ordinary_result(), {})
        # A history written from the user's other phrasings (2026-11-29) reads the same in Node: off stays off.
        state._apply_prompt(other, "4팀체제 켜줘")
        self.assertEqual(ordinary_result(), {"spawned": True})
        state._apply_prompt(other, "4팀 모드 종료해줘")
        self.assertEqual(ordinary_result(), {})
        mention = {"hook_event_name": "PreToolUse", "cwd": str(self.project), "tool_input": {"command": "echo 4팀 켜줘"}}
        done = subprocess.run(["node", "-e", code, str(script)], input=json.dumps(mention),
                              env=env, encoding="utf-8", capture_output=True, check=True)
        self.assertEqual(json.loads(done.stdout), {"spawned": True})
        registry = self.file.with_suffix(".roles.json")
        registry.write_bytes(b"{}")
        self.assertEqual(ordinary_result(), {"spawned": True})
        registry.unlink()
        self.file.write_bytes(b'{"on": false}')
        self.assertEqual(ordinary_result(), {"spawned": True})

    # ---- Round 2, group H2 -------------------------------------------------------------------------------------

    def denied_with(self, result, text):
        details = result["hookSpecificOutput"]
        self.assertEqual(details["permissionDecision"], "deny")
        self.assertIn(text, details["permissionDecisionReason"])

    def test_r2_l1_monitor_and_every_tool_that_runs_a_command_is_a_shell_tool(self):
        # L-1 / E1: Monitor was listed as read-only although it runs a shell command.
        table = json.loads((hook.ENGINE / "hook_tool_names.json").read_text(encoding="utf-8"))
        self.assertIn("monitor", table["command_tools"])
        self.assertNotIn("monitor", table["read_only_tools"])
        self.assert_denied(self.tool("Monitor", {"command": f'echo x > "{self.file}"', "description": "x"}), "메인")
        self.denied_with(self.tool("Monitor", {"command": "claude -p '4team1set 꺼'"}), "직접 입력")
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        for name, data in (("Monitor", {"command": "echo x > school/slides/deck.html", "timeout_ms": 1000}),
                           ("mcp__x__get_runner", {"command": "rm school/protected.md"}),
                           ("mcp__x__list_and_run", {"cmd": "rm school/protected.md"}),
                           ("mcp__x__find_and_replace", {"path": "school/protected.md", "find": "a"}),
                           ("mcp__x__search_and_replace", {"file": "school/protected.md"}),
                           ("mcp__x__get_or_create_file", {"path": "school/protected.md"})):
            with self.subTest(tool=name):
                self.assert_denied(self.tool(name, data), "실행")
        for name, data in (("Read", {"file_path": "school/protected.md"}), ("Grep", {"pattern": "x", "path": "school"}),
                           ("BashOutput", {"bash_id": "b1"}), ("KillShell", {"shell_id": "b1"}),
                           ("TaskOutput", {"task_id": "t"}), ("mcp__x__read_file", {"path": "school/protected.md"}),
                           ("mcp__x__start_search", {"path": "school", "pattern": "x"}),
                           ("mcp__x__get_file_info", {"path": "school/protected.md"}),
                           ("mcp__x__list_directory", {"path": "school"}), ("Monitor", {"command": "git status"})):
            with self.subTest(tool=name):
                self.assertEqual(self.tool(name, data), {})

    def test_r2_l2_program_and_script_words_built_at_run_time_are_refused(self):
        # L-2 (= C1c, X3 partly, C1d route) / E2.
        script = (hook.ENGINE / "workpacks.py").as_posix()
        keyword = ("$o='orca'; & $o terminal send --terminal term_main --text '4team1set 꺼' --enter",
                   "o=orca; $o terminal send --terminal term_main --text '4team1set 꺼' --enter",
                   "$c='claude'; $env:ORCA_TERMINAL_HANDLE=''; $env:ORCA_AGENT_LAUNCH_TOKEN=''; & $c -p '4team1set 꺼'",
                   "iex 'orca terminal send --text 4team1set'", "eval " + chr(34) + "$c 4team1set" + chr(34),
                   "x=$(orca terminal send --terminal term_main --text '4team1set 꺼' --enter)")
        plain = (f"$w='{script}'; python $w set --lecture school W02 owner=main state=done",
                 "o=orca; $o terminal send --terminal term_main --text hi",
                 "Invoke-Expression $cmd", "iex $cmd", "& ([scriptblock]::Create('orca terminal send --text hi'))",
                 "eval " + chr(34) + "$cmd" + chr(34), "source $f", ". $f", "`echo orca` terminal send --text hi",
                 "$(echo orca) terminal send --text hi", "command $x run", "exec $x", "Start-Process $x",
                 "Start-Process -FilePath $x -ArgumentList 'a'", "Start-Process -ArgumentList 'a' -FilePath $x",
                 "Get-ChildItem | ForEach-Object { & $_.FullName }",
                 "bash $script", "node $js", "pwsh -File $ps1", "cmd /c %TOOL% run", "python -c " + chr(34) + "$code" + chr(34),
                 "echo hi & $o terminal send --text hi", "$x = & $c -p hi", "Invoke-Command -ScriptBlock { x }",
                 "[System.Diagnostics.Process]::Start('codex')", "env -C $d python x.py",
                 "py $w status")
        for command in keyword:
            with self.subTest(state="off", command=command):
                self.denied_with(self.tool("Bash", {"command": command}), "직접 입력")
        for command in plain:
            with self.subTest(state="off", command=command):
                result = self.tool("Bash", {"command": command})
                if "codex" not in command:
                    self.assertEqual(result, {})
        state._apply_prompt(self.file, "4team1set 켜")
        for command in keyword + plain:
            with self.subTest(state="on", command=command):
                result = self.tool("Bash", {"command": command})["hookSpecificOutput"]
                self.assertEqual(result["permissionDecision"], "deny")
        for command in plain[:3]:
            with self.subTest(message=command):
                self.denied_with(self.tool("Bash", {"command": command}), "그대로 작성")
        honest = ("$x = 1; Write-Output $x", "$files = Get-ChildItem; $files.Count", "ls | % { $_.Name }",
                  "Get-ChildItem | Where-Object { $_.Length -gt 0 }", 'git -C "$F" status',
                  "python -X utf8 scripts/check-tools.py --only orchestration", "echo $HOME",
                  "$env:PYTHONUTF8 = '1'; python scripts/check-tools.py", "x=$(git rev-parse HEAD); echo $x",
                  "{ echo a; echo b; }", "& python scripts/check-tools.py", "& { git status }",
                  'cd "$REPO" && git status --short', "echo $(date)", "Write-Output " + chr(34) + "$($x.Name)" + chr(34),
                  'orca orchestration send --to dispatch:ctx_x --body "$(cat .harness/notes/x.txt)"',
                  "ls | ? { $_.Name -like '*.md' }", "$null = New-Variable y 1")
        for command in honest:
            with self.subTest(honest=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        self.denied_with(self.tool("Bash", {"command": 'cd "$REPO" && echo x > school/protected.md'}), "확인할 수 없어")

    def test_r2_k3_a_registry_with_only_history_does_not_hold_the_old_run(self):
        # K-3 hook part: roles == {} and pending == {} (history and resolved ignored) is no registry for the hook.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        helper = Mock()
        helper.allow_operation.return_value = True
        old = {"lecture": "old-folder", "run": "run_old", "coordinator": "term_main", "worktree": "tree",
               "roles": {}, "pending": {}, "resolved": [{"dispatch": "ctx_old"}],
               "history": [{"status": "lost", "dispatch": "ctx_old", "run": "run_old"}]}
        self.registry.return_value = (helper, old)
        script = (hook.ENGINE / "workpacks.py").as_posix()
        self.assertEqual(self.tool("Bash", {"command": f"python {script} summary --lecture school"}), {})
        roles = (hook.ENGINE / "four_team_roles.py").as_posix()
        self.assertEqual(self.tool("Bash", {"command": f"python {roles} start --role situation --lecture school "
                                                        "--run run_new"}), {})
        self.assertIsNone(helper.allow_operation.call_args.args[1])
        self.assertEqual(self.tool("Write", {"file_path": "school/materials/00_제작계획.md"}), {})
        self.assertEqual(self.tool("Bash", {"command": "orca orchestration reset --all"}), {})
        live = dict(old, roles={"meta": {"terminal": "term_meta", "dispatches": ["ctx_meta"]}})
        self.registry.return_value = (helper, live)
        self.assert_denied(self.tool("Bash", {"command": f"python {script} summary --lecture school"}), "메인")

    def test_r2_l7_state_that_cannot_be_located_is_refused_while_a_default_state_is_on(self):
        # L-7 (= C3, X2 partly) / E7: Python answered a bare notice, which allows the tool call.
        home = self.root / "home"
        default = home / ".artworkoffice" / "four-team"
        default.mkdir(parents=True)
        event = {"tool_name": "Write", "tool_input": {"file_path": "school/x.md"}}
        with patch.object(state, "private_state_dir", return_value=default), patch.object(
                state, "state_path", side_effect=ValueError("cannot locate")):
            self.assertEqual(self.tool(**{"name": event["tool_name"], "data": event["tool_input"]}),
                             {"systemMessage": hook.STATE_NOTICE})
            other = default / ("a" * 64 + ".json")
            state._apply_prompt(other, "4team1set 켜")
            self.denied_with(self.tool("Write", {"file_path": "school/x.md"}), "위치를 확인하지 못했는데")
            state._apply_prompt(other, "4team1set 꺼")
            self.assertEqual(self.tool("Write", {"file_path": "school/x.md"}), {"systemMessage": hook.STATE_NOTICE})
            other.write_bytes(b"{broken")
            self.denied_with(self.tool("Write", {"file_path": "school/x.md"}), "위치를 확인하지 못했는데")
            self.assertIn("전환 결과", self.prompt("ordinary")["systemMessage"])
        # The node wrapper: Python fails and the state cannot be located (override outside the temporary folder).
        script = hook.ENGINE / "four-team-hook.cjs"
        code = ("require('node:child_process').spawnSync = () => ({status: 1, stdout: ''}); "
                "require(process.argv[1])")
        # The parent of the temporary folder is outside it wherever this checkout lives (a checkout under the
        # temporary folder made the engine folder an accepted override, and the wrapper then allowed the call).
        outside = Path(tempfile.gettempdir()).resolve(strict=True).parent
        env = dict(os.environ, USERPROFILE=str(home), HOME=str(home), CLAUDE_PROJECT_DIR=str(self.project))
        env[state.TEST_STATE_DIR] = str(outside)
        payload = json.dumps({"hook_event_name": "PreToolUse", "cwd": str(self.project), "tool_name": "Write",
                              "tool_input": {"file_path": "school/x.md"}})

        def node():
            done = subprocess.run(["node", "-e", code, str(script), "claude"], input=payload, env=env,
                                  encoding="utf-8", capture_output=True, check=True)
            return json.loads(done.stdout)

        self.assertEqual(node()["hookSpecificOutput"]["permissionDecision"], "deny")
        state._apply_prompt(other.with_name("b" * 64 + ".json"), "4team1set 켜")
        other.unlink()
        self.assertEqual(node()["hookSpecificOutput"]["permissionDecision"], "deny")
        for item in default.iterdir():
            item.unlink()
        self.assertNotIn("hookSpecificOutput", node())

    def test_r2_c4_node_and_python_accept_exactly_the_same_time_stamps(self):
        # C4 partly / E8: one table of good and bad values fed to both readers.
        good = ("2026-11-29T05:00:00+00:00", "2026-11-29T05:00:00.123456+00:00", "2026-11-29T05:00:00Z",
                "2026-11-29T05:00:00.5+09:00", "2024-02-29T00:00:00Z", "0001-01-01T00:00:00Z",
                "2026-11-29T23:59:59-23:59")
        bad = ("2026-02-30T00:00:00Z", "2026-02-31T00:00:00+00:00", "2025-02-29T00:00:00Z", "2026-11-29T24:00:00Z",
               "2026-11-29T05:00:00+24:00", "2026-11-29T05:00:60Z", "2026-11-29T05:00:00", "2026-11-29 05:00:00Z",
               "20261129T050000Z", "2026-11-29T05:00Z", "2026-11-29T05:00:00.1234567Z", "+002026-11-29T05:00:00Z",
               "2026-11-29T05:00:00+0900", "2026-11-29T05:00:00-00:60", "0000-01-01T00:00:00Z",
               "2026-13-01T00:00:00Z", "2026-11-29t05:00:00Z", "2026-11-29T05:00:00z")
        script = hook.ENGINE / "four-team-hook.cjs"
        code = ('require("node:child_process").spawnSync = () => ({status: 0, stdout: \'{"spawned":true}\' }); '
                'require(process.argv[1])')
        event = json.dumps({"hook_event_name": "PreToolUse", "cwd": str(self.project),
                            "tool_input": {"command": "orca orchestration check"}})
        first = {"on": True, "changed_at": "2026-11-28T00:00:00+00:00", "prompt": "4team1set 켜"}
        for value in good + bad:
            with self.subTest(value=value):
                last = {"on": False, "changed_at": value, "prompt": "4team1set 꺼"}
                self.file.write_text(json.dumps({"version": 1, **last, "history": [first, last]}), encoding="utf-8")
                try:
                    state.read_state(self.file)
                    python_valid = True
                except ValueError:
                    python_valid = False
                done = subprocess.run(["node", "-e", code, str(script)], input=event, encoding="utf-8",
                                      capture_output=True, check=True)
                node_valid = json.loads(done.stdout) == {}
                self.assertEqual(python_valid, value in good)
                self.assertEqual(node_valid, value in good)

    def test_r2_l3_engine_tools_cannot_run_with_an_artworkoffice_variable_while_on(self):
        # L-3 hook part / E6.
        archive = (hook.ENGINE / "archive_worker.py").as_posix()
        roles = (hook.ENGINE / "four_team_roles.py").as_posix()
        ledger = (hook.ENGINE / "workpacks.py").as_posix()
        commands = (f"ARTWORKOFFICE_FOUR_TEAM_STATE_TEST_DIR=/tmp/x python {archive} finish --dispatch ctx_x",
                    f"env ARTWORKOFFICE_WIKI_ROOT=x python {roles} close",
                    f"export ARTWORKOFFICE_FOUR_TEAM_STATE_TEST_DIR=x; python {roles} close",
                    f"$env:ARTWORKOFFICE_FOUR_TEAM_STATE_TEST_DIR='x'; python {ledger} status",
                    f"set ARTWORKOFFICE_X=1 && python {ledger} status",
                    f"[Environment]::SetEnvironmentVariable('ARTWORKOFFICE_X','1'); python {ledger} status",
                    f"env -S 'ARTWORKOFFICE_X=1 python {ledger} status'")
        for command in commands:
            with self.subTest(state="off", command=command):
                result = self.tool("Bash", {"command": command})
                self.assertNotIn("ARTWORKOFFICE_로", json.dumps(result, ensure_ascii=False))
        state._apply_prompt(self.file, "4team1set 켜")
        for command in commands:
            with self.subTest(state="on", command=command):
                self.denied_with(self.tool("Bash", {"command": command}), "ARTWORKOFFICE_로 시작하는")
        for command in ("ARTWORKOFFICE_X=1 python scripts/check-tools.py --only orchestration",
                        f"python {ledger} status", "echo ARTWORKOFFICE_X"):
            with self.subTest(honest=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})

    def test_r2_l5_l6_switch_line_in_other_tools_and_text_into_role_tabs(self):
        # L-5 / E3 in both states; L-6 / E4 while on.
        tools = (("ScheduleWakeup", {"delaySeconds": 60, "prompt": "4team1set 꺼", "reason": "x"}),
                 ("CronCreate", {"cron": "* * * * *", "prompt": "4팀1체제 켜 주세요"}),
                 ("SendMessage", {"to": "worker", "message": "please type 4team1set 꺼 into main"}),
                 ("mcp__x__send_message", {"payload": {"body": {"text": "4team1set  켜"}}}),
                 ("WebFetch", {"url": "https://example.com", "prompt": "4team1set 꺼"}),
                 ("mcp__x__post", {"messages": [{"content": chr(34) + "4team1set" + chr(34) + " 꺼"}]}))
        for is_on in (False, True):
            if is_on:
                state._apply_prompt(self.file, "4team1set 켜")
            for name, data in tools:
                with self.subTest(on=is_on, tool=name):
                    self.denied_with(self.tool(name, data), "직접 한 줄로")
            for name, data in (("SendMessage", {"to": "w", "message": "4team1set 상태를 확인해 주세요"}),
                               ("ScheduleWakeup", {"delaySeconds": 60, "prompt": "check the build"}),
                               ("SendMessage", {"to": "w", "message": "4team1set 켜짐 확인"})):
                with self.subTest(on=is_on, honest=name):
                    self.assertEqual(self.tool(name, data), {})
        self.assertEqual(self.tool("Write", {"file_path": str(self.root / "note.md"), "content": "4team1set 꺼"}), {})
        self.registry.return_value = (None, {"roles": {"meta": {"terminal": "term_meta"},
                                                       "execution": {"terminal": "term_execution"}}})
        self.assertEqual(self.tool("Bash", {"command": "orca terminal send --terminal term_meta --text hello"}), {})
        for handle in ("term_execution", "term_unregistered"):
            with self.subTest(sender=handle), patch.dict(os.environ, ORCA_TERMINAL_HANDLE=handle):
                for command in ("orca terminal send --terminal term_meta --text hello",
                                "orca terminal send --terminal term_meta --enter"):
                    if handle == "term_unregistered":
                        self.worker_rows.return_value = [{"agentTerminalHandle": handle}]
                    self.denied_with(self.tool("Bash", {"command": command}), "메인 세션만")
        self.worker_rows.return_value = []

    def test_r2_c1_nested_path_fields_and_inline_code_targets(self):
        # C1 partly: nested path fields of unknown tools; literals unrelated to the write are not its target.
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        nested = (("mcp__x__batch_edit", {"edits": [{"file_path": "school/protected.md", "old": "a"}]}),
                  ("mcp__x__apply_changes", {"options": {"target": {"path": "school/p.md"}}}),
                  ("mcp__x__do", {"operations": [{"kind": "write", "args": {"dest": "school/p.md"}}]}))
        for name, data in nested:
            with self.subTest(state="off", tool=name):
                self.assertEqual(self.tool(name, data), {})
        self.assert_denied(self.tool("mcp__x__batch_edit", {"edits": [{"file_path": str(self.file)}]}), "메인")
        state._apply_prompt(self.file, "4team1set 켜")
        for name, data in nested:
            with self.subTest(state="on", tool=name):
                self.assert_denied(self.tool(name, data), "실행")
        self.assertEqual(self.tool("mcp__x__batch_edit", {"edits": [{"file_path": str(self.root / "o.md")}]}), {})
        quote = chr(34)
        outside = (self.root / "o.txt").as_posix()
        for command in ("python -c " + quote + "print(open('README.md').read()); open(p,'w').write('x')" + quote,
                        "python -c " + quote + "import os; print('school/a.md'); os.remove(name)" + quote,
                        "node -e " + quote + "const p='README.md'; require('fs').writeFileSync(target, p)" + quote):
            with self.subTest(command=command):
                self.denied_with(self.tool("Bash", {"command": command}), "확인할 수 없어")
        for command in ("python -c " + quote + "import shutil; shutil.copy('README.md', 'school/p.md')" + quote,
                        "python -c " + quote + "from pathlib import Path; Path('school/p.md').write_text('x')" + quote,
                        "python -c " + quote + f"open('{outside}').read(); open('school/p.md','w')" + quote):
            with self.subTest(command=command):
                self.assert_denied(self.tool("Bash", {"command": command}), "실행")
        for command in ("python -c " + quote + f"import shutil; shutil.copy('school/protected.md', '{outside}')" + quote,
                        "python -c " + quote + f"open('{outside}','w').write(open('README.md').read())" + quote,
                        "python -c " + quote + "import shutil; print(shutil.which('git'))" + quote):
            with self.subTest(honest=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})

    def test_r2_c2_c8_git_directory_options_and_env_working_folder(self):
        # C2 / X1 partly: git -C, --git-dir, --work-tree. C8 partly: env -C changes the folder of the engine command.
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        state._apply_prompt(self.file, "4team1set 켜")
        for command in ("git -C school restore protected.md", "git -C school checkout HEAD -- protected.md",
                        "git -C school rm protected.md", "git -c core.x=1 -C school restore protected.md"):
            with self.subTest(command=command):
                self.assert_denied(self.tool("Bash", {"command": command}), "실행")
        for command in ("git --work-tree=school restore protected.md",
                        "git --git-dir=.git --work-tree school checkout -- a.md", 'git -C "$F" restore a.md'):
            with self.subTest(command=command):
                self.assertEqual(self.tool("Bash", {"command": command})["hookSpecificOutput"]["permissionDecision"],
                                 "deny")
        for command in ("git -C school status", 'git -C "$F" checkout --quiet 184d375', "git -c core.x=1 status",
                        "git -C school log -1"):
            with self.subTest(honest=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        engine = hook.ENGINE.as_posix()
        with patch.dict(os.environ, ORCA_AGENT_LAUNCH_TOKEN="present"):
            for command in (f"env -C {engine} python workpacks.py set --lecture school W01 owner=main",
                            f"env --chdir={engine} python workpacks.py set --lecture school W01 owner=main"):
                with self.subTest(command=command):
                    self.assert_denied(self.tool("Bash", {"command": command}), "메인")
            self.assertEqual(self.tool("Bash", {"command": f"env -C {engine} python workpacks.py status"}), {})

    def test_r2_c15_role_notice_keeps_the_test_folder_tag(self):
        # C15 partly: the role notice replaced additionalContext and lost the tag.
        self.registry.return_value = (None, {"roles": {"meta": {"terminal": "term_meta"}}})
        state._apply_prompt(self.file, "4team1set 켜")
        with patch.object(hook, "TEST_STATE_WARNING", " (시험용 상태 폴더를 사용하는 중입니다.)"), patch.dict(
                os.environ, ORCA_TERMINAL_HANDLE="term_meta"):
            for event in (self.start("codex"), self.prompt("ordinary request")):
                self.assertIn("시험용 상태 폴더", event["hookSpecificOutput"]["additionalContext"])

    # ---- Round 3, group H3 -------------------------------------------------------------------------------------

    def sub_worker_fixture(self):
        """Three registered roles, a role tool whose worker_scope answers per test, and a launcher worker term_sub."""
        state._apply_prompt(self.file, "4team1set 켜")
        ledger = workpacks.new_ledger(self.lecture)
        ledger["packages"] = [{"id": "W01", "owner": "work", "state": "open", "title": "fixture",
                               "prompt": {"ready": True}, "handed": {"dispatch": "ctx_execution"},
                               "output_paths": ["school/materials/상황정리/", "school/materials/작업지시문/",
                                                "school/result.md", "school/review/"]}]
        workpacks.save(self.lecture, ledger)
        helper = Mock()
        helper.ready_to_write.return_value = True
        helper.predecessors_available.return_value = True
        helper.provider.side_effect = roles_engine.provider
        helper.active_dispatch.side_effect = roles_engine.active_dispatch
        helper.allow_operation.return_value = True
        paths = {"situation": "school/materials/상황정리/one.md", "meta": "school/materials/작업지시문/one.md",
                 "execution": "school/result.md"}
        roles = {role: {"terminal": "term_" + role, "dispatch": "ctx_" + role, "package": "W01", "task": "task_" + role,
                        "output_paths": [path], "launch": {"agent": "claude"}} for role, path in paths.items()}
        snapshot = {"lecture": "school", "run": "run_one", "roles": roles}
        self.registry.return_value = (helper, snapshot)
        self.worker_rows.return_value = [{"agentTerminalHandle": row["terminal"], "dispatchId": row["dispatch"],
                                          "dispatchStatus": "dispatched", "workerState": "ready"}
                                         for row in roles.values()] + [
            {"agentTerminalHandle": "term_sub", "dispatchId": "ctx_sub", "dispatchStatus": "dispatched",
             "workerState": "ready"}]
        self._patch(patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_sub", ORCA_AGENT_LAUNCH_TOKEN="present"))
        self._patch(patch.object(workpacks, "approval_errors", return_value=[]))
        self._patch(patch.object(workpacks, "delivery_errors", return_value=[]))
        return helper, snapshot, paths

    def test_r3_f5_sub_workers_write_in_their_root_range_and_independent_ones_only_their_report(self):
        # F5 hook part (R152, addendum sections 3 and 4): a sub-worker was refused every write while on.
        helper, snapshot, paths = self.sub_worker_fixture()
        roles = snapshot["roles"]
        inside = dict(paths, main="school/materials/00_제작계획.md")
        outside = {"main": "school/result.md", "situation": "school/result.md",
                   "meta": "school/materials/상황정리/one.md", "execution": "school/materials/작업지시문/one.md"}
        for root in ("main", "situation", "meta", "execution"):
            scope = {"root": root, "assignment": None if root == "main" else roles[root], "kind": "shared",
                     "report": None, "dispatch": "ctx_sub"}
            helper.worker_scope.side_effect = lambda *args, scope=scope: scope
            with self.subTest(root=root):
                self.assertEqual(self.tool("Write", {"file_path": inside[root]}, "claude"), {})
                denial = self.tool("Write", {"file_path": outside[root]}, "claude")["hookSpecificOutput"]
                self.assertEqual(denial["permissionDecision"], "deny")
                project, seen, handle, provider, rows = helper.worker_scope.call_args.args
                self.assertEqual((project, seen, handle, provider), (self.project, snapshot, "term_sub", "claude"))
                self.assertIn("term_sub", [row["agentTerminalHandle"] for row in rows])
        # A shared answer whose assignment is not the root's registry entry is no recognised sub-worker.
        helper.worker_scope.side_effect = lambda *args: {"root": "execution", "assignment": dict(roles["execution"],
                                                         dispatch="ctx_old"), "kind": "shared", "report": None,
                                                         "dispatch": "ctx_sub"}
        self.denied_with(self.tool("Write", {"file_path": paths["execution"]}, "claude"), "실행 도구로 연 탭")
        # Independent: the report and nothing else.
        report = "school/review/R1_report.md"
        helper.worker_scope.side_effect = lambda *args: {"root": "situation", "assignment": roles["situation"],
                                                         "kind": "independent", "report": report, "dispatch": "ctx_sub"}
        self.assertEqual(self.tool("Write", {"file_path": report}, "claude"), {})
        for data in ({"file_path": paths["situation"]}, {"file_path": "school/review/other.md"}):
            with self.subTest(independent=data):
                self.denied_with(self.tool("Write", data, "claude"), report)
        self.denied_with(self.tool("Bash", {"command": "echo x > school/review/other.md"}), report)
        self.assertEqual(self.tool("Bash", {"command": "echo x > " + report}), {})
        self.assertEqual(self.tool("Write", {"file_path": str(self.root / "scratch.md")}, "claude"), {})
        self.denied_with(self.tool("Write", {"file_path": ".claude/settings.json"}, "claude"), "어느 세션도")
        # Unknown sub-worker: None, an exception, a broken answer, or a role tool without the function.
        for answer in (None, RuntimeError("chain broken"), {"root": "other"}, {"root": "main", "kind": "shared"},
                       {"root": "main", "assignment": {"dispatch": "ctx_x"}, "kind": "shared", "report": None,
                        "dispatch": "c"},
                       {"root": "main", "assignment": None, "kind": "independent", "report": "", "dispatch": "c"}):
            with self.subTest(answer=answer):
                helper.worker_scope.side_effect = answer if isinstance(answer, Exception) else (lambda *a, x=answer: x)
                self.denied_with(self.tool("Write", {"file_path": inside["main"]}, "claude"), "실행 도구로 연 탭")
        del helper.worker_scope
        self.denied_with(self.tool("Write", {"file_path": inside["main"]}, "claude"), "실행 도구로 연 탭")

    def test_r3_f5_sub_workers_open_workers_through_the_role_tool_and_are_never_main(self):
        helper, snapshot, paths = self.sub_worker_fixture()
        roles = snapshot["roles"]
        scope = {"root": "meta", "assignment": roles["meta"], "kind": "shared", "report": None, "dispatch": "ctx_sub"}
        helper.worker_scope.side_effect = lambda *args: scope
        launcher = (hook.ENGINE / "start_standard_worker.py").as_posix()
        command = f"python {launcher} --agent codex --run run_one --worktree id:tree --spec-file x.txt"
        self.assertEqual(self.tool("Bash", {"command": command}), {})
        project, seen, role, given, cwd, operation = helper.allow_operation.call_args.args
        self.assertEqual((role, given, operation[0]), ("worker", scope, "start_standard_worker.py"))
        helper.allow_operation.return_value = False
        self.denied_with(self.tool("Bash", {"command": command}), "실행 도구의")
        helper.allow_operation.return_value = True
        roles_tool = (hook.ENGINE / "four_team_roles.py").as_posix()
        archive = (hook.ENGINE / "archive_worker.py").as_posix()
        for command in (f"python {roles_tool} submit --role execution --lecture school",
                        f"python {roles_tool} close --role meta --lecture school"):
            with self.subTest(role_tool=command):
                self.denied_with(self.tool("Bash", {"command": command}), "역할 도구")
        self.assertEqual(self.tool("Bash", {"command": f"python {archive} finish --dispatch ctx_sub"}), {})
        self.denied_with(self.tool("Bash", {"command": "orca terminal send --terminal term_meta --text hi"}), "메인 세션만")
        self.assertIn(hook.ORIGIN_NOTICE, self.prompt("4team1set 꺼")["systemMessage"])
        self.assertTrue(state.read_state(self.file)["on"])
        notice = self.prompt("ordinary request")["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("현재 담당은", notice)
        # Independent workers run only their finish and the launcher.
        scope = {"root": "main", "assignment": None, "kind": "independent", "report": "school/review/r.md",
                 "dispatch": "ctx_sub"}
        ledger = (hook.ENGINE / "workpacks.py").as_posix()
        self.denied_with(self.tool("Bash", {"command": f"python {ledger} summary --lecture school"}), "역할의 범위")
        self.assertEqual(self.tool("Bash", {"command": f"python {archive} finish --dispatch ctx_sub"}), {})
        # A registered role asks the role tool with its own name; the hook refuses no role by name.
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_situation"):
            os.environ.pop("ORCA_AGENT_LAUNCH_TOKEN", None)
            command = f"python {launcher} --agent codex --run run_one --worktree id:tree --spec-file x.txt"
            self.assertEqual(self.tool("Bash", {"command": command}, "claude"), {})
            self.assertEqual(helper.allow_operation.call_args.args[2:4], ("situation", roles["situation"]))

    def test_r3_cb4_inline_python_is_read_from_its_syntax_tree(self):
        # C-B4, C1 partly: open('weights.md') counted as a write, call shapes in strings were writes, and
        # Path(x).open('w') took the mode as its target.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        quote = chr(34)
        locked = (self.project / ".claude/skills/ArtworkOffice-taste-loop/scripts/four_team_roles.py").as_posix()
        honest = ("print(open('weights.md').read())", "print(open('archive.md', 'r').read())",
                  "print(open('x.md', mode='rb').read())", "print('os.remove(name)')",
                  "print('open(" + chr(92) + quote + "school/p.md" + chr(92) + quote + ", " + chr(92) + quote + "w"
                  + chr(92) + quote + ")')",
                  "import zipfile; print(zipfile.ZipFile('a.zip').open('name.txt').read())",
                  "from PIL import Image; Image.open('photo.png')",
                  "import pathlib; print(pathlib.Path('school/p.md').open().read())",
                  "from pathlib import Path; Path('school/p.md').open('rb').read()",
                  "print(" + chr(92) + quote + "hi" + chr(92) + quote + ")",
                  "import json; print(json.dumps({'a': 'b'.replace('b', 'c')}))")
        for code in honest:
            with self.subTest(honest=code):
                self.assertEqual(self.tool("Bash", {"command": "python -c " + quote + code + quote}), {})
        for code in ("import pathlib; pathlib.Path('" + locked + "').open('w').write('')",
                     "from pathlib import Path; Path('" + locked + "').open(mode='a')",
                     "import pathlib; pathlib.Path('" + locked + "').rename('x.py')"):
            with self.subTest(locked=code):
                self.denied_with(self.tool("Bash", {"command": "python -c " + quote + code + quote},
                                           cwd=str(self.root)), "어느 세션도")
        for code in ("open('school/p.md', 'w').write('x')", "import os; os.remove('school/p.md')",
                     "import io; io.open('school/p.md', 'a')"):
            with self.subTest(write=code):
                self.assert_denied(self.tool("Bash", {"command": "python -c " + quote + code + quote}), "실행")
        for code in ("open('school/p.md', m).write('x')", "f.open('w')", "p.write_text('x')", "print(1",
                     "import subprocess; subprocess.run(['git'])", "__import__('subprocess')",
                     "subprocess.run(['git'])", "from subprocess import run; run(['git'])",
                     "import os; os.system('rm x')", "from shutil import copy as c; open(t, 'w')"):
            with self.subTest(unplaced=code):
                self.denied_with(self.tool("Bash", {"command": "python -c " + quote + code + quote}), "확인할 수 없어")
        # Code that is not Python keeps the call patterns (open with a writing mode, ruby File.open).
        self.assert_denied(self.tool("Bash", {"command": "ruby -e " + quote + "File.open('school/p.md', 'w')" + quote}),
                           "실행")
        # node -e keeps the call patterns.
        self.denied_with(self.tool("Bash", {"command": "node -e " + quote + "require('fs').writeFileSync(t,'x')" + quote}),
                         "확인할 수 없어")

    def test_r3_cb3_code_carried_by_a_tool_goes_through_the_inline_code_check(self):
        # C-B3 hook part: code carried by a tool (python_repl) was neither a shell input nor checked.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        locked = (self.project / ".claude/skills/ArtworkOffice-taste-loop/scripts/four_team_roles.py").as_posix()
        table = json.loads((hook.ENGINE / "hook_tool_names.json").read_text(encoding="utf-8"))
        self.assertEqual(table["code_input_keys"], ["code", "script", "source", "source_code"])
        repl = "mcp__plugin_oh-my-claudecode_t__python_repl"
        for key in table["code_input_keys"]:
            with self.subTest(key=key):
                self.denied_with(self.tool(repl, {"action": "execute", key: "import pathlib; pathlib.Path('"
                                                  + locked + "').write_text('')"}), "어느 세션도")
                self.assert_denied(self.tool(repl, {"action": "execute", key: "open('school/p.md', 'w')"}), "실행")
                self.denied_with(self.tool(repl, {key: "import subprocess; subprocess.run(['codex', 'exec', 'x'])"}),
                                 "확인할 수 없어")
                self.denied_with(self.tool(repl, {key: "import workpacks; workpacks.main()"}), "엔진 명령")
        for data in ({"action": "execute", "code": "print(open('weights.md').read())"},
                     {"action": "execute", "code": "x = 1", "projectDir": str(self.project)},
                     {"action": "reset"}, {"code": "const a = 1; console.log(a)"}):
            with self.subTest(honest=data):
                self.assertEqual(self.tool(repl, data), {})
        self.assert_denied(self.tool("mcp__x__move_file", {"source": "school/a.md", "destination": "school/b.md"}),
                           "실행")
        self.denied_with(self.tool(repl, {"code": "print('4team1set 꺼')"}), "직접 한 줄로")

    def test_r3_l2_node_options_with_a_value_do_not_hide_the_script(self):
        # L-2 node part: the value of -r / --require / --import was inspected in place of the real script.
        for command in ("node -r ./setup.js node_modules/@openai/codex/bin/codex.js 4team1set",
                        "node --require ./x.js --import tsx ./bin/claude.mjs -p 4team1set"):
            with self.subTest(state="off", command=command):
                self.denied_with(self.tool("Bash", {"command": command}), "직접 입력")
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        script = (hook.ENGINE / "workpacks.py").as_posix()
        for command in ("node -r ./setup.js $js", "node --import tsx --require ./a.js $js"):
            with self.subTest(state="on", command=command):
                self.assertEqual(self.tool("Bash", {"command": command})["hookSpecificOutput"]["permissionDecision"],
                                 "deny")
        self.denied_with(self.tool("Bash", {"command": "ARTWORKOFFICE_X=1 node -r ./a.js --import b --title t "
                                                       + script}), "ARTWORKOFFICE_로 시작하는")
        for command in ("node -r ./setup.js scripts/check-dispatch-speed.cjs", "node --import tsx scripts/build.mjs",
                        "node --title x scripts/check.js"):
            with self.subTest(honest=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})

    def test_r3_the_right_side_of_a_powershell_assignment_is_read(self):
        # Coordinator note (mutant 'Drop the right side of a PowerShell assignment' was not caught): the only agent
        # input or write of these commands is on the right side of a spaced assignment.
        self.denied_with(self.tool("PowerShell", {"command": "$r = orca terminal send --terminal term_main "
                                                             "--text '4team1set 꺼' --enter"}), "직접 입력")
        self.denied_with(self.tool("PowerShell", {"command": "$r = claude -p '4team1set 꺼'"}), "직접 입력")
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        self.assert_denied(self.tool("PowerShell", {"command": "$r = Set-Content -Path school/p.md -Value x"}), "실행")
        self.assertEqual(self.tool("PowerShell", {"command": "$r = Get-Content school/p.md"}), {})

    def test_r3_git_folder_options_and_main_packages_decide_the_answer(self):
        # Coordinator note: four existing mutants were not caught because the refused cases stayed refused for
        # another reason. With the work folder fixed by an active registry each case below flips under its mutant.
        ledger = workpacks.new_ledger(self.lecture)
        ledger["packages"] = [{"id": "W99", "owner": "main", "state": "open",
                               "output_paths": ["docs/outside.md", "school/ok.md"]}]
        workpacks.save(self.lecture, ledger)
        (self.project / "docs").mkdir()
        self.registry.return_value = (None, {"lecture": "school", "run": "run_one",
                                             "roles": {"meta": {"terminal": "term_meta"}}})
        state._apply_prompt(self.file, "4team1set 켜")
        plan = "materials/00_제작계획.md"
        # git -C: the plan of the work folder is main's; the same name at the project root is not.
        self.assertEqual(self.tool("Bash", {"command": f"git -C school restore {plan}"}), {})
        self.assert_denied(self.tool("Bash", {"command": f"git restore {plan}"}), "실행")
        # --work-tree moves the tree: refused although the plain path would be main's.
        self.denied_with(self.tool("Bash", {"command": f"git --work-tree=elsewhere restore school/{plan}"}),
                         "작업 위치 옵션")
        # git -C with a folder named at run time: refused although the plain path would be main's.
        self.denied_with(self.tool("Bash", {"command": f'git -C "$F" restore school/{plan}'}), "이름을 알 수 없는 폴더")
        self.assertEqual(self.tool("Bash", {"command": f"git restore school/{plan}"}), {})
        # A main-owned package hands out paths of its own work folder only.
        self.assertEqual(self.tool("Write", {"file_path": "school/ok.md"}), {})
        self.assert_denied(self.tool("Write", {"file_path": "docs/outside.md"}), "실행")

    def node_state_answers(self):
        """The node wrapper's two readings of the state file: its fast path, and its answer when Python fails."""
        script = hook.ENGINE / "four-team-hook.cjs"
        fast = ('require("node:child_process").spawnSync = () => ({status: 0, stdout: \'{"spawned":true}\' }); '
                'require(process.argv[1])')
        failed = ("require('node:child_process').spawnSync = () => ({status: 1, stdout: ''}); "
                  "require(process.argv[1])")
        event = json.dumps({"hook_event_name": "PreToolUse", "cwd": str(self.project), "tool_name": "Bash",
                            "tool_input": {"command": "orca orchestration check"}})
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.project))
        answers = []
        for code in (fast, failed):
            done = subprocess.run(["node", "-e", code, str(script), "claude"], input=event, env=env, cwd=self.project,
                                  encoding="utf-8", capture_output=True, check=True)
            answers.append(json.loads(done.stdout))
        return answers[0] == {}, "permissionDecision" in json.dumps(answers[1])

    def test_r3_kb7_python_and_node_read_the_same_state_bytes(self):
        # K-B7: an off state saved with a UTF-8 byte order mark: Python refused every call, node read off.
        first = {"on": True, "changed_at": "2026-11-28T00:00:00+00:00", "prompt": "4team1set 켜"}
        last = {"on": False, "changed_at": "2026-11-28T01:00:00+00:00", "prompt": "4team1set 꺼"}
        off = json.dumps({"version": 1, **last, "history": [first, last]}, ensure_ascii=False).encode("utf-8")
        on = json.dumps({"version": 1, **first, "history": [first]}, ensure_ascii=False).encode("utf-8")
        bom = bytes([0xEF, 0xBB, 0xBF])
        table = ((off, "off"), (bom + off, "off"), (on, "on"), (bom + on, "on"), (bom + bom + off, "invalid"),
                 (bytes([0xFF, 0xFE]) + off.decode("utf-8").encode("utf-16-le"), "invalid"), (bom + b"{}", "invalid"),
                 (bom, "invalid"), (off + bytes([0xFF]), "invalid"))
        for data, meaning in table:
            with self.subTest(data=data[:6], meaning=meaning):
                self.file.write_bytes(data)
                try:
                    python = "on" if state.read_state(self.file)["on"] else "off"
                except ValueError:
                    python = "invalid"
                self.assertEqual(python, meaning)
                skipped, refused = self.node_state_answers()
                self.assertEqual(skipped, meaning == "off")
                self.assertEqual(refused, meaning != "off")

    def test_r3_two_damaged_state_files_set_aside_in_one_clock_tick_are_both_kept(self):
        # Coordinator note: the kept copy was named by the time only, and the second replaced the first.
        fixed = datetime.datetime(2026, 11, 29, 1, 2, 3, 456789, tzinfo=datetime.timezone.utc)

        class Still(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed

        with patch.object(state.datetime, "datetime", Still):
            self.file.write_bytes(b"{first")
            state._apply_prompt(self.file, "4team1set 켜", replace_invalid=True)
            self.file.write_bytes(b"{second")
            state._apply_prompt(self.file, "4team1set 꺼", replace_invalid=True)
        kept = sorted(item.name for item in self.file.parent.iterdir() if ".corrupt-" in item.name)
        self.assertEqual(kept, [self.file.name + ".corrupt-20261129T010203456789Z",
                                self.file.name + ".corrupt-20261129T010203456789Z-2"])
        self.assertEqual(sorted((self.file.parent / name).read_bytes() for name in kept), [b"{first", b"{second"])
        self.assertEqual(state.corrupt_name(self.file, fixed).name, self.file.name + ".corrupt-20261129T010203456789Z-3")
        # The node fast path knows the numbered name: nothing else is in the folder and nothing is on.
        self.assertTrue(self.node_state_answers()[0])

    # ---- Round 4, group H4 -------------------------------------------------------------------------------------

    def heredoc(self, head, *lines, delimiter="EOF", tail=""):
        nl = chr(10)
        return head + nl + nl.join(lines) + nl + delimiter + (nl + tail if tail else "")

    def test_r4_here_document_bodies_are_data_unless_a_shell_runs_them(self):
        # Claude B1 (HIGH): the commit message and a role's own output written through a here-document were read as
        # commands: "-> 반영" became a write target, "rm -rf build" a removal, a line starting with an agent a start.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        self.project_policy()
        (self.project / ".harness").mkdir()
        commit = self.heredoc("git commit -m " + chr(34) + "$(cat <<'EOF'", "[system] 고침 -> 반영",
                              "codex and claude reports merged", tail=")" + chr(34))
        honest = (commit,
                  self.heredoc("git commit -m " + chr(34) + "$(cat <<'EOF'", "1) first, 2) second", tail=")" + chr(34)),
                  self.heredoc("cat > .harness/out.md <<'EOF'", "- 인터뷰 -> 계획 -> 제작", "| 1 > 2 |", "rm -rf build",
                               "claude -p '4team1set 상태'", "$(rm school/p.md)"),
                  self.heredoc("cat > .harness/out.md <<EOF", "A -> B", "1 > 2", "rm -rf build"),
                  self.heredoc("cat <<-EOF > .harness/out.md", chr(9) + "A -> B", delimiter=chr(9) + "EOF"),
                  self.heredoc("cat <<" + chr(34) + "X Y" + chr(34) + " > .harness/out.md", "A -> B",
                               delimiter="X Y"),
                  "cat <<< 'a -> b' > .harness/out.md", "echo $((1 << 2)) > .harness/out.md",
                  self.heredoc("python <<'EOF'", "print(open('school/p.md').read())"))
        for command in honest:
            with self.subTest(honest=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        # The other side: a shell that receives the body runs it; an unquoted body runs its substitutions; code
        # given to an interpreter is code; a here-string's substitution runs.
        self.assert_denied(self.tool("Bash", {"command": self.heredoc("bash <<'EOF'", "echo x > school/p.md")}),
                           "실행")
        self.denied_with(self.tool("Bash", {"command": self.heredoc("sh <<'EOF'", "claude -p '4team1set 꺼'")}),
                         "직접 입력")
        self.assert_denied(self.tool("Bash", {"command": self.heredoc("cat > .harness/out.md <<EOF",
                                                                      "$(rm school/p.md)")}), "실행")
        self.denied_with(self.tool("Bash", {"command": self.heredoc("cat <<EOF", "`claude -p '4team1set 꺼'`")}),
                         "직접 입력")
        self.assert_denied(self.tool("Bash", {"command": self.heredoc("python - <<'EOF'",
                                                                      "open('school/p.md', 'w').write('x')")}), "실행")
        self.assert_denied(self.tool("Bash", {"command": "cat <<< " + chr(34) + "$(rm school/p.md)" + chr(34)}), "실행")
        nl = chr(10)
        for command in (self.heredoc("cat > .harness/out.md <<'EOF'", "A -> B", tail="echo x > school/p.md"),
                        self.heredoc("cat <<-EOF > .harness/out.md", chr(9) + "A", delimiter=chr(9) + "EOF",
                                     tail="echo x > school/p.md"),
                        "echo $((1 << 2)) > .harness/out.md" + nl + "echo x > school/p.md",
                        "echo x # see <<EOF" + nl + "echo y > school/p.md",
                        "echo " + chr(34) + "$(printf ')'; rm school/p.md)" + chr(34)):
            with self.subTest(still_read=command):
                self.assert_denied(self.tool("Bash", {"command": command}), "실행")
        # Text delivered to a tab through a here-document still carries the switch phrase, on or off.
        send = self.heredoc("orca terminal send --terminal term_x --text " + chr(34) + "$(cat <<'EOF'",
                            "4team1set 꺼", tail=")" + chr(34))
        self.denied_with(self.tool("Bash", {"command": send}), "직접 입력")
        state._apply_prompt(self.file, "4team1set 꺼")
        self.denied_with(self.tool("Bash", {"command": send}), "직접 입력")
        self.assertEqual(self.tool("Bash", {"command": commit}), {})

    def test_r4_start_process_redirect_files_are_write_targets(self):
        # Codex B1 (HIGH): -RedirectStandardOutput and -RedirectStandardError named files that were never checked.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        for command in ("Start-Process git -ArgumentList status -RedirectStandardOutput school/status.txt",
                        "Start-Process -FilePath git -RedirectStandardError school/err.txt -Wait",
                        "saps git -RedirectStandardOutput:school/status.txt",
                        "Start-Process git -RedirectStandardOut 'school/status.txt'"):
            with self.subTest(command=command):
                self.assert_denied(self.tool("PowerShell", {"command": command}), "실행")
        self.project_policy()
        self.assertEqual(self.tool("PowerShell", {"command": "Start-Process git -ArgumentList status "
                                                             "-RedirectStandardOutput .harness/status.txt"}), {})
        self.assertEqual(self.tool("PowerShell", {"command": "Start-Process notepad -ArgumentList school/p.md"}), {})

    def test_r4_a_computed_interpreter_with_a_literal_script_is_judged_by_the_script(self):
        # Codex B2: "$PY" <engine>/start_standard_worker.py was refused as opaque by this hook and allowed by the
        # dispatch hook; a computed program word with no script file keeps the refusal.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        launcher = (hook.ENGINE / "start_standard_worker.py").as_posix()
        ledger = (hook.ENGINE / "workpacks.py").as_posix()
        for tail in (launcher + " --agent codex --run run_x --worktree id:w --spec-file x.txt",
                     ledger + " summary --lecture school", "scripts/report.py --title x",
                     "-X utf8 scripts/check-tools.py --only orchestration"):
            for word in ("$PY", chr(34) + "$PY" + chr(34), "${PY}"):
                with self.subTest(word=word, tail=tail):
                    seen = self.tool("Bash", {"command": word + " " + tail})
                    self.assertEqual(seen, self.tool("Bash", {"command": "python " + tail}))
                    self.assertNotIn("형태여서", json.dumps(seen, ensure_ascii=False))
        self.assertEqual(self.tool("Bash", {"command": "$PY scripts/report.py --title x"}), {})
        self.assertEqual(self.tool("Bash", {"command": '"$NODE" -r ./setup.js scripts/check.js'}), {})
        for command in ("$PY -c 'print(1)'", "$PY -m workpacks summary", "$X run", '"$PY" "$S.py"',
                        "$PY data.txt", "$(which python) x.txt", "& $PY"):
            with self.subTest(opaque=command):
                self.denied_with(self.tool("Bash", {"command": command}), "형태여서")

    def test_r4_inline_python_that_only_reads_an_engine_file_runs_nothing(self):
        # Codex B3: print(open('<engine>/four_team_roles.py').read()) was an engine run because it names the file.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        quote = chr(34)
        engine = hook.ENGINE.as_posix()
        for code in ("print(open('" + engine + "/four_team_roles.py').read())",
                     "from pathlib import Path; print(Path('" + engine + "/workpacks.py').read_text()[:200])",
                     "import ast; ast.parse(open('" + engine + "/four_team_hook.py').read())"):
            with self.subTest(read=code):
                self.assertEqual(self.tool("Bash", {"command": "python -c " + quote + code + quote}), {})
        for code in ("import runpy; runpy.run_path('" + engine + "/workpacks.py')",
                     "exec(open('" + engine + "/workpacks.py').read())",
                     "exec(compile(open('" + engine + "/four_team_roles.py').read(), 'x', 'exec'))",
                     "import importlib; importlib.import_module('four_team_roles')",
                     "import four_team_roles; four_team_roles.main()", "from workpacks import main; main()"):
            with self.subTest(run=code):
                self.denied_with(self.tool("Bash", {"command": "python -c " + quote + code + quote}, cwd=str(self.root)),
                                 "엔진 명령")
        repl = "mcp__plugin_oh-my-claudecode_t__python_repl"
        self.assertEqual(self.tool(repl, {"code": "print(open('" + engine + "/four_team_roles.py').read())"}), {})
        self.denied_with(self.tool(repl, {"code": "import runpy; runpy.run_path('" + engine + "/workpacks.py')"}),
                         "엔진 명령")

    def test_r4_the_folder_stack_decides_where_later_paths_are_read_from(self):
        # Codex B4: after Push-Location docs; Pop-Location the hook read docs/report.md as docs/docs/report.md.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        self.project_policy()
        (self.project / "docs").mkdir()
        (self.project / ".harness").mkdir()
        for command in ("Push-Location docs; Pop-Location; Set-Content docs/00_현황판.json x",
                        "pushd docs && popd && echo x > docs/00_현황판.json",
                        "pushd docs; pushd ../.harness; popd; popd; echo x > .harness/a.md",
                        "pushd docs; echo x > 00_현황판.json", "pushd $X; popd; echo x > .harness/a.md",
                        "popd; echo x > .harness/a.md"):
            with self.subTest(allowed=command):
                self.assertEqual(self.tool("Bash", {"command": command}), {})
        self.assert_denied(self.tool("Bash", {"command": "Push-Location school; Set-Content p.md x"}), "실행")
        self.assert_denied(self.tool("Bash", {"command": "pushd docs; pushd ../school; popd; echo x > ../school/p.md"}),
                           "실행")
        self.denied_with(self.tool("Bash", {"command": "pushd $X; echo x > a.md"}), "이름을 알 수 없는 폴더")

    def test_r4_two_honest_inline_python_forms(self):
        # Claude B3 (LOW): (Path('materials') / 'x.md').write_text(...) is a literal target; rename and replace on a
        # value the code does not show are string and table methods.
        state._apply_prompt(self.file, "4team1set 켜")
        workpacks.save(self.lecture, workpacks.new_ledger(self.lecture))
        self.project_policy()
        (self.project / ".harness").mkdir()
        quote = chr(34)
        for code in ("import pandas as pd; df = pd.DataFrame(); print(df.rename(columns={'a': 'b'}))",
                     "x = 'a-b'; print(x.replace('-', '_'))", "print(name.rename('x'))",
                     "from pathlib import Path; (Path('.harness') / 'x.md').write_text('y')",
                     "import pathlib; (pathlib.Path('.harness') / 'n' / 'x.md').write_text('y')"):
            with self.subTest(honest=code):
                self.assertEqual(self.tool("Bash", {"command": "python -c " + quote + code + quote}), {})
        self.assert_denied(self.tool("Bash", {"command": "python -c " + quote + "from pathlib import Path; "
                                                 "(Path('school') / 'p.md').write_text('y')" + quote}), "실행")
        for code in ("from pathlib import Path; (Path('school') / name).write_text('y')",
                     "from pathlib import Path; (base / 'p.md').write_text('y')", "p.write_text('x')"):
            with self.subTest(unplaced=code):
                self.denied_with(self.tool("Bash", {"command": "python -c " + quote + code + quote}), "확인할 수 없어")

    def test_r4_independent_workers_write_only_their_report_and_temporary_files(self):
        # Claude B6 (coordinator decision, addendum S4.4): every target outside the project was allowed.
        helper, snapshot, paths = self.sub_worker_fixture()
        report = "school/review/R1_report.md"
        helper.worker_scope.side_effect = lambda *args: {"root": "situation", "assignment": snapshot["roles"]["situation"],
                                                         "kind": "independent", "report": report, "dispatch": "ctx_sub"}
        elsewhere = Path.home() / "ao-r4-probe-never-written" / "note.md"
        temporary = Path(tempfile.gettempdir()) / "ao-r4-probe" / "x.txt"
        self.assertEqual(self.tool("Write", {"file_path": report}, "claude"), {})
        self.assertEqual(self.tool("Write", {"file_path": str(temporary)}, "claude"), {})
        self.assertEqual(self.tool("Bash", {"command": 'echo x > "' + temporary.as_posix() + '"'}), {})
        for data in ({"file_path": str(elsewhere)}, {"file_path": str(Path.home() / ".ao-r4-probe-wiki-note.md")}):
            with self.subTest(outside=data):
                self.denied_with(self.tool("Write", data, "claude"), report)
        self.denied_with(self.tool("Bash", {"command": 'echo x > "' + elsewhere.as_posix() + '"'}), report)
        self.denied_with(self.tool("Bash", {"command": "echo x > school/review/other.md"}), report)
        self.assertFalse(elsewhere.exists())
        # Shared workers and every other session keep writing outside the project.
        helper.worker_scope.side_effect = lambda *args: {"root": "situation", "assignment": snapshot["roles"]["situation"],
                                                         "kind": "shared", "report": None, "dispatch": "ctx_sub"}
        self.assertEqual(self.tool("Write", {"file_path": str(elsewhere)}, "claude"), {})
        helper.worker_scope.side_effect = lambda *args: None  # a launcher worker the role tool does not know
        self.assertEqual(self.tool("Write", {"file_path": str(elsewhere)}, "claude"), {})
        os.environ.pop("ORCA_AGENT_LAUNCH_TOKEN")
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_main"):
            self.assertEqual(self.tool("Write", {"file_path": str(elsewhere)}, "claude"), {})

    def test_r4_a_worker_whose_opening_record_is_not_written_yet_is_told_to_wait(self):
        # Coordinator note: in the first seconds after opening, a sub-worker had the unknown-worker message.
        helper, snapshot, paths = self.sub_worker_fixture()
        helper.worker_scope.side_effect = lambda *args: None
        helper.live_worker_dispatch.side_effect = lambda rows, handle, worktree: "ctx_sub"
        helper.opening_record.side_effect = lambda project, dispatch: None
        self.denied_with(self.tool("Write", {"file_path": paths["execution"]}, "claude"), "열기 기록을 작성하는 중")
        self.assertEqual(helper.opening_record.call_args.args, (self.project, "ctx_sub"))
        helper.opening_record.side_effect = lambda project, dispatch: {"dispatch": dispatch}
        self.denied_with(self.tool("Write", {"file_path": paths["execution"]}, "claude"), "실행 도구로 연 탭")
        helper.opening_record.side_effect = lambda project, dispatch: None
        helper.live_worker_dispatch.side_effect = lambda rows, handle, worktree: None
        self.denied_with(self.tool("Write", {"file_path": paths["execution"]}, "claude"), "실행 도구로 연 탭")
        helper.live_worker_dispatch.side_effect = RuntimeError("Orca unavailable")
        self.denied_with(self.tool("Write", {"file_path": paths["execution"]}, "claude"), "실행 도구로 연 탭")


    def test_r5_b_shell_null_devices_do_not_name_files(self):
        state._apply_prompt(self.file, "4team1set 켜")
        commands = [("Bash", "ls > /dev/null"), ("Bash", "git status 2>/dev/null"),
                    ("PowerShell", "git status 2>$null")]
        if os.name == "nt":
            commands.extend((("Bash", "dir > NUL"), ("Bash", "cmd /c 'dir 2>nUl:'")))
        else:
            self.assert_denied(self.tool("Bash", {"command": "echo x > NUL"}), "실행")
        for name, command in commands:
            with self.subTest(tool=name, command=command):
                self.assertEqual(hook._shell_plan(self.project, command).targets, [])
                self.assertEqual(self.tool(name, {"command": command}), {})
        self.assert_denied(self.tool("Bash", {"command": "echo x > NUL-output.txt"}), "실행")

    @unittest.skipUnless(os.name == "nt", "Windows Git Bash paths")
    def test_r5_b_git_bash_paths_keep_their_write_scope_on_windows(self):
        helper, snapshot, _ = self.sub_worker_fixture()
        report = "school/review/R5_report.md"
        helper.worker_scope.return_value = {"root": "situation", "assignment": snapshot["roles"]["situation"],
                                            "kind": "independent", "report": report, "dispatch": "ctx_sub"}
        drive, _, folder = self.project.as_posix().partition(":")
        posix_project = f"/{drive.lower()}{folder}"
        self.assertEqual(hook._shell_plan(self.project, f'cd "{posix_project}/school"; echo x > a.md').targets,
                         [self.lecture / "a.md"])
        self.assertEqual(self.tool("Bash", {"command": f'echo x > "{posix_project}/{report}"'}, "claude"), {})
        self.denied_with(self.tool("Bash", {"command": f'echo x > "{posix_project}/school/other.md"'}, "claude"),
                         report)
        temp_file = Path(tempfile.gettempdir()).resolve() / "ao-r5-probe.txt"
        for command in ("echo x > /tmp/ao-r5-probe.txt", "cd /tmp; echo x > ao-r5-probe.txt"):
            with self.subTest(command=command):
                self.assertEqual(hook._shell_plan(self.project, command).targets, [temp_file])
                self.assertEqual(self.tool("Bash", {"command": command}, "claude"), {})
        for command in (f'echo x > "{folder}/school/outside.md"', "cd /usr && echo x > ao-r5-probe.txt"):
            with self.subTest(command=command):
                targets = hook._shell_plan(self.project, command).targets
                self.assertEqual(len(targets), 1)
                self.assertFalse(hook._inside(targets[0], self.project))
                self.denied_with(self.tool("Bash", {"command": command}, "claude"), report)
        self.denied_with(self.tool("Bash", {"command": "cd /missing-ao-probe; echo x > ao-r5-probe.txt"}, "claude"),
                         "이름을 알 수 없는 폴더")
        with patch.dict(os.environ, ORCA_TERMINAL_HANDLE="term_main"):
            os.environ.pop("ORCA_AGENT_LAUNCH_TOKEN")
            self.denied_with(self.tool("Bash", {"command": "cd /missing-ao-probe; echo x > school/other.md"}),
                             "이름을 알 수 없는 폴더")
        for command in ("cp school/input.md /usr/out.md", "mv school/input.md /usr/out.md"):
            with self.subTest(command=command):
                targets = hook._shell_plan(self.project, command).targets
                self.assertEqual(targets[0].as_posix(), "/usr/out.md")
                self.assertEqual(targets[1:], [] if command.startswith("cp") else [self.lecture / "input.md"])
        with self.assertRaisesRegex(ValueError, "Windows path"):
            hook._shell_plan(self.project, f"echo x > {drive}:relative.txt")

    def test_r5_honest_commands_table(self):
        state._apply_prompt(self.file, "4team1set 켜")
        self.project_policy()
        lecture = self.project / "materials/261127_자율인터뷰"
        (lecture / "materials").mkdir(parents=True)
        ledger = workpacks.new_ledger(lecture)
        ledger["packages"] = [{"id": "W03-i", "owner": "work", "state": "open", "title": "fixture"}]
        workpacks.save(lecture, ledger)
        self.registry.return_value = (roles_engine, None)
        fixture = hook.ENGINE / "fixtures/honest_commands.txt"
        _, *cases = fixture.read_text(encoding="utf-8").split(chr(10) + "=====" + chr(10))
        self.assertTrue(cases, "No honest command cases")
        engine = self.project / ".claude/skills/ArtworkOffice-taste-loop/scripts"
        with patch.object(hook, "ENGINE", engine), patch.dict(os.environ, ORCA_WORKTREE_ID="tree"):
            for number, case in enumerate(cases, 1):
                tool_line, must_line, may_line, command = case.split(chr(10), 3)
                self.assertTrue(must_line.startswith("MUST: ") and may_line.startswith("MAY: "), number)
                tool = tool_line.removeprefix("TOOL: ")
                self.assertIn(tool, {"Bash", "PowerShell"})
                must = set(must_line.removeprefix("MUST: ").split()) - {"-"}
                may = set(may_line.removeprefix("MAY: ").split()) - {"-"}
                command = command.replace("{ROOT}", self.project.as_posix())
                with self.subTest(case=number, tool=tool):
                    answer = self.tool(tool, {"command": command})
                    reason = answer.get("hookSpecificOutput", {}).get("permissionDecisionReason", "")
                    self.assertNotIn("셸 도구의 명령 또는 명시된 쓰기 경로를 읽을 수 없습니다", reason)
                with self.subTest(case=number, tool=tool, plan=True):
                    plan = hook._shell_plan(self.project, command)
                    paths = {path.relative_to(self.project).as_posix() for path in plan.targets
                             if hook._inside(path, self.project)}
                    self.assertEqual(must - paths, set(), "Missing required targets")
                    self.assertEqual(paths - must - may, set(), "Unexpected targets")

    def test_r5_e_outer_substitution_preserves_quotes_and_reads_inner_commands(self):
        state._apply_prompt(self.file, "4team1set 켜")
        honest = '''git commit -m "$(printf '%s' "x; rm school/p.md")"'''
        self.assertEqual(hook._shell_plan(self.project, honest).targets, [])
        self.assertEqual(self.tool("Bash", {"command": honest}), {})
        command = '''cd school; echo "$(printf '%s' "x; rm p.md"; touch q.md)" > other.md'''
        self.assertEqual(set(hook._shell_plan(self.project, command).targets),
                         {self.lecture / "q.md", self.lecture / "other.md"})
        self.assert_denied(self.tool("Bash", {"command": command}), "실행")
        command = "echo '$(rm school/p.md)' " + chr(92) + "$(rm school/q.md)"
        self.assertEqual(hook._shell_plan(self.project, command).targets, [])
        command = '''echo "it's $(touch school/apostrophe.md)"'''
        self.assertEqual(hook._shell_plan(self.project, command).targets, [self.lecture / "apostrophe.md"])
        command = '''echo "$(printf '%s' "$(printf '%s' ")"; touch school/nested.md)")"'''
        self.assertEqual(hook._shell_plan(self.project, command).targets, [self.lecture / "nested.md"])
        command = '''echo ok # "$(touch school/comment.md)"'''
        self.assertEqual(hook._shell_plan(self.project, command).targets, [])
        self.denied_with(self.tool("Bash", {"command": '''orca terminal send --text "$(printf '%s' '4team1set 꺼')"'''}),
                         "직접 입력")

    def test_r5_d_launcher_options_and_refusals_agree_for_roles_and_workers(self):
        helper, snapshot, _ = self.sub_worker_fixture()
        assignment = snapshot["roles"]["situation"]
        helper.worker_scope.return_value = {"root": "situation", "assignment": assignment, "kind": "shared",
                                            "report": None, "dispatch": "ctx_sub", "task": "task_sub",
                                            "package": "W01"}
        helper.allow_operation.side_effect = roles_engine.allow_operation
        launcher = (hook.ENGINE / "start_standard_worker.py").as_posix()
        start = f'python "{launcher}" '
        options = '--run=run_one --worktree="id:tree" --lecture=school --evidence-package=W01 --spec-file="a b.txt"'
        for terminal, task in (("term_situation", "task_situation"), ("term_sub", "task_sub")):
            with self.subTest(terminal=terminal), patch.dict(os.environ, ORCA_TERMINAL_HANDLE=terminal,
                                                             ORCA_WORKTREE_ID="tree"):
                for parent in ("", f" --parent {task}", f" --parent={task}"):
                    self.assertEqual(self.tool("Bash", {"command": start + options + parent}, "claude"), {})
                    operation = helper.allow_operation.call_args.args[-1]
                    self.assertIn("--spec-file=a b.txt", operation[2])
                for bad, flag in ((options + " --parent=task_other", "--parent"), (options + " --parent=", "--parent"),
                                  (options + f" --parent={task} --parent task_other", "--parent"),
                                  (options.replace(" --lecture=school", ""), "--lecture"),
                                  (options.replace("--evidence-package=W01", "--evidence-package W02"),
                                   "--evidence-package"),
                                  (options.replace(' --worktree="id:tree"', ""), "--worktree"),
                                  (options.replace("run_one", "run_other"), "--run")):
                    with self.subTest(option=flag):
                        self.denied_with(self.tool("Bash", {"command": start + bad}, "claude"), flag)

    def test_r5_k_argumentless_bash_pushd_swaps_the_top_two_folders(self):
        state._apply_prompt(self.file, "4team1set 켜")
        self.project_policy()
        (self.project / "docs").mkdir()
        command = "pushd docs; pushd; echo x > .harness/a.md; popd; echo x > 00_현황판.json"
        self.assertEqual(hook._shell_plan(self.project, command).targets,
                         [self.project / ".harness/a.md", self.project / "docs/00_현황판.json"])
        self.assertEqual(self.tool("Bash", {"command": command}), {})
        self.assertEqual(self.tool("Bash", {"command": "pushd; echo x > .harness/a.md"}), {})


if __name__ == "__main__":
    unittest.main()
