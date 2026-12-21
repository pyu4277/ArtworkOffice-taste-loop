"""Archive one newly created ArtworkOffice worker before submitting its Orca outcome."""
import argparse
import contextlib
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

import standard_evidence as standard
HOOK_TOOL_NAMES = json.loads((Path(__file__).resolve().parent / "hook_tool_names.json").read_text(encoding="utf-8"))
import launch_usage as usage
import wiki_choice


MARKER = "[ArtworkOffice single-task archive v1]"
INSTRUCTION = (MARKER + "\nIn a local Codex or Claude worker terminal, verify the assigned work and submit the outcome through "
               "archive_worker.py finish (see the ArtworkOffice skill). "
               "This replaces the raw Orca worker_done command.\n")
ISOLATED_ARCHIVE_LINE = "ArtworkOffice archive scope: temporary-test-vault"
ID = re.compile(r"ctx_[a-zA-Z0-9_-]+\Z")
UUID = re.compile(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}\Z")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def orca(*args):
    result = subprocess.run(["orca", "orchestration", *args, "--environment", "local", "--json"],
                            encoding="utf-8", capture_output=True, timeout=45)
    require(result.returncode == 0, result.stderr.strip() or result.stdout[:1500])
    record = json.loads(result.stdout)
    require(record.get("ok") is True, "Orca did not confirm the request")
    return record["result"]


def task_spec(observed):
    return observed["preamble"].replace("\r\n", "\n").partition("\n=== TASK ===\n")[2].strip()


def terminal_effect(worker, handle, action):
    return [(e.get("role"), e.get("action"), e.get("id")) for e in worker["effects"]
            if e.get("kind") == "terminal"] == [("agent", action, handle)]


def archived_ancestor(root, dispatch, worker, provider):
    folder = root / "000_Raw" / "ArtworkOffice" / dispatch["id"]
    archive, intent = folder / "conversation.jsonl", folder / "completion.md"
    require(all(root in p.resolve().parents for p in (archive, intent)), "Origin archive escapes the wiki")
    receipt = json.loads(intent.read_text("utf-8").split("\n", 2)[2])
    data = archive.read_bytes()
    require(receipt["dispatch"] == dispatch["id"] and receipt["task"] == dispatch["taskId"]
            and receipt["run"] == dispatch["runId"] and receipt["provider"] == provider and UUID.fullmatch(receipt["session"])
            and receipt["report"]["outcome"] == worker["state"] and len(data) == receipt["bytes"] > 0
            and hashlib.sha256(data).hexdigest() == receipt["sha256"], "Invalid origin archive receipt")
    if "standardStartSha256" in receipt or "standardSettingsSha256" in receipt:
        for filename, field in ((standard.START_FILE, "standardStartSha256"),
                                (standard.SETTINGS_FILE, "standardSettingsSha256")):
            path = folder / filename
            require(path.resolve() == path and standard.sha(path.read_bytes()) == receipt.get(field),
                    "Invalid archived Standard source")
    if "usageDecisionSha256" in receipt:
        path = folder / "usage-decision.json"
        require(path.resolve() == path and standard.sha(path.read_bytes()) == receipt["usageDecisionSha256"],
                "Invalid archived launch usage source")
    return receipt


def followup_chain(info, current, query, env):
    d, w, t, resource = (info[key] for key in ("dispatch", "worker", "terminal", "terminalResource"))
    origin = resource["originDispatchId"]
    parent = d["followUpOf"]
    handle, tree = d["assigneeHandle"], resource["worktreeId"]
    # W03-i: a role tab the user kept open takes its next assignment as a follow-up of the same terminal.
    kept_open = resource["retainedReason"] == "user_requested" and resource["releaseState"] == "retained"
    require(ID.fullmatch(origin) and origin != d["id"]
            and current["follow_up_of_dispatch_id"] == parent
            and (kept_open or not resource["retainedReason"] and resource["releaseState"] == "not_requested") and tree
            and tree == w["worktreeId"] == t["worktreeId"] == env.get("ORCA_WORKTREE_ID")
            and w["startOptions"]["terminal"] == handle and terminal_effect(w, handle, "reused"),
            "Follow-up is not the current exclusive, unretained reuse of its origin")
    tree_root = worktree_root(info, env)
    chain = []
    seen_dispatches, seen_tasks = {d["id"]}, {d["taskId"]}
    while True:
        require(isinstance(parent, str) and ID.fullmatch(parent) and parent not in seen_dispatches,
                "Missing or cyclic follow-up ancestry")
        prior = query("worker-show", "--dispatch", parent, "--full")
        od, ow, ot = (prior[key] for key in ("dispatch", "worker", "terminal"))
        is_origin = parent == origin
        require(prior["observation"].get("exactWorker") is True and ow["stage"] == "settled"
                and parent == od["id"] == ow["dispatchId"] and od["taskId"] not in seen_tasks
                and d["runId"] == od["runId"] and handle == od["assigneeHandle"] == ow["agentTerminalHandle"] == ot["handle"]
                and d["assigneePaneKey"] == od["assigneePaneKey"] and d["processIncarnation"] == od["processIncarnation"]
                and tree == ow["worktreeId"] == ot["worktreeId"] and ot["agentIdentity"] == t["agentIdentity"]
                and od["hostScope"] == d["hostScope"] == {"kind": "local", "hostId": "local"}
                and ot["executionHostId"] == "local" and terminal_effect(ow, handle, "created" if is_origin else "reused")
                and (is_origin or ow["startOptions"]["terminal"] == handle),
                "Invalid settled ancestor of this dedicated terminal")
        previous = query("dispatch-show", "--task", od["taskId"], "--preamble")
        record, spec = previous["dispatch"], task_spec(previous)
        require(record["id"] == parent and record["task_id"] == od["taskId"] and record["assignee_handle"] == handle
                and record["creator_handle"] == current["creator_handle"] and spec
                and record["launch_token_hash"] == current["launch_token_hash"]
                and record.get("follow_up_of_dispatch_id") == od.get("followUpOf"), "Foreign or inconsistent ancestor")
        root = assignment_archive_root(tree_root, parent, lambda: vault(env))
        chain.append((archived_ancestor(root, od, ow, t["agentIdentity"]), spec))
        if is_origin:
            require(od.get("followUpOf") is None and spec.startswith(INSTRUCTION + "ArtworkOffice "), "Unmanaged origin")
            break
        seen_dispatches.add(parent)
        seen_tasks.add(od["taskId"])
        parent = od.get("followUpOf")
    chain.reverse()
    first, previous = chain[0][0], chain[0][0]
    for receipt, _ in chain[1:]:
        require(receipt["originDispatch"] == first["dispatch"] and receipt["originSha256"] == first["sha256"]
                and receipt["session"] == first["session"], "Ancestor receipt differs from the managed origin")
        # First-generation receipts originally recorded only the origin, which is also their parent.
        if previous != first or "previousDispatch" in receipt or "previousSha256" in receipt:
            require(receipt.get("previousDispatch") == previous["dispatch"] and receipt.get("previousSha256") == previous["sha256"],
                    "Ancestor receipt differs from its immediate predecessor")
        previous = receipt
    return chain


