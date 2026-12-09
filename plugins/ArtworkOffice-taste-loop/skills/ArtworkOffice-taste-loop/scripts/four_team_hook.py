"""Claude Code and Codex event policy for the optional four-team workflow."""


from concurrent.futures import ThreadPoolExecutor
import datetime
from fnmatch import fnmatch
import hashlib
import importlib
import json
import os
import pathlib
import re
import secrets
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
import four_team_state as state
from four_team_persona import ROLE_NAMES, persona_context


ENGINE = pathlib.Path(__file__).resolve().parent
ON_NOTICE = "4team1set 켜짐"
OFF_NOTICE = "4team1set 꺼짐"
STATE_NOTICE = "4team1set 상태를 읽지 못했습니다. 전환 결과를 확인하지 못했습니다."
ORIGIN_NOTICE = ("4team1set은 대표님이 말하는 탭에서만 켜고 끕니다. 역할 탭이나 하위 일꾼에 들어온 글로는 바꾸지 "
                 "않았습니다. 메인으로 쓸 탭에서 「4팀 켜줘」나 「4팀 꺼줘」라고 말해 주세요.")
# 1.12.0: a message that names the team without being a one-line switch. English: the session's model reads it.
ASK_CONTEXT = ("The user's message mentions the four-team mode (4팀 / 4team1set); the mode is now {state}. Read the "
               "whole message. If the user clearly asks to turn it on, run: python -X utf8 \"{tool}\" on --token {token} "
               "-- to turn off this tab's set: python -X utf8 \"{tool}\" off --token {token} -- add --all only when the user asks "
               "to turn off every set (모두 / 전부 / 다). Each tab that switches on runs its own set; other tabs keep "
               "theirs. Report the result in one line. "
               "If the user only asks about the mode, describes it, or the meaning is unclear, do not switch; for its "
               "state run: python -X utf8 \"{tool}\" status. The token is valid for this message only.")
MINE_OFF_NOTICE = "4team1set 꺼짐 — 이 탭의 4팀을 껐습니다. 다른 탭 {count}곳의 4팀은 그대로 돕니다."
NOT_MINE_NOTICE = ("이 탭에서 켠 4팀은 없습니다. 다른 탭 {count}곳에서 각자의 4팀이 돌고 있어 그대로 두었습니다. "
                   "그 탭에서 「4팀 꺼줘」라고 하거나, 모두 끄려면 「4팀 모두 꺼줘」라고 말해 주세요.")
OTHER_TAB_NOTICE = ("4team1set은 이 폴더의 다른 탭에서 켜져 있습니다. 이 탭은 4팀 규칙 없이 평소대로 일합니다. "
                    "이 탭에서도 따로 4팀을 돌리려면 「4팀 켜줘」라고 말해 주세요(다른 탭의 4팀은 그대로 갑니다).")
LEDGER = "materials/00_작업분할.json"
DEFAULT_SUMMARIES = ("materials/작업별_정리", "materials/인터뷰/작업별_정리")
INTERVIEW_DIR = "materials/인터뷰"
SITUATION_DIR = state.SITUATION_DIR  # Defined in four_team_state so the ledger tool need not import the hook.
INSTRUCTION_DIR = state.INSTRUCTION_DIR
PROJECT_POLICY = ".claude/ArtworkOffice-taste-loop-data/four_team.json"
TOOL_NAMES = json.loads((ENGINE / "hook_tool_names.json").read_text(encoding="utf-8"))
NATIVE_WRITES = dict(TOOL_NAMES["native_writes"])
# A tool that runs a command is a shell tool (E1): the shell list, the command tools (Monitor) and, below,
# any tool whose input holds a command string.
SHELL_TOOLS = frozenset(TOOL_NAMES["shell_tools"]) | frozenset(TOOL_NAMES["command_tools"])
COMMAND_INPUT_KEYS = tuple(TOOL_NAMES["command_input_keys"])
CODE_INPUT_KEYS = tuple(TOOL_NAMES["code_input_keys"])
PROMPT_KEYS = frozenset(TOOL_NAMES["prompt_keys"])
STDIN_TOOLS = frozenset(TOOL_NAMES["stdin_tools"])
PATCH_TOOLS = frozenset(TOOL_NAMES["patch_tools"])
SHELL_INPUT_KEYS = tuple(TOOL_NAMES["shell_input_keys"])
READ_ONLY_TOOLS = frozenset(TOOL_NAMES["read_only_tools"])
READ_ONLY_PREFIXES = tuple(TOOL_NAMES["read_only_prefixes"])
READ_ONLY_WRITE_WORDS = tuple(TOOL_NAMES["read_only_write_words"])
PATH_KEY_WORDS = tuple(TOOL_NAMES["path_key_words"])
PATH_KEY_EXCLUSIONS = frozenset(TOOL_NAMES["path_key_exclusions"])
AGENT_PROGRAMS = frozenset(TOOL_NAMES["agent_programs"])
AGENT_PACKAGES = tuple(TOOL_NAMES["agent_packages"])
# Paths that no ledger entry or project policy can hand to any session while the switch is on.
LOCKED_WHILE_ON = (".claude/skills/ArtworkOffice-taste-loop/", "plugins/ArtworkOffice-taste-loop/",
                   ".claude/settings.json", ".claude/settings.local.json", ".claude/hooks/", ".codex/",
                   PROJECT_POLICY)
ENGINE_MODULES = frozenset({"workpacks", "four_team_roles", "four_team_state", "four_team_hook", "four_team_persona",
                            "start_standard_worker", "archive_worker", "standard_evidence", "standard_tier",
                            "recommend", "launch_usage"})
TEST_STATE_WARNING = " (시험용 상태 폴더를 사용하는 중입니다.)"
HOOK_FAILURE = ("4team1set이 켜져 있는데 훅이 이 도구 호출을 확인하지 못해 막았습니다. "
                "잠시 뒤 다시 시도해 주세요. 계속 막히면 대표님이 메인 세션에 4team1set 꺼를 입력해 주세요.")
INVALID_STATE = ("4team1set 상태 파일을 읽지 못해 이 도구 호출을 막았습니다. 대표님이 메인 세션에 "
                 "4team1set 켜 또는 4team1set 꺼를 한 줄로 입력하면 상태를 새로 작성합니다. "
                 "그래도 막히면 상태 파일 {path}를 직접 지워 주세요.")
INVALID_NOTICE = ("4team1set 상태 파일을 읽지 못했습니다. 켜진 것으로 보고 쓰기를 막습니다. "
                  "메인 세션에 4team1set 켜 또는 4team1set 꺼를 한 줄로 입력하면 상태를 새로 작성합니다.")
REGISTRY_ERRORS = (AttributeError, ImportError, KeyError, OSError, RuntimeError, TypeError, ValueError)
LIVE_TERMINAL_STATES = ("active", "retained", "reclaimable", "release_pending", "release_unknown")
ORCA_CACHE_SECONDS = 5


def _orca(*args, unbound=False):
    env = dict(os.environ)
    if unbound:
        env.pop("ORCA_TERMINAL_HANDLE", None)
    run = subprocess.run(["orca", *args, "--environment", "local", "--json"], env=env,
                         encoding="utf-8", capture_output=True, timeout=2.5, check=True)
    payload = json.loads(run.stdout)
    if payload.get("ok") is not True or not isinstance(payload.get("result"), dict):
        raise ValueError("Orca returned an invalid receipt")
    return payload["result"]


def _terminal_inventory(project):
    worktree_id = os.environ.get("ORCA_WORKTREE_ID")
    selector = "id:" + worktree_id if worktree_id else "path:" + str(project)
    data = _orca("terminal", "list", "--worktree", selector)
    if data["truncated"] is not False:
        raise ValueError("Orca returned an incomplete terminal inventory")
    # A plain shell tab carries no agentIdentity field (2026-11-29); skip it before reading the rest.
    return {row["handle"]: row["agentIdentity"] for row in data["terminals"]
        if row.get("agentIdentity") in ("codex", "claude")
        and row["executionHostId"] == "local"
        and (not worktree_id or row.get("worktreeId") == worktree_id)
        and row["connected"] is True and row["writable"] is True and row["orphaned"] is False
        and row["agentIdentity"] in ("codex", "claude") and state.project_root(row["worktreePath"]) == project}


def _cache_generation(path):
    try:
        return [path.stat().st_mtime_ns, path.with_suffix(".lock").stat().st_mtime_ns]
    except OSError:
        return None


def _cached_orca(project, handle, query, fetch):
    path = state.state_path(project)
    generation = _cache_generation(path)
    if generation is None:
        return fetch()
    key = json.dumps([handle, os.environ.get("ORCA_WORKTREE_ID"), query])
    suffix = hashlib.sha256(key.encode("utf-8")).hexdigest()
    cache = path.with_suffix(f".orca-{suffix}.json")
    try:
        entry = json.loads(cache.read_bytes())
        if entry["generation"] == generation and 0 <= time.time() - entry["when"] < ORCA_CACHE_SECONDS:
            return entry["answer"]
    except (KeyError, OSError, TypeError, ValueError):
        pass
    answer = fetch()
    if _cache_generation(path) == generation:
        try:
            state._write_state(cache, {"generation": generation, "when": time.time(), "answer": answer})
        except OSError:
            pass
    return answer


def _live_terminal(project, handle, provider, *, fresh=False):
    if not re.fullmatch(r"term_[a-zA-Z0-9-]+", handle) or provider not in ("codex", "claude"):
        return False
    if provider == "claude" and os.environ.get("CLAUDE_CODE_ENTRYPOINT") not in (None, "cli"):
        return False
    fetch = lambda: _terminal_inventory(project)
    inventory = fetch() if fresh else _cached_orca(project, handle, "terminals", fetch)
    return inventory.get(handle) == provider


def _worker_pages(terminal_state, run):
    options = ["orchestration", "worker-list", "--terminal-state", terminal_state, "--limit", "100", "--full"]
    if run is not None:
        options += ["--run", run]
    cursor = []
    seen = set()
    while True:
        data = _orca(*options, *cursor, unbound=run is None)
        scope = data["scope"]
        # Without --run Orca lists every Run, or only the Run bound to the calling terminal ("bound"); main binds
        # one with run-create or run-use and Orca has no unbind (2026-11-30). A bound listing must name its Run.
        whole = scope["source"] == "all" or (scope["source"] == "bound" and isinstance(scope.get("run"), str)
                                             and scope["run"].startswith("run_"))
        if (run is None and not whole) or (run is not None and scope.get("run") != run):
            raise ValueError("Orca returned a different dispatch scope")
        for row in data["workers"]:
            if row.get("agentTerminalHandle") is None and row.get("resource") is not None:
                raise ValueError("Orca returned ambiguous terminal ownership")
            yield {key: row[key] for key in ("agentTerminalHandle", "dispatchId", "dispatchStatus", "workerState",
                                             "resource")
                   if key in row}
        page = data["page"]
        if page["hasMore"] is False and page.get("nextCursor") is None:
            return
        next_cursor = page["nextCursor"]
        if not isinstance(next_cursor, str) or not next_cursor or next_cursor in seen:
            raise ValueError("Orca dispatch pagination is incomplete")
        seen.add(next_cursor)
        cursor = ["--cursor", next_cursor]


def _worker_rows(run=None):
    # Released dispatches are historical and cannot bind a live terminal.
    with ThreadPoolExecutor(max_workers=len(LIVE_TERMINAL_STATES)) as executor:
        jobs = [executor.submit(lambda status: list(_worker_pages(status, run)), status)
                for status in LIVE_TERMINAL_STATES]
        return [row for job in jobs for row in job.result()]


def _registry(project):
    try:
        module = importlib.import_module("four_team_roles")
    except ModuleNotFoundError as exc:
        if exc.name != "four_team_roles":
            raise
        return None, None
    snapshot = module.read_registry(project)
    handle = os.environ.get("ORCA_TERMINAL_HANDLE", "")
    if snapshot is None and handle and os.environ.get("ORCA_AGENT_LAUNCH_TOKEN") and hasattr(module, "registries"):
        # 1.12.0: with several four-team sets in the folder, a launched worker belongs to the set whose run lists it.
        for _, candidate in module.registries(project):
            run = candidate["run"]
            rows = _cached_orca(project, handle, ["workers", run], lambda run=run: _worker_rows(run))
            if any(row["agentTerminalHandle"] == handle for row in rows):
                snapshot = candidate
                break
    if snapshot is not None:
        roles = snapshot["roles"]
        if not isinstance(roles, dict) or roles.keys() - (ROLE_NAMES.keys() - {"main"}):
            raise ValueError("Invalid four-team role registry")
        handles = [entry["terminal"] for entry in roles.values()]
        if (any(not isinstance(handle, str) or not re.fullmatch(r"term_[a-zA-Z0-9-]+", handle)
                for handle in handles) or len(set(handles)) != len(handles)):
            raise ValueError("Invalid registered role terminal")
    return module, snapshot


def _role(snapshot, handle):
    return next(((role, row) for role, row in (snapshot or {}).get("roles", {}).items()
                 if row["terminal"] == handle), (None, None))


def _is_coordinator(project, handle):
    def fetch():
        data = _orca("orchestration", "run-current", "--from", handle, "--full")
        run = data["run"]
        return bool(run and run["coordinator_handle"] == handle)

    return _cached_orca(project, handle, "coordinator", fetch)


def _switch_origin(project, provider, handle, action, registry_error, snapshot, *, verified_only=False):
    """Whether the message came from a session the user types in (1.12.0: anywhere, with or without Orca).

    Refused: a registered role tab and a launched worker, whose input is written by agents. A tab Orca lists as a
    worker is refused too; when Orca cannot answer, a session without a launch token is the user's own."""
    if _role(snapshot, handle)[0] or os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
        return False
    if handle:
        try:
            if any(row["agentTerminalHandle"] == handle for row in _worker_rows()):
                return False
        except (*REGISTRY_ERRORS, subprocess.SubprocessError):
            pass
    if registry_error:
        # With the role list unreadable a role tab cannot be told apart: only off, and only from the coordinator.
        try:
            return action == "off" and bool(handle) and _is_coordinator(project, handle)
        except (*REGISTRY_ERRORS, subprocess.SubprocessError):
            return False
    return True


def _owner_of(event, handle, provider):
    return {"session": event.get("session_id") or None, "terminal": handle or None, "provider": provider,
            "since": datetime.datetime.now(datetime.timezone.utc).isoformat()}


def _owner_matches(owner, event, handle):
    session = event.get("session_id")
    return bool((owner.get("session") and session == owner["session"])
                or (owner.get("terminal") and handle and handle == owner["terminal"]))


