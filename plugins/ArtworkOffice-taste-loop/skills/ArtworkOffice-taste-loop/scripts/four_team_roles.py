"""Manage three retained Standard role terminals in one local Orca workspace."""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

sys.dont_write_bytecode = True
import archive_worker as archive
import standard_evidence as standard
import four_team_state as state
import launch_usage as usage
from four_team_persona import ROLE_NAMES, persona_context
from standard_tier import orca_query
from start_standard_worker import OPENING_PENDING, managed_spec, submit_staged


ROLES = ("situation", "meta", "execution")
ENGINE = Path(__file__).resolve().parent
NEXT_ASSIGNMENT = ("완료한 역할 탭은 열어 둡니다. 같은 탭에 다음 배정을 맡기려면 메인에서 four_team_roles.py next를 "
                   "실행해 주세요. 닫힌 탭이나 다른 실행 계획에는 recover를 씁니다.")
REGISTRY_COMMAND = f'python -X utf8 "{(ENGINE / "four_team_roles.py").as_posix()}"'
QUERY_ERRORS = (AttributeError, KeyError, OSError, RuntimeError, subprocess.SubprocessError, TypeError, ValueError)
LOST_REASON = "native-terminal-exited-unarchived"
END_WAIT = 30
LAUNCH_TIMEOUT = 180
# Orca commands that end, stop, reassign or reset a supervised terminal or dispatch (orca 2026-11-29 help).
ENDING_COMMANDS = ("close", "worker-release", "worker-stop", "worker-abandon", "dispatch", "task-update",
                   "reset", "worktree-rm")


def query_reason(error):
    return f"Required Orca or registry field is missing: {error.args[0]}" if isinstance(error, KeyError) else str(error)


def identifier(value, prefix):
    return isinstance(value, str) and re.fullmatch(prefix + r"_[a-zA-Z0-9_-]+", value) is not None


def relative(value, *, directory=False):
    return (isinstance(value, str) and bool(value) and value == value.strip()
            and not any(char in value for char in (chr(0), chr(92), ":"))
            and all(part not in ("", ".", "..") for part in
                    (value.removesuffix("/") if directory else value).split("/")))


def _registry_base(project):
    return state.state_path(project).with_suffix(".roles.json")


def registry_path(project, handle=None):
    """The role registry of one four-team set: the set of the main tab `handle` (default: this session's terminal).

    1.12.0 (2026-11-30, 「내가 4팀체제를 다른 프로젝트와 동시에 여러개를 부를 수도 있는데?」): several sets can run in
    one folder at once, each with its own main tab, run and work folder, so each has its own registry file. A set
    registered before 1.12.0 keeps its old file name; a session without a terminal uses that name too."""
    base = _registry_base(project)
    handle = os.environ.get("ORCA_TERMINAL_HANDLE") if handle is None else handle
    if not handle:
        return base
    for path, snapshot in registries(project):
        if snapshot.get("coordinator") == handle:
            return path
    digest = hashlib.sha256(handle.encode("utf-8")).hexdigest()[:16]
    return base.with_name(f"{base.stem}.{digest}.json")


def registries(project):
    """Every role registry of the folder as (path, snapshot); a damaged one raises ValueError."""
    base = _registry_base(project)
    found = []
    try:
        names = sorted(base.parent.iterdir())
    except FileNotFoundError:
        return found
    for path in names:
        if path.name != base.name and not re.fullmatch(re.escape(base.stem) + r"\.[0-9a-f]{16}\.json", path.name):
            continue
        try:
            snapshot = json.loads(path.read_bytes())
        except FileNotFoundError:
            continue
        validate_registry(snapshot)
        found.append((path, snapshot))
    return found


def _holds(snapshot, handle):
    return bool(handle) and (snapshot.get("coordinator") == handle
                             or any(entry.get("terminal") == handle for entry in snapshot["roles"].values())
                             or any(isinstance(item, dict) and item.get("terminal") == handle
                                    for item in snapshot["pending"].values()))


def find_registry(project, handle=None, *, run=None, lecture=None):
    """(path, snapshot) of the set this session belongs to, or (None, None).

    The set whose main, role or pending tab is this terminal; else the set of the given run or work folder; else,
    for a launched worker or a session without a terminal, the only set of the folder."""
    handle = os.environ.get("ORCA_TERMINAL_HANDLE") if handle is None else handle
    found = registries(project)
    for path, snapshot in found:
        if _holds(snapshot, handle):
            return path, snapshot
    for path, snapshot in found:
        if (run and snapshot.get("run") == run) or (lecture and snapshot.get("lecture") == lecture):
            return path, snapshot
    if len(found) == 1 and (not handle or os.environ.get("ORCA_AGENT_LAUNCH_TOKEN")):
        return found[0]
    return None, None


def validate_registry(snapshot):
    if (not isinstance(snapshot, dict) or type(snapshot.get("version")) is not int or snapshot["version"] != 1
            or not relative(snapshot.get("lecture")) or not identifier(snapshot.get("run"), "run")
            or not identifier(snapshot.get("coordinator"), "term") or not snapshot.get("worktree")
            or not isinstance(snapshot["worktree"], str) or not isinstance(snapshot.get("roles"), dict)
            or not isinstance(snapshot.get("pending"), dict)
            or (snapshot["roles"].keys() | snapshot["pending"].keys()) - set(ROLES)):
        raise ValueError("Invalid four-team role registry")
    terminals, processes, dispatches = {snapshot["coordinator"]}, set(), set()
    for entry in snapshot["roles"].values():
        if not isinstance(entry, dict):
            raise ValueError("Invalid role binding")
        validate_launch_entry(entry)
        paths, chain = entry.get("output_paths"), entry.get("dispatches")
        terminal, process = entry.get("terminal"), entry.get("process")
        if (not identifier(terminal, "term") or not identifier(entry.get("task"), "task")
                or not package_id(entry.get("package"))
                or not isinstance(paths, list) or not paths or not all(relative(p, directory=True) for p in paths)
                or not isinstance(chain, list) or not chain or not all(identifier(d, "ctx") for d in chain)
                or entry.get("dispatch") != chain[-1] or len(chain) != len(set(chain))
                or not isinstance(process, str) or process.partition("@@")[0] != snapshot["worktree"]
                or not entry.get("incarnation") or not isinstance(entry["incarnation"], str)
                or not process.endswith(":" + entry["incarnation"])):
            raise ValueError("Invalid role binding")
        previous = entry.get("previous", [])
        if (not isinstance(previous, list) or [item.get("dispatch") if isinstance(item, dict) else None
                                                for item in previous] != chain[:-1]
                or not all(identifier(item.get("task"), "task") for item in previous)):
            raise ValueError("Invalid role binding")
        if terminal in terminals or process in processes or dispatches.intersection(chain):
            raise ValueError("Duplicate terminal, process or dispatch in the role registry")
        terminals.add(terminal)
        processes.add(process)
        dispatches.update(chain)
    for pending in snapshot["pending"].values():
        if (not isinstance(pending, dict) or not package_id(pending.get("package"))
                or not isinstance(pending.get("output_paths"), list) or not pending["output_paths"]
                or not all(relative(p, directory=True) for p in pending["output_paths"])
                or not re.fullmatch(r"[a-f0-9]{64}", str(pending.get("brief_sha256")))
                or pending.get("dispatch") is not None and not identifier(pending["dispatch"], "ctx")
                or pending.get("terminal") is not None and not identifier(pending["terminal"], "term")):
            raise ValueError("Invalid pending role launch")
        if ("launcher_pid" in pending and (type(pending["launcher_pid"]) is not int or pending["launcher_pid"] <= 0)
                or "launch_ended" in pending and pending["launch_ended"] is not True):
            raise ValueError("Invalid pending role launch")
        validate_launch_entry(pending)
    history = snapshot.get("history", [])
    if not isinstance(history, list) or not all(
            isinstance(item, dict) and isinstance(item.get("status"), str) for item in history):
        raise ValueError("Invalid four-team role registry history")


def remember(snapshot, event):
    """Keep every loss, binding, clearing and transfer in the registry's own history."""
    if event not in snapshot.setdefault("history", []):
        snapshot["history"].append(event)


def coordinators(snapshot):
    """The current coordinator and every coordinator it took the registry over from."""
    return {snapshot["coordinator"]} | {item["from"] for item in snapshot.get("history", [])
                                        if item.get("status") == "adopted" and identifier(item.get("from"), "term")
                                        and item.get("run") == snapshot["run"]}


def history_only(snapshot):
    """No role entry and no pending entry: only history of earlier runs is left, and a new run may start."""
    return bool(snapshot) and not snapshot["roles"] and not snapshot["pending"]


def known_dispatches(snapshot):
    return ({d for entry in snapshot["roles"].values() for d in entry["dispatches"]}
            | {item.get("dispatch") for item in snapshot.get("resolved", []) if isinstance(item, dict)}
            | {item.get("dispatch") for item in snapshot.get("history", [])}) - {None}


def unregistered_followups(snapshot, entry, query):
    """Follow-ups of the role's current dispatch on its own tab that Orca made but the registry does not hold (R20)."""
    known, found, seen, cursor = known_dispatches(snapshot), [], set(), []
    while True:
        # Only the full view names each row's terminal (the concise view leaves agentTerminalHandle empty).
        page = query("orchestration", "worker-list", "--run", snapshot["run"], "--limit", "100", "--full", *cursor)
        for row in page.get("workers") or []:
            dispatch = row.get("dispatchId")
            if (row.get("agentTerminalHandle") != entry["terminal"] or not identifier(dispatch, "ctx")
                    or dispatch in known or dispatch in found):
                continue
            detail = query("orchestration", "worker-show", "--dispatch", dispatch, "--full")["dispatch"]
            if detail.get("followUpOf") == entry["dispatch"] and detail.get("assigneeHandle") == entry["terminal"]:
                found.append(dispatch)
        nxt = (page.get("page") or {}).get("nextCursor")
        if not nxt:
            return found
        if nxt in seen:
            raise ValueError("Orca worker pagination is incomplete")
        seen.add(nxt)
        cursor = ["--cursor", nxt]


