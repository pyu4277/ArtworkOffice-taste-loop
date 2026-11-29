"""Read, compare and preserve Orca quota decisions for fresh local launches."""

import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import uuid

import four_team_state as state


AGENTS = ("claude", "codex")
GENERAL = ("session", "weekly", "monthly")
POLICY = Path(__file__).with_name("usage_window_families.json")
EXCLUSION_CODES = Path(__file__).with_name("usage_exclusion_codes.json")
USAGE_FIXTURE = "ARTWORKOFFICE_USAGE_TEST_FILE"
VERSION = 1
MAX_AGE_MS = 360_000
MAX_FUTURE_MS = 60_000
LOOKUP_BUDGET = 12
LOOKUP_TIMEOUT = 5
MAX_LOOKUPS = 2
SOURCE = "orca-local"
FIXTURE = "isolated-fixture"
MARKER = "ArtworkOffice usage evidence v1 is required for this opening."
ATTEMPT = re.compile(r"[a-f0-9]{32}")
KNOWN_WINDOW = re.compile(r"[A-Za-z][A-Za-z0-9]{0,63}")
UNKNOWN_WINDOW = re.compile(r"unknown-[a-f0-9]{64}")
FAILURES = frozenset(("command_failed", "timed_out", "invalid_listing", "missing_provider",
                      "provider_unavailable", "provider_error", "profile_mismatch", "invalid_read_time"))


def now_ms():
    return time.time_ns() // 1_000_000