def assignment(dispatch, query, env):
    require(ID.fullmatch(dispatch), "Invalid dispatch ID")
    info = query("worker-show", "--dispatch", dispatch, "--full")
    d, w, t = info["dispatch"], info["worker"], info["terminal"]
    resource = info["terminalResource"]
    handle = env.get("ORCA_TERMINAL_HANDLE")
    require(handle and handle == d["assigneeHandle"] == w["agentTerminalHandle"] == t["handle"]
            and d["assigneePaneKey"] == env.get("ORCA_PANE_KEY")
            and d["processIncarnation"] == resource["endpointIncarnation"]
            and d["id"] == w["dispatchId"] == dispatch
            and resource["ownerDispatchId"] == dispatch
            and resource["ownershipState"] == "owned" and resource["terminalHandle"] == handle
            and info["observation"].get("exactWorker") is True
            and t.get("executionHostId") == "local"
            and t["agentIdentity"] in ("codex", "claude"), "Expected this owned, local, supervised worker")
    observed = query("dispatch-show", "--task", d["taskId"], "--preamble")
    current = observed["dispatch"]
    launch_token = env.get("ORCA_AGENT_LAUNCH_TOKEN")
    require(launch_token and hmac.compare_digest(hashlib.sha256(launch_token.encode()).hexdigest(),
                                                current.get("launch_token_hash") or ""),
            "Orca launch credential does not belong to this dispatch")
    require(current["id"] == dispatch and current["assignee_handle"] == handle
            and current["task_id"] == d["taskId"] and current["creator_handle"] and current["creator_handle"] != handle,
            "Orca no longer assigns this task to this worker")
    spec = task_spec(observed)
    chain = []
    if d.get("followUpOf"):
        require(spec, "Missing follow-up specification")
        chain = followup_chain(info, current, query, env)
    else:
        require(resource["originDispatchId"] == dispatch and
                any(e.get("kind") == "terminal" and e.get("role") == "agent" and e.get("action") == "created"
                    and e.get("id") == handle for e in w["effects"])
                and spec.startswith(INSTRUCTION + "ArtworkOffice "), "Unmanaged task specification or terminal")
    if w["stage"] != "settled":
        status = info["observation"]
        require(status.get("status") == "live" and "agentWait" in status and status["agentWait"] is None,
                "Worker liveness or pending human input prevents completion")
    return d, w, t["agentIdentity"], spec, chain


def vault(env):
    """보관할 위키 — 이 PC 에서 설치 때 정한 방식(wiki_choice.py)을 따른다. 정하지 않았거나 사라졌으면 그 까닭으로 멈춘다(2026-12-10 R179)."""
    return wiki_choice.resolve(env)


def hook_pointer(dispatch):
    require(ID.fullmatch(dispatch), "Invalid worker session dispatch ID")
    return Path.home() / ".cache/artworkoffice/worker-sessions" / (dispatch + ".json")


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
    require(path.read_bytes() == data, "Archive read-back mismatch")


def recorded_session(dispatch, env):
    """The Codex thread the launcher recorded from the native assignment response, if it recorded one."""
    try:
        start = json.loads(standard.start_path(dispatch, env).read_bytes())
    except FileNotFoundError:
        return None
    if isinstance(start, dict) and start.get("accepted_by") == standard.CODEX_NATIVE_ACCEPTANCE:
        return start.get("session")
    return None


def transcript(dispatch, provider, env):
    pointer = hook_pointer(dispatch)
    if pointer.is_file():
        record = json.loads(pointer.read_text("utf-8"))
        session, path = record["session"], Path(record["path"])
    else:
        # The recorded process decides the thread; the finishing command's thread must still agree below.
        session = (recorded_session(dispatch, env) if provider == "codex" else None) or env.get("CODEX_THREAD_ID", "")
        require(provider == "codex" and UUID.fullmatch(session), "Missing trusted session hook binding")
        root = Path(env.get("CODEX_HOME", Path.home() / ".codex")) / "sessions"
        matches = list(root.glob("*/*/*/rollout-*-" + session + ".jsonl"))
        require(len(matches) == 1, "Expected one transcript for this Codex thread")
        path = matches[0]
    require(UUID.fullmatch(session) and path.is_file() and path.name.endswith(session + ".jsonl"),
            "Invalid native transcript binding")
    if provider == "codex":
        require(session == env.get("CODEX_THREAD_ID"), "Codex thread changed")
    return session, path


def claude_path(session, value, env):
    path = Path(value)
    require(UUID.fullmatch(session) and path.is_absolute() and path.name == session + ".jsonl",
            "Invalid Claude session file")
    path = path.resolve(strict=True)
    projects = {(root / "projects").resolve(strict=True) for root in standard.claude_config_roots(env)
                if (root / "projects").is_dir()}
    require(path.is_file() and path.name == session + ".jsonl" and path.parent.parent in projects,
            "Claude session file is outside the permitted projects folders")
    matches = {candidate.resolve(strict=True) for root in projects for candidate in root.glob(f"*/{session}.jsonl")
               if candidate.is_file() and candidate.resolve(strict=True).parent.parent in projects}
    require(matches == {path}, "Claude session file is outside the permitted roots or is ambiguous")
    return path


def claude_runtime(expected, d, spec, env, *, native_model=None):
    """Read only the session identified by this owned native PreToolUse event."""
    pointer = hook_pointer(d["id"])
    require(pointer.resolve() == pointer, "Claude hook binding is redirected")
    binding = json.loads(pointer.read_bytes())
    require(all(binding.get(key) == expected[key] for key in
                ("provider", "dispatch", "terminal", "process_sha256", "issued_sha256"))
            and binding.get("fast_disabled") is True, "Claude hook binding differs from the verified launch")
    session = binding["session"]
    path = claude_path(session, binding["path"], env)
    data = scoped_bytes(path, session, "claude", d, spec)
    responses = list(standard.claude_responses(data, session, expected["model"], expected["effort"], native_model))
    if not responses:
        raise FileNotFoundError("Claude has not written its first native Standard response")
    return session, responses[0]


def codex_session_path(session, supplied, env):
    require(UUID.fullmatch(session), "Invalid Codex session ID")
    roots = {Path.home() / ".codex"}
    roots.update(Path(env[key]) for key in ("CODEX_HOME", "ORCA_CODEX_HOME") if env.get(key))
    if env.get("APPDATA"):
        roots.update((Path(env["APPDATA"]) / "orca/codex-accounts").glob("*/home"))
    candidates = {item.resolve(strict=True) for root in roots
                  for item in (root / "sessions").glob(f"*/*/*/rollout-*-{session}.jsonl") if item.is_file()}
    path = Path(supplied).resolve(strict=True)
    require(candidates == {path}, "Codex native session file is foreign or ambiguous")
    return path


