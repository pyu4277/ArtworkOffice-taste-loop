"""Preserve per-dispatch Standard startup and replay native settings."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import four_team_state
import launch_usage


DIGEST = re.compile(r"[a-f0-9]{64}")
DISPATCH = re.compile(r"ctx_[a-zA-Z0-9_-]+")
TURN_ID = re.compile(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}")
ROLES = ("situation", "meta", "execution")
START_FILE = "standard-start.json"
SETTINGS_FILE = "standard-settings.json"
METHOD = "codex-native-footer"
CLAUDE_METHOD = "claude-native-response"
TIERS = {"codex": "default", "claude": "standard"}
EFFORTS = {"codex": frozenset(("minimal", "low", "medium", "high", "xhigh", "max", "ultra")),
           "claude": frozenset(("low", "medium", "high", "xhigh", "max"))}
ACCEPTANCE = ("orca-dispatch-effect", "native-submit-receipt")
CODEX_NATIVE_ACCEPTANCE = "codex-native-assignment-response"
MEDIA = ("issued-utf8", "cached-file-bytes")
LEGACY_POINTER = (" and verify SHA-256 ", " before acting.")
CLAUDE_POINTER = (" using the native Read tool. The managed launcher and hook check SHA-256 ",
                  " before allowing shell work.")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stamp(value):
    date = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.utcoffset() is None:
        raise ValueError("Standard evidence timestamp is missing its time zone")
    return date


def orca_stamp(value):
    """Orca's live receipts use UTC without a suffix; settled receipts can be zoned."""
    date = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return date if date.utcoffset() is not None else date.replace(tzinfo=datetime.timezone.utc)


def opening_time(dispatch):
    """The native dispatch is created even while its first input is pending."""
    return int(orca_stamp(dispatch.get("createdAt") or dispatch["dispatchedAt"]).timestamp() * 1000)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def validate_model(model):
    if (not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./_-]*", model)
            or re.search(r"(?:^|[./_-])(?:fast|ultrafast|priority)(?:$|[./_-])", model, re.I)):
        raise ValueError("Specify a plain provider model ID without accelerated service")
    return model


def launch_plan(value):
    if (not isinstance(value, dict) or set(value) != {"work_level", "providers"}
            or not isinstance(value["work_level"], str) or not value["work_level"].strip()
            or not isinstance(value["providers"], dict) or value["providers"].keys() != TIERS.keys()):
        raise ValueError("A launch plan needs a work level and both provider options")
    for agent, pair in value["providers"].items():
        if (not isinstance(pair, dict) or not {"model", "effort"} <= pair.keys()
                or pair.keys() - {"model", "effort", "native_model"}
                or pair["effort"] not in EFFORTS[agent]):
            raise ValueError(f"Invalid approved model or effort for {agent}")
        validate_model(pair["model"])
        if "native_model" in pair:
            validate_model(pair["native_model"])
    return value


def select_launch(agent, model=None, effort=None, *, plan=None):
    """Bind the explicit coordinator choice to approved options before checking locks."""
    if agent not in TIERS:
        raise ValueError(f"No verified Standard-only launch adapter for {agent}")
    selected = {"agent": agent, "model": model, "effort": effort}
    if plan is not None:
        approved = launch_plan(plan)["providers"][agent]
        if any(selected[key] is not None and selected[key] != approved[key] for key in ("model", "effort")):
            raise ValueError("Requested model or effort differs from the approved launch plan")
        selected.update(approved, work_level=plan["work_level"])
    if selected["model"] is not None:
        validate_model(selected["model"])
    if selected["effort"] is not None and (not selected["model"] or selected["effort"] not in EFFORTS[agent]):
        raise ValueError(f"Unsupported model or reasoning effort for {agent}")
    if agent == "claude" and (not selected["model"] or not selected["effort"]):
        raise ValueError("Claude requires an explicit approved model and reasoning effort")
    return selected


def claude_config_roots(env):
    roots = {Path.home() / ".claude"}
    if env.get("APPDATA"):
        roots.update((Path(env["APPDATA"]) / "orca/claude-profiles").glob("*/home"))
    roots.update(Path(env[k]) for k in ("CLAUDE_CONFIG_DIR", "ORCA_CLAUDE_CONFIG_DIR") if env.get(k))
    return {p.resolve() for p in roots}


