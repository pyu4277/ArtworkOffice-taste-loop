"""Launch one local ArtworkOffice worker using a provider with a Standard guard."""
import argparse
import contextlib
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from standard_tier import check_settings, classify_screen, observe_terminal, orca_query
from archive_worker import INSTRUCTION, ISOLATED_ARCHIVE_LINE, assignment_vault, atomic, claude_runtime, codex_runtime
import launch_usage as usage
import standard_evidence as evidence


class UnverifiedStart(ValueError):
    def __init__(self, message, result):
        super().__init__(message)
        self.dispatch, self.terminal = start_identity(result)


class OrcaStartRefusal(ValueError):
    def __init__(self, details):
        self.details = details
        super().__init__("start_unknown: Orca refused worker-start; do not submit input: "
                         + json.dumps(details, ensure_ascii=False))


def observe_plain_shell(handle, query=orca_query):
    """Exclude only a proven idle shell; an unknown TUI still blocks the launch."""
    terminal = query("terminal", "read", "--terminal", handle, "--screen").get("terminal")
    if not isinstance(terminal, dict):
        return "unverified", "unknown participant screen is unavailable"
    tail = terminal.get("tail")
    rows = terminal.get("tailRows")
    if (terminal.get("status") != "running" or terminal.get("source") != "screen"
            or not isinstance(tail, list) or len(tail) != 1
            or not isinstance(rows, list) or len(rows) != 1
            or rows[0].get("wrapped") is not False
            or terminal.get("truncated") is True or terminal.get("limited") is True):
        return "unverified", "unknown participant is not a proven idle shell"
    prompt = tail[0]
    if not isinstance(prompt, str):
        return "unverified", "unknown participant screen is malformed"
    # Orca creates a plain PowerShell pane for a new workspace. It has no
    # agentIdentity and displays only this prompt. Anything else stays closed.
    if re.fullmatch(r"PS [^\r\n>]+>\s*", prompt):
        return "excluded", "idle PowerShell terminal"
    return "unverified", "unknown participant is not a proven idle shell"


def managed_spec(text):
    """Accept only a task carrying the complete managed archive declaration."""
    normalized = text.replace("\r\n", "\n").lstrip("\ufeff")
    if not normalized.startswith(INSTRUCTION + "ArtworkOffice "):
        raise ValueError("unmanaged task: safe ArtworkOffice archive prefix is required")
    return normalized


def prepare_task(args, *, usage_required=False, approved_bytes=None):
    """Avoid splitting a managed long brief into separate interactive turns."""
    source = args.spec_file
    if source is None:
        return None  # --task is resolved from the run before any worker is started.
    contents = source.read_bytes()
    if approved_bytes is not None and contents != approved_bytes:
        raise ValueError("Approved launch brief changed after preflight")
    brief = managed_spec(contents.decode("utf-8-sig"))
    if not usage_required and len(contents) <= 1600 and "\n\n" not in brief.strip():
        return brief
    digest = hashlib.sha256(contents).hexdigest()
    # A content-addressed snapshot stays valid even if the input is edited.
    location = Path.home() / ".cache/artworkoffice/worker-briefs" / (digest + ".txt")
    atomic(location, contents)
    before, after = evidence.CLAUDE_POINTER if getattr(args, "agent", None) == "claude" else evidence.LEGACY_POINTER
    base = (getattr(args, "brief_base", None) or source.resolve().parent).resolve(strict=True)
    pointer = (INSTRUCTION + "ArtworkOffice file assignment. Read the complete UTF-8 brief at "
               + str(location) + before + digest + after
               + " Follow that file, including the archive instructions."
               + f" Resolve brief-relative paths against {base}."
               + (" " + usage.MARKER if usage_required else "")).encode("utf-8")
    args.spec_file = location.with_name(hashlib.sha256(pointer).hexdigest() + ".dispatch.txt")
    atomic(args.spec_file, pointer)
    return pointer.decode("utf-8")


def existing_task_spec(run, task, query=orca_query):
    listing = query("orchestration", "task-list", "--run", run, "--full")
    rows = listing.get("tasks")
    if listing.get("runId") != run or not isinstance(rows, list):
        raise ValueError("unverified: existing task inventory differs from the requested run")
    matches = [row for row in rows if isinstance(row, dict) and row.get("id") == task]
    if len(matches) != 1 or matches[0].get("run_id") != run or not isinstance(matches[0].get("spec"), str):
        raise ValueError("unverified: existing task does not belong to the requested run")
    return managed_spec(matches[0]["spec"])


def refusal_details(receipt, brief):
    error = receipt.get("error")
    if receipt.get("ok") is not False or not isinstance(error, dict):
        return {}
    private_key = re.compile(r"token|secret|password|account|credential|api.?key|authorization|brief|spec", re.I)
    private = {line.strip().casefold() for line in brief.splitlines() if line.strip()}
    private.update(value.casefold() for key, value in os.environ.items() if private_key.search(key) and len(value) >= 4)
    private.update(str(value).casefold() for fields in (receipt, error) for key, value in fields.items()
                   if private_key.search(key) and isinstance(value, str) and value)
    private.add(Path.home().name.casefold())
    private.discard("")
    private_syntax = re.compile(
        r"[\w.+-]+@[\w.-]+|\b(?:bearer|token|password|secret|credential|authorization|account|api.?key)\b"
        r"|--(?:spec(?:-file)?|prompt|env)\b|\bhttps?://", re.I)

    def visible(value):
        if not isinstance(value, str) or not value:
            return None
        if (not value.isprintable() or private_syntax.search(value)
                or any(fragment in value.casefold() for fragment in private)):
            return "[redacted]"
        return value[:500]

    details = {}
    for key in ("code", "message", "stage", "failedStage"):
        value = visible(error.get(key, receipt.get(key)))
        if value:
            details[key] = value
    hints = []
    for fields in (receipt, error):
        for key in ("recovery", "recoveryHint", "recoveryHints", "recoveryCommands", "hint"):
            value = fields.get(key)
            entries = value[:8] if isinstance(value, list) else [value]
            for entry in entries:
                if isinstance(entry, dict):
                    entry = entry.get("command") or entry.get("message") or entry.get("hint")
                hint = visible(entry)
                if hint and hint not in hints:
                    hints.append(hint)
    if hints:
        details["recoveryHints"] = hints
    return details