def codex_runtime(expected, d, spec, env, *, native_model=None):
    pointer = hook_pointer(d["id"])
    require(pointer.resolve() == pointer, "Codex hook binding is redirected")
    bound = json.loads(pointer.read_bytes())
    require(all(bound.get(key) == expected[key] for key in
                ("provider", "dispatch", "terminal", "process_sha256", "issued_sha256")),
            "Codex hook binding differs from the verified launch")
    session = bound["session"]
    path = codex_session_path(session, bound["path"], env)
    raw = path.read_bytes()
    data = scoped_bytes(path, session, "codex", d, spec, snapshot=raw, exact_delivery=True)
    prelude = standard.initial_events(raw, data, session)
    start = {**expected, "launch": {"native_model": native_model or expected["model"]}}
    standard.turn_settings(prelude, data, session, start)
    return session, standard.codex_first_response(data)


def matches_delivery(recorded, delivered):
    # Terminal paste may collapse or duplicate existing line boundaries.
    # Keep new boundaries within words, altered spaces and changed text distinct.
    recorded = re.sub(r"\n{2,}", "\n", recorded)
    delivered = re.sub(r"\n{2,}", "\n", delivered)
    pos = 0
    for char in delivered:
        if pos < len(recorded) and recorded[pos] == char:
            pos += 1
        elif char != "\n":
            return False
    return pos == len(recorded)


def native_message(row, index, session, provider):
    if provider == "codex":
        if index == 0:
            require(row["type"] == "session_meta" and row["payload"]["id"] == session,
                    "Wrong Codex session metadata")
        return row.get("payload", {}) if row["type"] == "response_item" else {}
    message = row.get("message", {}) if row["type"] == "user" else {}
    if message:
        require(row.get("sessionId") == session, "Wrong Claude session metadata")
    return message


def message_text(message):
    parts = message.get("content", [])
    body = parts if isinstance(parts, str) else "\n".join(
        p.get("text", "") for p in parts if p.get("type") in ("text", "input_text"))
    return body.replace("\r\n", "\n")


ORCA_HEADER = "You are working inside Orca, a multi-agent IDE. You are a dispatched worker."
CLAUDE_ORCA_PREFIX = "Please carry out this task from my Orca coordinator by following the brief I pasted below. " + chr(10) * 2
CLAUDE_ORCA_WRAPPER = re.compile(re.escape(CLAUDE_ORCA_PREFIX) +
    r'<pasted_content id="(?P<id>[0-9a-f]{4})">\n(?P<delivery>.*)\n</pasted_content id="(?P=id)">\n', re.S)
PASTED_TAG = re.compile(r"</?pasted_content\b")


def native_delivery(body, provider):
    """Remove only the Claude Orca transport envelope; keep the native bytes for proof."""
    if provider != "claude" or not (body.startswith(CLAUDE_ORCA_PREFIX)
            or ORCA_HEADER in body and PASTED_TAG.search(body)):
        return body
    wrapped = CLAUDE_ORCA_WRAPPER.fullmatch(body)
    require(wrapped is not None, "Invalid Claude Orca paste wrapper")
    delivery = wrapped["delivery"]
    require(delivery.startswith(ORCA_HEADER), "Claude Orca header must directly follow the paste tag")
    require(not PASTED_TAG.search(delivery), "Multiple Claude Orca paste wrappers")
    return delivery


def header_matches(header, dispatch, task, handle):
    # Orca can deliver the ID line without its line break ("task_59dde5bed687The coordinator ..."),
    # so the ID ends before an uppercase letter as well as before any non-ID character.
    return (set(re.findall(r"Your task ID is: (task_[\w-]+?)(?=[A-Z]|[^\w-]|$)", header)) == {task}
            and set(re.findall(r"--task-id (task_[\w-]+)", header)) == {task}
            and set(re.findall(r"--dispatch-id (ctx_[\w-]+)", header)) == {dispatch}
            and set(re.findall(r"orca orchestration send --from ([\w-]+)", header)) == {handle})


def followup_bytes(path, session, provider, d, spec, chain, *, snapshot=None):
    require(session == chain[0][0]["session"], "Follow-up session differs from the archived origin")
    raw = path.read_bytes() if snapshot is None else snapshot
    require(raw.endswith(b"\n"), "Transcript is incomplete; retry after it flushes")
    offset, archived_end, ancestor_index, start = 0, 0, 0, None
    handle = d["assigneeHandle"]
    notification = (r"You have \d+ orchestration messages?\. Run `orca orchestration check --terminal "
                    + re.escape(handle) + r"`\.")
    for i, line in enumerate(raw.splitlines(keepends=True)):
        position = offset
        offset += len(line)
        row = json.loads(line)
        if provider == "codex":
            require(i == 0 or row.get("type") != "session_meta", "Additional native session boundary")
        else:
            require(row.get("sessionId", session) == session, "Foreign Claude session in follow-up")
        message = native_message(row, i, session, provider)
        if message.get("role") != "user":
            continue
        body_text = native_delivery(message_text(message), provider)
        prefix, marker, preamble = body_text.partition(ORCA_HEADER)
        header, heading, body = preamble.partition("=== TASK ===")
        if not marker or not heading:
            require("You are working inside Orca," not in body_text or "=== TASK ===" not in body_text,
                    "Unrecognized native assignment boundary")
            continue
        require(not prefix.strip() or re.fullmatch(notification, prefix.strip()),
                "Unexpected content shares the native assignment")
        require(position >= archived_end, "Overlapping archived assignments")
        if ancestor_index < len(chain):
            receipt, ancestor_spec = chain[ancestor_index]
            require(header_matches(header, receipt["dispatch"], receipt["task"], handle)
                    and (ancestor_index == 0 or matches_delivery(body.strip(), ancestor_spec)),
                    "Missing or changed ancestor in native session")
            archived_end = position + receipt["bytes"]
            require(hashlib.sha256(raw[position:archived_end]).hexdigest() == receipt["sha256"],
                    "Native ancestor bytes differ from its archive")
            ancestor_index += 1
            continue
        require(start is None and header_matches(header, d["id"], d["taskId"], handle)
                and matches_delivery(body.strip(), spec), "Duplicate, foreign or changed native follow-up")
        start = position
    require(start is not None, "Exact native follow-up was not found")
    return raw[start:]