def start_path(dispatch, env=None, root=None):
    if not DISPATCH.fullmatch(dispatch):
        raise ValueError("Invalid Standard evidence dispatch ID")
    env = os.environ if env is None else env
    if root is None:
        override = env.get(four_team_state.TEST_STATE_DIR)
        if override:
            directory = Path(override).resolve(strict=True)
            if not directory.is_dir() or Path(tempfile.gettempdir()).resolve() not in directory.parents:
                raise ValueError("Standard evidence test override must be inside the system temporary directory")
            root = directory / "standard-starts"
        else:
            root = Path.home().resolve() / ".cache" / "artworkoffice" / "standard-starts"
    path = root / (dispatch + ".json")
    if path.resolve() != path:
        raise ValueError("Standard evidence path must not be redirected")
    return path


def brief_binding(spec, lifecycle):
    """Distinguish the issued text from the raw contents of a cached brief."""
    if not spec.startswith(lifecycle):
        raise ValueError("Standard startup requires a managed brief")
    normalized = spec.encode("utf-8")
    issued = sha(normalized)
    prefix = lifecycle + "ArtworkOffice file assignment. "
    if not spec.startswith(prefix):
        return spec, "", {"issued_sha256": issued, "brief_sha256": issued,
                           "brief_kind": "issued-utf8"}
    pointer = spec.removesuffix(" " + launch_usage.MARKER)
    match = None
    for before, after in (LEGACY_POINTER, CLAUDE_POINTER):
        match = re.fullmatch(r"Read the complete UTF-8 brief at (.+?)" + re.escape(before) + r"([a-f0-9]{64})"
                             + re.escape(after) + r" Follow that file, including the archive instructions\. "
                             r"Resolve brief-relative paths against (.+)\.", pointer[len(prefix):])
        if match:
            break
    if not match:
        raise ValueError("Malformed ArtworkOffice assignment pointer")
    location = Path.home() / ".cache/artworkoffice/worker-briefs" / (match[2] + ".txt")
    if Path(match[1]) != location or location.resolve() != location:
        raise ValueError("Invalid brief cache location")
    data = location.read_bytes()
    if sha(data) != match[2]:
        raise ValueError("Assigned brief digest mismatch")
    return (data.decode("utf-8-sig").replace(chr(13) + chr(10), chr(10)), match[3],
            {"issued_sha256": issued, "brief_sha256": match[2], "brief_kind": "cached-file-bytes"})


def identity(d, w, creator, provider, digests):
    launch = (w.get("startOptions") or {}).get("launch") or {}
    effective = launch.get("effective") or {}
    if (provider not in TIERS or effective.get("agent") != provider
            or any(effective.get(key) not in (None, "standard", "default") for key in ("serviceTier", "tier"))
            or any(options.get(key) not in (None, "standard", "default")
                   for options in (effective, launch.get("requested") or {}) for key in ("speed", "service_tier"))
            or any(options.get(key) not in (None, False)
                   for options in (effective, launch.get("requested") or {})
                   for key in ("fast", "fastMode", "fast_mode", "ultrafastMode", "ultrafast_mode"))
            or not isinstance(effective.get("model"), str)
            or not isinstance(effective.get("effort"), str)):
        raise ValueError("Orca model, effort or native Standard tier differs")
    return {"dispatch": d["id"], "task": d["taskId"], "run": d["runId"],
            "terminal": d["assigneeHandle"], "creator": creator, "provider": provider,
            "process_sha256": sha(d["processIncarnation"].encode("utf-8")),
            "workspace_sha256": sha(w["worktreeId"].encode("utf-8")),
            "model": effective["model"], "effort": effective["effort"], **digests}


def terminal_provider(terminal, worker, observation, *, legacy=False):
    reported = terminal.get("agentIdentity")
    if observation.get("status") != "exited":
        return reported
    launch = (worker.get("startOptions") or {}).get("launch") or {}
    effective = (launch.get("effective") or {}).get("agent")
    requested = (launch.get("requested") or {}).get("agent")
    if (effective not in TIERS or reported not in (None, effective)
            or requested not in ((None, effective) if legacy else (effective,))):
        raise ValueError("Exited Orca terminal does not have matching provider launch records")
    return effective


