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
ON_WORDS = ("켜", "켜줘", "켜 줘", "켜주세요", "켜 주세요")
OFF_WORDS = ("꺼", "꺼줘", "꺼 줘", "꺼주세요", "꺼 주세요")
SWITCH_LINE = re.compile(
    r"(?:4team1set|4팀1체제) +(" + "|".join((*ON_WORDS, *OFF_WORDS, "상태")) + r")[.!]?"
)


def switch_action(prompt):
    match = SWITCH_LINE.fullmatch(prompt.strip())
    if not match:
        return None
    word = match[1]
    return "status" if word == "상태" else ("on" if word in ON_WORDS else "off")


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


def _apply_prompt(path, prompt, *, replace_invalid=False):
    """Apply an already authorized switch line. There is no state-changing CLI.

    With replace_invalid, an invalid state file is kept next to the state under a name with the
    time and the switch line starts a new history."""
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
        if data["on"] == on:
            return data, False
        change = {"on": on, "changed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "prompt": prompt}
        data.update(change, history=[*data["history"], change])
        _write_state(path, data)
        return data, True