def scoped_bytes(path, session, provider, d, spec, *, snapshot=None, exact_delivery=False):
    raw = path.read_bytes() if snapshot is None else snapshot
    lines = raw.splitlines(keepends=True)
    start = None
    needs_readback = False
    native_tool_ids = set()
    require(raw.endswith(b"\n"), "Transcript is incomplete; retry after it flushes")
    for i, line in enumerate(lines):
        row = json.loads(line)
        message = native_message(row, i, session, provider)
        if needs_readback and provider == "claude" and row.get("type") == "assistant":
            require(row.get("sessionId") == session, "Foreign Claude tool call in assignment readback")
            native_tool_ids.update(part["id"] for part in (row.get("message") or {}).get("content", [])
                                   if isinstance(part, dict) and part.get("type") == "tool_use" and part.get("id"))
        if needs_readback:
            if provider == "codex":
                outputs = ([message.get("output")] if message.get("type") in
                           ("function_call_output", "custom_tool_call_output") else [])
            else:
                content = message.get("content") or []
                outputs = [part.get("content") for part in content if isinstance(part, dict)
                           and part.get("type") == "tool_result" and part.get("is_error") is not True
                           and part.get("tool_use_id") in native_tool_ids]
            blocks = [part for output in outputs for part in ([output] if isinstance(output, str) else
                      [entry.get("text", "") for entry in (output or []) if entry.get("type") in ("text", "input_text")])]
            if any(block.replace("\r\n", "\n").strip() == spec for block in blocks):
                needs_readback = False
        if message.get("role") != "user":
            continue
        body = native_delivery(message_text(message), provider)
        header, heading, recorded = body.partition("=== TASK ===")
        if header.startswith("You are working inside Orca,") and heading:
            require(start is None and (d["id"] in header and d["taskId"] in header if provider == "codex" and not exact_delivery else
                    header_matches(header, d["id"], d["taskId"], d["assigneeHandle"])),
                    "Transcript contains a different or reused assignment")
            if not matches_delivery(recorded.strip(), spec):
                # A multiline paste may submit only the initial paragraph. Accept
                # it only after the worker has actually read back the entire
                # authoritative brief inside this task's native transcript.
                title_end = spec.find("\n", len(INSTRUCTION))
                prefix = recorded.strip()
                require(not exact_delivery and title_end > 0 and any(
                    matches_delivery(prefix, spec[:end])
                    for end in range(title_end, len(spec)) if spec[end] == "\n"
                ), "Transcript contains a different or reused assignment")
                needs_readback = True
            start = i
    require(start is not None, "Assigned task was not found in the native transcript")
    require(not needs_readback, "Partial assignment requires the full original brief as a native tool result")
    return b"".join(lines[start:])


@contextlib.contextmanager
def locked(path):
    # Kernel releases the lock if the sender crashes or its terminal disappears.
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def eligible_for_submission(dispatch, worker):
    # Orca can miss the first turn after a delayed terminal paste. In either
    # state finish() independently verifies the native transcript and ownership.
    if worker["stage"] == "input_accepted":
        return dispatch["status"] == "dispatched"
    return (worker["stage"] == "turn_start_unobserved" and worker.get("state") == "start_unknown"
            and dispatch["status"] == "pending")


def worktree_root(info, env):
    """Orca's own terminal path is the root; the finishing command's environment may only agree with it."""
    native = (info.get("terminal") or {}).get("worktreePath")
    root = Path(native or env.get("ORCA_WORKTREE_PATH") or os.getcwd()).resolve(strict=True)
    if native and env.get("ORCA_WORKTREE_PATH"):
        require(Path(env["ORCA_WORKTREE_PATH"]).resolve() == root,
                "완료 명령의 작업공간 경로가 Orca가 알려 준 경로와 다릅니다. Orca 탭의 작업공간에서 다시 실행해 주세요.")
    return root


def present_launcher(project, dispatch):
    """The launcher that writes opening records writes the early identity record of the same dispatch."""
    folder = usage.journal(project)
    for path in sorted(folder.glob("*.identity.json")) if folder.is_dir() else ():
        name = path.name.partition(".")[0]
        if usage.ATTEMPT.fullmatch(name) and usage.read(usage.record_path(project, name, "identity")).get(
                "dispatch") == dispatch:
            return True
    return False


def opening_roots(tree, dispatch):
    """Read the launcher's opening record and compare its worktree with Orca's."""
    project = standard.four_team_state.project_root(tree)
    try:
        opening = usage.read(usage.record_path(project, dispatch, "opening"))
    except FileNotFoundError:
        require(not present_launcher(project, dispatch),
                "이 배정은 열기 기록을 작성하는 현재 실행기로 열렸는데 열기 기록이 없습니다. 보관 위치를 정할 수 없어 "
                "멈췄습니다. 메인에 알리고 사용량 일지를 확인해 주세요.")
        return None
    require(opening.get("dispatch") == dispatch, "Invalid opening record")
    require(Path(opening["worktree_path"]).resolve() == project,
            "작업공간이 실행기가 배정을 열 때 작성한 작업공간과 다릅니다.")
    return opening


def recorded_vault(opening):
    recorded = opening.get("vault") if opening else None
    if recorded is None:
        return None
    root = Path(recorded).resolve()
    require((root / "000_Raw").is_dir(),
            "실행기가 배정을 열 때 작성한 위키(000_Raw가 있는 폴더)를 찾을 수 없습니다. 위키 폴더가 옮겨졌는지 "
            "확인하고 메인에 알려 주세요.")
    return root


def assignment_archive_root(tree, dispatch, fallback):
    """Use the assignment's vault for reads, falling back only for earlier assignments without one."""
    return recorded_vault(opening_roots(tree, dispatch)) or fallback()


def archive_vault(spec, env, tree, dispatch):
    """K-B3: the wiki the launcher settled at the opening; the completion command never chooses another one.

    Returns the vault and whether the opening record (of an earlier launcher version) held no vault, in which
    case the vault the completion command resolves is used and that fact is recorded in the receipt."""
    opening = opening_roots(tree, dispatch)
    root = recorded_vault(opening)
    if root is None:
        return assignment_vault(spec, env), opening is not None
    named = env.get("ARTWORKOFFICE_WIKI_ROOT")
    require(not named or Path(named).expanduser().resolve() == root,
            "보관할 위키가 실행기가 배정을 열 때 작성한 위키와 다릅니다. 위키 경로를 바꾸지 말고 다시 실행해 주세요.")
    brief = standard.brief_binding(spec, INSTRUCTION)[0] if spec.startswith(INSTRUCTION) else spec
    if ISOLATED_ARCHIVE_LINE in brief.splitlines():
        require(assignment_vault(spec, env) == root,
                "보관할 위키가 실행기가 배정을 열 때 작성한 위키와 다릅니다. 위키 경로를 바꾸지 말고 다시 실행해 주세요.")
    return root, False