def encoded(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def new_attempt():
    return uuid.uuid4().hex


def timestamp(value):
    return type(value) is int and 0 < value <= 253_402_300_799_999


def percent(value):
    return type(value) in (int, float) and 0 <= value <= 100 and math.isfinite(value)


def minutes(value):
    return type(value) is int and 0 < value <= 10_000_000


def family_map(value):
    if not isinstance(value, dict) or value.keys() != set(AGENTS):
        raise ValueError("Invalid usage window family policy")
    for table in value.values():
        if not isinstance(table, dict) or any(
                not KNOWN_WINDOW.fullmatch(name) or name in GENERAL
                or not isinstance(family, str) or not re.fullmatch(r"[a-z0-9]+", family)
                for name, family in table.items()):
            raise ValueError("Invalid usage window family rule")
    return value


def policy():
    data = json.loads(POLICY.read_bytes())
    if (not isinstance(data, dict) or data.get("version") != VERSION
            or data.keys() != {"version", "families", "basis"}):
        raise ValueError("Unsupported usage window family policy")
    return family_map(data["families"])


def fixture_root(env):
    override, wiki = env.get(state.TEST_STATE_DIR), env.get("ARTWORKOFFICE_WIKI_ROOT")
    if not override or not wiki:
        raise ValueError("Synthetic usage needs an isolated state directory and wiki")
    root = Path(override).resolve(strict=True)
    vault = (root / "wiki").resolve(strict=True)
    if (not root.is_dir() or Path(tempfile.gettempdir()).resolve() not in root.parents
            or vault != root / "wiki" or Path(wiki).resolve(strict=True) != vault
            or not (vault / "000_Raw").is_dir()):
        raise ValueError("Synthetic usage can only use the wiki in its isolated test directory")
    return root


def usage_source(env):
    if not env.get(USAGE_FIXTURE):
        return SOURCE, None
    root = fixture_root(env)
    path = Path(env[USAGE_FIXTURE]).resolve(strict=True)
    if root not in path.parents or not path.is_file():
        raise ValueError("Synthetic usage input must be a file in its isolated test directory")
    return FIXTURE, path


def object_or_empty(value):
    return value if isinstance(value, dict) else {}


def profile_matches(result, limits, agent, entry):
    active = object_or_empty(result.get(agent))
    metadata = object_or_empty(entry.get("usageMetadata"))
    reading = object_or_empty(metadata.get("readingAccount"))
    target = object_or_empty(limits.get(agent + "Target"))
    active_id, read_id = active.get("activeAccountId"), reading.get("accountId")
    if (isinstance(active_id, str) and active_id and isinstance(read_id, str) and read_id
            and active_id != read_id):
        return False
    return all(key not in reading or key not in target or reading[key] == target[key]
               for key in ("runtime", "wslDistro"))


def window_name(name, known):
    if name in known:
        return name
    return "unknown-" + hashlib.sha256(name.encode("utf-8", errors="surrogatepass")).hexdigest()


def summarize(result, limits, agent, families):
    entry = limits.get(agent)
    if not isinstance(entry, dict):
        return unavailable("missing_provider")
    read_at = entry.get("updatedAt")
    read_at = read_at if timestamp(read_at) else None
    known = {*GENERAL, *families[agent]}
    windows = []
    for name, value in entry.items():
        if value is None:
            continue
        fields = object_or_empty(value)
        if name not in known and not {"usedPercent", "windowMinutes", "resetsAt"} & fields.keys():
            continue
        usage, length, reset = (fields.get(key) for key in ("usedPercent", "windowMinutes", "resetsAt"))
        windows.append({"name": window_name(name, known),
                        "used": usage if percent(usage) else None,
                        "minutes": length if minutes(length) else None,
                        "reset_at_ms": reset if timestamp(reset) else None})
    if not profile_matches(result, limits, agent, entry):
        failure = "profile_mismatch"
    elif entry.get("status") == "unavailable":
        failure = "provider_unavailable"
    elif entry.get("status") != "ok" or entry.get("error") not in (None, ""):
        failure = "provider_error"
    elif read_at is None:
        failure = "invalid_read_time"
    else:
        failure = None
    return {"read_at_ms": read_at, "failure": failure, "windows": sorted(windows, key=lambda row: row["name"])}


def unavailable(reason):
    return {"read_at_ms": None, "failure": reason, "windows": []}


def project_listing(raw, families):
    try:
        envelope = object_or_empty(json.loads(raw))
        result = object_or_empty(envelope.get("result"))
        limits = result.get("rateLimits")
        if envelope.get("ok") is True and isinstance(limits, dict):
            return {agent: summarize(result, limits, agent, families) for agent in AGENTS}
    except (UnicodeError, ValueError, TypeError, RecursionError):
        pass
    return {agent: unavailable("invalid_listing") for agent in AGENTS}


def fetch(timeout, fixture, env, run=None):
    """The raw account listing bytes, or the failure code of the lookup."""
    try:
        if fixture is not None:
            return fixture.read_bytes()
        local_env = {key: value for key, value in env.items()
                     if key not in {"ORCA_ENVIRONMENT", "ORCA_PAIRING_CODE"}}
        completed = (run or subprocess.run)(["orca", "account", "list", "--json"], env=local_env,
                                            capture_output=True, timeout=timeout)
        return "command_failed" if completed.returncode else completed.stdout
    except subprocess.TimeoutExpired:
        return "timed_out"
    except (OSError, ValueError):
        return "command_failed"


# K-6: the active account of each program at the last lookup, kept in this process's memory only. It is never
# written anywhere (no identifier, no digest of one): after the opening only same, changed or unverified is stored.
LAST_ACCOUNTS = {}


def account_ids(raw):
    try:
        result = object_or_empty(object_or_empty(json.loads(raw)).get("result"))
    except (UnicodeError, ValueError, TypeError, RecursionError):
        return {}
    ids = {agent: object_or_empty(result.get(agent)).get("activeAccountId") for agent in AGENTS}
    return {agent: value for agent, value in ids.items() if isinstance(value, str) and value}


def reading_accounts(raw):
    """K-6: the active account of a program counts only when its usage reading names that same account; a reading
    that does not carry its reading account cannot show whose usage it is, so the opening is recorded unverified."""
    try:
        limits = object_or_empty(object_or_empty(object_or_empty(json.loads(raw)).get("result")).get("rateLimits"))
    except (UnicodeError, ValueError, TypeError, RecursionError):
        return {}
    result = {}
    for agent, active in account_ids(raw).items():
        metadata = object_or_empty(object_or_empty(limits.get(agent)).get("usageMetadata"))
        if object_or_empty(metadata.get("readingAccount")).get("accountId") == active:
            result[agent] = active
    return result


def account_lookup(timeout, fixture, env, run=None):
    raw = fetch(timeout, fixture, env, run)
    return {} if isinstance(raw, str) else account_ids(raw)


def lookup(timeout, families, fixture, env, run=None):
    raw = fetch(timeout, fixture, env, run)
    if isinstance(raw, str):
        return {agent: unavailable(raw) for agent in AGENTS}
    LAST_ACCOUNTS.update(reading_accounts(raw))
    return project_listing(raw, families)


def candidate(reading, table, model, at):
    read_at = reading["read_at_ms"]
    age = at - read_at if read_at is not None else None
    failure = reading["failure"]
    windows = []
    for row in reading["windows"]:
        name = row["name"]
        if name in GENERAL:
            applies, scope = True, "general"
        elif name in table:
            applies = table[name] in re.split(r"[^a-z0-9]+", model.lower())
            scope = "model_family"
        else:
            applies, scope = True, "unmapped_applies_to_all"
        windows.append({**row, "applies": applies, "scope": scope,
                        "remaining": None if row["used"] is None else 100 - row["used"]})
    applicable = [window for window in windows if window["applies"]]
    if failure is None:
        if age > MAX_AGE_MS:
            failure = "stale"
        elif age < -MAX_FUTURE_MS:
            failure = "future_read_time"
        elif not applicable:
            failure = "no_applicable_window"
        elif any(row["remaining"] is None for row in applicable):
            failure = "invalid_usage"
    result = {"read_at_ms": read_at, "age_ms": age, "failure": failure, "windows": windows,
              "status": "unreadable", "remaining": None, "limiting_reset_at_ms": None,
              "general_remaining": None}
    if failure is not None:
        return result
    remaining = min(row["remaining"] for row in applicable)
    limiting = [row["reset_at_ms"] for row in applicable
                if row["remaining"] == remaining and row["reset_at_ms"] is not None and row["reset_at_ms"] > at]
    general = [row for row in applicable if row["name"] in GENERAL and row["minutes"] is not None]
    longest = max(general, key=lambda row: (row["minutes"], GENERAL.index(row["name"])), default=None)
    return {**result, "status": "available" if remaining > 0 else "exhausted", "remaining": remaining,
            "limiting_reset_at_ms": min(limiting, default=None),
            "general_remaining": longest["remaining"] if longest is not None else None}


def evaluate(readings, families, plan, at):
    return {agent: candidate(readings[agent], families[agent],
                             plan["providers"][agent].get("native_model", plan["providers"][agent]["model"]), at)
            for agent in AGENTS}


def exclusion_codes():
    """The closed table of exclusion codes and their fixed descriptions (decision E9)."""
    data = json.loads(EXCLUSION_CODES.read_bytes())
    codes = data.get("codes") if isinstance(data, dict) else None
    if (not isinstance(data, dict) or data.get("version") != 1 or data.keys() != {"version", "basis", "codes"}
            or not isinstance(codes, dict) or not codes
            or not all(isinstance(code, str) and re.fullmatch(r"[a-z][a-z0-9_-]{1,31}", code)
                       and isinstance(text, str) and text.strip() for code, text in codes.items())):
        raise ValueError("Invalid exclusion code table")
    return codes


def new_exclusion(agent, code, reason=None):
    """The main session's exclusion of one program: a code of the closed table; a free note is not stored."""
    if reason:
        raise ValueError("자유 사유는 저장하지 않습니다. --exclude-reason 없이 정해진 제외 코드(--exclude-code)만 지정해 주세요.")
    codes = exclusion_codes()
    if agent not in AGENTS or code not in codes:
        raise ValueError("제외에는 프로그램 하나와 정해진 제외 코드가 필요합니다. 쓸 수 있는 코드: " + ", ".join(sorted(codes)))
    return {"agent": agent, "code": code, "description": codes[code]}


def exclusion(value):
    """Validate a stored exclusion: a code with its fixed description, or the free reason of an older decision."""
    if value is None:
        return None
    if isinstance(value, dict) and value.keys() == {"agent", "code", "description"}:
        codes = exclusion_codes()
        # K-8: the code must be in the table (an unknown code never matches by an empty description).
        if value["agent"] not in AGENTS or value["code"] not in codes or codes[value["code"]] != value["description"]:
            raise ValueError("Exclusion needs one provider and a code of the closed table with its fixed description")
        return value
    # Decisions written before the closed table (R02 E9) keep verifying with their free reason.
    if (not isinstance(value, dict) or value.keys() != {"agent", "code", "reason"}
            or value["agent"] not in AGENTS or not isinstance(value["code"], str)
            or not re.fullmatch(r"[a-z][a-z0-9_-]{1,31}", value["code"])
            or not isinstance(value["reason"], str) or not value["reason"].strip()
            or len(value["reason"]) > 500 or not value["reason"].isprintable()
            or re.search(r"[\w.+-]+@[\w.-]+", value["reason"])):
        raise ValueError("Exclusion needs one provider, a short reason code and a non-private reason")
    return value


def choose(candidates, excluded=None):
    eligible = [a for a in AGENTS if excluded is None or a != excluded["agent"]]
    ready = [a for a in eligible if candidates[a]["status"] == "available"]
    if len(ready) == 1:
        return {"agent": ready[0], "reason": "coordinator_exclusion" if excluded else "only_available",
                "retry_at_ms": None}
    if not ready:
        statuses = {candidates[a]["status"] for a in eligible}
        resets = [candidates[a]["limiting_reset_at_ms"] for a in eligible
                  if candidates[a]["limiting_reset_at_ms"] is not None]
        reason = "no_reading" if statuses == {"unreadable"} else (
            "quota_exhausted" if statuses == {"exhausted"} else "unreadable_and_exhausted")
        return {"agent": None, "reason": reason, "retry_at_ms": min(resets, default=None)}
    for key, reason, order in (
            ("remaining", "higher_remaining", max),
            ("limiting_reset_at_ms", "earlier_limiting_reset", min),
            ("general_remaining", "higher_longest_general", max)):
        first, second = (candidates[a][key] for a in AGENTS)
        if first is not None and second is not None and first != second:
            return {"agent": order(AGENTS, key=lambda a: candidates[a][key]), "reason": reason, "retry_at_ms": None}
    return {"agent": AGENTS[0], "reason": "provider_order", "retry_at_ms": None}


UNUSABLE = {"no_applicable_window", "invalid_usage"}


def kept(previous, fresh, judged=None):
    """Keep an earlier valid reading when the newer one failed for a reason other than a profile change.

    K-7: a newer lookup that answered ok but holds no usable usage (judged as a candidate: no applicable window
    or an invalid usage value) counts as failed, by the same rule."""
    failure = fresh["failure"]
    if failure is None and judged is not None and judged.get("failure") in UNUSABLE:
        failure = judged["failure"]
    return (isinstance(previous, dict) and previous.get("failure") is None
            and failure is not None and failure != "profile_mismatch")


class Readings:
    def __init__(self, families, plan, env=None, *, clock=now_ms, monotonic=time.monotonic, wait=time.sleep):
        self.env = os.environ if env is None else env
        self.source, self.fixture = usage_source(self.env)
        self.families, self.plan = families, plan
        self.clock, self.monotonic, self.wait = clock, monotonic, wait
        self.calls = 0
        self.deadline = monotonic() + LOOKUP_BUDGET
        self.data = None
        self.accounts = {}

    def refresh(self):
        if self.calls >= MAX_LOOKUPS or self.monotonic() >= self.deadline:
            return False
        if self.calls:
            self.wait(min(1, self.deadline - self.monotonic()))
        remaining = self.deadline - self.monotonic()
        if remaining <= 0:
            return False
        self.calls += 1
        self.queried_at = self.clock()
        LAST_ACCOUNTS.clear()
        fresh = lookup(min(LOOKUP_TIMEOUT, remaining), self.families, self.fixture, self.env)
        self.returned_at = self.clock()
        # K-7: judged per program. A failed or partial reading never discards the other valid reading of the same
        # program from this attempt; its age is still judged at the decision. A changed profile always replaces it.
        previous = self.data or {}
        judged = evaluate(fresh, self.families, self.plan, self.returned_at)
        data = {}
        for agent in AGENTS:
            earlier = previous.get(agent)
            stale_same_account = (judged[agent]["failure"] == "stale"
                                  and self.accounts.get(agent) == LAST_ACCOUNTS.get(agent))
            if kept(earlier, fresh[agent], judged[agent]) or (stale_same_account and kept(
                    earlier, {**fresh[agent], "failure": "stale"})):
                data[agent] = earlier
            else:
                data[agent] = fresh[agent]
                self.accounts[agent] = LAST_ACCOUNTS.get(agent)
        self.data = data
        return True

    def recheck(self, agent):
        """After the opening, read the chosen program's active account once more: same, changed or unverified."""
        before = self.accounts.get(agent)
        try:
            after = account_lookup(LOOKUP_TIMEOUT, self.fixture, self.env).get(agent)
        except (OSError, TypeError, ValueError, AttributeError):
            after = None
        if not before or not after:
            return "unverified"
        return "same" if before == after else "changed"

    def first(self):
        if not self.refresh():
            raise ValueError("Usage query deadline expired before the first read")
        if any(row["status"] == "unreadable" for row in self.candidates(self.clock()).values()):
            self.refresh()

    def candidates(self, at):
        return evaluate(self.data, self.families, self.plan, at)

    def decision(self, attempt, scope, excluded, at):
        candidates = self.candidates(at)
        return {"version": VERSION, "attempt": attempt, "scope": scope, "source": self.source,
                "plan": self.plan, "families": self.families, "lookups": self.calls,
                "queried_at_ms": self.queried_at, "returned_at_ms": self.returned_at,
                "decided_at_ms": at, "readings": self.data, "candidates": candidates,
                "selected": choose(candidates, excluded), "exclusion": excluded}


def validate_decision(value, *, allow_fixture=False):
    from standard_evidence import launch_plan

    try:
        if (value.keys() != {"version", "attempt", "scope", "source", "plan", "families", "lookups",
                             "queried_at_ms", "returned_at_ms", "decided_at_ms", "readings", "candidates",
                             "selected", "exclusion"}
                or type(value["version"]) is not int or value["version"] != VERSION
                or not ATTEMPT.fullmatch(value["attempt"])
                or value["source"] not in ((SOURCE, FIXTURE) if allow_fixture else (SOURCE,))
                or type(value["lookups"]) is not int or not 1 <= value["lookups"] <= MAX_LOOKUPS):
            raise ValueError("Invalid usage decision version, source or attempt")
        times = [value[key] for key in ("queried_at_ms", "returned_at_ms", "decided_at_ms")]
        if not all(map(timestamp, times)) or not times[0] <= times[1] <= times[2]:
            raise ValueError("Invalid usage decision timestamps")
        plan, families = launch_plan(value["plan"]), family_map(value["families"])
        readings = value["readings"]
        if readings.keys() != set(AGENTS):
            raise ValueError("Usage decision lacks a provider")
        for agent, reading in readings.items():
            if (reading.keys() != {"read_at_ms", "failure", "windows"}
                    or reading["failure"] not in (*FAILURES, None)
                    or (reading["read_at_ms"] is None and reading["failure"] is None)
                    or (reading["read_at_ms"] is not None and not timestamp(reading["read_at_ms"]))):
                raise ValueError("Invalid projected usage reading")
            names = set()
            for row in reading["windows"]:
                name = row["name"]
                if (row.keys() != {"name", "used", "minutes", "reset_at_ms"} or name in names
                        or (name not in {*GENERAL, *families[agent]} and not UNKNOWN_WINDOW.fullmatch(name))
                        or (row["used"] is not None and not percent(row["used"]))
                        or (row["minutes"] is not None and not minutes(row["minutes"]))
                        or (row["reset_at_ms"] is not None and not timestamp(row["reset_at_ms"]))):
                    raise ValueError("Invalid projected usage window")
                names.add(name)
        candidates = evaluate(readings, families, plan, times[2])
        if (encoded(value["candidates"]) != encoded(candidates)
                or value["selected"] != choose(candidates, exclusion(value["exclusion"]))):
            raise ValueError("Stored usage decision does not replay")
    except (AttributeError, KeyError, OverflowError, TypeError) as exc:
        raise ValueError("Invalid usage decision fields") from exc
    return value


def journal(project):
    switch = state.state_path(project)
    path = switch.with_suffix(".usage")
    if path.resolve() != path:
        raise ValueError("Usage journal directory is redirected")
    return path


def record_path(project, key, suffix):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", key):
        raise ValueError("Invalid usage journal key")
    path = journal(project) / (key + "." + suffix + ".json")
    if path.resolve() != path:
        raise ValueError("Usage journal evidence is redirected")
    return path


def publish(path, value):
    """Publish complete bytes at a new path, without overwriting an earlier fact."""
    data = encoded(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.link(pending, path)
        finally:
            pending.unlink(missing_ok=True)
    if path.read_bytes() != data:
        raise ValueError("Usage journal read-back differs")


def read(path):
    data = path.read_bytes()
    row = json.loads(data)
    if not isinstance(row, dict) or encoded(row) != data:
        raise ValueError("Invalid usage journal evidence bytes")
    return row


def requires_proof(spec):
    return spec.endswith(" " + MARKER)


def fresh_for_start(value, at):
    delta = at - value["decided_at_ms"]
    return (-999 <= delta <= 75_000 and all(
        row["status"] == "unreadable" or -MAX_FUTURE_MS <= at - row["read_at_ms"] <= MAX_AGE_MS
        for row in value["candidates"].values()))


def verify_proof(proof, binding, *, allow_fixture=False):
    from standard_evidence import select_launch

    try:
        if proof.keys() != {"decision", "decision_sha256", "identity", "dispatched_at_ms"}:
            raise ValueError("Invalid usage launch proof")
        value = validate_decision(proof["decision"], allow_fixture=allow_fixture)
        scope, identity = value["scope"], proof["identity"]
        if (scope.keys() != {"run", "workspace_sha256", "creator", "role", "package", "lecture",
                            "task", "retry_of", "brief_sha256", "issued_sha256"}
                or not all(scope[key] == binding[key] for key in (
                    "run", "workspace_sha256", "creator", "brief_sha256", "issued_sha256"))
                or scope["task"] is not None and scope["task"] != binding["task"]
                or not isinstance(scope["lecture"], str) or not scope["lecture"]
                or scope["role"] not in ("situation", "meta", "execution", None)
                or not re.fullmatch(r"W[0-9]+(?:-[a-zA-Z0-9-]+)?", scope["package"])
                or value["selected"]["agent"] != binding["provider"]
                or proof["decision_sha256"] != digest(value) or identity != binding
                or not timestamp(proof["dispatched_at_ms"])
                or not fresh_for_start(value, proof["dispatched_at_ms"])):
            raise ValueError("Usage decision does not match the actual fresh launch")
        return select_launch(binding["provider"], binding["model"], binding["effort"], plan=value["plan"])
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError("Invalid usage launch binding") from exc


def bind(project, value, binding, dispatched_at_ms, *, allow_fixture=False):
    saved = read(record_path(project, value["attempt"], "decision"))
    proof = {"decision": saved, "decision_sha256": digest(saved),
             "identity": binding, "dispatched_at_ms": dispatched_at_ms}
    if encoded(saved) != encoded(value):
        raise ValueError("Usage journal changed before the native launch was bound")
    verify_proof(proof, binding, allow_fixture=allow_fixture)
    # The attempt record is the one authoritative proof: an attempt is bound once even if someone presents a
    # different dispatch later. The dispatch record is an index of it; a repeated publication of the same
    # evidence (after an interruption between the two) completes the index instead of refusing.
    for path in (record_path(project, value["attempt"], "issued"), record_path(project, binding["dispatch"], "issued")):
        try:
            publish(path, proof)
        except FileExistsError:
            if encoded(read(path)) != encoded(proof):
                raise
    return proof


def rebuilt_index(project, dispatch):
    """Find the one authoritative attempt record that binds this dispatch when its index was never written."""
    root = journal(project)
    found = []
    for path in sorted(root.glob("*.issued.json")) if root.is_dir() else ():
        name = path.name.partition(".")[0]
        if not ATTEMPT.fullmatch(name):
            continue
        proof = read(record_path(project, name, "issued"))
        if (proof.get("identity") or {}).get("dispatch") == dispatch:
            found.append(proof)
    if len(found) > 1:
        raise ValueError("Usage dispatch is bound by more than one attempt; the proofs differ")
    return found[0] if found else None


def issued_proof(project, dispatch, *, required=False):
    try:
        proof = read(record_path(project, dispatch, "issued"))
    except FileNotFoundError:
        proof = rebuilt_index(project, dispatch)
        if proof is None:
            if required:
                raise ValueError("Required usage launch decision is missing")
            return None
    value = proof.get("decision") or {}
    attempt = value.get("attempt", "")
    if (not ATTEMPT.fullmatch(attempt)
            or encoded(read(record_path(project, attempt, "issued"))) != encoded(proof)
            or encoded(read(record_path(project, attempt, "decision"))) != encoded(value)):
        raise ValueError("Usage dispatch, attempt and pre-launch decision differ")
    return proof


def task_has_opening(project, task, run, at):
    """Detect a new opening of an old task even if its dispatch index is lost."""
    for path in journal(project).glob("*.decision.json"):
        value = read(path)
        scope = value["scope"]
        if (scope["task"] == task and scope["run"] == run and
                -999 <= at - value["decided_at_ms"] <= 75_000):
            return True
    return False


def exclusions(project, lecture=None):
    root = journal(project)
    records = []
    for path in sorted(root.glob("*.decision.json")):
        name = path.name.partition(".")[0]
        if not ATTEMPT.fullmatch(name):
            continue
        value = read(record_path(project, name, "decision"))
        if (lecture is None or value.get("scope", {}).get("lecture") == lecture) and value.get("exclusion") is not None:
            validate_decision(value, allow_fixture=bool(os.environ.get(state.TEST_STATE_DIR)))
            if value["attempt"] != name:
                raise ValueError("Usage decision ID differs from its journal path")
            records.append({"attempt": name, **value["exclusion"]})
    return records