def run_json(command, timeout=75, *, brief=""):
    """Read a complete Orca receipt even when the command reports an uncertain start."""
    try:
        done = subprocess.run(command + ["--environment", "local", "--json"], capture_output=True,
                              encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("start_unknown: Orca worker-start transport timed out; do not submit input") from exc
    try:
        receipt = json.loads(done.stdout)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("start_unknown: Orca returned no complete start receipt; do not submit input") from exc
    if not isinstance(receipt, dict) or not isinstance(receipt.get("result"), dict):
        details = refusal_details(receipt, brief) if isinstance(receipt, dict) else {}
        if details:
            raise OrcaStartRefusal(details)
        raise ValueError("start_unknown: Orca returned a malformed start receipt; do not submit input")
    return done.returncode, receipt


def nested_values(value, key):
    if isinstance(value, dict):
        if key in value:
            yield value[key]
        for child in value.values():
            yield from nested_values(child, key)
    elif isinstance(value, list):
        for child in value:
            yield from nested_values(child, key)


def unique_id(record, keys, pattern):
    values = {str(value) for key in keys for value in nested_values(record, key)
              if isinstance(value, str) and re.fullmatch(pattern, value)}
    return next(iter(values)) if len(values) == 1 else None


def start_identity(record):
    """Prefer the worker identity at the start result root over nested coordinator metadata."""
    if not isinstance(record, dict):
        return None, None
    dispatch_keys = ("dispatchId", "dispatch_id", "id")
    terminal_keys = ("terminal", "terminalHandle", "assigneeHandle", "agentTerminalHandle")

    def direct(keys, pattern):
        values = {record.get(key) for key in keys
                  if isinstance(record.get(key), str) and re.fullmatch(pattern, record[key])}
        return next(iter(values)) if len(values) == 1 else None

    dispatch_id = direct(dispatch_keys, r"ctx_[\w-]+")
    terminal = direct(terminal_keys, r"term_[\w-]+")
    if dispatch_id and terminal:
        return dispatch_id, terminal
    return (unique_id(record, dispatch_keys, r"ctx_[\w-]+"),
            unique_id(record, terminal_keys, r"term_[\w-]+"))


def accepted_effect(record):
    return any(isinstance(effect, dict) and effect.get("kind") == "dispatch_input"
               and effect.get("state") == "accepted"
               for effects in nested_values(record, "effects") if isinstance(effects, list)
               for effect in effects)


def staged_standard(frame, handle, spec, *, metadata=None):
    """Verify the native composer, exact staged bytes, and Standard footer without reading body text."""
    if not isinstance(frame, dict) or frame.get("draft") != spec:
        return False, "staged input differs from the managed task"
    return staged_footer(frame, handle, metadata=metadata)


def staged_footer(frame, handle, *, metadata=None):
    tail = frame.get("tail") if isinstance(frame, dict) else None
    if not isinstance(tail, list):
        return False, "native staged composer is unavailable"
    probe = dict(frame, tail=list(tail))
    prompt = next((i for i in reversed(range(len(tail))) if isinstance(tail[i], str)
                   and tail[i].rstrip().startswith("›")), None)
    if prompt is None:
        return False, "native staged composer is unavailable"
    probe["tail"][prompt] = "›"
    return classify_screen(probe, handle, metadata=metadata)


PLACEHOLDER = re.compile(r"\[Pasted Content ([1-9][0-9]*) chars\]")


def submit_command(dispatch, run, worktree, agent, *, role=None, lecture=None):
    """The one recovery command that submits a staged draft once (role tool for roles, launcher otherwise)."""
    def quoted(value):
        # Round 4 B5: each value stays one argument when pasted, also with a space (POSIX shells and PowerShell).
        return '"' + str(value) + '"'

    if role in evidence.ROLES and lecture:
        engine = Path(__file__).resolve().parent.as_posix()
        return (f'python -X utf8 "{engine}/four_team_roles.py" submit --role {quoted(role)} '
                f"--lecture {quoted(lecture)}")
    return (f'python -X utf8 "{Path(__file__).resolve().as_posix()}" --submit-staged {quoted(dispatch)} '
            f"--agent {quoted(agent)} --run {quoted(run)} --worktree {quoted(worktree)}")


def manual_staged_steps(frame, issued, handle, task, model, effort, *, command=None):
    draft = frame.get("draft") if isinstance(frame, dict) else None
    if not isinstance(draft, str) or not PLACEHOLDER.search(draft):
        return None
    if command:
        # The single-use command checks the same dispatch, process and an unchanged draft and reserves the Enter.
        return (f"Codex exposes paste placeholders instead of exact text. Submit the staged draft once with: {command} . "
                "It checks the same tab, process, Standard footer and the unchanged draft against the issued preamble "
                "and refuses a second submission. Never resend text. Then reconcile the same dispatch.")
    return (f"Codex exposes paste placeholders instead of exact text. Verify the same tab, Standard footer ({model}, {effort}), "
            f"and compare `orca terminal read --terminal {handle} --screen` with `orca orchestration dispatch-show "
            f"--task {task} --preamble`: the visible prefix must match, all visible parts must occur uniquely in order, "
            f"the indicated lengths plus visible characters must account for the issued preamble ({len(issued)} characters) "
            "after folding only whitespace, and nothing except that delivery may follow the last part. If all agree and "
            f"the composer still holds the unsent draft, run `orca terminal send --terminal {handle} --enter` once. "
            "Never resend text. Then reconcile the same dispatch from its native response.")


def placeholder_draft_matches(draft, issued):
    """True when a staged draft is the issued text, exactly or with Codex paste placeholders standing for parts."""
    if not isinstance(draft, str):
        return False
    if draft == issued:
        return True
    pieces = PLACEHOLDER.split(draft)
    if len(pieces) < 3:
        return False
    position = 0
    for index, piece in enumerate(pieces):
        if index % 2:
            position += int(piece)
            if position > len(issued):
                return False
            continue
        words = piece.split()
        if not words:
            continue
        core = r"\s+".join(map(re.escape, words))
        found = re.compile(r"\s*" + core + r"\s*").match(issued, position)
        # Every visible part of some length must occur once in the issued text, in order.
        if not found or (len(piece.strip()) >= 8 and len(re.findall(core, issued)) != 1):
            return False
        position = found.end()
    return issued[position:].strip() == ""


SCROLL_MARK = re.compile(r"\s*[↑↓]\s*$")


def composer_draft(tail):
    """The visible composer of a Codex screen whose last paste is folded into a placeholder: from the last prompt
    line before that placeholder to the placeholder itself, with the scroll arrows Codex adds removed. None when the
    screen does not end its composer with a placeholder."""
    lines = [str(line) for line in tail or []]
    folded = [index for index, line in enumerate(lines) if PLACEHOLDER.search(line)]
    if not folded:
        return None
    starts = [index for index in range(folded[-1] + 1) if lines[index].lstrip().startswith("›")]
    if not starts:
        return None
    part = lines[starts[-1]:folded[-1] + 1]
    part[0] = part[0].lstrip()[1:]
    text = chr(10).join(SCROLL_MARK.sub("", line) for line in part)
    last = list(PLACEHOLDER.finditer(text))[-1]
    return text[:last.end()] if not text[last.end():].strip() else None


def scrolled_draft_matches(draft, issued):
    """True when a scrolled Codex composer shows a unique part of the issued text and its paste placeholders
    account for the rest exactly (measured 2026-12-01). Screen wrapping can split a word, so visible parts are
    compared with all whitespace removed; placeholder lengths count the issued characters as they are."""
    if not isinstance(draft, str) or not isinstance(issued, str):
        return False
    pieces = PLACEHOLDER.split(draft)
    if len(pieces) < 3:
        return False
    keep = [index for index, char in enumerate(issued) if not char.isspace()]
    dense = "".join(issued[index] for index in keep)
    position = None
    for index, piece in enumerate(pieces):
        if index % 2:
            if position is None:
                return False
            position += int(piece)
            if position > len(issued):
                return False
            continue
        bare = "".join(piece.split())
        if not bare:
            continue
        hits = [found.start() for found in re.finditer(re.escape(bare), dense)]
        if position is None:
            # The first visible part may begin anywhere (the composer is scrolled) but must name one place.
            if len(bare) < 40 or len(hits) != 1:
                return False
            start = hits[0]
        else:
            start = next((count for count, at in enumerate(keep) if at >= position), len(keep))
            if dense[start:start + len(bare)] != bare or (len(bare) >= 8 and len(hits) != 1):
                return False
        position = keep[start + len(bare) - 1] + 1
    return position is not None and issued[position:].strip() == ""


def submit_staged(dispatch_id, terminal, run, worktree, agent, query=orca_query, *, selection=None,
                  reservation_root=None):
    """Submit the staged draft of a pending Codex start once, under the launcher's submit-once reservation."""
    if agent != "codex":
        raise ValueError("대기 중인 초안을 한 번 보내는 명령은 Codex 탭에만 씁니다.")
    details = query("orchestration", "worker-show", "--dispatch", dispatch_id, "--full")
    d, w, terminal, incarnation = verify_worker(details, dispatch_id, terminal, run, worktree, agent)
    if w.get("stage") != "turn_start_unobserved" or accepted_effect(details):
        raise ValueError("이 배정은 이미 입력을 받았거나 초안이 대기 중이 아닙니다. 보내지 않았습니다. "
                         "reconcile로 이어 가 주세요.")
    issued = query("orchestration", "dispatch-show", "--task", d["taskId"], "--preamble")
    dispatch = issued.get("dispatch") or {}
    if (dispatch.get("id") != dispatch_id or dispatch.get("assignee_handle") != terminal
            or dispatch.get("process_incarnation") != incarnation):
        raise ValueError("Orca가 알려 주는 배정 · 탭 · 프로세스가 대기 항목과 다릅니다. 보내지 않았습니다.")
    drafted = issued["preamble"].replace(chr(13) + chr(10), chr(10)).rstrip(chr(10))
    frame = query("terminal", "read", "--terminal", terminal, "--screen", "--limit", "80").get("terminal")
    if not isinstance(frame, dict) or not placeholder_draft_matches(frame.get("draft"), drafted):
        raise ValueError("탭의 초안이 Orca가 발급한 글과 같지 않습니다. 보내지 않았습니다. 탭을 확인해 주세요.")
    metadata = {}
    verdict, reason = staged_footer(frame, terminal, metadata=metadata)
    effective = (w.get("startOptions") or {}).get("launch", {}).get("effective", {})
    expected = {"model": (selection or {}).get("native_model", effective.get("model")), "effort": effective.get("effort")}
    if verdict != "standard" or metadata != expected:
        raise ValueError(f"탭의 보통 속도 표시를 확인하지 못했습니다({verdict}: {reason}). 보내지 않았습니다.")
    root = reservation_root or evidence.start_path(dispatch_id).parent.parent / "start-submissions"
    state, record, lock, identity = reserve_submission(root, dispatch_id, incarnation, drafted)
    if state != "new":
        raise ValueError(f"이 배정의 초안은 이미 한 번 보냈습니다(예약 상태 {state}"
                         + (": 실행기가 Enter 직전이나 도중에 멈춘 상태" if state == "reserved" else "")
                         + "). 다시 보내지 않습니다. reconcile로 이어 가 주세요.")
    try:
        query("terminal", "send", "--terminal", terminal, "--enter")
    except Exception:
        settle_submission(record, lock, identity, "ambiguous")
        raise
    settle_submission(record, lock, identity, "submitted")
    return {"status": "submitted", "dispatch": dispatch_id, "terminal": terminal, "enterSent": True}


def native_submit_accepted(receipt, terminal, incarnation):
    if receipt.get("ok") is not True:
        return False
    result = receipt.get("result") or {}
    handles = {str(v) for v in nested_values(result, "terminal") if isinstance(v, str)}
    incarnations = {str(v) for key in ("incarnationId", "endpointIncarnation", "processIncarnation")
                    for v in nested_values(result, key) if isinstance(v, str)}
    flags = {key: list(nested_values(result, key)) for key in
             ("accepted", "inputAccepted", "submitted", "submissionObserved", "turnStarted")}
    input_ok = True in flags["accepted"] or True in flags["inputAccepted"]
    turn_ok = any(True in flags[key] for key in ("submitted", "submissionObserved", "turnStarted"))
    return input_ok and turn_ok and (not handles or handles == {terminal}) and (
        not incarnations or incarnations == {incarnation})


@contextlib.contextmanager
def submission_lock(path):
    """Serialize a durable Enter reservation across independent launcher calls."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def submission_record(root, dispatch_id, incarnation, spec):
    identity = {"dispatch": dispatch_id, "incarnation": incarnation,
                "brief_sha256": hashlib.sha256(spec.encode("utf-8")).hexdigest()}
    folder = root or (Path.home() / ".cache" / "artworkoffice" / "start-submissions")
    return folder / (dispatch_id + ".json"), folder / (dispatch_id + ".lock"), identity


def reserve_submission(root, dispatch_id, incarnation, spec):
    record, lock, identity = submission_record(root, dispatch_id, incarnation, spec)
    with submission_lock(lock):
        if record.exists():
            previous = json.loads(record.read_text(encoding="utf-8"))
            if any(previous.get(key) != value for key, value in identity.items()):
                raise ValueError("start_unknown: a different input already owns this dispatch reservation")
            return previous.get("state"), record, lock, identity
        atomic(record, json.dumps({**identity, "state": "reserved"}, sort_keys=True).encode("utf-8"))
    return "new", record, lock, identity


def settle_submission(record, lock, identity, state):
    with submission_lock(lock):
        current = json.loads(record.read_text(encoding="utf-8"))
        if any(current.get(key) != value for key, value in identity.items()):
            raise ValueError("start_unknown: submission reservation identity changed")
        atomic(record, json.dumps({**identity, "state": state}, sort_keys=True).encode("utf-8"))


def runtime_standard(details, agent, frame, handle, *, draft=None):
    """Verify the new runtime itself, not only provider configuration or an accepted effect."""
    if agent == "codex":
        metadata = {}
        verdict, reason = (classify_screen(frame, handle, metadata=metadata) if draft is None
                           else staged_standard(frame, handle, draft, metadata=metadata))
        if verdict != "standard":
            raise ValueError(f"new Codex runtime is not verified Standard ({verdict}: {reason})")
        return metadata
    raise ValueError(f"No verified Standard runtime adapter for {agent}")


def verify_worker(details, dispatch_id, terminal, run, worktree, agent):
    d, w, t, resource = (details.get(key) for key in ("dispatch", "worker", "terminal", "terminalResource"))
    if not all(isinstance(row, dict) for row in (d, w, t, resource)):
        raise ValueError("start_unknown: supervised worker ownership is incomplete; do not submit input")
    observed_terminals = {d.get("assigneeHandle"), w.get("agentTerminalHandle"), t.get("handle"),
                          resource.get("terminalHandle")}
    if terminal is None and len(observed_terminals) == 1:
        terminal = next(iter(observed_terminals))
    if not isinstance(terminal, str) or not re.fullmatch(r"term_[\w-]+", terminal):
        raise ValueError("start_unknown: receipt and worker state lack one exact terminal; do not submit input")
    incarnation = d.get("processIncarnation")
    if not (isinstance(incarnation, str) and incarnation and d.get("id") == dispatch_id and d.get("runId") == run
            and w.get("dispatchId") == dispatch_id
            and d.get("assigneeHandle") == terminal == w.get("agentTerminalHandle") == t.get("handle")
            and t.get("worktreeId") == w.get("worktreeId") and "id:" + t.get("worktreeId", "") == worktree
            and t.get("executionHostId") == "local" and t.get("agentIdentity") == agent
            and details.get("observation", {}).get("exactWorker") is True
            and resource.get("ownerDispatchId") == resource.get("originDispatchId") == dispatch_id
            and resource.get("ownershipState") == "owned"
            and resource.get("terminalHandle") == terminal and resource.get("endpointIncarnation") == incarnation):
        raise ValueError("start_unknown: worker ownership or incarnation differs; do not submit input")
    return d, w, terminal, incarnation


def persist_start(path, lock, start, expected):
    with submission_lock(lock):
        if path.exists():
            prior = evidence.verify_start(evidence.read_json(path.read_bytes(), "Standard start"), expected)
            if any(prior.get(key) != start.get(key) for key in
                   ("role", "package", "launch", "session", "first_response_sha256", "usage")):
                raise ValueError("Conflicting Standard start role or package")
            return prior
        try:
            atomic(path, evidence.encoded(start))
        except (OSError, ValueError):
            path.unlink(missing_ok=True)
            raise
        return start


class UnacceptableStart(ValueError):
    """The issued assignment can never be accepted; its live tab must be stopped once by hand."""


def header_role(brief):
    """The role the brief header declares, or None when it declares none."""
    header = brief[len(INSTRUCTION):].partition(chr(10))[0]
    explicit = re.fullmatch(r"ArtworkOffice (?:four-team / (situation|meta|(?:report evidence )?execution)"
                            r"|(Situation|Meta|Execution) / \S.*)", header, re.I)
    return (explicit[1] or explicit[2]).lower().split()[-1] if explicit else None


def brief_role(brief, role, package):
    """One rule for the role of a brief, run before the opening and again on the issued text."""
    explicit_role = header_role(brief)
    if explicit_role:
        if role is not None and role != explicit_role:
            raise UnacceptableStart("Managed startup role differs from the issued brief")
        return explicit_role
    if role is not None:
        header, _, approval = brief[len(INSTRUCTION):].partition(chr(10))
        if (role != "execution" or not header.endswith(" / " + str(package))
                or not re.fullmatch(r"v3:[a-f0-9]{64}", approval.partition(chr(10))[0])):
            raise UnacceptableStart("Managed startup has no role or execution approval declaration")
    return role


def opening_role(brief, role, package):
    """Refuse before any usage reading or Orca call when the brief and the arguments disagree."""
    declared = header_role(brief)
    try:
        if brief_role(brief, role, package) == role:
            return role
    except UnacceptableStart:
        pass
    raise ValueError(f"브리프 머리말의 역할({declared or '선언 없음'})과 이 실행의 역할({role or 'worker'})이 다릅니다. "
                     "탭을 열지 않았고 사용량 결정도 작성하지 않았습니다. 브리프 머리말이나 --evidence-role을 맞춘 뒤 "
                     "다시 실행해 주세요.")


def stop_command(dispatch):
    return f"orca orchestration worker-stop --dispatch {dispatch}"


def recover_staged_start(start_result,expected_spec, run, worktree, agent, query=orca_query,
                         reservation_root=None, *, role=None, package=None, selection=None, reconcile=False,
                         usage_project=None, decision=None, lecture=None, reconcile_attempt=None):
    """Observe the exact supervised process around acceptance and preserve its start record."""
    dispatch_id, terminal = start_identity(start_result)
    if not dispatch_id:
        raise ValueError("start_unknown: receipt lacks one exact dispatch; do not submit input")
    details = query("orchestration", "worker-show", "--dispatch", dispatch_id, "--full")
    d, w, terminal, incarnation = verify_worker(details, dispatch_id, terminal, run, worktree, agent)
    confirmed = {"dispatchId": dispatch_id, "terminalHandle": terminal}
    start_result.update(confirmed)
    issued = query("orchestration", "dispatch-show", "--task", d.get("taskId"), "--preamble")
    dispatch = issued.get("dispatch") or {}
    observed = (issued.get("preamble") or "").replace("\r\n", "\n").partition("\n=== TASK ===\n")[2].strip()
    if (dispatch.get("id") != dispatch_id or dispatch.get("task_id") != d["taskId"]
            or dispatch.get("run_id") != run or dispatch.get("assignee_handle") != terminal
            or dispatch.get("process_incarnation") != incarnation
            or not isinstance(dispatch.get("creator_handle"), str) or observed != expected_spec.strip()):
        raise ValueError("start_unknown: authoritative dispatched task differs; do not submit input")
    brief, _, digests = evidence.brief_binding(observed, INSTRUCTION)
    role = brief_role(brief, role, package)
    if agent not in evidence.TIERS:
        runtime_standard(details, agent, None, terminal)
    binding = evidence.identity(d, w, dispatch["creator_handle"], agent, digests)
    path = evidence.start_path(dispatch_id, root=reservation_root / "starts" if reservation_root else None)
    launch = w["startOptions"]["launch"]
    selected = selection or {"agent": agent, "model": None, "effort": None}
    required = {key: selected[key] for key in ("agent", "model", "effort") if selected[key] is not None}
    if (binding["provider"] != selected["agent"] or any(
            launch["effective"].get(key) != value for key, value in required.items())
            or ("requested" in launch or agent == "claude") and any(
                launch.get("requested", {}).get(key) != value for key, value in required.items())):
        raise ValueError("Orca requested or effective options differ from the selected launch")
    record_launch = {"launch": selected} if "work_level" in selected else {}
    startup_version = 1
    if usage_project is not None:
        dispatched = evidence.opening_time(d)
        proof = None
        if reconcile and decision is None:
            proof = usage.issued_proof(usage_project, dispatch_id)
            if proof is None:
                decision = pending_opening_decision(usage_project, dispatch_id, terminal, attempt=reconcile_attempt)
        if decision is not None:
            if decision["scope"]["retry_of"] != d.get("retryOfDispatchId"):
                raise ValueError("Issued retry ancestry differs from the opening request")
            proof = usage.bind(usage_project, decision, binding, dispatched,
                               allow_fixture=decision["source"] == usage.FIXTURE)
        elif proof is None:
            proof = usage.issued_proof(usage_project, dispatch_id, required=usage.requires_proof(observed))
            if proof is None and usage.task_has_opening(usage_project, d["taskId"], run, dispatched):
                raise ValueError("Expected pre-launch decision for this retry or existing task")
        if proof is not None:
            is_fixture = proof["decision"]["source"] == usage.FIXTURE
            if is_fixture:
                usage.fixture_root(os.environ)
            confirmed_launch = usage.verify_proof(proof, binding, allow_fixture=is_fixture)
            if (confirmed_launch != selected or proof["decision"]["scope"]["role"] != role
                    or proof["decision"]["scope"]["package"] != package
                    or proof["decision"]["scope"]["retry_of"] != d.get("retryOfDispatchId")
                    or proof["dispatched_at_ms"] != dispatched
                    or any(launch.get("requested", {}).get(key) != value for key, value in required.items())):
                raise ValueError("Issued usage proof differs from this approved launch")
            startup_version = 2
            record_launch["usage"] = proof
            if reconcile:
                restore_opening_record(usage_project, proof["decision"]["attempt"], dispatch_id, d["taskId"])
    elif usage.requires_proof(observed):
        raise ValueError("Managed opening requires its issued usage proof")

    def refresh():
        fresh = query("orchestration", "worker-show", "--dispatch", dispatch_id, "--full")
        latest, worker, _, process = verify_worker(fresh, dispatch_id, terminal, run, worktree, agent)
        if process != incarnation or evidence.identity(latest, worker, binding["creator"], agent, digests) != binding:
            raise ValueError("start_unknown: the worker changed during Standard observation")
        return fresh

    if path.is_file():
        prior = evidence.verify_start(evidence.read_json(path.read_bytes(), "Standard start"), binding,
                                      required_usage=startup_version == 2)
        if ((prior["role"], prior["package"]) != (role, package)
                or prior.get("launch") != record_launch.get("launch")
                or prior.get("usage") != record_launch.get("usage")):
            raise ValueError("Conflicting Standard start role or package")
        refresh()
        if agent == "claude":
            session, first = claude_runtime(binding, d, observed, os.environ, native_model=selected.get("native_model"))
            if (prior["session"], prior["first_response_sha256"]) != (session, first["source_sha256"]):
                raise ValueError("Previously verified Claude startup response changed")
        elif prior["accepted_by"] == evidence.CODEX_NATIVE_ACCEPTANCE:
            session, first = codex_runtime(binding, d, observed, os.environ, native_model=selected.get("native_model"))
            if (prior["session"], prior["first_response_sha256"]) != (session, first["source_sha256"]):
                raise ValueError("Previously verified Codex assignment response changed")
        return {"status": "accepted", "dispatch": dispatch_id, "terminal": terminal,
                "incarnation": incarnation, "enterSent": False}

    if agent == "claude":
        pending = {"dispatchId": dispatch_id, "terminalHandle": terminal}
        if not accepted_effect(details) or w.get("stage") != "input_accepted":
            raise UnverifiedStart("Claude has no observed input acceptance; do not submit input", pending)
        try:
            session, first = claude_runtime(binding, d, observed, os.environ,
                                           native_model=selected.get("native_model"))
        except FileNotFoundError as exc:
            raise UnverifiedStart("Claude Standard evidence is pending; await its native response", pending) from exc
        if not accepted_effect(refresh()) or evidence.stamp(first["at"]) < evidence.orca_stamp(d["dispatchedAt"]):
            raise ValueError("Claude response precedes its verified input acceptance")
        start = {**binding, **record_launch, "version": startup_version, "method": evidence.CLAUDE_METHOD, "verdict": "standard",
                 "role": role, "package": package, "observed_at": datetime.now(timezone.utc).isoformat(),
                 "accepted_by": evidence.ACCEPTANCE[0], "session": session, "first_response_sha256": first["source_sha256"]}
        evidence.verify_start(start, binding)
        persist_start(path, path.with_suffix(".lock"), start, binding)
        return {"status": "accepted", "dispatch": dispatch_id, "terminal": terminal,
                "incarnation": incarnation, "enterSent": False}

    unobserved = w.get("stage") == "turn_start_unobserved"
    if unobserved and reconcile:
        try:
            session, first = codex_runtime(binding, d, observed, os.environ, native_model=selected.get("native_model"))
        except FileNotFoundError as exc:
            raise UnverifiedStart("Codex native assignment response is pending. Inspect the issued draft or await the response.",
                                  confirmed) from exc
        frame = query("terminal", "read", "--terminal", terminal, "--screen", "--limit", "12").get("terminal")
        metadata = runtime_standard(details, agent, frame, terminal)
        if metadata != {"model": selected.get("native_model", binding["model"]), "effort": binding["effort"]}:
            raise ValueError("Native Codex Standard footer differs from the selected launch")
        refresh()
        if evidence.stamp(first["at"]) < evidence.orca_stamp(d.get("dispatchedAt") or d["createdAt"]):
            raise ValueError("Native Codex response predates its dispatch")
        start = {**binding, **record_launch, "version": startup_version, "method": evidence.METHOD, "verdict": "standard",
                 "role": role, "package": package, "observed_at": datetime.now(timezone.utc).isoformat(),
                 "accepted_by": evidence.CODEX_NATIVE_ACCEPTANCE, "session": session,
                 "first_response_sha256": first["source_sha256"]}
        evidence.verify_start(start, binding)
        persist_start(path, path.with_suffix(".lock"), start, binding)
        return {"status": "accepted", "dispatch": dispatch_id, "terminal": terminal,
                "incarnation": incarnation, "enterSent": False}

    frame = query("terminal", "read", "--terminal", terminal, "--screen", "--limit", "80" if unobserved else "8").get("terminal")
    observed_at = datetime.now(timezone.utc).isoformat()
    fresh = refresh()
    drafted = issued["preamble"].replace(chr(13) + chr(10), chr(10)).rstrip(chr(10)) if unobserved else observed
    already_accepted = accepted_effect(fresh) and fresh["worker"].get("stage") != "turn_start_unobserved"
    if not already_accepted and unobserved and frame and frame.get("draft") != drafted:
        steps = manual_staged_steps(frame, drafted, terminal, d["taskId"], binding["model"], binding["effort"],
                                    command=submit_command(dispatch_id, run, worktree, agent, role=role,
                                                           lecture=lecture))
        raise UnverifiedStart(steps or "Codex staged draft cannot be verified. Do not submit or resend input.", confirmed)
    metadata = runtime_standard(fresh, agent, frame, terminal, draft=None if already_accepted else drafted)
    if metadata != {"model": selected.get("native_model", binding["model"]), "effort": binding["effort"]}:
        raise ValueError("Native Standard footer model or effort differs from the Orca launch")
    if not already_accepted:
        # Reserve only after preflight passes and only when this launcher is about to submit Enter.
        state, record, lock, identity = reserve_submission(
            reservation_root or path.parent.parent / "start-submissions", dispatch_id, incarnation, drafted)
        if state != "new":
            raise ValueError(f"start_unknown: this dispatch already has an Enter reservation in state {state!r} "
                             "(reserved = a launcher stopped just before or during its Enter); do not retry")
        try:
            # The installed CLI only permits --wait-submit with a new --text payload.
            # This composer already contains the exact task; submit Enter without pasting again.
            submission = query("terminal", "send", "--terminal", terminal, "--enter")
            fresh = refresh()
            if not native_submit_accepted({"ok": True, "result": submission}, terminal, incarnation) and not (
                    accepted_effect(fresh) and fresh["worker"].get("stage") != "turn_start_unobserved"):
                raise ValueError(
                    "start_unknown: native input acceptance was not observed after the single Enter; do not retry")
        except Exception:
            settle_submission(record, lock, identity, "ambiguous")
            raise
        # C-B7: a confirmed Enter is recorded as such; "reserved" then only means a launcher stopped at its Enter.
        settle_submission(record, lock, identity, "submitted")
    accepted_by = evidence.ACCEPTANCE[0 if already_accepted or (accepted_effect(fresh)
                                           and fresh["worker"].get("stage") != "turn_start_unobserved") else 1]
    start = {**binding, **record_launch, "version": startup_version, "method": evidence.METHOD, "verdict": "standard",
             "role": role, "package": package, "observed_at": observed_at,
             "accepted_by": accepted_by}
    evidence.verify_start(start, binding)
    persist_start(path, path.with_suffix(".lock"), start, binding)
    return {"status": "accepted", "dispatch": dispatch_id, "terminal": terminal,
            "incarnation": incarnation, "enterSent": not already_accepted}


def managed_worker_rows():
    from four_team_hook import _worker_rows
    return _worker_rows(None)


def continued_claude_standard(info, handle, incarnation, target, query):
    """W03-i: a follow-up on the same Claude tab and process counts when its managed origin has a verified start."""
    d, w, t, resource = (info[key] for key in ("dispatch", "worker", "terminal", "terminalResource"))
    origin = resource.get("originDispatchId")
    if not (isinstance(origin, str) and evidence.DISPATCH.fullmatch(origin) and origin != d["id"]
            and resource.get("ownerDispatchId") == d["id"] == w.get("dispatchId")
            and resource.get("ownershipState") == "owned" and resource.get("terminalHandle") == handle
            and d["assigneeHandle"] == handle == w.get("agentTerminalHandle") == t.get("handle")
            and resource.get("endpointIncarnation") == d["processIncarnation"]
            and t.get("incarnationId") == incarnation and info["observation"].get("exactWorker") is True
            and resource.get("releaseState") == "retained" and resource.get("retainedReason") == "user_requested"):
        raise ValueError("Claude follow-up is not the kept-open owner of its origin terminal")
    first = query("orchestration", "worker-show", "--dispatch", origin, "--full")
    od, ow = first["dispatch"], first["worker"]
    if not (od["id"] == origin and od.get("followUpOf") is None and od["assigneeHandle"] == handle
            and od["processIncarnation"] == d["processIncarnation"] and od["runId"] == d["runId"]
            and ow.get("stage") == "settled" and "id:" + ow.get("worktreeId", "") == target):
        raise ValueError("Claude follow-up origin is not the settled first assignment of this process")
    issued = query("orchestration", "dispatch-show", "--task", od["taskId"], "--preamble")
    from archive_worker import task_spec
    _, _, digests = evidence.brief_binding(task_spec(issued), INSTRUCTION)
    identity = evidence.identity(od, ow, issued["dispatch"]["creator_handle"], "claude", digests)
    evidence.verify_start(evidence.read_json(evidence.start_path(origin).read_bytes(), "Standard start"), identity)
    return "standard", "follow-up of a verified native Claude Standard origin on the same process"


def workspace_inventory(selector, query=orca_query, *, destination=None):
    worktree = query("worktree", "show", "--worktree", selector).get("worktree")
    if (not isinstance(worktree, dict) or worktree.get("hostId") != "local"
            or not isinstance(worktree.get("id"), str) or not worktree["id"]):
        raise ValueError("unverified: requested workspace did not resolve on the local host")
    target = "id:" + worktree["id"]
    if selector.startswith("id:") and selector != target:
        raise ValueError("unverified: resolved workspace differs from the requested ID")
    if destination is not None:
        destination.append(Path(worktree["path"]).resolve(strict=True))

    def candidates():
        listing = query("terminal", "list", "--worktree", target, "--limit", "1000")
        rows = listing.get("terminals")
        scope = listing.get("hostScope")
        if (not isinstance(rows, list) or listing.get("truncated") is not False
                or type(listing.get("totalCount")) is not int or listing["totalCount"] != len(rows)
                or not isinstance(scope, dict) or scope.get("hostIds") != ["local"]):
            raise ValueError("unverified: incomplete workspace inventory")
        result = {}
        for row in rows:
            if not isinstance(row, dict) or not row.get("worktreeId"):
                raise ValueError("unverified: missing terminal workspace identity")
            if row["worktreeId"] != worktree["id"]:
                continue
            handle = row.get("handle")
            if not isinstance(handle, str) or not re.fullmatch(r"term_[\w-]+", handle) or handle in result:
                raise ValueError("unverified: invalid or duplicate terminal handle")
            result[handle] = tuple(row.get(key) for key in (
                "executionHostId", "agentIdentity", "incarnationId", "connected", "orphaned", "status"
            ))
        return result

    inventory = candidates()
    claude_handles = {handle for handle, (_, agent, _, _, _, status) in inventory.items()
                      if agent == "claude" and status != "exited"}
    managed = {}
    for row in managed_worker_rows() if claude_handles else ():
        resource = row.get("resource") or {}
        handle = row.get("agentTerminalHandle")
        if (handle in claude_handles and resource.get("worktreeId") == worktree["id"]
                and resource.get("ownershipState") == "owned"):
            dispatch = row.get("dispatchId")
            if not isinstance(dispatch, str) or not evidence.DISPATCH.fullmatch(dispatch) or handle in managed:
                raise ValueError("unverified: ambiguous managed Claude terminal ownership")
            managed[handle] = dispatch
    blocked = []
    checked = 0
    for handle, (host, agent, incarnation, connected, orphaned, status) in inventory.items():
        if host != "local":
            verdict, reason = "unverified", "workspace participant host is not verified local"
        elif status == "exited":
            verdict, reason = "historical", "terminal exited"
        elif agent == "claude" and handle in managed:
            try:
                dispatch = managed[handle]
                info = query("orchestration", "worker-show", "--dispatch", dispatch, "--full")
                if info["dispatch"].get("followUpOf"):
                    # W03-i: a continued assignment on a kept-open tab whose origin has verified Standard evidence.
                    verdict, reason = continued_claude_standard(info, handle, incarnation, target, query)
                else:
                    d, w, _, _ = verify_worker(info, dispatch, handle, info["dispatch"]["runId"], target, agent)
                    if info["terminal"].get("incarnationId") != incarnation:
                        raise ValueError("Claude managed terminal changed incarnation")
                    issued = query("orchestration", "dispatch-show", "--task", d["taskId"], "--preamble")
                    from archive_worker import task_spec
                    spec = task_spec(issued)
                    _, _, digests = evidence.brief_binding(spec, INSTRUCTION)
                    identity = evidence.identity(d, w, issued["dispatch"]["creator_handle"], agent, digests)
                    path = evidence.start_path(dispatch)
                    start = evidence.verify_start(evidence.read_json(path.read_bytes(), "Standard start"), identity)
                    session, first = claude_runtime(identity, d, spec, os.environ,
                                                    native_model=start.get("launch", {}).get("native_model"))
                    if (session, first["source_sha256"]) != (start["session"], start["first_response_sha256"]):
                        raise ValueError("Claude startup response changed")
                    verdict, reason = "standard", "verified native Claude responses"
            except (KeyError, OSError, TypeError, ValueError):
                verdict, reason = "unverified", "managed Claude dispatch lacks verified native Standard evidence"
        elif agent in ("claude", "cursor", "antigravity", "muse", "zcode", "opencode", "opencode2",
                       "grok", "omp", "pi", "shell"):
            verdict, reason = "excluded", "outside managed native Standard coverage"
        elif agent is None:
            try:
                verdict, reason = observe_plain_shell(handle, query)
            except ValueError as exc:
                verdict, reason = "inspection-error", str(exc)
        elif agent != "codex":
            verdict, reason = "unverified", "unknown participant identity"
        elif connected is not True or orphaned is not False or not incarnation:
            verdict, reason = "unverified", "disconnected or unresolved process incarnation"
        else:
            try:
                verdict, reason = observe_terminal(handle, query)
            except ValueError as exc:
                verdict, reason = "inspection-error", str(exc)
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        print(f"{timestamp} {handle} {verdict}: {reason}", file=sys.stderr)
        if verdict not in ("standard", "historical", "excluded"):
            blocked.append(f"{handle} {verdict}: {reason}")
        checked += verdict == "standard"
    if blocked:
        raise ValueError("workspace preflight blocked: " + "; ".join(blocked))
    if inventory != candidates():
        raise ValueError("unverified: workspace participants changed during preflight")
    print(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {target} "
          f"preflight passed: {checked} live Standard terminal(s)", file=sys.stderr)
    return target


def require_standard(agent, project=None):
    app_dir = Path(os.environ["APPDATA"]) / "orca" if os.environ.get("APPDATA") else None
    if agent == "claude":
        settings = [root / "settings.json" for root in evidence.claude_config_roots(os.environ)]
        if project is not None:
            settings.append(project / ".claude/settings.json")
            local = project / ".claude/settings.local.json"
            if local.is_file():
                cfg = json.loads(local.read_text(encoding="utf-8-sig"))
                if (cfg.get("fastMode", False) is not False
                        or cfg.get("env", {}).get("CLAUDE_CODE_DISABLE_FAST_MODE", "1") != "1"):
                    raise ValueError("Claude project local settings override the Fast mode lock")
        for source in settings:
            cfg = json.loads(source.read_text(encoding="utf-8-sig"))
            if cfg.get("fastMode") is not False or cfg.get("env", {}).get("CLAUDE_CODE_DISABLE_FAST_MODE") != "1":
                raise ValueError("Claude Fast mode lock is missing in a launch profile or project settings")
        return
    if agent != "codex":
        raise ValueError(f"No verified Standard-only launch adapter for {agent}")
    roots = {Path.home() / ".codex", Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")}
    if app_dir:
        roots.update((app_dir / "codex-accounts").glob("*/home"))
    for root in roots:
        check_codex_home(root / "config.toml")


def check_codex_home(cfg_path):
    with cfg_path.open("rb") as stream:
        cfg = tomllib.load(stream)
    check_settings(cfg, cfg_path)
    if cfg.get("service_tier") != "default" or any(
        cfg.get("features", {}).get(k) is not False for k in ("fast_mode", "ultrafast_mode")
    ):
        raise ValueError(f"Codex Standard-only configuration missing in {cfg_path}")
    for key, profile in cfg.get("profiles", {}).items():
        check_settings(profile, key)


def opening_vault(spec):
    """K-B3: the one wiki of this opening, or a plain refusal before any tab is opened."""
    try:
        return assignment_vault(spec, os.environ)
    except (KeyError, OSError, ValueError) as exc:
        raise ValueError("보관할 위키를 정할 수 없어 배정을 열지 않았습니다. 000_Raw가 있는 위키가 없거나 "
                         "옵시디언에 위키가 둘 이상 등록되어 있습니다. 보관할 위키 폴더를 ARTWORKOFFICE_WIKI_ROOT에 "
                         "지정한 뒤 다시 실행해 주세요. 탭은 열리지 않았습니다. (" + str(exc) + ")") from exc


KINDS = ("shared", "independent")
INDEPENDENT_CODE = "independent-check"
FROZEN_SKIP = frozenset((".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache", ".pytest_cache",
                         ".ruff_cache", ".tox"))
SHARED_HEAD = "ArtworkOffice shared context v1. Read these project files first, before the task below:"
INDEPENDENT_HEAD = "ArtworkOffice independent check v1."


def opener_provider():
    return "codex" if os.environ.get("CODEX_THREAD_ID") else "claude"


def opening_opener(args, root):
    """Who runs this launcher: main, a registered role or a sub-worker, and what a sub-worker inherits."""
    import four_team_roles

    creator = getattr(args, "from", None) or os.environ.get("ORCA_TERMINAL_HANDLE")
    if not isinstance(creator, str) or not re.fullmatch(r"term_[\w-]+", creator):
        raise ValueError("A fresh launch needs the exact issuing Orca terminal")
    snapshot = four_team_roles.read_registry(root, creator, run=getattr(args, "run", None))
    rows = managed_worker_rows() if os.environ.get("ORCA_AGENT_LAUNCH_TOKEN") else []
    return four_team_roles.opener_of(root, snapshot, creator, opener_provider(), rows)


def opener_task(opener):
    if opener.get("task") or opener["role"] != "worker":
        return opener.get("task")
    details = orca_query("orchestration", "worker-show", "--dispatch", opener["dispatch"], "--full")
    return (details.get("dispatch") or {}).get("taskId")


def sub_worker_rules(args, root, opener, folder):
    """A role or sub-worker opens workers of its own package, lecture and task (R152); main-only options stay."""
    if args.evidence_role or getattr(args, "keep_open", False) or getattr(args, "from", None) or any(
            (args.exclude_agent, args.exclude_code, args.exclude_reason)):
        raise ValueError("역할이나 하위 일꾼이 여는 하위 일꾼에는 --evidence-role · --keep-open · --from · --exclude-* 를 "
                         "쓸 수 없습니다. 이 옵션 없이 다시 실행해 주세요. 탭은 열리지 않았습니다.")
    lecture = folder.relative_to(root).as_posix()
    if args.evidence_package != opener.get("package") or lecture != opener.get("lecture"):
        raise ValueError(f"하위 일꾼은 연 쪽의 묶음({opener.get('package')})과 작업 폴더({opener.get('lecture')})로만 "
                         "엽니다. --evidence-package 와 --lecture 를 맞춘 뒤 다시 실행해 주세요. 탭은 열리지 않았습니다.")
    task = opener_task(opener)
    if not task:
        raise ValueError("연 쪽의 작업 번호를 확인하지 못해 하위 일꾼을 열지 않았습니다. 메인에 알려 주세요.")
    if args.parent is None:
        args.parent = task
    elif args.parent != task:
        raise ValueError(f"하위 일꾼의 --parent 는 연 쪽의 작업({task})이어야 합니다. 고친 뒤 다시 실행해 주세요. "
                         "탭은 열리지 않았습니다.")


def sub_worker_plan(ledger, work, opener, inherited):
    """The package's worker plan, or the plan of the opener's role in the same table when there is none."""
    from workpacks import inherited as ledger_value, validate_launch_plans

    plans = ledger_value(ledger, work, "launch_plans")
    if plans is None:
        return None
    plans = validate_launch_plans(plans)
    root = opener["role"] if opener["role"] in evidence.ROLES else (inherited or {}).get("root")
    for name in ("worker", root):
        if name in plans:
            return plans[name]
    return None


def workspace_file(root, value, what):
    """One repository-relative path inside the workspace, or a plain refusal."""
    if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
        raise ValueError(f"{what}는 작업공간 기준 상대 경로로 지정해 주세요: {value!r}. 탭은 열리지 않았습니다.")
    path = (root / value.replace(chr(92), "/")).resolve()
    if path != root and root not in path.parents:
        raise ValueError(f"{what}가 작업공간 밖에 있습니다: {value}. 작업공간 안의 경로로 지정해 주세요. 탭은 열리지 않았습니다.")
    return path


def other_reports(root):
    """Report paths of every independent opening on record: no checker receives another checker's report."""
    folder = usage.journal(root)
    names = set()
    for path in sorted(folder.glob("*.opening.json")) if folder.is_dir() else ():
        record = usage.read(path)
        if record.get("kind") == "independent" and isinstance(record.get("report"), str):
            names.add(record["report"])
    return names


def freeze_targets(root, targets, report, key):
    """Copy the targets into the private state folder with one SHA-256 per file and one digest over the list."""
    from four_team_state import state_path

    skip = other_reports(root) | {report}
    folder = state_path(root).with_suffix(".frozen") / key
    if folder.exists():
        raise ValueError("This frozen copy already exists")
    files = {}
    for value in targets:
        source = workspace_file(root, value, "검수 대상(--target)")
        if not source.exists():
            raise ValueError(f"검수 대상이 없습니다: {value}. 경로를 확인한 뒤 다시 실행해 주세요. 탭은 열리지 않았습니다.")
        walk = [source] if source.is_file() else sorted(source.rglob("*"))
        for path in walk:
            rel = path.relative_to(root)
            if (not path.is_file() or path.is_symlink() or FROZEN_SKIP.intersection(rel.parts)
                    or rel.as_posix() in skip or root not in path.resolve().parents):
                continue
            files[rel.as_posix()] = path
    if not files:
        raise ValueError("검수 대상에 얼릴 파일이 없습니다. --target 을 확인해 주세요. 탭은 열리지 않았습니다.")
    listing = []
    for name in sorted(files):
        data = files[name].read_bytes()
        target = folder / "files" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        listing.append({"path": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    frozen = {"folder": str(folder / "files"), "files": listing, "sha256": usage.digest(listing)}
    atomic(folder / "manifest.json", usage.encoded(frozen))
    return frozen


def insert_block(brief, block):
    """Put a block right after the brief's header line so the header keeps its meaning."""
    body = brief[len(INSTRUCTION):]
    header, _, rest = body.partition(chr(10))
    return INSTRUCTION + header + chr(10) + block + (chr(10) + rest if rest else "")


def shared_block(root, folder, package):
    """The situation document of the job and the summary file of the package, when the ledger has them."""
    from four_team_state import SITUATION_DIR
    from workpacks import load, pack_map

    pack = pack_map(load(folder)).get(package) or {}
    names = [f"{package}_상황묘사.md", f"{package[1:]}_상황묘사.md"]
    found = [folder / SITUATION_DIR / name for name in names if (folder / SITUATION_DIR / name).is_file()][:1]
    summary = pack.get("summary")
    if isinstance(summary, str) and summary.strip() and not Path(summary).is_absolute():
        candidate = (folder / summary).resolve()
        if root in candidate.parents and candidate.is_file():
            found.append(candidate)
    if not found:
        return None
    return chr(10).join([SHARED_HEAD, *("- " + path.relative_to(root).as_posix() for path in found)])


def independent_block(frozen, report):
    return chr(10).join([
        INDEPENDENT_HEAD,
        f"Frozen copy of the work to judge: {frozen['folder']} ({len(frozen['files'])} files; SHA-256 of the file "
        f"list: {frozen['sha256']}).",
        f"Report file (workspace-relative): {report}. Write this one file and nothing else.",
        "Rules: judge the frozen copy, not the live files. No report of another checker is given to you, on purpose. "
        "You received no conversation of the builders, on purpose."])


def opening_kind(args, root):
    """Settle the kind, the frozen copy and the report of this opening before anything is read or opened."""
    inherited = getattr(args, "inherited", None) or {}
    kind = args.kind or ("independent" if inherited.get("kind") == "independent" else "shared")
    targets, report, built_by = getattr(args, "target", None), getattr(args, "report", None), args.built_by
    if (kind == "independent" or inherited.get("kind") == "independent") and (args.task or not args.spec_file):
        raise ValueError("독립 검수는 새 지시문 파일(--spec-file)로만 엽니다. 탭은 열리지 않았습니다.")
    if inherited.get("kind") == "independent":
        if kind != "independent" or targets or report:
            raise ValueError("독립 검수 일꾼이 여는 하위 일꾼은 같은 얼린 사본과 같은 보고서를 물려받습니다. --kind shared · "
                             "--target · --report 없이 다시 실행해 주세요. 탭은 열리지 않았습니다.")
        return {"kind": kind, "report": inherited["report"], "frozen": inherited["frozen"], "built_by": built_by}
    if kind == "shared":
        if targets or report or built_by:
            raise ValueError("--target · --report · --built-by 는 --kind independent 와 함께만 씁니다. "
                             "탭은 열리지 않았습니다.")
        return {"kind": kind}
    if not targets or not report:
        raise ValueError("독립 검수(--kind independent)에는 --target(검수 대상)과 --report(보고서 파일 하나)가 필요합니다. "
                         "탭은 열리지 않았습니다.")
    path = workspace_file(root, report, "보고서(--report)")
    if path.is_dir():
        raise ValueError(f"보고서는 파일 하나여야 합니다: {report}. 탭은 열리지 않았습니다.")
    return {"kind": kind, "report": path.relative_to(root).as_posix(), "targets": targets, "built_by": built_by}


def opening_fields(args, root, attempt, dispatch, vault, kind, agent, same_vendor, task):
    """The opening record (addendum section 4): written before the tab may use a tool, copied into the archive."""
    opener = args.opener or {"role": "main", "terminal": getattr(args, "from", None)
                             or os.environ.get("ORCA_TERMINAL_HANDLE"), "dispatch": None}
    record = {"attempt": attempt, "dispatch": dispatch, "vault": str(vault), "worktree_path": str(root),
              "worktree": args.worktree[3:], "run": args.run, "agent": agent, "task": task,
              "opener": {key: opener.get(key) for key in ("terminal", "dispatch", "role")},
              "kind": kind["kind"], "package": args.evidence_package, "lecture": args.lecture.as_posix()}
    if kind["kind"] == "independent":
        record.update(report=kind["report"], frozen=kind["frozen"], built_by=kind.get("built_by"),
                      same_vendor=bool(kind.get("built_by")) and agent == kind.get("built_by"),
                      other_unavailable=same_vendor)
    return record


OPENING_PENDING = ("열기 기록을 작성하지 못해 시작 확인을 보류했습니다. "
                   "저장할 수 있는 상태인지 확인한 뒤 같은 배정으로 reconcile을 실행해 주세요.")


def pending_opening_decision(project, dispatch, terminal, *, attempt=None):
    """Find the preflight decision for an exact Orca receipt when startup proof was never written."""
    if attempt is None:
        attempts = []
        for path in usage.journal(project).glob("*.identity.json"):
            name = path.name.partition(".")[0]
            if not usage.ATTEMPT.fullmatch(name):
                continue
            row = usage.read(path)
            if (row == {"attempt": name, "dispatch": dispatch, "terminal": terminal}
                    and usage.record_path(project, name, "opening-draft").is_file()):
                attempts.append(name)
        if not attempts:
            return None
        if len(attempts) != 1:
            raise ValueError("같은 배정으로 작성된 열기 기록이 여러 개입니다. 메인 세션에서 사용량 일지를 확인해 주세요.")
        attempt = attempts[0]
    elif not usage.record_path(project, attempt, "opening-draft").is_file():
        return None  # An older pending role may have a decision without a recoverable draft.
    account_path = usage.record_path(project, attempt, "account")
    if account_path.is_file() and usage.read(account_path).get("account") == "changed":
        raise ValueError("열기 전후의 계정이 달라 이 배정의 시작을 확인할 수 없습니다.")
    return usage.read(usage.record_path(project, attempt, "decision"))


def restore_opening_record(project, attempt, dispatch, task):
    """Publish the saved opening record before accepting a recovered start, including on a repeated reconcile."""
    draft_path = usage.record_path(project, attempt, "opening-draft")
    try:
        draft = usage.read(draft_path)
    except FileNotFoundError:
        return  # Earlier launchers did not leave a recoverable draft.
    path = usage.record_path(project, dispatch, "opening")
    record = {**draft, "dispatch": dispatch, "task": task}
    try:
        usage.publish(path, record)
    except FileExistsError:
        existing = usage.read(path)
        if existing not in (record, {**record, "task": None}):
            raise ValueError("배정의 열기 기록이 처음 준비한 내용과 다릅니다. 메인 세션에서 확인해 주세요.")
    except (OSError, ValueError) as exc:
        raise ValueError(OPENING_PENDING) from exc


def start_new(args, root, plan, *, approved_brief=None):
    from four_team_roles import coordinator

    overrides = (args.agent, args.model, args.effort)
    if args.spec_file:
        opening_role(managed_spec(args.spec_file.read_bytes().decode("utf-8-sig")), args.evidence_role,
                     args.evidence_package)
    creator = getattr(args, "from", None) or os.environ.get("ORCA_TERMINAL_HANDLE")
    if not isinstance(creator, str) or not re.fullmatch(r"term_[\w-]+", creator):
        raise ValueError("A fresh launch needs the exact issuing Orca terminal")
    for name in ("kind", "target", "report", "built_by", "opener", "inherited"):
        if not hasattr(args, name):
            setattr(args, name, None)
    kind = opening_kind(args, root)
    if args.built_by and any((args.exclude_agent, args.exclude_code, args.exclude_reason)):
        raise ValueError("--built-by 와 --exclude-* 는 함께 쓸 수 없습니다. 하나만 지정해 주세요. 탭은 열리지 않았습니다.")
    if args.built_by and args.agent:
        raise ValueError("--built-by 를 쓰면 프로그램은 실행 도구가 고릅니다. --agent 없이 다시 실행해 주세요. "
                         "탭은 열리지 않았습니다.")
    if args.exclude_code == INDEPENDENT_CODE and kind["kind"] != "independent":
        raise ValueError("제외 코드 independent-check 는 --kind independent 와 함께만 씁니다. 탭은 열리지 않았습니다.")
    excluded = (usage.new_exclusion(args.exclude_agent, args.exclude_code, args.exclude_reason)
                if any((args.exclude_agent, args.exclude_code, args.exclude_reason)) else None)
    if excluded and excluded["code"] != INDEPENDENT_CODE:
        handle, worktree = coordinator(root, args.run, orca_query)
        if handle != creator or "id:" + worktree != args.worktree:
            raise ValueError("Only the main session can exclude one provider for this opening")
    if args.built_by:
        # The other program judges what one program built; any opener may ask for that, only for a check.
        excluded = usage.new_exclusion(args.built_by, INDEPENDENT_CODE)
    same_vendor = False
    if args.retry_of and (not args.task or not evidence.DISPATCH.fullmatch(args.retry_of)):
        raise ValueError("A retry needs an existing task and exact previous dispatch")
    original_file = args.spec_file
    issued_spec = existing_task_spec(args.run, args.task) if args.task else None
    source_bytes = original_file.read_bytes() if original_file else None
    brief = managed_spec(source_bytes.decode("utf-8-sig")) if original_file else evidence.brief_binding(
        issued_spec, INSTRUCTION)[0]
    if approved_brief is not None and brief.rstrip() != approved_brief:
        raise ValueError("Execution must receive the exact approved dispatch-brief")
    opening_role(brief, args.evidence_role, args.evidence_package)
    attempt = args.attempt_id or usage.new_attempt()
    decision_path = usage.record_path(root, attempt, "decision")
    outcome_path = usage.record_path(root, attempt, "outcome")
    if decision_path.exists() or outcome_path.exists():
        raise ValueError("This opening attempt has already been used")
    block = None
    if kind["kind"] == "independent":
        if "targets" in kind:
            kind["frozen"] = freeze_targets(root, kind.pop("targets"), kind["report"], attempt)
        block = independent_block(kind["frozen"], kind["report"])
    elif original_file and args.evidence_role is None:
        block = shared_block(root, root / args.lecture, args.evidence_package)
    if block:
        # The issued text is the composed brief: the block, then the opener's own text.
        brief = insert_block(brief, block)
        source_bytes = brief.encode("utf-8")
        if not getattr(args, "brief_base", None):
            args.brief_base = original_file.resolve().parent
        original_file = (Path.home() / ".cache/artworkoffice/worker-briefs"
                         / (hashlib.sha256(source_bytes).hexdigest() + ".composed.txt"))
        atomic(original_file, source_bytes)
    readings = usage.Readings(usage.policy(), plan)
    if readings.source == usage.FIXTURE and ISOLATED_ARCHIVE_LINE not in brief.splitlines():
        raise ValueError("Synthetic usage requires a brief that explicitly binds the isolated archive")
    readings.first()
    scope = dict(run=args.run, workspace_sha256=evidence.sha(args.worktree[3:].encode("utf-8")),
                 creator=creator, role=args.evidence_role, package=args.evidence_package,
                 lecture=args.lecture.as_posix(), task=args.task, retry_of=args.retry_of,
                 brief_sha256=evidence.sha(source_bytes if original_file else brief.encode("utf-8")),
                 issued_sha256=None)
    requested = None
    account = {}

    def report(status, code, *, identity=None, error=None, **fields):
        summary = dict(attempt=attempt, decision_sha256=usage.digest(decision), status=status,
                       launch=requested, **(identity or {}), **account, **fields)
        usage.publish(outcome_path, summary)
        print(json.dumps({"ok": code == 0, **summary, "selection": decision["selected"],
                          **({"error": error} if error else {})}, ensure_ascii=False))
        return code

    while True:
        decision = readings.decision(attempt, scope, excluded, usage.now_ms())
        agent = decision["selected"]["agent"]
        error = None
        if agent is not None:
            try:
                if overrides[0] is not None and overrides[0] != agent:
                    raise ValueError("Explicit provider differs from the usage selection")
                requested = evidence.select_launch(agent, overrides[1], overrides[2], plan=plan)
                require_standard(agent, root if agent == "claude" else None)
                args.agent, args.model, args.effort = (requested[key] for key in ("agent", "model", "effort"))
                args.spec_file = original_file
                expected_spec = (prepare_task(args, usage_required=True, approved_bytes=source_bytes)
                                 if original_file else issued_spec)
                # K-B3: the wiki this worker archives into is settled before Orca is asked to open anything.
                settled_vault = opening_vault(expected_spec)
                _, _, digests = evidence.brief_binding(expected_spec, INSTRUCTION)
                scope.update(brief_sha256=digests["brief_sha256"], issued_sha256=digests["issued_sha256"])
            except (KeyError, OSError, TypeError, ValueError) as exc:
                error = str(exc)
        checked = usage.now_ms()
        if error is None and agent is not None and not usage.fresh_for_start(decision, checked):
            if readings.refresh():
                continue
            error = "Usage reading expired before worker-start; start a new attempt"
        if error is None and agent is not None:
            updated = readings.decision(attempt, scope, excluded, checked)
            if updated["selected"]["agent"] != agent:
                if readings.refresh():
                    continue
                error = "Usage decision changed during preflight; start a new attempt"
            else:
                decision = updated
        if (error or agent is None) and excluded and excluded["code"] == INDEPENDENT_CODE and not same_vendor:
            # The other program cannot be used: open the same one and record that fact.
            excluded, same_vendor = None, True
            continue
        usage.publish(decision_path, decision)
        if error or agent is None:
            return report("not_issued", 1, error=error or "No verified candidate has remaining usage")
        break

    cmd = ["orca", "orchestration", "worker-start"]
    launcher_options = {"evidence_role", "evidence_package", "lecture", "reconcile", "brief_base",
                        "attempt_id", "exclude_agent", "exclude_code", "exclude_reason",
                        "kind", "target", "report", "built_by", "opener", "inherited"}
    for key, value in vars(args).items():
        if value and key not in launcher_options:
            cmd.append("--" + key.replace("_", "-"))
            if value is not True:
                cmd.append(str(value))
    opening = opening_fields(args, root, attempt, None, settled_vault, kind, agent, same_vendor, None)
    try:
        usage.publish(usage.record_path(root, attempt, "opening-draft"), opening)
    except (OSError, ValueError):
        return report("not_issued", 1, error="열기 기록을 준비하지 못했습니다. 탭은 열리지 않았습니다.")
    if not usage.fresh_for_start(decision, usage.now_ms()):
        return report("not_issued", 1, error="Usage reading expired before worker-start; start a new attempt")
    try:
        code, receipt = run_json(cmd + ["--full"], brief=expected_spec)
    except (OSError, ValueError) as exc:
        return report("start_unknown", 3, error=str(exc))
    result = receipt["result"]
    dispatch_id, terminal = start_identity(result)
    identity = {"dispatch": dispatch_id, "terminal": terminal}
    opening_pending = False
    if dispatch_id:
        # Written before the long recovery step so that a crash or timeout still leaves the dispatch on record.
        try:
            usage.publish(usage.record_path(root, attempt, "identity"),
                          {"attempt": attempt, "dispatch": dispatch_id, "terminal": terminal})
        except (OSError, ValueError) as exc:
            print(f"Launcher identity record was not written: {exc}", file=sys.stderr)
        try:
            # The archive tool takes its roots from this record, not from the finishing command's environment.
            restore_opening_record(root, attempt, dispatch_id, unique_id(result, ("taskId", "task_id"), r"task_[\w-]+"))
        except (OSError, ValueError):
            opening_pending = True
        # K-6 (E10): the account whose usage was read must be the account the session opened with. Only the
        # sameness is kept (no identifier, no digest of one); a changed account makes the opening unaccepted.
        account["account"] = readings.recheck(agent)
        try:
            usage.publish(usage.record_path(root, attempt, "account"),
                          {"attempt": attempt, "dispatch": dispatch_id, "account": account["account"]})
        except (OSError, ValueError) as exc:
            print(f"Launcher account record was not written: {exc}", file=sys.stderr)
        if account["account"] == "changed":
            print("The active account changed after the usage reading. Stop the new tab once with: "
                  + stop_command(dispatch_id), file=sys.stderr)
            return report("start_unknown", 1, identity=identity, stop_command=stop_command(dispatch_id),
                          error="The active account changed after the usage reading; this opening is not accepted")
    primary_words = {str(result.get(key)).lower() for key in ("status", "outcome", "startOutcome")
                     if isinstance(result.get(key), str)}
    if primary_words.intersection({"failed", "error", "cancelled", "canceled", "interrupted"}):
        return report("error", 1, identity=identity)
    if opening_pending:
        return report("start_unknown", 1, identity=identity, error=OPENING_PENDING)
    if code != 0 and not dispatch_id:
        return report("start_unknown", 3, identity=identity)
    try:
        recovered = recover_staged_start(result, expected_spec, args.run, args.worktree, args.agent,
                                         role=args.evidence_role, package=args.evidence_package, selection=requested,
                                         usage_project=root, decision=decision, lecture=args.lecture.as_posix())
    except UnverifiedStart as exc:
        return report("start_unknown", 1, identity={"dispatch": exc.dispatch, "terminal": exc.terminal}, error=str(exc))
    except (KeyError, OSError, ValueError) as exc:
        if isinstance(exc, UnacceptableStart) or str(exc) == "Issued usage proof differs from this approved launch":
            # This live tab can never be accepted: say once how to stop it, as the Enter recovery is printed.
            print("This assignment can never be accepted. Stop its live tab once with: "
                  + stop_command(dispatch_id), file=sys.stderr)
            return report("start_unknown", 1, identity=identity, error=str(exc),
                          stop_command=stop_command(dispatch_id))
        return report("start_unknown", 1, identity=identity, error=str(exc))
    return report("accepted", 0, **{key: value for key, value in recovered.items() if key != "status"})


def submit_worker_draft(args, root):
    """The launcher's own once-only Enter for a separately started (non-role) Codex worker."""
    import four_team_roles

    dispatch = args.submit_staged
    if (args.agent != "codex" or not evidence.DISPATCH.fullmatch(dispatch) or not args.worktree.startswith("id:")
            or any((args.evidence_role, args.attempt_id, args.exclude_agent, args.exclude_code, args.exclude_reason))):
        raise ValueError("초안을 한 번 보내려면 Codex 배정 · 실행 · 작업공간만 정확히 지정해 주세요.")
    registry = four_team_roles.read_registry(root, run=args.run)
    if registry and any(item.get("dispatch") == dispatch for item in registry["pending"].values()):
        raise ValueError("역할 탭의 초안은 four_team_roles.py submit --role <역할> --lecture <작업 폴더>로 보내 주세요.")
    proof = usage.issued_proof(root, dispatch)
    selection = evidence.select_launch("codex", plan=proof["decision"]["plan"]) if proof else None
    info = orca_query("orchestration", "worker-show", "--dispatch", dispatch, "--full")
    result = submit_staged(dispatch, info["dispatch"]["assigneeHandle"], args.run, args.worktree, "codex",
                           orca_query, selection=selection)
    print(json.dumps({"ok": True, **result,
                      "next": "--reconcile " + dispatch + " --agent codex --run " + args.run
                              + " --worktree " + args.worktree}, ensure_ascii=False))
    return 0


def launch_approval(root, lecture, package):
    from workpacks import load, pack_map

    if lecture.is_absolute() or not package:
        raise ValueError("Launch approval requires a work folder inside this project and a package ID")
    folder = (root / lecture).resolve(strict=True)
    if root not in folder.parents or root != Path.cwd().resolve():
        raise ValueError("Read launch approval from the target project root")
    ledger = load(folder)
    return folder, ledger, pack_map(ledger)[package]


def reconcile_approved_plan(root, ledger, work, dispatch, decision):
    """A sub-worker reconciles with the same plan lookup as at its opening."""
    from four_team_roles import opening_chain, read_registry
    from workpacks import package_launch_plan

    role = decision["scope"]["role"]
    if role is not None:
        return package_launch_plan(ledger, work, role)
    plan = sub_worker_plan(ledger, work, {"role": "main"}, None)
    if plan is not None:
        return plan
    try:
        record = usage.read(usage.record_path(root, dispatch, "opening"))
    except FileNotFoundError:
        try:
            record = usage.read(usage.record_path(root, decision["attempt"], "opening-draft"))
        except FileNotFoundError:
            return None
    opener = record["opener"]
    inherited = None
    if opener["role"] == "worker" and opener.get("dispatch"):
        chain = opening_chain(root, read_registry(root, run=record.get("run")), opener["dispatch"])
        if chain is not None:
            inherited = {"root": chain[0]}
    return sub_worker_plan(ledger, work, opener, inherited)


def reconcile_opening(args, root):
    from archive_worker import task_spec
    from workpacks import select_package_launch

    if (not args.agent or not evidence.DISPATCH.fullmatch(args.reconcile) or not args.worktree.startswith("id:")
            or any((args.attempt_id, args.exclude_agent, args.exclude_code, args.exclude_reason))):
        raise ValueError("Reconciliation requires an exact local workspace, dispatch and provider")
    info = orca_query("orchestration", "worker-show", "--dispatch", args.reconcile, "--full")
    d = info["dispatch"]
    spec = task_spec(orca_query("orchestration", "dispatch-show", "--task", d["taskId"], "--preamble"))
    proof = usage.issued_proof(root, args.reconcile)
    decision = (proof["decision"] if proof is not None else
                pending_opening_decision(root, args.reconcile, d["assigneeHandle"]))
    if decision is None and usage.requires_proof(spec):
        raise ValueError("Required usage launch decision is missing")
    role, package = args.evidence_role, args.evidence_package
    if decision is not None:
        scope = decision["scope"]
        lecture = Path(scope["lecture"])
        if (decision["selected"]["agent"] != args.agent or role not in (None, scope["role"])
                or package not in (None, scope["package"])
                or args.lecture is not None and (root / args.lecture).resolve() != (root / lecture).resolve()):
            raise ValueError("Reconciliation arguments differ from the issued usage decision")
        role, package = scope["role"], scope["package"]
        _, ledger, work = launch_approval(root, lecture, package)
        if reconcile_approved_plan(root, ledger, work, args.reconcile, decision) != decision["plan"]:
            raise ValueError("Current approval differs from the issued usage decision")
        selected = evidence.select_launch(args.agent, args.model, args.effort, plan=decision["plan"])
    elif args.lecture:
        _, ledger, work = launch_approval(root, args.lecture, package)
        selected = select_package_launch(ledger, work, role or "worker", args.agent, args.model, args.effort)
    else:
        selected = evidence.select_launch(args.agent, args.model, args.effort)
    project_settings = root if args.agent == "claude" and (decision is not None or args.lecture) else None
    require_standard(args.agent, project_settings)
    recovered = recover_staged_start({"dispatchId": args.reconcile, "terminalHandle": d["assigneeHandle"]},
                                     spec, args.run, args.worktree, args.agent, role=role, package=package,
                                     selection=selected, reconcile=True, usage_project=root,
                                     decision=decision if proof is None else None,
                                     lecture=lecture.as_posix() if decision is not None else (
                                         args.lecture.as_posix() if args.lecture else None))
    print(json.dumps({"ok": True, **recovered}))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--agent", choices=usage.AGENTS)
    p.add_argument("--run", required=True)
    p.add_argument("--worktree", required=True)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--spec-file", type=Path)
    source.add_argument("--task")
    source.add_argument("--reconcile", metavar="DISPATCH")
    source.add_argument("--submit-staged", metavar="DISPATCH")
    for key in ("model", "effort", "task-title", "retry-of", "parent", "from"):
        p.add_argument("--" + key)
    p.add_argument("--keep-open", action="store_true")
    p.add_argument("--evidence-role", choices=evidence.ROLES)
    p.add_argument("--evidence-package")
    p.add_argument("--brief-base", type=Path)
    p.add_argument("--lecture", type=Path, help="Project-relative work folder containing the launch plan")
    p.add_argument("--attempt-id", type=lambda value: value if usage.ATTEMPT.fullmatch(value) else
                   p.error("Invalid opening attempt ID"))
    p.add_argument("--exclude-agent", choices=usage.AGENTS)
    p.add_argument("--exclude-code")
    p.add_argument("--exclude-reason")
    # R152: shared openings (default) or independent checks of a frozen copy (addendum sections 3 and 4).
    p.add_argument("--kind", choices=KINDS)
    p.add_argument("--target", action="append")
    p.add_argument("--report")
    p.add_argument("--built-by", choices=usage.AGENTS)
    args = p.parse_args()
    role, package = args.evidence_role, args.evidence_package
    if (bool(role) and not package or bool(package) and not (role or args.lecture)
            or package is not None and not re.fullmatch(r"W[0-9]+(?:-[a-zA-Z0-9-]+)?", package)):
        raise ValueError("Supply a valid role and package together")
    from four_team_state import project_root
    from workpacks import package_launch_plan

    root = project_root(Path.cwd())
    if args.reconcile:
        return reconcile_opening(args, root)
    if args.submit_staged:
        return submit_worker_draft(args, root)
    if not args.lecture:
        raise ValueError("Fresh openings require a work package with both provider options")
    folder, ledger, work = launch_approval(root, args.lecture, package)
    opener, inherited = opening_opener(args, root)
    if opener["role"] != "main" and opener.get("package"):
        sub_worker_rules(args, root, opener, folder)
    elif role in (None, "execution"):
        from workpacks import opening_way_problems
        problems = opening_way_problems(work, role or "worker")
        if problems:
            raise ValueError(" ".join(problems))
    plan = (package_launch_plan(ledger, work, role or "worker") if opener["role"] == "main" or not opener.get("package")
            else sub_worker_plan(ledger, work, opener, inherited))
    if plan is None:
        raise ValueError("Fresh openings require approved Claude and Codex options")
    approved_brief = None
    if role == "execution":
        from workpacks import approved_assignment
        approved_brief = approved_assignment(folder, ledger, work)[0]
    if args.spec_file:
        opening_role(managed_spec(args.spec_file.read_bytes().decode("utf-8-sig")), role, package)
    destination = []
    args.worktree = workspace_inventory(args.worktree, destination=destination)
    if args.brief_base and (not args.spec_file or destination != [args.brief_base.resolve(strict=True)]):
        raise ValueError("Managed brief base must be the exact workspace root")
    if destination != [root]:
        raise ValueError("Launch approval belongs to a different workspace")
    args.lecture = folder.relative_to(root)
    args.opener, args.inherited = opener, inherited
    return start_new(args, root, plan, approved_brief=approved_brief)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OrcaStartRefusal as exc:
        print(json.dumps(dict(ok=False, status="start_unknown", error=exc.details), ensure_ascii=False))
        sys.exit(f"Standard-only launch blocked: {exc}")
    except UnverifiedStart as exc:
        print(json.dumps(dict(ok=False, status="start_unknown", dispatch=exc.dispatch, terminal=exc.terminal)))
        sys.exit(f"Standard-only launch blocked: {exc}")
    except (OSError, ValueError) as exc:
        sys.exit(f"Standard-only launch blocked: {exc}")