def independent_scope(opening, artifacts, reported, outcome):
    """R152 S4.4: an independent check changes exactly its report file, whether 4team1set is on or off."""
    if not opening or opening.get("kind") != "independent":
        return
    report = opening.get("report")
    named = [item["path"] for item in artifacts] + [item["path"] for item in reported]
    # A failed check may end without having written its report; it never names another file.
    require(isinstance(report, str) and (sorted(set(named)) == [report] or outcome == "failed" and not named),
            f"독립 검수 배정은 보고서 파일 하나({report})만 바꾼 파일로 보고할 수 있습니다. 지금 보고한 파일: "
            + (", ".join(named) or "없음") + f". --files-modified 에 {report} 만 지정해 다시 실행해 주세요. "
            "다른 파일을 바꿨다면 되돌린 뒤 보고해 주세요.")


def archive_opening(folder, tree, dispatch):
    """The opening record of the launcher is kept in the archive folder as written."""
    project = standard.four_team_state.project_root(tree)
    try:
        data = usage.record_path(project, dispatch, "opening").read_bytes()
    except FileNotFoundError:
        return {}
    copy = folder / "opening-record.json"
    require(copy.resolve() == copy, "Archived opening record is redirected")
    if copy.exists():
        require(copy.read_bytes() == data, "Existing archived opening record differs")
    else:
        atomic(copy, data)
    return {"openingRecordSha256": standard.sha(data)}


