"""Load the shipped rules for a verified workflow role."""

from pathlib import Path


ROLE_NAMES = {"main": "메인", "situation": "상황 및 요청 정리", "meta": "메타프롬프팅", "execution": "실행"}
PERSONAS = Path(__file__).resolve().parent.parent / "personas"


def persona_context(role):
    if role not in ROLE_NAMES:
        raise ValueError("Unknown four-team persona role")
    body = (PERSONAS / f"{role}-team.md").read_text(encoding="utf-8").strip()
    if not body:
        raise ValueError("Four-team persona file is empty")
    return body