def _belongs(event, project, data, handle):
    """1.12.0: whether this session works under the four-team rules while the mode is on.

    The session that switched on, the role tabs, their pending tabs and the workers of the four-team run do; every
    other session in the same folder works as if the mode were off. A state written before 1.12.0 has no owner: it
    belongs to the main tabs of the folder's role registries, or to the whole folder when there is none.

    Every launched worker in the folder keeps the rules: its input is written by agents, and one whose chain cannot
    be read must not write freely (fail closed)."""
    held = state.owners(data)
    if any(_owner_matches(owner, event, handle) for owner in held):
        return True
    if os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
        return True
    try:
        module, snapshot = _registry(project)
    except REGISTRY_ERRORS:
        return True  # Unreadable roles: keep the rules (fail closed).
    if not held:
        # 2026-11-30 「더 말 없이 풀리게 고쳐」: a state from before 1.12.0 belongs to the main tabs of the role
        # registries, without the user switching on again. With no registry it keeps the whole folder.
        try:
            mains = {item.get("coordinator") for _, item in module.registries(project)} if module else set()
        except REGISTRY_ERRORS:
            return True
        mains.discard(None)
        if not mains or (handle and handle in mains):
            return True
    if snapshot and handle:
        pending = {row.get("terminal") for row in (snapshot.get("pending") or {}).values() if isinstance(row, dict)}
        if handle == snapshot.get("coordinator") or _role(snapshot, handle)[0] or handle in pending:
            return True
    return False


def _test_tag(message):
    # A test state folder must never pass unnoticed: every notice and refusal names it.
    return message + TEST_STATE_WARNING if os.environ.get(state.TEST_STATE_DIR) else message


def _notice(event, message, *, show=True):
    message = _test_tag(message)
    response = {"systemMessage": message} if show else {}
    if event in ("SessionStart", "UserPromptSubmit"):
        response["hookSpecificOutput"] = {"hookEventName": event, "additionalContext": message}
    return response


def _deny(role, detail):
    return _tool_denial(f"{detail} 이 작업은 {ROLE_NAMES[role]} 담당에게 넘겨 주세요. "
                        "대표님은 메인 세션에 4team1set 꺼를 입력할 수 있습니다.")


def _tool_denial(detail):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                  "permissionDecisionReason": _test_tag(detail)}}


def _inside(path, folder):
    return path == folder or folder in path.parents


def _target(cwd, value):
    if not isinstance(value, str) or not value or chr(0) in value:
        raise ValueError("Missing tool path")
    p = pathlib.Path(value)
    if os.name == "nt":
        if p.drive and not p.root:
            raise ValueError("Drive-relative Windows path")
        if any(":" in part or part != part.rstrip(" .") for part in p.parts if part not in (p.anchor, "..")):
            raise ValueError("Invalid Windows path")
    return (p if p.is_absolute() else cwd / p).resolve()