def submit_followup_once(project, entry, query):
    """Codex leaves a follow-up pasted in the composer (measured 2026-11-30). Press Enter once, only when the tab
    still holds the issued text unsent, under the same submit-once reservation as a Codex start."""
    from start_standard_worker import composer_draft, reserve_submission, scrolled_draft_matches, settle_submission

    details = query("orchestration", "worker-show", "--dispatch", entry["dispatch"], "--full")
    d, w = details["dispatch"], details["worker"]
    if w.get("stage") != "turn_start_unobserved":
        return "not-needed"
    if (d.get("assigneeHandle") != entry["terminal"] or d.get("processIncarnation") != entry["process"]
            or d.get("followUpOf") is None):
        raise ValueError("The follow-up is not on the registered role tab; Enter was not sent.")
    issued = (query("orchestration", "dispatch-show", "--task", d["taskId"], "--preamble").get("preamble") or "")
    frame = query("terminal", "read", "--terminal", entry["terminal"], "--screen", "--limit", "80").get("terminal") or {}
    screen = re.sub(r"\s+", "", "".join(str(line) for line in frame.get("tail") or []))
    last = next((line for line in reversed(issued.replace(chr(13), "").splitlines()) if line.strip()), "")
    shown = bool(last.strip()) and re.sub(r"\s+", "", last) in screen
    # A long follow-up can leave the composer scrolled with its last paste folded into a placeholder (2026-12-01).
    if not shown and not scrolled_draft_matches(composer_draft(frame.get("tail")),
                                                issued.replace(chr(13), "").rstrip()):
        raise ValueError("The role tab does not show the issued text waiting in its composer; Enter was not sent. "
                         "Inspect the tab, then run the submit command for this role.")
    root = standard.start_path(entry["dispatch"]).parent.parent / "start-submissions"
    state_name, record, lock, identity = reserve_submission(root, entry["dispatch"], entry["process"], issued)
    if state_name != "new":
        return "already-submitted"
    try:
        query("terminal", "send", "--terminal", entry["terminal"], "--enter")
    except Exception:
        settle_submission(record, lock, identity, "ambiguous")
        raise
    settle_submission(record, lock, identity, "submitted")
    return "submitted"


def process_running(pid):
    """True unless the operating system proves that the process is gone (careful side)."""
    if type(pid) is not int or pid <= 0:
        return True
    if os.name == "nt":
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() != 87
        try:
            code = ctypes.c_ulong()
            return not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value == 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def validate_launch_entry(entry):
    if ("attempt" in entry and not usage.ATTEMPT.fullmatch(str(entry["attempt"]))
            or "usage_sha256" in entry and not standard.DIGEST.fullmatch(str(entry["usage_sha256"]))):
        raise ValueError("Invalid registered usage attempt")
    if "launch" not in entry:
        return
    launch = entry["launch"]
    if (not isinstance(launch, dict) or not {"agent", "model", "effort", "work_level"} <= launch.keys()
            or launch.keys() - {"agent", "model", "effort", "work_level", "native_model"}
            or not isinstance(launch["work_level"], str) or not launch["work_level"].strip()):
        raise ValueError("Invalid approved role launch options")
    standard.select_launch(launch["agent"], launch["model"], launch["effort"])
    standard.validate_model(launch.get("native_model", launch["model"]))


def provider(entry):
    return entry.get("launch", {}).get("agent", "codex")


def read_registry(project, handle=None, *, run=None, lecture=None):
    """The registry of this session's four-team set (find_registry), or None."""
    return find_registry(project, handle, run=run, lecture=lecture)[1]


def write_registry(path, snapshot):
    validate_registry(snapshot)
    if not snapshot["roles"] and not snapshot["pending"] and not snapshot.get("resolved") and not snapshot.get("history"):
        path.unlink(missing_ok=True)
    else:
        state._write_state(path, snapshot)


def package_id(value):
    return isinstance(value, str) and re.fullmatch(r"W[0-9]+(?:-[a-zA-Z0-9-]+)?", value) is not None


def project_path(project, value, *, directory=False):
    if not relative(value, directory=directory):
        raise ValueError("Expected a repository-relative path")
    candidate = (project / value).resolve()
    if project not in candidate.parents:
        raise ValueError("Role path escapes the project")
    return candidate


def native_inventory(project, worktree, query):
    result = query("terminal", "list", "--worktree", "id:" + worktree, "--limit", "1000")
    rows = result.get("terminals")
    if (not isinstance(rows, list) or result.get("truncated") is not False
            or type(result.get("totalCount")) is not int or result["totalCount"] != len(rows)
            or result.get("hostScope", {}).get("hostIds") != ["local"]):
        raise ValueError("Incomplete local terminal inventory")
    by_handle = {}
    for row in rows:
        handle = row["handle"]
        if (not identifier(handle, "term") or handle in by_handle
                or row.get("worktreeId") != worktree or row.get("executionHostId") != "local"
                or Path(row["worktreePath"]).resolve(strict=True) != project):
            raise ValueError("Terminal inventory includes a duplicate or foreign workspace")
        by_handle[handle] = row
    return by_handle


def connected(row):
    return row.get("connected") is True and row.get("writable") is True and row.get("orphaned") is False


def coordinator(project, run, query):
    handle, worktree = os.environ.get("ORCA_TERMINAL_HANDLE"), os.environ.get("ORCA_WORKTREE_ID")
    if not identifier(handle, "term") or not worktree or os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
        raise ValueError("Run this command from the local Orca main session")
    native = query("orchestration", "run-show", "--id", run, "--full")["run"]
    row = native_inventory(project, worktree, query).get(handle, {})
    if native.get("id") != run or native.get("coordinator_handle") != handle:
        raise ValueError("This terminal does not coordinate the requested Orca run")
    if row.get("agentIdentity") not in ("codex", "claude") or not connected(row):
        raise ValueError("The coordinator terminal is not verified in this workspace")
    return handle, worktree


def native_worker(project, snapshot, entry, query):
    info = query("orchestration", "worker-show", "--dispatch", entry["dispatch"], "--full")
    d, w, t, resource, obs = (info[key] for key in ("dispatch", "worker", "terminal", "terminalResource", "observation"))
    dispatch, terminal, worktree = entry["dispatch"], entry["terminal"], snapshot["worktree"]
    exited = obs.get("status") == "exited"
    launch = (w.get("startOptions") or {}).get("launch") or {}
    expected = provider(entry)
    # A follow-up (W03-i) carries no requested options in Orca's record, so its requested agent may be empty;
    # a requested agent it does name must still be the effective one (2026-11-30, close kept every continued role).
    reported = standard.terminal_provider(t, w, obs, legacy="launch" not in entry or len(entry["dispatches"]) > 1)
    incarnation = t.get("incarnationId") or (entry["incarnation"] if exited else None)
    worktree_path = t.get("worktreePath")
    if not worktree_path or Path(worktree_path).resolve(strict=True) != project:
        raise ValueError("Orca role terminal has no matching workspace path")
    chain = entry["dispatches"]
    # W03-i: a continued assignment is a follow-up of the role's own earlier dispatch on the same tab.
    if not (d["id"] == w["dispatchId"] == resource["ownerDispatchId"] == dispatch
            and resource["originDispatchId"] == chain[0]
            and d["runId"] == snapshot["run"] and d["taskId"] == entry["task"]
            and d["assigneeHandle"] == w["agentTerminalHandle"] == t["handle"] == resource["terminalHandle"] == terminal
            and terminal != snapshot["coordinator"] and d.get("followUpOf") == (chain[-2] if len(chain) > 1 else None)
            and d.get("creatorDispatchId") is None and d["processIncarnation"] == resource["endpointIncarnation"] == entry["process"]
            and incarnation == entry["incarnation"]
            and w["worktreeId"] == t["worktreeId"] == resource["worktreeId"] == worktree
            and d["hostScope"] == {"kind": "local", "hostId": "local"}
            and t.get("executionHostId") == "local" and reported == expected and obs["exactWorker"] is True):
        raise ValueError("Orca role workspace, terminal, process or dispatch differs")
    # A follow-up names no options of its own: the live process keeps the options of the first opening.
    if "launch" in entry and len(chain) == 1:
        if any(launch[view].get(key) != entry["launch"][key]
               for view in ("requested", "effective") for key in ("agent", "model", "effort")):
            raise ValueError("Native role launch options differ from the registry")
    return info


def liveness(entry, info, inventory):
    row = inventory.get(entry["terminal"])
    obs, worker, resource = (info[k] for k in ("observation", "worker", "terminalResource"))
    if row is not None:
        if (obs.get("status") == "exited" and row.get("connected") is False and row.get("writable") is False
                and row.get("incarnationId") in (None, entry["incarnation"])
                and row.get("agentIdentity") in (None, provider(entry))):
            return "closed"
        if row.get("incarnationId") != entry["incarnation"] or row.get("agentIdentity") != provider(entry):
            return "unknown"
        if obs.get("status") != "live" or not connected(row):
            return "unknown"
        if resource.get("ownershipState") != "owned" or resource.get("releaseState") != "retained":
            return "unknown"
        if worker.get("stage") == "settled":
            return "finished"
        return "active"
    if (obs.get("status") == "exited"
            or resource.get("ownershipState") == resource.get("releaseState") == "released"):
        return "closed"
    return "unknown"


def archive_receipt(entry, info, query, root):
    d, w = info["dispatch"], info["worker"]
    if (w.get("stage") != "settled" or w.get("state") not in ("succeeded", "failed")
            or d.get("status") != "completed"):
        raise ValueError("The old role assignment has not finished archiving")
    receipt = archive.archived_ancestor(root, d, w, provider(entry))
    issued = query("orchestration", "dispatch-show", "--task", entry["task"], "--preamble")["dispatch"]
    if (issued["id"] != entry["dispatch"] or issued["assignee_handle"] != entry["terminal"]
            or issued["process_incarnation"] != entry["process"]):
        raise ValueError("The archive dispatch no longer matches the registered role")
    if len(entry["dispatches"]) > 1:
        if receipt.get("originDispatch") != entry["dispatches"][0]:
            raise ValueError("The continued role archive belongs to another origin")
        return receipt
    if "launch" in entry and w["state"] == "succeeded":
        observed = query("orchestration", "dispatch-show", "--task", entry["task"], "--preamble")
        _, _, digests = standard.brief_binding(archive.task_spec(observed), archive.INSTRUCTION)
        binding = standard.identity(d, w, issued["creator_handle"], provider(entry), digests)
        start, _ = standard.validate_archive(root, receipt, binding, required_usage="attempt" in entry)
        if start.get("launch") != entry["launch"] or start["package"] != entry["package"]:
            raise ValueError("Archived launch options differ from the registered role")
        if "attempt" in entry and (start["usage"]["decision"]["attempt"] != entry["attempt"]
                                   or start["usage"]["decision_sha256"] != entry["usage_sha256"]):
            raise ValueError("Archived usage differs from the registered opening")
    return receipt