def artifact_receipts(value, env, tree=None, *, literal=False):
    """Hash reported output bytes at archive time, before worker_done is submitted.

    K-B6: with literal=True the value is one path (a comma in a file name is part of the name)."""
    if not value:
        return []
    try:
        raw = [value] if literal else json.loads(value) if value.lstrip().startswith("[") else value.split(",")
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("files_modified must be a comma-separated list or JSON string list") from exc
    require(isinstance(raw, list) and raw and all(isinstance(path, str) and path.strip() for path in raw),
            "files_modified must identify output files")
    root = tree or Path(env.get("ORCA_WORKTREE_PATH") or os.getcwd()).resolve(strict=True)
    if not literal and len(raw) > 1 and not value.lstrip().startswith("["):
        # Round 4 B7: a comma-separated list cannot name a file whose name holds a comma; say so plainly.
        whole = Path(value.strip().replace(chr(92), "/"))
        named = (root / whole).resolve() if not whole.is_absolute() and ".." not in whole.parts else None
        require(named is None or not named.is_file(),
                f"쉼표가 든 파일 이름({value.strip()})은 쉼표로 나눈 목록으로 지정할 수 없습니다. JSON 목록으로 지정해 "
                "주세요: --files-modified '" + json.dumps([value.strip()], ensure_ascii=False) + "'")
    receipts, seen = [], set()
    for item in raw:
        relative = Path(item.strip().replace("\\", "/"))
        require(not relative.is_absolute() and ".." not in relative.parts, "Reported output escapes the worktree")
        path = (root / relative).resolve(strict=True)
        require(root in path.parents and path.is_file(), "Reported output is not a worktree file")
        name = path.relative_to(root).as_posix()
        require(name not in seen, "Reported output is duplicated")
        seen.add(name)
        receipts.append({"path": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return receipts


def report_receipts(report, artifacts, env, tree):
    """K-11: a report path that is also a modified file is verified once, as that file."""
    named = {item["path"] for item in artifacts}
    return [item for item in artifact_receipts(report["report_path"], env, tree, literal=True)
            if item["path"] not in named]


def launch_usage_proof(d, w, spec, provider, query, env, root, tree=None):
    project = standard.four_team_state.project_root(tree or Path(env.get("ORCA_WORKTREE_PATH") or os.getcwd()))
    proof = usage.issued_proof(project, d["id"], required=usage.requires_proof(spec))
    if proof is None:
        if d.get("createdAt") or d.get("dispatchedAt"):
            at = standard.opening_time(d)
            require(not usage.task_has_opening(project, d["taskId"], d["runId"], at),
                    "Pre-launch usage proof is missing for this opening")
        return None
    issued = query("dispatch-show", "--task", d["taskId"], "--preamble")
    _, _, digests = standard.brief_binding(spec, INSTRUCTION)
    expected = standard.identity(d, w, issued["dispatch"]["creator_handle"], provider, digests)
    fixture = proof["decision"]["source"] == usage.FIXTURE
    if fixture:
        require(root == usage.fixture_root(env) / "wiki", "Synthetic usage belongs to a different test wiki")
    require(task_spec(issued) == spec and issued["dispatch"]["id"] == d["id"], "Issued usage assignment changed")
    require(proof["dispatched_at_ms"] == standard.opening_time(d)
            and proof["decision"]["scope"]["retry_of"] == d.get("retryOfDispatchId"),
            "Issued usage time differs from the native launch")
    usage.verify_proof(proof, expected, allow_fixture=fixture)
    return proof


def collected_usage(args, d, w, spec, provider, query, env, root, tree):
    """A failure report is always possible: when the usage evidence cannot be collected, say why instead."""
    try:
        return launch_usage_proof(d, w, spec, provider, query, env, root, tree), None
    except (KeyError, OSError, TypeError, ValueError) as exc:
        if args.outcome != "failed":
            raise
        # Only the cause of our own refusal is kept; a file error keeps its kind, never a path.
        reason = type(exc).__name__ if isinstance(exc, OSError) else str(exc)
        return None, ("usage evidence could not be collected: " + reason)[:300]


def archive_usage(folder, proof):
    if proof is None:
        return {}
    copy = folder / "usage-decision.json"
    data = usage.encoded(proof)
    require(copy.resolve() == copy, "Archived usage source is redirected")
    if copy.exists():
        require(copy.read_bytes() == data, "Existing archived usage decision differs")
    else:
        atomic(copy, data)
    return {"usageDecisionSha256": standard.sha(data)}


# The first usage decision of the W03-k launcher (2026-11-28T19:05:14Z, measured in the usage journal).
# Every native opening at or after it was issued by a launcher that writes a Standard start record;
# all 61 dispatches archived before R01 were opened earlier (measured, R01 group R report).
CURRENT_LAUNCHER_SINCE_MS = 1795892714079
OLDER_THAN_LAUNCHER = ("이 배정은 현재 관리 실행기로 열린 배정인데 Standard 시작 기록이 없습니다. "
                       "시작 기록 없이 완료를 보고할 수 없습니다. 메인에 알리고 실행기 기록을 확인해 주세요.")


def current_managed(spec, d):
    """True unless Orca's own issuance proves the assignment older than the managed launcher."""
    if usage.requires_proof(spec):
        return True
    if not (d.get("createdAt") or d.get("dispatchedAt")):
        return True
    return standard.opening_time(d) >= CURRENT_LAUNCHER_SINCE_MS


def archive_standard(folder, d, w, spec, provider, session, raw, conversation, query, env, *, usage_proof=None):
    try:
        start_bytes = standard.start_path(d["id"], env).read_bytes()
    except FileNotFoundError:
        # Older supervised tasks can still report. Team verification requires a managed start.
        require(usage_proof is None, "Missing verified managed Standard start")
        require(d.get("followUpOf") or not current_managed(spec, d), OLDER_THAN_LAUNCHER)
        require(provider == "codex" or d.get("followUpOf"), "Missing verified Claude Standard start")
        return {}
    issued = query("dispatch-show", "--task", d["taskId"], "--preamble")
    current = issued["dispatch"]
    require(task_spec(issued) == spec and current["id"] == d["id"],
            "Native assignment changed before archiving Standard evidence")
    _, _, digests = standard.brief_binding(spec, INSTRUCTION)
    expected = standard.identity(d, w, current["creator_handle"], provider, digests)
    start = standard.verify_start(standard.read_json(start_bytes, "Standard start"), expected,
                                  required_usage=usage_proof is not None)
    require(start.get("usage") == usage_proof, "Standard start and issued launch usage differ")
    settings = standard.build_settings(raw, conversation, session, start)
    settings_bytes = standard.encoded(settings)
    start_copy = folder / standard.START_FILE
    if start_copy.exists():
        require(start_copy.read_bytes() == start_bytes, "Existing archived Standard start differs")
    else:
        atomic(start_copy, start_bytes)
    settings_copy = folder / standard.SETTINGS_FILE
    if settings_copy.exists():
        previous = settings_copy.read_bytes()
        prior = standard.read_json(previous, "archived Standard settings")
        key = "turns" if provider == "codex" else "responses"
        require(prior == {**settings, key: settings[key][:len(prior[key])]},
                "Existing archived native settings diverged")
        if previous != settings_bytes:
            atomic(settings_copy, settings_bytes)
    else:
        atomic(settings_copy, settings_bytes)
    return {"standardStartSha256": standard.sha(start_bytes),
            "standardSettingsSha256": standard.sha(settings_bytes)}


def assignment_vault(spec, env):
    brief = standard.brief_binding(spec, INSTRUCTION)[0] if spec.startswith(INSTRUCTION) else spec
    root = vault(env)
    if ISOLATED_ARCHIVE_LINE in brief.splitlines():
        override = env.get(standard.four_team_state.TEST_STATE_DIR)
        require(override and env.get("ARTWORKOFFICE_WIKI_ROOT"), "This test assignment requires a temporary wiki")
        state = Path(override).resolve(strict=True)
        require(Path(tempfile.gettempdir()).resolve() in state.parents and root == state / "wiki"
                and root.is_dir(), "This test assignment can only archive inside its temporary state directory")
    return root


def isolated_both_ways(spec, d, env):
    """A state-folder override is accepted only when the issued assignment carries the isolated-archive line."""
    brief = standard.brief_binding(spec, INSTRUCTION)[0] if spec.startswith(INSTRUCTION) else spec
    if ISOLATED_ARCHIVE_LINE in brief.splitlines() or not env.get(standard.four_team_state.TEST_STATE_DIR):
        return
    require(not current_managed(spec, d),
            "격리 보관 줄이 없는 실제 배정에는 시험용 상태 폴더 설정을 쓸 수 없습니다. "
            "ARTWORKOFFICE_FOUR_TEAM_STATE_TEST_DIR를 지우고 다시 실행해 주세요.")


def finish(args, query=orca, env=os.environ):
    d, w, provider, spec, chain = assignment(args.dispatch, query, env)
    # A follow-up's own task text is Orca's notice; the managed origin carries the isolated-archive line.
    isolated_both_ways(chain[0][1] if chain else spec, d, env)
    tree = worktree_root(query("worker-show", "--dispatch", args.dispatch, "--full"), env)
    root, vault_missing = archive_vault(spec, env, tree, args.dispatch)
    usage_proof, usage_missing = collected_usage(args, d, w, spec, provider, query, env, root, tree)
    folder = root / "000_Raw" / "ArtworkOffice" / args.dispatch
    require(root in folder.resolve().parents, "Archive directory escapes the wiki")
    if chain and not folder.exists():
        session, source = transcript(args.dispatch, provider, env)
        followup_bytes(source, session, provider, d, spec, chain)
    folder.mkdir(parents=True, exist_ok=True)
    report = {key: getattr(args, key) for key in ("outcome", "subject", "body", "files_modified", "report_path")}
    artifacts = artifact_receipts(report["files_modified"], env, tree)
    # A report given only by path is verified like a modified file: inside the workspace, existing, hashed.
    reported = report_receipts(report, artifacts, env, tree)
    independent_scope(opening_roots(tree, args.dispatch), artifacts, reported, args.outcome)
    require(report["subject"].strip() and report["body"].strip(), "Completion needs a subject and report")
    with locked(folder / ".lock"):
        archive, intent = folder / "conversation.jsonl", folder / "completion.md"
        d, w, provider, spec, chain = assignment(args.dispatch, query, env)
        identity = dict(dispatch=d["id"], task=d["taskId"], run=d["runId"], provider=provider,
                        report=report, artifacts=artifacts)
        if reported:
            identity["reportArtifacts"] = reported
        if chain:
            origin, previous = chain[0][0], chain[-1][0]
            identity.update(originDispatch=origin["dispatch"], originSha256=origin["sha256"], session=origin["session"])
            if len(chain) > 1:
                identity.update(previousDispatch=previous["dispatch"], previousSha256=previous["sha256"])
        if w["stage"] == "settled" or (chain and intent.exists()):
            stored = json.loads(intent.read_text("utf-8").split("\n", 2)[2])
            require(all(stored.get(k) == v for k, v in identity.items()), "Different completion already exists")
        if w["stage"] == "settled":
            require(w["state"] == args.outcome and stored["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest(),
                    "Settled outcome or archived report differs")
            archived_ancestor(root, d, w, provider)
            require(stored.get("usageDecisionSha256") == (usage.digest(usage_proof) if usage_proof else None),
                    "Settled usage proof differs from the issued launch")
            return
        require(eligible_for_submission(d, w), "Worker is not assigned")
        session, source = transcript(args.dispatch, provider, env)
        if provider == "claude" and not chain:
            source = claude_path(session, source, env)
        snapshot = source.read_bytes()
        data = (followup_bytes(source, session, provider, d, spec, chain, snapshot=snapshot) if chain else
                scoped_bytes(source, session, provider, d, spec, snapshot=snapshot))
        digest = hashlib.sha256(data).hexdigest()
        if archive.exists():
            require(data.startswith(archive.read_bytes()), "Existing transcript has diverged")
        # A failed report stays possible without a start record: an opening whose start never verified must end.
        proof = (archive_standard(folder, d, w, spec, provider, session, snapshot, data, query, env,
                                  usage_proof=usage_proof)
                 if args.outcome == "succeeded" else {})
        proof.update(archive_usage(folder, usage_proof))
        proof.update(archive_opening(folder, tree, args.dispatch))
        if intent.exists() and args.outcome == "succeeded":
            old_intent = json.loads(intent.read_text("utf-8").split("\n", 2)[2])
            require(not old_intent.get("standardStartSha256")
                    or old_intent["standardStartSha256"] == proof.get("standardStartSha256"),
                    "Previously archived Standard start cannot be removed or replaced")
        atomic(archive, data)
        receipt = dict(identity, session=session, sha256=digest, bytes=len(data), **proof)
        if usage_missing:
            receipt["usageEvidenceUnavailable"] = usage_missing
        if vault_missing:
            # The opening record of an earlier launcher held no vault: the completion command's vault was used.
            receipt["openingVaultMissing"] = True
        atomic(intent, ("# ArtworkOffice completion submission\n\n" +
                        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode())
        # Refresh ownership after the disk writes. Only Orca decides whether its
        # own settled terminal can be reclaimed, including subsequent retention changes.
        fresh, state, _, fresh_spec, fresh_chain = assignment(args.dispatch, query, env)
        require(fresh["processIncarnation"] == d["processIncarnation"] and eligible_for_submission(fresh, state)
                and spec == fresh_spec and chain == fresh_chain,
                "Worker changed while archiving")
        require(collected_usage(args, fresh, state, spec, provider, query, env, root, tree)
                == (usage_proof, usage_missing), "Usage decision changed before completion")
        require(artifact_receipts(report["files_modified"], env, tree) == artifacts,
                "Reported artifact bytes changed before completion")
        require(report_receipts(report, artifacts, env, tree) == reported,
                "Report file bytes changed before completion")
        flags = []
        for key in ("files_modified", "report_path"):
            if report[key]:
                flags.extend(["--" + key.replace("_", "-"), report[key]])
        query("send", "--from", d["assigneeHandle"], "--type", "worker_done", "--task-id", d["taskId"],
              "--dispatch-id", d["id"], "--outcome", args.outcome, "--subject", args.subject,
              "--body", args.body, *flags)
        print(f"Archived {len(data)} bytes, SHA-256 {digest}; Orca accepted {args.outcome}")


def has_managed_ancestor(row, task):
    seen = {row["dispatchId"]}
    while not task_spec(task).startswith(INSTRUCTION):
        parent = task["dispatch"].get("follow_up_of_dispatch_id")
        if not parent:
            return False
        require(ID.fullmatch(parent) and parent not in seen, "Invalid or cyclic follow-up ancestry")
        seen.add(parent)
        prior = orca("worker-show", "--dispatch", parent, "--full")
        if prior["dispatch"]["assigneeHandle"] != row["terminal"]:
            return False
        task = orca("dispatch-show", "--task", prior["dispatch"]["taskId"], "--preamble")
    return True


SHELL_ARG = r"(?:[\w./:=+@-]+|'[^'\r\n]*'|\x22[^\x22\r\n$`\x5c]*\x22)"
SAFE_REPORT_COMMAND = re.compile(SHELL_ARG + r"(?:[ \t]+" + SHELL_ARG + r")*")


def pending_read_or_report(tool, event, terminal):
    if tool in ("read", "grep", "glob", "ls"):
        return True
    if tool not in ("bash", "powershell"):
        return False
    tool_input = event.get("tool_input") or {}
    command = tool_input.get("command")
    if not isinstance(command, str) or not SAFE_REPORT_COMMAND.fullmatch(command.strip()):
        return False
    words = shlex.split(command)
    if len(words) < 3 or words[0] not in ("orca", "orca.exe") or words[1] != "orchestration":
        return False
    action = words[2]
    allowed = {"ask": {"--from", "--question"}, "check": {"--terminal"},
               "send": {"--from", "--type", "--subject", "--body", "--task-id", "--dispatch-id"}}
    if action not in allowed:
        return False
    args = iter(words[3:])
    options = {}
    for option in args:
        key, sep, value = option.partition("=")
        if key in ("--json", "--full") and not sep:
            continue
        if key not in allowed[action] | {"--environment"} or key in options:
            return False
        options[key] = value if sep else next(args, "")
        if not options[key] or options[key].startswith("--"):
            return False
    if options.get("--environment", "local") != "local":
        return False
    if options.get("--terminal" if action == "check" else "--from", terminal) != terminal:
        return False
    if action == "send":
        return options.get("--type", "status") in ("status", "escalation")
    return True


def plain_protocol(tool, event, terminal):
    """A plain Orca worker's own brief read or worker_done, as (action, options); anything else is None.
    User decision 2026-12-21 (docs board R213, 「오르카 일꾼은 허용」): a Claude worker that Orca started for an
    ordinary task may read its brief and report completion; the managed (archive) worker guard stays as it is."""
    if tool not in ("bash", "powershell"):
        return None
    command = (event.get("tool_input") or {}).get("command")
    if not isinstance(command, str) or SAFE_REPORT_COMMAND.fullmatch(command.strip()) is None:
        return None
    words = shlex.split(command)
    if len(words) < 3 or words[0] not in ("orca", "orca.exe") or words[1] != "orchestration":
        return None
    keys = {"brief": {"--dispatch"},
            "send": {"--from", "--type", "--subject", "--body", "--task-id", "--dispatch-id", "--outcome"}}.get(words[2])
    if keys is None:
        return None
    options, rest = {}, iter(words[3:])
    for word in rest:
        key, sep, value = word.partition("=")
        if key in ("--json", "--full") and not sep:
            continue
        if key not in keys | {"--environment"} or key in options:
            return None
        options[key] = value if sep else next(rest, "")
        if not options[key] or options[key].startswith("--"):
            return None
    if options.pop("--environment", "local") != "local":
        return None
    if words[2] == "brief":
        return ("brief", options) if "--dispatch" in options else None
    ok = (options.get("--type") == "worker_done" and options.get("--from") == terminal
          and "--task-id" in options and "--dispatch-id" in options)
    return ("done", options) if ok else None


def hook(event):
    if event.get("hook_event_name") != "PreToolUse" or not os.environ.get("ORCA_TERMINAL_HANDLE"):
        return
    tool = event.get("tool_name", "")
    tool = (tool.rsplit("__", 1)[-1] if tool.lower().startswith("mcp__") else tool).lower().split(".")[-1].split(":")[-1]
    claude = (os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "cli" and not os.environ.get("CODEX_THREAD_ID")
              and bool(os.environ.get("ORCA_AGENT_LAUNCH_TOKEN")))
    codex = bool(os.environ.get("CODEX_THREAD_ID") and os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"))
    # E1 (H2 proposal 6.3): command tools (Monitor) and any tool whose input holds a command are shell tools.
    tool_input = event.get("tool_input", event.get("input", {}))
    shell = (tool in HOOK_TOOL_NAMES["shell_tools"] or tool in HOOK_TOOL_NAMES.get("command_tools", [])
             or isinstance(tool_input, dict) and any(isinstance(tool_input.get(key), str)
                                                    for key in HOOK_TOOL_NAMES.get("command_input_keys", [])))
    if not (claude or codex) and tool and not shell:
        return
    command = json.dumps(event.get("tool_input", event.get("input", {})), ensure_ascii=False)
    raw_send = "worker_done" in command and "orchestration" in command and "send" in command
    wrapped = "archive_worker.py" in command and "finish" in command
    if not (raw_send or wrapped or claude or codex):
        return
    readable = claude and not raw_send and pending_read_or_report(tool, event, os.environ["ORCA_TERMINAL_HANDLE"])
    protocol = claude and not readable and plain_protocol(tool, event, os.environ["ORCA_TERMINAL_HANDLE"])
    try:
        managed_hook(event, tool, claude, raw_send, readable, codex=codex, wrapped=wrapped, protocol=protocol)
    except (KeyError, OSError, RuntimeError, subprocess.SubprocessError, TypeError, ValueError) as exc:
        if readable:
            return
        if claude:
            raise ValueError("Claude write or completion held. Read the brief using Read; the launcher and hook "
                             "verify its issued SHA-256 without a shell call. Report through "
                             "a single Orca ask, check, or status/escalation command while Standard is pending. "
                             f"Cause: {exc}") from exc
        raise


def managed_hook(event, tool, claude, raw_send, readable, *, codex=False, wrapped=False, protocol=None):
    # Find this runtime's own worker independently of any ID in a command or prompt.
    cursor, candidates, seen, plain = [], [], set(), []
    while True:
        listing = orca("worker-list", "--limit", "100", *cursor)
        for row in listing["workers"]:
            if row.get("terminal") != os.environ["ORCA_TERMINAL_HANDLE"] or row["state"] not in ("ready", "start_unknown"):
                continue
            task = orca("dispatch-show", "--task", row["taskId"], "--preamble")
            if has_managed_ancestor(row, task):
                candidates.append(row["dispatchId"])
            elif row["state"] == "ready":
                plain.append((row["dispatchId"], row["taskId"]))
        page = listing.get("page") or listing
        next_cursor = page.get("nextCursor")
        if not next_cursor:
            require(not page.get("hasMore"), "Incomplete native worker inventory")
            break
        require(isinstance(next_cursor, str) and next_cursor not in seen, "Invalid native worker cursor")
        seen.add(next_cursor)
        cursor = ["--cursor", next_cursor]
    if not candidates:
        if protocol and len(plain) == 1 and (protocol[1].get("--dispatch") == plain[0][0] if protocol[0] == "brief" else
                                             (protocol[1]["--dispatch-id"], protocol[1]["--task-id"]) == plain[0]):
            return  # this terminal's one plain Orca dispatch: its own brief or worker_done
        require(not claude or readable, "Claude managed dispatch identity is not yet confirmed")
        return
    require(len(candidates) == 1, "Ambiguous managed worker on this terminal")
    dispatch = candidates[0]
    d, w, provider, spec, chain = assignment(dispatch, orca, os.environ)
    if raw_send:
        raise ValueError("Use archive_worker.py finish for this managed worker")
    path, session = event.get("transcript_path"), event.get("session_id")
    if codex and provider == "codex" and not chain and w.get("stage") == "turn_start_unobserved":
        thread = os.environ.get("CODEX_THREAD_ID")
        require(session in (None, thread) and thread, "Missing native Codex start binding")
        if not path:
            _, path = transcript(dispatch, "codex", os.environ)
        session = thread
        source = codex_session_path(session, path, os.environ)
        _, _, digests = standard.brief_binding(spec, INSTRUCTION)
        native = standard.identity(d, w, "", "codex", digests)
        proof = {key: native[key] for key in ("provider", "dispatch", "terminal", "process_sha256", "issued_sha256")}
        pointer = hook_pointer(dispatch)
        prior = json.loads(pointer.read_bytes()) if pointer.is_file() else None
        record = {**proof, "session": session, "path": str(source)}
        require(prior is None or prior == record, "Codex hook dispatch or session binding changed")
        if prior is None:
            atomic(pointer, standard.encoded(record))
        return
    if codex and not wrapped and not claude:
        return
    if claude and provider == "claude" and not chain:
        require(os.environ.get("CLAUDE_CODE_DISABLE_FAST_MODE") == "1", "Claude native Fast lock is missing")
        require(isinstance(session, str) and isinstance(path, str), "Claude session hook binding is missing")
        source = claude_path(session, path, os.environ)
        _, _, digests = standard.brief_binding(spec, INSTRUCTION)
        binding = standard.identity(d, w, "", provider, digests)
        proof = {key: binding[key] for key in ("provider", "dispatch", "terminal", "process_sha256", "issued_sha256")}
        pointer = hook_pointer(dispatch)
        record = {**proof, "session": session, "path": str(source), "fast_disabled": True}
        require(pointer.resolve() == pointer, "Claude hook binding is redirected")
        if not pointer.is_file():
            atomic(pointer, standard.encoded(record))
        else:
            require(json.loads(pointer.read_bytes()) == record, "Claude hook session or dispatch binding changed")
        if readable:
            return
        require(w.get("stage") == "input_accepted" and d.get("status") == "dispatched",
                "Claude managed input acceptance is still pending; only native read tools are available")
        launch_path = standard.start_path(dispatch)
        launch = standard.read_json(launch_path.read_bytes(), "Standard start") if launch_path.is_file() else {}
        native_model = launch.get("launch", {}).get("native_model")
        claude_runtime(binding, d, spec, os.environ, native_model=native_model)
        return
    if path and session:
        require(not chain or chain[0][0]["session"] == session, "Hook session differs from the archived origin")
        thread = os.environ.get("CODEX_THREAD_ID")
        require(provider != "codex" or not thread or session == thread, "Codex hook thread changed")
        atomic(hook_pointer(dispatch), json.dumps(dict(session=session, path=path)).encode())


def main():
    if sys.argv[1:] == ["hook"]:
        hook(json.load(sys.stdin))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["finish"])
    parser.add_argument("--dispatch", required=True)
    parser.add_argument("--outcome", required=True, choices=["succeeded", "failed"])
    parser.add_argument("--subject", required=True)
    parser.add_argument("--body", required=True)
    parser.add_argument("--files-modified")
    parser.add_argument("--report-path")
    finish(parser.parse_args())


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, IndexError) as error:
        print(f"ArtworkOffice completion held: {error}", file=sys.stderr)
        sys.exit(2)
