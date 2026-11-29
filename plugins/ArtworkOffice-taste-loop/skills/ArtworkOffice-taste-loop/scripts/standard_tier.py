"""Opt-in Codex UserPromptSubmit guard for accounts configured for Standard only."""
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path


def orca_query(*args):
    """Only query the local Orca host. Do not expose terminal output on errors."""
    operation = " ".join(args[:2])
    try:
        result = subprocess.run(["orca", *args, "--environment", "local", "--json"],
                                capture_output=True, encoding="utf-8", timeout=8)
        if result.returncode:
            raise ValueError("command failed")
        receipt = json.loads(result.stdout)
        if receipt["ok"] is not True or not isinstance(receipt["result"], dict):
            raise ValueError("invalid receipt")
        return receipt["result"]
    except (OSError, subprocess.SubprocessError, TypeError, ValueError, KeyError) as exc:
        raise ValueError(f"{operation}: inspection failed ({type(exc).__name__})") from exc


# Supported native Codex bottom chrome. The title after the path is user-controlled.
SHORTCUTS = re.compile(
    r"  (?:← for agents · )?\? for shortcuts"
    r"(?:\s+(?:Pursuing goal \([\dhms ]+\)|Goal stalled \(/goal resume\)))?"
    r"(?:(?:\s+| · )⚠\s*\d+ warnings? · f2 to view)?"
)
WORKSPACE = re.compile(r"\s+·\s+(?=(?:[A-Za-z]:[\\/]|/|~(?:[/\\]|\s+·|$)))")
MODEL = re.compile(r"GPT-\d+(?:\.\d+)*(?:-[a-z0-9]+)*", re.I)
EFFORT = {"minimal", "low", "medium", "high", "xhigh", "max", "ultra"}
ACCELERATED = {"fast", "ultrafast", "priority", "⚡"}


def classify_screen(frame, handle, *, metadata=None):
    """Return a verdict and redacted reason; never search the conversation."""
    if not isinstance(frame, dict) or frame.get("handle") != handle:
        return "unverified", "terminal handle mismatch"
    if frame.get("status") == "exited":
        return "historical", "terminal exited"
    if frame.get("status") != "running" or frame.get("source") != "screen":
        return "unverified", "no rendered live screen"
    tail = frame.get("tail")
    if not isinstance(tail, list) or len(tail) < 3 or not all(isinstance(s, str) for s in tail):
        return "unverified", "incomplete screen"
    # Start at the last composer, not a model-looking row in a previous turn.
    prompt_index = next((i for i in reversed(range(len(tail))) if re.fullmatch(r"›(?: .*)?", tail[i].rstrip())), None)
    if (prompt_index is None or tail[prompt_index].rstrip() not in ("›", "› Ask Codex to do anything")
            or len(tail) - prompt_index < 3
            or not SHORTCUTS.fullmatch(tail[-1].rstrip())):
        return "unverified", "native footer layout missing"
    status = tail[prompt_index + 1].rstrip()
    rows = frame.get("tailRows")
    if (not isinstance(rows, list) or len(rows) != len(tail)
            or any(not isinstance(r, dict) or r.get("wrapped") is not False for r in rows[prompt_index:])):
        return "unverified", "missing or wrapped footer rows"
    if not status.startswith("  GPT-"):
        return "unverified", "native footer layout missing"
    parts = WORKSPACE.split(status[2:], maxsplit=1)
    if len(parts) != 2:
        return "unverified", "workspace boundary missing"
    continuation = tail[prompt_index + 2:-1]
    # A narrow pane cuts the status row inside the workspace path or inside the title. The model and its options
    # stand before the workspace boundary on the first row either way, so only the shape of the rest is checked.
    if continuation and any(
        not re.fullmatch(r"  [^\s›].*", line.rstrip()) or line.lstrip().upper().startswith("GPT-")
        for line in continuation
    ):
        return "unverified", "ambiguous footer continuation"
    fields = re.split(r"\s+(?:·\s+)?", parts[0].lower())
    if not MODEL.fullmatch(fields[0]) or len(fields) < 2:
        return "unverified", "unsupported model line"
    model, options = fields[0], fields[1:]
    if ACCELERATED.intersection(options + model.split("-")):
        return "accelerated", "accelerated model or service tier"
    if len(options) in (1, 2) and sum(token in EFFORT for token in options) == 1 and all(
        token in EFFORT or token in ("standard", "default") for token in options
    ):
        if metadata is not None:
            metadata.update(model=model, effort=next(token for token in options if token in EFFORT))
        return "standard", "ordinary service in native footer"
    return "unverified", "unsupported model or tier layout"


def observe_terminal(handle, query=orca_query):
    result = query("terminal", "read", "--terminal", handle, "--screen", "--limit", "8")
    return classify_screen(result.get("terminal"), handle)


def check_settings(settings, source):
    tier = settings.get("service_tier", "default")
    if tier not in (None, "default", "standard"):
        raise ValueError(f"{source}: service_tier={tier}")
    for key in ("fast_mode", "ultrafast_mode"):
        if settings.get("features", {}).get(key) is True:
            raise ValueError(f"{source}: {key} enabled")


def main():
    event = json.load(sys.stdin)
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    cwd = Path(event.get("cwd") or os.getcwd()).resolve()
    for config in dict.fromkeys([home / "config.toml", *(
        p / ".codex" / "config.toml" for p in [*reversed(cwd.parents), cwd]
    )]):
        if config.is_file():
            with config.open("rb") as stream:
                data = tomllib.load(stream)
            check_settings(data, config)
            for name, profile in data.get("profiles", {}).items():
                check_settings(profile, f"{config} [{name}]")
    check_settings(event, "hook event")
    handle = os.environ.get("ORCA_TERMINAL_HANDLE")
    if not handle and (os.environ.get("ORCA_WORKTREE_ID") or os.environ.get("ORCA_WORKSPACE_ID")):
        raise ValueError("unverified: missing Orca terminal handle")
    if handle:
        verdict, reason = observe_terminal(handle)
        if verdict != "standard":
            raise ValueError(f"{handle}: {verdict} ({reason})")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Standard-only Codex policy: {exc}. Select Standard before submitting.", file=sys.stderr)
        sys.exit(2)