def lost_before_archive(info, observed):
    """Orca reports the role terminal exited while its dispatch never settled: nothing was archived."""
    d, w, obs = info["dispatch"], info["worker"], info["observation"]
    return (observed == "closed" and obs.get("status") == "exited"
            and w.get("stage") != "settled" and d.get("status") != "completed")


def settle_closed_role(project, snapshot, role, entry, info, observed, query, archive_root):
    """A settled role needs its archive; a role lost before settlement is written into the history."""
    if lost_before_archive(info, observed):
        remember(snapshot, {"role": role, "dispatch": entry["dispatch"], "terminal": entry["terminal"],
                            "run": snapshot["run"], "status": "lost", "reason": LOST_REASON,
                            "worker_stage": info["worker"].get("stage"),
                            "dispatch_status": info["dispatch"].get("status")})
        return "lost"
    root = archive.assignment_archive_root(project, entry["dispatch"], archive_root)
    archive_receipt(entry, info, query, root)
    return "archived"


def cached_binding(snapshot, assignment, row):
    resource = row.get("resource") or {}
    return (row.get("agentTerminalHandle") == assignment["terminal"]
            and row.get("dispatchId") == assignment["dispatch"]
            and resource.get("terminalHandle") == assignment["terminal"]
            and resource.get("worktreeId") == snapshot["worktree"]
            and resource.get("endpointIncarnation") == assignment["process"]
            and resource.get("originDispatchId") == assignment["dispatches"][0]
            and resource.get("ownerDispatchId") == assignment["dispatch"]
            and resource.get("ownershipState") == "owned" and resource.get("releaseState") == "retained")


def predecessors_available(snapshot, role, rows):
    for earlier in ROLES[:ROLES.index(role)]:
        entry = snapshot["roles"].get(earlier)
        if not entry or not any(cached_binding(snapshot, entry, row) and (
                active_dispatch(entry, row) or (row.get("dispatchStatus"), row.get("workerState")) == ("completed", "succeeded"))
                for row in rows):
            return False
    return True


def followup_submitted(entry):
    """True when submit_followup_once pressed Enter for this continued Codex assignment on this very tab process.

    Orca never observes the turn start of a follow-up Codex leaves in its composer, so the dispatch stays
    pending / start_unknown after the Enter (2026-11-30: W02 situation role refused its own write)."""
    try:
        folder = standard.start_path(entry["dispatch"]).parent.parent / "start-submissions"
        record = json.loads((folder / (entry["dispatch"] + ".json")).read_text(encoding="utf-8"))
    except (OSError, KeyError, TypeError, ValueError):
        return False
    return (isinstance(record, dict) and record.get("state") == "submitted"
            and record.get("dispatch") == entry["dispatch"] and record.get("incarnation") == entry.get("process"))


def active_dispatch(entry, row):
    status = (row.get("dispatchStatus"), row.get("workerState"))
    return (status in {("dispatched", "ready"), ("dispatched", "running")}
            or (status == ("pending", "start_unknown") and provider(entry) == "codex"
                and (entry.get("accepted_by") == standard.CODEX_NATIVE_ACCEPTANCE
                     or (bool(entry.get("previous")) and followup_submitted(entry)))))


OPENER_ROLES = ("main", *ROLES, "worker")
KINDS = ("shared", "independent")


def opening_record(project, dispatch):
    """The launcher's opening record of one dispatch (addendum section 4), or None when there is none."""
    if not identifier(dispatch, "ctx"):
        return None
    try:
        record = usage.read(usage.record_path(project, dispatch, "opening"))
    except FileNotFoundError:
        return None
    return record if record.get("dispatch") == dispatch else None


def opening_kind(record):
    """Records written before W03-m hold no kind: they are shared openings by main of an older launcher."""
    kind = record.get("kind", "shared")
    if kind not in KINDS:
        raise ValueError("Invalid opening kind")
    if kind == "independent" and not (relative(record.get("report"))
                                      and isinstance(record.get("frozen"), dict)
                                      and standard.DIGEST.fullmatch(str(record["frozen"].get("sha256")))):
        raise ValueError("An independent opening needs its report path and frozen copy")
    return kind


def live_worker_dispatch(rows, handle, worktree):
    """The one live managed sub-worker, including a terminal scheduled to release on completion."""
    found = set()
    for row in rows or ():
        resource = row.get("resource") or {}
        dispatch = row.get("dispatchId")
        if (row.get("agentTerminalHandle") == handle and identifier(dispatch, "ctx")
                and resource.get("terminalHandle") == handle and resource.get("worktreeId") == worktree
                and resource.get("originDispatchId") == resource.get("ownerDispatchId") == dispatch
                and resource.get("ownershipState") == "owned"
                and resource.get("releaseState") in {"not_requested", "retained"}
                and resource.get("releaseRequestedAt") is None
                and (row.get("dispatchStatus"), row.get("workerState")) in {("dispatched", "ready"),
                                                                           ("dispatched", "running")}):
            found.add(dispatch)
    return next(iter(found)) if len(found) == 1 else None


def opening_chain(project, snapshot, dispatch):
    """Follow the openers of a dispatch upward to main or a registered role; None when the chain breaks."""
    seen, records = set(), []
    while True:
        if dispatch in seen:
            return None
        seen.add(dispatch)
        record = opening_record(project, dispatch)
        if record is None or Path(str(record.get("worktree_path"))).resolve() != project:
            return None
        opener = record.get("opener")
        if not isinstance(opener, dict) or opener.get("role") not in OPENER_ROLES:
            return None
        records.append(record)
        role = opener["role"]
        if role == "worker":
            dispatch = opener.get("dispatch")
            if not identifier(dispatch, "ctx"):
                return None
            continue
        if role == "main":
            if snapshot and opener.get("terminal") not in coordinators(snapshot):
                return None
            return "main", None, records
        entry = (snapshot or {}).get("roles", {}).get(role)
        if (not entry or entry["terminal"] != opener.get("terminal")
                or opener.get("dispatch") not in entry["dispatches"]):
            return None
        return role, entry, records


def worker_scope(project, snapshot, handle, provider, rows):
    """The scope of a sub-worker opened through the launcher (addendum sections 3 and 4), or None.

    The tab must be a live managed worker of this run, have its opening record, and its openers must lead up to
    main or a registered role. The answer names the root, the root's registry entry, the kind, the report path and
    the dispatch; it also carries the package, lecture and task of the worker for the launcher rule."""
    project = Path(project).resolve()
    if snapshot is not None and history_only(snapshot):
        snapshot = None
    worktree = snapshot["worktree"] if snapshot else os.environ.get("ORCA_WORKTREE_ID")
    if not worktree or not identifier(handle, "term") or provider not in usage.AGENTS:
        return None
    if snapshot and (handle == snapshot["coordinator"]
                     or any(entry["terminal"] == handle for entry in snapshot["roles"].values())):
        return None
    dispatch = live_worker_dispatch(rows, handle, worktree)
    if dispatch is None:
        return None
    chain = opening_chain(project, snapshot, dispatch)
    if chain is None:
        return None
    root, entry, records = chain
    own = records[0]
    if (own.get("agent") != provider or own.get("worktree") != worktree
            or snapshot and (own.get("run") != snapshot["run"] or own.get("lecture") != snapshot["lecture"])):
        return None
    try:
        kinds = [opening_kind(record) for record in records]
    except ValueError:
        return None
    # A worker under an independent opening inherits its kind, frozen copy and report path.
    for child, parent, parent_kind in zip(records, records[1:], kinds[1:]):
        if parent_kind == "independent" and (
                opening_kind(child) != "independent" or child.get("report") != parent.get("report")
                or child["frozen"].get("sha256") != parent["frozen"].get("sha256")):
            return None
    return {"root": root, "assignment": entry, "kind": kinds[0],
            "report": own.get("report") if kinds[0] == "independent" else None, "dispatch": dispatch,
            "package": own.get("package"), "lecture": own.get("lecture"), "task": own.get("task")}


def opener_of(project, snapshot, handle, provider, rows):
    """Who runs the launcher now: main, a registered role or a sub-worker (with its scope)."""
    if snapshot is not None and history_only(snapshot):
        snapshot = None
    if snapshot:
        role, entry = next(((name, item) for name, item in snapshot["roles"].items()
                            if item["terminal"] == handle), (None, None))
        if role:
            return {"role": role, "terminal": handle, "dispatch": entry["dispatch"], "task": entry["task"],
                    "package": entry["package"], "lecture": snapshot["lecture"]}, None
        if handle in coordinators(snapshot):
            return {"role": "main", "terminal": handle, "dispatch": None}, None
    if not os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
        return {"role": "main", "terminal": handle, "dispatch": None}, None
    worktree = snapshot["worktree"] if snapshot else os.environ.get("ORCA_WORKTREE_ID")
    dispatch = live_worker_dispatch(rows, handle, worktree)
    # A managed tab without a live dispatch or opening record is an unknown worker: while off it may still open
    # workers (no limit), and its workers have no chain, so the hook refuses them while on.
    scope = worker_scope(project, snapshot, handle, provider, rows) if dispatch else None
    record = (opening_record(project, dispatch) if dispatch else None) or {}
    opener = {"role": "worker", "terminal": handle, "dispatch": dispatch, "task": record.get("task"),
              "package": record.get("package"), "lecture": record.get("lecture")}
    # What a sub-worker inherits comes from the opener's own record; the root is known only for a whole chain.
    inherited = {"kind": opening_kind(record) if record else "shared", "report": record.get("report"),
                 "frozen": record.get("frozen"), "root": scope["root"] if scope else None}
    return opener, inherited


