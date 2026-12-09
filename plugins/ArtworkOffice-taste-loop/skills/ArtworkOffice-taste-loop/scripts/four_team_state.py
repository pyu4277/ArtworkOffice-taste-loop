"""Persistent, per-project 4team1set state. Changes are internal to the prompt hook."""

import contextlib
import datetime
import hashlib
import json
import os
import pathlib
import re
import tempfile
import time


TEST_STATE_DIR = "ARTWORKOFFICE_FOUR_TEAM_STATE_TEST_DIR"
# Work-folder locations of the Situation and Meta-prompting roles, shared by the hook and the ledger tool.
SITUATION_DIR = "materials/상황정리"
INSTRUCTION_DIR = "materials/작업지시문"
# The switch wording lives in four_team_switch.json, shared with four-team-hook.cjs (2026-11-29 user decision:
# accept the many ways the user says it by a fixed word list, no AI judgment; the whole prompt is the switch line).
SWITCH_WORDS = json.loads((pathlib.Path(__file__).resolve().parent / "four_team_switch.json").read_bytes())
ON_WORDS, OFF_WORDS, STATUS_WORDS = (tuple(SWITCH_WORDS[key]) for key in ("on", "off", "status"))
# Spaces only inside the line: a switch never spans two lines.
_FILL = r"(?: *(?:" + "|".join(map(re.escape, SWITCH_WORDS["fillers"])) + r"))*"
_TEAM = SWITCH_WORDS["team"] + _FILL
SWITCH_LINE = re.compile(
    "(?:" + SWITCH_WORDS["prefix"] + r")? *" + _TEAM + r" *"
    + "(" + "|".join(map(re.escape, (*ON_WORDS, *OFF_WORDS, *STATUS_WORDS))) + ")?" + r" *" + SWITCH_WORDS["punctuation"],
    re.IGNORECASE,
)
# The original two names next to 켜 or 꺼, anywhere in a text (kept from 1.11.0).
LEGACY_PHRASE = re.compile(r"(?:4team1set|4팀1체제)[\s" + chr(34) + r"'`]*(?:켜|꺼)(?!짐|지)", re.IGNORECASE)
# 2026-11-30 user decision (1.12.0): "딱 맞아 떨어지는 단어나 문구만이 아닌 맥락을 통해 켜고 끌 수 있게".
# A message that names the team anywhere is handed to the session's model with a one-time token; the model reads
# the whole message and switches only when the user clearly asks for it. The words stay the user's own: the
# token exists only for the message the user typed in that session.
MENTION = re.compile(r"4team1set|4팀1체제|(?<![0-9])4 *(?:team|팀)|(?<![가-힣])사 *팀|four *team",
                     re.IGNORECASE)
# The line a switch made through the context route records as its prompt, so every reader of the state file
# (this module and four-team-hook.cjs) validates it with the same closed grammar; the user's words go in "said".
CANONICAL = {"on": "4team1set 켜", "off": "4team1set 꺼"}
ASK_MINUTES = 30


def mentions_team(text):
    return bool(text) and bool(MENTION.search(text))


def switch_action(prompt):
    text = prompt.strip()
    match = SWITCH_LINE.fullmatch(text)
    if not match:
        return None
    word = (match[1] or "").casefold()
    if not word:
        # A bare command (/4team1set, $4team1set) asks for the state.
        return "status" if re.match(SWITCH_WORDS["prefix"], text) else None
    if word in STATUS_WORDS:
        return "status"
    return "on" if word in ON_WORDS else "off"


def carries_switch(text):
    """Text that would work as a switch line if it reached a session: one of its lines is a whole switch line,
    or it holds the original wording. Describing the mode in a sentence ("4팀 켜는 말") is not a switch."""
    return bool(LEGACY_PHRASE.search(text)) or any(switch_action(line) for line in text.splitlines())