def verify_start(value, expected, *, ended=None, required_usage=False):
    extra = {"version", "method", "verdict", "role", "package", "observed_at", "accepted_by"}
    provider = expected["provider"]
    method = METHOD if provider == "codex" else CLAUDE_METHOD if provider == "claude" else None
    native_codex = isinstance(value, dict) and value.get("accepted_by") == CODEX_NATIVE_ACCEPTANCE
    if provider == "claude" or native_codex:
        extra |= {"session", "first_response_sha256"}
    if isinstance(value, dict) and "launch" in value:
        extra.add("launch")
    usage_version = isinstance(value, dict) and value.get("version") == 2
    if usage_version:
        extra.add("usage")
    if (not isinstance(value, dict) or value.keys() != expected.keys() | extra
            or any(value.get(key) != item for key, item in expected.items())
            or type(value.get("version")) is not int or value["version"] not in (1, 2)
            or required_usage and not usage_version
            or method is None or value["method"] != method or value["verdict"] != "standard"
            or value["accepted_by"] not in ((*ACCEPTANCE, CODEX_NATIVE_ACCEPTANCE) if provider == "codex" else ACCEPTANCE)
            or value["brief_kind"] not in MEDIA
            or value["role"] not in (*ROLES, None)
            or (value["package"] is not None and not re.fullmatch(r"W[0-9]+(?:-[a-zA-Z0-9-]+)?", value["package"]))):
        raise ValueError("Managed Standard start evidence differs from the assignment")
    if provider == "claude" and (value["accepted_by"] != ACCEPTANCE[0]
            or not TURN_ID.fullmatch(value["session"]) or not DIGEST.fullmatch(value["first_response_sha256"])):
        raise ValueError("Missing verified Claude startup response or Orca acceptance")
    if native_codex and (not TURN_ID.fullmatch(value["session"]) or not DIGEST.fullmatch(value["first_response_sha256"])):
        raise ValueError("Missing verified Codex native assignment response")
    if "launch" in value:
        launch = value["launch"]
        if (not isinstance(launch, dict) or launch.keys() - {"agent", "model", "effort", "native_model", "work_level"}
                or not isinstance(launch.get("work_level"), str) or not launch["work_level"].strip()
                or launch.get("agent") != provider or launch.get("model") != expected["model"]
                or launch.get("effort") != expected["effort"] or launch["effort"] not in EFFORTS[provider]):
            raise ValueError("Recorded launch options differ from the assignment")
        validate_model(launch.get("native_model", launch["model"]))
    if usage_version:
        proof = value["usage"]
        decision = proof.get("decision") if isinstance(proof, dict) else None
        fixture = isinstance(decision, dict) and decision.get("source") == launch_usage.FIXTURE
        if fixture:
            launch_usage.fixture_root(os.environ)
        selected = launch_usage.verify_proof(proof, expected, allow_fixture=fixture)
        scope = proof["decision"]["scope"]
        if (selected != value.get("launch") or scope["role"] != value["role"]
                or scope["package"] != value["package"]):
            raise ValueError("Usage evidence differs from the approved Standard start")
    observed = stamp(value["observed_at"])
    if ended is not None and observed > stamp(ended):
        raise ValueError("Managed Standard observation is later than completion")
    return value


def read_json(data, label):
    row = json.loads(data)
    if not isinstance(row, dict) or encoded(row) != data:
        raise ValueError(f"Invalid {label} evidence bytes")
    return row


def speed_like(options, prefix=""):
    """Speed-like fields at every depth (X13); a nested field is named by its dotted path, top-level keys as before."""
    found = {}
    for key, value in options.items() if isinstance(options, dict) else ():
        name = prefix + str(key)
        if any(word in str(key).lower() for word in ("speed", "tier", "fast")):
            found[name] = value
        # X13: arrays inside arrays are walked too, in order.
        children = [value]
        while children:
            child = children.pop(0)
            if isinstance(child, list):
                children[:0] = child
            elif isinstance(child, dict):
                found.update(speed_like(child, name + "."))
    return found