def ready_to_write(project, snapshot, role, assignment):
    if not snapshot or role not in ROLES or snapshot["roles"].get(role) != assignment:
        return False
    import workpacks

    lecture = project_path(project, snapshot["lecture"])
    ledger = workpacks.load(lecture)
    pack = workpacks.pack_map(ledger).get(assignment["package"])
    if not pack or pack.get("state") != "open" or workpacks.listening(lecture):
        return False
    if "launch" in assignment:
        launch = assignment["launch"]
        expected = workpacks.select_package_launch(ledger, pack, role, launch["agent"], launch["model"], launch["effort"])
        path = standard.start_path(assignment["dispatches"][0])
        saved = standard.read_json(path.read_bytes(), "registered role Standard start")
        opened = saved if len(assignment["dispatches"]) == 1 else opening_record(project, assignment["dispatch"]) or {}
        if (expected != launch or saved.get("launch") != launch or saved.get("role") != role
                or opened.get("package") != pack["id"] or saved.get("terminal") != assignment["terminal"]
                or saved.get("process_sha256") != standard.sha(assignment["process"].encode("utf-8"))):
            return False
        if "attempt" in assignment and (
                saved.get("usage", {}).get("decision", {}).get("attempt") != assignment["attempt"]
                or saved["usage"]["decision_sha256"] != assignment["usage_sha256"]):
            return False
    if role == "situation":
        return True
    if workpacks.situation_problems(lecture, pack["id"], ledger=ledger):
        return False
    if role == "meta":
        return True
    return (workpacks.inherited(ledger, pack, "owner") == "work"
            and (pack.get("prompt") or {}).get("ready") is True
            and (pack.get("handed") or {}).get("dispatch") == assignment["dispatch"]
            and not workpacks.approval_errors(lecture, ledger, pack)
            and not workpacks.delivery_errors(lecture, ledger, pack))


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def command_parser():
    parser = Parser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True, parser_class=Parser)
    sub.add_parser("status", allow_abbrev=False)
    sub.add_parser("close", allow_abbrev=False)
    sub.add_parser("adopt", allow_abbrev=False).add_argument("--lecture", required=True)
    # K-9: submit the staged draft of a pending role tab once; the hook lets only main run exactly this form.
    submit = sub.add_parser("submit", allow_abbrev=False)
    submit.add_argument("--role", required=True, choices=ROLES)
    submit.add_argument("--lecture", required=True)
    for name in ("start", "recover", "reconcile", "resolve-pending", "next"):
        command = sub.add_parser(name, allow_abbrev=False)
        command.add_argument("--role", required=True, choices=ROLES)
        if name in ("reconcile", "resolve-pending"):
            # Without --dispatch, resolve-pending searches Orca for the launch by its brief digest.
            command.add_argument("--dispatch", required=name == "reconcile")
            continue
        command.add_argument("--lecture", required=True)
        command.add_argument("--run", required=True)
        command.add_argument("--package", required=True)
        command.add_argument("--output", action="append", required=True)
        command.add_argument("--spec-file", required=True)
        if name == "next":
            continue
        command.add_argument("--agent", choices=tuple(standard.TIERS))
        command.add_argument("--exclude-agent", choices=usage.AGENTS)
        command.add_argument("--exclude-code")
        command.add_argument("--exclude-reason")
        command.add_argument("--model")
        command.add_argument("--effort")
        command.add_argument("--task-title")
        if name == "recover":
            command.add_argument("--after-dispatch", required=True)
    return parser


def argument_values(args, name):
    return {value for index, arg in enumerate(args) for value in (
        [args[index + 1]] if arg == name and index + 1 < len(args) else
        [arg.partition("=")[2]] if arg.startswith(name + "=") else [])}


def registered_tab_operation(snapshot, operation):
    _, action, args = operation
    if set(args) & {"-h", "--help"}:
        return None
    entries = snapshot["roles"].values()
    terminals = {entry["terminal"] for entry in entries} | {
        item.get("terminal") for item in snapshot["pending"].values()}
    dispatches = {dispatch for entry in entries for dispatch in entry["dispatches"]} | {
        item.get("dispatch") for item in snapshot["pending"].values()}
    tasks = {entry.get("task") for entry in entries} - {None}
    if action == "worker-start" and argument_values(args, "--terminal") & terminals:
        return NEXT_ASSIGNMENT
    requested = argument_values(args, "--terminal")
    worktrees = argument_values(args, "--worktree")
    other_worktree = len(worktrees) == 1 and next(iter(worktrees)).startswith("id:") and (
        worktrees != {"id:" + snapshot["worktree"]})
    registered = {dispatch for entry in entries for dispatch in entry["dispatches"]}
    # A pending launch that can never be accepted must still be stoppable; a registered role may not be.
    by_dispatch = (action == "worker-release" and bool(argument_values(args, "--dispatch") & dispatches)
                   or action in ("worker-stop", "worker-abandon")
                   and bool(argument_values(args, "--dispatch") & registered))
    close = action == "close" and (bool(requested & terminals) or (
        not requested and not ("--all" in args and other_worktree)))
    reassign = action == "dispatch" and bool(argument_values(args, "--to") & terminals)
    task = action == "task-update" and bool(argument_values(args, "--id") & tasks)
    reset = action == "reset" and bool({"--all", "--tasks"} & set(args))
    # A selector other than an explicit foreign id may resolve to this workspace; refuse it too.
    removal = action == "worktree-rm" and not other_worktree
    if by_dispatch or close or reassign or task or reset or removal:
        return f"등록된 역할 탭의 종료는 메인에서 {REGISTRY_COMMAND} close로 진행해 주세요."
    return None


def allow_operation(project, snapshot, role, assignment, cwd, operation):
    script, action, args = operation
    if state.project_root(cwd) != project or cwd != project:
        return False
    if script == "four_team_roles.py":
        if role != "main" or action not in ("start", "recover", "reconcile", "resolve-pending", "close", "adopt",
                                            "submit", "next") or set(args) & {"-h", "--help"}:
            return False
        try:
            options = command_parser().parse_args([action, *args])
        except ValueError:
            return False
        if action == "adopt":
            # 2026-12-02: a new main tab after a restart holds no set of its own, so the hook passes no snapshot.
            # adopt_registry itself checks the old main is gone, Orca binds the run here and the folder matches.
            return not snapshot or options.lecture == snapshot["lecture"]
        if action == "submit":
            return bool(snapshot) and options.lecture == snapshot["lecture"]
        return not snapshot or history_only(snapshot) or action in ("close", "reconcile", "resolve-pending") or (
            options.run == snapshot["run"] and options.lecture == snapshot["lecture"])
    if script != "start_standard_worker.py":
        return False
    tokens = [action, *args]
    if "--keep-open" in tokens or "--from" in tokens or any(
            item.startswith(("--keep-open=", "--from=")) for item in tokens):
        return False
    # Temporary supervised workers use the normal launcher and Orca's automatic release.
    def option(name):
        values = argument_values(tokens, name)
        return next(iter(values)) if len(values) == 1 else None

    tree = os.environ.get("ORCA_WORKTREE_ID")
    if not tree or option("--worktree") != "id:" + tree:
        return False
    if history_only(snapshot):
        snapshot = None
    if snapshot and option("--run") != snapshot["run"]:
        return False
    if option("--submit-staged"):
        return option("--agent") == "codex" and role == "main" and not any(
            argument_values(tokens, flag) for flag in ("--evidence-role", "--attempt-id"))
    if option("--reconcile"):
        return option("--agent") in standard.TIERS and role == "main"
    if (not option("--lecture") or not package_id(option("--evidence-package"))
            or snapshot and option("--lecture") != snapshot["lecture"]
            or any(argument_values(tokens, flag) for flag in ("--attempt-id", "--brief-base"))):
        return False
    dedicated = argument_values(tokens, "--evidence-role")
    if dedicated and (role != "main" or dedicated != {"execution"}):
        return False
    if role != "main" and any(argument_values(tokens, flag) for flag in (
            "--exclude-agent", "--exclude-code", "--exclude-reason")):
        return False
    if role == "main":
        return True
    # R152: every registered role and every sub-worker opens sub-workers of its own task and package.
    if role in ROLES:
        if not assignment or not snapshot or snapshot["roles"].get(role) != assignment:
            return False
        task, package, lecture = assignment["task"], assignment["package"], snapshot["lecture"]
    elif role == "worker" and isinstance(assignment, dict) and assignment.get("root") in ("main", *ROLES):
        task, package = assignment.get("task"), assignment.get("package")
        lecture = snapshot["lecture"] if snapshot else assignment.get("lecture")
    else:
        return False
    parent = option("--parent")
    given_parent = any(value == "--parent" or value.startswith("--parent=") for value in tokens)
    return ((not given_parent or bool(parent) and (task is None or parent == task)) and package_id(package)
            and option("--evidence-package") == package and option("--lecture") == lecture)


def create_snapshot(run, lecture, handle, worktree):
    return {"version": 1, "run": run, "lecture": lecture, "coordinator": handle,
            "worktree": worktree, "roles": {}, "pending": {}}


def end_process_tree(process):
    """End the launcher and every process it started; True only when the operating system confirms it."""
    try:
        if os.name == "nt":
            done = subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, timeout=30)
            return done.returncode == 0 or not process_running(process.pid) and done.returncode == 128
        import signal
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        return True
    except ProcessLookupError:
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def launch_role(project, options, worktree, brief):
    command = [sys.executable, "-B", "-X", "utf8", str(ENGINE / "start_standard_worker.py"),
               "--run", options.run, "--worktree", "id:" + worktree, "--task-title",
               options.task_title or "ArtworkOffice " + options.role, "--keep-open",
               "--evidence-role", options.role, "--evidence-package", options.package,
               "--brief-base", str(project)]
    command.extend(("--lecture", options.lecture))
    for key in ("agent", "model", "effort", "exclude_agent", "exclude_code", "exclude_reason", "attempt_id"):
        if value := getattr(options, key, None):
            command.extend(("--" + key.replace("_", "-"), value))
    # The same authoritative brief includes the role context even when SessionStart runs before registration.
    with tempfile.TemporaryDirectory(prefix="artworkoffice-role-") as folder:
        spec = Path(folder) / "role-brief.txt"
        spec.write_bytes(brief.encode("utf-8"))
        process = subprocess.Popen([*command, "--spec-file", str(spec)], cwd=project, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, encoding="utf-8",
                                   **({} if os.name == "nt" else {"start_new_session": True}))
        spawned = getattr(options, "record_launcher", None)
        try:
            if spawned:
                spawned(process.pid)
            stdout, stderr = process.communicate(timeout=LAUNCH_TIMEOUT)
        except BaseException:
            # L-8: end the whole tree (the launcher's Orca child too). When that is not proved, the pending
            # launch is not called ended, so resolve-pending never clears it while a tab may still appear.
            options.launch_unproved = not end_process_tree(process)
            try:
                # L-8: the wait after the end is bounded; a launcher still running then stays unproved.
                process.communicate(timeout=END_WAIT)
            except subprocess.TimeoutExpired:
                options.launch_unproved = True
            raise
    if stderr:
        print(stderr.rstrip(), file=sys.stderr)
    try:
        record = json.loads(stdout)
    except (TypeError, ValueError) as exc:
        raise ValueError("Standard launcher ended without an identity receipt. Inspect the pending launch.") from exc
    if not isinstance(record, dict):
        raise ValueError("Invalid Standard launcher receipt")
    return record, process.returncode


