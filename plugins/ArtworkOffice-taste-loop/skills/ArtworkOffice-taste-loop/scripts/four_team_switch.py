"""Turn 4team1set on or off from the meaning of the user's message, or show its state (1.12.0).

2026-11-30 user decision: "언제 어디서든 제약없이 사용하되 사용하는 방법만 확실하면 돼 ... 딱 맞아 떨어지는 단어나
문구만이 아닌 맥락을 통해 켜고 끌 수 있게". A one-line switch ("4팀 켜줘", "4팀 꺼줘") is applied by the prompt hook
at once. When a message names the team in any other way, the hook gives the session's model a one-time token; the
model reads the whole message and runs this tool only when the user clearly asks to switch:

    python -X utf8 <engine>/scripts/four_team_switch.py on --token <token>
    python -X utf8 <engine>/scripts/four_team_switch.py off --token <token>
    python -X utf8 <engine>/scripts/four_team_switch.py status

The token belongs to the last message the user typed in that session and expires after 30 minutes or the next
message. Role tabs and launched workers never receive one and cannot switch (their input comes from agents)."""

import argparse
import datetime
import json
import os
import pathlib
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import four_team_state as state  # noqa: E402

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def _registered_role(project, terminal):
    try:
        import four_team_roles
        snapshot = four_team_roles.read_registry(project)
    except Exception:  # noqa: BLE001 - an unreadable registry does not decide who typed the message
        return None
    for role, entry in (snapshot or {}).get("roles", {}).items():
        if isinstance(entry, dict) and terminal and entry.get("terminal") == terminal:
            return role
    return None


def _status(path):
    data = state.read_state(path)
    if not data["on"]:
        return "4팀(4team1set)은 꺼져 있습니다. 켜려면 메인으로 쓸 탭에서 「4팀 켜줘」라고 말해 주세요."
    held = state.owners(data)
    if not held:
        return ("4팀(4team1set)이 이전 방식으로 켜져 있습니다. 역할 목록에 메인 탭이 적혀 있으면 그 탭에만 걸리고, "
                "없으면 이 폴더의 모든 탭에 걸립니다. 메인으로 쓸 탭에서 「4팀 켜줘」라고 하면 그 탭의 4팀으로 바뀝니다.")
    tabs = ", ".join(item.get("terminal") or item.get("session") or "?" for item in held)
    return (f"4팀(4team1set)이 {len(held)}곳에서 따로 돌고 있습니다(메인 탭: {tabs}). 다른 탭은 4팀 규칙 없이 평소대로 "
            "일합니다. 그 탭에서 「4팀 꺼줘」라고 하면 그 탭의 4팀만 꺼지고, 「4팀 모두 꺼줘」면 모두 꺼집니다.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("on", "off", "status"))
    parser.add_argument("--token")
    parser.add_argument("--all", action="store_true", help="off: turn off every set of the folder, not only this tab's")
    options = parser.parse_args(argv)
    try:
        project = state.project_root(os.getcwd())
        path = state.state_path(project)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"4팀 상태 위치를 찾지 못했습니다: {error}", file=sys.stderr)
        return 2
    if options.action == "status":
        try:
            print(_status(path))
        except (OSError, ValueError):
            print("4팀 상태 파일을 읽지 못했습니다. 「4팀 켜줘」나 「4팀 꺼줘」를 한 줄로 말하면 새로 작성합니다.")
        return 0
    terminal = os.environ.get("ORCA_TERMINAL_HANDLE") or None
    if os.environ.get("ORCA_AGENT_LAUNCH_TOKEN") or _registered_role(project, terminal):
        print("4팀은 대표님이 말한 탭에서만 켜고 끕니다. 역할 탭과 하위 일꾼은 바꿀 수 없습니다.", file=sys.stderr)
        return 3
    record = state.read_ask(path)
    if record is None or not options.token or options.token != record["token"]:
        print("이 전환에 쓸 수 있는 표가 없습니다. 대표님의 이번 말에 4팀이 나왔을 때 훅이 준 --token 을 그대로 "
              "넘겨 주세요(30분 안, 다음 말을 받기 전까지).", file=sys.stderr)
        return 4
    if record.get("terminal") and terminal and record["terminal"] != terminal:
        print("이 표는 다른 탭에 준 것입니다.", file=sys.stderr)
        return 4
    owner = {"session": record.get("session"), "terminal": record.get("terminal") or terminal,
             "provider": record.get("provider"), "since": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        data, changed = state._apply_prompt(path, state.CANONICAL[options.action], replace_invalid=True,
                                            owner=owner, said=record.get("said"),
                                            everyone=options.action == "off" and options.all)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"4팀 상태를 바꾸지 못했습니다: {error}", file=sys.stderr)
        return 5
    state.clear_ask(path)
    others = len(state.owners(data)) if data["on"] else 0
    if options.action == "on":
        print(("4팀을 켰습니다. " if changed else "이 탭의 4팀은 이미 켜져 있습니다. ")
              + "이 탭이 이 4팀의 메인입니다. 다른 탭은 영향을 받지 않고, 다른 탭의 4팀도 그대로 돕니다.")
    elif not data["on"]:
        print("4팀을 모두 껐습니다." if changed else "4팀은 이미 꺼져 있습니다.")
    elif changed:
        print(f"이 탭의 4팀을 껐습니다. 다른 탭 {others}곳의 4팀은 그대로 돕니다.")
    else:
        print(f"이 탭에서 켠 4팀은 없습니다. 다른 탭 {others}곳의 4팀은 그대로 두었습니다. 모두 끄려면 off --all 로 다시 실행해 주세요.")
    print(json.dumps({"on": data["on"], "changed": changed}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