def native_event(row, raw):
    """Project a native Codex record without including message or tool content."""
    payload = row.get("payload") or {}
    options = {}
    if row.get("type") == "turn_context":
        fields = dict(kind="context", turn=payload.get("turn_id"),
                      model=payload.get("model"), effort=payload.get("effort"))
        options = payload
    elif row.get("type") == "event_msg" and payload.get("type") in ("task_started", "task_complete"):
        fields = dict(kind=payload["type"], turn=payload.get("turn_id"))
    elif row.get("type") == "event_msg" and payload.get("type") == "thread_settings_applied":
        settings = payload.get("thread_settings") or {}
        fields = dict(kind="settings", thread=payload.get("thread_id"), model=settings.get("model"),
                      effort=settings.get("reasoning_effort"), tier=settings.get("service_tier"))
        options = {key: value for key, value in settings.items() if key != "service_tier"}
    else:
        return None
    speed_options = speed_like(options)
    if speed_options:
        fields["speed_options"] = speed_options
    return dict(fields, at=row.get("timestamp"), source_sha256=sha(raw))


def native_refresh(compacted, raw, following):
    """Recognize the measured four consecutive records emitted by Codex compaction."""
    if len(following) != 3:
        return None
    payload = compacted.get("payload") or {}
    window = payload.get("window_id")
    number = payload.get("window_number")
    if not isinstance(window, str) or not TURN_ID.fullmatch(window) or type(number) is not int or number < 1:
        return None
    world, context, settings = map(json.loads, following)
    state = world.get("payload") or {}
    if world.get("type") != "world_state" or state.get("full") is not True or not isinstance(state.get("state"), dict):
        return None
    context = native_event(context, following[1])
    settings = native_event(settings, following[2])
    if not context or context["kind"] != "context" or not settings or settings["kind"] != "settings":
        return None
    return dict(kind="refresh", window=window.lower(), at=compacted.get("timestamp"), source_sha256=sha(raw),
                world_at=world.get("timestamp"), world_sha256=sha(following[0]), context=context, settings=settings)


def native_events(data):
    """Read turn settings and any complete, adjacent native compaction refresh."""
    lines = data.splitlines(keepends=True)
    next_index = 0
    for index, raw in enumerate(lines):
        if index < next_index:
            continue
        row = json.loads(raw)
        if row.get("type") == "compacted":
            event = native_refresh(row, raw, lines[index + 1:index + 4])
            if event is not None:
                yield event
                next_index = index + 4
        else:
            event = native_event(row, raw)
            if event is not None:
                yield event


def apply_codex_refresh(current, event, refreshed_windows):
    error = "Duplicate or misplaced native Codex settings"
    if current is None or not {"context", "settings"} <= current.keys():
        raise ValueError(error)
    if event["window"] in refreshed_windows:
        raise ValueError(error)
    for kind in ("context", "settings"):
        original, repeated = current[kind], event[kind]
        ignored = {"at", "source_sha256"}
        if encoded({key: value for key, value in original.items() if key not in ignored}) != encoded(
                {key: value for key, value in repeated.items() if key not in ignored}):
            raise ValueError(error)
    timestamps = [max(stamp(current[kind]["at"]) for kind in ("context", "settings")),
                  stamp(event["at"]), stamp(event["world_at"]),
                  stamp(event["context"]["at"]), stamp(event["settings"]["at"])]
    if timestamps != sorted(timestamps):
        raise ValueError(error)
    refreshed_windows.add(event["window"])
    current.setdefault("refreshes", []).append(event)


def initial_events(raw, data, session):
    if not data or not raw.endswith(data):
        raise ValueError("Standard settings must be read from the same transcript snapshot")
    metadata = json.loads(raw.splitlines()[0])
    if metadata["type"] != "session_meta" or metadata["payload"]["id"] != session:
        raise ValueError("Standard settings belong to a different Codex thread")
    prefix = []
    for event in native_events(raw[:-len(data)]):
        if event["kind"] == "task_complete":
            prefix.clear()
        else:
            prefix.append(event)
    return prefix


# Speed-like fields (other than service_tier) that real Standard Codex turns were observed to hold, key -> values.
# Measured on 2026-11-29: none in the 12 archived settings records of this job and none in the W03-h and W03-j
# field reports, so the set is empty. The value a fast turn records has never been observed.
OBSERVED_STANDARD_SPEED_FIELDS = {}


def held_speed_field(event):
    """Hold a turn whose speed-like field is outside what real Standard turns held; name the field only."""
    for row in (event, *(event.get(key) for key in ("context", "settings"))):
        for key, value in ((row or {}).get("speed_options") or {}).items() if isinstance(row, dict) else ():
            allowed = OBSERVED_STANDARD_SPEED_FIELDS.get(key)
            if allowed is None or value not in allowed:
                name = key if isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", key) else "(읽을 수 없는 이름)"
                raise ValueError(f"Codex 턴의 속도 관련 필드 {name}가 보통 속도 턴에서 관찰된 모양이 아닙니다. "
                                 "보통 속도를 증명할 수 없어 완료 보관을 보류합니다.")