def journal_identity(project, pending):
    """Copy the identity the launcher recorded right after worker-start into the pending entry."""
    attempt = pending.get("attempt")
    if not usage.ATTEMPT.fullmatch(str(attempt)):
        return None
    try:
        value = usage.read(usage.record_path(project, attempt, "identity"))
    except FileNotFoundError:
        return None
    if (value.get("attempt") != attempt or not identifier(value.get("dispatch"), "ctx")
            or value.get("terminal") is not None and not identifier(value["terminal"], "term")):
        raise ValueError("Invalid launcher identity record")
    for key in ("dispatch", "terminal"):
        if value.get(key) is not None and pending.get(key) not in (None, value[key]):
            raise ValueError("The launcher identity record differs from the pending launch")
        if value.get(key) is not None:
            pending[key] = value[key]
    return value


def restore_launch(project, pending):
    """Restore the agent, options and usage digest of a pending opening from the decision its first run stored."""
    journal_identity(project, pending)
    attempt = pending.get("attempt")
    if not usage.ATTEMPT.fullmatch(str(attempt)):
        return None
    try:
        decision = usage.read(usage.record_path(project, attempt, "decision"))
    except FileNotFoundError:
        return None
    fixture = decision.get("source") == usage.FIXTURE
    if fixture:
        usage.fixture_root(os.environ)
    usage.validate_decision(decision, allow_fixture=fixture)
    agent = decision["selected"]["agent"]
    if decision["attempt"] != attempt or agent is None:
        return None
    restored = {"launch": standard.select_launch(agent, plan=decision["plan"]), "usage_sha256": usage.digest(decision)}
    for key, value in restored.items():
        if pending.get(key) not in (None, value):
            raise ValueError("대기 항목의 실행 옵션이나 사용량 지문이 사용량 일지의 결정과 다릅니다. "
                             "status로 확인한 뒤 resolve-pending으로 정리해 주세요.")
        pending[key] = value
    return decision


def launch_ended(project, pending):
    if pending.get("launch_ended") is True:
        return True
    attempt = pending.get("attempt")
    if usage.ATTEMPT.fullmatch(str(attempt)) and usage.record_path(project, attempt, "outcome").is_file():
        return True
    return "launcher_pid" in pending and not process_running(pending["launcher_pid"])


def pending_candidates(snapshot, pending, query):
    """Orca dispatches of this run with the pending brief digest, created by a main of this registry, not registered."""
    run = snapshot["run"]
    listing = query("orchestration", "task-list", "--run", run, "--full")
    if listing.get("runId") != run or not isinstance(listing.get("tasks"), list):
        raise ValueError("Orca returned another task list")
    known, creators, candidates = known_dispatches(snapshot), coordinators(snapshot), []
    for row in listing["tasks"]:
        spec = row.get("spec") if isinstance(row, dict) else None
        if not isinstance(spec, str) or row.get("run_id") not in (None, run):
            continue
        try:
            brief = standard.brief_binding(spec.replace(chr(13) + chr(10), chr(10)).strip(), archive.INSTRUCTION)[0]
        except (OSError, ValueError):
            continue
        if standard.sha(brief.strip().encode("utf-8")) != pending["brief_sha256"]:
            continue
        native = query("orchestration", "dispatch-show", "--task", row["id"], "--preamble")["dispatch"]
        if native.get("id") in known or native.get("creator_handle") not in creators:
            continue
        candidates.append(native)
    return candidates


def bind_named_candidate(project, snapshot, role, dispatch, query):
    """C7: a pending entry without a dispatch accepts the advised --dispatch when it is one of the candidates.

    K-B4: only the given (working) snapshot is changed; the caller writes the registry once with the outcome."""
    pending = snapshot["pending"][role]
    restore_launch(project, pending)
    if pending.get("dispatch"):
        return
    named = [item for item in pending_candidates(snapshot, pending, query) if item.get("id") == dispatch]
    if len(named) != 1 or not identifier(named[0].get("assignee_handle"), "term"):
        raise ValueError("지정한 dispatch는 이 대기 항목의 후보(같은 브리프 지문, 이 레지스트리의 메인이 만든 배정, "
                         "다른 곳에 등록되지 않은 배정)가 아닙니다. status와 Orca의 배정을 확인해 주세요.")
    pending.update(dispatch=dispatch, terminal=named[0]["assignee_handle"])
    remember(snapshot, {"role": role, "dispatch": dispatch, "terminal": named[0]["assignee_handle"],
                        "run": snapshot["run"], "status": "bound", "reason": "named-orca-candidate"})


def find_pending_dispatch(project, path, snapshot, role, query):
    """Settle a pending launch that never learned its dispatch, by the brief digest Orca holds."""
    pending = snapshot["pending"].get(role)
    if not pending:
        raise ValueError("해결할 대기 중인 실행이 없습니다. status로 상태를 확인해 주세요.")
    if pending.get("dispatch"):
        raise ValueError("이 대기 항목에는 dispatch가 이미 작성되어 있습니다. "
                         f"--dispatch {pending['dispatch']}를 붙여 다시 실행해 주세요.")
    restore_launch(project, pending)
    run = snapshot["run"]
    candidates = pending_candidates(snapshot, pending, query)
    if pending.get("dispatch") and [item["id"] for item in candidates] != [pending["dispatch"]]:
        raise ValueError("실행기가 작성한 dispatch와 Orca의 배정이 다릅니다. 손으로 확인한 뒤 진행해 주세요.")
    if len(candidates) > 1:
        raise ValueError(f"같은 브리프를 가진 배정이 {len(candidates)}개 있어 어느 것인지 정할 수 없습니다. "
                         "Orca에서 확인한 dispatch를 --dispatch로 지정해 주세요.")
    if candidates:
        native = candidates[0]
        if not identifier(native.get("id"), "ctx") or not identifier(native.get("assignee_handle"), "term"):
            raise ValueError("Orca returned an invalid dispatch identity")
        pending.update(dispatch=native["id"], terminal=native["assignee_handle"])
        event = {"role": role, "dispatch": native["id"], "terminal": native["assignee_handle"], "run": run,
                 "status": "bound", "reason": "orca-brief-digest"}
        remember(snapshot, event)
        write_registry(path, snapshot)
        return {**event, "next": f"{REGISTRY_COMMAND} reconcile 또는 resolve-pending에 "
                                  f"--role {role} --dispatch {native['id']}를 붙여 이어 가 주세요."}
    if not launch_ended(project, pending):
        raise ValueError("실행기가 아직 끝났는지 확인할 수 없어 대기 항목을 지우지 않았습니다. "
                         "실행기가 끝난 뒤 다시 실행해 주세요.")
    event = {"role": role, "run": run, "status": "cleared", "reason": "no-native-dispatch",
             "attempt": pending.get("attempt"), "brief_sha256": pending["brief_sha256"]}
    remember(snapshot, event)
    del snapshot["pending"][role]
    write_registry(path, snapshot)
    return event


def adopt_registry(project, path, options, query):
    """Move the registry to a new main tab after Orca reports the old coordinator terminal gone."""
    handle, worktree = os.environ.get("ORCA_TERMINAL_HANDLE"), os.environ.get("ORCA_WORKTREE_ID")
    if not identifier(handle, "term") or not worktree or os.environ.get("ORCA_AGENT_LAUNCH_TOKEN"):
        raise ValueError("레지스트리 넘겨받기는 일꾼이 아닌 Orca 메인 탭에서만 실행할 수 있습니다.")
    old_path, _ = find_registry(project, handle, lecture=options.lecture)
    if old_path is None:
        raise ValueError("넘겨받을 역할 레지스트리가 없습니다. 그 4팀의 작업 폴더를 --lecture 로 지정해 주세요.")
    with state._locked(old_path):
        _, snapshot = find_registry(project, handle, lecture=options.lecture)
        if snapshot is None:
            raise ValueError("넘겨받을 역할 레지스트리가 없습니다.")
        old = snapshot["coordinator"]
        if snapshot["worktree"] != worktree:
            raise ValueError("다른 작업공간의 레지스트리는 넘겨받을 수 없습니다.")
        if options.lecture != snapshot["lecture"]:
            raise ValueError("레지스트리에 작성된 작업 폴더와 다른 작업 폴더입니다. 같은 작업 폴더를 지정해 주세요.")
        if handle == old:
            raise ValueError("이 탭이 이미 레지스트리의 메인입니다.")
        role_tabs = {entry["terminal"] for entry in snapshot["roles"].values()} | {
            item.get("terminal") for item in snapshot["pending"].values()}
        if handle in role_tabs:
            raise ValueError("역할 탭은 레지스트리를 넘겨받을 수 없습니다.")
        inventory = native_inventory(project, worktree, query)
        row = inventory.get(handle)
        if not row or row.get("agentIdentity") not in ("codex", "claude") or not connected(row):
            raise ValueError("이 탭을 이 작업공간의 살아 있는 메인 탭으로 확인할 수 없습니다.")
        previous = inventory.get(old)
        if previous is not None and not (previous.get("connected") is False and previous.get("writable") is False):
            raise ValueError("이전 메인 탭이 아직 살아 있어 넘겨받을 수 없습니다. 이전 메인 탭에서 계속 진행하거나, "
                             "그 탭을 닫은 뒤 다시 실행해 주세요.")
        native = query("orchestration", "run-show", "--id", snapshot["run"], "--full")["run"]
        if native.get("id") != snapshot["run"] or native.get("coordinator_handle") != handle:
            raise ValueError("Orca가 이 탭을 실행의 메인으로 알려 주지 않습니다. 먼저 orca orchestration run-use --id "
                             f"{snapshot['run']}로 이 탭이 실행을 맡게 한 뒤 다시 실행해 주세요.")
        # K-5: the time and Orca's run generation of the adoption are part of the team evidence.
        event = {"status": "adopted", "from": old, "to": handle, "run": snapshot["run"],
                 "reason": "previous-coordinator-gone", "generation": native.get("consumer_generation"),
                 "at": datetime.now(timezone.utc).isoformat()}
        remember(snapshot, event)
        snapshot["coordinator"] = handle
        write_registry(path, snapshot)
        if old_path != path:
            old_path.unlink(missing_ok=True)  # The set now lives in the new main tab's file.
        return event