def project_root(cwd):
    folder = pathlib.Path(cwd).resolve(strict=True)
    ancestors = (folder, *folder.parents)
    for parent in ancestors:
        if (parent / ".git").exists():
            return parent
    return next((parent for parent in ancestors if (parent / "AGENTS.md").is_file()
                 or (parent / "CLAUDE.md").is_file()), folder)


def private_state_dir():
    return pathlib.Path.home().resolve() / ".artworkoffice" / "four-team"


def state_path(project):
    project = pathlib.Path(project).resolve(strict=True)
    key = hashlib.sha256(os.path.normcase(str(project)).encode("utf-8")).hexdigest()
    override = os.environ.get(TEST_STATE_DIR)
    if override:
        directory = pathlib.Path(override).resolve(strict=True)
        temp = pathlib.Path(tempfile.gettempdir()).resolve(strict=True)
        if not directory.is_dir() or temp not in directory.parents:
            raise ValueError("The state override must be a test directory inside the system temporary directory")
    else:
        directory = private_state_dir()
        if directory.is_relative_to(project) or directory.resolve() != directory:
            raise ValueError("The state directory must be private and outside the project")
    return directory / (key + ".json")


# One meaning for a time stamp (E8): the node wrapper accepts exactly this form and the same calendar dates.
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:[.][0-9]{1,6})?"
                   r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")


def _valid_change(change):
    if not isinstance(change, dict) or type(change.get("on")) is not bool:
        return False
    try:
        if not isinstance(change["changed_at"], str) or not STAMP.fullmatch(change["changed_at"]):
            return False
        stamp = datetime.datetime.fromisoformat(change["changed_at"])
        return stamp.utcoffset() is not None and switch_action(change["prompt"]) == ("on" if change["on"] else "off")
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def read_state(path):
    try:
        # K-B7: a byte order mark (an editor saved the file) is read the way the node wrapper reads it.
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except FileNotFoundError:
        return {"version": 1, "on": False, "changed_at": None, "prompt": None, "history": []}
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("Invalid four-team state version")
    history = data.get("history")
    if (not isinstance(history, list) or not history or not all(map(_valid_change, history))
            or any(a["on"] == b["on"] for a, b in zip(history, history[1:]))
            or not history[0]["on"] or not _valid_change(data)
            or any(data[key] != history[-1][key] for key in ("on", "changed_at", "prompt"))):
        raise ValueError("Invalid four-team state history")
    return data


def read_state_retrying(path, attempts=3):
    """Read the state, waiting briefly while another process replaces the file."""
    for attempt in range(attempts):
        try:
            return read_state(path)
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.05)


def corrupt_name(path, when=None):
    """A free name for a damaged state file set aside: the time, and a counter when that name is taken already.

    Two files set aside within one tick of the clock must not replace each other."""
    when = when or datetime.datetime.now(datetime.timezone.utc)
    first = path.with_name(path.name + ".corrupt-" + when.strftime("%Y%m%dT%H%M%S%fZ"))
    candidate, count = first, 1
    while candidate.exists():
        count += 1
        candidate = first.with_name(first.name + "-" + str(count))
    return candidate


@contextlib.contextmanager
def _locked(path):
    # Keep the lock file in place so competing processes always lock the same inode.
    lock = path.with_suffix(".lock")
    with lock.open("a+b") as stream:
        deadline = time.monotonic() + 4
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        yield