def turn_settings(prelude, conversation, session, start):
    """Validate every native turn within the exact archived assignment suffix."""
    if not TURN_ID.fullmatch(session) or not isinstance(prelude, list) or len(prelude) != 3:
        raise ValueError("Missing native Standard settings for the assignment's first turn")
    first_user = json.loads(conversation.splitlines()[0])
    if (first_user.get("type") != "response_item" or first_user["payload"].get("role") != "user"
            or any(stamp(row["at"]) > stamp(first_user["timestamp"]) for row in prelude)):
        raise ValueError("First-turn settings are outside the archived assignment boundary")
    turns, seen, pending = [], set(), {}
    refreshed_windows = set()
    current = None

    def commit(turn):
        if set(turn) - {"refreshes"} != {"task_started", "context", "settings"}:
            raise ValueError("A Codex turn is missing its native Standard settings or context")
        opened, context, settings = (turn[key] for key in ("task_started", "context", "settings"))
        if (context["turn"] != opened["turn"] or settings["thread"] != session
                or stamp(context["at"]) < stamp(opened["at"])
                or any(row["model"] != start.get("launch", {}).get("native_model", start["model"]) or row["effort"] != start["effort"]
                       for row in (context, settings))
                or settings["tier"] != "default"):
            raise ValueError("Codex turn model, effort, thread or Standard service tier differs")
        turns.append(turn)

    for event in (*prelude, *native_events(conversation)):
        kind = event["kind"]
        if not DIGEST.fullmatch(event["source_sha256"]):
            raise ValueError("Invalid native Standard source digest")
        held_speed_field(event)
        if kind == "task_started":
            if current is not None or not TURN_ID.fullmatch(event["turn"]) or event["turn"] in seen:
                raise ValueError("Overlapping or repeated native Codex turn")
            seen.add(event["turn"])
            current = {**pending, kind: event}
            pending = {}
        elif kind == "task_complete":
            if current is None or event["turn"] != current["task_started"]["turn"]:
                raise ValueError("Unexpected completion outside the native Codex turn")
            commit(current)
            current = None
        elif kind == "refresh":
            apply_codex_refresh(current, event, refreshed_windows)
        else:
            target = pending if current is None else current
            if kind not in ("context", "settings") or kind in target or (kind == "context" and current is None):
                raise ValueError("Duplicate or misplaced native Codex settings")
            target[kind] = event
    if current is not None:
        commit(current)
    if pending or not turns:
        raise ValueError("Missing native context for a Codex settings record")
    return turns


def build_settings(raw, conversation, session, start):
    if start["provider"] == "claude":
        if not conversation or not raw.endswith(conversation):
            raise ValueError("Standard settings must be read from the same transcript snapshot")
        return claude_settings(conversation, session, start)
    prelude = initial_events(raw, conversation, session)
    verify_codex_acceptance(conversation, session, start)
    return {"version": 1, "session": session, "dispatch": start["dispatch"],
            "prelude": prelude, "turns": turn_settings(prelude, conversation, session, start)}


def codex_first_response(conversation):
    for raw in conversation.splitlines(keepends=True)[1:]:
        row = json.loads(raw)
        if row.get("type") != "response_item":
            continue
        payload = row["payload"]
        if payload.get("role") == "user":
            break
        if payload.get("role") == "assistant" or payload.get("type") in ("function_call", "custom_tool_call"):
            stamp(row["timestamp"])
            return {"at": row["timestamp"], "source_sha256": sha(raw)}
    raise FileNotFoundError("Codex has not recorded a native response to the assigned user turn")


def verify_codex_acceptance(conversation, session, start):
    if start.get("accepted_by") == CODEX_NATIVE_ACCEPTANCE and (session != start["session"]
            or codex_first_response(conversation)["source_sha256"] != start["first_response_sha256"]):
        raise ValueError("Codex staged acceptance differs from the archived user turn or response")