def within_approved(path, approved):
    """Component-bound containment of a role output in one of the ledger's approved output paths."""
    for item in approved:
        if path.rstrip("/") == item.rstrip("/") and (item.endswith("/") or not path.endswith("/")):
            return True
        if item.endswith("/") and path.startswith(item):
            return True
    return False


def build_brief(project, options):
    import workpacks

    lecture = project_path(project, options.lecture)
    source = project_path(project, options.spec_file)
    ledger = workpacks.load(lecture)
    pack = workpacks.pack_map(ledger).get(options.package)
    if (not package_id(options.package) or not pack or pack.get("state") != "open"
            or workpacks.listening(lecture)):
        raise ValueError("Choose an open work package after the listening interview closes")
    for path in options.output:
        project_path(project, path, directory=True)
    approved = workpacks.inherited(ledger, pack, "output_paths")
    if not workpacks.valid_output_paths(approved) or not approved:
        raise ValueError("장부에 이 묶음의 승인된 산출물 경로(output_paths)가 없어 역할을 등록할 수 없습니다. "
                         "장부에 output_paths를 작성한 뒤 다시 실행해 주세요.")
    outside = [path for path in options.output if not within_approved(path, approved)]
    if outside:
        raise ValueError("역할 산출물 경로 " + ", ".join(outside) + "가 장부가 이 묶음에 승인한 경로 밖에 있습니다. "
                         "승인된 경로 안에서 --output을 지정해 주세요.")
    brief = managed_spec(source.read_bytes().decode("utf-8-sig"))
    if options.role == "execution":
        if workpacks.inherited(ledger, pack, "owner") != "work":
            raise ValueError("The execution role needs an open execution package")
        approved = workpacks.approved_assignment(lecture, ledger, pack)[0]
        if brief.rstrip() != approved:
            raise ValueError("Execution must receive the exact approved dispatch-brief")
        return approved
    brief = brief.rstrip()
    lines = brief.splitlines()
    if not brief.startswith(archive.INSTRUCTION + f"ArtworkOffice four-team / {options.role}" + chr(10)):
        raise ValueError("The managed brief header must name the assigned role")
    if not any(line.startswith("Role scope: ") and line[12:].strip() for line in lines):
        raise ValueError("The managed brief must define the role scope")
    paths = [name for name in ("AGENTS.md", "CLAUDE.md", options.lecture + "/AGENTS.md",
                              options.lecture + "/CLAUDE.md", options.lecture + "/"
                              + "/".join(workpacks.LEDGER_REL), options.lecture + "/"
                              + "/".join(workpacks.HEARD_REL)) if (project / name).is_file()]
    for board_dir in (lecture, project / "docs"):
        paths.extend(p.relative_to(project).as_posix() for p in sorted(board_dir.glob("*_프로젝트_현황판.html")))
    shared = [
        "Four-team role startup",
        f"Shared work folder: {options.lecture}",
        f"Work package: {options.package}",
        "Resolve shared paths from the repository root and the task's brief-relative paths from "
        + source.parent.relative_to(project).as_posix() + ".",
        "Shared inputs: " + ", ".join(paths),
        "Read the listed project rules, ledger and interview record first; read the work-folder board or main's shared board when present.",
        "Before editing, wait for the main session to register this exact terminal and dispatch.",
        "After archiving this assignment, leave this role terminal open.",
        persona_context(options.role),
    ]
    return brief + chr(10) * 2 + chr(10).join(shared)


def binding(project, snapshot, record, package, outputs, query, *, launch=None, creators=None):
    dispatch, terminal, process = (record[key] for key in ("dispatch", "terminal", "incarnation"))
    if not identifier(dispatch, "ctx") or not identifier(terminal, "term") or not isinstance(process, str):
        raise ValueError("Standard launcher returned an invalid identity")
    info = query("orchestration", "worker-show", "--dispatch", dispatch, "--full")
    entry = {"dispatch": dispatch, "dispatches": [dispatch], "terminal": terminal, "package": package,
             "output_paths": outputs, "process": process, "task": info["dispatch"]["taskId"],
             "incarnation": info["terminal"]["incarnationId"]}
    if launch is not None:
        entry["launch"] = launch
    info = native_worker(project, snapshot, entry, lambda *_: info)
    native = query("orchestration", "dispatch-show", "--task", entry["task"], "--preamble")["dispatch"]
    if (native["creator_handle"] not in (creators or {snapshot["coordinator"]}) or native["id"] != dispatch
            or native["assignee_handle"] != terminal or native["process_incarnation"] != process):
        raise ValueError("The role dispatch was not created by the main session")
    inventory = native_inventory(project, snapshot["worktree"], query)
    if liveness(entry, info, inventory) not in ("active", "finished"):
        raise ValueError("The new role terminal is not verified and retained")
    return entry


def start_role(project, path, snapshot, options, query, launcher, archive_root):
    role = options.role
    if not state.read_state(state.state_path(project))["on"]:
        raise ValueError("4team1set is off. Only a user prompt can turn it on.")
    if role in snapshot["pending"]:
        raise ValueError("This role has an unresolved launch. Inspect status before trying again.")
    old = snapshot["roles"].get(role)
    if options.action == "recover":
        if not old or options.after_dispatch != old["dispatch"]:
            raise ValueError("Recovery must name the current registered dispatch")
        info = native_worker(project, snapshot, old, query)
        inventory = native_inventory(project, snapshot["worktree"], query)
        observed = liveness(old, info, inventory)
        if observed != "closed":
            raise ValueError("Recovery requires a confirmed closed role terminal. " + NEXT_ASSIGNMENT)
        settle_closed_role(project, snapshot, role, old, info, observed, query, archive_root)
    elif old:
        raise ValueError("This role is already registered. " + NEXT_ASSIGNMENT)
    brief = build_brief(project, options)
    import workpacks
    ledger = workpacks.load(project_path(project, options.lecture))
    work = workpacks.pack_map(ledger)[options.package]
    if role == "execution":
        problems = workpacks.opening_way_problems(work, "execution")
        if problems:
            raise ValueError(" ".join(problems))
    plan = workpacks.package_launch_plan(ledger, work, role)
    if plan is None:
        raise ValueError("A fresh role needs approved Claude and Codex options")
    if any((options.exclude_agent, options.exclude_code, options.exclude_reason)):
        usage.new_exclusion(options.exclude_agent, options.exclude_code, options.exclude_reason)
    options.attempt_id = usage.new_attempt()
    pending = {"package": options.package, "output_paths": options.output,
               "brief_sha256": hashlib.sha256(brief.strip().encode("utf-8")).hexdigest(),
               "attempt": options.attempt_id}
    snapshot["pending"][role] = pending
    write_registry(path, snapshot)

    def spawned(pid):
        pending["launcher_pid"] = pid
        write_registry(path, snapshot)

    options.record_launcher = spawned
    try:
        record, code = launcher(project, options, snapshot["worktree"], brief)
    finally:
        # The launcher has returned or was stopped and waited for; its early identity record survives a crash.
        if snapshot["pending"].get(role) is pending:
            if not getattr(options, "launch_unproved", False):
                pending["launch_ended"] = True
            restore_launch(project, pending)
            write_registry(path, snapshot)
    if record.get("attempt") == options.attempt_id and record.get("status") == "not_issued":
        if record.get("dispatch") is not None or record.get("terminal") is not None:
            raise ValueError("A blocked opening unexpectedly named a native assignment")
        del snapshot["pending"][role]
        write_registry(path, snapshot)
        raise ValueError("Standard launch blocked before dispatch. " + str(record.get("error") or ""))
    for key, prefix in (("dispatch", "ctx"), ("terminal", "term")):
        if identifier(record.get(key), prefix):
            pending[key] = record[key]
    launch = record.get("launch")
    if record.get("attempt") == options.attempt_id and isinstance(launch, dict):
        if (standard.select_launch(launch.get("agent"), options.model, options.effort, plan=plan) != launch
                or options.agent not in (None, launch["agent"])
                or not standard.DIGEST.fullmatch(str(record.get("decision_sha256")))):
            raise ValueError("Launcher receipt differs from this approved opening")
        pending.update(launch=launch, usage_sha256=record["decision_sha256"])
    write_registry(path, snapshot)
    if code or record.get("ok") is not True or record.get("status") != "accepted":
        if record.get("error") == OPENING_PENDING:
            raise ValueError(OPENING_PENDING)
        raise ValueError("Standard launch was not confirmed. Inspect the pending dispatch before retrying.")
    entry = binding(project, snapshot, record, options.package, options.output, query, launch=launch)
    saved = standard.read_json(standard.start_path(entry["dispatch"]).read_bytes(), "role Standard start")
    if (saved.get("launch") != launch or saved["role"] != role or saved["package"] != options.package
            or saved.get("usage", {}).get("decision_sha256") != pending.get("usage_sha256")
            or saved.get("usage", {}).get("decision", {}).get("attempt") != options.attempt_id):
        raise ValueError("Standard start differs from the registered role options or opening")
    entry.update(accepted_by=saved["accepted_by"], attempt=pending["attempt"], usage_sha256=pending["usage_sha256"])
    if old and (entry["terminal"] == old["terminal"] or entry["process"] == old["process"]
                or entry["dispatch"] in old["dispatches"]):
        raise ValueError("Recovery did not start a fresh Standard terminal")
    if read_registry(project) != snapshot:
        raise ValueError("The role registry changed during launch")
    snapshot["roles"][role] = entry
    del snapshot["pending"][role]
    write_registry(path, snapshot)
    return {"role": role, "status": "registered", **entry}