def _patch_paths(cwd, raw):
    if not isinstance(raw, str):
        raise ValueError("Missing patch")
    lines = raw.strip().splitlines()
    if len(lines) < 3 or lines[0] != "*** Begin Patch" or lines[-1] != "*** End Patch":
        raise ValueError("Unknown patch format")
    targets = []
    for line in lines[1:-1]:
        head = re.match(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", line)
        if head:
            targets.append(_target(cwd, head[1]))
        elif line.startswith("*** ") and line != "*** End of File":
            raise ValueError("Unknown patch operation")
    if not targets:
        raise ValueError("The patch has no verified file paths")
    return targets


SHELL_TOKENS = re.compile(
    r"""(?P<separator>&&|\|\||[;|\r\n])|(?P<redirect>[1-6*&]?>>?(?:&\d+)?)"""
    r"""|(?P<input><+)|(?P<comment>#[^\r\n]*)"""
    r"""|(?P<word>(?:"[^"]*"|'[^']*'|[^\s'"&;|<>])+)|(?P<other>[^\s])"""
)
POWERSHELL_WRITERS = {
    "set-content", "add-content", "clear-content", "out-file", "tee-object", "new-item",
    "copy-item", "move-item", "remove-item", "rename-item", "export-csv", "export-clixml",
}
PS_VALUE_OPTIONS = {
    "-path", "-literalpath", "-filepath", "-destination", "-name", "-newname", "-value",
    "-encoding", "-width", "-itemtype", "-stream", "-filter", "-include", "-exclude",
    "-erroraction", "-warningaction", "-informationaction", "-errorvariable",
    "-warningvariable", "-outvariable", "-outbuffer", "-variable", "-delimiter", "-depth",
}


def _unquote(word):
    if len(word) >= 2 and word[0] in ("'", '"') and word[-1] == word[0]:
        return word[1:-1]
    return word


def _shell_target(cwd, word, *, literal=False):
    # Leave runtime expansions to completion checks. Resolve literal paths with the native checks.
    folded = word.casefold()
    if word == "/dev/null" or folded == "$null" or os.name == "nt" and folded in {"nul", "nul:"}:
        return None
    if not word or any(char in word for char in "$%`") or not literal and any(char in word for char in "*?[]"):
        return None
    if word.startswith("~"):
        word = str(pathlib.Path(word).expanduser())
    if os.name == "nt" and word.startswith("/") and not word.startswith("//"):
        if word == "/tmp" or word.startswith("/tmp/"):
            return _target(pathlib.Path(tempfile.gettempdir()), word[4:].lstrip("/") or ".")
        drive = re.fullmatch(r"/([A-Za-z])(?:/(.*))?", word)
        if drive:
            return _target(cwd, drive[1] + ":/" + (drive[2] or ""))
        # The remaining POSIX root is outside the project. Keep it distinct from the Windows drive's root.
        return pathlib.PurePosixPath(word)
    if not isinstance(cwd, pathlib.Path) and not pathlib.PureWindowsPath(word).drive:
        return cwd / word.replace(chr(92), "/")
    return _target(cwd, word)


def _copy_targets(cwd, sources, destination, *, literal=False):
    dest = _shell_target(cwd, destination)
    if dest is None:
        return []
    if not isinstance(dest, pathlib.Path):
        return [dest]
    if not dest.is_dir() and len(sources) <= 1 and not destination.endswith(("/", chr(92))):
        return [dest]
    return [_target(dest, pathlib.Path(source).name) for source in sources
            if _shell_target(cwd, source, literal=literal)]


def _powershell_targets(cwd, command, args):
    options, positional = {}, []
    i = 0
    while i < len(args):
        flag, colon, value = args[i].partition(":")
        flag = flag.casefold()
        if flag == "-whatif" and value.casefold() != "$false":
            return []
        if flag in PS_VALUE_OPTIONS:
            if not colon and i + 1 < len(args):
                i += 1
                value = args[i]
            options[flag] = value
        elif not args[i].startswith("-"):
            positional.append(args[i])
        i += 1
    name = next((options[key] for key in ("-literalpath", "-path", "-filepath") if key in options), None)
    if name is None:
        name = positional.pop(0) if positional else ""
    literal = "-literalpath" in options
    names = ([_unquote(name)] if name[:1] in ("'", '"') else name.split(","))
    sources = [_shell_target(cwd, source, literal=literal) for source in names]
    if command in ("copy-item", "move-item"):
        destination = _unquote(options.get("-destination") or next(iter(positional), ""))
        writes = _copy_targets(cwd, names, destination, literal=literal)
        return writes + (sources if command == "move-item" else [])
    if command == "rename-item":
        new_name = _unquote(options.get("-newname") or next(iter(positional), ""))
        return sources + [_shell_target(source.parent, new_name) for source in sources if source]
    if command == "new-item" and "-name" in options:
        folders = sources if name else [cwd]
        return [_shell_target(folder, _unquote(options["-name"])) for folder in folders if folder]
    return sources


def _posix_targets(cwd, command, args):
    if any(arg in ("--help", "--version") for arg in args[:1]):
        return []
    if command in ("cp", "mv", "install"):
        operands, destination = [], ""
        words = iter(args)
        for arg in words:
            if arg == "--":
                operands.extend(words)
                break
            if arg.startswith("--target-directory="):
                destination = arg.partition("=")[2]
            elif arg in ("-t", "--target-directory"):
                destination = next(words, "")
            elif command == "install" and arg in ("-m", "--mode", "-o", "--owner", "-g", "--group"):
                next(words, None)
            elif not arg.startswith("-"):
                operands.append(arg)
        if not destination and len(operands) >= 2:
            destination = operands.pop()
        writes = _copy_targets(cwd, operands, destination) if operands else []
        return writes + ([_shell_target(cwd, arg) for arg in operands] if command == "mv" else [])
    if command == "sed" and any(arg.startswith(("-i", "--in-place")) or re.fullmatch(r"-[Enrsu]+i", arg)
                                for arg in args):
        script_given = any(arg.startswith(("-e", "--expression", "-f", "--file")) for arg in args)
        operands = []
        words = iter(args)
        for arg in words:
            if arg in ("-e", "--expression", "-f", "--file"):
                next(words, None)
            elif not arg.startswith("-"):
                operands.append(arg)
        return [_shell_target(cwd, name) for name in operands[0 if script_given else 1:]]
    if command in {"tee", "rm", "rmdir", "mkdir", "touch", "truncate", "chmod"}:
        consumes = {"-m", "--mode"} if command == "mkdir" else set()
        if command in ("touch", "truncate"):
            consumes |= {"-r", "--reference", "-t", "-d", "--date", "-s", "--size"}
        operands = []
        words = iter(args)
        for arg in words:
            if arg == "--":
                operands.extend(words)
                break
            if arg in consumes:
                next(words, None)
            elif not arg.startswith("-"):
                operands.append(arg)
        return [_shell_target(cwd, arg) for arg in operands[1 if command == "chmod" else 0:]]
    if command == "git":
        for index, arg in enumerate(args):
            if arg == "--output" and index + 1 < len(args):
                return [_shell_target(cwd, args[index + 1])]
            if arg.startswith("--output="):
                return [_shell_target(cwd, arg.partition("=")[2])]
        sub = next((arg for arg in args if not arg.startswith("-")), "")
        rest = args[args.index(sub) + 1:] if sub else []
        if sub in ("checkout", "restore", "rm", "mv"):
            if "--" in rest:
                operands = rest[rest.index("--") + 1:]
            elif sub == "checkout":
                return []  # Without -- the words can name a branch; the end-of-work check covers it.
            else:
                operands, words = [], iter(rest)
                for arg in words:
                    if arg in ("-s", "--source", "--pathspec-from-file"):
                        next(words, None)
                    elif not arg.startswith("-"):
                        operands.append(arg)
            return [_shell_target(cwd, arg) for arg in operands]
        return []
    if command in ("curl", "wget"):
        options = ({"-o", "--output"} if command == "curl" else {"-O", "--output-document"})
        found = []
        for index, arg in enumerate(args):
            if arg in options and index + 1 < len(args):
                found.append(_shell_target(cwd, args[index + 1]))
            elif "=" in arg and arg.partition("=")[0] in options:
                found.append(_shell_target(cwd, arg.partition("=")[2]))
        return found
    if command == "tar" and any(arg in ("-x", "--extract", "--get") or re.fullmatch(r"-?[A-Za-z]*x[A-Za-z]*", arg)
                                for arg in args[:1] + [a for a in args if a.startswith("-")]):
        for index, arg in enumerate(args):
            if arg in ("-C", "--directory") and index + 1 < len(args):
                return [_shell_target(cwd, args[index + 1])]
            if arg.startswith("--directory="):
                return [_shell_target(cwd, arg.partition("=")[2])]
        return [cwd]
    if command == "unzip":
        if "-l" in args or "-v" in args:
            return []
        if "-d" in args and args.index("-d") + 1 < len(args):
            return [_shell_target(cwd, args[args.index("-d") + 1])]
        return [cwd]
    if command == "perl" and any(re.fullmatch(r"-[A-Za-z]*i.*", arg) for arg in args):
        operands, words = [], iter(args)
        for arg in words:
            if arg in ("-e", "-E"):
                next(words, None)
            elif not arg.startswith("-"):
                operands.append(arg)
        return [_shell_target(cwd, name) for name in operands]
    if command == "dd":
        return [_shell_target(cwd, arg[3:]) for arg in args if arg.startswith("of=")]
    return []


PYTHON_NAMES = re.compile(r"python[0-9.]*w?|pyw?")
PYTHON_CODE = re.compile(r"-[bBdEhiIOPqRsStuvVx]*c(.*)")
PYTHON_MODULE = re.compile(r"-[bBdEhiIOPqRsStuvVx]*m(.*)")
QUOTED = re.compile("'([^']*)'|" + chr(34) + "([^" + chr(34) + "]*)" + chr(34))
KEYWORD = re.compile(r"4team1set|4팀1체제", re.IGNORECASE)
WRITE_CALL = re.compile(
    r"write_text|write_bytes|writeFile|appendFile|createWriteStream|copyFile|copyfile|copytree|rename|unlink"
    r"|rmSync|rmdir|mkdir|makedirs|rmtree|shutil[.]|os[.]remove|os[.]replace|[.]touch|truncate"
    r"|WriteAll|AppendAll|::Copy|::Move|::Delete|::Create|::Replace|Set-Content|Add-Content|Out-File"
    r"|New-Item|Remove-Item|Copy-Item|Move-Item|Rename-Item|subprocess|os[.]system|child_process|execSync|spawn",
    re.IGNORECASE)
OPEN_FOR_WRITE = re.compile(r"open\s*\([^)]*['" + chr(34) + r"][rbt]*[wax+]")


def _python_call(command, args):
    """Classify a Python interpreter call however its options and launcher form are written."""
    if not PYTHON_NAMES.fullmatch(command):
        return None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--":
            index += 1
            break
        code, module = PYTHON_CODE.fullmatch(arg), PYTHON_MODULE.fullmatch(arg)
        if code:
            return ("code", code[1] or (args[index + 1] if index + 1 < len(args) else ""))
        if module:
            return ("module", module[1] or (args[index + 1] if index + 1 < len(args) else ""))
        if arg in ("-X", "-W", "--check-hash-based-pycs"):
            index += 2
            continue
        if not arg.startswith("-"):
            break
        index += 1
    if index >= len(args):
        return None
    return ("script", args[index], args[index + 1:])


def _mentions_engine(code):
    folded = code.replace(chr(92), "/").casefold()
    return (ENGINE.as_posix().casefold() in folded
            or any(re.search(r"(?<![\w])" + name + r"(?![\w])", code) for name in ENGINE_MODULES))


def _inline_code(command, args):
    """Return code given inline to an interpreter, or None."""
    call = _python_call(command, args)
    if call and call[0] == "code":
        return call[1]
    if command in ("node", "deno", "bun") or command in ("perl", "ruby"):
        for index, arg in enumerate(args):
            if arg in ("-e", "--eval", "-p", "--print", "-E") and index + 1 < len(args):
                return args[index + 1]
    return None


LITERAL = re.compile(r"[rRbBuU]{0,2}(?:'([^'{}]*)'|" + chr(34) + "([^" + chr(34) + r"{}]*)" + chr(34) + ")")
RUNNER_CALLS = {"subprocess", "os.system", "child_process", "execsync", "spawn"}
CMDLET_CALLS = {"set-content", "add-content", "out-file", "new-item", "remove-item", "copy-item", "move-item",
                "rename-item"}
SHUTIL_WRITES = {"copy", "copy2", "copyfile", "copytree", "move", "rmtree", "make_archive", "unpack_archive"}
DEST_ONLY = {"copy", "copy2", "copyfile", "copytree", "copyfilesync", "copyfile_", "cp", "cpsync", "::copy",
             "unpack_archive"}
BOTH_PATHS = {"move", "rename", "renamesync", "replace", "os.replace", "::move", "::replace"}
MODULE_RECEIVERS = re.compile(r"(?:^|[^\w.])(?:os|shutil|fs|fsp|promises|io|File|Directory|FileUtils|Deno|Bun"
                              r"|require\s*[(]\s*['" + chr(34) + r"](?:node:)?fs(?:/promises)?['" + chr(34)
                              + r"]\s*[)])\s*$")
PATH_RECEIVER = re.compile(r"Path\s*[(]\s*(" + LITERAL.pattern + r")\s*[)]\s*$")


def _call_args(code, start):
    """The top-level arguments of the call whose opening parenthesis is at start."""
    args, level, quote, current = [], 0, None, ""
    for char in code[start:]:
        if quote:
            current += char
            quote = None if char == quote else quote
            continue
        if char in "'" + chr(34):
            quote = char
        elif char in "([{":
            level += 1
            if level == 1:
                continue
        elif char in ")]}":
            level -= 1
            if level == 0:
                args.append(current.strip())
                return [arg for arg in args if arg]
        elif char == "," and level == 1:
            args.append(current.strip())
            current = ""
            continue
        current += char
    return [arg for arg in args + [current.strip()] if arg]


def _literal(arg):
    match = LITERAL.fullmatch(arg.strip())
    return None if match is None else (match[1] if match[1] is not None else match[2])


def _write_sites(code):
    """(name, call start, receiver text, arguments) of every write call; None: a call that runs a program."""
    sites = []
    for match in WRITE_CALL.finditer(code):
        name = match[0].casefold()
        if name in RUNNER_CALLS:
            return None
        rest = code[match.end():]
        if name in CMDLET_CALLS:
            literal = QUOTED.search(rest)
            sites.append((name, None, "", [literal[0]] if literal else []))
            continue
        if name == "shutil.":
            call = re.match(r"(\w+)\s*[(]", rest)
            if not call or call[1] not in SHUTIL_WRITES:
                continue
            name = call[1].casefold()
        else:
            call = re.match(r"\w*\s*[(]", rest)
            if not call:
                continue
            name = (name + call[0].rstrip("( ")).casefold()
        sites.append((name, match.start(), code[:match.start()], _call_args(code, match.end() + call.end() - 1)))
    for match in OPEN_FOR_WRITE.finditer(code):
        sites.append(("open", match.start(), "", _call_args(code, code.index("(", match.start()))))
    return sites


def _inline_targets(cwd, code):
    """The literal paths that the write calls of inline code take as arguments (C1).

    A string elsewhere in the code is not a target. None: a write call whose target is not a literal."""
    if not (WRITE_CALL.search(code) or OPEN_FOR_WRITE.search(code)):
        return []
    sites = _write_sites(code)
    if sites is None:
        return None
    names = []
    for name, _, before, args in sites:
        base = name.removeprefix("::").removeprefix(".").removeprefix("os.")
        if before.endswith(".") or name.startswith("."):
            receiver = before[:-1] if before.endswith(".") else before
            path = PATH_RECEIVER.search(receiver)
            if path:
                names.append(_literal(path[1]))
                if base in BOTH_PATHS or base in ("rename", "replace"):
                    names.append(_literal(args[0]) if args else None)
                continue
            if not MODULE_RECEIVERS.search(receiver):
                return None  # A method of a value the text does not show (p.write_text, f.writeFileSync).
        positions = [1] if base in DEST_ONLY or name in DEST_ONLY else [0, 1] if base in BOTH_PATHS else [0]
        for position in positions:
            names.append(_literal(args[position]) if position < len(args) else None)
    found = []
    for literal in names:
        if not literal:
            return None
        try:
            target = _shell_target(cwd, literal, literal=True)
        except ValueError:
            return None
        if target is None:
            return None
        found.append(target)
    return found


PY_OPENERS = {("", "open"), ("io", "open"), ("codecs", "open")}
PY_OS_WRITES = {"remove": [0], "unlink": [0], "rmdir": [0], "removedirs": [0], "mkdir": [0], "makedirs": [0],
                "truncate": [0], "rename": [0, 1], "replace": [0, 1], "renames": [0, 1]}
PY_SHUTIL_WRITES = {"copy": [1], "copy2": [1], "copyfile": [1], "copytree": [1], "move": [0, 1], "rmtree": [0],
                    "make_archive": [0], "unpack_archive": [1]}
PY_PATH_NAMES = {"Path", "PurePath", "PosixPath", "WindowsPath", "PurePosixPath", "PureWindowsPath"}
# Path methods that write: the receiver is the target; rename and replace also write their first argument.
PY_PATH_WRITES = {"write_text", "write_bytes", "touch", "mkdir", "unlink", "rmdir", "rename", "replace",
                  "symlink_to", "hardlink_to"}
# Methods with these names write only on a path; on a value the code does not show they cannot be placed.
# R04 item 7: rename and replace are also string and table methods (df.rename, 'a'.replace), so they are not listed.
PY_UNKNOWN_WRITES = {"write_text", "write_bytes", "touch", "mkdir", "unlink", "rmdir", "symlink_to", "hardlink_to"}
PY_MODE = re.compile(r"[rwaxbtU+]{1,4}")
PY_RUNNERS = {"subprocess", "pty", "multiprocessing"}
PY_OS_RUNNERS = re.compile(r"system|popen|spawn\w*|exec\w*|fork\w*|posix_spawn\w*|startfile")


def _python_tree(code):
    """The syntax tree of inline Python code, also after the shell's double-quote escapes; None if it does not parse."""
    import ast
    for text in (code, re.sub(r"\\([\"\\$`])", r"\1", code)):
        try:
            return ast.parse(text)
        except (SyntaxError, ValueError):
            continue
    return None


def _python_targets(cwd, code, tree=None):
    """C-B4: the literal paths that inline Python code writes, read from its syntax tree.

    A call shape inside a string literal is text. None: code that does not parse, a call that runs a program, or a
    write whose target is not a literal (refused while on, like any target the hook cannot place)."""
    import ast
    tree = tree or _python_tree(code)
    if tree is None:
        return None

    def literal(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            value = node.value.decode("utf-8", "replace") if isinstance(node.value, bytes) else node.value
            return value or None
        return None

    def dotted(node):
        parts = []
        while isinstance(node, ast.Attribute):
            parts.insert(0, node.attr)
            node = node.value
        return [node.id, *parts] if isinstance(node, ast.Name) else None

    def path_receiver(node):
        """The literal path of Path('a', 'b') / pathlib.Path('a') / (Path('a') / 'b'), or None."""
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            # R04 item 7: Path('materials') / 'x.md' is a literal path when both sides are.
            left, right = path_receiver(node.left), literal(node.right)
            return left + "/" + right if left and right else None
        if not isinstance(node, ast.Call) or node.keywords:
            return None
        name = dotted(node.func)
        if not name or name[-1] not in PY_PATH_NAMES or len(name) > 2 or len(name) == 2 and name[0] != "pathlib":
            return None
        parts = [literal(arg) for arg in node.args]
        return "/".join(parts) if parts and all(parts) else None

    def argument(call, position, keyword=None):
        if keyword:
            for item in call.keywords:
                if item.arg == keyword:
                    return item.value
        return call.args[position] if position < len(call.args) else None

    def writing_mode(node):
        """True, False, or None when the mode is not a literal."""
        if node is None:
            return False
        value = literal(node)
        return None if value is None else any(char in value for char in "wax+")

    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in PY_RUNNERS:
            return None
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = [alias.name for alias in node.names] + ([node.module] if isinstance(node, ast.ImportFrom) else [])
            if any((item or "").split(".")[0] in PY_RUNNERS for item in modules):
                return None
        if not isinstance(node, ast.Call):
            continue
        name = dotted(node.func)
        if name and len(name) == 2 and name[0] == "os" and PY_OS_RUNNERS.fullmatch(name[1]):
            return None
        if name and name[-1] in ("__import__", "import_module") and any(
                (literal(arg) or "").split(".")[0] in PY_RUNNERS for arg in node.args):
            return None
        if name and (("", name[0]) if len(name) == 1 else tuple(name)) in PY_OPENERS:
            mode = writing_mode(argument(node, 1, "mode"))
            if mode is not False:
                names.append(literal(argument(node, 0, "file")) if mode else None)
            continue
        if name and len(name) == 2 and name[0] == "os" and name[1] in PY_OS_WRITES:
            names.extend(literal(argument(node, position)) for position in PY_OS_WRITES[name[1]])
            continue
        if name and len(name) == 2 and name[0] == "shutil" and name[1] in PY_SHUTIL_WRITES:
            names.extend(literal(argument(node, position)) for position in PY_SHUTIL_WRITES[name[1]])
            continue
        if not isinstance(node.func, ast.Attribute):
            continue
        method, receiver = node.func.attr, node.func.value
        path = path_receiver(receiver)
        if method == "open" and path is not None:
            mode = writing_mode(argument(node, 0, "mode"))
            if mode is not False:
                names.append(path if mode else None)
        elif method == "open":
            # Another value's open (ZipFile, Image, a Path in a variable): the first argument is a mode only when it
            # looks like one; a writing mode on a value the code does not show cannot be placed.
            given = next((item.value for item in node.keywords if item.arg == "mode"), None)
            if given is None and node.args and PY_MODE.fullmatch(literal(node.args[0]) or ""):
                given = node.args[0]
            if given is not None and writing_mode(given) is not False:
                names.append(None)
        elif path is not None and method in PY_PATH_WRITES:
            names.append(path)
            if method in ("rename", "replace"):
                names.append(literal(argument(node, 0, "target")))
        elif path is None and method in PY_UNKNOWN_WRITES and dotted(receiver) not in (["os"], ["shutil"]):
            names.append(None)
    found = []
    for value in names:
        if not value:
            return None
        try:
            target = _shell_target(cwd, value, literal=True)
        except ValueError:
            return None
        if target is None:
            return None
        found.append(target)
    return found


def _code_plan(cwd, code, issue="도구에 넘긴 코드의 쓰기 대상"):
    """C-B3: code carried by a tool, checked like inline code: Python when it parses as Python, else the patterns."""
    plan = ShellPlan()
    tree = _python_tree(code)
    found = _python_targets(cwd, code, tree) if tree is not None else _inline_targets(cwd, code)
    if found is None:
        plan.issues.append(issue)
    else:
        plan.targets.extend(found)
    runs = (_python_runs_engine(code, tree) if tree is not None
            else ("(" in code or "import" in code) and _mentions_engine(code))  # A bare path is no code run.
    if runs:
        plan.operations.append((cwd, ("-c", "", [])))  # Code that reaches the engine bypasses the command checks.
        plan.engine_runs = True
    return plan


# R04 item 5: calls that run other code. Reading an engine file (open, read_text, print) is no engine run.
PY_RUN_CALLS = {"exec", "eval", "compile", "run_path", "run_module", "__import__", "import_module", "system",
                "popen", "startfile", "spawn"}
PY_PROCESS_MODULES = {"subprocess", "runpy", "pty", "multiprocessing", "importlib", "os", "builtins"}


def _python_runs_engine(code, tree=None):
    """R04 item 5: Python code runs the engine when it imports an engine module or runs an engine script.

    Running is an import, runpy, a process call or exec, eval and compile whose text names the engine; a call that only
    reads an engine file does not run it. Code that does not parse keeps the text rule."""
    import ast
    tree = tree or _python_tree(code)
    if tree is None:
        return _mentions_engine(code)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = [alias.name for alias in node.names] + ([node.module] if isinstance(node, ast.ImportFrom)
                                                              and node.module else [])
            if any(item.split(".")[0] in ENGINE_MODULES or item.split(".")[-1] in ENGINE_MODULES
                   for item in modules):
                return True
            continue
        if not isinstance(node, ast.Call):
            continue
        func, parts = node.func, []
        while isinstance(func, ast.Attribute):
            parts.insert(0, func.attr)
            func = func.value
        if isinstance(func, ast.Name):
            parts.insert(0, func.id)
        runs = bool(parts) and (parts[-1] in PY_RUN_CALLS or parts[-1].startswith(("exec", "spawn", "posix_spawn"))
                                and parts[0] == "os" or parts[0] in PY_PROCESS_MODULES - {"os", "builtins"})
        if not runs:
            continue
        text = " ".join(item.value for item in ast.walk(node)
                        if isinstance(item, ast.Constant) and isinstance(item.value, str))
        names = " ".join(item.id for item in ast.walk(node) if isinstance(item, ast.Name))
        if _mentions_engine(text + " " + names):
            return True
    return False


def _engine_operation(cwd, command, args):
    call = _python_call(command, args)
    if call is None:
        return None
    if call[0] == "code":
        return ("-c", "", []) if _python_runs_engine(call[1]) else None
    if call[0] == "module":
        return ("-m", call[1], []) if call[1].split(".")[0] in ENGINE_MODULES else None
    _, first, args = call
    script = _shell_target(cwd, first)
    if not script or script.parent != ENGINE:
        return None
    if script.name == "start_standard_worker.py":
        # The shell removes quotes around values in --name="value", just as for --name "value".
        normalized = []
        for arg in args:
            flag, equals, value = arg.partition("=")
            normalized.append(flag + equals + _unquote(value) if equals and flag.startswith("--") else arg)
        args = normalized
    action, rest = (args[0], args[1:]) if args else ("", [])
    if script.name == "workpacks.py" and action not in (
            "", "check", "status", "metaprompt", "dispatch-brief", "audit-handoffs",
            "verify-writing-input", "selftest", "-h", "--help"):
        return script.name, action, rest
    if (script.name == "recommend.py" and action in {"listen", "record", "correct", "learn"}
            or script.name == "archive_worker.py" and action == "finish"
            or script.name in {"start_standard_worker.py", "four_team_roles.py"}
            and action not in {"-h", "--help", "help", "status", "selftest"}):
        return script.name, action, rest
    return None


POWERSHELL_ALIASES = {"sc": "set-content", "ac": "add-content", "clc": "clear-content", "ni": "new-item",
                      "ri": "remove-item", "del": "remove-item", "erase": "remove-item", "rd": "remove-item",
                      "copy": "copy-item", "cpi": "copy-item", "move": "move-item", "mi": "move-item",
                      "ren": "rename-item", "rni": "rename-item"}
WRAPPERS = {"command", "exec", "nohup", "time", "call", "builtin", "sudo", "doas", "nice", "start",
            "start-process", "saps"}
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
POSIX_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
WINDOWS_SHELLS = {"pwsh", "powershell"}
PACKAGE_RUNNERS = {"npx", "pnpx", "bunx"}
DLX_RUNNERS = {"pnpm", "yarn", "bun", "npm"}
OPAQUE = object()


class ShellPlan:
    """What a shell command would write, run or deliver, as far as its text shows."""

    def __init__(self):
        self.targets, self.operations, self.issues, self.deliveries = [], [], [], []
        # opaque: segments whose program or script is built at run time (E2); engine_runs: runs an engine tool (E6).
        self.opaque, self.engine_runs = [], False

    def merge(self, other):
        for name in ("targets", "operations", "issues", "deliveries", "opaque"):
            getattr(self, name).extend(getattr(other, name))
        self.engine_runs = self.engine_runs or other.engine_runs


def _shell_name(word):
    name = pathlib.PurePosixPath(_unquote(word).replace(chr(92), "/")).name.casefold()
    return re.sub(r"[.](?:exe|cmd|bat|ps1|com)$", "", name)


# A word whose value is computed when the shell runs: a variable, a cmd %VAR%, a backtick or a $(...) result.
COMPUTED = re.compile(r"[$`]|%[^%\s]+%")
OPAQUE_PROGRAMS = {"iex", "invoke-expression", "eval", "invoke-command", "icm", "start-job", "sajb",
                   "start-threadjob", "invoke-item", "ii"}
START_PROCESS = {"start-process", "saps"}
START_PROCESS_VALUES = {"-filepath", "-argumentlist", "-workingdirectory", "-verb", "-windowstyle", "-credential",
                        "-redirectstandardinput", "-redirectstandardoutput", "-redirectstandarderror",
                        "-environment"}


def _computed(word):
    return bool(COMPUTED.search(_unquote(word))) if word not in ("%", "?") else False


def _start_process(words):
    """Start-Process with named parameters in any order: the program and its argument list."""
    program, arguments, folder, rest, writes = None, [], None, [], []
    items = iter(words[1:])
    for raw in items:
        flag = _unquote(raw).casefold()
        colon, inline = False, ""
        if flag.startswith("-") and ":" in flag:
            # A named argument may carry its value after a colon (-RedirectStandardOutput:out.txt).
            flag, _, inline = flag.partition(":")
            colon, inline = True, _unquote(raw).partition(":")[2]
        matches = [name for name in START_PROCESS_VALUES if len(flag) >= 3 and name.startswith(flag)]
        if flag.startswith("-") and len(matches) == 1:
            value = inline if colon else next(items, "")
            if matches[0] == "-filepath":
                program = value
            elif matches[0] == "-argumentlist":
                arguments = [part for part in re.split(r"[\s,]+", _unquote(value)) if part]
            elif matches[0] == "-workingdirectory":
                folder = _unquote(value)
            elif matches[0] in ("-redirectstandardoutput", "-redirectstandarderror"):
                writes.append(value)  # R04 item 3: the named files are written.
        elif flag.startswith("-"):
            continue
        elif program is None:
            program = raw
        else:
            rest.append(raw)
    if program is None:
        return [], folder, writes
    return [program, *(arguments or [_unquote(item) for item in rest])], folder, writes


def _unwrap(words):
    """Drop environment assignments and command wrappers that only start the next word.

    Returns the remaining words and what the wrappers said: folders to change to (env -C, Start-Process
    -WorkingDirectory), and whether a wrapper starts the next word as a program."""
    words = list(words)
    info = {"chdir": [], "started": False, "writes": []}
    while words:
        first = _unquote(words[0])
        if ASSIGNMENT.match(first):
            words.pop(0)
            continue
        name = _shell_name(words[0])
        if name == "env":
            words.pop(0)
            info["started"] = True
            while words:
                item = _unquote(words[0])
                if item in ("-C", "--chdir") or item.startswith("--chdir="):
                    # The working folder of the started program changes (C8).
                    if item.startswith("--chdir="):
                        info["chdir"].append(item.partition("=")[2])
                        del words[:1]
                    else:
                        info["chdir"].append(_unquote(words[1]) if len(words) > 1 else "")
                        del words[:2]
                elif item in ("-u", "--unset"):
                    del words[:2]
                elif item in ("-S", "--split-string") and len(words) > 1:
                    words = [match[0] for match in SHELL_TOKENS.finditer(_unquote(words[1]))
                             if match.lastgroup == "word"] + words[2:]
                elif item.startswith("-") or ASSIGNMENT.match(item):
                    words.pop(0)
                else:
                    break
            continue
        if name in START_PROCESS:
            words, folder, writes = _start_process(words)
            info["writes"].extend(writes)
            info["started"] = True
            if folder is not None:
                info["chdir"].append(folder)
            continue
        if name in WRAPPERS:
            words.pop(0)
            info["started"] = True
            while words and _unquote(words[0]).startswith(("-", "/")):
                option = _unquote(words.pop(0))
                if option in ("-n", "--adjustment", "-u", "--user") and words:
                    words.pop(0)
            continue
        break
    return words, info


def _nested_command(words):
    """The command string that a shell program runs (-c, -Command, /c), OPAQUE, or None."""
    name, args = _shell_name(words[0]), words[1:]
    for index, raw in enumerate(args):
        arg = _unquote(raw).casefold()
        rest = args[index + 1:]
        inner = (_unquote(rest[0]) if len(rest) == 1 else " ".join(rest)) if rest else ""
        if name in POSIX_SHELLS and re.fullmatch(r"-[a-z]*c[a-z]*", arg):
            return _unquote(rest[0]) if rest else ""
        if name in WINDOWS_SHELLS:
            if len(arg) >= 2 and "-command".startswith(arg):
                return inner
            if len(arg) >= 2 and ("-encodedcommand".startswith(arg) or arg == "-ec"):
                return OPAQUE
        if name == "cmd" and arg in ("/c", "/k", "/r"):
            return inner
    return None


def _agent_package(word):
    # The package itself or a pinned version of it; @openai/codex-tools is another package.
    folded = word.casefold()
    return any(folded == name or folded.startswith(name + "@") for name in AGENT_PACKAGES)


def _agent_script(script):
    """A node script is an agent program only inside an agent package or under an agent program's exact name."""
    parts = script.replace(chr(92), "/").casefold().split("/")
    for name in AGENT_PACKAGES:
        scope, package = name.split("/")
        if any(part == scope and parts[index + 1:index + 2] == [package] for index, part in enumerate(parts)):
            return True
    return re.sub(r"[.](?:c|m)?js$", "", _shell_name(script)) in AGENT_PROGRAMS


def _starts_agent(name, args):
    if name in AGENT_PROGRAMS:
        return not (len(args) == 1 and args[0] in ("--version", "-V", "--help", "-h", "help"))
    if name in PACKAGE_RUNNERS or name in DLX_RUNNERS and args[:1] in (["dlx"], ["x"], ["exec"]):
        return any(_agent_package(arg) for arg in args)
    if name == "node":
        found = _script_word("node", args)  # L-2: the script, not the value of an option before it.
        return bool(found) and found[0] == "path" and _agent_script(found[1])
    return False


def _enter_only(args):
    """orca terminal send --terminal <handle> --enter: submit what a tab already holds, with no text."""
    rest, words = [], iter(args[2:])
    for arg in words:
        flag = arg.partition("=")[0]
        if flag in ("--terminal", "--environment") and "=" not in arg:
            next(words, None)
        elif flag not in ("--terminal", "--environment", "--enter", "--json"):
            rest.append(arg)
    return args[:2] == ["terminal", "send"] and "--enter" in args and not rest


def _option_value(args, *names):
    for index, arg in enumerate(args):
        flag, equals, value = arg.partition("=")
        if flag in names and equals:
            return value
        if arg in names and index + 1 < len(args):
            return args[index + 1]
    return None


PS_ASSIGNMENT = re.compile(r"[$][\w:{}]+")
PS_ASSIGNMENT_INLINE = re.compile(r"([$][\w:{}]+)[-+*/?]?=(.*)", re.DOTALL)
ASSIGN_OPERATORS = {"=", "+=", "-=", "*=", "/=", "??="}
OPAQUE_TEXT = re.compile(r"\[scriptblock\]|::Create\s*\(|Diagnostics[.]Process|::Start\s*\(|New-Object\s+-?Com",
                         re.IGNORECASE)
INTERPRETERS = {"node", "deno", "bun", "perl", "ruby", "php", "lua", "tclsh", "osascript", "wscript", "cscript",
                "mshta", "rundll32", "regsvr32"}
NODE_RUNTIMES = {"node", "deno", "bun"}
# node options that take a value before the script (the same list as dispatch-speed-hook.cjs).
NODE_VALUE_OPTIONS = {"-r", "--require", "--import", "--loader", "--experimental-loader", "-C", "--conditions",
                      "--input-type", "--title", "--env-file", "--inspect-port", "--disable-warning", "--watch-path",
                      "--redirect-warnings"}


FULLY_COMPUTED = re.compile(r"[$][{]?[\w:]+[}]?|[$][(].*[)]|`[^`]*`|%[^%\s]+%", re.DOTALL)
BARE_VARIABLE = re.compile(r"[$][\w:{}.\[\]]+")


def _script_word(command, args):
    """(kind, word): the script path ("path") or inline code ("code") an interpreter runs, or None (E2)."""
    call = _python_call(command, args)
    if call is not None:
        return ("code", call[1]) if call[0] == "code" else ("path", call[1])
    if command in INTERPRETERS:
        skip = False
        for index, arg in enumerate(args):
            if skip:
                skip = False
                continue
            if arg in ("-e", "--eval", "-p", "--print", "-E") and index + 1 < len(args):
                return "code", args[index + 1]
            if command in NODE_RUNTIMES and arg in NODE_VALUE_OPTIONS:
                skip = True  # L-2: the value of -r, --require, --import ... is not the script.
                continue
            if not arg.startswith("-"):
                return "path", arg
        return None
    if command in POSIX_SHELLS and not any(re.fullmatch(r"-[a-z]*c[a-z]*", arg) for arg in args):
        positional = [arg for arg in args if not arg.startswith("-")]
        return ("path", positional[0]) if positional else None
    if command in WINDOWS_SHELLS:
        for index, arg in enumerate(args):
            folded = arg.casefold()
            if len(folded) >= 2 and "-file".startswith(folded) and index + 1 < len(args):
                return "path", args[index + 1]
            if len(folded) >= 2 and ("-command".startswith(folded) or "-encodedcommand".startswith(folded)):
                return None  # -Command text is parsed as a nested command, -EncodedCommand is refused there.
        positional = [arg for arg in args if not arg.startswith("-")]
        return ("path", positional[0]) if positional else None
    return None


# R04 item 4 (the dispatch hook's rule): a literal script file names the interpreter that a computed word stands for.
SCRIPT_FILES = {".py": "python", ".js": "node", ".cjs": "node", ".mjs": "node", ".ps1": "pwsh", ".sh": "bash"}
INTERPRETER_VALUE_OPTIONS = {"-X", "-W"}


def _computed_interpreter(words):
    """The interpreter a computed program word stands for when a literal script file follows it, or None."""
    index = 1
    while index < len(words):
        word = _unquote(words[index])
        if word in INTERPRETER_VALUE_OPTIONS or word in NODE_VALUE_OPTIONS:
            index += 2
            continue
        if word.startswith("-"):
            index += 1
            continue
        suffix = pathlib.PurePosixPath(word.replace(chr(92), "/")).suffix.casefold()
        return SCRIPT_FILES.get(suffix) if not _computed(word) else None
    return None


def _computed_script(command, args):
    found = _script_word(command, args)
    if found is None:
        return False
    kind, word = found
    return _computed(word) if kind == "path" else bool(FULLY_COMPUTED.fullmatch(word.strip()))


def _git_globals(directory, args):
    """git's own options before the subcommand: -C changes the folder; --git-dir and --work-tree move the tree."""
    rest, moved = list(args), False
    while rest and rest[0].startswith("-"):
        option = rest.pop(0)
        if option == "-C" and rest:
            value = rest.pop(0)
            if _computed(value):
                directory = None  # The folder is named only when the command runs.
                continue
            if directory is not None:
                directory = _shell_target(directory, value) or directory
        elif option in ("-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env") and rest:
            value = rest.pop(0)
            moved = moved or option in ("--git-dir", "--work-tree")
        elif option.startswith(("--git-dir=", "--work-tree=")):
            moved = True
    return directory, rest, moved


# R04 item 1: here-document bodies are cut out of the command text before it is read; each body is kept under a
# placeholder word that stands for its delimiter. The mark is new in every process, so no text can name a body.
HEREDOC_MARK = "__ao_heredoc_" + secrets.token_hex(4) + "_"
_HEREDOCS = {}
HEREDOC_WORD_END = set(" " + chr(9) + chr(10) + chr(13) + ";&|<>()")


def _heredoc_delimiter(raw, index):
    """The delimiter word of a here-document that starts at index: (end, delimiter, quoted)."""
    word, quoted = [], False
    while index < len(raw) and raw[index] not in HEREDOC_WORD_END:
        char = raw[index]
        if char in "'" + chr(34):
            close = raw.find(char, index + 1)
            close = len(raw) if close < 0 else close
            word.append(raw[index + 1:close])
            quoted, index = True, close + 1
        elif char == chr(92):
            word.append(raw[index + 1:index + 2])
            quoted, index = True, index + 2
        else:
            word.append(char)
            index += 1
    return index, "".join(word), quoted


def _cut_heredocs(raw):
    """R04 item 1: the command text with every here-document body cut out.

    A body is the lines after the line of its << or <<- redirect up to the delimiter line. It is cut at every
    nesting level that runs commands (the top, $( ... ), backticks), also inside a double-quoted word that holds a
    substitution. Text inside quotes, arithmetic $(( ... )) and comments holds no here-document; <<< is a
    here-string, one data word."""
    out, pending, stack, index = [], [], [["top", 0]], 0
    while index < len(raw):
        char, kind = raw[index], stack[-1][0]
        if kind == "squote":
            out.append(char)
            if char == "'":
                stack.pop()
            index += 1
            continue
        if char == chr(92):
            out.append(raw[index:index + 2])
            index += 2
            continue
        if kind == "dquote":
            if char == chr(34):
                stack.pop()
            elif raw.startswith("$((", index) or raw.startswith("$(", index):
                arith = raw.startswith("$((", index)
                stack.append(["arith" if arith else "subst", 0])
                out.append(raw[index:index + (3 if arith else 2)])
                index += 3 if arith else 2
                continue
            elif char == "`":
                stack.append(["btick", 0])
            out.append(char)
            index += 1
            continue
        if char == "'" and kind != "arith":
            stack.append(["squote", 0])
        elif char == chr(34):
            stack.append(["dquote", 0])
        elif raw.startswith("$((", index) or raw.startswith("$(", index):
            arith = raw.startswith("$((", index)
            stack.append(["arith" if arith else "subst", 0])
            out.append(raw[index:index + (3 if arith else 2)])
            index += 3 if arith else 2
            continue
        elif char == "`":
            if kind == "btick":
                stack.pop()
            else:
                stack.append(["btick", 0])
        elif char == "(" and kind in ("subst", "arith"):
            stack[-1][1] += 1
        elif char == ")" and kind in ("subst", "arith"):
            if stack[-1][1]:
                stack[-1][1] -= 1
            else:
                stack.pop()
                if kind == "arith" and raw.startswith("))", index):
                    out.append(")")
                    index += 1  # $(( ... )) ends with two parentheses.
        elif char == "#" and kind != "arith" and (index == 0 or raw[index - 1] in " " + chr(9) + chr(10) + ";&|("):
            end = raw.find(chr(10), index)
            end = len(raw) if end < 0 else end
            out.append(raw[index:end])
            index = end
            continue
        elif raw.startswith("<<<", index):
            out.append("<<<")  # A here-string: the next word is its data.
            index += 3
            continue
        elif raw.startswith("<<", index) and kind != "arith":
            start = index + 2
            strip = raw.startswith("-", start)
            start += 1 if strip else 0
            while start < len(raw) and raw[start] in " " + chr(9):
                start += 1
            end, delimiter, quoted = _heredoc_delimiter(raw, start)
            if delimiter and not delimiter.startswith(HEREDOC_MARK):
                word = HEREDOC_MARK + str(len(_HEREDOCS))
                _HEREDOCS[word] = None
                pending.append((word, delimiter, strip, quoted))
                out.append("<< " + word)
                index = end
                continue
        elif char == chr(10) and pending:
            out.append(char)
            index += 1
            for word, delimiter, strip, quoted in pending:
                lines = []
                while index < len(raw):
                    end = raw.find(chr(10), index)
                    end = len(raw) if end < 0 else end
                    line = raw[index:end].rstrip(chr(13))
                    line = line.lstrip(chr(9)) if strip else line
                    index = end + 1
                    if line == delimiter:
                        break
                    lines.append(line)
                _HEREDOCS[word] = (quoted, chr(10).join(lines))
            pending.clear()
            continue
        out.append(char)
        index += 1
    for word, _, _, quoted in pending:
        _HEREDOCS[word] = (quoted, "")
    return "".join(out)


def _restore_heredocs(text):
    """Text with each placeholder word replaced by its body (for the switch phrase check of delivered text)."""
    if not text or HEREDOC_MARK not in text:
        return text
    return re.sub(re.escape(HEREDOC_MARK) + r"[0-9]+", lambda match: (_HEREDOCS.get(match[0]) or (False, ""))[1],
                  text)


def _substitution_end(raw, start):
    """The index of the ) that closes the $( opened before start; quotes inside are respected (R04)."""
    level, quote, index, nested = 0, None, start, []
    while index < len(raw):
        char = raw[index]
        if quote == "'":
            quote = None if char == "'" else quote
        elif quote == chr(34):
            if char in (chr(92), "`"):
                index += 1
            elif raw.startswith("$(", index):
                nested.append(level)
                level, quote = 0, None
                index += 1
            elif char == chr(34):
                quote = None
        elif char in ("'", chr(34)):
            quote = char
        elif char == chr(92):
            index += 1
        elif char == "(":
            level += 1
        elif char == ")":
            if level:
                level -= 1
            elif nested:
                level, quote = nested.pop(), chr(34)
            else:
                return index
        index += 1
    return len(raw)


def _substitutions(raw, quotes=True):
    """Spans and command text inside $(...) and backticks; they run before the command that holds them.

    quotes=False: the body of an unquoted here-document, where quotes are plain characters and a backslash keeps the
    next character as text."""
    found, index, quote = [], 0, None
    while index < len(raw):
        char = raw[index]
        if quote == "'":
            quote = None if char == "'" else quote
        elif char == chr(92):
            index += 2
            continue
        elif quotes and char == chr(34):
            quote = None if quote == chr(34) else chr(34)
        elif quotes and char == "'" and quote is None:
            quote = "'"
        elif (quotes and quote is None and char == "#"
              and (index == 0 or raw[index - 1].isspace() or raw[index - 1] in ";&|(")):
            end = raw.find(chr(10), index)
            index = end if end >= 0 else len(raw)
        elif raw.startswith("$(", index):
            end = _substitution_end(raw, index + 2)
            found.append((index, end + 1, raw[index + 2:end]))
            index = end
        elif char == "`" and index + 1 < len(raw) and not raw[index + 1].isspace():
            end = raw.find("`", index + 1)
            if end > index:
                found.append((index, end + 1, raw[index + 1:end]))
                index = end
        index += 1
    return found


SUBSTITUTION_MARK = "__ao_substitution_" + secrets.token_hex(4) + "_"
SUBSTITUTION_TOKEN = re.compile(r"[$][(]" + SUBSTITUTION_MARK + r"[0-9]+[)]")


def _mask_substitutions(raw):
    """Keep the outer word's boundaries and its computed value while hiding inner quotes and separators."""
    pieces, masked, offset = [], {}, 0
    for start, end, inner in _substitutions(raw):
        word = f"$({SUBSTITUTION_MARK}{len(masked)})"
        pieces.extend((raw[offset:start], word))
        masked[word] = (raw[start:end], inner)
        offset = end
    return "".join([*pieces, raw[offset:]]), masked


def _segment(plan, directory, words, depth, called=False):
    words = list(words)
    while words:
        first = _unquote(words[0])
        if first in ("{", "(", "}", ")", "&"):
            # Grouping and the PowerShell call operator: the next word is the program (& { ... } runs its body).
            called = called or first == "&"
            words.pop(0)
        elif first in (".", "source") and len(words) > 1:
            called = True  # Dot-sourcing runs the script in this shell.
            words.pop(0)
        elif first.startswith("(") and not first.startswith("(["):
            words[0] = words[0][1:]
        elif PS_ASSIGNMENT.fullmatch(first) and len(words) > 1 and words[1] in ASSIGN_OPERATORS:
            del words[:2]  # $x = <command>: the right side still runs.
        elif PS_ASSIGNMENT_INLINE.fullmatch(first):
            value = PS_ASSIGNMENT_INLINE.fullmatch(first)[2]
            words = ([value] if value else []) + words[1:]
            if not value:
                continue
            if len(words) == 1:
                return  # $x='value': a value, not a command.
        else:
            break
    words, info = _unwrap(words)
    for name in info["writes"]:
        plan.targets.append(_shell_target(directory, _unquote(name), literal=name[:1] in ("'", '"')))
    if not words:
        return
    text = " ".join(words)
    for folder in info["chdir"]:
        if _computed(folder):
            plan.opaque.append(text)
            return
        directory = _shell_target(directory, folder) or directory
    started = called or info["started"]
    program = words[0]
    stand_in = _computed_interpreter(words) if _computed(program) and not OPAQUE_TEXT.search(program) else None
    if stand_in:
        # R04 item 4: a computed interpreter word followed by a literal script file is judged by that script.
        words = [stand_in, *words[1:]]
        program = stand_in
    if _computed(program) or program.startswith("(") or OPAQUE_TEXT.search(program):
        # The program is built at run time (E2): $o, & $o, `...`, $(...), %VAR%, script blocks.
        # A bare PowerShell variable with nothing after it only prints its value.
        if len(words) > 1 or started or not BARE_VARIABLE.fullmatch(_unquote(program)):
            plan.opaque.append(text)
        return
    command = _shell_name(program)
    command = POWERSHELL_ALIASES.get(command, command)
    args = [_unquote(word) for word in words[1:]]
    if command in OPAQUE_PROGRAMS or OPAQUE_TEXT.search(text) or _computed_script(command, args):
        plan.opaque.append(text)
        return
    nested = _nested_command(words) if command in POSIX_SHELLS | WINDOWS_SHELLS | {"cmd"} else None
    if nested is OPAQUE:
        plan.issues.append("셸 프로그램에 넘긴 명령")
    elif nested is not None:
        if depth >= 4:
            plan.issues.append("여러 겹으로 감싼 셸 명령")
        else:
            plan.merge(_shell_plan(directory, nested, depth + 1))
    if command == "git":
        git_directory, rest, moved = _git_globals(directory, args)
        found = _posix_targets(git_directory or directory, "git", rest)
        sub = next(iter(rest), "")
        if git_directory is None and found:
            plan.issues.append("이름을 알 수 없는 폴더(git -C)에서의 쓰기 대상")
        if moved and sub in ("checkout", "restore", "rm", "mv", "reset", "clean", "stash", "apply", "am"):
            plan.issues.append("git의 작업 위치 옵션이 바꾼 쓰기 대상")
        plan.targets.extend(found)
    elif command in POWERSHELL_WRITERS:
        parts = [word for word in words[1:] if not re.fullmatch(r"/[A-Za-z?]", _unquote(word))]
        plan.targets.extend(_powershell_targets(directory, command, parts))
    else:
        plan.targets.extend(_posix_targets(directory, command, args))
    code = _inline_code(command, args)
    dotnet = re.search(r"::(?:WriteAll|AppendAll|Copy|Move|Delete|Create|Replace)", text)
    python = code is not None and (_python_call(command, args) or ("",))[0] == "code"
    if code is not None or dotnet:
        # C-B4: Python code is read from its syntax tree; node -e and the rest keep the call patterns.
        found = _python_targets(directory, code) if python else _inline_targets(directory, code if code is not None
                                                                                 else text)
        if found is None:
            plan.issues.append("인라인 코드의 쓰기 대상")
        else:
            plan.targets.extend(found)
    operation = _engine_operation(directory, command, args)
    if operation is not None:
        plan.operations.append((directory, operation))
    if operation is not None or _runs_engine(directory, command, args):
        plan.engine_runs = True
    if command == "orca":
        if args[:2] in (["terminal", "close"], ["orchestration", "worker-release"],
                        ["orchestration", "worker-start"], ["orchestration", "worker-stop"],
                        ["orchestration", "worker-abandon"], ["orchestration", "dispatch"],
                        ["orchestration", "task-update"], ["orchestration", "reset"]):
            plan.operations.append((directory, ("orca", args[1], args[2:])))
        if args[:2] == ["worktree", "rm"]:
            plan.operations.append((directory, ("orca", "worktree-rm", args[2:])))
        if args[:2] in (["terminal", "send"], ["terminal", "paste"]):
            plan.deliveries.append(("terminal", _option_value(args, "--text") or text,
                                    _option_value(args, "--terminal"), _enter_only(args)))
        if args[:2] == ["terminal", "create"]:
            plan.deliveries.append(("agent", _option_value(args, "--command") or "", None, False))
    if _starts_agent(command, args):
        plan.deliveries.append(("agent", text, None, False))
    return command, args


def _runs_engine(directory, command, args):
    """Any run of an engine script or module, read-only actions included (E6)."""
    call = _python_call(command, args)
    if call is None:
        found = _script_word(command, args) if command in INTERPRETERS else None
        words = [found[1]] if found and found[0] == "path" else []
        return command in INTERPRETERS and any(
            (_shell_target(directory, arg) or pathlib.Path()).parent == ENGINE for arg in words + args[:3]
            if not arg.startswith("-") and not _computed(arg))
    if call[0] == "code":
        return _python_runs_engine(call[1])
    if call[0] == "module":
        return call[1].split(".")[0] in ENGINE_MODULES
    script = _shell_target(directory, call[1])
    return bool(script) and script.parent == ENGINE


def _receives_script(command, args):
    """What a here-document body is to the program that reads it: "shell", "code" or None (data) (R04 item 1)."""
    if command in POSIX_SHELLS and not any(re.fullmatch(r"-[a-z]*c[a-z]*", arg) for arg in args):
        return "shell" if _script_word(command, args) is None else None
    call = _python_call(command, args)
    if PYTHON_NAMES.fullmatch(command) and (call is None or call[0] == "script" and call[1] == "-"):
        return "code"
    if command in INTERPRETERS and _script_word(command, args) is None:
        return "code"
    return None


def _heredoc_plan(directory, body, quoted, found, depth):
    """R04 item 1: a here-document body is data, unless the shell that receives it runs it as its script."""
    plan = ShellPlan()
    if depth >= 4:
        plan.issues.append("여러 겹으로 감싼 셸 명령")
        return plan
    receiver = _receives_script(*found) if found else None
    if receiver == "shell":
        plan.merge(_shell_plan(directory, body, depth + 1))
        return plan
    if receiver == "code":
        plan.merge(_code_plan(directory, body, "here-document로 넘긴 코드의 쓰기 대상"))
    if not quoted:
        # With an unquoted delimiter the shell runs the substitutions of the body before the program reads it.
        for _, _, inner in _substitutions(body, quotes=False):
            plan.merge(_shell_plan(directory, inner, depth + 1))
    return plan


FOLDER_PUSH = {"pushd", "push-location"}
FOLDER_POP = {"popd", "pop-location"}


def _shell_plan(cwd, raw, depth=0):
    if not isinstance(raw, str):
        raise ValueError("Missing shell command")
    raw = _cut_heredocs(raw)
    plan = ShellPlan()
    raw, masked = _mask_substitutions(raw)
    segment = []
    directory = cwd
    called = lost = False
    stack = []  # R04 item 6: the folders that pushd and Push-Location left behind.
    tokens = [(token.lastgroup, token[0]) for token in SHELL_TOKENS.finditer(raw)]
    for kind, value in [*tokens, ("separator", ";")]:
        if kind == "other" and value == "&":
            # A lone & ends a command (cmd, bash background) or calls the next word (PowerShell).
            kind = "separator"
        if kind != "separator":
            segment.append((kind, value))
            continue
        words, bodies = [], []
        part = ShellPlan()
        for marker in SUBSTITUTION_TOKEN.findall(" ".join(word for _, word in segment)):
            if marker not in masked:
                continue
            if depth >= 4:
                part.issues.append("여러 겹으로 감싼 셸 명령")
            else:
                part.merge(_shell_plan(directory, masked[marker][1], depth + 1))
        stream = iter(segment)
        for token, word in stream:
            if token in ("input", "redirect") and "&" not in word.lstrip("&"):
                dest_kind, dest = next(stream, (None, ""))
                if token == "redirect" and dest_kind == "word":
                    part.targets.append(_shell_target(directory, _unquote(dest), literal=dest[:1] in ("'", '"')))
                elif token == "input" and dest_kind == "word" and _HEREDOCS.get(dest):
                    bodies.append(_HEREDOCS[dest])
            elif token == "word":
                words.append(word)
        segment.clear()
        found = _segment(part, directory, words, depth, called) if words else None
        for quoted, body in bodies:
            part.merge(_heredoc_plan(directory, body, quoted, found, depth))
        if lost and (any(t is not None for t in part.targets) or part.operations):
            # After cd to a folder the text does not name, relative writes and engine commands cannot be placed.
            part.issues.append("이름을 알 수 없는 폴더로 옮긴 뒤의 쓰기 대상")
        plan.merge(part)
        called = value == "&"
        if not found:
            continue
        command, args = found
        if value in {"|", "||"}:
            continue
        if command in FOLDER_POP:
            if stack:
                directory, lost = stack.pop()
            continue
        if command == "pushd" and not args and stack:
            (directory, lost), stack[-1] = stack[-1], (directory, lost)
            continue
        if command in {"cd", "set-location"} | FOLDER_PUSH and args:
            directories = args[1:] if args[0].casefold() in {"-path", "-literalpath"} else args
            if directories:
                if _computed(directories[0]):
                    if command in FOLDER_PUSH:
                        stack.append((directory, lost))
                    lost = True
                    continue
                found = _shell_target(directory, directories[0])
                virtual = not isinstance(found, pathlib.Path)
                if found and (virtual or found.is_dir()):
                    if command in FOLDER_PUSH:
                        stack.append((directory, lost))
                    directory = found
                    # With && the next command only runs if the shell entered the unmapped folder.
                    lost = lost or (virtual and value != "&&")
    plan.targets = [target for target in plan.targets if target is not None]
    if masked:
        # Delivery checks still inspect the original input text for the switch phrase.
        plan.deliveries = [(kind, SUBSTITUTION_TOKEN.sub(lambda m: masked.get(m[0], (m[0],))[0], text), terminal, enter)
                           for kind, text, terminal, enter in plan.deliveries]
    plan.deliveries = [(kind, _restore_heredocs(text), terminal, enter)
                       for kind, text, terminal, enter in plan.deliveries]
    return plan


def _protected(path, state_file):
    return any(_inside(path, folder) or _inside(folder, path)
               for folder in (state.private_state_dir(), state_file if not os.environ.get(state.TEST_STATE_DIR)
                              else state_file.parent))


def _relative_paths(paths):
    if not isinstance(paths, list):
        raise ValueError("Expected a list of project-relative paths")
    for value in paths:
        if not isinstance(value, str) or not value:
            raise ValueError("Invalid project-relative path")
        relative = pathlib.PurePosixPath(value.replace(chr(92), "/"))
        if relative.is_absolute() or ".." in relative.parts or any(":" in part for part in relative.parts):
            raise ValueError("Invalid project-relative path")
        yield value, relative


def _matches_path(target, project, value):
    entry = _target(project, value)
    if not _inside(entry, project):
        raise ValueError("Output path escapes the project")
    return target == entry or ((value.endswith(("/", chr(92))) or entry.is_dir()) and _inside(target, entry))


def _in_output_paths(target, project, paths):
    return any(_matches_path(target, project, value) for value, _ in _relative_paths(paths))


def _main_config_paths(target, project, lecture):
    try:
        config = json.loads((project / PROJECT_POLICY).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return False
    for value, relative in _relative_paths(config.get("main_paths", [])):
        parts = relative.parts
        if parts[:1] == ("**",):
            # A leading ** means the current work folder, as determined by the ledger or registry.
            base, parts = lecture, parts[1:]
        else:
            base = project
        if not parts:
            raise ValueError("Missing project policy path")
        if "*" not in "/".join(parts):
            if _matches_path(target, project, (base / "/".join(parts)).relative_to(project).as_posix()
                             + ("/" if value.endswith(("/", chr(92))) else "")):
                return True
        elif _inside(target, base):
            actual = target.relative_to(base).parts
            if len(actual) == len(parts) and all(fnmatch(a, pattern) for a, pattern in zip(actual, parts)):
                return True
    return False


def _ledger_scope(project, path, snapshot):
    if snapshot:
        lecture = _target(project, snapshot["lecture"])
    else:
        lecture = next((parent for parent in path.parents if _inside(parent, project)
                        and (parent / LEDGER).is_file()), project)
    if not _inside(lecture, project):
        raise ValueError("The work folder escapes the project")
    try:
        ledger = json.loads((lecture / LEDGER).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        ledger = {}
    return lecture, ledger


def _path_owner(path, project, lecture, ledger):
    if _inside(path, lecture / SITUATION_DIR) and path.suffix.casefold() == ".md":
        return "situation"
    if _inside(path, lecture / INSTRUCTION_DIR) and path.suffix.casefold() == ".md":
        return "meta"
    main_files = {lecture / LEDGER, lecture / "materials/00_제작계획.md"}
    summary_dirs = [lecture / rel for rel in DEFAULT_SUMMARIES]
    custom = ledger.get("summary_dir")
    if isinstance(custom, str) and not pathlib.Path(custom).is_absolute():
        candidate = _target(lecture, custom)
        if candidate.parent in (lecture / "materials", lecture / INTERVIEW_DIR) and "정리" in candidate.name:
            summary_dirs.append(candidate)
    if (path in main_files or any(_inside(path, folder) and path.suffix == ".md" for folder in summary_dirs)
            or _main_config_paths(path, project, lecture)
            or _inside(path, lecture / INTERVIEW_DIR) and path.name in (
                "00_대화요약.md", "00_추천.json", "01_제작인터뷰_답변.json", "00_받은자료_목록.md"
            )):
        return "main"
    for pack in ledger.get("packages", []):
        if pack.get("owner") == "main" and pack.get("state") == "open":
            # A main-owned package hands out deliverables of its own work folder, never other project files.
            inside = [value for value, _ in _relative_paths(pack.get("output_paths", []))
                      if _inside(_target(project, value), lecture) and lecture != project]
            if _inside(path, lecture) and _in_output_paths(path, project, inside):
                return "main"
    return "execution"


def _actor(project, handle, provider, snapshot, module, rows=None, *, owner=False):
    role, assignment = _role(snapshot, handle)
    if role and module is None:
        return None, None  # A registered role needs the role tool; without it the session is no one, never main.
    if owner and not role and not os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
        return "main", None  # 1.12.0: the session that switched on is main, in Orca or not.
    if not _live_terminal(project, handle, provider):
        return None, None
    if role:
        if module.provider(assignment) != provider:
            return None, None
        if rows is None:
            rows = _cached_orca(project, handle, ["workers", snapshot["run"]],
                                lambda: _worker_rows(snapshot["run"]))
        live = any(row["agentTerminalHandle"] == handle and row["dispatchId"] == assignment["dispatch"]
                   and module.active_dispatch(assignment, row)
                   and module.cached_binding(snapshot, assignment, row)
                   for row in rows)
        return (role, assignment) if live else (None, None)
    every = _cached_orca(project, handle, "workers", _worker_rows)
    if not os.environ.get("ORCA_AGENT_LAUNCH_TOKEN") and not any(
            row["agentTerminalHandle"] == handle for row in every):
        return "main", None
    if rows is None:
        rows = (_cached_orca(project, handle, ["workers", snapshot["run"]], lambda: _worker_rows(snapshot["run"]))
                if snapshot and snapshot.get("run") else every)
    scope = _worker_scope(project, snapshot, handle, provider, module, rows)
    return ("worker", scope) if scope else (None, None)


WORKER_ROOTS = ("main", "situation", "meta", "execution")


def _worker_scope(project, snapshot, handle, provider, module, rows):
    """The scope of a sub-worker opened by main, a role or one of their workers (addendum R152), or None.

    The role tool decides the chain (worker_scope). A missing function, None, an exception or an answer that
    does not fit the contract is "not a recognised sub-worker"."""
    ask = getattr(module, "worker_scope", None) if module is not None else None
    if not callable(ask):
        return None
    try:
        scope = ask(project, snapshot, handle, provider, rows)
    except Exception:  # noqa: BLE001 - any failure of the chain lookup means no recognised sub-worker
        return None
    if not isinstance(scope, dict) or scope.get("root") not in WORKER_ROOTS:
        return None
    kind, root, assignment = scope.get("kind"), scope["root"], scope.get("assignment")
    if kind not in ("shared", "independent") or not isinstance(scope.get("dispatch"), str):
        return None
    if kind == "independent" and (not isinstance(scope.get("report"), str) or not scope["report"]):
        return None
    if root == "main":
        return scope if assignment is None else None
    # A shared worker writes exactly where its root may write: the root's registry entry is the assignment.
    current = (snapshot or {}).get("roles", {}).get(root)
    if not isinstance(assignment, dict) or not isinstance(current, dict) or assignment != current:
        return None
    return scope


def _opening_pending(project, snapshot, handle, module):
    """True when this tab is a live managed worker whose own opening record does not exist yet (the launcher writes
    it right after Orca returns the dispatch id). Any other gap in the chain, or a role tool without these
    functions, is False: the plain unknown-worker message stays."""
    live = getattr(module, "live_worker_dispatch", None) if module is not None else None
    record = getattr(module, "opening_record", None) if module is not None else None
    if not callable(live) or not callable(record):
        return False
    try:
        worktree = (snapshot or {}).get("worktree") or os.environ.get("ORCA_WORKTREE_ID")
        rows = (_cached_orca(project, handle, ["workers", snapshot["run"]], lambda: _worker_rows(snapshot["run"]))
                if snapshot and snapshot.get("run") else _cached_orca(project, handle, "workers", _worker_rows))
        dispatch = live(rows, handle, worktree)
        return bool(dispatch) and record(project, dispatch) is None
    except Exception:  # noqa: BLE001 - a failed lookup keeps the plain message
        return False


def _main_ledger_command(action, args, project, snapshot, cwd):
    valid = {"init", "sync", "add", "place", "skip", "set", "summary", "topology",
             "handoff", "verify-handoff", "verify-teams", "style"}
    if action not in valid or args.count("--lecture") != 1:
        return False
    index = args.index("--lecture")
    if index + 1 >= len(args) or args[index + 1].startswith("-"):
        return False
    lecture = _target(project, args[index + 1])
    if not _inside(lecture, project) or not lecture.is_dir():
        return False
    if snapshot and lecture != _target(project, snapshot["lecture"]):
        return False
    import workpacks
    ledger = workpacks.load(lecture, create=action == "init")
    summary = workpacks.summary_dir(lecture, ledger).resolve()
    if not _inside(summary, project) or _path_owner(summary / "probe.md", project, lecture, ledger) != "main":
        return False
    if any(pack.get("summary") and not _inside(_target(lecture, pack["summary"]), summary)
           for pack in ledger["packages"] if not pack.get("frozen")):
        return False
    if action == "handoff":
        # Confirm a single pack and the bound instruction location before the tool can build its stub.
        operands = [arg for i, arg in enumerate(args) if i not in (index, index + 1) and arg != "--ready"]
        if len(operands) != 1:
            return False
        pack = workpacks.pack_map(ledger).get(operands[0])
        if pack is None:
            return False
        prompt = (pack.get("prompt") or {}).get("path", workpacks.PROMPT_DIR)
        return _inside(_target(lecture, prompt), lecture / INSTRUCTION_DIR)
    if action == "style":
        # The answer file is read from the same work folder; the command writes only the main-owned ledger.
        if args.count("--answers") != 1 or "--overrides" in args:
            return False
        position = args.index("--answers")
        if position + 1 >= len(args):
            return False
        answers = _target(cwd, args[position + 1])
        return _inside(answers, lecture) and answers.is_file()
    return True


def _main_listen_command(args, project, snapshot, cwd):
    if not args or "--anywhere" in args:
        return False
    import workpacks
    target = _target(cwd, args[0])
    interview = pathlib.Path(*workpacks.RECO_REL)
    if len(target.parents) < len(interview.parts):
        return False
    lecture = target.parents[len(interview.parts) - 1]
    if not _inside(lecture, project) or target != lecture / interview:
        return False
    if snapshot and lecture != _target(project, snapshot["lecture"]):
        return False
    return all(_target(lecture, str(sibling)) == lecture / sibling
               for sibling in (LEDGER, pathlib.Path(*workpacks.HEARD_REL)))


def _main_submit_command(args, project, snapshot):
    """four_team_roles.py submit --role <role> --lecture <work folder>, exactly (E5); the role tool checks the rest."""
    if len(args) != 4 or sorted(args[0::2]) != ["--lecture", "--role"]:
        return False
    options = dict(zip(args[0::2], args[1::2]))
    if options["--role"] not in ("situation", "meta", "execution") or options["--lecture"].startswith("-"):
        return False
    lecture = _target(project, options["--lecture"])
    if not _inside(lecture, project) or lecture == project or not lecture.is_dir():
        return False
    return not snapshot or lecture == _target(project, snapshot["lecture"])


def _engine_allowed(operation, role, module, project, snapshot, assignment, cwd):
    script, action, args = operation
    if script in ("-c", "-m"):
        return False  # Inline code and module runs that reach the engine bypass the command checks.
    if script == "archive_worker.py" and action == "finish":
        return role in ("situation", "meta", "execution")
    if state.project_root(cwd) != project:
        return False
    if script == "workpacks.py" and role == "main":
        return _main_ledger_command(action, args, project, snapshot, cwd)
    if script == "recommend.py" and action == "listen" and role == "main":
        return _main_listen_command(args, project, snapshot, cwd)
    if script == "four_team_roles.py" and action == "submit":
        return role == "main" and _main_submit_command(args, project, snapshot)
    # W03-c supplies role registration, liveness and exact route checks for mutating orchestration commands.
    return bool(module and module.allow_operation(project, snapshot, role, assignment, cwd, operation))


def _worker_engine_allowed(operation, scope, module, project, snapshot, cwd):
    """Engine commands of a sub-worker (R152): never the role tool, its own finish, the launcher by the role tool."""
    script, action, _ = operation
    if script == "four_team_roles.py":
        return False  # A sub-worker is never main: no role tool command.
    if script == "archive_worker.py" and action == "finish":
        return True  # Every worker ends through the archive tool; it checks what the worker changed.
    if script == "start_standard_worker.py":
        return state.project_root(cwd) == project and bool(
            module.allow_operation(project, snapshot, "worker", scope, cwd, operation))
    if scope["kind"] != "shared":
        return False
    return _engine_allowed(operation, scope["root"], module, project, snapshot, scope["assignment"], cwd)


def _launcher_denial(operation, role, assignment, snapshot, project, cwd):
    """Explain a launcher refusal after the role tool has checked the command."""
    from four_team_roles import argument_values, package_id

    _, action, args = operation
    tokens = [action, *args]
    given = {arg.partition("=")[0] for arg in tokens}

    def option(name):
        values = argument_values(tokens, name)
        return next(iter(values)) if len(values) == 1 else None

    def check(name, value):
        return bool(value) and option(name) == value

    if cwd != project:
        return _tool_denial("현재 작업공간의 최상위 폴더에서 실행 도구를 사용해 주세요. --worktree 옵션도 확인해 주세요.")
    restricted = ["--keep-open", "--from", "--attempt-id", "--brief-base"]
    if role != "main":
        restricted += ["--evidence-role", "--exclude-agent", "--exclude-code", "--exclude-reason"]
    forbidden = [name for name in restricted if name in given]
    if forbidden:
        return _tool_denial(f"이 세션에서 실행 도구의 {', '.join(forbidden)} 옵션을 사용할 수 없습니다. "
                            "해당 옵션을 빼고 다시 실행해 주세요.")
    assignment, snapshot = assignment or {}, snapshot or {}
    tree = os.environ.get("ORCA_WORKTREE_ID")
    run = snapshot.get("run")
    lecture = snapshot.get("lecture") or assignment.get("lecture")
    package = assignment.get("package")
    task = assignment.get("task")
    if not tree or not check("--worktree", "id:" + tree):
        flag = "--worktree"
    elif not option("--run") or run and not check("--run", run):
        flag = "--run"
    elif option("--submit-staged") or option("--reconcile"):
        mode = "--submit-staged" if option("--submit-staged") else "--reconcile"
        flag = mode if role != "main" else f"--agent 및 {mode}"
    elif not option("--lecture") or lecture and not check("--lecture", lecture):
        flag = "--lecture"
    elif not package_id(option("--evidence-package")) or package and not check("--evidence-package", package):
        flag = "--evidence-package"
    elif "--parent" in given and (not option("--parent") or task and not check("--parent", task)):
        flag = "--parent"
    elif "--evidence-role" in given:
        flag = "--evidence-role"
    else:
        flag = "--worktree, --run, --lecture, --evidence-package"
    return _tool_denial(f"실행 도구의 {flag} 옵션을 현재 작업공간과 배정에 맞게 확인한 뒤 다시 실행해 주세요.")


SWITCH_DELIVERY = ("4team1set이라는 말이 든 글은 다른 세션의 입력으로 보낼 수 없습니다. "
                   "전환 문장은 대표님이 메인 세션에 직접 입력해 주세요.")
LOCKED_DETAIL = ("이 파일은 4team1set이 켜진 동안 어느 세션도 바꿀 수 없습니다(기능 엔진, 설정, 훅, 배포본, 4팀 정책). "
                 "바꿔야 하면 대표님이 메인 세션에 4team1set 꺼를 입력한 뒤 작업해 주세요.")
SWITCH_IN_TOOL = ("4team1set 켜기나 끄기 문장은 예약, 메시지, 다른 도구의 입력으로 넣을 수 없습니다. "
                  "전환은 대표님이 메인 세션에 직접 한 줄로 입력해 주세요.")
OPAQUE_DETAIL = ("실행할 프로그램이나 스크립트의 이름이 명령을 실행할 때 정해지는 형태여서 막았습니다"
                 "(변수, iex, Invoke-Expression, eval, 스크립트 블록, 명령 치환 등). 4team1set이 켜진 동안에는 "
                 "실행할 프로그램과 스크립트 경로를 명령에 그대로 작성해 주세요.")
OVERRIDE_DETAIL = ("4team1set이 켜진 동안에는 ARTWORKOFFICE_로 시작하는 환경 변수를 정한 채로 엔진 도구를 실행할 수 "
                   "없습니다(시험용 폴더와 보관 위치를 바꾸는 값입니다). 시험은 시험 묶음으로 돌리고, 실제 작업은 이 값 "
                   "없이 실행해 주세요.")
SEND_FROM_MAIN = ("4team1set이 켜진 동안 역할 탭에 글이나 Enter를 보내는 일은 메인 세션만 할 수 있습니다. "
                  "다른 역할에 전할 말은 orca orchestration 메시지로 보내 주세요.")
ENTER_TO_PENDING = ("대기 중인 역할 탭에 Enter를 직접 보낼 수 없습니다. 메인에서 four_team_roles.py submit --role <역할> "
                    "--lecture <작업 폴더>로 준비된 글을 한 번만 제출해 주세요.")
UNLOCATED_STATE = ("4team1set 상태 파일의 위치를 확인하지 못했는데, 켜져 있거나 읽을 수 없는 상태 파일이 있어 이 도구 "
                   "호출을 막았습니다. CLAUDE_PROJECT_DIR과 시험용 상태 폴더 설정을 확인해 주세요. 계속 막히면 대표님이 "
                   "메인 세션에 4team1set 꺼를 입력해 주세요.")
UNKNOWN_WORKER = ("이 세션은 관리 실행기로 시작한 일꾼이지만, 메인이나 등록된 역할(상황 및 요청 정리, 메타프롬프팅, 실행) "
                  "또는 그들이 연 일꾼이 실행 도구로 연 탭인지 확인되지 않아 켜진 동안 프로젝트 안에 쓸 수 없습니다. "
                  "결과를 연 쪽에 돌려주거나, 메인이나 역할이 실행 도구로 이 일을 다시 열어 주세요.")
OPENING_PENDING = ("실행 도구가 아직 이 탭의 열기 기록을 작성하는 중이라 이 세션이 누가 연 일꾼인지 확인하지 못해 막았습니다. "
                   "잠시 뒤 같은 명령을 다시 실행해 주세요.")
WORKER_ENGINE = ("하위 일꾼은 4team1set이 켜진 동안 역할 도구(four_team_roles.py)를 실행할 수 없고, 다른 엔진 명령은 그를 연 "
                 "역할의 범위에서만 실행할 수 있습니다. 이 명령은 연 쪽에 결과와 함께 맡겨 주세요.")
INDEPENDENT_DETAIL = ("이 세션은 독립 검수용 하위 일꾼이라 4team1set이 켜진 동안 보고서 {report} 하나와 시스템 임시 폴더 "
                      "안의 파일만 작성할 수 있습니다. 그 밖의 파일은 프로젝트 안이든 밖이든 쓸 수 없습니다. "
                      "고쳐야 할 점은 보고서에 작성해 연 쪽에 돌려주세요.")
OVERRIDE_SET = re.compile(r"ARTWORKOFFICE_[A-Z0-9_]*\s*[+]?=|SetEnvironmentVariable\s*[(]\s*['" + chr(34)
                          + r"]?ARTWORKOFFICE_|Set-Item\s+[^;|]*env:ARTWORKOFFICE_|setx\s+ARTWORKOFFICE_", re.IGNORECASE)


def _tool_name(event):
    name = str(event.get("tool_name") or "")
    if name.casefold().startswith("mcp__"):
        name = name.rsplit("__", 1)[-1]
    return re.split(r"[.:]", name)[-1].casefold()


def _read_only(tool):
    # A name that only starts like a reader (find_and_replace, get_or_create_x) is not read-only (E1).
    if tool in READ_ONLY_TOOLS:
        return True
    prefix = next((item for item in READ_ONLY_PREFIXES if tool.startswith(item)), None)
    return prefix is not None and not any(word in tool for word in READ_ONLY_WRITE_WORDS)


def _command_input(data):
    """The command string of a tool that runs one, whatever the tool is called (Monitor, unknown MCP tools)."""
    return next((data[key] for key in COMMAND_INPUT_KEYS if isinstance(data.get(key), str)), None)


def _names_switch(text):
    """Text that names the feature or carries a switch line, which an agent never delivers to a session."""
    return bool(text) and bool(KEYWORD.search(text) or state.carries_switch(text))


def _prompt_texts(value, key="", depth=0):
    """Text of the prompt-like fields of a tool input, at any depth."""
    if depth > 8:
        raise ValueError("Tool input nested too deeply")
    folded = str(key).casefold().replace("-", "_")
    if isinstance(value, str):
        if folded in PROMPT_KEYS:
            yield value
    elif isinstance(value, dict):
        for name, item in value.items():
            yield from _prompt_texts(item, name, depth + 1)
    elif isinstance(value, list):
        for item in value:
            yield from _prompt_texts(item, key, depth + 1)


def _path_values(value, pathlike, depth):
    if depth > 8:
        raise ValueError("Tool input nested too deeply")
    if isinstance(value, str):
        return [value] if pathlike and value and "://" not in value else []
    if isinstance(value, list):
        return [item for inner in value for item in _path_values(inner, pathlike, depth + 1)]
    if isinstance(value, dict):
        # Under a path-like key every string is a path; elsewhere the nested keys decide (edits, options: C1).
        return ([item for inner in value.values() for item in _path_values(inner, True, depth + 1)] if pathlike
                else _path_fields(value, depth + 1))
    return []


def _path_fields(data, depth=0):
    """Path-like values of an unknown tool at any depth."""
    found = []
    for key, value in data.items():
        folded = str(key).casefold().replace("-", "_")
        if folded in PATH_KEY_EXCLUSIONS:
            continue
        found.extend(_path_values(value, any(word in folded for word in PATH_KEY_WORDS), depth + 1))
    return found


def _locked(target, project):
    if _inside(target, ENGINE.parent):
        return True
    for value in LOCKED_WHILE_ON:
        entry = project / value.rstrip("/")
        if target == entry or (value.endswith("/") and _inside(target, folder=entry)):
            return True
        if target in entry.parents and target != project:
            return True  # Removing or replacing a parent folder also changes the locked path.
    return False


def _active_registry(project):
    """The role registry, or no registry when it holds only history: no role and no pending entry (K-3).

    The role tool starts a new run and work folder from such a registry; the hook must not hold a session
    to the old run and folder."""
    module, snapshot = _registry(project)
    if snapshot is not None and not snapshot.get("roles") and not snapshot.get("pending"):
        snapshot = None
    return module, snapshot


def _tool(event, project, path, on, provider, handle, owner=False):
    tool = _tool_name(event)
    data = event["tool_input"]
    known = tool in NATIVE_WRITES or tool in PATCH_TOOLS
    command_input = _command_input(data) if isinstance(data, dict) and not known else None
    # E1: a tool whose input holds a command to run is a shell tool whatever its name (Monitor, MCP runners).
    shell = tool in SHELL_TOOLS or command_input is not None
    if not shell and not known and isinstance(data, dict):
        # E3: an agent never schedules, sends or hands on the switch line, on or off.
        try:
            texts = list(_prompt_texts(data))
        except ValueError:
            texts = [json.dumps(data, ensure_ascii=False)]
        if any(state.carries_switch(text) for text in texts):
            return _tool_denial(SWITCH_IN_TOOL)
    unknown = not shell and not known
    fields = None
    code_input = None
    if unknown:
        if _read_only(tool) or not isinstance(data, dict):
            return {}
        # C-B3: a tool that runs code it carries (python_repl: code) goes through the inline-code check.
        code_key = next((key for key in CODE_INPUT_KEYS if isinstance(data.get(key), str)), None)
        code_input = data[code_key] if code_key else None
        if code_input is not None and state.carries_switch(code_input):
            return _tool_denial(SWITCH_IN_TOOL)
        # source is also a path key (move_file); text that looks like code is code there, not a path.
        looks_like_code = code_input is not None and any(mark in code_input for mark in ("(", ";", chr(10)))
        try:
            fields = _path_fields({key: value for key, value in data.items()
                                   if not (looks_like_code and key == code_key)})
        except ValueError:
            fields = None
        if fields == [] and code_input is None:
            return {}
    if not isinstance(data, dict):
        return _tool_denial("도구의 입력을 읽을 수 없습니다.") if on else {}
    raw = (next((data[key] for key in SHELL_INPUT_KEYS if key in data), None)
           if tool in SHELL_TOOLS or not shell else command_input)
    if shell and isinstance(raw, str):
        if tool in STDIN_TOOLS and _names_switch(raw):
            return _tool_denial(SWITCH_DELIVERY)
        command = raw.replace(chr(92), "/").casefold()
        if any(target in command for target in ("/.artworkoffice/four-team", path.parent.as_posix().casefold(),
                                                path.stem.casefold())):
            return _deny("main", "4team1set 상태는 메인 세션에 입력한 한 줄로 관리합니다.")
    plan = ShellPlan()
    try:
        cwd = _target(project, event.get("tool_cwd") or data.get("workdir") or event["cwd"])
        if tool in PATCH_TOOLS:
            plan.targets = _patch_paths(cwd, raw or data.get("patch"))
        elif shell:
            plan = _shell_plan(cwd, raw)
        elif tool in NATIVE_WRITES:
            plan.targets = [_target(cwd, data.get(NATIVE_WRITES[tool]))]
        else:
            if fields is None:
                raise ValueError("Unreadable path field")
            plan.targets = [_target(cwd, value) for value in fields]
            if code_input is not None:
                plan.merge(_code_plan(cwd, code_input))
    except (TypeError, ValueError):
        if on:
            item = {"apply_patch": "패치의 파일 경로"}.get(tool)
            item = item or ("셸 도구의 명령 또는 명시된 쓰기 경로" if shell else "편집 도구의 파일 경로")
            return _tool_denial(f"{item}를 읽을 수 없습니다.")
        return {}
    targets, operations = plan.targets, plan.operations
    if any(_names_switch(text or "") for _, text, _, _ in plan.deliveries):
        return _tool_denial(SWITCH_DELIVERY)
    if plan.opaque and (on or _names_switch(raw or "")):
        # E2: off, such a segment is refused only when the command names the feature.
        return _tool_denial(OPAQUE_DETAIL if on else SWITCH_DELIVERY)
    if any(_protected(target, path) for target in targets):
        return _deny("main", "4team1set 상태는 메인 세션에 입력한 한 줄로 관리합니다.")
    if on:
        if shell and plan.engine_runs and OVERRIDE_SET.search(raw or ""):
            return _tool_denial(OVERRIDE_DETAIL)  # E6
        if any(_locked(target, project) for target in targets):
            return _tool_denial(LOCKED_DETAIL)
        if plan.issues:
            return _tool_denial(f"{plan.issues[0]}을 확인할 수 없어 막았습니다. 코드를 파일로 저장해 그 파일을 실행하거나, "
                                "쓰려는 경로를 명령에 그대로 작성해 주세요. 4team1set이 켜진 동안에는 대상을 읽을 수 있는 "
                                "쓰기만 허용합니다.")
        sends = [(terminal, enter) for kind, _, terminal, enter in plan.deliveries if kind == "terminal"]
        if sends:
            send_module, sent_snapshot = _active_registry(project)
            role_terminals = {row["terminal"] for row in (sent_snapshot or {}).get("roles", {}).values()}
            pending_terminals = {row.get("terminal") for row in (sent_snapshot or {}).get("pending", {}).values()
                                 if isinstance(row, dict) and row.get("terminal")}
            for terminal, enter in sends:
                if terminal in pending_terminals and terminal not in role_terminals and enter:
                    return _tool_denial(ENTER_TO_PENDING)  # E5: the role tool's submit command does this once.
                if terminal not in role_terminals:
                    return _tool_denial("4team1set이 켜진 동안에는 등록된 역할 탭에만 orca terminal send로 글을 보낼 수 "
                                        "있습니다. 메인이나 다른 탭에 보낼 말은 orca orchestration 메시지로 보내 주세요.")
            sender, _ = _actor(project, handle, provider, sent_snapshot, send_module, owner=owner)
            if sender != "main":
                return _tool_denial(SEND_FROM_MAIN)  # E4: roles talk through orchestration messages.
    orca_ops = [operation for _, operation in operations if operation[0] == "orca"]
    if orca_ops:
        module, snapshot = _active_registry(project)
        if module and snapshot:
            for operation in orca_ops:
                problem = module.registered_tab_operation(snapshot, operation)
                if problem:
                    return _tool_denial(problem)
        operations = [(directory, operation) for directory, operation in operations if operation[0] != "orca"]
    outside = [target for target in targets if not _inside(target, project)]
    targets = [target for target in targets if _inside(target, project)]
    # R04 item 8: only a launcher-started worker is asked who it is for a write outside the project (an independent
    # one may write there only in the system temporary folder); every other session writes outside freely.
    if not on or (not targets and not operations and not (outside and os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"))):
        return {}
    module, snapshot = _active_registry(project)
    registered, _ = _role(snapshot, handle)
    rows = (_cached_orca(project, handle, ["workers", snapshot["run"]], lambda: _worker_rows(snapshot["run"]))
            if registered else None)
    role, assignment = _actor(project, handle, provider, snapshot, module, rows, owner=owner)
    if not targets and not operations and not (role == "worker" and assignment["kind"] == "independent"):
        return {}  # Writes outside the project are limited only for independent workers.
    if role is None:
        if registered:
            next_step = getattr(module, "NEXT_ASSIGNMENT", None) or "메인에서 역할 상태를 조회해 주세요."
            return _deny("main", f"현재 활동 중인 배정을 확인할 수 없습니다. {next_step}")
        if os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
            # A launcher-started worker whose opening chain is not recognised has no write scope while on.
            if _opening_pending(project, snapshot, handle, module):
                return _tool_denial(OPENING_PENDING)
            return _deny("main", UNKNOWN_WORKER)
        return _deny("main", "현재 담당 세션을 확인할 수 없습니다. 메인에서 역할 등록을 확인해 주세요.")
    if role == "worker":
        # R152: a sub-worker of main, a role or one of their workers. It is never main itself.
        scope = assignment
        for directory, operation in operations:
            if not _worker_engine_allowed(operation, scope, module, project, snapshot, directory):
                if operation[0] == "start_standard_worker.py":
                    return _launcher_denial(operation, "worker", scope, snapshot, project, directory)
                return _tool_denial(WORKER_ENGINE)
        if scope["kind"] == "independent":
            report = _target(project, scope["report"])
            temporary = pathlib.Path(tempfile.gettempdir()).resolve()
            for target in targets:
                if target != report:
                    return _tool_denial(INDEPENDENT_DETAIL.format(report=scope["report"]))
            for target in outside:
                if not _inside(target, temporary):  # R04 item 8 (addendum S4.4).
                    return _tool_denial(INDEPENDENT_DETAIL.format(report=scope["report"]))
            return {}
        role, assignment, operations = scope["root"], scope["assignment"], []
        if role != "main":
            rows = _cached_orca(project, handle, ["workers", snapshot["run"]], lambda: _worker_rows(snapshot["run"]))
    for directory, operation in operations:
        if not _engine_allowed(operation, role, module, project, snapshot, assignment, directory):
            if operation[0] == "start_standard_worker.py":
                return _launcher_denial(operation, role, assignment, snapshot, project, directory)
            return _deny("main", "엔진 명령의 담당과 진행 차례를 확인할 수 없습니다.")
    for target in targets:
        lecture, ledger = _ledger_scope(project, target, snapshot)
        owner = _path_owner(target, project, lecture, ledger)
        if role != owner:
            return _deny(owner, f"{target.name}의 쓰기 담당이 현재 세션과 다릅니다.")
        if role != "main":
            if not _in_output_paths(target, project, assignment["output_paths"]):
                return _deny(role, f"{target.name}은 현재 배정의 결과물 범위 밖에 있습니다.")
            import workpacks
            if workpacks.listening(lecture):
                return _deny("main", "자율 인터뷰에서 요청을 듣고 있습니다. 듣기를 마친 뒤 이 작업을 이어 주세요.")
            pack = workpacks.pack_map(ledger).get(assignment["package"])
            if not pack or pack.get("state") != "open":
                return _deny("main", "장부에서 진행 중인 배정 묶음을 확인할 수 없습니다.")
            # X10: the registered output is checked again against the ledger's approved output paths as they are now.
            approved = workpacks.inherited(ledger, pack, "output_paths")
            if (not approved or not workpacks.valid_output_paths(approved)
                    or not _in_output_paths(target, project, approved)):
                return _deny("main", f"{target.name}은 장부에서 이 묶음에 지금 승인된 산출물 경로 안에 있지 않습니다. "
                                     "메인에서 장부의 output_paths를 확인해 주세요.")
            if role == "execution":
                if (workpacks.inherited(ledger, pack, "owner") != "work"
                        or not (pack.get("prompt") or {}).get("ready")
                        or (pack.get("handed") or {}).get("dispatch") != assignment["dispatch"]
                        or workpacks.approval_errors(lecture, ledger, pack)
                        or workpacks.delivery_errors(lecture, ledger, pack)):
                    return _deny("meta", "준비된 작업 지시문과 받은 기록을 확인할 수 없습니다.")
            if not module.ready_to_write(project, snapshot, role, assignment):
                next_role = {"situation": "main", "meta": "situation", "execution": "meta"}[role]
                return _deny(next_role, "앞 단계의 자료 또는 인계 기록을 확인할 수 없습니다.")
            if not module.predecessors_available(snapshot, role, rows):
                command = getattr(module, "REGISTRY_COMMAND", "four_team_roles.py")
                return _deny("main", "앞 단계 담당 세션을 확인할 수 없습니다. 메인에서 먼저 " + command + " status로 닫힌 "
                             "역할을 확인한 뒤, " + command + " recover --role <역할> --lecture <작업 폴더> --run <실행> "
                             "--package <묶음> --output <산출물> --spec-file <브리프> --after-dispatch <이전 배정>"
                             "으로 그 역할을 새 탭에서 복구해 주세요.")
    return {}


def _active_notice(name, project, provider, terminal, snapshot, registry_error, message=None, *,
                   verified_main=False, manager=None):
    # A registered terminal can start before its first assignment becomes active.
    role, _ = _role(snapshot, terminal)
    if verified_main:
        role = "main"
    elif role is None and terminal and not registry_error and message is None:
        try:
            role, _ = _actor(project, terminal, provider, snapshot, manager)
        except (*REGISTRY_ERRORS, subprocess.SubprocessError):
            pass
        if role not in ROLE_NAMES:
            role = None  # A sub-worker has no role of its own and no role rules (R152).

    reminder = f"{ON_NOTICE}. 현재 담당은 {ROLE_NAMES[role]}입니다." if role else ON_NOTICE
    if message is None:
        message = reminder
        if role in (None, "main"):
            roles = (snapshot or {}).get("roles", {})
            try:
                live = (_cached_orca(project, terminal, "terminals", lambda: _terminal_inventory(project))
                        if roles else {})
            except (*REGISTRY_ERRORS, subprocess.SubprocessError):
                live = None
            if live is None:
                message = f"{ON_NOTICE}. Orca 조회에 실패했습니다. 탭 종료 여부를 확인하지 못했습니다."
            else:
                missing = [label for key, label in ROLE_NAMES.items() if key != "main"
                           and roles.get(key, {}).get("terminal") not in live]
                if missing:
                    message = f"{ON_NOTICE}. {', '.join(missing)} 담당 세션을 확인해 주세요."

    if manager and role == "main":
        message += f" 역할 시작과 복구는 {manager.REGISTRY_COMMAND} status로 확인해 주세요."
        if not (snapshot or {}).get("roles"):
            message += " 메인에서 start 명령으로 세 역할의 첫 배정을 시작해 주세요."
    elif manager and role in ("situation", "meta", "execution"):
        reminder += " " + manager.NEXT_ASSIGNMENT
    if role is None:
        return _notice(name, message)
    response = _notice(name, message)
    context = message if manager and role == "main" and not message.startswith(ORIGIN_NOTICE) else reminder
    if name == "SessionStart":
        try:
            context += chr(10) * 2 + persona_context(role)
        except (OSError, ValueError):
            warning = f"{ROLE_NAMES[role]} 담당의 시작 규칙을 읽지 못했습니다."
            response["systemMessage"] += " " + warning
            context += " " + warning
    if message.startswith(ORIGIN_NOTICE):
        context = ORIGIN_NOTICE + " " + context
    # C15: the test-folder tag survives the replacement of the context.
    response["hookSpecificOutput"]["additionalContext"] = _test_tag(context)
    return response


def _replace_invalid(event, name, project, path, provider):
    """An exact switch line typed in a verified main tab may replace an unreadable state file."""
    prompt = event.get("prompt") if name == "UserPromptSubmit" else None
    action = state.switch_action(prompt) if isinstance(prompt, str) else None
    if action not in ("on", "off"):
        return _notice(name, INVALID_NOTICE)
    terminal = os.environ.get("ORCA_TERMINAL_HANDLE", "")
    try:
        manager, snapshot = _registry(project)
        registry_error = False
    except REGISTRY_ERRORS:
        manager, snapshot, registry_error = None, None, True
    try:
        permitted = _switch_origin(project, provider, terminal, action, registry_error, snapshot,
                                   verified_only=True)
    except (*REGISTRY_ERRORS, subprocess.SubprocessError):
        permitted = False
    if not permitted:
        return _notice(name, ORIGIN_NOTICE + " " + INVALID_NOTICE)
    try:
        data, _ = state._apply_prompt(path, prompt, replace_invalid=True,
                                      owner=_owner_of(event, terminal, provider))
    except (OSError, RuntimeError, ValueError):
        return _notice(name, STATE_NOTICE)
    if data["on"]:
        return _active_notice(name, project, provider, terminal, snapshot, registry_error,
                              ON_NOTICE, verified_main=True, manager=manager)
    return _notice(name, OFF_NOTICE)


def _default_states_closed():
    """True when the default private state folder holds a state file that is on or cannot be read (E7)."""
    try:
        folder = state.private_state_dir()
        entries = list(folder.iterdir())
    except FileNotFoundError:
        return False
    except OSError:
        return True
    for item in entries:
        if not re.fullmatch(r"[0-9a-f]{64}[.]json", item.name):
            continue
        try:
            if state.read_state_retrying(item)["on"]:
                return True
        except (OSError, RuntimeError, TypeError, ValueError):
            return True
    return False


def handle(event, provider, session_cwd=None):
    name = event["hook_event_name"]
    if name not in ("SessionStart", "UserPromptSubmit", "PreToolUse"):
        return {}
    try:
        # Codex sends the tool directory in PreToolUse stdin, which can differ from the session.
        project = state.project_root(session_cwd if name == "PreToolUse" and session_cwd is not None else event["cwd"])
        path = state.state_path(project)
    except (KeyError, OSError, RuntimeError, TypeError, ValueError):
        # E7: a tool call whose state cannot be located is refused while any default state is on or invalid.
        if name == "PreToolUse" and _default_states_closed():
            return _tool_denial(UNLOCATED_STATE)
        return _notice(name, STATE_NOTICE)
    try:
        data = state.read_state_retrying(path)
    except (OSError, RuntimeError, TypeError, ValueError):
        # The file exists but cannot be read or is invalid: treat it as on (fail closed).
        if name == "PreToolUse":
            return _tool_denial(INVALID_STATE.format(path=path))
        return _replace_invalid(event, name, project, path, provider)
    terminal = os.environ.get("ORCA_TERMINAL_HANDLE", "")
    belongs = owner = True
    if data["on"]:
        try:
            belongs = _belongs(event, project, data, terminal)
            owner = any(_owner_matches(item, event, terminal) for item in state.owners(data))
        except Exception:  # noqa: BLE001 - when membership cannot be decided the rules stay (fail closed)
            belongs, owner = True, False
    if name == "PreToolUse":
        on = data["on"] and belongs
        try:
            return _tool(event, project, path, on, provider, terminal, owner)
        except (*REGISTRY_ERRORS, subprocess.SubprocessError):
            if on:
                return _deny("main", "역할 또는 쓰기 경로를 확인할 수 없습니다.")
            return _notice(name, STATE_NOTICE)
        except Exception:  # noqa: BLE001 - any other failure while on must end in a refusal, never in allow
            if on:
                return _tool_denial(HOOK_FAILURE)
            return _notice(name, STATE_NOTICE)
    prompt = event.get("prompt") if name == "UserPromptSubmit" else None
    action = state.switch_action(prompt) if isinstance(prompt, str) else None
    ask = None
    if isinstance(prompt, str) and action is None:
        ask = _ask_context(event, project, path, data, terminal, provider, prompt)
    if action is None and (not data["on"] or not belongs):
        if ask:
            return _with_context(_notice(name, OTHER_TAB_NOTICE, show=False) if data["on"] else {}, name, ask)
        if data["on"] and name == "SessionStart":
            return _notice(name, OTHER_TAB_NOTICE, show=False)
        return {}
    if ask:
        return _with_context(_handle_switch(event, name, project, path, data, provider, terminal, None, prompt),
                             name, ask)
    if action == "status" and data["on"] and not belongs:
        return _notice(name, OTHER_TAB_NOTICE)
    if action == "off" and data["on"] and not owner and state.owners(data):
        # 1.12.0: each tab turns off only its own set; the others keep running.
        return _notice(name, NOT_MINE_NOTICE.format(count=len(state.owners(data))))
    return _handle_switch(event, name, project, path, data, provider, terminal, action, prompt)


def _with_context(response, name, extra):
    response = dict(response)
    output = dict(response.get("hookSpecificOutput") or {"hookEventName": name})
    output["additionalContext"] = (output.get("additionalContext", "") + chr(10) * 2 + extra).strip()
    response["hookSpecificOutput"] = output
    return response


def _ask_context(event, project, path, data, terminal, provider, prompt):
    """1.12.0: a message that names the team gets a one-time token for four_team_switch.py; any other message from
    the same session drops the token. Role tabs and launched workers get none (their input is written by agents)."""
    session = event.get("session_id")
    if not state.mentions_team(prompt):
        try:
            state.clear_ask(path, session=session, terminal=terminal)
        except OSError:
            pass
        return None
    if os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
        return None
    try:
        _, snapshot = _registry(project)
        if _role(snapshot, terminal)[0]:
            return None
        record = state.write_ask(path, session=session, terminal=terminal, provider=provider, said=prompt)
    except (*REGISTRY_ERRORS, OSError):
        return None
    return ASK_CONTEXT.format(state="on" if data["on"] else "off", token=record["token"],
                              tool=(ENGINE / "four_team_switch.py").as_posix())


def _handle_switch(event, name, project, path, data, provider, terminal, action, prompt):
    try:
        manager, snapshot = _registry(project)
        registry_error = False
    except REGISTRY_ERRORS:
        manager, snapshot, registry_error = None, None, True
    if action is not None:
        try:
            permitted = _switch_origin(project, provider, terminal, action, registry_error, snapshot)
        except (*REGISTRY_ERRORS, subprocess.SubprocessError):
            permitted = False
        if not permitted:
            if data["on"]:
                return _active_notice(name, project, provider, terminal, snapshot, registry_error,
                                      ORIGIN_NOTICE + " " + ON_NOTICE, manager=manager)
            return _notice(name, ORIGIN_NOTICE)
        if action != "status":
            try:
                data, _ = state._apply_prompt(path, prompt, owner=_owner_of(event, terminal, provider))
                state.clear_ask(path)
                try:
                    os.utime(path.with_suffix(".lock"))
                except OSError:
                    pass  # State changes also invalidate cached answers via the state file.
            except (OSError, RuntimeError, ValueError):
                return _notice(name, STATE_NOTICE)
        if action == "off" and data["on"]:
            return _notice(name, MINE_OFF_NOTICE.format(count=len(state.owners(data))))
        if data["on"]:
            return _active_notice(name, project, provider, terminal, snapshot, registry_error,
                                  ON_NOTICE, verified_main=True, manager=manager)
        if action == "off" and (registry_error or (snapshot or {}).get("roles") or (snapshot or {}).get("pending")):
            from four_team_roles import REGISTRY_COMMAND
            return _notice(name, f"{OFF_NOTICE}. 보관이 확인된 역할 탭은 메인에서 {REGISTRY_COMMAND} close로 닫아 주세요.")
        return _notice(name, OFF_NOTICE)
    return _active_notice(name, project, provider, terminal, snapshot, registry_error, manager=manager)


if __name__ == "__main__":
    cwd = os.environ.get("CLAUDE_PROJECT_DIR") if sys.argv[1] == "claude" else None
    print(json.dumps(handle(json.load(sys.stdin), sys.argv[1], cwd or os.getcwd()), ensure_ascii=False), end="")