def claude_responses(conversation, session, model, effort, native_model=None):
    if not TURN_ID.fullmatch(session):
        raise ValueError("Invalid Claude session ID")
    first = True
    for raw in conversation.splitlines(keepends=True):
        row = json.loads(raw)
        if ((row.get("type") in ("assistant", "user") and row.get("sessionId") != session)
                or row.get("sessionId", session) != session):
            raise ValueError("Foreign or missing Claude session on a transcript record")
        if first and row.get("type") != "user":
            raise ValueError("Claude settings are outside the archived assignment boundary")
        first = False
        if row.get("type") != "assistant":
            continue
        message = row.get("message") or {}
        usage = message.get("usage") or {}
        # This is Claude's explicit internal error model, with no service usage.
        if (message.get("model") == "<synthetic>" and row.get("isApiErrorMessage") is True
                and not (usage.keys() & {"speed", "service_tier"})):
            continue
        if (message.get("model") != (native_model or model) or row.get("requestedModel", model) != model
                or row.get("effort") != effort or row.get("perTurnEffort") != effort
                or usage.get("speed") != "standard" or usage.get("service_tier") != "standard"):
            raise ValueError("Claude response model, effort or native Standard service differs")
        stamp(row["timestamp"])
        yield {"model": message["model"], "effort": row["effort"], "per_turn_effort": row["perTurnEffort"],
               "speed": usage["speed"], "tier": usage["service_tier"], "at": row["timestamp"],
               "source_sha256": sha(raw)}


def claude_settings(conversation, session, start):
    rows = list(claude_responses(conversation, session, start["model"], start["effort"],
                                 start.get("launch", {}).get("native_model")))
    if session != start["session"] or not rows or rows[0]["source_sha256"] != start["first_response_sha256"]:
        raise ValueError("Claude startup response differs from the native assignment transcript")
    return {"version": 1, "session": session, "dispatch": start["dispatch"], "responses": rows}


def archive_folder(root, dispatch):
    if not DISPATCH.fullmatch(dispatch):
        raise ValueError("Invalid Standard archive dispatch ID")
    folder = root / "000_Raw" / "ArtworkOffice" / dispatch
    if root not in folder.resolve().parents or folder.resolve() != folder:
        raise ValueError("Standard archive escapes the wiki")
    return folder


def validate_archive(root, receipt, expected, *, ended=None, live=False, required_usage=False):
    folder = archive_folder(root, expected["dispatch"])
    files = {name: folder / name for name in (START_FILE, SETTINGS_FILE, "conversation.jsonl")}
    if any(path.resolve() != path for path in files.values()):
        raise ValueError("Standard archive contains a redirected file")
    start_bytes, settings_bytes, conversation = (path.read_bytes() for path in files.values())
    if (sha(start_bytes) != receipt.get("standardStartSha256")
            or sha(settings_bytes) != receipt.get("standardSettingsSha256")
            or sha(conversation) != receipt.get("sha256") or len(conversation) != receipt.get("bytes")):
        raise ValueError("Archived Standard start, settings or transcript bytes differ")
    if live and start_path(expected["dispatch"]).read_bytes() != start_bytes:
        raise ValueError("Launcher evidence differs from the archived Standard start")
    start = verify_start(read_json(start_bytes, "Standard start"), expected, ended=ended,
                         required_usage=required_usage or "usageDecisionSha256" in receipt)
    if start["version"] == 2:
        usage_file = folder / "usage-decision.json"
        if (usage_file.resolve() != usage_file or usage_file.read_bytes() != launch_usage.encoded(start["usage"])
                or launch_usage.digest(start["usage"]) != receipt.get("usageDecisionSha256")):
            raise ValueError("Archived usage decision differs from the Standard start and completion")
        if start["usage"]["decision"]["source"] == launch_usage.FIXTURE and root != launch_usage.fixture_root(os.environ) / "wiki":
            raise ValueError("Synthetic usage completion does not belong to its isolated wiki")
    settings = read_json(settings_bytes, "Standard settings")
    session = receipt["session"]
    if expected["provider"] == "claude":
        if settings != claude_settings(conversation, session, start):
            raise ValueError("Archived Claude settings differ from the native assignment transcript")
        return start, settings
    verify_codex_acceptance(conversation, session, start)
    replay = turn_settings(settings["prelude"], conversation, session, start)
    if settings != {"version": 1, "session": session, "dispatch": start["dispatch"],
                    "prelude": settings["prelude"], "turns": replay}:
        raise ValueError("Archived Codex settings differ from the native assignment transcript")
    return start, settings