def next_role(project, path, snapshot, options, query, archive_root):
    """W03-i: give a registered, finished and kept-open role tab its next assignment in the same live session."""
    import workpacks

    role = options.role
    if not state.read_state(state.state_path(project))["on"]:
        raise ValueError("4team1set is off. Only a user prompt can turn it on.")
    if role in snapshot["pending"]:
        raise ValueError("This role has an unresolved launch. Inspect status before trying again.")
    entry = snapshot["roles"].get(role)
    if not entry:
        raise ValueError("This role is not registered. Open it with start.")
    # R20 (2026-11-30): a follow-up Orca already made for this tab (a send whose receipt was lost) is adopted, never
    # sent again. Its old assignment no longer owns the tab, so the old record is read without the ownership check.
    adopted = unregistered_followups(snapshot, entry, query)
    if len(adopted) > 1:
        raise ValueError("Orca holds more than one unregistered follow-up of this role tab; nothing was registered.")
    if adopted:
        info = query("orchestration", "worker-show", "--dispatch", entry["dispatch"], "--full")
    else:
        info = native_worker(project, snapshot, entry, query)
        if liveness(entry, info, native_inventory(project, snapshot["worktree"], query)) != "finished":
            raise ValueError("The role tab is not a finished, live and kept-open tab. A closed tab needs recover.")
    archive_receipt(entry, info, query, archive.assignment_archive_root(project, entry["dispatch"], archive_root))
    brief = build_brief(project, options)
    ledger = workpacks.load(project_path(project, options.lecture))
    work = workpacks.pack_map(ledger)[options.package]
    if role == "execution":
        problems = workpacks.opening_way_problems(work, "execution")
        if problems:
            raise ValueError(" ".join(problems))
    plan = workpacks.package_launch_plan(ledger, work, role)
    launch = entry.get("launch")
    try:
        approved = standard.select_launch(launch["agent"], plan=plan) if plan and launch else None
    except ValueError:
        approved = None
    if approved is None or any(approved.get(key) != launch.get(key) for key in ("agent", "model", "effort")):
        raise ValueError("The approved launch plan of this package (program, model, effort) differs from the live "
                         "role tab. Close the tab and use recover for this package.")
    if adopted:
        dispatch = adopted[0]
    else:
        try:
            receipt = query("orchestration", "send", "--to", "dispatch:" + entry["dispatch"],
                            "--subject", f"ArtworkOffice four-team / {role} next assignment ({options.package})",
                            "--body", brief)
        except ValueError as exc:
            # The receipt was lost (for example to the query time limit) while Orca may have made the follow-up.
            found = unregistered_followups(snapshot, entry, query)
            if len(found) != 1:
                raise ValueError("The next assignment was sent but Orca's receipt was lost and no single follow-up "
                                 "was found; nothing was registered. Run next again to adopt it.") from exc
            dispatch = found[0]
        else:
            dispatch = receipt.get("dispatchId")
            if (receipt.get("delivery") != "follow_up" or receipt.get("followUpOf") != entry["dispatch"]
                    or receipt.get("terminal") != entry["terminal"]
                    or receipt.get("runId") not in (None, snapshot["run"])
                    or not identifier(dispatch, "ctx") or not identifier(receipt.get("taskId"), "task")
                    or dispatch in known_dispatches(snapshot)):
                raise ValueError("Orca did not deliver the next assignment as a follow-up on the same role tab; "
                                 "nothing was registered. Receipt: " + json.dumps(receipt, ensure_ascii=False))
            adopted = None
    task = query("orchestration", "worker-show", "--dispatch", dispatch, "--full")["dispatch"]["taskId"]
    if adopted is not None or not identifier(task, "task"):
        # A follow-up found without its receipt must carry this very brief.
        issued = query("orchestration", "dispatch-show", "--task", task, "--preamble").get("preamble") or ""
        if not identifier(task, "task") or brief.replace(chr(13), "").strip() not in issued.replace(chr(13), ""):
            raise ValueError("The follow-up Orca holds for this role tab does not carry this brief; nothing was "
                             "registered. Inspect the tab before trying again.")
    updated = {**entry, "dispatch": dispatch, "task": task, "package": options.package,
               "output_paths": options.output, "dispatches": [*entry["dispatches"], dispatch],
               "previous": [*entry.get("previous", []), {"dispatch": entry["dispatch"], "task": entry["task"]}]}
    native_worker(project, snapshot, updated, query)
    record = {"attempt": None, "dispatch": dispatch, "vault": str(archive.assignment_vault(brief, os.environ)),
              "worktree_path": str(project.resolve()), "worktree": snapshot["worktree"], "run": snapshot["run"],
              "agent": provider(entry), "task": task,
              "opener": {"terminal": snapshot["coordinator"], "dispatch": None, "role": "main"},
              "kind": "shared", "package": options.package, "lecture": snapshot["lecture"],
              "role": role, "follow_up_of": entry["dispatch"]}
    usage.publish(usage.record_path(project, dispatch, "opening"), record)
    if read_registry(project) != snapshot:
        raise ValueError("The role registry changed during the next assignment")
    snapshot["roles"][role] = updated
    write_registry(path, snapshot)
    if provider(entry) == "codex":
        submit_followup_once(project, updated, query)
    return {"role": role, "status": "registered", **updated}


def reconcile_role(project, path, snapshot, options, query):
    from standard_tier import observe_terminal
    from workpacks import team_brief

    pending = snapshot["pending"].get(options.role)
    if pending and not pending.get("dispatch"):
        restore_launch(project, pending)
    if not pending or pending.get("dispatch") != options.dispatch:
        raise ValueError("Reconciliation requires the pending dispatch returned by the Standard launcher")
    if not state.read_state(state.state_path(project))["on"]:
        raise ValueError("Turn the switch on before registering the pending role")
    info = query("orchestration", "worker-show", "--dispatch", options.dispatch, "--full")
    d = info["dispatch"]
    observed = query("orchestration", "dispatch-show", "--task", d["taskId"], "--preamble")
    spec = archive.task_spec(observed)
    text, _ = team_brief(spec)
    if hashlib.sha256(text.strip().encode("utf-8")).hexdigest() != pending["brief_sha256"]:
        raise ValueError("The pending role brief does not match the managed launch")
    restore_launch(project, pending)
    launch = pending.get("launch")
    if launch is None and ("attempt" in pending or usage.requires_proof(spec)):
        # K-1: an opening that needs a usage decision is never registered through the older-assignment branch.
        raise ValueError("이 대기 항목은 사용량 결정이 필요한 새 열기인데 사용량 일지에서 그 결정을 찾지 못했습니다. "
                         "옛 배정 방식으로는 등록하지 않습니다. status로 확인한 뒤 resolve-pending으로 정리해 주세요.")
    terminal = d["assigneeHandle"]
    if pending.get("terminal") not in (None, terminal):
        raise ValueError("The pending role terminal changed")
    record = {"dispatch": options.dispatch, "terminal": terminal, "incarnation": d["processIncarnation"]}
    entry = binding(project, snapshot, record, pending["package"], pending["output_paths"], query, launch=launch,
                    creators=coordinators(snapshot))
    if launch is None:
        if observe_terminal(entry["terminal"], query)[0] != "standard":
            raise ValueError("The pending role is not verified Standard")
        if info["worker"].get("stage") not in ("input_accepted", "settled"):
            raise ValueError("The pending role has no observed accepted assignment")
    else:
        from start_standard_worker import recover_staged_start
        import workpacks
        ledger = workpacks.load(project_path(project, snapshot["lecture"]))
        pack = workpacks.pack_map(ledger)[entry["package"]]
        current = workpacks.select_package_launch(ledger, pack, options.role, launch["agent"], launch["model"], launch["effort"])
        allowed_stages = ("input_accepted", "turn_start_unobserved") if launch["agent"] == "codex" else ("input_accepted",)
        if current != launch or info["worker"].get("stage") not in allowed_stages:
            raise ValueError("The pending role lacks accepted input or current approved options")
        recover_staged_start({"dispatchId": options.dispatch, "terminalHandle": terminal}, spec,
                             snapshot["run"], "id:" + snapshot["worktree"], launch["agent"], query,
                             role=options.role, package=entry["package"], selection=launch, reconcile=True,
                             usage_project=project, lecture=snapshot["lecture"], reconcile_attempt=pending.get("attempt"))
    if binding(project, snapshot, record, pending["package"], pending["output_paths"], query, launch=launch,
               creators=coordinators(snapshot)) != entry:
        raise ValueError("The pending role changed during Standard observation")
    if launch is not None:
        saved = standard.read_json(standard.start_path(entry["dispatch"]).read_bytes(), "role Standard start")
        entry["accepted_by"] = saved["accepted_by"]
        if "attempt" in pending:
            if (saved.get("usage", {}).get("decision", {}).get("attempt") != pending["attempt"]
                    or saved["usage"]["decision_sha256"] != pending.get("usage_sha256")):
                raise ValueError("Reconciled Standard start differs from the pending usage decision")
            entry.update(attempt=pending["attempt"], usage_sha256=pending["usage_sha256"])
    old = snapshot["roles"].get(options.role)
    if old and (entry["terminal"] == old["terminal"] or entry["process"] == old["process"]
                or entry["dispatch"] in old["dispatches"]):
        raise ValueError("Recovery did not start a fresh Standard terminal")
    snapshot["roles"][options.role] = entry
    del snapshot["pending"][options.role]
    write_registry(path, snapshot)
    return {"role": options.role, "status": "registered", **entry}


def submit_role(project, path, snapshot, options, query):
    """Submit the staged draft of a pending role tab once, through the launcher's submit-once reservation."""
    role = options.role
    pending = snapshot["pending"].get(role)
    if options.lecture != snapshot["lecture"]:
        raise ValueError("레지스트리에 작성된 작업 폴더와 다른 작업 폴더입니다. 같은 작업 폴더를 지정해 주세요.")
    entry = snapshot["roles"].get(role)
    if not pending and entry and len(entry["dispatches"]) > 1 and provider(entry) == "codex":
        # R20: a continued Codex assignment whose Enter was held back because the screen could not be confirmed.
        return {"role": role, "dispatch": entry["dispatch"], "status": submit_followup_once(project, entry, query)}
    if not pending:
        raise ValueError("이 역할에는 대기 중인 실행이 없어 보낼 초안이 없습니다. status로 상태를 확인해 주세요.")
    restore_launch(project, pending)
    if not pending.get("dispatch") or not pending.get("terminal"):
        raise ValueError("대기 항목에 배정이나 탭이 작성되어 있지 않아 보내지 않았습니다. "
                         "resolve-pending --role " + role + "으로 먼저 배정을 묶어 주세요.")
    launch = pending.get("launch")
    if not launch or launch["agent"] != "codex":
        raise ValueError("대기 중인 초안을 한 번 보내는 명령은 사용량 결정이 있는 Codex 역할 탭에만 씁니다. 보내지 않았습니다.")
    result = submit_staged(pending["dispatch"], pending["terminal"], snapshot["run"], "id:" + snapshot["worktree"],
                           "codex", query, selection=launch)
    remember(snapshot, {"role": role, "dispatch": pending["dispatch"], "terminal": pending["terminal"],
                        "run": snapshot["run"], "status": "submitted", "reason": "staged-draft-once"})
    write_registry(path, snapshot)
    return {**result, "role": role,
            "next": f"{REGISTRY_COMMAND} reconcile --role {role} --dispatch {pending['dispatch']}"}