def _write_state(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        pending = pathlib.Path(stream.name)
        try:
            stream.write((json.dumps(data, ensure_ascii=False, indent=2) + chr(10)).encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            deadline = time.monotonic() + 1
            while True:
                try:
                    os.replace(pending, path)
                    break
                except PermissionError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.05)
        finally:
            stream.close()
            pending.unlink(missing_ok=True)


def owners(data):
    """The sessions that switched the mode on (1.12.0). A state from before keeps none: the whole folder."""
    found = data.get("owners")
    if isinstance(found, list):
        return [item for item in found if isinstance(item, dict)]
    return [data["owner"]] if isinstance(data.get("owner"), dict) else []


def _apply_prompt(path, prompt, *, replace_invalid=False, owner=None, said=None, everyone=False):
    """Apply an already authorized switch line (the hook, or four_team_switch.py with a token of the hook).

    With replace_invalid, an invalid state file is kept next to the state under a name with the
    time and the switch line starts a new history.

    owner (1.12.0) names the session that switches: its session id, terminal and program. Each session that switches
    on runs its own four-team set (2026-11-30: 「내가 4팀체제를 다른 프로젝트와 동시에 여러개를 부를 수도 있는데?」);
    only those sessions, their role tabs and their workers work under the four-team rules. Switching off removes the
    session's own set; the mode is off when no set is left, or at once with everyone. A session that holds no set
    switches nothing off."""
    action = switch_action(prompt)
    if action not in ("on", "off"):
        raise ValueError("Expected a switch line")
    on = action == "on"
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _locked(path):
        try:
            data = read_state(path)
        except ValueError:
            if not replace_invalid:
                raise
            os.replace(path, corrupt_name(path))
            data = read_state(path)
        held = owners(data) if data["on"] else []
        mine = isinstance(owner, dict) and any(same_owner(owner, item) for item in held)
        if on and data["on"]:
            if not isinstance(owner, dict) or mine:
                return data, False
            data["owners"] = [*held, owner]  # Another set beside the ones already running.
            data.pop("owner", None)
            _write_state(path, data)
            return data, True
        if not on and not data["on"]:
            return data, False
        if not on and held and not everyone and isinstance(owner, dict):
            if not mine:
                return data, False
            rest = [item for item in held if not same_owner(owner, item)]
            if rest:
                data["owners"] = rest
                data.pop("owner", None)
                _write_state(path, data)
                return data, True
        change = {"on": on, "changed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "prompt": prompt}
        if said:
            change["said"] = said[:2000]
        data.update(change, history=[*data["history"], change])
        data.pop("said", None)
        data.pop("owner", None)
        if on and isinstance(owner, dict):
            data["owners"] = [owner]
        else:
            data.pop("owners", None)
        _write_state(path, data)
        return data, True


def same_owner(first, second):
    """The same session: the same session id, or the same terminal when neither names a session."""
    if not isinstance(first, dict) or not isinstance(second, dict):
        return False
    if first.get("session") or second.get("session"):
        return first.get("session") == second.get("session")
    return bool(first.get("terminal")) and first.get("terminal") == second.get("terminal")


def ask_path(path):
    """The one-time token of the latest message that named the team, next to the state file."""
    return path.with_name(path.stem + ".ask.json")


def write_ask(path, *, session, terminal, provider, said):
    import secrets
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    record = {"token": secrets.token_hex(8), "session": session or None, "terminal": terminal or None,
              "provider": provider, "said": said[:2000],
              "created": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    _write_state(ask_path(path), record)
    return record


def read_ask(path):
    """The live token record, or None when there is none, it is damaged or older than ASK_MINUTES."""
    try:
        record = json.loads(ask_path(path).read_bytes().decode("utf-8-sig"))
        created = datetime.datetime.fromisoformat(record["created"])
        age = datetime.datetime.now(datetime.timezone.utc) - created
        if not isinstance(record.get("token"), str) or not 0 <= age.total_seconds() <= ASK_MINUTES * 60:
            return None
        return record
    except (OSError, KeyError, TypeError, ValueError):
        return None


def clear_ask(path, *, session=None, terminal=None):
    """Drop the token. With a session or terminal, only a token issued to that session."""
    target = ask_path(path)
    if session or terminal:
        record = read_ask(path)
        if record is None or not ((session and record.get("session") == session)
                                  or (terminal and record.get("terminal") == terminal)):
            return
    target.unlink(missing_ok=True)