def resolve_pending(project, path, snapshot, role, dispatch, query):
    # K-B4: every check of a named candidate happens on a working copy; a refusal leaves the registry as it was.
    snapshot = copy.deepcopy(snapshot)
    previous_dispatch = snapshot["pending"].get(role, {}).get("dispatch")
    if snapshot["pending"].get(role) and not snapshot["pending"][role].get("dispatch"):
        bind_named_candidate(project, snapshot, role, dispatch, query)
    pending = snapshot["pending"].get(role)
    if not pending or pending.get("dispatch") != dispatch:
        raise ValueError("Resolution requires the exact pending role dispatch")
    info = query("orchestration", "worker-show", "--dispatch", dispatch, "--full")
    d, w, t, resource, obs = (info[key] for key in ("dispatch", "worker", "terminal", "terminalResource", "observation"))
    terminal = d["assigneeHandle"]
    issued = query("orchestration", "dispatch-show", "--task", d["taskId"], "--preamble")
    native = issued["dispatch"]
    brief = standard.brief_binding(archive.task_spec(issued), archive.INSTRUCTION)[0]
    if (d["id"] != w["dispatchId"] or d["id"] != dispatch or d["runId"] != snapshot["run"]
            or terminal != w["agentTerminalHandle"] or terminal != t["handle"]
            or pending.get("terminal") not in (None, terminal) or t["worktreeId"] != snapshot["worktree"]
            or native["creator_handle"] not in coordinators(snapshot) or native["id"] != dispatch
            or standard.sha(brief.strip().encode("utf-8")) != pending["brief_sha256"]
            or obs.get("exactWorker") is not True):
        raise ValueError("The pending native assignment differs from this registered launch")
    terminal_closed = obs.get("status") == "exited" or resource.get("ownershipState") == resource.get("releaseState") == "released"
    settled_failure = w.get("stage") == "settled" and w.get("state") in ("failed", "stopped", "cancelled", "canceled")
    if not (terminal_closed or settled_failure):
        if previous_dispatch is None and obs.get("status") == "live":
            write_registry(path, snapshot)
            return {"role": role, "dispatch": dispatch, "terminal": terminal, "status": "bound",
                    "message": "실행 중인 배정을 대기 항목에 연결했습니다. 메인 세션에서 reconcile로 이어 가 주세요.",
                    "next": f"{REGISTRY_COMMAND} reconcile --role {role} --dispatch {dispatch}"}
        raise ValueError("Pending role is still active or its termination is unknown")
    resolution = {"role": role, "dispatch": dispatch, "terminal": terminal, "run": snapshot["run"],
                  "status": "resolved", "reason": "native-terminal-closed" if terminal_closed else "native-dispatch-failed"}
    snapshot.setdefault("resolved", []).append(resolution)
    del snapshot["pending"][role]
    write_registry(path, snapshot)
    return resolution


def status(project, snapshot, on, query):
    result = {"on": on, "run": snapshot["run"] if snapshot else None, "roles": {}}
    if snapshot and snapshot.get("resolved"):
        result["resolved"] = snapshot["resolved"]
    if snapshot and snapshot.get("history"):
        result["history"] = snapshot["history"]
    inventory = None
    if snapshot and snapshot["roles"]:
        try:
            inventory = native_inventory(project, snapshot["worktree"], query)
        except QUERY_ERRORS:
            pass
    for role in ROLES:
        entry = (snapshot or {}).get("roles", {}).get(role)
        pending = (snapshot or {}).get("pending", {}).get(role)
        row = {"status": "unregistered"}
        if entry:
            row = {"status": "unknown", **entry}
            if inventory is not None:
                try:
                    info = native_worker(project, snapshot, entry, query)
                    row["status"] = liveness(entry, info, inventory)
                    if row["status"] == "finished":
                        row["message"] = NEXT_ASSIGNMENT
                except QUERY_ERRORS:
                    pass
        if pending:
            row["pending"] = pending
        result["roles"][role] = row
    return result


def close_roles(project, path, snapshot, query, archive_root):
    if state.read_state(state.state_path(project))["on"]:
        raise ValueError("4team1set is still on. The user must switch it off before closing role tabs.")
    result = {}
    for role, entry in list(snapshot["roles"].items()):
        try:
            if role in snapshot["pending"]:
                raise ValueError("A pending replacement must be resolved first")
            stray = unregistered_followups(snapshot, entry, query)
            if stray:
                # R20: a follow-up the registry never took owns the tab. Stop it only after the registered
                # assignment's archive verifies; the archived work is kept and the unregistered one never began.
                old = query("orchestration", "worker-show", "--dispatch", entry["dispatch"], "--full")
                archive_receipt(entry, old, query, archive.assignment_archive_root(project, entry["dispatch"],
                                                                                    archive_root))
                for dispatch in stray:
                    query("orchestration", "worker-stop", "--dispatch", dispatch)
                    remember(snapshot, {"role": role, "dispatch": dispatch, "terminal": entry["terminal"],
                                        "run": snapshot["run"], "status": "stopped",
                                        "reason": "unregistered-follow-up"})
                del snapshot["roles"][role]
                write_registry(path, snapshot)
                result[role] = {"status": "closed", "terminal": entry["terminal"], "stopped": stray}
                continue
            info = native_worker(project, snapshot, entry, query)
            inventory = native_inventory(project, snapshot["worktree"], query)
            observed = liveness(entry, info, inventory)
            if observed not in ("finished", "closed"):
                raise ValueError("The registered terminal is active or its status is unverified")
            settled = settle_closed_role(project, snapshot, role, entry, info, observed, query, archive_root)
            if observed == "finished":
                if state.read_state(state.state_path(project))["on"]:
                    raise ValueError("The switch has been turned on again")
                fresh = native_worker(project, snapshot, entry, query)
                if liveness(entry, fresh, native_inventory(project, snapshot["worktree"], query)) != "finished":
                    raise ValueError("The registered terminal changed before release")
                query("orchestration", "worker-release", "--dispatch", entry["dispatch"], "--full")
                released = native_worker(project, snapshot, entry, query)
                inventory = native_inventory(project, snapshot["worktree"], query)
                if liveness(entry, released, inventory) != "closed":
                    raise ValueError("Orca has not confirmed the terminal closed")
            del snapshot["roles"][role]
            write_registry(path, snapshot)
            result[role] = {"status": "closed", "terminal": entry["terminal"]}
            if settled == "lost":
                result[role]["reason"] = LOST_REASON
        except QUERY_ERRORS as exc:
            result[role] = {"status": "kept", "reason": query_reason(exc)}
    for role in snapshot["pending"]:
        result.setdefault(role, {"status": "kept", "reason": "A launch is still unresolved"})
    return result


def real_state_guard(project, action):
    """Under the test override, never close, release or recover tabs while the project's REAL state is on."""
    if not os.environ.get(state.TEST_STATE_DIR) or action not in ("close", "recover"):
        return
    real = state.private_state_dir() / state.state_path(project).name
    try:
        on = state.read_state(real)["on"]
    except ValueError:
        on = True
    if on:
        raise ValueError("시험용 상태 폴더 설정 아래에서는 이 프로젝트의 실제 상태가 켜져 있는 동안 역할 탭을 닫거나 "
                         "놓거나 복구하지 않습니다. 시험용 설정을 지우고 메인에서 다시 실행해 주세요.")


def execute(options, project, query=orca_query, launcher=launch_role, archive_root=None):
    real_state_guard(project, options.action)
    path = registry_path(project)
    on = state.read_state(state.state_path(project))["on"]
    if options.action == "status":
        snapshot = read_registry(project)
        result = status(project, snapshot, on, query)
        excluded = usage.exclusions(project, snapshot["lecture"] if snapshot else None)
        if excluded:
            result["exclusions"] = excluded
        return result, 0
    if archive_root is None:
        archive_root = lambda: archive.vault(os.environ)
    if options.action in ("start", "recover", "next") and not on:
        raise ValueError("4team1set is off. Only a user prompt can turn it on.")
    if options.action == "adopt":
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        return adopt_registry(project, path, options, query), 0
    existing = read_registry(project)
    if options.action in ("close", "reconcile", "resolve-pending", "submit") and existing is None:
        if options.action == "close":
            return {}, 0
        raise ValueError("No pending role launch")
    run = existing["run"] if options.action in ("close", "reconcile", "resolve-pending", "submit") else options.run
    handle, worktree = coordinator(project, run, query)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with state._locked(path):
        snapshot = read_registry(project)
        if (snapshot and options.action == "start" and not snapshot["roles"] and not snapshot["pending"]):
            previous, history = snapshot.get("resolved", []), snapshot.get("history", [])
            # The history stays tied to the run it belongs to.
            history = [item if item.get("run") else {**item, "run": snapshot["run"]} for item in history]
            snapshot = create_snapshot(run, options.lecture, handle, worktree)
            snapshot["resolved"] = previous
            if history:
                snapshot["history"] = history
        if snapshot is None:
            if options.action == "close":
                return {}, 0
            if options.action != "start":
                raise ValueError("No registered role to recover")
            snapshot = create_snapshot(run, options.lecture, handle, worktree)
        if any(snapshot[key] != value for key, value in
               (("coordinator", handle), ("worktree", worktree), ("run", run))):
            raise ValueError("The registry belongs to another coordinator, workspace or run")
        if options.action == "close":
            result = close_roles(project, path, snapshot, query, archive_root)
            return result, int(any(item["status"] != "closed" for item in result.values()))
        if options.action == "reconcile":
            return reconcile_role(project, path, snapshot, options, query), 0
        if options.action == "submit":
            return submit_role(project, path, snapshot, options, query), 0
        if options.action == "resolve-pending" and options.dispatch is None:
            return find_pending_dispatch(project, path, snapshot, options.role, query), 0
        if options.action == "resolve-pending":
            return resolve_pending(project, path, snapshot, options.role, options.dispatch, query), 0
        if options.lecture != snapshot["lecture"]:
            raise ValueError("The requested work folder differs from the registered work folder")
        if options.action == "next":
            return next_role(project, path, snapshot, options, query, archive_root), 0
        return start_role(project, path, snapshot, options, query, launcher, archive_root), 0


def main():
    try:
        options = command_parser().parse_args()
        project = state.project_root(Path.cwd())
        data, code = execute(options, project)
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return code
    except QUERY_ERRORS as exc:
        print(f"4team1set role command stopped: {query_reason(exc)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
