#!/usr/bin/env python3
"""작업 분할 장부 — 요청 원문 → 작업 묶음 → 작업별 지시문 · 작업별 정리 · 빠짐 검사 (엔진 1.10.0).

왜: 큰 일을 한 덩어리로 맡기면 내용에 눌려 품질이 떨어지고, 대화로 받은 요청 가운데 빠지는 것이 생긴다.
    그래서 ① 받은 요청 원문을 하나도 빼지 않고 장부에 올리고 ② 일을 작업 묶음으로 나눠 ③ 묶음마다 지시문을 따로 넘기고
    ④ 묶음마다 정리본을 따로 두고 ⑤ 요청 ↔ 작업 ↔ 결과(또는 미완료 사유)를 양쪽으로 대조한다.
    나누는 기준은 의미 단위와 의존성이다. 토큰 · 비용 절약은 나누지 않는 까닭이 될 수 없다.
    사전 인터뷰 듣기 모드(recommend.py listen)에서 받은 말씀도 요청이다 — 듣기를 닫지 않고도 장부에 올라간다.

파일(작업 폴더 기준)
  materials/00_작업분할.json        장부(이 스크립트로만 고친다)
  materials/작업별_정리/NN_<이름>.md  작업 묶음마다 정리본 + 00_작업별_목록.md (이미 materials/인터뷰/작업별_정리 가 있으면 그 자리를 쓴다)
  materials/작업지시문/<번호>_<이름>.md  작업 묶음마다 넘기는 지시문

장부
  {"version": 1,
   "request_sources": ["<작업 폴더 기준 요청 기록 JSON — {requests: [{id, text}]} 또는 [{id, text}]>"],
   "summary_dir": "materials/작업별_정리", "index_title": "작업별 정리",
   "topology": {"assumed": true, "note": "…", "roles": [{"id": "main", "name": "…", "main": true, "does": "…"}, …]},
   "split_rules": [{"id": "…", "kind": "slides", "unit": "chapter", "measure": "pages", "max": 5, "split_into": ["section", "page"], "basis": "said|inferred"}],
   "requests": [{"id": "R16", "text": "<원문 그대로>", "sha256": "…", "sources": ["…"], "heard": 14, "no_work": "<작업이 필요 없는 까닭>"}],
   "packages": [{"id": "W11", "title": "…", "status": "<정리본에 보이는 한 줄>", "state": "open|done|dropped", "from": ["R16"],
                 "instruction": "…", "summary": "<정리본 경로>", "parent": "W10", "owner": "<역할 id>", "agent": "…", "model": "…", "effort": "…",
                 "kind": "slides", "unit": "chapter", "size": {"pages": 7}, "split_basis": "<나눈 근거 — 하위 작업이 있을 때>",
                 "needs": ["W02"], "with": ["W03"], "after_listen": true, "inferred": "<요청 없이 넣은 까닭>",
                 "reader": "<이 묶음의 결과를 읽는 쪽 — 묶음마다 다르다>", "outputs": "<나올 것 · 자리>", "sources": "<출처>", "start_when": "<시작 조건>",
                 "exec": "<에이전트 · 모델 / 에포트 · 근거를 한 줄로(agent · model · effort 대신 쓸 수 있다)>", "undecided": ["U01"], "no_redo": "<다시 하지 않을 것>",
                 "result": "<결과 · 경로>", "open_reason": "<미완료 · 뺀 까닭>", "frozen": true,
                 "prompt": {"path": "…", "ready": true, "sha256": "…", "at": "…", "external": true,
                            "ledger": "<준비 표시 때의 장부 지문>", "from_spec": ["<명세에서 가져온 칸>"]}, "handed": {"to": "…", "at": "…"}}]}
  하위 단위의 번호는 상위 번호에 -a · -b … 를 붙인다(W02-a). frozen 은 손으로 만든 정리본(adopt) — 도구가 그 파일을 고치지 않고, 이름 · 한 줄 상태 ·
  작업 지시 · 요청 번호는 그 파일을 따라간다(장부 명령으로 덧대지 않는다). prompt.external 은 손으로 쓴 배정 명세(adopt --prompts) — 다시 짜지 않고 검사만 한다.
  split_rules 의 unit 은 그 규칙이 재는 단위(장) — 다른 단위의 묶음(발표자료 전체 등)에는 대지 않는다. 규칙이 재는 묶음은 분량(size.<measure>)을 적어야 한다.
  장부는 여러 쪽이 함께 고친다: 읽은 뒤 다른 쪽이 먼저 고쳤으면 덮어쓰지 않고 멈춘다(같은 명령을 다시 실행). 파일은 줄 끝이 CRLF 여도 그대로 읽는다.

지시문 파일(묶음마다 하나)
  머리 줄: 묶음 번호 · 정리본 · 상태 · 시작 조건 · 읽는 이 · 산출물 · 앞 작업 · 함께 가는 작업 · 뒤 작업 · 출처 · 실행 · 분할 · 미확정 · 다시 하지 않을 것
  절: 사용자 요청 원문(이해용) · 작업 지시 · 상황 묘사 · 원문에서 지킬 것 · 실행 프롬프트(목표 · 범위 · 입력 · 할 일 · 산출물 · 수용 기준 · 보고 — 목표 · 범위 · 수용 기준 · 보고는 꼭) · 돌려줄 것
  「상황 묘사」 · 「원문에서 지킬 것」 · 「실행 프롬프트」는 맡은 역할이 직접 쓴다(handoff 로 다시 짜도 남는다). 수용 기준은 실행 프롬프트 한 곳에만 둔다.

역할 짜임(topology)과 나누는 수치(split_rules)의 기본값은 이 스크립트에 있고, 데이터 폴더의 workpacks.json
({"request_sources": […], "topology": {…}, "split_rules": […]})이 있으면 새 장부가 그 값을 쓴다. 장부를 만든 뒤에는 장부의 값을 고친다.
기본 역할은 메인·상황 정리·메타프롬프트·실행이다. 4team1set을 켠 프로젝트에서 4팀 완료 증거가 필요하다.

사용법 (python3 -I workpacks.py <명령> --lecture <작업폴더> …)
  init    --lecture <f> [--requests <요청 기록 JSON> …]     장부를 만들고(있으면 그대로) 요청을 모은다
  sync    --lecture <f>                                      요청 기록 · 듣기 모드 말씀에서 새 요청을 올린다(원문이 바뀌었으면 멈춤)
  adopt   --lecture <f> [--summaries <정리본 폴더>] [--prompts <배정 명세 폴더>]
                                                             이미 손으로 만든 작업별 정리본(NN_<이름>.md)을 장부에 올리고, 손으로 쓴 배정 명세(NN_<이름>.md —
                                                             같은 번호의 묶음)를 그 묶음의 지시문으로 잇는다. 파일은 고치지 않는다(명세에만 있는 묶음의 정리본만 새로 만든다)
  add     --lecture <f> --title <이름> [--id <번호>] [--from R1,R2] [--parent W1] [--owner <역할>] [--kind <자료 종류>] [--unit <단위>]
          [--size pages=7] [--needs W1,W2] [--with W3] [--after-listen] [--status <한 줄>] [--instruction <글 | @파일>]
          [--inferred <까닭>] [--agent …] [--model …] [--effort …] [--exec <한 줄>] [--reader <읽는 이>] [--outputs <산출물>]
          [--sources <출처>] [--start-when <시작 조건>] [--undecided U1,U2] [--no-redo <다시 하지 않을 것>]
  place   --lecture <f> <요청 id> <작업 번호>[,<작업 번호>…]   요청을 작업 묶음에 배치
  skip    --lecture <f> <요청 id> --why <까닭>               작업이 필요 없는 요청(까닭을 남긴다)
  set     --lecture <f> <작업 번호> 키=값 …                  값이 @로 시작하면 그 UTF-8 파일의 내용. 키: title status state result open_reason
                                                             owner agent model effort exec kind unit size.<단위> needs with split_basis after_listen
                                                             instruction handed inferred parent reader outputs output_paths sources start_when undecided no_redo frozen
  topology --lecture <f> [--confirmed <확인 원문>] [--roles <JSON 파일>]   역할 짜임 보기 · 고치기
  verify-teams --lecture <f> --manifest <JSON> --run <run_id> --situation <ctx_id> --meta <ctx_id> --execution <ctx_id>
               --situation-message <msg_id> --meta-message <msg_id>
               완료된 세 배정과 메인, 두 인계의 Orca 기록을 대조하고 장부에 보존합니다
  metaprompt --lecture <f> <작업 번호>                       이 작업 지시문을 작성할 담당에게 전달할 프롬프트 출력
  dispatch-brief --lecture <f> <작업 번호>                   승인한 작업의 Orca 배정 원문 출력
  verify-handoff --lecture <f> <작업 번호> --dispatch <id>    실제로 수신한 배정 원문과 일치하면 장부에 증빙 저장
  verify-writing-input --lecture <f> <작업 번호> --input <file|->  현재 수신자가 받은 TASK 본문을 작성 직전에 검사
  audit-handoffs --lecture <f>                               위임 작업마다 현재 명세의 수신 증빙을 Orca와 재대조
  add --style <문서 양식과 참고 자료> [--oversized]            문서별 선택과 정성적인 분할 판단도 저장
  style --lecture <f> <작업 번호> --answers <답변 JSON> (--document <이름> | --document-id <ID>) [--overrides @file]
                                                             인터뷰에서 고른 문서의 양식과 출처를 해당 작업에 연결
  handoff --lecture <f> <작업 번호> [--ready]                지시문 파일을 만들거나 다시 짠다(직접 쓴 세 절은 그대로 · 손으로 쓴 배정 명세는 고치지 않는다).
                                                             --ready 는 넘길 수 있는지 검사하고 표시
  summary --lecture <f>                                      작업별 정리본과 목록을 장부대로 다시 쓴다
  check   --lecture <f> [--final]                            빠짐 검사(종료 0 통과 · 1 문제). --final 은 끝낼 때 — 열린 작업마다 미완료 사유
  status  --lecture <f>                                      한눈에 보기
  selftest
"""
import copy
import datetime
import hashlib
import itertools
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import store as ST  # noqa: E402
import writing_style as WS
import four_team_state as FT
from four_team_state import SITUATION_DIR
from archive_worker import INSTRUCTION as WORKER_LIFECYCLE
from archive_worker import (archived_ancestor, assignment as owned_assignment, assignment_archive_root,
                            orca as local_orca, require, vault)
import standard_evidence as standard
import launch_usage as usage

VERSION = 1
LEDGER_REL = ('materials', '00_작업분할.json')
RECO_REL = ('materials', '인터뷰', '00_추천.json')
HEARD_REL = ('materials', '인터뷰', '00_대화요약.md')
SUMMARY_LEGACY = 'materials/인터뷰/작업별_정리'
SUMMARY_NEW = 'materials/작업별_정리'
PROMPT_DIR = 'materials/작업지시문'
INDEX_NAME = '00_작업별_목록.md'
TODO = '(작성 필요'
STATES = ('open', 'done', 'dropped')
STATE_KO = {'open': '진행 · 대기', 'done': '끝남', 'dropped': '뺌'}
HEAD_RE = re.compile(r'^### 듣기 모드 말씀 (\d+) · (\d{4}-\d{2}-\d{2}) \d{2}:\d{2} \(원문 그대로\)$')
ID_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_\-]*$')
# 나누지 않는 까닭 · 나눈 근거에 쓸 수 없는 말: 토큰 · 비용 · 사용량을 아낀다는 말(둘이 가까이 있을 때만 — 「인증 토큰 만료」 같은 진행 장애는 막지 않는다)
_COST = r'(?:토큰|tokens?|비용|costs?|크레딧|credits?|사용량|usage)'
_SAVE = r'(?:절약|아끼|아낄|아껴|줄이|줄여|줄일|sav(?:e|ing)|reduc|cheap)'
SAVING_RE = re.compile(_COST + r'[^.' + chr(10) + r']{0,15}' + _SAVE + '|' + _SAVE + r'[^.' + chr(10) + r']{0,15}' + _COST, re.I)
KIND_ALIASES = {'slides': ('slides', 'slide', 'deck', 'presentation', 'ppt', 'pptx', '발표자료', '슬라이드', '발표 자료')}  # 자료 종류의 다른 이름 → 규칙이 쓰는 이름
UNIT_ALIASES = {'chapter': ('chapter', 'ch', '장', '챕터'), 'section': ('section', 'sec', '절', '섹션'), 'page': ('page', 'slide', '쪽', '페이지', '슬라이드'),
                'deck': ('deck', '전체', '발표자료 전체')}  # 단위의 다른 이름 → 규칙이 쓰는 이름
LOCK_WAIT = 30  # 장부 잠금을 기다리는 시간(초)
INDEX_BEGIN, INDEX_END = '<!-- 작업별 목록: 아래부터 도구가 다시 씁니다 -->', '<!-- 작업별 목록: 여기까지 -->'  # 목록 밖에 손으로 단 같은 꼴 링크가 있을 때만 둔다
LABEL_ALL = ('목표', '범위', '입력', '할 일', '산출물', '수용 기준', '보고')  # 실행 프롬프트의 줄 이름 전체(내용의 경계를 찾는 데 쓴다)
NL = chr(10)
FREE_SECTIONS = ('상황 묘사', '원문에서 지킬 것', '실행 프롬프트')
PROMPT_LABELS = ('목표', '범위', '수용 기준', '보고')  # 실행 프롬프트에 꼭 있어야 하는 줄(수용 기준은 여기 한 곳에만 둔다). 입력 · 할 일 · 산출물 줄은 있으면 좋고 없어도 막지 않는다(산출물은 장부 칸 outputs 가 따로 요구한다)
FREE_WHO = {'상황 묘사': '상황 · 요청 정리 담당 — 앞선 작업 · 함께 가는 작업 · 뒤 작업과 이어진 자료를 살펴, 이 묶음이 지금 해야 할 일을 받는 쪽이 되묻지 않아도 될 만큼 묘사',
            '원문에서 지킬 것': '상황 · 요청 정리 담당 — 요청 원문에서 이 묶음이 어기면 안 되는 말과 그 뜻(예로 든 것은 그 예가 가리키는 범위로)',
            '실행 프롬프트': '작업 지시문 담당 — 이 묶음 하나만을 위한 지시문. ' + '목표 · 범위 · 입력 · 할 일 · 산출물 · 수용 기준 · 보고 줄을 이 순서로(' + ' · '.join(PROMPT_LABELS) + ' 는 꼭)'}
# 손으로 쓴 배정 명세(지시문)의 머리 줄 → 장부 칸. adopt --prompts 가 읽는다(이미 값이 있는 칸은 바꾸지 않는다)
SPEC_FIELDS = {'시작 조건': 'start_when', '읽는 이': 'reader', '산출물': 'outputs', '출처': 'sources', '실행': 'exec', '분할': 'split_basis', '다시 하지 않을 것': 'no_redo'}
TEXT_KEYS = ('title', 'status', 'result', 'open_reason', 'owner', 'agent', 'model', 'effort', 'kind', 'unit', 'split_basis', 'instruction', 'inferred', 'parent',
             'reader', 'outputs', 'sources', 'start_when', 'exec', 'no_redo', 'style', 'text_output', 'nontext_reason')
SPEC_FIELDS['문서 양식'] = 'style'
# The role catalog is independent of the local on/off switch.
LEGACY_TOPOLOGY_NOTE = '역할 수와 맡는 일은 사용자 확인 전 가정입니다 — 확인받으면 topology --confirmed 로 적습니다'
LEGACY_FOUR_TEAM_NOTE = '기본 운영은 메인·상황 정리·메타프롬프트·실행의 4팀 1체제입니다'
DEFAULT_TOPOLOGY = {'assumed': False, 'note': '4team1set을 켠 프로젝트에서 메인·상황 정리·메타프롬프트·실행의 4팀으로 운영합니다', 'roles': [
    {'id': 'main', 'name': '메인(사용자와 대화)', 'main': True, 'does': '요청 원문 기록 · 작업 묶음 배치 · 결과 통합 · 사용자 보고'},
    {'id': 'situation', 'name': '상황 · 요청 정리', 'does': '시간 흐름 · 앞뒤 작업 · 이어진 자료를 살펴 지금 해야 할 일을 묘사'},
    {'id': 'meta', 'name': '작업 지시문 작성', 'does': '상황 묘사로 묶음별 지시문 작성 · 받는 쪽의 모델 · 에포트 배정'},
    {'id': 'work', 'name': '작업 수행', 'does': '지시문대로 수행 · 결과와 미완료 사유를 정리본에 남김'}]}
# 수치로 정해진 나누기 규칙. 사용자가 말한 것만 둔다(basis said) — 다른 자료 종류의 수치는 사용자가 정하면 장부 · workpacks.json 에 더한다
DEFAULT_SPLIT_RULES = [{'id': 'slides-5-pages', 'kind': 'slides', 'unit': 'chapter', 'measure': 'pages', 'max': 5, 'split_into': ['section', 'page'], 'basis': 'said',
                        'why': '발표자료 한 장(챕터)이 5쪽을 넘으면 섹션 · 쪽 단위 하위 작업으로 나눠 따로 맡긴다'}]


# ---------- 공통 ----------
def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def today():
    return datetime.date.today().isoformat()


def lecture_path(lecture):
    p = pathlib.Path(lecture)
    return p if p.is_absolute() else (ST.project_root() / p)


def ledger_path(lec):
    return pathlib.Path(lec).joinpath(*LEDGER_REL)


def rel(lec, p):
    return pathlib.Path(p).resolve().relative_to(pathlib.Path(lec).resolve()).as_posix()


def read_text(p):
    """UTF-8(BOM 허용)로 읽고 줄 끝을 LF 로 맞춘다 — Windows 편집기가 CRLF 로 저장해도 제목 · 절의 경계를 똑같이 찾는다."""
    return pathlib.Path(p).read_bytes().decode('utf-8-sig').replace(chr(13) + NL, NL)


def canon_unit(unit):
    u = str(unit or '').strip().casefold()
    return next((name for name, alias in UNIT_ALIASES.items() if u in alias), str(unit or '').strip())


def truth(v, key):
    """예 · 아니오 값을 읽는다 — 그 밖의 글(오타 포함)은 거절한다(오타 하나로 잠금이 풀리지 않게)."""
    s = str(v).strip().lower()
    if s in ('1', 'true', 'yes', 'y', '예'):
        return True
    if s in ('0', 'false', 'no', 'n', '아니오', ''):
        return False
    raise ValueError(f'{key} 는 true · false 로 적습니다: {v}')


class Lock:
    """작업 폴더의 장부를 고치는 동안 잡는 잠금(<장부>.lock) — 여러 쪽이 함께 고쳐도 한쪽의 배치가 사라지지 않게, 읽기부터 저장까지를 한 번에 하나만.
    운영체제의 파일 잠금을 쓴다: 잡은 프로세스가 죽으면 저절로 풀린다(남은 잠금 파일을 나이로 짐작해 지우지 않는다 — 두 쪽이 함께 지우다 서로의 새 잠금을 지우는 일이 없다)."""

    def __init__(self, lec):
        self.p = ledger_path(lec).with_name(ledger_path(lec).name + '.lock')
        self.f = None

    def _try(self):
        f = open(self.p, 'a+b')
        try:
            if os.name == 'nt':
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                if not self.p.exists() or os.fstat(f.fileno()).st_ino != os.stat(self.p).st_ino:
                    f.close()  # 잡는 사이 앞선 쪽이 이 파일을 지웠다 — 지워진 파일의 잠금은 아무도 막지 못한다. 다시 잡는다
                    return False
        except OSError:
            f.close()
            return False
        self.f = f
        return True

    def __enter__(self):
        self.p.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        while not self._try():
            if time.time() - t0 > LOCK_WAIT:
                raise ValueError(f'다른 쪽이 작업 분할 장부를 고치는 중입니다 — 잠시 뒤 같은 명령을 다시 실행합니다(잠금: {self.p})')
            time.sleep(0.2)
        return self

    def __exit__(self, *exc):
        try:
            if os.name != 'nt':
                self.p.unlink()  # 잠금을 쥔 채 지운다(기다리던 쪽은 _try 의 대조에서 다시 잡는다)
            if self.f:
                self.f.close()
            if os.name == 'nt':
                self.p.unlink()  # 다른 쪽이 열고 기다리는 중이면 지워지지 않는다 — 그대로 둔다
        except OSError:
            pass
        return False


def canon_kind(kind):
    k = str(kind or '').strip().casefold()
    return next((name for name, alias in KIND_ALIASES.items() if k in alias), str(kind or '').strip())


def interview_catalogs():
    import structure_edits as SE
    import upgrade_store as UP
    dims, _ = UP.migrate_dims(json.loads(read_text(ST.path('dimensions.json'))))
    qs, _ = UP.migrate_qs(json.loads(read_text(ST.path('questions.json'))))
    dims, qs, _, _ = SE.with_pending(dims, qs)
    return dims, qs


def document_language(row, questions=None):
    """Return the legacy JSON label map, including multi-select writing choices."""
    choices = WS.mapping(row.get('language', {}), 'language')
    if not choices:
        return ''
    if questions is None:
        _, questions = interview_catalogs()
    aspects = {a['id']: a for a in questions['aspects'] if a['id'].startswith('P1.')}
    labels = {}
    origins = row.get('origins', {})
    for key, value in sorted(choices.items()):
        field = f"{origins.get('language.' + key, row.get('document', 'document'))}.language.{key}"
        if key not in aspects:
            raise ValueError(f'{field}: unknown aspect')
        aspect = aspects[key]
        selected = WS.normalized(aspect, value, field)
        names = {opt['id']: opt['label'] for opt in aspect['options']}
        label = ', '.join(names[v] for v in selected) if isinstance(selected, list) else names[selected]
        labels[key] = {'choice': selected, 'label': label}
    for lock in questions.get('cross_locks', []):
        fields = [(key, allowed) for side in ('a', 'b') for key, allowed in lock[side].items()]
        if all(any(v in allowed for v in (choices[key] if isinstance(choices.get(key), list)
                   else [choices.get(key)])) for key, allowed in fields):
            sources = ', '.join(f"{origins.get('language.' + key, 'document')}.language.{key}" for key, _ in fields)
            raise ValueError(f"{sources}: {lock['note']}")
    return json.dumps(labels, ensure_ascii=False, separators=(',', ':'))


def style_project(answers, dims, questions, lecture, topics=()):
    from answers_to_plan import project_matches
    import structure as SX
    import upgrade_store as UP
    values, aspects, _ = SX.clean_answers(dims, questions, dict(
        answers, dimensions=UP.migrate_answers_dims(answers.get('dimensions') or {})))
    matches = project_matches(values, lecture, json.loads(read_text(ST.path('preferences.json'))), topics)
    return WS.project_selection(dict(answers, dimensions=values, aspects=aspects), questions, matches)


def style_bindings(led, package):
    """Collect bindings up to the nearest legacy boundary, in ancestor order."""
    bindings, seen, packs = [], set(), pack_map(led)
    while package:
        if package['id'] in seen:
            raise ValueError('작업 상속 경로에 순환이 있습니다')
        seen.add(package['id'])
        binding = package.get('style_binding')
        if binding:
            bindings.append(binding)
        elif package.get('document_scope'):
            break
        package = packs.get(package.get('parent'))
    return list(reversed(bindings))


def bound_document(lec, led, package):
    """Resolve current source bytes for a package, including inherited bindings."""
    bindings = style_bindings(led, package)
    if not bindings:
        raise ValueError('먼저 작업에 문서를 연결하세요(상세 인터뷰 답이 없는 글짓기면 메인이 쓰지 않고 isolated_writer.py 로 격리 집필합니다 — 스킬 3.2-3)')
    binding = bindings[-1]
    source = pathlib.Path(lec) / binding['answers_ref']
    answers = json.loads(read_text(source))
    rows = answers.get('document_styles') or []
    if not rows and binding.get('legacy_common_name'):
        rows = [{'document': binding['legacy_common_name'], 'style': '공통 양식 따르기'}]
    row = next((r for r in WS.document_rows(rows) if r['document_id'] == binding['document_id']), None)
    if row is None:
        raise ValueError(f"{binding['document_id']}: 연결된 문서를 답변에서 찾을 수 없습니다")
    dims, qs = interview_catalogs()
    project = style_project(answers, dims, qs, answers.get('lecture') or pathlib.Path(lec).name)
    effective = WS.merge_document_selection(project, row, bindings)
    packs = pack_map(led)
    current = package
    while current:
        own = current.get('style_binding')
        if own and own['document_id'] != row['document_id']:
            break
        if not own and current.get('document_scope'):
            break
        if 'document_reader_override' in current:
            effective['reader'] = current['document_reader_override']
            break
        if not own and current.get('reader'):
            inherited_bindings = style_bindings(led, current)
            if not inherited_bindings or inherited_bindings[-1]['document_id'] != row['document_id']:
                break
            effective['reader'] = current['reader']
            break
        if own and not effective['reader'] and current.get('reader_before_document'):
            effective['reader'] = current['reader_before_document']
            break
        current = packs.get(current.get('parent'))
    return binding, effective, row, answers, dims, qs


def compile_bound_document(lec, led, package, rules, acceptance):
    """Compile the live package selection with a separately verified production receipt."""
    binding, effective, _, _, _, _ = bound_document(lec, led, package)
    return WS.compile_writing_instruction(binding, package['id'], effective, rules, acceptance)


def describe_document(effective, dims, questions):
    from answers_to_plan import label_dim
    # Project-level "varies by document" is an unresolved choice in a preview.
    mixed = {k for k, v in effective['language'].items() if v == 'mixed'
             and effective['origins'].get('language.' + k) == 'project'}
    view = dict(effective, language={k: v for k, v in effective['language'].items() if k not in mixed})
    aspects = {a['id']: a for a in questions['aspects'] if a['id'].startswith('P1.')}
    dimensions = {d['id']: d for d in dims['dimensions'] if d['id'].startswith('audience_')}
    catalog = WS.Catalog({}, aspects, dimensions, questions.get('cross_locks', []), {})
    _, selected = WS.validate_selection(view, catalog, effective['document_id'])
    band = effective.get('audience_band') or WS.infer_audience_band(selected)
    fields = [label for key, label, _ in WS.BANDS if key == band]
    for key, value in selected.items():
        if key.endswith('_primary'):
            fields.append('주 대상 ' + label_dim(dims, key[:-8], value))
        else:
            fields.append(label_dim(dims, key, value))
    language = document_language(view, questions)
    if language:
        fields.extend(x['label'] for x in json.loads(language).values())
    fields.extend(aspects[k]['text'] + ' (문서에서 선택 필요)' for k in sorted(mixed))
    if effective.get('delivery_other') and effective['language'].get('P1.2.delivery') == 'other':
        fields.append(effective['delivery_other'])
    return fields, language


def update_document_display(lec, led, p):
    binding, effective, row, answers, dims, qs = bound_document(lec, led, p)
    fields, language = describe_document(effective, dims, qs)
    reader = effective['reader']
    if reader:
        p['reader'] = reader
    else:
        p.pop('reader', None)
    values = [row[k] for k in ('style', 'reference', 'note') if row.get(k)]
    values.extend(fields)
    if language:
        values.append(language)
    if row.get('inherit_project', row.get('style') == '공통 양식 따르기' or row.get('scope') in ('common', 'project')):
        base = answers.get('base_project') or {}
        if base:
            values.append(str(base.get('title') or base.get('id')))
        values.append(f"공통 선택과 참고 자료 — {binding['answers_ref']}")
    p['style'] = ' · '.join(values)


def refresh_document_branch(lec, led, p, previous_doc=None):
    affected = {p['style_binding']['document_id'], previous_doc}
    stack, seen = [(p, affected)], set()
    while stack:
        node, affected = stack.pop()
        if node['id'] in seen:
            raise ValueError('작업 상속 경로에 순환이 있습니다')
        seen.add(node['id'])
        binding = node.get('style_binding')
        if node is not p:
            if binding:
                if binding['document_id'] not in affected:
                    continue
                affected = {binding['document_id']}
            elif node.get('document_scope'):
                continue
        if binding and node.get('state') == 'open':
            update_document_display(lec, led, node)
        stack.extend((child, affected) for child in led['packages'] if child.get('parent') == node['id'])


def value_arg(v):
    """@파일 이면 그 파일의 글(끝 줄바꿈은 뗀다) — 셸이 따옴표 · 한글을 바꾸는 곳에서도 원문 그대로."""
    return read_text(v[1:]).rstrip(NL) if v.startswith('@') else v


def config():
    cfg = {'request_sources': ['materials/00_현황판.json'], 'topology': DEFAULT_TOPOLOGY, 'split_rules': DEFAULT_SPLIT_RULES, 'listen_ledger': True}
    p = ST.STORE / 'workpacks.json'
    if p.exists():
        doc = json.loads(read_text(p))
        if not isinstance(doc, dict):
            raise ValueError(f'workpacks.json 은 JSON 객체여야 합니다: {p}')
        for k in cfg:
            if k in doc:
                cfg[k] = doc[k]
    return copy.deepcopy(cfg)


def new_ledger(lec):
    cfg = config()
    sdir = SUMMARY_LEGACY if (pathlib.Path(lec) / SUMMARY_LEGACY).is_dir() else SUMMARY_NEW
    return {'version': VERSION, 'request_sources': [s for s in cfg['request_sources'] if isinstance(s, str)], 'summary_dir': sdir,
            'index_title': '작업별 정리', 'topology': cfg['topology'], 'split_rules': cfg['split_rules'], 'requests': [], 'packages': []}


_STAMP = {}  # 장부 파일을 읽은 때의 지문 — 저장할 때 그사이 다른 쪽이 고쳤는지 본다


def _stamp(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def valid_output_paths(paths):
    return isinstance(paths, list) and all(
        isinstance(item, str) and item.strip() == item and bool(item)
        and not pathlib.PureWindowsPath(item).drive and not pathlib.PureWindowsPath(item).root
        and not pathlib.PurePosixPath(item).is_absolute() and chr(92) not in item
        and all(part not in ('', '.', '..') for part in item.removesuffix('/').split('/')) and ':' not in item
        for item in paths)


def validate(doc, p):
    """장부의 꼴(값의 종류)을 본다 — 틀리면 ValueError. 뒤의 검사 · 관문이 엉뚱한 예외로 죽지 않게."""
    if not isinstance(doc, dict) or not isinstance(doc.get('requests'), list) or not isinstance(doc.get('packages'), list):
        raise ValueError(f'작업 분할 장부의 꼴이 다릅니다(requests · packages 목록이 있어야 함): {p}')
    if any(not isinstance(x, dict) for x in doc['requests'] + doc['packages']):
        raise ValueError(f'작업 분할 장부의 requests · packages 는 객체 목록이어야 합니다: {p}')

    def strs(v):
        return v is None or (isinstance(v, list) and all(isinstance(x, str) for x in v))
    for r in doc['requests']:
        if not isinstance(r.get('id'), str) or not isinstance(r.get('text'), str) or not strs(r.get('sources')) or not isinstance(r.get('no_work'), (str, type(None))):
            raise ValueError(f'작업 분할 장부의 요청은 id · text · no_work 가 글이어야 합니다: {p} — {str(r)[:60]}')
    for k in doc['packages']:
        if not isinstance(k.get('id'), str) or not all(strs(k.get(x)) for x in ('from', 'needs', 'with', 'undecided')):
            raise ValueError(f'작업 분할 장부의 묶음은 id 가 글이고 from · needs · with · undecided 가 글 목록이어야 합니다: {p} — {str(k)[:60]}')
        if not isinstance(k.get('parent'), (str, type(None))) or not isinstance(k.get('size'), (dict, type(None))) or not isinstance(k.get('prompt'), (dict, type(None))):
            raise ValueError(f'작업 분할 장부의 묶음 {k.get("id")} 의 parent · size · prompt 꼴이 다릅니다: {p}')
        if 'output_paths' in k and not valid_output_paths(k['output_paths']):
            raise ValueError(f'{k.get("id")}: output_paths는 레포 기준 파일 또는 폴더 경로 목록이어야 합니다')
        bad = [x for x in TEXT_KEYS if not isinstance(k.get(x), (str, type(None)))]
        if bad:  # 까닭 · 결과 같은 칸에 true 같은 값이 들어가면 「까닭이 있다」로 읽혀 빠진 요청을 가린다
            raise ValueError(f'작업 분할 장부의 묶음 {k.get("id")} 의 {" · ".join(bad)} 는 글이어야 합니다: {p}')
    t = doc.get('topology')
    if t is not None and (not isinstance(t, dict) or not isinstance(t.get('roles') or [], list) or any(not isinstance(r, dict) for r in t.get('roles') or [])):
        raise ValueError(f'작업 분할 장부의 topology 는 {{assumed, roles: [...]}} 꼴이어야 합니다: {p}')
    if not strs(doc.get('request_sources')) or not isinstance(doc.get('split_rules') or [], list):
        raise ValueError(f'작업 분할 장부의 request_sources(글 목록) · split_rules(목록) 꼴이 다릅니다: {p}')


def load(lec, create=False):
    p = ledger_path(lec)
    _STAMP[str(p)] = _stamp(p)
    if not p.exists():
        if create:
            return new_ledger(lec)
        raise ValueError(f'작업 분할 장부가 없습니다: {p} — workpacks.py init --lecture <작업폴더>')
    doc = json.loads(read_text(p))
    validate(doc, p)
    topology = doc.get('topology') or {}
    if (topology.get('roles') == DEFAULT_TOPOLOGY['roles']
            and topology.get('note') in (LEGACY_TOPOLOGY_NOTE, LEGACY_FOUR_TEAM_NOTE)):
        topology.update(assumed=False, note=DEFAULT_TOPOLOGY['note'])
    refresh_frozen(lec, doc)
    return doc


def unchanged(lec):
    """읽은 뒤 장부가 바뀌었으면 멈춘다. 정리본 · 지시문을 쓰기 전에도 부른다 — 거절될 저장 앞에 파일부터 써 놓지 않게."""
    p = ledger_path(lec)
    if str(p) in _STAMP and _stamp(p) != _STAMP[str(p)]:
        raise ValueError(f'작업 분할 장부가 읽은 뒤 바뀌었습니다(다른 쪽이 먼저 고침) — 덮어쓰지 않았습니다. 같은 명령을 다시 실행합니다: {p}')


def save(lec, led):
    """장부를 쓴다 — 읽은 뒤 다른 쪽이 먼저 고쳤으면 덮지 않고 멈춘다. 임시 파일에 쓴 뒤 바꿔치기해, 쓰다 끊겨도 옛 장부가 남는다."""
    p = ledger_path(lec)
    p.parent.mkdir(parents=True, exist_ok=True)
    key = str(p)
    unchanged(lec)
    tmp = p.with_name(p.name + f'.tmp{os.getpid()}')
    tmp.write_bytes((json.dumps(led, ensure_ascii=False, indent=1) + NL).encode('utf-8'))
    os.replace(tmp, p)
    _STAMP[key] = _stamp(p)


def listening(lec):
    p = pathlib.Path(lec).joinpath(*RECO_REL)
    if not p.exists():
        return False
    try:
        d = json.loads(read_text(p))
    except (OSError, ValueError):
        return True  # 추천 파일이 있는데 읽지 못하면 듣는 중으로 본다(닫혔다고 짐작하지 않는다)
    return isinstance(d, dict) and d.get('listening') not in (False, None)


def req_map(led):
    return {r.get('id'): r for r in led['requests']}


def pack_map(led):
    return {p.get('id'): p for p in led['packages']}


def children(led, pid):
    return [p for p in led['packages'] if p.get('parent') == pid]


def role_ids(led):
    t = led.get('topology') if isinstance(led.get('topology'), dict) else {}
    return [r.get('id') for r in t.get('roles') or [] if isinstance(r, dict)]


def main_role(led):
    t = led.get('topology') if isinstance(led.get('topology'), dict) else {}
    for r in t.get('roles') or []:
        if isinstance(r, dict) and r.get('main') is True:
            return r.get('id')
    return None


# ---------- 요청 모으기 ----------
FRAME_RE = re.compile(HEAD_RE.pattern[:-1] + r' <!-- workpacks:(\d+):([0-9a-f]{64}) -->$', re.MULTILINE)


def transcript(text):
    """Decode length-delimited records while leaving older headings readable."""
    parts, bodies, offset = [], {}, 0
    while match := FRAME_RE.search(text, offset):
        start = match.end() + 2
        end = start + int(match[3])
        body = text[start:end]
        intact_end = body.endswith(NL) or end == len(text) or text[end:end + 1] == NL
        if not intact_end or text[match.end():start] != NL * 2 or sha(body) != match[4]:
            raise ValueError(f'듣기 모드 말씀 {match[1]}의 원문 길이 또는 지문이 기록과 다릅니다')
        parts.extend((text[offset:match.start()], match[0].split(' <!-- workpacks:', 1)[0], NL))
        bodies[int(match[1])] = body
        offset = end
    parts.append(text[offset:])
    return ''.join(parts), bodies


def heard(lec):
    """듣기 모드 기록 → [(번호, 날짜, 원문)]. 번호가 1부터 차례로 이어지는 제목만 센다(말씀 속 같은 꼴 글에 흔들리지 않게)."""
    p = pathlib.Path(lec).joinpath(*HEARD_REL)
    if not p.exists():
        return []
    limit = None
    try:
        r = json.loads(read_text(pathlib.Path(lec).joinpath(*RECO_REL)))
        if isinstance(r, dict) and isinstance(r.get('heard'), int) and not isinstance(r.get('heard'), bool):
            limit = r['heard']
    except (OSError, ValueError):
        pass
    out, cur, want = [], None, 1
    text, bodies = transcript(read_text(p))
    for line in text.split(NL):
        m = HEAD_RE.match(line)
        if m and int(m.group(1)) == want and (limit is None or want <= limit):
            if cur:
                out.append(cur)
            cur, want = [want, m.group(2), []], want + 1
        elif cur:
            cur[2].append(line)
    if cur:
        out.append(cur)
    return [(n, d, bodies.get(n, NL.join(t).strip(NL))) for n, d, t in out]


def heard_problems(lec):
    """듣기 모드 기록을 믿고 읽을 수 있는가 → (경계가 모호한가, 문제 목록).
    말씀 안에 다음 번호의 제목과 같은 꼴 줄이 있으면 어디서 끊을지 알 수 없다 — 짐작으로 자르지 않고 알린다.
    적힌 말씀 수(00_추천.json 의 heard)보다 적게 읽히면(파일이 없어졌거나 제목이 바뀜) 빠진 것으로 알린다."""
    p = pathlib.Path(lec).joinpath(*HEARD_REL)
    limit = None
    try:
        r = json.loads(read_text(pathlib.Path(lec).joinpath(*RECO_REL)))
        if isinstance(r, dict) and isinstance(r.get('heard'), int) and not isinstance(r.get('heard'), bool):
            limit = r['heard']
    except (OSError, ValueError):
        pass
    try:
        lines = transcript(read_text(p))[0].split(NL) if p.exists() else []
    except ValueError as error:
        return True, [str(error)]
    nums = [int(m.group(1)) for m in (HEAD_RE.match(x) for x in lines) if m]
    twice = sorted({n for n in nums if nums.count(n) > 1 and (limit is None or n <= limit)})
    seq = 0  # 1부터 차례로 이어지는 제목의 수(적힌 말씀 수와 견준다 — 많아도 적어도 믿을 수 없다)
    for n in nums:
        if n == seq + 1:
            seq += 1
    out = []
    if twice:
        out.append(f'듣기 모드 기록에 말씀 {" · ".join(str(n) for n in twice)} 의 제목과 같은 꼴 줄이 두 번 이상 있어(말씀 안에 같은 꼴 줄) 어디서 끊을지 알 수 없습니다 — '
                   f'말씀을 장부에 올리지 않았습니다. 그 말씀은 요청 기록(request_sources)에 원문으로 올립니다: {p}')
    elif limit is not None and seq != limit:
        out.append(f'듣기 모드 기록의 말씀 수가 맞지 않습니다 — 적힌 수(00_추천.json 의 heard) {limit}개, 대화 요약에서 차례로 읽힌 제목 {seq}개. '
                   f'제목 줄이 바뀌었거나 파일이 옛것입니다. 맞을 때까지 말씀을 장부에 올리지 않습니다(잘못 합쳐진 원문이 굳지 않게): {p}')
        twice = [0]
    return bool(twice), out


def source_requests(lec, src):
    doc = json.loads(read_text(pathlib.Path(lec) / src))
    items = doc.get('requests') if isinstance(doc, dict) else doc
    if not isinstance(items, list):
        raise ValueError(f'요청 기록에 requests 목록이 없습니다: {src}')
    out = []
    for x in items:
        if not isinstance(x, dict) or not isinstance(x.get('id'), str) or not isinstance(x.get('text'), str) or not ID_RE.match(x['id']):
            raise ValueError(f'요청 기록의 항목은 {{id, text}} 여야 합니다: {src} — {str(x)[:60]}')
        out.append((x['id'], x['text'].strip(NL), x.get('date')))
    return out


def sync(lec, led):
    """요청 기록 · 듣기 모드 말씀을 장부에 올린다 → (새로 올린 id 목록, 오류 목록). 이미 올린 원문은 고치지 않는다."""
    added, errors, by_id = [], [], req_map(led)
    for src in led.get('request_sources') or []:
        if not (pathlib.Path(lec) / src).exists():
            # 아직 없는 요청 기록은 건너뛴다(듣기 모드 기록만 있는 일). 요청을 올린 적이 있는 기록이 사라졌으면 새 요청을 볼 수 없으므로 알린다
            if any(str(s).startswith(f'requests:{src}#') for r in led['requests'] for s in r.get('sources') or []):
                errors.append(f'요청을 올렸던 요청 기록이 없습니다(옮겼거나 이름이 바뀜): {src} — 새 자리를 장부의 request_sources 에 적습니다')
            continue
        try:
            items = source_requests(lec, src)
        except (OSError, ValueError) as e:
            errors.append(f'요청 기록을 읽지 못했습니다: {src} ({e})'); continue
        for rid, text, date in items:
            tag = f'requests:{src}#{rid}'
            if rid in by_id:
                if by_id[rid].get('text') != text:
                    if any(str(s).startswith(f'requests:{src}#') for s in by_id[rid].get('sources') or []):
                        errors.append(f'요청 {rid} 의 원문이 장부와 다릅니다({src}) — 원문은 고치지 않습니다. 새 말씀이면 새 번호로 올립니다')
                    else:
                        errors.append(f'요청 번호 {rid} 가 겹칩니다({src}) — 장부의 {rid} 는 다른 데서 올린 요청입니다. 요청 기록의 번호를 바꿔 올립니다')
                elif tag not in by_id[rid].setdefault('sources', []):
                    by_id[rid]['sources'].append(tag)
                continue
            r = {'id': rid, 'text': text, 'sha256': sha(text), 'sources': [tag]}
            if date:
                r['date'] = date
            led['requests'].append(r); by_id[rid] = r; added.append(rid)
    taken = {r.get('heard') for r in led['requests'] if r.get('heard')}
    vague, herr = heard_problems(lec)
    errors += herr

    def same_event(x, date):
        """같은 원문의 요청 기록 항목과 듣기 말씀을 한 요청으로 합쳐도 되는가 — 이미 끝났거나 작업 없음으로 닫은 요청, 다른 날의 요청에는 합치지 않는다
        (같은 말을 다시 한 것은 새 요청이다)."""
        if x.get('heard') or str(x.get('no_work') or '').strip():
            return False
        if x.get('date') and date and str(x['date'])[:10] != str(date)[:10]:
            return False
        mine = [p for p in led['packages'] if x.get('id') in (p.get('from') or [])]
        return not mine or any(p.get('state') == 'open' for p in mine)
    said = [] if vague else heard(lec)
    last = max((n for n, _, _ in said), default=0)
    for n, date, text in said:
        if n in taken:
            r = next(x for x in led['requests'] if x.get('heard') == n)
            tail_note = n == last and text.startswith(str(r.get('text')) + NL)  # 마지막 말씀 블록 아래에 정리 글을 덧붙인 것(스킬 3.0 의 2) — 원문을 고친 것이 아니다
            if r.get('text') != text and not tail_note:
                errors.append(f'듣기 모드 말씀 {n} 의 원문이 장부({r.get("id")})와 다릅니다 — 대화 요약의 원문 기록은 고쳐 쓰지 않습니다')
            continue
        r = next((x for x in led['requests'] if x.get('text') == text and same_event(x, date)), None)
        if r is None:
            rid = f'H{n:02d}'
            while rid in by_id:
                rid += 'a'
            r = {'id': rid, 'text': text, 'sha256': sha(text), 'sources': [], 'date': date}
            led['requests'].append(r); by_id[rid] = r; added.append(rid)
        r['heard'] = n
        r.setdefault('sources', []).append(f'heard:{n}')
        taken.add(n)
    return added, errors


def valid_pack(p):
    return not p.get('unverified') and isinstance(p.get('id'), str) and bool(ID_RE.match(p['id'])) and bool(str(p.get('title') or '').strip()) and p.get('state') in STATES


def unplaced(led):
    """어느 작업에도 배치되지 않은 요청. 꼴이 틀린 묶음(이름 · 상태 없음)과 까닭 없이 뺀 묶음은 배치로 세지 않는다 — 그런 묶음에만 걸린 요청은 빠진 것이다."""
    used = {r for p in led['packages'] if valid_pack(p) and not (p.get('state') == 'dropped' and not str(p.get('open_reason') or '').strip())
            for r in p.get('from') or []}
    return [r for r in led['requests'] if r.get('id') not in used and not str(r.get('no_work') or '').strip()]


def heard_sync(lec):
    """recommend.py listen 이 말씀을 적은 뒤 부른다 — 장부가 없으면 만들고 말씀을 올린다. → (배치 안 된 요청 수, 오류 목록). 듣기는 닫지 않는다.
    데이터 폴더 workpacks.json 에 "listen_ledger": false 를 두면 장부가 없는 작업 폴더에는 새로 만들지 않는다(이미 있는 장부에는 올린다)."""
    if not ledger_path(lec).exists() and config().get('listen_ledger') is False:
        return None, []
    with Lock(lec):  # 다른 쪽이 장부를 고치는 중이면 기다린다(읽기부터 저장까지 한 번에 하나만)
        led = load(lec, create=True)
        _, errors = sync(lec, led)
        save(lec, led)
    return len(unplaced(led)), errors


def live_kids(led, pid):
    """빼지 않은 하위 작업 — 나눴는지 · 맨 끝 단위인지는 이것으로 본다(다 뺀 하위 작업만 남은 묶음은 나누지 않은 묶음이다)."""
    return [k for k in children(led, pid) if k.get('state') != 'dropped']


def leaves(led, pid, seen=None):
    """이 묶음 아래의 맨 끝 조각들(빼지 않은 것) — 몇 단계로 나눴든 실제로 넘길 단위."""
    seen, out = (seen or set()) | {pid}, []
    for k in live_kids(led, pid):
        if k.get('id') in seen:
            continue  # 서로를 가리키는 상위 작업(고리)은 check 가 따로 알린다
        below = leaves(led, k.get('id'), seen)
        out += below if below else [k]
    return out


# ---------- 작업별 정리 ----------
def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\s]+', '_', str(s)).strip('_.')
    return s[:60] or '작업'


def summary_dir(lec, led):
    return pathlib.Path(lec) / (led.get('summary_dir') or SUMMARY_NEW)


def extra_lines(led, p):
    """기본 꼴(이름 · 한 줄 상태 · 작업 지시 · 요청 원문) 뒤에 붙는 줄 — 값이 있는 것만."""
    L, packs = [], pack_map(led)
    roles = {r.get('id'): r.get('name') for r in (led.get('topology') or {}).get('roles') or [] if isinstance(r, dict)}
    info = []
    if p.get('state') in ('done', 'dropped'):
        info.append(f'- 상태: {STATE_KO[p["state"]]}')
    if p.get('owner') or p.get('exec'):
        who = ' · '.join(x for x in (roles.get(p.get('owner'), p.get('owner')), p.get('agent'), p.get('model'), p.get('effort'), p.get('exec')) if x)
        info.append(f'- 맡는 쪽: {who}')
    for key, name in (('reader', '읽는 이'), ('outputs', '산출물'), ('start_when', '시작 조건')):
        if p.get(key):
            info.append(f'- {name}: {p[key]}')
    if p.get('undecided'):
        info.append('- 미확정(실행자가 정하지 않는다): ' + ' · '.join(p['undecided']))
    if p.get('parent'):
        info.append(f'- 상위 작업: {p["parent"]} {packs.get(p["parent"], {}).get("title", "")}'.rstrip())
    kids = children(led, p.get('id'))
    if kids:
        info.append('- 하위 작업: ' + ' · '.join(f'{k.get("id")} {k.get("title")}' for k in kids))
        if p.get('split_basis'):
            info.append(f'- 나눈 근거: {p["split_basis"]}')
    for key, name in (('needs', '앞선 작업'), ('with', '함께 가는 작업')):
        if p.get(key):
            info.append(f'- {name}: ' + ' · '.join(f'{x} {packs.get(x, {}).get("title", "")}'.rstrip() for x in p[key]))
    if p.get('after_listen'):
        info.append('- 시작: 사전 인터뷰(듣기)를 닫은 뒤')
    if isinstance(p.get('prompt'), dict) and p['prompt'].get('path'):
        info.append(f'- 지시문: {p["prompt"]["path"]}' + (' (넘길 준비됨)' if p['prompt'].get('ready') else ' (쓰는 중)'))
    if isinstance(p.get('handed'), dict) and p['handed'].get('to'):
        info.append(f'- 넘김: {p["handed"]["to"]} · {p["handed"].get("at", "")}'.rstrip(' ·'))
    if p.get('inferred'):
        info.append(f'- 요청 없이 넣은 까닭(추론): {p["inferred"]}')
    if info:
        L += ['', f'## 작업 정보 ({p.get("id")})', ''] + info
    if str(p.get('result') or '').strip():
        L += ['', '## 결과', '', p['result']]
    if str(p.get('open_reason') or '').strip():
        L += ['', '## 미완료 사유', '', p['open_reason']]
    return L


def render_summary(led, p, memo=''):
    reqs = req_map(led)
    out = f'# {p.get("title")}{NL}{NL}{p.get("status") or STATE_KO.get(p.get("state"), "")}{NL}{NL}## 작업 지시{NL}{NL}{p.get("instruction") or ""}{NL}{NL}'
    body = (NL + NL).join(f'{r} · {reqs[r]["text"]}' for r in p.get('from') or [] if r in reqs)
    if body:
        out += NL + body + NL
    extra = extra_lines(led, p)
    if extra:
        out += NL.join(extra) + NL
    if memo:
        out += NL + memo
    return out


def memo_of(text, skip=0):
    """정리본 끝에 손으로 덧붙인 「## 메모」부터의 글. skip = 도구가 만든 글(요청 원문 등) 안에 있는 같은 꼴 줄의 수 — 그만큼은 메모로 세지 않는다."""
    i = -1
    for _ in range(skip + 1):
        i = text.find(NL + '## 메모' + NL, i + 1)
        if i < 0:
            return ''
    return text[i + 1:]


def own_memo(led, p, old):
    """이 정리본에 손으로 덧붙인 메모 — 요청 원문에 「## 메모」 줄이 들어 있어도 그것을 메모로 잘못 가져와 되풀이해 붙이지 않는다.
    건너뛸 수는 지금 파일에 실제로 들어 있는 도구의 글(요청 원문 · 작업 지시 · 결과 · 미완료 사유)에서만 센다 —
    방금 새로 이은 요청은 아직 파일에 없으므로 세지 않는다(세면 하나뿐인 손 메모를 건너뛰어 지운다)."""
    reqs = req_map(led)
    parts = [f'{r} · {reqs[r]["text"]}' for r in p.get('from') or [] if r in reqs]
    for key, heading in [('instruction', '작업 지시'), ('result', '결과'), ('open_reason', '미완료 사유')]:
        value = str(p.get(key) or '')
        block = f'{NL}## {heading}{NL}{NL}{value}{NL}'
        if value and block in old:
            parts.append(value)
    return memo_of(old, sum((NL + c + NL).count(NL + '## 메모' + NL) for c in parts if c and c in old))


def render_index(led, head=(), tail='', pin=False):
    L = [f'# {led.get("index_title") or "작업별 정리"}', ''] + (list(head) + [''] if head else [])

    def part(x):  # 수는 수로(100 이 99 뒤) · 글자는 add 가 번호를 매기는 차례로(a … z 다음이 aa) · 글자 뒤 수는 그 안에서(g1 … g5 는 g 자리)
        if x.isdigit():
            return (0, int(x), 0, '')
        m = re.fullmatch(r'([A-Za-z]+)(\d*)', x)
        if not m:
            return (2, 0, 0, x)
        n = 0
        for ch in m.group(1).lower():
            n = n * 26 + ord(ch) - 96
        return (1, n, int(m.group(2) or 0), '')

    def order(ip):  # 정리본 파일 이름의 번호 순(= 묶음 번호 순) — 하위 단위가 상위 묶음 바로 아래에 온다. 같으면 장부 순
        return ([part(x) for x in pathlib.PurePosixPath(ip[1].get('summary') or '').name.split('_', 1)[0].split('-')], ip[0])
    rows = [f'- [{p.get("title")}](./{pathlib.PurePosixPath(p["summary"]).name}) — {p.get("status") or STATE_KO.get(p.get("state"), "")}'
            for _, p in sorted(enumerate(led['packages']), key=order) if p.get('summary')]
    if pin:  # 손으로 단 같은 꼴 링크 줄이 목록 밖에 있다 — 도구의 목록이 어디부터 어디까지인지 표시해 둔다(다음에 헷갈리지 않게)
        rows = [INDEX_BEGIN] + rows + [INDEX_END]
    return NL.join(L + rows) + NL + tail


def index_hand(text, names):
    """목록 파일에서 손으로 쓴 글 → (목록 앞의 글 줄들, 목록 뒤의 글, 표시를 둘지). 다시 써도 그대로 둔다.
    도구가 바꾸는 것은 도구의 목록 한 덩어리뿐이다 — 머리말 · 원문 대조 같은 글과, 그 덩어리 밖에 손으로 단 링크 줄(같은 정리본을 가리켜도)은 남는다.
    덩어리 찾기: 표시(INDEX_BEGIN · INDEX_END)가 있으면 그 사이. 없으면 장부의 정리본을 가리키는 줄(「- [이름](./<정리본 파일>)」)이 이어진 덩어리 가운데
    가장 긴 것 — 목록 위나 아래에 손으로 단 한두 줄을 목록으로 잘못 보지 않게. 덩어리 밖에 같은 꼴 줄이 있으면 표시를 두게 한다.
    가장 긴 덩어리가 여럿이면(단계별로 나눠 손으로 쓴 목록) None — 도구가 그 파일을 고치지 않는다(줄을 옮기거나 겹쳐 쓰지 않게)."""
    lines = text.split(NL)
    if lines and lines[0].startswith('# '):
        lines = lines[2:] if len(lines) > 1 and lines[1] == '' else lines[1:]

    def ours(line):  # 파일 이름에 괄호가 있어도 읽는다(이름 전체로 대조)
        return line.startswith('- [') and any(f'](./{n})' in line for n in names)

    def cut(first, end, pin):
        head, rest = lines[:first], lines[end:]
        while head and not head[-1].strip():
            head.pop()
        return head, (NL.join(rest) if any(x.strip() for x in rest) else ''), pin
    if INDEX_BEGIN in lines and INDEX_END in lines[lines.index(INDEX_BEGIN):]:
        a = lines.index(INDEX_BEGIN)
        return cut(a, lines.index(INDEX_END, a) + 1, True)
    runs, i = [], 0
    while i < len(lines):
        if ours(lines[i]):
            j = i
            while j < len(lines) and ours(lines[j]):
                j += 1
            runs.append((i, j)); i = j
        else:
            i += 1
    if not runs:
        return [], (NL.join(lines) if any(x.strip() for x in lines) else ''), False
    top = max(r[1] - r[0] for r in runs)
    if sum(1 for r in runs if r[1] - r[0] == top) > 1:  # 길이가 같은 덩어리가 여럿(단계별로 나눠 쓴 목록 등) — 어느 것이 도구의 목록인지 짐작하지 않는다
        return None
    first, end = next(r for r in runs if r[1] - r[0] == top)
    for name in names:
        if sum(f'](./{name})' in line for line in lines[first:end]) > 1:
            return None
    return cut(first, end, len(runs) > 1)


def index_now(lec, led):
    """(목록 파일, 지금 있어야 할 내용). 내용이 None 이면 손으로 관리하는 목록이라 도구가 쓰지 않는다."""
    idx = summary_dir(lec, led) / INDEX_NAME
    names = {pathlib.PurePosixPath(p['summary']).name for p in led['packages'] if p.get('summary')}
    got = index_hand(read_text(idx), names) if idx.exists() else ([], '', False)
    return idx, (render_index(led, *got) if got else None)


def write_summaries(lec, led):
    """정리본과 목록을 장부대로 쓴다 → 바뀐 파일 목록. 그대로 올린(frozen) 정리본은 고치지 않는다."""
    lec, changed = pathlib.Path(lec), []
    unchanged(lec)  # 장부가 그사이 바뀌었으면 파일을 쓰기 전에 멈춘다
    d = summary_dir(lec, led)
    d.mkdir(parents=True, exist_ok=True)
    stored = ledger_path(lec)
    previous = json.loads(read_text(stored)) if stored.exists() else led
    previous_packs = pack_map(previous)
    for i, p in enumerate(led['packages'], 1):
        if not p.get('summary'):
            # 파일 이름의 번호는 묶음 번호를 따른다(W02 → 02_ · 하위 단위 W02-a → 02-a_ · 그 아래 W02-a-b → 02-a-b_). 그 꼴이 아니거나 이미 있는 이름이면 다음 빈 번호
            used = {pathlib.PurePosixPath(x['summary']).name for x in led['packages'] if x.get('summary')}
            m = re.fullmatch(r'[Ww](\d+)((?:-[A-Za-z0-9]+)*)', str(p.get('id')))
            name = f'{int(m.group(1)):02d}{m.group(2) or ""}_{safe_name(p.get("title"))}.md' if m else ''
            if not name or name in used or (d / name).exists():
                heads = {x.split('_', 1)[0] for x in used} | {f.name.split('_', 1)[0] for f in d.glob('*.md')}
                n = next(k for k in itertools.count(i) if f'{k:02d}' not in heads)
                name = f'{n:02d}_{safe_name(p.get("title"))}.md'
            p['summary'] = f'{led.get("summary_dir") or SUMMARY_NEW}/{name}'
        if p.get('frozen'):
            continue
        f = lec / p['summary']
        old = read_text(f) if f.exists() else ''
        prior = previous_packs.get(p['id'])
        memo = own_memo(previous, prior, old) if prior else own_memo(led, p, old)
        new = render_summary(led, p, memo)
        if new != old:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(new.encode('utf-8')); changed.append(p['summary'])
    idx, new = index_now(lec, led)
    if new is not None and (not idx.exists() or read_text(idx) != new):
        idx.write_bytes(new.encode('utf-8')); changed.append(rel(lec, idx))
    return changed


def parse_summary(text, known):
    """손으로 만든 정리본 → (이름, 한 줄 상태, 작업 지시, 요청 id 목록) 또는 None."""
    m = re.match(r'# (.+)\n\n(.*)\n\n## 작업 지시\n\n', text)
    if not m:
        return None
    rest = text[m.end():]
    instr = rest.split(NL * 3, 1)[0].rstrip(NL)
    # Hide complete quoted multiline requests before looking for other IDs inside them.
    body = rest
    for request in known.values():
        raw = request['text']
        if NL in raw and raw in body:
            body = body.replace(raw, '본문')
    ids = [x.group(1) for x in re.finditer(r'(?m)^([A-Za-z][A-Za-z0-9_\-]*) · ', body) if x.group(1) in known]
    return m.group(1).strip(), m.group(2).strip(), instr, list(dict.fromkeys(ids))


def adopt(lec, led, sdir=None):
    """이미 있는 작업별 정리본을 장부에 올린다 → (올린 수, 알림). 파일은 고치지 않는다."""
    lec, notes, n = pathlib.Path(lec), [], 0
    if sdir:
        new = pathlib.PurePosixPath(str(sdir).replace(chr(92), '/')).as_posix().rstrip('/')
        if not (lec / new).is_dir():
            raise ValueError(f'정리본 폴더가 없습니다(작업 폴더 기준 경로): {new}')
        if new != led.get('summary_dir') and any(p.get('summary') for p in led['packages']):
            raise ValueError(f'이미 정리본이 있는 장부의 정리본 폴더는 바꾸지 않습니다({led.get("summary_dir")} → {new}) — 목록의 링크가 끊깁니다. 파일을 지금 폴더로 옮긴 뒤 올립니다')
        led['summary_dir'] = new
    d = summary_dir(lec, led)
    if not d.is_dir():
        return 0, [f'정리본 폴더가 없습니다: {d}']
    idx = d / INDEX_NAME
    if idx.exists():
        first = read_text(idx).split(NL, 1)[0]
        if first.startswith('# '):
            led['index_title'] = first[2:].strip()
    known, have = req_map(led), {p.get('summary') for p in led['packages']}
    ids = {p.get('id') for p in led['packages']}
    for f in sorted(d.glob('*.md')):
        r = rel(lec, f)
        if f.name == INDEX_NAME or r in have:
            continue
        text = read_text(f)
        got = parse_summary(text, known)
        if not got:
            notes.append(f'정리본 꼴을 읽지 못해 건너뜀: {r}'); continue
        # 파일 이름의 번호가 묶음 번호다(10_ → W10 · 하위 단위 10-a_ → W10-a — 도구가 만드는 이름과 같은 꼴)
        m = re.match(r'(\d+)((?:-[A-Za-z0-9]+)*)_', f.name)
        pid = f'W{int(m.group(1)):02d}{m.group(2) or ""}' if m else f'W{len(led["packages"]) + 1:02d}'
        while pid in ids:
            pid += 'a'
        # 손으로 만든 정리본은 쓴 쪽의 것이다 — 잠가 두고(frozen) 도구가 고치지 않는다. 이름 · 한 줄 상태 · 작업 지시 · 요청은 그 파일이 기준(refresh_frozen)
        p = {'id': pid, 'title': got[0], 'status': got[1], 'state': 'open', 'from': got[3], 'instruction': got[2], 'summary': r, 'frozen': True}
        if not got[3]:
            notes.append(f'{pid}: 정리본에 요청 원문이 없습니다 — 그 파일에 「<요청 id> · 」 로 시작하는 줄을 더해 잇거나(잠긴 정리본은 place 가 아니라 파일이 기준), '
                         f'요청 없이 넣은 작업이면 set {pid} inferred=<까닭>')
        led['packages'].append(p); ids.add(pid); n += 1
    for p in led['packages']:  # 하위 단위의 정리본(10-a_ · 10-a-b_)이면 바로 위 묶음(W10 · W10-a)에 잇는다
        up = str(p.get('id')).rpartition('-')[0]
        if up and up in ids and not p.get('parent') and re.fullmatch(r'W\d+(?:-[A-Za-z0-9]+)+', str(p.get('id'))):
            p['parent'] = up
    if n:
        notes.append(f'손으로 만든 정리본 {n}개는 잠가 둡니다(frozen — 파일을 고치지 않고, 이름 · 상태 · 요청은 그 파일을 따라갑니다). 도구가 맡게 하려면 set <묶음> frozen=false')
    return n, notes


def refresh_frozen(lec, led):
    """잠근(frozen) 정리본은 파일이 기준이다 — 손으로 고친 이름 · 한 줄 상태 · 작업 지시 · 요청 번호를 장부로 가져온다.
    요청 번호도 파일을 그대로 따른다: 파일에서 뺀 요청은 장부에서도 빠진다(잘못 이은 요청을 파일에서 지우면 다시 「배치 안 됨」으로 돌아간다)."""
    known = req_map(led)
    for p in led['packages']:
        p.pop('unverified', None)
        if not p.get('frozen') or not p.get('summary'):
            continue
        f = pathlib.Path(lec) / str(p['summary'])
        try:
            got = parse_summary(read_text(f), known) if f.is_file() else None
        except (OSError, ValueError):
            got = None
        if got:
            if p.get('state') in ('done', 'dropped'):
                got = (*got[:3], [rid for rid in got[3] if rid in (p.get('from') or [])])
            p['title'], p['status'], p['instruction'], p['from'] = got[0], got[1], got[2], got[3]
        else:  # 잠근 정리본이 없어졌거나 꼴을 읽지 못한다 — 그 파일에 적혀 있던 요청 배치를 믿지 않는다(valid_pack: 관문이 「배치 안 됨」으로 막는다)
            p['unverified'] = True


# ---------- 지시문 ----------
def prompt_path(p):
    return f'{PROMPT_DIR}/{p.get("id")}_{safe_name(p.get("title"))}.md'


def inherited(led, p, key):
    """이 묶음의 값, 비었으면 상위 묶음의 값(하위 단위는 맡는 쪽 · 실행 · 읽는 이 · 산출물 · 듣기 뒤 시작을 상위에서 물려받는다)."""
    q, packs, seen = p, pack_map(led), set()
    doc = None
    while q and q.get('id') not in seen:
        binding = q.get('style_binding') or {}
        if key in ('reader', 'style') and binding:
            if doc and binding['document_id'] != doc:
                return q.get('reader_before_document') if key == 'reader' else None
            doc = binding['document_id']
        v = q.get(key)
        if v not in (None, '', [], {}, False) and (not isinstance(v, str) or v.strip()):
            return v
        if key in ('reader', 'style') and q.get('document_scope'):
            break
        seen.add(q.get('id'))
        q = packs.get(q.get('parent'))
    return None


def tool_part(text):
    """도구가 만든 지시문에서 도구의 「## 작업 지시」 뒤의 글(작업 지시 글과 직접 쓰는 절들).
    같은 꼴 제목이 여럿이면 그 뒤에 직접 쓰는 세 절이 차례로 다 나오는 것 가운데 마지막을 고른다 —
    요청 원문 안의 같은 꼴 줄(앞쪽)에도, 직접 쓴 절 안에 소제목으로 넣은 같은 꼴 줄(뒤쪽)에도 흔들리지 않게."""
    hit = None
    for x in re.finditer(r'(?m)^## 작업 지시$', text):
        rest, pos = text[x.end():], 0
        for name in FREE_SECTIONS:
            k = re.search(r'(?m)^## ' + re.escape(name) + '$', rest[pos:])
            if not k:
                break
            pos += k.end()
        else:
            hit = x
    return text[hit.end():] if hit else None


def header_hash(text):
    part = tool_part(text)
    if part is None:
        return None
    start = len(text) - len(part)
    end = re.search(r'(?m)^## ' + re.escape(FREE_SECTIONS[0]) + '$', part)
    return sha(text[:start + end.start()]) if end else None


def lost_lines(old, new):
    """지시문을 다시 짜면 사라질 직접 쓴 줄. 도구가 만든 꼴(「## 작업 지시」와 직접 쓰는 절)이 아니면 글 전체가 대상이다.
    「## 돌려줄 것」에 손으로 더한 줄도 대상이다(도구가 만든 줄은 새 글에 그대로 있어 걸리지 않는다)."""
    part = tool_part(old)
    k = re.search(r'(?m)^## (?:' + '|'.join(re.escape(x) for x in FREE_SECTIONS) + ')', part) if part is not None else None
    region, keep = (part[k.start():] if k else old), set(new.split(NL))
    blank = {f'{TODO} — {FREE_WHO[n]})' for n in FREE_SECTIONS} | {TODO + ' — 메인)'}  # 도구가 넣은 「아직 안 씀」 표시 줄만 뺀다(그 말이 들어간 손 글은 지키는 대상)
    return [line for line in region.split(NL) if line.strip() and line not in keep and line.strip() not in blank]


def free_bodies(text):
    """지시문 파일에서 직접 쓴 세 절의 글."""
    out, text = {}, (tool_part(text) or text)
    for name in FREE_SECTIONS:
        m = re.search(r'(?m)^## ' + re.escape(name) + r'\n', text)
        if not m:
            continue
        rest = text[m.end():]
        nxt = re.search(r'(?m)^## (?:' + '|'.join(re.escape(x) for x in FREE_SECTIONS + ('돌려줄 것',)) + r')\n', rest)
        out[name] = (rest[:nxt.start()] if nxt else rest).strip(NL)
    return out


def sections(text):
    """「## 제목」 절 목록 → [(제목, 글)]. 코드 블록(```) 안의 줄은 제목으로 세지 않는다."""
    out, cur, fenced = [], None, False
    for line in text.split(NL):
        if line.startswith('```'):
            fenced = not fenced
        if line.startswith('## ') and not fenced:
            cur = [line[3:].strip(), []]
            out.append(cur)
        elif cur:
            cur[1].append(line)
    return [(h, NL.join(b)) for h, b in out]


def spec_head(text):
    """손으로 쓴 배정 명세의 머리 줄(「- 칸: 값」) → {칸: 값}. 첫 「## 」 절 앞까지만 본다."""
    out = {}
    for line in text.split(NL):
        if line.startswith('## '):
            break
        m = re.match(r'- ([^:]{1,20}): (.+)$', line)
        if m:
            out[m.group(1).strip()] = m.group(2).strip()
    return out


def names_unit(heading, pid):
    """절 제목이 이 묶음 번호를 가리키는가 — 번호 그대로, 또는 범위(「W05-a ~ W05-f」 · 「W05-g1 ~ W05-g5」)."""
    if re.search(r'(?<![\w\-])' + re.escape(pid) + r'(?![\w\-])', heading):
        return True
    up, _, tail = pid.rpartition('-')
    m = re.fullmatch(r'([A-Za-z]+)(\d*)', tail)
    if not up or not m:
        return False

    def num(s):  # a → 1 … z → 26, aa → 27 … — add 가 하위 번호를 매기는 차례와 같다(z 다음이 aa)
        n = 0
        for ch in s.lower():
            n = n * 26 + ord(ch) - 96
        return n
    for a, b in re.findall(re.escape(up) + r'-([A-Za-z]+\d*)\s*~\s*' + re.escape(up) + r'-([A-Za-z]+\d*)', heading):
        x, y = re.fullmatch(r'([A-Za-z]+)(\d*)', a), re.fullmatch(r'([A-Za-z]+)(\d*)', b)
        if not any((x.group(2), y.group(2), m.group(2))):
            if num(x.group(1)) <= num(m.group(1)) <= num(y.group(1)):  # 글자 범위(a ~ f · y ~ ab)
                return True
        elif all((x.group(2), y.group(2), m.group(2))) and x.group(1) == y.group(1) == m.group(1):
            if int(x.group(2)) <= int(m.group(2)) <= int(y.group(2)):  # 숫자 범위(g1 ~ g5)
                return True
    return False


def scope_ids(heading, known):
    standard = re.findall(r'(?<![A-Za-z0-9_-])W[0-9]+(?:-[A-Za-z0-9]+)*', heading)
    explicit = re.search(r'\s+—\s+([A-Za-z][A-Za-z0-9_-]*)$', heading)
    custom = [pid for pid in known if names_unit(heading, pid)]
    return set(standard + custom + ([explicit[1]] if explicit else []))


def prompt_sections(text, external, only=None, child=False, known=()):
    """검사할 실행 프롬프트 절들 → (절 목록, 문제 목록).
    only(묶음 번호)를 주면 제목이 그 번호를 가리키는 절만 본다 — 한 명세 파일에 하위 단위의 실행 프롬프트가 여럿일 때.
    하위 단위(child)는 자기 절이 꼭 있어야 한다(없으면 다른 단위의 절로 대신하지 않는다). 하위 단위가 아니면 자기 번호의 절이 없을 때 모든 절."""
    secs = [(h, b) for h, b in sections(text) if (h.startswith('실행 프롬프트') if external else h == '실행 프롬프트')]
    if only:
        mine = [(h, b) for h, b in secs if names_unit(h, only)]
        if child and not mine:
            return [], [f'이 단위({only})의 「## 실행 프롬프트」 절이 명세에 없습니다 — 절 제목에 단위 번호를 적습니다(예: 「## 실행 프롬프트 — {only} …」)']
        if not mine:
            secs = [(h, b) for h, b in secs if all(unit.startswith(only + '-') for unit in scope_ids(h, known))]
        secs = mine or secs
    return (secs, []) if secs else ([], ['「## 실행 프롬프트」 절이 없습니다'])


def section_has_text(body):
    for line in body.split(NL):
        line = re.sub(r'^\s*(?:\d+[.)]|[-*+•>])?\s*(?:\[[ xX]?\])?\s*', '', line)
        if line.strip(' `*_☐☑☒□✓✔'):
            return True
    return False


def missing_labels(secs):
    """실행 프롬프트 절마다 빠진 줄 · 내용이 빈 줄 → 문제 목록."""
    out, label = [], r'^\s*(?:[-*] ?)?(?:\*\*)?(?:%s)(?:\*\*)?\s*(?::|$)'
    for h, b in secs:
        lines, miss, empty = b.split(NL), [], []
        for x in PROMPT_LABELS:
            i = next((n for n, line in enumerate(lines) if re.match(label % re.escape(x), line)), None)
            if i is None:
                miss.append(x); continue
            body = [lines[i].split(':', 1)[1] if ':' in lines[i] else '']
            for line in lines[i + 1:]:
                if re.match(label % '|'.join(re.escape(y) for y in LABEL_ALL), line):
                    break
                body.append(line)
            if not any(re.sub(r'^\s*(?:\d+[.)]|[-*+•>])?\s*(?:\[[ xX]?\])?\s*', '', y).strip(' `*_') for y in body):  # 빈 글머리표 · 번호 · 빈 체크 칸만 있는 줄은 내용이 아니다
                empty.append(x)
        if miss:
            out.append(f'「## {h}」 에 빠진 줄: {" · ".join(miss)}')
        if empty:
            out.append(f'「## {h}」 에 이름만 있고 내용이 빈 줄: {" · ".join(empty)}')
    return out


def adopt_prompts(lec, led, pdir):
    """손으로 쓴 배정 명세(묶음마다 한 파일 — NN_<이름>.md)를 그 묶음의 지시문으로 잇는다 → (이은 수, 알림). 파일은 고치지 않는다."""
    lec, notes, n = pathlib.Path(lec), [], 0
    d = lec / pdir
    if not d.is_dir():
        return 0, [f'배정 명세 폴더가 없습니다: {d}']
    packs = pack_map(led)
    known = {p.get('summary') for p in led['packages']}  # 정리본과 명세를 한 폴더에 둔 때 — 정리본을 명세로 잇지 않는다
    found = {}
    for f in sorted(d.glob('*.md')):
        m = re.match(r'(\d+)_(.+?)(?:_배정)?\.md$', f.name)
        if f.name == INDEX_NAME or rel(lec, f) in known:
            continue
        if not m:
            notes.append(f'번호로 시작하지 않아 건너뜀: {f.name}'); continue
        found.setdefault(f'W{int(m.group(1)):02d}', []).append((f, m))
    for pid, hits in found.items():
        if len(hits) > 1:  # 같은 번호의 명세가 둘 이상 — 어느 것인지 짐작하지 않는다
            notes.append(f'{pid}: 같은 번호의 명세 파일이 {len(hits)}개라 잇지 않았습니다 — {" · ".join(h[0].name for h in hits)} (하나만 남기거나 폴더를 나눕니다)')
            continue
        f, m = hits[0]
        text = read_text(f)
        p = packs.get(pid)
        if p is None:
            t = re.match(r'# (?:' + re.escape(pid) + r' )?(.+?)(?: — .*)?$', text.split(NL, 1)[0])
            p = {'id': pid, 'title': (t.group(1) if t else m.group(2)).strip(), 'state': 'open', 'from': [],
                 'inferred': '배정 명세에만 있는 묶음(작업별 정리본 없음)'}
            led['packages'].append(p); packs[pid] = p
            notes.append(f'{pid}: 정리본이 없는 묶음을 배정 명세에서 새로 올렸습니다 — {p["title"]}')
        head = spec_head(text)
        prev = p.get('prompt') if isinstance(p.get('prompt'), dict) else {}
        was = prev.get('from_spec') if isinstance(prev.get('from_spec'), list) else []  # 지난번에 명세에서 가져온 칸 — 명세가 바뀌면 따라 바꾼다
        took = []
        und = list(dict.fromkeys(re.findall(r'U\d+', head.get('미확정', ''))))
        for key, val in [(key, head.get(label)) for label, key in SPEC_FIELDS.items()] + [('undecided', und)]:
            if val and p.get(key) and p[key] != val and key not in was:  # 장부의 값이 명세에서 온 것이 아닌데 명세와 다르다 — 볼 때마다 알린다
                notes.append(f'{pid}: 명세의 {key} 가 장부의 값과 다릅니다(명세 「{str(val)[:30]}」 · 장부 「{str(p[key])[:30]}」) — 어느 쪽이 맞는지 알 수 없어 장부를 그대로 뒀습니다. '
                             f'명세를 따르려면 set {pid} {key}= 로 비운 뒤 다시 adopt --prompts')
            if val and (not p.get(key) or key in was):
                p[key] = val; took.append(key)
            elif not val and key in was:
                p.pop(key, None)  # 명세에서 지운 칸은 장부에서도 지운다(옛 값으로 준비 검사를 통과하지 않게)
        new = {'path': rel(lec, f), 'ready': False, 'external': True, 'from_spec': took}
        if prev.get('ready') and prev.get('path') == new['path'] and (prev.get('sha256') == sha(text) or p.get('state') != 'open'):
            # 명세가 그대로면 준비 표시도 그대로. 끝났거나 뺀 묶음은 명세에 글을 덧붙여도 지난 준비 기록을 지우지 않는다
            new.update({k: prev[k] for k in ('ready', 'sha256', 'at', 'ledger', 'part') if k in prev})
        p['prompt'] = new
        n += 1
    return n, notes


def render_prompt(led, p, bodies=None, *, legacy=False):
    bodies, reqs, packs = bodies or {}, req_map(led), pack_map(led)
    roles = {r.get('id'): r.get('name') for r in (led.get('topology') or {}).get('roles') or [] if isinstance(r, dict)}

    def names(ids):
        return ' · '.join(f'{x} {packs.get(x, {}).get("title", "")}'.rstrip() for x in ids) or '없음'
    after = [x.get('id') for x in led['packages'] if p.get('id') in (x.get('needs') or [])]
    sib = [x.get('id') for x in led['packages'] if p.get('parent') and x.get('parent') == p.get('parent') and x.get('id') != p.get('id')]
    kids = children(led, p.get('id'))
    size = ' · '.join(f'{k} {v}' for k, v in (p.get('size') or {}).items())
    scope = ' · '.join(x for x in (p.get('kind'), p.get('unit'), size) if x)
    def inh(key):  # 하위 단위가 비워 둔 칸은 상위 묶음의 값 — 준비 검사(handoff --ready)가 보는 값과 받는 쪽이 읽는 값이 같아야 한다
        return inherited(led, p, key)
    run = ' · '.join(x for x in (roles.get(inh('owner'), inh('owner')), inh('agent'), inh('model'), inh('effort'), inh('exec')) if x)
    start = ' · '.join(x for x in (p.get('start_when'), '사전 인터뷰(듣기)를 닫은 뒤' if inh('after_listen') else '') if x)
    src = p.get('from') or inh('from') or []  # 요청을 따로 잇지 않은 하위 단위는 상위 묶음의 요청 원문을 받는다
    # 머리 줄의 순서는 손으로 쓴 배정 명세와 같다(묶음 번호 · 정리본 · 상태 · 시작 조건 · 읽는 이 · 산출물 · 앞 · 뒤 · 출처 · 실행 · 분할 · 미확정 · 다시 하지 않을 것)
    L = [f'# {p.get("id")} {p.get("title")} — 작업 지시문', '',
         f'- 묶음 번호: {p.get("id")}' + (f' (상위 {names([p["parent"]])})' if p.get('parent') else '') + (f' (하위 단위 {" · ".join(k.get("id") for k in kids)})' if kids else ''),
         f'- 정리본: {p.get("summary") or "(아직 없음 — workpacks.py summary)"}' + (f' ({" · ".join(p["from"])})' if p.get('from') else ''),
         f'- 상태: {p.get("status") or STATE_KO.get(p.get("state"), "")}',
         f'- 시작 조건: {start or "없음"}',
         f'- 읽는 이: {inh("reader") or "(정하지 않음 — 이 묶음의 결과를 읽는 쪽은 묶음마다 다르다)"}',
         f'- 산출물: {inh("outputs") or "(정하지 않음)"}',
         f'- 앞 작업(끝나야 시작): {names(p.get("needs") or [])}',
         f'- 함께 가는 작업: {names(list(dict.fromkeys((p.get("with") or []) + sib)))}',
         f'- 뒤 작업(이 결과를 쓴다): {names(after)}',
         f'- 출처: {p.get("sources") or "없음"}',
         f'- 실행: {run or "(정하지 않음)"}',
         f'- 분할: {(p.get("split_basis") or "나눈 근거 없음") + " — " + names([k.get("id") for k in kids]) if kids else "나누지 않음"}' + (f' (범위: {scope})' if scope else ''),
         f'- 미확정(실행자가 정하지 않고 보고에 올린다): {" · ".join(p.get("undecided") or []) or "없음"}',
         f'- 다시 하지 않을 것: {p.get("no_redo") or "없음"}']
    if not legacy:
        L = [line for line in L if not line.startswith(('- 상태:', '- 뒤 작업(', '- 정리본:', '- 함께 가는 작업:'))]
        L.append(f'- 함께 가는 작업: {names(p.get("with") or [])}')
    if inh('style'):
        L.append(f'- 문서 양식: {inh("style")}')
    L.extend(ancestor_constraints(led, p))
    L += ['', '## 사용자 요청 원문', '', '원문은 이해용입니다 — 결과물의 문구로 옮기지 않습니다. 예로 든 것은 예입니다: 그 예가 가리키는 전체 범위로 읽습니다.', '']
    if src and not p.get('from'):
        L += [f'(이 단위에 따로 이은 요청은 없습니다 — 상위 묶음 {p.get("parent")} 의 요청 원문입니다)', '']
    for r in src:
        if r in reqs:
            L += [f'### {r}', '', reqs[r]['text'], '']
    if not src:
        L += [f'(요청 원문 없이 넣은 작업 — 까닭: {p.get("inferred") or "적지 않음"})', '']
    L += ['## 작업 지시', '', p.get('instruction') or TODO + ' — 메인)', '']
    for name in FREE_SECTIONS:
        L += [f'## {name}', '', bodies.get(name) or f'{TODO} — {FREE_WHO[name]})', '']
    L += ['## 돌려줄 것', '', '- 한 일 · 직접 확인한 것(무엇을 어떻게) · 못 한 것과 까닭', '- 이 묶음만으로 벅차면 멈추고 더 나눌 단위를 제안(혼자 줄여서 끝내지 않는다)',
          f'- 결과 · 미완료 사유는 작업 정리본에: workpacks.py set --lecture <작업폴더> {p.get("id")} result=@<파일> (또는 open_reason=@<파일>)', '']
    return NL.join(L)


BLOCK_START = '[ArtworkOffice writing-instruction/1]'
BLOCK_END = '[/ArtworkOffice writing-instruction/1]'
MATERIAL_KEYS = ('title', 'instruction', 'inferred', 'owner', 'agent', 'model', 'effort', 'exec',
                 'reader', 'outputs', 'kind', 'unit', 'size', 'needs', 'with', 'parent', 'split_basis',
                 'after_listen', 'start_when', 'sources', 'no_redo', 'undecided', 'text_output',
                 'nontext_reason', 'style', 'document_id', 'inputs', 'upstream', 'oversized', 'launch_plans')


def validate_launch_plans(value):
    require(isinstance(value, dict) and value and not value.keys() - {*standard.ROLES, 'worker'},
            'Launch plans must name an assigned role or worker')
    for plan in value.values():
        standard.launch_plan(plan)
    return value


def package_launch_plan(led, package, role):
    if 'launch_plans' in package:
        validate_launch_plans(package['launch_plans'])
    plans = inherited(led, package, 'launch_plans')
    if plans is None:
        return None
    plans = validate_launch_plans(plans)
    require(role in plans, f'{package["id"]}: no approved launch plan for {role}')
    return plans[role]


def select_package_launch(led, package, role, agent, model, effort):
    plan = package_launch_plan(led, package, role)
    if plan is not None:
        require(agent is not None, 'Select the approved provider explicitly before launch')
    else:
        agent = agent or 'codex'
        require(agent != 'claude', 'Claude package launches require approved provider options')
        require(model is not None and effort is not None,
                '모델과 에포트가 정해지지 않은 실행은 열 수 없습니다. 장부의 model · effort를 작성한 뒤 다시 실행해 주세요.')
        if role in ('execution', 'worker'):
            for key, selected in (('agent', agent), ('model', model), ('effort', effort)):
                approved = inherited(led, package, key)
                require(approved is None or approved == selected, f'Launch {key} differs from the legacy approval')
    return standard.select_launch(agent, model, effort, plan=plan)


def reviewed_rules():
    """Read trust pins from the private store, never from a package or its answers."""
    private = ST.STORE / 'knowledge'
    pins = private / 'writing_approved_records.json'
    require(pins.is_file(), 'writing acceptance: no private review record')
    rules_bytes = ST.path('knowledge/writing_rules.json').read_bytes()
    raw_hash = hashlib.sha256(rules_bytes).hexdigest()
    pin = json.loads(pins.read_bytes()).get(raw_hash)
    require(isinstance(pin, dict), 'writing acceptance: unreviewed rules bytes')
    record = json.loads((private / pin['record_ref']).read_bytes())
    dims, questions = interview_catalogs()
    catalog = WS.rule_catalog(json.loads(rules_bytes), questions, dims)
    proof = WS.verify_acceptance(record, catalog, (private / pin['preview_ref']).read_bytes(),
                                 (private / record['decision_ref']).read_bytes(),
                                 decision_ref=record['decision_ref'], approved_record_hashes=[pin['record_sha256']])
    return catalog, proof, raw_hash


def instruction_lines(envelope):
    return [BLOCK_START, WS.canonical_bytes(envelope).decode(), BLOCK_END]


def assignment_scope(led, p, scoped, envelope, inputs, upstream):
    """Wrap the user's scoped text before hashing it, including for manual prompts."""
    lines = [SPEED_NOTICE]
    if envelope is None:
        lines.extend(['Non-authoring assignment: ' + p['nontext_reason'], WS.LENS['instruction']])
    else:
        lines.extend(instruction_lines(envelope))
    if p['prompt'].get('external'):
        lines.extend(ancestor_constraints(led, p))
    if inputs or upstream:
        lines.extend(['Consumed inputs and upstream artifacts:',
                      WS.canonical_bytes({'inputs': inputs, 'upstream': upstream}).decode()])
    lines.extend([scoped, '[End ArtworkOffice assignment]'])
    body = NL.join(lines)
    verify_envelope(body, envelope)
    return body


def material_task(package):
    fields = {key: package[key] for key in MATERIAL_KEYS if key in package}
    if package.get('style_binding'):
        fields['document_id'] = package['style_binding']['document_id']
    return fields


def one_row(rows, key, field='id'):
    matches = [row for row in rows if row.get(field) == key]
    require(len(matches) == 1, f'{field} {key}: missing or ambiguous input')
    return matches[0]


def input_ref(lec, ref):
    require(isinstance(ref, dict), 'input must declare path and selector')
    name = WS.nonblank(ref.get('path'), 'input.path')
    selector = WS.nonblank(ref.get('selector'), 'input.selector')
    path = lec / name
    require(not pathlib.Path(name).is_absolute(), 'input.path must be relative')
    mode, _, key = selector.partition(':')
    if selector == 'bytes' or (mode == 'artifact' and key):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    else:
        require(key and mode in ('document', 'request', 'package'), f'Unknown input selector: {selector}')
        doc = json.loads(path.read_bytes())
        if mode == 'document':
            value = one_row(WS.document_rows(doc['document_styles']), key, 'document_id')
        elif mode == 'package':
            value = material_task(one_row(doc['packages'], key))
        else:
            row = one_row(doc['requests'] if isinstance(doc, dict) else doc, key)
            value = {'id': key, 'text': row['text']}
        digest = WS.json_sha(value)
    require('sha256' not in ref or ref['sha256'] == digest, f'{name} {selector}: input digest changed')
    return {'path': name, 'selector': selector, 'sha256': digest}


def prompt_material(lec, led, p, text):
    """Produce the scoped prompt and all v3 dependencies from the same live inputs."""
    pid = p['id']
    one_row(led['packages'], pid)
    plans = inherited(led, p, 'launch_plans')
    if plans is not None:
        validate_launch_plans(plans)
    require(p.get('text_output') in ('author', 'none'), f'{pid}: declare text_output=author or none')
    envelope, proof_hash, rule_bytes = None, None, None
    if p['text_output'] == 'none':
        WS.nonblank(p.get('nontext_reason'), 'nontext_reason')
    else:
        catalog, proof, rule_bytes = reviewed_rules()
        envelope = compile_bound_document(lec, led, p, catalog, proof)
        proof_hash = WS.json_sha(vars(proof))
    document = envelope['writing']['document_id'] if envelope else None
    require(p.get('document_id', document) == document, 'Declared document differs from document binding')
    for plural, single in [('document_ids', document), ('readers', inherited(led, p, 'reader'))]:
        require(plural not in p or p[plural] == [single], f'{pid}: split {plural} into document-specific leaves')
    external = bool((p.get('prompt') or {}).get('external'))
    if external:
        scoped = own_scope(text, True, pid, bool(p.get('parent')), pack_map(led), verbatim=True)[0]
    else:
        scoped = render_prompt(led, p, free_bodies(text))
        require(scoped == text, f'{pid}: 준비 표시 뒤 장부 또는 지시문이 바뀌었습니다')
    require(BLOCK_START not in scoped and BLOCK_END not in scoped, f'{pid}: reserved writing block in prompt source')
    requests = []
    for rid in inherited(led, p, 'from') or []:
        row = one_row(led['requests'], rid)
        digest = sha(row['text'])
        require(row.get('sha256') == digest, f'{rid}: request digest changed')
        for tag in row.get('sources') or []:
            if tag.startswith('requests:'):
                src, _, key = tag[len('requests:'):].rpartition('#')
                require(key == rid and [s for i, s, _ in source_requests(lec, src) if i == rid] == [row['text']],
                        f'{rid}: consumed request source changed')
        requests.append({'id': rid, 'sha256': digest})
    chain = [p]
    while chain[-1].get('parent'):
        parent = one_row(led['packages'], chain[-1]['parent'])
        require(parent['id'] not in [n['id'] for n in chain], 'Cyclic parent constraints')
        chain.append(parent)
    inputs, upstream = [], []
    needs = {dep for node in chain for dep in node.get('needs', [])}
    for node in reversed(chain):
        refs = node.get('inputs', [])
        require(isinstance(refs, list), 'inputs must be a list')
        inputs.extend(input_ref(lec, ref) for ref in refs)
        for item in node.get('upstream', []):
            require(isinstance(item, dict) and item.get('package') in needs, 'upstream must identify a declared need')
            artifact = input_ref(lec, item['artifact'])
            require(artifact['selector'].startswith('artifact:'), 'upstream requires an artifact selector')
            upstream.append({'package': item['package'], 'artifact': artifact})
        source = node.get('sources')
        if source and len(source) < 260 and '\n' not in source and (lec / source).is_file():
            if not any(ref['path'] == source for ref in refs):
                require((lec / source).resolve() != ledger_path(lec).resolve(), 'ledger input requires an explicit selector')
                inputs.append(input_ref(lec, {'path': source, 'selector': 'bytes'}))
    for dep in sorted(needs):
        row = one_row(led['packages'], dep)
        inputs.append({'path': '/'.join(LEDGER_REL), 'selector': 'package:' + dep, 'sha256': WS.json_sha(material_task(row))})
        # A concrete result file on a dependency is consumed unless more specific artifacts were declared.
        result = row.get('result')
        if result and not any(item['package'] == dep for item in upstream):
            require(isinstance(result, str) and len(result) < 260 and (lec / result).is_file(),
                    f'{dep}: declare consumed upstream artifacts')
            upstream.append({'package': dep, 'artifact': input_ref(lec, {'path': result, 'selector': 'artifact:' + dep})})
    if envelope:
        binding = style_bindings(led, p)[-1]
        if not binding.get('legacy_common_name'):
            inputs.append(input_ref(lec, {'path': binding['answers_ref'], 'selector': 'document:' + document}))
    body = assignment_scope(led, p, scoped, envelope, inputs, upstream)
    header = WORKER_LIFECYCLE + f'ArtworkOffice {lec.name} / {pid}'
    dependencies = {'v': 3, 'project': project_locator(lec), 'package': pid, 'requests': requests,
                    'task': material_task(p), 'parent_constraints': [material_task(n) for n in reversed(chain[1:])],
                    'inputs': inputs, 'upstream': upstream, 'own_prompt_sha256': sha(header + NL + body),
                    'document_id': document, 'writing_sha256': envelope['writing_sha256'] if envelope else None,
                    'acceptance_sha256': proof_hash, 'rules_bytes_sha256': rule_bytes, 'example_lens_sha256': WS.json_sha(WS.LENS)}
    return body, envelope, dependencies


def project_locator(lec):
    root = next((d for d in lec.parents if (d / '.git').exists()), None)
    return lec.relative_to(root).as_posix() if root else lec.name


SITUATION_SECTIONS = (
    '지금까지의 흐름',
    '이어지는 지난 자료',
    '앞에서 하는 일과 뒤에서 하는 일',
    '이번에 닿아야 할 가장 좋은 결과',
    '그 결과를 확인하는 방법',
)


def _situation_reference(root, name):
    if not valid_output_paths([name]) or name.endswith('/'):
        return False
    target = (root / name).resolve()
    return target.is_relative_to(root) and target.is_file()


def situation_problems(lec, pid, *, ledger=None):
    """Check the situation document for a work folder and package without writing any files."""
    if not isinstance(pid, str) or not ID_RE.fullmatch(pid):
        return [f'상황 묘사: 잘못된 묶음 번호 {pid!r}']
    try:
        lec = pathlib.Path(lec).resolve(strict=True)
        ledger = load(lec) if ledger is None else ledger
        package = one_row(ledger['packages'], pid)
        folder = lec / SITUATION_DIR
        if folder.resolve() != folder:
            return [f'{pid}: 상황 묘사 폴더는 작업 폴더의 {SITUATION_DIR}에 있어야 합니다']
        names = [f'{pid}_상황묘사.md']
        if re.fullmatch(r'W[0-9]+(?:-[A-Za-z0-9]+)*', pid):
            names.append(f'{pid[1:]}_상황묘사.md')
        for stem in names:
            file = folder / stem
            if not file.resolve().is_relative_to(folder):
                return [f'{pid}: 상황 묘사 파일이 {SITUATION_DIR} 밖을 가리킵니다: {stem}']
            if file.is_file():
                break
        else:
            return [f'{pid}: 상황 묘사 파일이 없습니다: {SITUATION_DIR}/{names[0]}']
        text = re.sub(r'<!--.*?(?:-->|$)', '', read_text(file), flags=re.S)
        project = FT.project_root(lec)
        return _situation_document_problems(text, pid, ledger, package, lec, project, file.name != names[0])
    except (OSError, RuntimeError, ValueError) as exc:
        return [f'{pid}: 상황 묘사를 확인할 수 없습니다: {exc}']


def _situation_document_problems(text, pid, ledger, package, lec, project, legacy):
    header = re.split(r'(?m)^## ', text, maxsplit=1)[0]
    sections_by_name = dict(sections(text))
    fields = re.findall(r'(?m)^- (묶음 번호|요청 번호|참조 파일): *(.*)$', header)
    package_ids = [value.strip() for label, value in fields if label == '묶음 번호']
    request_ids = ids(' '.join(value for label, value in fields if label == '요청 번호'))
    refs = [value.strip().removeprefix('`').removesuffix('`') for label, value in fields if label == '참조 파일']

    legacy = legacy and not fields
    if legacy:
        package_ids = re.findall(r'(?m)^# ([A-Za-z][A-Za-z0-9_-]*)(?=\s|$)', header)
        request_ids = re.findall(r'(?m)^(?:이 묶음의 직접 )?요청(?:은)? ([A-Za-z][A-Za-z0-9_-]*)', header)
        # Existing prose includes shorthand citations. Require a concrete prior file.
        cited = re.findall(r'`([^`]+)`', sections_by_name.get(SITUATION_SECTIONS[1], ''))
        refs = [re.sub(r':[0-9]+$', '', ref) for ref in cited if '/' in ref]
        refs = [name for name in refs if pathlib.PurePosixPath(name).suffix]

    problems = []
    if package_ids != [pid]:
        problems.append(f'{pid}: 상황 묘사의 묶음 번호가 일치해야 합니다: {", ".join(package_ids) or "없음"}')
    if not request_ids:
        problems.append(f'{pid}: 상황 묘사에 요청 번호가 필요합니다')
    unknown = set(request_ids) - req_map(ledger).keys()
    if unknown:
        problems.append(f'{pid}: 상황 묘사가 장부에 없는 요청을 가리킵니다: {", ".join(sorted(unknown))}')
    expected = set(inherited(ledger, package, 'from') or [])
    if set(request_ids) != expected:
        problems.append(f'{pid}: 상황 묘사의 요청 번호가 묶음과 다릅니다: 장부 {", ".join(sorted(expected)) or "없음"}')

    if not refs:
        problems.append(f'{pid}: 상황 묘사에 참조 파일 경로가 필요합니다')
    elif legacy:
        if not any(_situation_reference(root, name) for name in refs for root in (lec, project)):
            problems.append(f'{pid}: 상황 묘사에서 프로젝트 안의 실제 참조 파일을 찾지 못했습니다: {", ".join(refs)}')
    else:
        for name in refs:
            if not _situation_reference(project, name):
                problems.append(f'{pid}: 상황 묘사의 참조 경로는 프로젝트 안의 실제 파일이어야 합니다: {name or "없음"}')

    for heading in SITUATION_SECTIONS:
        if heading not in sections_by_name:
            problems.append(f'{pid}: 상황 묘사에 필수 절이 없습니다: {heading}')
            continue
        lines = [line for line in sections_by_name[heading].splitlines() if not line.lstrip().startswith(('#', TODO, chr(96) * 3, '~~~'))]
        if not any(section_has_text(line) and any(char.isalpha() for char in line) for line in lines):
            problems.append(f'{pid}: 상황 묘사의 필수 절이 비었습니다: {heading}')
    return problems


def _ready_situation_problems(lec, led, pid):
    if FT.read_state(FT.state_path(FT.project_root(lec)))['on']:
        return situation_problems(lec, pid, ledger=led)
    return []


def opening_way(lec, led, p):
    """How a ready package will be opened (K-10): handed over as the Execution role while 4team1set is on in the
    four-team topology for a package owned by work; otherwise by a separately started worker. The ledger records
    this way at ready time in prompt.opened_as, and the ledger check validates the plan for the recorded way."""
    if four_roles(led) and inherited(led, p, 'owner') == 'work':
        try:
            on = FT.read_state(FT.state_path(FT.project_root(lec)))['on']
        except ValueError:
            on = True
        if on:
            return 'execution'
    return 'worker'


WAY_KO = {'execution': '실행 역할로 넘기는 방식', 'worker': '별도 일꾼으로 여는 방식'}


def opening_way_problems(p, way):
    """K-B5: a package made ready for one way of opening (prompt.opened_as) is not opened the other way.
    A package ready before the way was recorded keeps its present behaviour."""
    recorded = (p.get('prompt') or {}).get('opened_as') if isinstance(p.get('prompt'), dict) else None
    if recorded is None or recorded == way:
        return []
    return [f'{p.get("id")}: 이 묶음은 {WAY_KO.get(recorded, recorded)}으로 준비되었는데 지금은 '
            f'{WAY_KO.get(way, way)}으로 열려고 합니다. 4team1set 스위치가 준비한 뒤 바뀌었을 수 있습니다. '
            f'메인에서 handoff {p.get("id")} --ready 로 묶음을 다시 준비한 뒤 열어 주세요']


def way_plan_problems(led, p, way):
    plans = inherited(led, p, 'launch_plans')
    if plans is None or inherited(led, p, 'owner') == main_role(led):
        return []
    pid = p.get('id')
    if way not in plans:
        how = '실행 역할로 넘길' if way == 'execution' else '별도 일꾼으로 열'
        return [f'{pid}: 이 묶음은 {how} 묶음인데 장부의 launch_plans에 {way} 계획이 없습니다 — '
                f'{way} 계획(두 프로그램의 모델 · 에포트)을 작성한 뒤 다시 준비합니다']
    try:
        standard.launch_plan(plans[way])
    except ValueError as exc:
        return [f'{pid}: {way} 계획이 올바르지 않습니다 — {exc}']
    return []


def handoff(lec, led, pid, ready=False):
    """지시문 파일을 만들거나 다시 짠다 → (경로, 문제 목록). ready 면 넘길 수 있는지 검사하고 표시한다."""
    lec, p = pathlib.Path(lec), pack_map(led).get(pid)
    if not p:
        return None, [f'없는 작업 번호: {pid}']
    old = p.get('prompt') if isinstance(p.get('prompt'), dict) else {}
    if p.get('state') != 'open':
        # 끝났거나 뺀 작업의 지시문은 다시 짜지 않는다(준비 기록이 지워져 검사가 풀 수 없이 막히지 않게)
        return None, [f'{pid}: 이미 {STATE_KO.get(p.get("state"), p.get("state"))} 작업입니다 — 지시문을 다시 짜지 않았습니다(다시 하려면 set {pid} state=open)']
    if ready:
        situation_issues = _ready_situation_problems(lec, led, pid)
        if situation_issues:
            return None, situation_issues
    if p.get('parent'):
        # 하위 단위: 상위 묶음에 손으로 쓴 배정 명세가 이어져 있으면 그 파일의 자기 절을 지시문으로 쓴다(따로 파일을 만들지 않는다).
        # 넘길 때마다 지금 상위의 명세를 다시 본다 — 상위의 명세를 다른 파일로 바꿔 이었거나, 이 단위의 초안을 먼저 만든 뒤 상위에 명세를 이었어도 그 명세가 기준이다(초안 파일은 그대로 둔다)
        up = (pack_map(led).get(p['parent']) or {}).get('prompt')
        if isinstance(up, dict) and up.get('external') and up.get('path'):
            old = {'path': up['path'], 'external': True}
    external = bool(old.get('external'))  # 손으로 쓴 배정 명세(adopt --prompts) — 파일을 다시 짜지 않고 검사만 한다
    path = old.get('path') or prompt_path(p)
    f = lec / path
    if external:
        if not f.exists():
            return path, [f'{pid}: 이어 둔 배정 명세 파일이 없습니다 — {path}']
        text = read_text(f)
    else:
        old_text = read_text(f) if f.exists() else None
        if old_text is not None and not old.get('path'):
            # 장부가 만든 적 없는 파일이 그 자리에 있다 — 누가 손으로 쓴 것이다. 꼴이 비슷해 보여도 짐작으로 다시 짜지 않는다
            return path, [f'{pid}: 장부가 만든 적 없는 파일이 지시문 자리에 있어 쓰지 않았습니다 — {path}. '
                          f'손으로 쓴 명세면 adopt --prompts <폴더> 로 잇고, 아니면 그 파일을 옮긴 뒤 다시 실행합니다']
        unchanged(lec)  # 장부가 그사이 바뀌었으면 파일을 쓰기 전에 멈춘다
        text = render_prompt(led, p, free_bodies(old_text) if old_text is not None else None)
        lost = lost_lines(old_text, text) if old_text is not None else []
        if lost:  # 다시 짜면 직접 쓴 글이 사라진다 — 쓰지 않고 멈춘다(장부가 모르는 손으로 쓴 파일이 그 자리에 있는 때도 여기서 걸린다)
            return path, [f'{pid}: 지시문을 다시 짜면 직접 쓴 글 {len(lost)}줄이 사라져 쓰지 않았습니다 — 「{lost[0].strip()[:40]}」… '
                          f'절 제목은 「## 상황 묘사」 · 「## 원문에서 지킬 것」 · 「## 실행 프롬프트」 그대로 두고 글은 그 세 절 안에 둡니다. '
                          f'손으로 쓴 명세면 adopt --prompts <폴더> 로 잇습니다: {path}']
        if old_text is not None and old.get('header_hash') and old['header_hash'] != header_hash(old_text):
            return path, [f'{pid}: 지시문 머리글 또는 작업 지시가 파일에서 바뀌어 그대로 보존했습니다 — 바뀐 내용을 장부에 반영하고 기존 파일을 옮긴 뒤 다시 실행합니다']
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text.encode('utf-8'))
    p.pop('writing_sha256', None)
    p.pop('handed', None)
    p['prompt'] = {'path': path, 'ready': False}
    if not external:
        p['prompt']['header_hash'] = header_hash(text)
    if external:
        p['prompt']['external'] = True
        if isinstance(old.get('from_spec'), list):
            p['prompt']['from_spec'] = old['from_spec']
    problems = []
    if ready:
        problems = handoff_problems(lec, led, p, text, check_material=False)
        way = opening_way(lec, led, p)
        problems += way_plan_problems(led, p, way)
        try:
            material = prompt_material(lec, led, p, text)
        except (KeyError, TypeError, OSError, ValueError) as exc:
            problems.append(f'{pid}: {exc}')
        if not problems:
            if material[1]:
                p['writing_sha256'] = material[1]['writing_sha256']
            p['prompt'].update({'ready': True, 'sha256': sha(text), 'at': today(), 'ledger': ready_print(led, p, 3, material),
                                'opened_as': way})
            if external:  # 한 명세 파일을 여러 단위가 함께 쓴다 — 이 단위가 보는 글만의 지문(다른 단위의 절을 고쳐도 이 단위의 준비는 그대로)
                p['prompt']['part'] = sha(own_scope(text, True, pid, bool(p.get('parent')), pack_map(led))[0])
    return path, problems


def ready_print(led, p, v=2, material=None):
    """준비 표시 때의 장부 지문 — 그 뒤 이은 요청 · 배정 · 앞뒤 작업이 바뀌면 준비를 다시 받아야 한다(옛 지시문이 넘어가지 않게).
    v=1 은 처음 꼴(이미 준비 표시된 장부를 그대로 읽는다). v=2 는 도구가 만든 지시문이면 도구가 짜는 글 전체를 더 본다 — 출처 · 뒤 작업 · 이어진 묶음의 이름 · 한 줄 상태가 바뀌어도 걸린다."""
    if v == 3:
        return 'v3:' + WS.json_sha(material[2])
    keys = ('from', 'owner', 'agent', 'model', 'effort', 'exec', 'reader', 'outputs', 'after_listen')
    own = ('needs', 'with', 'undecided', 'start_when', 'kind', 'unit', 'size', 'parent', 'instruction', 'title')
    base = [[inherited(led, p, k) for k in keys], [p.get(k) for k in own]]
    if v == 1:
        return sha(json.dumps(base, ensure_ascii=False, sort_keys=True))
    more = []
    if not (p.get('prompt') or {}).get('external'):  # 손으로 쓴 명세는 그 파일의 지문이 본다(장부에서 머리 줄을 짜지 않는다)
        more = [sha(render_prompt(led, p, legacy=True))]
    elif inherited(led, p, 'style'):
        more = [inherited(led, p, 'style')]
    if (p.get('prompt') or {}).get('external') and ancestor_constraints(led, p):
        more.append(ancestor_constraints(led, p))
    return 'v2:' + sha(json.dumps(base + [more], ensure_ascii=False, sort_keys=True))


def own_scope(text, external, pid, child, known=(), *, verbatim=False):
    """준비 검사가 보는 글 → (글, 실행 프롬프트 절 목록, 문제 목록).
    손으로 쓴 명세: 이 묶음의 실행 프롬프트 절 + 여러 단위가 함께 쓰는 절(상황 묘사 등 — 실행 프롬프트가 아닌 절). 다른 단위의 실행 프롬프트 절은 보지 않는다.
    도구가 만든 지시문: 도구의 「## 작업 지시」 뒤(작업 지시 글과 직접 쓰는 절) — 앞쪽에 그대로 옮긴 요청 원문 안의 글(「(작성 필요」 · 「## 실행 프롬프트」 같은 줄)은 보지 않는다."""
    if external:
        secs, perr = prompt_sections(text, True, pid, child=child, known=known)
        head = text.split(NL + '## ', 1)[0]  # 첫 절 앞의 머리 줄(읽는 이 · 산출물 …) — 모든 단위가 함께 본다
        other = [(h, b) for h, b in sections(text) if not h.startswith('실행 프롬프트')]
        # 제목에 다른 단위의 번호가 든 절(「## 상황 묘사 — W01-b」)은 그 단위의 것이다 — 이 단위의 검사 · 지문에 넣지 않는다
        shared = [(h, b) for h, b in other if not scope_ids(h, known) or names_unit(h, pid)]
        empty = [h for h, b in shared if any(h == x or h.startswith(x + ' ') for x in FREE_SECTIONS[:2]) and not section_has_text(b)]
        perr = perr + [f'함께 쓰는 절 「## {h}」 이 비어 있습니다' for h in empty]
        if verbatim:
            keep = {h for h, _ in shared + secs}
            chunks, fenced, include = [], False, True
            for line in text.splitlines(keepends=True):
                if line.startswith('## ') and not fenced:
                    include = line[3:].strip() in keep
                if include:
                    chunks.append(line)
                if line.startswith('```'):
                    fenced = not fenced
            return ''.join(chunks), secs, perr
        return head + NL + NL.join(h + NL + b for h, b in shared + secs), secs, perr
    part = tool_part(text)
    scope = text if part is None else part
    secs, perr = prompt_sections(scope, False)
    bodies = free_bodies(scope)
    perr += [f'「## {h}」 절이 비어 있습니다' for h in FREE_SECTIONS[:2] if not section_has_text(bodies.get(h, ''))]
    return scope, secs, perr


def ancestor_constraints(led, p):
    packs = pack_map(led)
    lines = []
    seen = {p['id']}
    parent = packs.get(p.get('parent'))
    while parent and parent['id'] not in seen:
        seen.add(parent['id'])
        for key, label in [('needs', '앞 작업'), ('start_when', '시작 조건'), ('sources', '출처')]:
            value = parent.get(key)
            if value:
                if key == 'needs':
                    value = ' · '.join(value)
                lines.append(f'- 상위 {parent["id"]} {label}: {value}')
        parent = packs.get(parent.get('parent'))
    return lines


def handoff_problems(lec, led, p, text, *, check_material=True):
    out, pid = [], p.get('id')
    external = bool((p.get('prompt') or {}).get('external'))
    scope, secs, perr = own_scope(text, external, pid, bool(p.get('parent')), pack_map(led))
    if TODO in scope:
        out.append(f'{pid}: 지시문에 아직 쓰지 않은 절이 있습니다(「{TODO} …)」 표시) — ' + ' · '.join(n for n in FREE_SECTIONS + ('작업 지시',) if re.search(r'(?m)^## ' + re.escape(n) + r'\n\n' + re.escape(TODO), scope)))
    else:
        out += [f'{pid}: {x}' for x in perr + missing_labels(secs)]

    def got(key):  # 하위 단위가 비워 둔 칸은 상위 묶음의 값을 물려받는다(맡는 쪽 · 실행 · 읽는 이 · 산출물)
        return inherited(led, p, key)
    if got('owner') not in role_ids(led):
        out.append(f'{pid}: 맡는 쪽(owner)이 역할 짜임에 없습니다 — {got("owner")!r} (역할: {" · ".join(str(x) for x in role_ids(led))})')
    elif got('owner') != main_role(led):
        miss = [k for k in ('agent', 'model', 'effort') if not got(k)]
        # The owner's rule: the receiver gets a model and an effort; a free-text exec line never stands in for them.
        if miss and got('launch_plans') is None:
            out.append(f'{pid}: 받는 쪽의 {" · ".join(miss)} 가 비었습니다 — 작업의 수준에 맞는 에이전트 · 모델 · 에포트를 정해 작성합니다(exec 한 줄은 모델과 에포트를 대신하지 않습니다)')
    need = [name for key, name in (('reader', '읽는 이(reader)'), ('outputs', '산출물(outputs)')) if not got(key)]
    if external and got('reader') and spec_head(text).get('읽는 이') != got('reader'):
        out.append(f'{pid}: 배정 명세의 독자와 장부의 독자가 다릅니다')
    if external and got('style') and spec_head(text).get('문서 양식') != got('style'):
        out.append(f'{pid}: 배정 명세의 문서 양식과 장부의 선택을 맞추세요')
    if need:
        out.append(f'{pid}: {" · ".join(need)} 가 비었습니다 — 결과를 읽는 쪽과 나올 것은 묶음마다 다릅니다')
    if live_kids(led, pid):
        out.append(f'{pid}: 하위 작업이 있는 묶음입니다 — 지시문은 하위 작업마다 따로 넘깁니다')
    out += [x for x in split_problems(led) if x.startswith(f'{pid}:')]  # 나눠야 할 큰 작업은 통째로 넘기지 않는다
    if got('after_listen') and listening(lec):
        out.append(f'{pid}: 사전 인터뷰가 아직 듣는 중입니다 — 듣기를 닫은 뒤 시작하는 작업입니다(after_listen)')
    if p.get('state') != 'open':
        out.append(f'{pid}: 이미 {STATE_KO.get(p.get("state"), p.get("state"))} 작업입니다')
    if check_material:
        try:
            prompt_material(lec, led, p, text)
        except (KeyError, TypeError, OSError, ValueError) as exc:
            out.append(f'{pid}: {exc}')
    return out


# ---------- 검사 ----------
def split_problems(led):
    out, rules = [], [r for r in led.get('split_rules') or [] if isinstance(r, dict)]
    for p in led['packages']:
        pid = p.get('id')
        for key, name in (('split_basis', '나눈 근거'), ('open_reason', '미완료 사유')):  # 뺀 묶음의 까닭도 본다(절약을 대고 빼는 일이 여기서 생긴다)
            if SAVING_RE.search(str(p.get(key) or '')):
                out.append(f'{pid}: {name}에 토큰 · 비용 절약을 댔습니다 — 나누는 기준이 아닙니다(의미 단위 · 의존성으로 다시 정합니다)')
        if p.get('state') == 'dropped':
            continue
        kids = live_kids(led, pid)  # 뺀 하위 작업은 나눈 것으로 세지 않는다
        if p.get('oversized') and len(kids) < 2:
            out.append(f'{pid}: 한 담당이 맡기에 큰 작업입니다 — 의미 단위와 의존성에 따라 하위 작업으로 나누세요')
        size = p.get('size') if isinstance(p.get('size'), dict) else {}

        def number(v):
            return isinstance(v, (int, float)) and not isinstance(v, bool)
        for r in rules:
            v = size.get(r.get('measure'))
            if canon_kind(p.get('kind')) != r.get('kind') or not number(r.get('max')):
                continue
            unit = canon_unit(p.get('unit'))  # 장 · 챕터 · Chapter → chapter (다른 이름으로 적어 규칙을 비켜 가지 않게)
            if r.get('unit') and unit and unit != r['unit']:
                known = set(UNIT_ALIASES) | {u for q in rules if q.get('kind') == r.get('kind') for u in [q.get('unit')] + list(q.get('split_into') or []) if u}
                if unit not in known:  # 그 자료 종류의 규칙이 쓰는 단위(사용자가 정한 것 포함)와 발표자료의 단위 이름은 아는 단위다
                    out.append(f'{pid}: 단위(unit) {p.get("unit")!r} 을 알아볼 수 없어 규칙 {r.get("id")} 을 적용할지 볼 수 없습니다 — '
                               f'{" · ".join(UNIT_ALIASES)} 가운데 하나로 적습니다(장 = chapter · 절 = section · 쪽 = page · 전체 = deck)')
                continue  # 규칙의 단위(장)가 아닌 묶음(발표자료 전체 · 섹션 · 쪽)은 이 규칙이 재는 대상이 아니다
            if not number(v):
                if not kids:  # 분량을 적지 않으면 규칙을 넘는지 볼 수 없다 — 적게 한다
                    out.append(f'{pid}: {p.get("kind")} {p.get("unit") or ""} 의 분량(size.{r.get("measure")})을 적지 않아 나눌지 볼 수 없습니다 — '
                               f'set {pid} size.{r.get("measure")}=<수> (규칙 {r.get("id")}: {r["max"]} 을 넘으면 나눈다'
                               + (f'. {r["unit"]} 단위가 아니면 unit 을 적습니다' if r.get('unit') else '') + ')')
                    continue
            elif v <= r['max']:
                continue
            elif not kids:
                out.append(f'{pid}: {p.get("kind")} {p.get("unit") or ""} {r.get("measure")} {v} > {r["max"]} 인데 하위 작업이 없습니다 — '
                           f'{" · ".join(r.get("split_into") or [])} 단위로 나눠 따로 맡깁니다(규칙 {r.get("id")})')
                continue
            for k in kids:  # 규칙을 넘었거나, 분량을 적지 않은 채 나눈 묶음 — 하위 작업이 규칙대로 나뉘었는지 본다
                if r.get('split_into') and canon_unit(k.get('unit')) not in r['split_into']:
                    out.append(f'{k.get("id")}: {pid} 를 나눈 하위 작업의 단위(unit)는 {" · ".join(r["split_into"])} 가운데 하나여야 합니다 — {k.get("unit")!r}')
            parts = leaves(led, pid)
            if r.get('measure') == 'pages' and number(v):
                counts = [(k.get('size') or {}).get('pages') for k in parts]
                if all(number(n) for n in counts) and sum(counts) != v:
                    out.append(f'{pid}: 전체 {v}쪽과 하위 작업 합계 {sum(counts)}쪽이 다릅니다')
            for k in parts:  # 실제로 넘길 맨 끝 조각까지 따라가 본다(몇 단계로 나눴든) — 조각이 여전히 크면 한 쪽이 또 큰 덩어리를 받는다
                kv = (k.get('size') if isinstance(k.get('size'), dict) else {}).get(r.get('measure'))
                if not number(kv):
                    out.append(f'{k.get("id")}: {pid} 를 나눈 조각의 분량(size.{r.get("measure")})을 적지 않아 여전히 큰지 볼 수 없습니다 — set {k.get("id")} size.{r.get("measure")}=<수>')
                elif kv > r['max']:
                    out.append(f'{k.get("id")}: {pid} 를 나눈 뒤에도 {r.get("measure")} {kv} > {r["max"]} 입니다 — 더 나눕니다(규칙 {r.get("id")})')
        if kids and not str(p.get('split_basis') or '').strip():
            out.append(f'{pid}: 하위 작업으로 나눴는데 나눈 근거(split_basis — 의미 단위 · 의존성 · 규칙)가 비었습니다')
    return out


def loops(led, key):
    """parent(하나) · needs(여럿)를 따라가면 자기에게 돌아오는 묶음들 → 고리 목록(예: ['W01', 'W02', 'W01'])."""
    packs, out, seen = pack_map(led), [], {}  # seen: 1 = 지금 따라가는 길 위 · 2 = 다 본 묶음(다시 따라가지 않는다 — 묶음 · 잇는 줄마다 한 번씩만 본다)

    def nxt(pid):
        v = (packs.get(pid) or {}).get(key)
        return [x for x in ([v] if isinstance(v, str) else v or []) if x in packs]
    for start in packs:
        if seen.get(start):
            continue
        seen[start], path, stack = 1, [start], [iter(nxt(start))]
        while stack:
            x = next(stack[-1], None)
            if x is None:
                seen[path.pop()] = 2; stack.pop()
            elif seen.get(x) == 1:
                out.append(path[path.index(x):] + [x])
            elif not seen.get(x):
                seen[x] = 1; path.append(x); stack.append(iter(nxt(x)))
    return out


def approval_errors(lec, led, p, material=None):
    pr, pid, packs = p["prompt"], p["id"], pack_map(led)
    err = []
    f = lec / str(pr.get('path'))
    up = (packs.get(p.get('parent')) or {}).get('prompt') if p.get('parent') else None
    stored = str(pr.get('ledger') or '')
    if not f.exists():
        err.append(f'[지시문] {pid}: 준비됐다고 적힌 지시문 파일이 없습니다 — {pr.get("path")}')
    elif pr.get('external') and isinstance(up, dict) and up.get('external') and up.get('path') and up['path'] != pr.get('path'):
        err.append(f'[지시문] {pid}: 상위 묶음의 배정 명세가 바뀌었습니다({pr.get("path")} → {up["path"]}) — handoff {pid} --ready 로 새 명세에서 다시 검사합니다')
    elif (sha(own_scope(read_text(f), True, pid, bool(p.get('parent')), pack_map(led))[0]) != pr['part']) if (pr.get('external') and pr.get('part')) else (sha(read_text(f)) != pr.get('sha256')):
        err.append(f'[지시문] {pid}: 지시문이 준비 표시 뒤 바뀌었습니다 — handoff {pid} --ready 로 다시 검사합니다')
    elif stored.startswith('v3:'):
        try:
            current = material or prompt_material(lec, led, p, read_text(f))
            require(stored == ready_print(led, p, 3, current), '준비 표시 뒤 장부의 입력이 바뀌었습니다')
            require(p.get('writing_sha256') == current[2]['writing_sha256'], 'writing_sha256 mismatch')
        except (KeyError, TypeError, ValueError, OSError) as exc:
            err.append(f'[지시문] {pid}: {exc}')
    elif stored and stored != ready_print(led, p, 2 if stored.startswith('v2:') else 1):
        err.append(f'[지시문] {pid}: 준비 표시 뒤 장부의 요청 배치 · 맡는 쪽 · 읽는 이 · 산출물 · 앞뒤 작업이 바뀌었습니다 — handoff {pid} --ready 로 다시 검사합니다(옛 지시문을 넘기지 않게)')
    elif pr.get('external') and inherited(led, p, 'reader') != spec_head(read_text(f)).get('읽는 이'):
        err.append(f'[지시문] {pid}: 수기 명세의 독자가 현재 작업의 독자와 다릅니다')
    if pr.get('opened_as') is not None:
        err += ['[지시문] ' + item for item in (way_plan_problems(led, p, pr['opened_as'])
                                              if pr['opened_as'] in ('execution', 'worker')
                                              else [f'{pid}: 알 수 없는 열기 방식 {pr["opened_as"]!r}'])]
    return err


SPEED_NOTICE = 'Use Standard service speed for this assignment and every nested or resumed agent. Select model and reasoning effort for the task. If Standard cannot be enforced, stop before dispatch.'


def verify_envelope(body, expected):
    """The sole parser. Only a canonical standalone line block can supply writing instructions."""
    count = int(expected is not None)
    require(body.count(BLOCK_START) == count and body.count(BLOCK_END) == count,
            f'Expected {count} independent writing block(s)')
    if expected is None:
        return
    lines = body.split(NL)
    require(BLOCK_START in lines and BLOCK_END in lines, 'Quoted or malformed writing boundary')
    at = lines.index(BLOCK_START)
    require(lines.index(BLOCK_END) == at + 2, 'Writing block must contain one JSON line')
    value = json.loads(lines[at + 1])
    require(WS.canonical_bytes(value).decode() == lines[at + 1], 'Noncanonical writing JSON')
    require(lines[at + 1].encode() == WS.canonical_bytes(expected), 'Writing envelope differs from current package/document')


def approved_assignment(lec, led, p):
    pr = p.get('prompt') or {}
    require(pr.get('ready') and str(pr.get('ledger')).startswith('v3:'), 'Current v3 handoff --ready required')
    text = read_text(lec / pr['path'])
    if p['state'] == 'open':
        problems = _ready_situation_problems(lec, led, p['id'])
        problems += handoff_problems(lec, led, p, text, check_material=False)
        require(not problems, NL.join(problems))
    scope, envelope, deps = material = prompt_material(lec, led, p, text)
    errors = approval_errors(lec, led, p, material)
    require(not errors, NL.join(errors))
    body = WORKER_LIFECYCLE + NL.join([f'ArtworkOffice {lec.name} / {p["id"]}', pr['ledger'], scope])
    fields = {k: deps[k] for k in ('document_id', 'writing_sha256')}
    plans = inherited(led, p, 'launch_plans')
    if plans is not None:
        fields['launch_plans'] = plans
    fields.update(package_id=p['id'], approval_sha256=pr['ledger'][3:], brief_sha256=sha(body))
    return body, envelope, fields


def verify_received(assignment, received):
    body, envelope, fields = assignment
    actual, _ = team_brief(received, expected_sha256=fields['brief_sha256'])
    verify_envelope(actual, envelope)
    require(actual == body, 'Received TASK body differs from the complete approved brief')
    return fields


def dispatch_brief(lec, led, p, *, standard_notice=True):
    pr = p.get('prompt') or {}
    if not pr.get('ready'):
        raise ValueError(f'{p["id"]}: handoff --ready 검사가 필요합니다')
    if str(pr.get('ledger')).startswith('v3:'):
        require(standard_notice, 'Legacy dispatch format cannot authorize new work')
        assignment = approved_assignment(lec, led, p)
        verify_received(assignment, assignment[0])
        return assignment[0]
    require(p.get('state') in ('done', 'dropped'), 'Legacy open package requires a new v3 handoff --ready')
    text = read_text(lec / pr['path'])
    if pr.get('external'):
        scope, _, _ = own_scope(text, True, p['id'], bool(p.get('parent')), pack_map(led))
        text = NL.join(ancestor_constraints(led, p) + [scope])
    lines = [f'ArtworkOffice {lec.name} / {p["id"]}', pr['ledger'], text.strip()]
    if standard_notice:
        lines.insert(1, SPEED_NOTICE)
    return WORKER_LIFECYCLE + NL.join(lines)


def orca_result(*args):
    result = subprocess.run(['orca', 'orchestration', *args, '--json'], capture_output=True,
                            encoding='utf-8', timeout=30, check=False)
    if result.returncode:
        raise ValueError(f'Orca 조회 실패: {result.stderr.strip() or result.stdout.strip()}')
    return json.loads(result.stdout)['result']


def receipt_launch(query, worker_info, dispatch_id):
    """The launch options a receipt compares with the approval. A continued assignment (four_team_roles.py next)
    reuses its tab, and Orca records no model or effort on it; its options are those of the tab's first assignment,
    reached through continued_origin on the same terminal and process (2026-11-29, found on the first live four-team run)."""
    if worker_info['dispatch'].get('followUpOf'):
        worker_info = continued_origin(query, worker_info, dispatch_id)[-1]
    return worker_info['worker']['startOptions']['launch']


def continued_submitted(dispatch):
    """The start of a continued Codex assignment (four_team_roles.py next): the Enter recorded for this dispatch on its
    own tab process. Orca never observes that turn start and keeps no launch options on a follow-up, so the dispatch stays
    pending / start_unknown (2026-11-30: verify-handoff refused the W02-a execution follow-up and its writes stopped)."""
    try:
        folder = standard.start_path(dispatch['id']).parent.parent / 'start-submissions'
        record = json.loads((folder / (dispatch['id'] + '.json')).read_text(encoding='utf-8'))
    except (OSError, KeyError, TypeError, ValueError):
        return False
    return (isinstance(record, dict) and record.get('state') == 'submitted' and record.get('dispatch') == dispatch['id']
            and bool(dispatch.get('processIncarnation')) and record.get('incarnation') == dispatch['processIncarnation'])


def dispatch_receipt(brief, dispatch_id, query=None, *, assignment=None, active=False):
    query = query or orca_result
    if assignment is None and brief.startswith(WORKER_LIFECYCLE):
        header = brief[len(WORKER_LIFECYCLE):].split(NL, 2)
        require(len(header) < 2 or not header[1].startswith('v3:'), 'v3 receipt requires the approved assignment')
    worker_info = query('worker-show', '--dispatch', dispatch_id, '--full')
    dispatch, worker = worker_info['dispatch'], worker_info['worker']
    task = dispatch['taskId']
    observed = query('dispatch-show', '--task', task, '--preamble')
    terminal = dispatch['assigneeHandle']
    preamble = observed['preamble'].replace('\r\n', NL)
    _, delimiter, issued = preamble.partition(NL + '=== TASK ===' + NL)
    require(delimiter, 'Missing native TASK boundary')
    if assignment is not None:
        listing = query('task-list', '--run', dispatch['runId'], '--full')
        native = observed['dispatch']
        require(listing['runId'] == native['run_id'] == dispatch['runId']
                and native['process_incarnation'] == dispatch['processIncarnation']
                and native['assignee_handle'] == terminal, 'Foreign task listing or worker generation')
        spec = one_row(listing['tasks'], task)['spec']
        require(issued == spec or issued == spec + NL, 'Native TASK differs from issued specification')
        issued = spec
    else:
        issued = issued.rstrip()
    contents = issued if assignment is not None else team_brief(issued)[0]
    stage = worker['stage']
    staged = False
    if (stage == 'turn_start_unobserved' and dispatch.get('status') == 'pending' and worker.get('state') == 'start_unknown'
            and dispatch.get('followUpOf')):
        staged = continued_submitted(dispatch)
    elif stage == 'turn_start_unobserved' and dispatch.get('status') == 'pending' and worker.get('state') == 'start_unknown':
        _brief, _, digests = standard.brief_binding(issued.strip(), WORKER_LIFECYCLE)
        expected = standard.identity(dispatch, worker, observed['dispatch']['creator_handle'], 'codex', digests)
        source = standard.start_path(dispatch_id)
        if source.is_file():
            start = standard.verify_start(standard.read_json(source.read_bytes(), 'staged Codex start'), expected)
            staged = start['accepted_by'] == standard.CODEX_NATIVE_ACCEPTANCE
    if not (dispatch_id == dispatch['id'] == worker['dispatchId'] == observed['dispatch']['id']
            and task == observed['dispatch']['task_id'] and terminal == worker['agentTerminalHandle']
            and (stage == 'input_accepted' or staged or (stage == 'settled' and worker['state'] == 'succeeded'))
            and (assignment is not None or contents.rstrip('\n') == brief)):
        raise ValueError('Orca가 수신한 작업 번호, 터미널 또는 지시문 본문이 일치하지 않습니다')
    record = {'to': terminal, 'at': dispatch['dispatchedAt'], 'dispatch': dispatch_id,
              'task': task, 'brief_sha256': sha(brief)}
    if assignment is not None:
        require(brief == assignment[0], 'Receipt requested for a foreign approval')
        record.update(verify_received(assignment, contents))
        if 'launch_plans' in record:
            selected = receipt_launch(query, worker_info, dispatch_id)
            current = selected['effective']
            agent = worker_info['terminal']['agentIdentity']
            approved = standard.select_launch(agent, current.get('model'), current.get('effort'),
                                               plan=record['launch_plans']['execution'])
            require(all(current.get(key) == selected['requested'].get(key) == approved[key]
                        for key in ('agent', 'model', 'effort')), 'Native execution options differ from the approval')
        record['incarnation'] = WS.nonblank(dispatch.get('processIncarnation'), 'dispatch.processIncarnation')
        if active:
            resource = worker_info['terminalResource']
            require((stage == 'input_accepted' or staged) and resource['ownerDispatchId'] == dispatch_id
                    and resource['ownershipState'] == 'owned' and resource['terminalHandle'] == terminal
                    and resource['endpointIncarnation'] == record['incarnation'], 'Stale worker assignment')
    return record


def local_assignment_receipt(lec, led, p, body, *, session, event):
    """Main supplies its own assignment/acceptance event, with no Orca dispatch fields."""
    require(p['state'] == 'open' and inherited(led, p, 'owner') == main_role(led), 'Expected open main-owned leaf')
    fields = verify_received(approved_assignment(lec, led, p), body)
    return dict(fields, kind='local', to=WS.nonblank(session, 'session'), event=WS.nonblank(event, 'assignment event'))


def verify_writing_input(lec, led, p, received, *, local_event=None):
    require(p['state'] == 'open', 'Writing requires an open package')
    assignment = approved_assignment(lec, led, p)
    verify_received(assignment, received)
    record = p.get('handed') or {}
    if record.get('kind') == 'local':
        require(local_event is not None, 'Current local assignment/acceptance event required')
        require(record == local_assignment_receipt(lec, led, p, received, **local_event), 'Local assignment changed')
    else:
        require(record.get('dispatch'), 'Missing verified dispatch receipt')
        dispatch, _, _, _, _ = owned_assignment(record['dispatch'], local_orca, os.environ)
        require(dispatch['assigneeHandle'] == record['to'], 'Foreign recipient')
        require(record == dispatch_receipt(assignment[0], record['dispatch'], assignment=assignment, active=True),
                'Current dispatch receipt differs')
    # Native ownership checks can outlast an edit to the answers, spec, rules, or ledger.
    current = load(lec)
    leaf = one_row(current['packages'], p['id'])
    require(leaf['state'] == 'open' and leaf.get('handed') == record, 'Assignment changed during verification')
    verify_received(approved_assignment(lec, current, leaf), received)
    return leaf['text_output']


def delivery_errors(lec, led, p, live=False):
    record = p.get('handed') or {}
    try:
        if str((p.get('prompt') or {}).get('ledger')).startswith('v3:'):
            assignment = approved_assignment(lec, led, p)
            fields = verify_received(assignment, assignment[0])
            if not record:
                raise ValueError('수신 증빙 없음')  # R01 N3: an empty record is missing evidence, not a change
            require(all(k in record and record[k] == v for k, v in fields.items()), 'Current delivery fields differ')
            if record.get('kind') == 'local':
                require(inherited(led, p, 'owner') == main_role(led) and record.get('to') and record.get('event')
                        and 'dispatch' not in record, 'Missing local assignment/acceptance evidence')
            else:
                require(all(record.get(k) for k in ('dispatch', 'task', 'to', 'at', 'incarnation')), 'Missing dispatch evidence')
                if live:
                    require(record == dispatch_receipt(assignment[0], record['dispatch'], assignment=assignment,
                                                       active=p['state'] == 'open'), 'Current dispatch receipt differs')
            return []
        if not record.get('dispatch'):
            raise ValueError('수신 증빙 없음')
        brief = dispatch_brief(lec, led, p)
        if record.get('brief_sha256') != sha(brief):
            legacy = dispatch_brief(lec, led, p, standard_notice=False)
            brief = next((old for old in (legacy, legacy[len(WORKER_LIFECYCLE):])
                          if record.get('brief_sha256') == sha(old)), None)
            if brief is None:
                raise ValueError('수신 본문 지문 변경')
        if live and record != dispatch_receipt(brief, record['dispatch']):
            raise ValueError('Orca 수신 기록 변경')
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        return [f'[인계] {p["id"]}: {exc}']
    return []


def historical_approvals(lec):
    """Read only the repository's private, explicitly approved migration records."""
    lecture = lec.resolve()
    root = next((p for p in (lecture, *lecture.parents) if (p / '.git').exists()), None)
    if root is None:
        return None, {}
    registry = root / '.claude' / ST.DATA_DIRNAME / 'historical-completions.json'
    if not registry.exists():
        return root, {}
    records = json.loads(read_text(registry))
    scoped = records.get(lecture.relative_to(root).as_posix(), {})
    if not isinstance(scoped, dict):
        raise ValueError('invalid historical completion registry')
    return root, scoped


def json_sha(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


TEAM_ROLES = ('situation', 'meta', 'execution')
TEAM_MESSAGES = ('situation-message', 'meta-message')


def team_scope(lec, led):
    """Bind evidence to a portable project locator and its assignment, excluding progress fields."""
    project = lec.resolve()
    root = next((p for p in (project, *project.parents) if (p / '.git').exists()), project)
    locator = project.relative_to(root).as_posix()
    assignment_keys = ('id', 'from', 'title', 'owner', 'parent', 'needs', 'instruction', 'outputs', 'style', 'reader', 'document_scope')
    assignments = [{k: p.get(k) for k in assignment_keys}
                   | {k: p[k] for k in ('output_paths', 'launch_plans') if k in p} for p in led['packages']]
    return {'project': locator if locator != '.' else project.name,
            'scope_sha256': json_sha([led['topology']['roles'], [(r['id'], r['text']) for r in led['requests']],
                                      assignments])}


def team_manifest(path, scope, args):
    """Read the coordinator-authored four-role plan before consulting mutable Orca state."""
    manifest = json.loads(read_text(pathlib.Path(path)))
    require(manifest.get('version') == 1 and manifest.get('project') == scope['project']
            and manifest.get('run') == args['run'] and manifest.get('scope_sha256') == scope['scope_sha256'],
            'Team manifest project, run or current scope differs')
    roles = manifest.get('roles')
    require(isinstance(roles, dict) and set(roles) == set(TEAM_ROLES), 'Team manifest must name three worker roles')
    for role, row in roles.items():
        require(isinstance(row, dict) and row.get('dispatch') == args[role]
                and isinstance(row.get('scope'), str) and row['scope'].strip()
                and isinstance(row.get('output_prefixes'), list) and row['output_prefixes']
                and all(isinstance(prefix, str) and prefix and not prefix.startswith(('/', '\\'))
                        and '..' not in pathlib.PurePosixPath(prefix.replace('\\', '/')).parts
                        for prefix in row['output_prefixes']), f'{role}: invalid role scope in manifest')
    nodes = {role: dict(row, role=role, parent=None) for role, row in roles.items()}
    extra = manifest.get('nodes', {})
    require(isinstance(extra, dict) and not set(extra).intersection(nodes), 'Team child node IDs must be distinct')
    nodes.update(copy.deepcopy(extra))
    for node, row in nodes.items():
        require(ID_RE.fullmatch(node) and isinstance(row, dict) and row.get('role') in TEAM_ROLES
                and isinstance(row.get('dispatch'), str) and row['dispatch'].startswith('ctx_')
                and isinstance(row.get('scope'), str) and row['scope'].strip()
                and isinstance(row.get('output_prefixes'), list) and row['output_prefixes']
                and isinstance(row.get('model'), str) and row['model'].strip()
                and row.get('effort') in ('minimal', 'low', 'medium', 'high', 'xhigh', 'max', 'ultra')
                and row.get('tier') in ('standard', 'default'), f'{node}: incomplete team node evidence plan')
        agent = row.get('agent', 'codex')
        standard.select_launch(agent, row['model'], row['effort'])
        require(agent != 'claude' or row['tier'] == 'standard', f'{node}: expected native Claude Standard tier')
        if row.get('parent') is not None:
            require(row['parent'] in nodes and nodes[row['parent']]['role'] == row['role'],
                    f'{node}: child parent must be an existing node of the same role')
    for node in nodes:
        seen, current = set(), node
        while nodes[current].get('parent') is not None:
            require(current not in seen, f'{node}: cyclic team node parent relation')
            seen.add(current)
            current = nodes[current]['parent']
    expected = {('situation', 'meta'): args['situation-message'],
                ('meta', 'execution'): args['meta-message']}
    handoffs = manifest.get('handoffs')
    require(isinstance(handoffs, list) and len(handoffs) >= 2, 'Team manifest must name at least two handoffs')
    core = {}
    for row in handoffs:
        require(isinstance(row, dict) and row.get('from') in nodes and row.get('to') in nodes
                and isinstance(row.get('message'), str) and row['message'].startswith('msg_'),
                'Team manifest handoff differs')
        pair = (nodes[row['from']]['role'], nodes[row['to']]['role'])
        if pair in expected:
            require(pair not in core and row['message'] == expected[pair], 'Team manifest core handoff differs')
            core[pair] = row['message']
        else:
            require(pair[0] == pair[1], 'Additional handoffs must stay within one role split')
    require(set(core) == set(expected), 'Team manifest is missing a core role handoff')
    manifest['nodes'] = nodes
    return manifest


def four_roles(led):
    return set(role_ids(led)) == {'main', 'situation', 'meta', 'work'} and main_role(led) == 'main'


def team_header(spec):
    require(spec.startswith(WORKER_LIFECYCLE), 'Missing ArtworkOffice task declaration')
    header = spec[len(WORKER_LIFECYCLE):].partition(NL)[0]
    role = re.fullmatch(r'ArtworkOffice (?:four-team / (situation|meta|(?:report evidence )?execution)'
                        r'|(Situation|Meta|Execution) / \S.*)', header, re.I)
    require(role, 'Unrecognized assigned role in task header: ' + header[:100])
    return header, (role[1] or role[2]).lower().split()[-1]


def team_brief(spec, *, expected_sha256=None):
    """Resolve only a verified content-addressed launcher pointer, never an arbitrary file."""
    if not spec.startswith(WORKER_LIFECYCLE):
        return spec, ''
    body, directory, binding = standard.brief_binding(spec, WORKER_LIFECYCLE)
    require(binding['brief_kind'] != 'cached-file-bytes' or expected_sha256 is None
            or binding['brief_sha256'] == expected_sha256, 'Pointer digest differs from approved brief bytes')
    return body, directory


def approved_team_header(brief, approval, lecture_name):
    header, version, _ = brief[len(WORKER_LIFECYCLE):].split(NL, 2)
    require(brief.startswith(WORKER_LIFECYCLE) and header == f'ArtworkOffice {lecture_name} / {approval["package_id"]}'
            and re.fullmatch(r'v3:[a-f0-9]{64}', version) and version == 'v3:' + approval['approval_sha256']
            and sha(brief) == approval['brief_sha256'], 'Archived execution approval and assigned brief differ')
    return header, 'execution'


def verified_team_approval(lec, led, brief, spec, plan, dispatch):
    lines = brief[len(WORKER_LIFECYCLE):].split(NL, 2)
    if len(lines) < 2 or not lines[1].startswith('v3:'):
        return None
    prefix = f'ArtworkOffice {lec.name} / '
    pid = lines[0].removeprefix(prefix)
    package = pack_map(led).get(pid)
    require(lines[0].startswith(prefix) and plan['role'] == 'execution' and plan['scope'] == pid
            and package and inherited(led, package, 'owner') == 'work',
            'Missing approved execution role and package scope')
    fields = verify_received(approved_assignment(lec, led, package), spec)
    receipt = {**fields, 'dispatch': dispatch['id'], 'task': dispatch['taskId'],
               'to': dispatch['assigneeHandle'], 'at': dispatch['dispatchedAt'],
               'incarnation': dispatch['processIncarnation']}
    require(package.get('handed') == receipt, 'Missing verify-handoff receipt for the approved execution assignment')
    return receipt


def mentions_path(text, path, directory=False):
    # Accept punctuation and Korean particles after a literal path, but not sibling filenames.
    boundary = r'(?=$|[\s)\],;:>\x27"]|[.]($|\s)|[을를에의와과])'
    if directory:
        boundary = '(?=/)|' + boundary
    return re.search(r'(?<![\w./-])' + re.escape(path) + '(?:' + boundary + ')',
                     text.replace('\\', '/')) is not None


def mentions_evidence(text, label, digest):
    """Require an explicit digest field in preserved native text, not a post-hoc binding."""
    return re.search(r'(?im)(?<![\w-])' + re.escape(label)
                     + r'\s*[:=]\s*' + re.escape(digest) + r'(?=$|[\s,;}])', text) is not None


def path_in_prefix(path, prefix):
    """Match a path component boundary, never a raw textual prefix."""
    path = pathlib.PurePosixPath(path.replace('\\', '/')).as_posix().strip('/')
    prefix = pathlib.PurePosixPath(prefix.replace('\\', '/')).as_posix().strip('/')
    return path == prefix or path.startswith(prefix + '/')


def team_time(value):
    return standard.orca_stamp(value)


def team_node_order(nodes):
    """Return parents before children while retaining manifest order among ready nodes."""
    pending, ordered = dict(nodes), []
    while pending:
        ready = [node for node, plan in pending.items()
                 if plan.get('parent') is None or plan['parent'] in ordered]
        require(ready, 'Team node parent graph cannot be ordered')
        for node in ready:
            ordered.append(node)
            del pending[node]
    return ordered


ADOPTION_KEYS = {'from', 'to', 'run', 'at', 'generation'}


def registry_adoptions(lec, run_id):
    """The adoption history of the role registry for this run: who handed main over to whom, when, at which generation."""
    path = FT.state_path(FT.project_root(lec)).with_suffix('.roles.json')
    try:
        registry = json.loads(path.read_bytes())
    except FileNotFoundError:
        return []
    return [{k: item[k] for k in sorted(ADOPTION_KEYS)} for item in registry.get('history', [])
            if isinstance(item, dict) and item.get('status') == 'adopted' and item.get('run') == run_id
            and ADOPTION_KEYS <= item.keys()]


def adopted_root(adoptions, creator, generation, started):
    """A root created by an earlier main is accepted when that main handed over after creating it, at or after its generation."""
    return any(e['from'] == creator and type(e['generation']) is int and generation <= e['generation']
               and team_time(started) <= team_time(e['at']) for e in adoptions)


def validate_adoptions(record):
    adoptions = record.get('adoptions', [])
    require(isinstance(adoptions, list) and ('adoptions' not in record or adoptions), 'Invalid main adoption history')
    previous = None
    for e in adoptions:
        require(isinstance(e, dict) and e.keys() == ADOPTION_KEYS and e['run'] == record['run']
                and all(isinstance(e[k], str) and e[k].startswith('term_') for k in ('from', 'to'))
                and e['from'] != e['to'] and type(e['generation']) is int and e['generation'] <= record['generation']
                and (previous is None or (previous['to'] == e['from'] and previous['generation'] <= e['generation']
                                          and team_time(previous['at']) <= team_time(e['at']))),
                'Main adoption history does not lead to the coordinator')
        team_time(e['at'])
        previous = e
    require(previous is None or previous['to'] == record['coordinator'],
            'Main adoption history does not lead to the coordinator')
    return adoptions


def archived_opening(archive_root, archive, dispatch_id, node):
    """The launcher's opening record kept in the assignment's archive, compared with the receipt's digest."""
    folder = standard.archive_folder(archive_root, dispatch_id)
    opening_path = folder / 'opening-record.json'
    require(opening_path.resolve() == opening_path, f'{node}: opening record escapes the archive')
    data = opening_path.read_bytes()
    require(standard.sha(data) == archive['openingRecordSha256'], f'{node}: archived opening record differs')
    return standard.read_json(data, 'worker opening record')


def continued_origin(query, details, node):
    """W03-i: a role's continued assignment follows the first assignment of its tab through followUpOf
    on the same terminal and process incarnation. Returns the earlier assignments, the origin last."""
    d = details['dispatch']
    origin, parent, seen, chain = details['terminalResource']['originDispatchId'], d['followUpOf'], {d['id']}, []
    while True:
        require(isinstance(parent, str) and parent not in seen, f'{node}: missing or cyclic follow-up ancestry')
        prior = query('worker-show', '--dispatch', parent, '--full')
        od, ow = prior['dispatch'], prior['worker']
        require(od['id'] == ow['dispatchId'] == parent and od['runId'] == d['runId']
                and od['assigneeHandle'] == ow['agentTerminalHandle'] == prior['terminal']['handle'] == d['assigneeHandle']
                and od['processIncarnation'] == d['processIncarnation'] and od['status'] == 'completed'
                and (ow['stage'], ow['state']) == ('settled', 'succeeded') and prior['observation']['exactWorker'] is True,
                f'{node}: continued assignment does not follow its origin on the same terminal and process')
        chain.append(prior)
        if parent == origin:
            require(od.get('followUpOf') is None, f'{node}: the origin of the continued assignment is a follow-up')
            return chain
        seen.add(parent)
        parent = od.get('followUpOf')


def continued_start(origin_root, origin_archive, archive, archive_root, binding, continued, dispatch_id, role, node,
                    live):
    """W03-i: the origin's archive is validated with the origin's binding, the continued assignment's receipt must
    chain to it as archive_worker.py finish wrote it, and its package comes from its own archived opening record."""
    start, _ = standard.validate_archive(origin_root, origin_archive, binding,
                                         ended=team_time(continued['ended']).isoformat(), live=live,
                                         required_usage=continued['required_usage'])
    chained = (archive.get('originDispatch'), archive.get('originSha256'), archive.get('session'),
               archive.get('previousDispatch'), archive.get('previousSha256'))
    require(chained == (continued['dispatch'], origin_archive['sha256'], origin_archive['session'],
                        *((None, None) if continued['previous'] == continued['dispatch']
                          else (continued['previous'], continued['previous_sha256']))),
            f'{node}: continued archive does not chain to the origin of its tab')
    require('openingRecordSha256' in archive, f'{node}: continued assignment has no archived opening record')
    opening = archived_opening(archive_root, archive, dispatch_id, node)
    require(opening.get('dispatch') == dispatch_id and opening.get('role') == role
            and opening.get('follow_up_of') == continued['follow_up_of'] and isinstance(opening.get('package'), str),
            f'{node}: continued opening record names another assignment, role or package')
    return start, opening['package']


def team_worker(query, dispatch_id, node, role, run, tasks, lec, led, project, role_plan, archive_root,
                parent_worker=None, adoptions=()):
    details = query('worker-show', '--dispatch', dispatch_id, '--full')
    d, w, term = details['dispatch'], details['worker'], details['terminal']
    resource = details['terminalResource']
    task_id, terminal, ws = d['taskId'], d['assigneeHandle'], w['worktreeId']
    dispatch = query('dispatch-show', '--task', task_id, '--preamble')
    issued = dispatch['dispatch']
    task = tasks[task_id]
    require(d['id'] == dispatch_id == w['dispatchId'] == issued['id']
            and d['runId'] == issued['run_id'] == task['run_id'] == run['id']
            and task_id == issued['task_id'] == task['id']
            and terminal == issued['assignee_handle'] == w['agentTerminalHandle'] == term['handle'],
            f'{role}: inconsistent Orca assignment')
    require(d['status'] == issued['status'] == task['status'] == 'completed'
            and (w['stage'], w['state']) == ('settled', 'succeeded'), f'{role}: worker has not succeeded')
    expected_creator = run['coordinator_handle'] if parent_worker is None else parent_worker['terminal']
    expected_creator_dispatch = None if parent_worker is None else parent_worker['dispatch']
    expected_creator_process = None if parent_worker is None else parent_worker['process_incarnation']
    generation_ok = task['created_by_run_generation'] == run['consumer_generation']
    # K-5: a root created by the main of its generation before that main handed over is accepted (E11).
    if (parent_worker is None and issued['creator_handle'] != expected_creator
            and adopted_root(adoptions, issued['creator_handle'], task['created_by_run_generation'], d['dispatchedAt'])):
        expected_creator, generation_ok = issued['creator_handle'], True
    require(issued['creator_handle'] == task['created_by_terminal_handle'] == expected_creator
            and generation_ok
            and d['creatorDispatchId'] == expected_creator_dispatch and ws and ws == term['worktreeId']
            and ((parent_worker is None and task['created_by_process_incarnation'].partition('@@')[0] == ws)
                 or task['created_by_process_incarnation'] == expected_creator_process)
            and d['processIncarnation'] == issued['process_incarnation']
            and d['processIncarnation'].partition('@@')[0] == ws
            and term['executionHostId'] == 'local', f'{role}: coordinator generation or workspace mismatch')
    # W03-i: a continued assignment of a root role on its own tab is checked against the first assignment
    # of that tab; a sub-worker's follow-up keeps the refusal below.
    chain = continued_origin(query, details, node) if parent_worker is None and d.get('followUpOf') else []
    origin = chain[-1] if chain else details
    provider = standard.terminal_provider(origin['terminal'], origin['worker'], origin['observation'],
                                          legacy='agent' not in role_plan)
    require(provider in standard.TIERS and details['observation']['exactWorker'] is True
            and resource['originDispatchId'] == origin['dispatch']['id'] and resource['ownerDispatchId'] == dispatch_id
            and resource['terminalHandle'] == terminal and resource['endpointIncarnation'] == d['processIncarnation'],
            f'{role}: terminal is not bound to the original supervised agent')
    require(isinstance(term.get('worktreePath'), str) and term['worktreePath'], f'{role}: missing native workspace path')
    workspace = pathlib.Path(term['worktreePath']).resolve(strict=True)
    lecture = lec.resolve()
    require(lecture.is_relative_to(workspace), f'{role}: worker belongs to another workspace')
    spec = task['spec'].replace('\r\n', NL).strip()
    delivered = dispatch['preamble'].replace('\r\n', NL).partition(NL + '=== TASK ===' + NL)[2].strip()
    require(spec and delivered == spec, f'{role}: authoritative task differs from issued brief')
    brief, directory, digests = standard.brief_binding(spec, WORKER_LIFECYCLE)
    archive = None
    if parent_worker is not None:
        archive = archived_ancestor(archive_root, d, w, provider)
        if 'openingRecordSha256' in archive:
            opener = archived_opening(archive_root, archive, dispatch_id, node)['opener']
            if opener['role'] in (*TEAM_ROLES, 'worker'):
                raise ValueError(f'{node}: 하위 일꾼의 배정은 팀 명세에서 빼고 역할 자체의 배정을 확인해 주세요. '
                                 f'하위 일꾼 근거는 위키의 000_Raw/ArtworkOffice/{dispatch_id}/에 있습니다.')
    approval = verified_team_approval(lec, led, brief, spec, role_plan, d)
    header, actual_role = (approved_team_header(brief, approval, lec.name) if approval else team_header(brief))
    require(actual_role == role, f'{role}: assigned task belongs to {actual_role}')
    if approval is None:
        require(('Role scope: ' + role_plan['scope']) in brief, f'{role}: assigned task omits manifest role scope')
    text = (brief + NL + directory).replace('\\', '/').replace(workspace.as_posix() + '/', '')
    require(approval is not None or workspace == lecture or mentions_path(text, project, directory=True),
            f'{role}: task does not identify this project')
    result = json.loads(task['result'])
    require(result['provenance'] == 'worker_report' and result['outcome'] == 'succeeded'
            and result['reportedBy'] == terminal, f'{role}: missing successful worker report')
    continued = None
    if chain:
        # The follow-up opens no session: its Standard start is the origin's, bound to the origin's own assignment.
        od, ow = origin['dispatch'], origin['worker']
        origin_spec = query('dispatch-show', '--task', od['taskId'], '--preamble')['preamble'].replace(
            chr(13) + NL, NL).partition(NL + '=== TASK ===' + NL)[2].strip()
        binding = standard.identity(od, ow, expected_creator, provider,
                                    standard.brief_binding(origin_spec, WORKER_LIFECYCLE)[2])
        continued = {'dispatch': od['id'], 'task': od['taskId'], 'spec_sha256': sha(origin_spec),
                     'raw_brief_sha256': binding['brief_sha256'], 'brief_kind': binding['brief_kind'],
                     'started': od['dispatchedAt'], 'ended': od['completedAt'], 'follow_up_of': d['followUpOf'],
                     'previous': chain[0]['dispatch']['id'], 'required_usage': usage.requires_proof(origin_spec)}
    else:
        binding = standard.identity(d, w, expected_creator, provider, digests)
    require(binding['provider'] == role_plan.get('agent', 'codex')
            and binding['model'] == role_plan['model'] and binding['effort'] == role_plan['effort'],
            f'{node}: model or effort differs from the team plan')
    outputs = reported_outputs(workspace, result, lecture, node)
    require(outputs and all(any(path_in_prefix(item['path'], prefix)
                                for prefix in role_plan['output_prefixes']) for item in outputs),
            f'{node}: reported output escapes manifest role scope')
    if archive is None:
        archive = archived_ancestor(archive_root, d, w, provider)
    require(archived_outputs(archive) == outputs, f'{node}: archive output bytes differ from the reported outputs')
    start_archive = archive
    if continued is None:
        start, _ = standard.validate_archive(
            archive_root, archive, binding, ended=team_time(d['completedAt']).isoformat(), live=True,
            required_usage=usage.requires_proof(spec))
        package_id = start['package']
    else:
        project_root = FT.project_root(lec)
        origin_root = assignment_archive_root(project_root, continued['dispatch'], lambda: archive_root)
        start_archive = archived_ancestor(origin_root, origin['dispatch'], origin['worker'], provider)
        previous = start_archive if len(chain) == 1 else archived_ancestor(
            assignment_archive_root(project_root, continued['previous'], lambda: archive_root),
            chain[0]['dispatch'], chain[0]['worker'], provider)
        continued.update(previous_sha256=previous['sha256'], archive_sha256=json_sha(start_archive))
        start, package_id = continued_start(origin_root, start_archive, archive, archive_root, binding, continued,
                                            dispatch_id, role, node, live=True)
    selected = start.get('launch')
    if selected is not None or binding['provider'] == 'claude' or (approval and approval.get('launch_plans')):
        package = pack_map(led).get(package_id)
        require(package and selected is not None
                and selected == select_package_launch(led, package, role, role_plan.get('agent'),
                                                      role_plan['model'], role_plan['effort']),
                f'{node}: managed options differ from the approved package')
    decision = None
    # W03-i: a continued assignment opened nothing, so no usage decision of its own is demanded.
    if start['version'] == 2 and continued is None:
        proof = start['usage']
        decision = proof['decision']
        require(usage.issued_proof(workspace, dispatch_id, required=True) == proof
                and proof['dispatched_at_ms'] == standard.opening_time(d)
                and decision['scope']['retry_of'] == d.get('retryOfDispatchId')
                and decision['plan'] == package_launch_plan(led, package, role),
                f'{node}: usage evidence differs from the live opening and approval')
    require(start['role'] == role and (approval is None or package_id == approval['package_id']),
            f'{node}: managed Standard start role or approved package differs')
    require(standard.stamp(start['observed_at']) >= team_time((continued or {}).get('started', d['dispatchedAt'])),
            f'{node}: managed Standard observation predates the assignment')
    return {'dispatch': dispatch_id, 'terminal': terminal, 'task': task_id, 'run': d['runId'],
            'workspace_sha256': sha(ws), 'coordinator': run['coordinator_handle'],
            'generation': task['created_by_run_generation'], 'header': header, 'spec_sha256': sha(spec),
            'brief_sha256': sha(brief), 'done': result['messageId'], 'outputs': outputs,
            'node': node, 'role': role, 'parent': role_plan.get('parent'),
            'creator_dispatch': expected_creator_dispatch, 'creator_terminal': expected_creator,
            'process_incarnation': d['processIncarnation'],
            'model': binding['model'], 'effort': binding['effort'], 'tier': standard.TIERS[binding['provider']],
            'provider': binding['provider'], 'brief_kind': binding['brief_kind'],
            **({'launch': selected} if selected is not None else {}),
            **({'usage_attempt': decision['attempt'], 'usage_sha256': archive['usageDecisionSha256'],
                'usage_exclusion': decision['exclusion'], 'opening_at_ms': standard.opening_time(d),
                'retry_of': d.get('retryOfDispatchId')} if decision is not None else {}),
            'raw_brief_sha256': binding['brief_sha256'],
            'standard_start_sha256': start_archive['standardStartSha256'],
            'standard_settings_sha256': start_archive['standardSettingsSha256'],
            **({'origin': continued} if continued else {}),
            'package': package_id, 'approval_sha256': json_sha(approval) if approval else None,
            'role_scope': role_plan['scope'], 'archive_sha256': json_sha(archive),
            'started': d['dispatchedAt'], 'ended': d['completedAt']}, brief, archive, approval


def reported_file_group(items, start):
    """Restore one JSON list even when Orca split its string at commas."""
    item = items[start]
    if isinstance(item, str) and item.lstrip().startswith('['):
        parts = []
        for index in range(start, len(items)):
            part = items[index]
            if not isinstance(part, str):
                break
            parts.append(part)
            if not part.rstrip().endswith(']'):
                continue
            try:
                listed = json.loads(','.join(parts))
            except ValueError:
                continue
            if isinstance(listed, list) and all(isinstance(path, str) for path in listed):
                return listed, index + 1
            break
    return [item], start + 1


def reported_paths(result):
    """K-11: the completion's outputs are its modified files and its report path, each once."""
    items = result.get('filesModified') or []
    paths, index = [], 0
    while index < len(items):
        listed, index = reported_file_group(items, index)
        paths.extend(listed)
    report = result.get('reportPath')
    if isinstance(report, str) and report and report not in paths:
        paths.append(report)
    return paths


def reported_outputs(workspace, result, lecture, node):
    """K-B6: each reported file once, compared on its resolved, workspace-relative POSIX form, as the archive does
    (docs/a.md, ./docs/a.md and a backslash spelling are one file)."""
    outputs, seen = [], set()
    for item in reported_paths(result):
        path = (workspace / str(item).replace(chr(92), '/')).resolve()
        require(path.is_relative_to(lecture) and path != lecture and path.is_file(),
                f'{node}: reported output is outside the lecture or is not a file')
        name = path.relative_to(workspace).as_posix()
        if name in seen:
            continue
        seen.add(name)
        outputs.append({'path': name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    return outputs


def archived_outputs(archive):
    """The same artifact set as the completion: modified files, then a report given only as a report path."""
    artifacts = list(archive.get('artifacts') or [])
    named = {item.get('path') for item in artifacts}
    return artifacts + [item for item in archive.get('reportArtifacts') or [] if item.get('path') not in named]


def team_message(row):
    payload = json.loads(row['payload']) if row.get('payload') else {}
    return {k: row[k] for k in ('id', 'run_id', 'type', 'from_handle', 'to_handle', 'created_at', 'delivered_at',
                                'sequence')} | {'task': payload.get('taskId'), 'dispatch': payload.get('dispatchId'),
                                                'outcome': payload.get('outcome')}


def validate_team_record(record):
    adoptions = validate_adoptions(record)
    roles = record['workers']
    require(isinstance(roles, dict) and set(p.get('role') for p in roles.values()) == set(TEAM_ROLES),
            'Missing team role')
    require(len({record['coordinator'], *(p['terminal'] for p in roles.values())}) == len(roles) + 1,
            'Coordinator and every team node require distinct terminals')
    for key in ('task', 'dispatch', 'done'):
        require(len({p[key] for p in roles.values()}) == len(roles), 'Reused team ' + key)
    attempts = [row['usage_attempt'] for row in roles.values() if 'usage_attempt' in row]
    require(len(attempts) == len(set(attempts)), 'Reused team opening attempt')
    for node, p in roles.items():
        role = p.get('role')
        require(all(isinstance(p[k], str) and p[k].startswith(prefix) for k, prefix in (
                    ('terminal', 'term_'), ('dispatch', 'ctx_'), ('task', 'task_'), ('done', 'msg_'))),
                f'{node}: missing native identity')
        if p.get('approval_sha256') is None:
            require(team_header(WORKER_LIFECYCLE + p['header'])[1] == role, f'{node}: incorrect role declaration')
        else:
            require(role == 'execution' and p['package'] == p['role_scope']
                    and standard.DIGEST.fullmatch(p['approval_sha256']), f'{node}: invalid execution approval')
        adopted = (p.get('parent') is None and p.get('creator_terminal') != record['coordinator']
                   and adopted_root(adoptions, p.get('creator_terminal'), p.get('generation'), p.get('started')))
        require(all(p[k] == record[k] for k in ('workspace_sha256', 'coordinator', 'run'))
                and (p['generation'] == record['generation'] or adopted), f'{node}: inconsistent team scope')
        require(isinstance(p.get('role_scope'), str) and p['role_scope'].strip()
                and all(standard.DIGEST.fullmatch(p.get(key, '')) for key in (
                    'archive_sha256', 'raw_brief_sha256', 'standard_start_sha256', 'standard_settings_sha256'))
                and p.get('node') == node and p.get('model') and p.get('effort')
                and p.get('provider') in standard.TIERS and p.get('tier') == standard.TIERS[p['provider']]
                and p.get('brief_kind') in standard.MEDIA,
                f'{node}: missing role, model, tier or archive evidence')
        if {'usage_attempt', 'usage_sha256', 'usage_exclusion'} & p.keys():
            require(usage.ATTEMPT.fullmatch(p.get('usage_attempt', ''))
                    and standard.DIGEST.fullmatch(p.get('usage_sha256', ''))
                    and 'usage_exclusion' in p and 'retry_of' in p
                    and usage.timestamp(p.get('opening_at_ms')), f'{node}: incomplete usage decision evidence')
            usage.exclusion(p['usage_exclusion'])
        if p.get('parent') is not None:
            require(p['parent'] in roles and roles[p['parent']]['role'] == role,
                    f'{node}: invalid role-specific child relation')
            parent = roles[p['parent']]
            require(p.get('creator_dispatch') == parent['dispatch']
                    and p.get('creator_terminal') == parent['terminal'],
                    f'{node}: child was not created by its recorded parent')
        else:
            require(p.get('creator_dispatch') is None and (p.get('creator_terminal') == record['coordinator'] or adopted),
                    f'{node}: root worker was not created by the coordinator')
        require(isinstance(p.get('process_incarnation'), str) and p['process_incarnation'],
                f'{node}: missing process incarnation evidence')
        require(isinstance(p.get('outputs'), list) and p['outputs'] and all(
            isinstance(item, dict) and set(item) == {'path', 'sha256'}
            and isinstance(item['path'], str) and re.fullmatch(r'[0-9a-f]{64}', item['sha256'])
            for item in p['outputs']), f'{node}: invalid output evidence')
        msg = p['completion']
        require(msg['id'] == p['done'] and msg['run_id'] == record['run'] and msg['type'] == 'worker_done'
                and msg['to_handle'] == 'run:' + record['run'] and msg['from_handle'] == p['terminal']
                and msg['dispatch'] == p['dispatch'] and msg['task'] == p['task'] and msg['outcome'] == 'succeeded',
                f'{node}: completion receipt mismatch')
    edges = record['handoffs']
    require(len(edges) >= 2 and len({edge['id'] for edge in edges}) == len(edges)
            and all(a['sequence'] < b['sequence'] and team_time(a['delivered_at']) <= team_time(b['created_at'])
                    for a, b in zip(edges, edges[1:])), 'Missing or out-of-order handoff')
    for edge in edges:
        sender, receiver = edge['from_node'], edge['to_node']
        src, dst = roles[sender], roles[receiver]
        when = team_time(edge['created_at'])
        delivered = team_time(edge['delivered_at'])
        evidence = next((item for item in src['outputs'] if item['path'] == edge['artifact']), None)
        require(edge['run_id'] == record['run'] and edge['from_handle'] == src['terminal']
                and edge['type'] in ('status', 'handoff') and evidence is not None
                and edge['artifact_sha256'] == evidence['sha256']
                and edge['received_brief_sha256'] == dst['brief_sha256']
                and edge['task'] in (None, src['task']) and edge['dispatch'] in (None, src['dispatch'])
                and team_time(src['started']) <= when <= team_time(src['ended'])
                and when <= delivered <= team_time(dst['ended']), f'{sender}: invalid handoff receipt')
        if edge['to_handle'] == 'run:' + record['run']:
            require(any(item['path'] == edge['artifact'] and item['sha256'] == edge['artifact_sha256']
                        for item in dst['issued_inputs']) and delivered <= team_time(dst['started']),
                    f'{receiver}: missing subsequent coordinator-issued handoff')
        else:
            require(edge['to_handle'] == 'dispatch:' + dst['dispatch'] and team_time(dst['started']) <= when,
                    f'{sender}: message is not addressed to receiving dispatch')


def collect_team_record(lec, led, args, query):
    run = query('run-show', '--id', args['run'], '--full')['run']
    require(run['id'] == args['run'], 'Orca returned another run')
    listing = query('task-list', '--run', run['id'], '--full')
    require(listing['runId'] == run['id'], 'Orca returned another task list')
    tasks = {t['id']: t for t in listing['tasks']}
    scope = team_scope(lec, led)
    manifest = team_manifest(args['manifest'], scope, args)
    project = FT.project_root(lec)
    adoptions = registry_adoptions(lec, run['id'])
    workers, briefs, archives, approvals = {}, {}, {}, {}
    for node in team_node_order(manifest['nodes']):
        plan = manifest['nodes'][node]
        parent_worker = workers.get(plan.get('parent'))
        archive_root = assignment_archive_root(project, plan['dispatch'], lambda: vault(os.environ))
        workers[node], briefs[node], archives[node], approvals[node] = team_worker(
            query, plan['dispatch'], node, plan['role'], run, tasks, lec, led, scope['project'], plan,
            archive_root, parent_worker, adoptions)
    messages = query('inbox', '--run', run['id'], '--limit', '1000', '--full')['messages']
    mail = {m['id']: m for m in messages}
    links = []
    for worker in workers.values():
        done = mail[worker['done']]
        result = json.loads(tasks[worker['task']]['result'])
        require(json.loads(done['payload']).get('filesModified', []) == result.get('filesModified', []),
                'Worker completion and task result identify different outputs')
        worker['completion'] = team_message(done)
        worker['issued_inputs'] = []
    for handoff in manifest['handoffs']:
        sender, receiver = handoff['from'], handoff['to']
        row = mail[handoff['message']]
        outputs = workers[sender]['outputs']
        paths = [item for item in outputs if mentions_path(row['body'], item['path'])
                 and mentions_evidence(row['body'], 'artifact_sha256', item['sha256'])]
        require(len(paths) == 1,
                f'{sender}: handoff must transmit exactly one reported output path and artifact_sha256')
        artifact = paths[0]
        receiver_brief = briefs[receiver]
        require(mentions_path(receiver_brief, artifact['path'])
                and mentions_evidence(receiver_brief, 'artifact_sha256', artifact['sha256']),
                f'{receiver}: receiving brief must bind the transmitted output path and artifact_sha256')
        received_brief_sha256 = sha(receiver_brief)
        require(mentions_evidence(row['body'], 'received_brief_sha256', received_brief_sha256),
                f'{sender}: handoff must transmit the exact receiver brief digest')
        workers[receiver]['issued_inputs'].append(artifact)
        links.append(team_message(row) | {'from_node': sender, 'to_node': receiver,
                                          'artifact': artifact['path'], 'artifact_sha256': artifact['sha256'],
                                          'received_brief_sha256': received_brief_sha256,
                                          'body_sha256': sha(row['body'])})
    record = dict(scope, run=run['id'], coordinator=run['coordinator_handle'], generation=run['consumer_generation'],
                  workspace_sha256=next(iter(workers.values()))['workspace_sha256'], manifest_sha256=json_sha(manifest),
                  workers=workers, handoffs=links)
    if any(w['creator_terminal'] != record['coordinator'] for w in workers.values() if w['parent'] is None):
        record['adoptions'] = adoptions
    validate_team_record(record)
    sources = {'manifest': manifest, 'briefs': briefs, 'archives': archives, 'approvals': approvals,
               'messages': {edge['id']: mail[edge['id']]['body'] for edge in links}}
    validate_team_sources(record, sources, project)
    current = query('run-show', '--id', run['id'], '--full')['run']
    require(all(current[k] == run[k] for k in ('id', 'coordinator_handle', 'consumer_generation')),
            'Coordinator changed while collecting team receipts')
    return record, sources


def validate_team_sources(record, sources, project):
    """Replay the role declarations and transferred references from preserved native text."""
    require(json_sha(sources['manifest']) == record['manifest_sha256'], 'Archived team manifest differs')
    require(sources['manifest'].get('scope_sha256') == record['scope_sha256'], 'Archived team scope differs')
    for node, worker in record['workers'].items():
        brief = sources['briefs'][node]
        plan = sources['manifest']['nodes'][node]
        approval = sources['approvals'][node]
        if approval is None:
            require(worker['approval_sha256'] is None and ('Role scope: ' + worker['role_scope']) in brief,
                    f'{node}: archived role scope differs')
            declaration = team_header(brief)
        else:
            require(json_sha(approval) == worker['approval_sha256']
                    and approval['package_id'] == worker['package']
                    and approval['dispatch'] == worker['dispatch'] and approval['task'] == worker['task']
                    and approval['to'] == worker['terminal'] and approval['at'] == worker['started']
                    and approval['incarnation'] == worker['process_incarnation'],
                    f'{node}: archived execution approval or dispatch differs')
            declaration = approved_team_header(brief, approval, pathlib.PurePosixPath(record['project']).name)
        require(sha(brief) == worker['brief_sha256'] and declaration == (worker['header'], worker['role']),
                f'{node}: archived task declaration differs')
        require(all(item['path'] in brief.replace('\\', '/') for item in worker['issued_inputs']),
                f'{node}: referenced input absent from archived task')
        archive = sources['archives'][node]
        require(all(worker[key] == plan[key] for key in ('role', 'parent', 'model', 'effort'))
                and worker['provider'] == plan.get('agent', 'codex') and archive.get('provider') == worker['provider']
                and worker['tier'] in ('standard', 'default') and plan['tier'] in ('standard', 'default')
                and archived_outputs(archive) == worker['outputs'] and json_sha(archive) == worker['archive_sha256'],
                f'{node}: archived role scope or completion receipt differs')
        archive_root = assignment_archive_root(project, worker['dispatch'], lambda: vault(os.environ))
        folder = standard.archive_folder(archive_root, worker['dispatch'])
        intent = folder / 'completion.md'
        require(intent.resolve() == intent and json.loads(read_text(intent).split(NL, 2)[2]) == archive,
                f'{node}: completion archive changed')
        continued = worker.get('origin')
        assigned = continued or worker
        binding = {k: worker[k] for k in ('run', 'terminal', 'provider', 'workspace_sha256', 'model', 'effort')}
        binding.update(dispatch=assigned['dispatch'], task=assigned['task'], brief_kind=assigned['brief_kind'],
                       creator=worker['creator_terminal'], process_sha256=sha(worker['process_incarnation']),
                       issued_sha256=assigned['spec_sha256'], brief_sha256=assigned['raw_brief_sha256'])
        start_archive = archive
        if continued is None:
            start, _ = standard.validate_archive(archive_root, archive, binding,
                                                 ended=team_time(worker['ended']).isoformat(),
                                                 required_usage='usage_attempt' in worker)
            package_id = start['package']
        else:
            origin_root = assignment_archive_root(project, continued['dispatch'], lambda: archive_root)
            origin_intent = standard.archive_folder(origin_root, continued['dispatch']) / 'completion.md'
            require(origin_intent.resolve() == origin_intent, f'{node}: origin archive is redirected')
            start_archive = json.loads(read_text(origin_intent).split(NL, 2)[2])
            require(json_sha(start_archive) == continued['archive_sha256'], f'{node}: origin completion archive changed')
            start, package_id = continued_start(origin_root, start_archive, archive, archive_root, binding, continued,
                                                worker['dispatch'], worker['role'], node, live=False)
        require(start_archive.get('standardStartSha256') == worker['standard_start_sha256']
                and start_archive.get('standardSettingsSha256') == worker['standard_settings_sha256'],
                f'{node}: archived role scope or completion receipt differs')
        require(start.get('launch') == worker.get('launch'), f'{node}: archived launch options differ')
        if start['version'] == 2 and continued is None:
            proof = start['usage']
            decision = proof['decision']
            require(worker.get('usage_attempt') == decision['attempt']
                    and worker.get('usage_sha256') == archive.get('usageDecisionSha256')
                    and 'usage_exclusion' in worker and worker['usage_exclusion'] == decision['exclusion']
                    and proof['dispatched_at_ms'] == worker.get('opening_at_ms')
                    and decision['scope']['retry_of'] == worker.get('retry_of'),
                    f'{node}: stored usage selection differs from the archived opening')
            if approval and 'launch_plans' in approval:
                require(decision['plan'] == approval['launch_plans']['execution'],
                        f'{node}: archived usage plan differs from the execution approval')
        if approval and 'launch_plans' in approval:
            require(standard.select_launch(worker['provider'], worker['model'], worker['effort'],
                                          plan=approval['launch_plans']['execution']) == worker.get('launch'),
                    f'{node}: archived launch options differ from the execution approval')
        require(start['role'] == worker['role'] and package_id == worker['package']
                and standard.stamp(start['observed_at']) >= team_time(assigned['started']),
                f'{node}: archived managed launch role or start time differs')
    for edge in record['handoffs']:
        body = sources['messages'][edge['id']]
        receiver_brief = sources['briefs'][edge['to_node']]
        require(sha(body) == edge['body_sha256'] and mentions_path(body, edge['artifact'])
                and mentions_evidence(body, 'artifact_sha256', edge['artifact_sha256'])
                and mentions_evidence(body, 'received_brief_sha256', edge['received_brief_sha256'])
                and sha(receiver_brief) == edge['received_brief_sha256']
                and mentions_path(receiver_brief, edge['artifact'])
                and mentions_evidence(receiver_brief, 'artifact_sha256', edge['artifact_sha256']),
                'Archived handoff body or artifact differs')


def validate_team_outputs(lec, record):
    """Re-read every recorded project artifact so later byte replacement invalidates the receipt."""
    project = lec.resolve()
    root = next((p for p in (project, *project.parents) if (p / '.git').exists()), project)
    for node, worker in record['workers'].items():
        for evidence in worker['outputs']:
            path = (root / evidence['path']).resolve()
            require(path.is_relative_to(project) and path != project and path.is_file()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == evidence['sha256'],
                    f'{node}: output bytes changed after completion')


def team_records(led):
    entries = led.get('team_receipts', [])
    require(isinstance(entries, list), 'Invalid team receipt history')
    seen, attempts = set(), set()
    for entry in entries:
        record = entry['record']
        require(json_sha(record) == entry['sha256'], 'Changed team receipt')
        validate_team_record(record)
        dispatches = {w['dispatch'] for w in record['workers'].values()}
        require(not seen.intersection(dispatches), 'Reused team dispatch from a previous receipt')
        seen.update(dispatches)
        openings = {row['usage_attempt'] for row in record['workers'].values() if 'usage_attempt' in row}
        require(not attempts.intersection(openings), 'Reused opening attempt from a previous receipt')
        attempts.update(openings)
    return entries


def team_gate(lec, led, *, required, final=False):
    entries = team_records(led)
    scope = team_scope(lec, led) if entries or required else None
    project = FT.project_root(lec) if entries else None
    approved = {}
    for entry in entries:
        require(entry['record']['project'] == scope['project'], 'Team receipt belongs to another project')
        validate_team_sources(entry['record'], entry['sources'], project)
        validate_team_outputs(lec, entry['record'])
        for approval in entry['sources']['approvals'].values():
            if approval:
                approved[approval['dispatch']] = approval
    if not four_roles(led):
        require(not required, '4team1set이 켜져 있습니다. 메인·상황 정리·메타프롬프트·실행 네 역할이 필요합니다')
        if not final:
            return
        t = led.get('topology') or {}
        require(t.get('assumed') is False and re.fullmatch(r'사용자 확인 \d{4}-\d{2}-\d{2}: \S.*',
                t.get('note', ''), re.S) and t.get('confirmed_roles_sha256', json_sha(t.get('roles'))) == json_sha(t.get('roles')),
                '기본 4팀을 바꾸려면 topology --roles와 사용자 확인 원문이 필요합니다')
        return
    if not required:
        return approved
    require(entries, 'verify-teams로 실제 4팀의 배정과 두 인계를 확인해야 합니다')
    require(all(entries[-1]['record'][k] == v for k, v in scope.items()),
            '프로젝트 또는 배정이 변경돼 이전 4팀 증빙을 사용할 수 없습니다')
    return approved


def verified_history(root, package, approval):
    """Bind a frozen package, a pinned Orca receipt and the delivered bytes."""
    try:
        if json_sha(package) != approval['package_sha256'] or package.get('state') != 'done' or not package.get('frozen'):
            return False
        if package.get('handed') or package['prompt']['ready'] is not False:
            return False
        rid = approval['receipt']
        if not re.fullmatch(r'msg_[0-9a-f]+', rid):
            return False
        archive = root / '.claude' / ST.DATA_DIRNAME / 'historical-receipts' / (rid + '.json')
        evidence = json.loads(read_text(archive))
        if json_sha(evidence) != approval['receipt_sha256']:
            return False
        msg, dispatch = evidence['message'], evidence['dispatch']
        payload = msg['payload']
        for field in ('runId', 'taskId', 'dispatchId', 'terminal'):
            if not isinstance(dispatch[field], str) or not dispatch[field].strip():
                return False
        datetime.datetime.strptime(msg['delivered_at'], '%Y-%m-%dT%H:%M:%SZ')
        if not (msg['id'] == rid and msg['type'] == 'worker_done' and payload['outcome'] == dispatch['state'] == 'succeeded'
                and msg['from_handle'] == dispatch['terminal'] and msg['to_handle'] == 'run:' + dispatch['runId']
                and msg['run_id'] == dispatch['runId'] and payload['taskId'] == dispatch['taskId']
                and payload['dispatchId'] == dispatch['dispatchId'] and msg['delivered_at'] == approval['delivered_at']
                and payload['filesModified'] == [approval['artifact']]):
            return False
        artifact = (root / approval['artifact']).resolve()
        if root not in artifact.parents or artifact.relative_to(root).as_posix() != approval['artifact']:
            return False
        with artifact.open('rb') as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        return digest.hexdigest() == approval['artifact_sha256']
    except (AttributeError, KeyError, OSError, TypeError, ValueError, RuntimeError):
        return False


def answer_marks(lec):
    """상세 인터뷰 답마다 내용의 지문 — 레퍼런스만 먼저 보낸 답 · 빈 답 · 못 읽는 답은 세지 않고, 줄바꿈만 바꿔 다시 저장한 답은 같은 답으로 본다."""
    import check_ready as CR
    good, _ = CR.load_answers(CR.answer_files(lec))
    return [hashlib.sha256(json.dumps(a, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
            for a in good if a and a.get('stage') != 'references']


def done_mark(p):
    """끝난 묶음의 지문(이은 요청 · 결과). 끝나지 않았으면 빈 글 — 다시 열어 새로 한 일을 앞의 일로 보지 않게."""
    if p.get('state') != 'done':
        return ''
    return hashlib.sha256(json.dumps([p.get('from'), p.get('result')], ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


def direct_writing(lec):
    """(듣기를 닫은 표시 또는 None, 그 뒤 새로 받은 상세 인터뷰 답이 있는가). 표시는 추천 파일의 direct_writing(1.16.0)이다."""
    try:
        reco = json.loads(read_text(pathlib.Path(lec, 'materials', '인터뷰', '00_추천.json')))
    except (OSError, ValueError):
        return None, False
    direct = reco.get('direct_writing') if isinstance(reco, dict) else None
    if not isinstance(direct, dict):
        return None, False
    return direct, bool(set(answer_marks(lec)) - set(direct.get('answers') or []))


def direct_packs(lec, led):
    """격리 집필로 써야 하거나 글짓기인지 적어야 하는 묶음.
    글짓기라고 적은 묶음은 상세 인터뷰 답의 문서에 잇거나(style) 격리 집필을 한다. 적지 않은 묶음은 상세 인터뷰 없이 만드는 동안에만 묻는다
    (한 폴더에서 여러 문서를 만들면 글짓기라고 적은 묶음만 끝까지 본다)."""
    direct, answered = direct_writing(lec)
    if direct is None:
        return []
    before = direct.get('before') if isinstance(direct.get('before'), dict) else {}
    out = []
    for p in led['packages']:
        pid, kind = p.get('id'), p.get('text_output')
        if p.get('state') == 'dropped' or live_kids(led, pid) or style_bindings(led, p) or (kind == 'none' and str(p.get('nontext_reason') or '').strip()):
            continue
        if kind != 'author' and answered:
            continue
        if before.get(pid) and before[pid] == done_mark(p):  # 듣기를 닫기 전에 끝난 그대로
            continue
        out.append(p)
    return out


def writing_problems(lec, led, final=False):
    """상세 인터뷰 답(문서 양식)에 이어지지 않은 글짓기는 메인이 쓰지 않는다 — 격리 집필(isolated_writer.py)로 채택한 글만 끝난 것으로 본다(1.16.0).

    듣기를 닫은 뒤 상세 인터뷰 없이 만들기로 간 작업폴더(추천 파일의 direct_writing)에서는, 그 뒤에 생긴 묶음마다
    글을 짓는 작업인지(text_output author · none)를 적게 해 이 검사를 조용히 지나치지 못하게 한다."""
    import isolated_writer as IW
    err, note, written = [], [], {}
    for p in direct_packs(lec, led):
        pid, state = p.get('id'), p.get('state')
        if p.get('text_output') == 'author':
            found = [f'[글짓기] {pid}: {e}' for e in IW.pack_problems(lec, pid)]
            if state == 'done':
                err += [e + ' — 상세 인터뷰 없는 글은 메인이 쓰지 않습니다(isolated_writer.py · 스킬 3.2-3). 상세 인터뷰 답이 있는 문서면 style 로 잇습니다' for e in found]
            else:
                note += found
            if not found:
                written[pid] = p.get('output_paths')
        else:
            (err if final else note).append(f'[글짓기] {pid}: 상세 인터뷰 없이 만드는 일입니다 — 글을 짓는 작업이면 set {pid} text_output=author(격리 집필), '
                                            f'아니면 text_output=none nontext_reason=<까닭> 을 적습니다')
    if final and written and not IW.compared(lec, written):
        err.append('[글짓기] 완성본에 채택한 글이 그대로 들어갔는지 보지 않았습니다 — isolated_writer.py check --in <완성본>(작업에 output_paths 가 있으면 그 파일)')
    return err, note


def slides_lines(lec):
    """slides/ 에 쓰기 직전(scripts/check-ready-hook.py) — 상세 인터뷰 없는 글짓기인데 격리 집필로 채택한 글이 하나도 없으면 막는 까닭."""
    import isolated_writer as IW
    direct, answered = direct_writing(lec)
    if direct is None or answered:
        return []
    try:
        if not ledger_path(lec).exists():
            if config().get('listen_ledger') is False:
                if not (IW.home(lec) / IW.PLAN).is_file() or IW.started(lec):
                    return []
                return ['격리 집필 계획은 있는데 채택한 글이 하나도 없습니다 — isolated_writer.py run · accept 뒤에 씁니다(스킬 3.2-3)']
            return ['듣기를 닫았는데 작업 분할 장부가 없습니다 — workpacks.py sync --lecture <작업폴더> 로 만들고, 글을 짓는 작업이면 격리 집필(스킬 3.2-3)로 씁니다']
        packs = direct_packs(lec, load(lec))
        if not packs or IW.started(lec):
            return []
    except (IW.Blocked, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        return [f'격리 집필을 했는지 확인하지 못했습니다 — 아래를 고친 뒤 다시 씁니다: {e}']
    return ['상세 인터뷰 없이 만드는 일인데 격리 집필로 채택한 글이 하나도 없습니다 — ' + ' · '.join(str(p.get('id')) for p in packs),
            '글은 메인이 쓰지 않습니다: 글을 짓는 작업이면 workpacks.py set <W##> text_output=author 뒤 isolated_writer.py init · run · accept (스킬 3.2-3), '
            '아니면 set <W##> text_output=none nontext_reason=<까닭>']


def check(lec, led, final=False):
    """→ (막는 문제, 알림). 막는 문제의 앞머리: [장부] [요청] [작업] [분할] [글짓기] [정리본] [지시문] [역할] [끝]"""
    lec, err, note = pathlib.Path(lec), [], []
    try:
        archive_root, approvals = historical_approvals(lec)
    except (AttributeError, OSError, TypeError, ValueError):
        archive_root, approvals = None, {}
        err.append('[지시문] 과거 완료 승인 목록을 읽을 수 없습니다')
    reqs, packs = req_map(led), pack_map(led)
    if approvals.keys() - packs.keys():
        err.append('[지시문] 과거 완료 승인에 대응하는 작업이 장부에 없습니다')
    if len(reqs) != len(led['requests']) or len(packs) != len(led['packages']):
        err.append('[장부] 장부에 같은 id 가 두 번 있습니다 — 어느 요청 · 묶음을 가리키는지 알 수 없습니다')
    for key, name in (('parent', '상위 작업'), ('needs', '앞선 작업')):
        for loop in loops(led, key):
            err.append(f'[작업] {name}({key})이 돌고 돕니다 — {" → ".join(loop)} (시작할 수 있는 묶음이 없습니다)')
    probe = copy.deepcopy(led)
    added, serr = sync(lec, probe)
    err += ['[요청] ' + e for e in serr]
    if added:
        err.append(f'[요청] 장부에 올리지 않은 요청 {len(added)}개 — {" · ".join(added)} (workpacks.py sync)')
    for r in led['requests']:
        if sha(str(r.get('text') or '')) != r.get('sha256'):
            err.append(f'[요청] {r.get("id")}: 장부의 원문이 올린 뒤 바뀌었습니다(sha256 다름) — 원문은 고치지 않습니다')
    for r in unplaced(led):
        err.append(f'[요청] {r.get("id")}: 어느 작업에도 배치되지 않았습니다 — place 로 잇거나 skip --why 로 까닭을 남깁니다 · 「{str(r.get("text"))[:40].replace(NL, " ")}…」')
    roles, mainr = role_ids(led), main_role(led)
    if not roles or mainr is None or len(set(roles)) != len(roles) or any(not isinstance(x, str) or not x for x in roles):
        err.append('[역할] 역할 짜임(topology.roles)에 id 가 겹치거나 메인(main: true)이 없습니다 — 메인은 언제나 포함합니다')
    elif (led.get('topology') or {}).get('assumed'):
        note.append(f'알림: 역할 짜임({len(roles)}역할 — {" · ".join(roles)})은 사용자 확인 전 가정입니다(topology --confirmed <확인 원문>)')
    approved_dispatches = {}
    if final or 'team_receipts' in led:
        try:
            enabled = FT.read_state(FT.state_path(FT.project_root(lec)))['on']
            approved_dispatches = team_gate(lec, led, required=enabled, final=final) or {}
        except (ValueError, TypeError, AttributeError, KeyError, IndexError, OSError, RuntimeError) as exc:
            err.append(f'[역할] {exc}')
    if final:
        try:
            project = FT.project_root(lec)
            exclusions = {item['attempt']: item for item in usage.exclusions(
                project, lec.resolve().relative_to(project).as_posix())}
            for entry in team_records(led):
                for worker in entry['record']['workers'].values():
                    if worker.get('usage_exclusion'):
                        attempt = worker['usage_attempt']
                        item = {'attempt': attempt, **worker['usage_exclusion']}
                        require(attempt not in exclusions or exclusions[attempt] == item,
                                'Local and archived provider exclusion differ')
                        exclusions[attempt] = item
            for item in exclusions.values():
                note.append(f'후보 제외 {item["attempt"]} {item["agent"]} [{item["code"]}] {item.get("reason") or "까닭을 적지 않음"}')
        except (ValueError, TypeError, AttributeError, KeyError, OSError, RuntimeError) as exc:
            err.append(f'[역할] {exc}')
    for p in led['packages']:
        pid = p.get('id')
        if not isinstance(pid, str) or not ID_RE.match(pid) or not str(p.get('title') or '').strip() or p.get('state') not in STATES:
            err.append(f'[작업] {pid!r}: id · title · state({" · ".join(STATES)})를 확인합니다'); continue
        bad = [r for r in p.get('from') or [] if r not in reqs]
        if bad:
            err.append(f'[작업] {pid}: 없는 요청을 가리킵니다 — {" · ".join(bad)}')
        if not p.get('from') and not str(p.get('inferred') or '').strip():
            err.append(f'[작업] {pid}: 이은 요청이 없습니다 — place 로 잇거나 요청 없이 넣은 까닭을 set {pid} inferred=<까닭> 으로 남깁니다')
        for key in ('needs', 'with'):
            bad = [x for x in p.get(key) or [] if x not in packs or x == pid]
            if bad:
                err.append(f'[작업] {pid}: {key} 가 없는 작업을 가리킵니다 — {" · ".join(bad)}')
        if p.get('parent') and (p['parent'] not in packs or p['parent'] == pid):
            err.append(f'[작업] {pid}: 상위 작업이 없습니다 — {p["parent"]}')
        if p.get('owner') and p['owner'] not in roles:
            err.append(f'[역할] {pid}: 맡는 쪽 {p["owner"]!r} 이 역할 짜임에 없습니다')
        if p.get('frozen') and p.get('unverified'):
            err.append(f'[정리본] {pid}: 잠근 정리본이 없거나 꼴을 읽지 못했습니다({p.get("summary")}) — 「# 이름 / 한 줄 상태 / ## 작업 지시」 꼴의 파일을 되돌립니다. '
                       f'그때까지 이 파일에만 이어져 있던 요청은 배치되지 않은 것으로 봅니다(제작 관문이 막습니다)')
        elif not p.get('summary') or not (lec / p['summary']).exists():
            err.append(f'[정리본] {pid}: 작업 정리본이 없습니다 — workpacks.py summary')
        elif not p.get('frozen'):
            old = read_text(lec / p['summary'])
            if render_summary(led, p, own_memo(led, p, old)) != old:
                err.append(f'[정리본] {pid}: 정리본이 장부와 다릅니다({p["summary"]}) — workpacks.py summary 로 다시 씁니다(덧붙일 글은 「## 메모」 아래에)')
        pr = p.get('prompt') if isinstance(p.get('prompt'), dict) else {}
        leaf = not live_kids(led, pid)
        owner = inherited(led, p, 'owner')
        if pr.get('ready') and p.get('state') == 'open':  # 끝났거나 뺀 작업의 지시문은 다시 견주지 않는다(함께 쓰는 명세를 뒤에 고쳐도 끝난 단위가 막히지 않게)
            err += approval_errors(lec, led, p)
            if not str(pr.get('ledger')).startswith('v3:'):
                note.append(f'{pid}: 새 배정 전에 text_output 분류와 v3 준비 검사가 필요합니다')
            elif p.get('handed'):
                err += delivery_errors(lec, led, p)
        if isinstance(p.get('handed'), dict) and p['handed'].get('to'):
            if not pr.get('ready'):
                err.append(f'[지시문] {pid}: 지시문 준비(handoff --ready) 없이 넘겼습니다')
            if not leaf:
                err.append(f'[지시문] {pid}: 하위 작업이 있는 묶음을 통째로 넘겼습니다 — 지시문은 하위 작업마다 따로 넘깁니다')
            if inherited(led, p, 'after_listen') and listening(lec):
                err.append(f'[지시문] {pid}: 듣기를 닫은 뒤 시작할 작업을 듣는 중에 넘겼습니다')
            waits = [x for x in p.get('needs') or [] if (packs.get(x) or {}).get('state') == 'open']
            if waits and p.get('state') == 'open':
                note.append(f'알림: {pid} 는 앞선 작업({" · ".join(waits)})이 끝나기 전에 넘겼습니다 — 그 결과가 꼭 있어야 하는 일이면 기다립니다')
        elif leaf and p.get('state') == 'open' and owner and owner != mainr and not pr.get('ready'):
            note.append(f'알림: {pid} 는 {owner} 에게 맡길 작업인데 지시문이 아직 준비되지 않았습니다(handoff {pid} --ready)')
        if pid in approvals:
            if leaf and verified_history(archive_root, p, approvals[pid]):
                note.append(f'알림: {pid} 과거 산출물 전달 확인 · {approvals[pid]["receipt"]} (현재 명세 인계 기록 없음)')
            else:
                err.append(f'[지시문] {pid}: 과거 완료 승인과 작업 · 전달 증빙 · 산출물이 일치하지 않습니다')
        elif final and leaf and p.get('state') == 'done' and owner in roles and pr.get('ready') and (
                owner != mainr or str(pr.get('ledger')).startswith('v3:')):
              handed = p.get('handed') or {}
              receipt = approved_dispatches.get(handed.get('dispatch'))
              err += delivery_errors(lec, led, p, live=receipt != handed)
        elif leaf and p.get('state') == 'done' and owner and owner in roles and owner != mainr and not pr.get('ready'):
            err.append(f'[지시문] {pid}: {owner} 에게 맡긴 작업이 지시문 준비(handoff --ready) 기록 없이 끝났습니다 — 묶음마다 지시문을 따로 넘깁니다'
                       f'(메인이 직접 했으면 set {pid} owner={mainr})')
        if leaf and not owner and (p.get('state') == 'done' or (final and p.get('state') == 'open')):
            # 맡는 쪽을 비워 두면 「다른 쪽에 맡긴 작업은 지시문 준비 기록이 있어야 한다」 는 검사를 그냥 지나간다 — 누가 했는지는 적게 한다
            err.append(f'[역할] {pid}: 맡는 쪽(owner)이 비었습니다 — 누가 하는(한) 작업인지 적습니다(메인이 직접 했으면 set {pid} owner={mainr}). '
                       f'다른 쪽에 맡긴 작업이면 지시문 준비(handoff --ready) 기록이 있어야 합니다')
        if p.get('state') == 'done' and not str(p.get('result') or '').strip():
            err.append(f'[끝] {pid}: 끝났다고 적었는데 결과(result)가 비었습니다')
        if p.get('state') == 'dropped' and not str(p.get('open_reason') or '').strip():
            err.append(f'[끝] {pid}: 뺀 작업인데 까닭(open_reason)이 비었습니다')
        if p.get('state') == 'done' and any(k.get('state') == 'open' for k in children(led, pid)):
            err.append(f'[끝] {pid}: 하위 작업이 아직 열려 있는데 끝났다고 적었습니다')
        if final and p.get('state') == 'open' and not str(p.get('open_reason') or '').strip():
            err.append(f'[끝] {pid}: 끝내지 못한 작업의 미완료 사유(open_reason)가 비었습니다')
    err += ['[분할] ' + e for e in split_problems(led)]
    import sayings
    err += (sayings.final_lines if final else sayings.open_lines)(lec, led)
    blocked, told = writing_problems(lec, led, final)
    err += blocked
    note += told
    und = list(dict.fromkeys(u for p in led['packages'] if p.get('state') == 'open' for u in p.get('undecided') or []))
    if und:
        note.append(f'알림: 미확정 {len(und)}개 — {" · ".join(und)} (실행자가 정하지 않습니다. 보고의 「정해 주실 것」에 올립니다)')
    idx, want = index_now(lec, led)
    if want is None:
        text = read_text(idx)
        miss = [p.get('id') for p in led['packages'] if p.get('summary') and f'](./{pathlib.PurePosixPath(p["summary"]).name})' not in text]
        note.append(f'알림: 작업별 목록({INDEX_NAME})은 손으로 나눠 쓴 목록이라 도구가 고치지 않습니다(어느 덩어리가 도구의 목록인지 알 수 없음)'
                    + (f' — 목록에 없는 묶음: {" · ".join(str(x) for x in miss)}' if miss else '')
                    + f'. 도구가 다시 쓰게 하려면 목록이 들어갈 자리에 두 줄을 넣습니다: {INDEX_BEGIN} / {INDEX_END}')
    elif led['packages'] and (not idx.exists() or read_text(idx) != want):
        err.append(f'[정리본] 작업별 목록({INDEX_NAME})이 장부와 다릅니다 — workpacks.py summary')
    return err, note


def gate_lines(lec):
    """계획 · 제작을 시작해도 되는가(check_ready.gate 가 부른다) → 막는 까닭 목록. 장부가 없는 작업 폴더는 그대로 통과(빈 목록)."""
    if not ledger_path(lec).exists():
        return []
    try:
        led = load(lec)
        err, _ = check(lec, led)
    except Exception as e:  # 어떤 까닭으로든 장부를 못 읽으면 통과가 아니라 막는다(검사 중 오류로 관문이 풀리지 않게)
        return [f'작업 분할 장부를 읽지 못했습니다: {ledger_path(lec)} ({type(e).__name__}: {e})']
    out = [e for e in err if e.startswith(('[장부]', '[요청]', '[말씀]', '[분할]', '[글짓기]'))]  # 빠진 요청 · 안 나눈 큰 작업 · 메인이 쓴 글 · 겹친 id 만 막는다(정리본 · 지시문은 workpacks.py check 가 본다)
    return (out + ['고치는 법: workpacks.py status · place · skip · add 뒤 workpacks.py check --lecture <작업폴더> (스킬 3.2-2)']) if out else []


def plan_lines(lec):
    """계획 문서에 넣을 「작업 분할」 절(장부가 없으면 빈 목록)."""
    if not ledger_path(lec).exists():
        return []
    led = load(lec)
    L = ['', '## 작업 분할', '', f'장부: `materials/{LEDGER_REL[1]}` · 요청 {len(led["requests"])}개 · 작업 묶음 {len(led["packages"])}개 (스킬 3.2-2 — 묶음마다 지시문 · 정리본)', '',
         '| 번호 | 작업 | 상태 | 이은 요청 | 맡는 쪽 | 정리본 |', '|---|---|---|---|---|---|']
    for p in led['packages']:
        L.append(f'| {p.get("id")} | {str(p.get("title")).replace("|", "/")} | {str(p.get("status") or STATE_KO.get(p.get("state"), "")).replace("|", "/")} | '
                 f'{" · ".join(p.get("from") or []) or "추론"} | {p.get("owner") or ""} | {p.get("summary") or ""} |')
    return L


# ---------- 명령 ----------
def parse(argv, flags=(), opts=(), multi=()):
    a, pos, i = {}, [], 0
    while i < len(argv):
        x = argv[i]
        if x in flags:
            a[x[2:]] = True; i += 1
        elif x in opts and i + 1 < len(argv):
            a[x[2:]] = argv[i + 1]; i += 2
        elif x in multi and i + 1 < len(argv):
            a.setdefault(x[2:], []).append(argv[i + 1]); i += 2
        elif x.startswith('--'):
            raise ValueError(f'모르는 옵션이거나 값이 빠졌습니다: {x}')
        else:
            pos.append(x); i += 1
    if not a.get('lecture'):
        raise ValueError('--lecture <작업폴더> 가 필요합니다')
    return a, pos


def ids(v):
    return [x for x in re.split(r'[,\s]+', v or '') if x]


def set_field(led, p, key, raw):
    v = value_arg(raw)
    if key in TEXT_KEYS:
        if key == 'text_output' and v not in ('author', 'none'):
            raise ValueError('text_output must be author or none')
        if key == 'style' and 'reader_before_document' not in p:
            p['reader_before_document'] = p.get('reader')
        if key == 'reader':
            if p.get('style_binding'):
                p['document_reader_override'] = v
            if p.get('style'):
                p['reader_before_document'] = v or None
            else:
                p.pop('reader_before_document', None)
        if key == 'title' and not v.strip():
            raise ValueError('title 은 비울 수 없습니다 — 이름 없는 묶음은 배치로 세지 않습니다')
        if key == 'kind':
            v = canon_kind(v)  # 발표자료 · 슬라이드 · presentation → slides (수치 규칙이 같은 이름으로 본다)
        if key == 'unit':
            v = canon_unit(v)  # 장 · 챕터 · Chapter → chapter
        if v:
            p[key] = v
        else:
            p.pop(key, None)
    elif key == 'style_binding.overrides' or key.startswith('style_binding.overrides.'):
        bindings = style_bindings(led, p)
        if not bindings:
            raise ValueError('먼저 작업에 문서를 연결하세요')
        if 'style_binding' not in p:
            p['style_binding'] = dict(bindings[-1], overrides={})
            p['reader_before_document'] = p.get('reader')
        target = p['style_binding']
        if key == 'style_binding.overrides':
            target['overrides'] = json.loads(v) if v else {}
        else:
            field = key[len('style_binding.overrides.'):]
            overrides = target.setdefault('overrides', {})
            group, _, member = field.partition('.')
            if member and group in ('language', 'dimensions'):
                overrides = overrides.setdefault(group, {})
                field = member
            elif field not in ('audience_band', 'delivery_other'):
                raise ValueError(f'Unknown override: {field}')
            if v:
                overrides[field] = json.loads(v) if group in ('dimensions', 'language') and v.startswith('[') else v
            else:
                overrides.pop(field, None)
    elif key in ('inputs', 'upstream'):
        refs = json.loads(v)
        require(isinstance(refs, list) and all(isinstance(item, dict) for item in refs), f'{key}: expected a list of references')
        p[key] = refs
    elif key == 'launch_plans':
        if v:
            p[key] = validate_launch_plans(json.loads(v))
        else:
            p.pop(key, None)
    elif key == 'output_paths':
        paths = json.loads(v) if v else []
        require(valid_output_paths(paths), 'output_paths는 레포 기준 파일 또는 폴더 경로 목록이어야 합니다')
        if paths:
            p[key] = paths
        else:
            p.pop(key, None)
    elif key == 'undecided':
        p['undecided'] = ids(v)
    elif key == 'state':
        if v not in STATES:
            raise ValueError(f'state 는 {" · ".join(STATES)} 가운데 하나입니다: {v}')
        if v == 'open' and p['state'] != 'open':
            p.pop('handed', None)
            if p.get('prompt'):
                p['prompt']['ready'] = False
        p['state'] = v
    elif key in ('needs', 'with'):
        p[key] = ids(v)
    elif key in ('after_listen', 'frozen', 'oversized'):
        if truth(v, key):  # true · false 가 아닌 글(오타)은 거절한다 — frozen=ture 한 번으로 잠금이 풀려 손으로 만든 정리본을 다시 쓰지 않게
            p[key] = True
        else:
            p.pop(key, None)
    elif key.startswith('size.') and key[5:]:
        p.setdefault('size', {})
        if v:
            p['size'][key[5:]] = float(v) if '.' in v else int(v)
        else:
            p['size'].pop(key[5:], None)
    elif key == 'handed':
        if v:
            p['handed'] = {'to': v, 'at': today()}
        else:
            p.pop('handed', None)
    else:
        raise ValueError(f'모르는 키: {key}')


def report(lec, led, final=False):
    err, note = check(lec, led, final)
    for n in note:
        print(n)
    for e in err:
        print(e)
    done = sum(1 for p in led['packages'] if p.get('state') == 'done')
    print(f'요청 {len(led["requests"])}개 · 작업 묶음 {len(led["packages"])}개(끝남 {done}) · ' + ('문제 없음' if not err else f'문제 {len(err)}개'))
    return 0 if not err else 1


def cmd(name, argv):
    if name == 'selftest':
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {FT.TEST_STATE_DIR: td}):
            return selftest()
    spec = {'init': ((), ('--lecture',), ('--requests',)), 'sync': ((), ('--lecture',), ()), 'adopt': ((), ('--lecture', '--summaries', '--prompts'), ()),
            'add': (('--after-listen', '--oversized'), ('--lecture', '--title', '--from', '--parent', '--owner', '--kind', '--unit', '--size', '--needs', '--with', '--status',
                                          '--instruction', '--inferred', '--agent', '--model', '--effort', '--reader', '--outputs', '--sources', '--start-when',
                                          '--exec', '--no-redo', '--undecided', '--id', '--style', '--text-output', '--nontext-reason',
                                          '--inputs', '--upstream'), ()),
            'place': ((), ('--lecture',), ()), 'skip': ((), ('--lecture', '--why'), ()), 'set': ((), ('--lecture',), ()),
            'topology': ((), ('--lecture', '--confirmed', '--roles'), ()), 'handoff': (('--ready',), ('--lecture',), ()),
            'summary': ((), ('--lecture',), ()), 'check': (('--final',), ('--lecture',), ()), 'status': ((), ('--lecture',), ()),
            'audit-handoffs': ((), ('--lecture',), ()),
            'verify-teams': ((), ('--lecture', '--manifest', '--run', '--situation', '--meta', '--execution',
                                  '--situation-message', '--meta-message'), ()),
            'metaprompt': ((), ('--lecture',), ()),
            'dispatch-brief': ((), ('--lecture',), ()),
            'verify-handoff': ((), ('--lecture', '--dispatch'), ()),
            'verify-writing-input': ((), ('--lecture', '--input'), ()),
            'style': ((), ('--lecture', '--answers', '--document', '--document-id', '--overrides'), ())}
    if name not in spec:
        print(__doc__); return 2
    a, pos = parse(argv, *spec[name])
    lec = lecture_path(a['lecture'])
    if not lec.is_dir():
        raise ValueError(f'작업 폴더가 없습니다: {lec}')
    if name in ('check', 'status', 'metaprompt', 'dispatch-brief', 'audit-handoffs', 'verify-writing-input') or (name != 'init' and not ledger_path(lec).exists()):
        return _run(name, a, pos, lec)
    with Lock(lec):  # 장부를 고치는 명령은 읽기부터 저장까지 한 번에 하나만(여러 쪽이 함께 고쳐도 한쪽의 배치가 사라지지 않게)
        return _run(name, a, pos, lec)


def _run(name, a, pos, lec):
    led = load(lec, create=name == 'init')
    if name == 'verify-teams':
        if pos or not all(a.get(key) for key in ('manifest', 'run', *TEAM_ROLES, *TEAM_MESSAGES)):
            raise ValueError('verify-teams needs --manifest, --run, three role dispatch IDs and both handoff message IDs')
        require(four_roles(led), 'verify-teams requires the four-team topology')
        try:
            entries = team_records(led)
            record, sources = collect_team_record(lec, led, a, local_orca)
            entry = {'record': record, 'sha256': json_sha(record), 'sources': sources}
            if not entries or entries[-1] != entry:
                previous = entries[:-1] if entries and entries[-1]['record'] == record else entries
                led['team_receipts'] = [*previous, entry]
                team_records(led)
                team_gate(lec, led, required=True)
                save(lec, led)
        except (KeyError, IndexError, AttributeError, TypeError) as exc:
            raise ValueError(f'Missing or malformed Orca team evidence: {exc}') from exc
        print(f'4팀 확인 · {record["run"]} · 직접 배정 3건 · 인계 2건')
        return 0
    if name == 'audit-handoffs':
        failures = []
        targets = [p for p in led['packages'] if p.get('state') != 'dropped' and not live_kids(led, p['id'])
                   and inherited(led, p, 'owner') != main_role(led)]
        for p in targets:
            failures.extend(delivery_errors(lec, led, p, live=True))
        for message in failures:
            print(message)
        print(f'위임 대상 {len(targets)}개 · 현재 명세 수신 확인 {len(targets) - len(failures)}개')
        return int(bool(failures))
    if name in ('dispatch-brief', 'verify-handoff', 'verify-writing-input'):
        p = pack_map(led).get(pos[0]) if len(pos) == 1 else None
        if not p or p.get('state') != 'open' or not (p.get('prompt') or {}).get('ready'):
            raise ValueError('준비 검사를 마친 열린 작업 번호가 필요합니다')
        if name == 'verify-writing-input':
            source = WS.nonblank(a.get('input'), '--input')
            received = sys.stdin.buffer.read() if source == '-' else pathlib.Path(source).read_bytes()
            mode = verify_writing_input(lec, led, p, received.decode('utf-8'))
            print('작성 지침 수신 확인' if mode == 'author' else '무집필 작업 확인 · ' + p['nontext_reason'])
            return 0
        if name == 'dispatch-brief':
            body = dispatch_brief(lec, led, p)
            if hasattr(sys.stdout, 'buffer'):
                sys.stdout.buffer.write(body.encode('utf-8'))
            else:
                sys.stdout.write(body)
            return 0
        if not re.fullmatch(r'ctx_[\w-]+', a.get('dispatch') or ''):
            raise ValueError('verify-handoff <작업 번호> --dispatch <Orca dispatch ID>')
        assignment = approved_assignment(lec, led, p)
        receipt = dispatch_receipt(assignment[0], a['dispatch'], assignment=assignment, active=True)
        verify_received(approved_assignment(lec, led, p), assignment[0])
        p['handed'] = receipt
        write_summaries(lec, led)
        save(lec, led)
        print(f'{p["id"]}: {p["handed"]["dispatch"]} 수신 본문 확인')
        return 0
    if name == 'style':
        if (len(pos) != 1 or pos[0] not in pack_map(led) or not a.get('answers')
                or bool(a.get('document')) == bool(a.get('document-id'))):
            raise ValueError('style requires --answers and exactly one of --document or --document-id')
        p = pack_map(led)[pos[0]]
        if p.get('state') != 'open':
            raise ValueError('진행 중인 작업에 문서 양식을 연결하세요')
        answer_path = pathlib.Path(a['answers']).resolve()
        answers = json.loads(read_text(answer_path))
        rows = answers.get('document_styles') or []
        legacy_common = not rows and bool(a.get('document'))
        if legacy_common:
            rows = [{'document': a['document'], 'style': '공통 양식 따르기'}]
        candidates = WS.document_rows(rows)
        selected = [r for r in candidates if (r['document_id'] == a['document-id'] if a.get('document-id')
                    else r.get('document', '').strip() == a['document'].strip())]
        if len(selected) != 1:
            raise ValueError('답변에서 문서를 구분할 수 없습니다. 문서 ID나 고유한 이름을 확인하세요')
        row = selected[0]
        existing = p.get('style_binding', {})
        if existing.get('document_id') == row['document_id']:
            overrides = existing.get('overrides', {})
        else:
            saved = p.get('document_overrides', {})
            if existing.get('overrides'):
                saved[existing['document_id']] = existing['overrides']
            overrides = saved.pop(row['document_id'], {})
            if saved:
                p['document_overrides'] = saved
            else:
                p.pop('document_overrides', None)
        if 'overrides' in a:
            overrides = json.loads(value_arg(a['overrides']))
        location = rel(lec, answer_path) if lec.resolve() in answer_path.parents else str(answer_path)
        p['style_binding'] = dict(answers_ref=location, document_id=row['document_id'], overrides=overrides)
        if legacy_common:
            p['style_binding']['legacy_common_name'] = a['document']
        if row.get('scope') == 'document' or 'inherit_project' in row or a.get('document-id'):
            p['document_scope'] = row['document']
        else:
            p.pop('document_scope', None)
        if p.get('style') and p.get('reader') and 'reader_before_document' not in p:
            raise ValueError('이전 버전에서 독자의 출처를 저장하지 않았습니다. set reader=<작업 독자> 또는 reader= 로 상속 여부를 지정하세요')
        if 'reader_before_document' in p:
            previous = p.pop('reader_before_document')
            if previous:
                p['reader'] = previous
            else:
                p.pop('reader', None)
        p['reader_before_document'] = p.get('reader')
        p.pop('document_reader_override', None)
        refresh_document_branch(lec, led, p, existing.get('document_id'))
        write_summaries(lec, led)
        save(lec, led)
        print(f'{p["id"]} 문서 양식: {p["style"]}')
        return 0
    if name == 'metaprompt':
        if len(pos) != 1 or pos[0] not in pack_map(led):
            raise ValueError('metaprompt <작업 번호>')
        p = pack_map(led)[pos[0]]
        if p.get('text_output') == 'author':
            catalog, proof, _ = reviewed_rules()
            envelope = compile_bound_document(lec, led, p, catalog, proof)
            print(NL.join(instruction_lines(envelope)))
        print('Write a handoff for this single work package in the active session. '
              'Use the request and dependencies below to fill the situation, binding requirements, and execution prompt. '
              'Read examples using the canonical policy below. The engine attaches the approved writing JSON verbatim. '
              'Identify the document style and legacy references, expected output, acceptance criteria, and reporting destination. '
              'If one worker cannot deliver the full scope, propose bounded children and their dependencies before dispatch. '
              'Follow the active session constraints on permitted agents and actions.')
        for role in led['topology']['roles']:
            print(f'{role["id"]} — {role.get("name", "")}: {role.get("does", "")}')
        print(WS.LENS['instruction'])
        print(render_prompt(led, p))
        prompt = p.get('prompt') or {}
        parent_prompt = (pack_map(led).get(p.get('parent'), {}).get('prompt') or {})
        if parent_prompt.get('external'):
            prompt = parent_prompt
        if prompt.get('path'):
            existing = lec / prompt['path']
            if existing.is_file():
                scope, _, _ = own_scope(read_text(existing), bool(prompt.get('external')), p['id'], bool(p.get('parent')), pack_map(led))
                print('Existing instructions for this package:')
                print(scope)
        return 0
    if name == 'init':
        for s in a.get('requests') or []:
            s = pathlib.PurePosixPath(s.replace(chr(92), '/')).as_posix()
            if not (lec / s).exists():
                raise ValueError(f'요청 기록이 없습니다(작업 폴더 기준 경로): {s}')
            if s not in led['request_sources']:
                led['request_sources'].append(s)
        added, errors = sync(lec, led)
        save(lec, led)
        print(f'장부: {ledger_path(lec)} · 새로 올린 요청 {len(added)}개 · 배치 안 된 요청 {len(unplaced(led))}개')
        for e in errors:
            print(e)
        return 1 if errors else 0
    if name == 'sync':
        added, errors = sync(lec, led)
        save(lec, led)
        print(f'새로 올린 요청 {len(added)}개{(" — " + " · ".join(added)) if added else ""} · 배치 안 된 요청 {len(unplaced(led))}개')
        for e in errors:
            print(e)
        return 1 if errors else 0
    if name == 'adopt':
        n, notes = adopt(lec, led, a.get('summaries'))
        k = 0
        if a.get('prompts'):
            k, more = adopt_prompts(lec, led, pathlib.PurePosixPath(a['prompts'].replace(chr(92), '/')).as_posix())
            notes += more
            write_summaries(lec, led)  # 명세에만 있던 묶음의 정리본을 만든다(손으로 만든 정리본 · 목록 뒤의 글은 그대로)
        save(lec, led)
        for x in notes:
            print(x)
        print(f'올린 작업 묶음 {n}개 · 이은 배정 명세 {k}개 · 배치 안 된 요청 {len(unplaced(led))}개')
        return 0
    if name == 'add':
        if not str(a.get('title') or '').strip():
            raise ValueError('--title 이 필요합니다')
        used = {p.get('id') for p in led['packages']}
        if a.get('parent') and a['parent'] not in used:
            raise ValueError(f'없는 상위 작업: {a["parent"]}')
        if a.get('id'):  # 번호를 직접 정할 때(명세에 이미 번호가 있는 묶음). 하위 단위면 상위 번호로 시작해야 한다
            pid = a['id']
            # 대소문자만 다른 번호도 겹친 것으로 본다(Windows 에서는 같은 파일 이름이 된다)
            if not ID_RE.match(pid) or pid.casefold() in {str(x).casefold() for x in used} or (a.get('parent') and not pid.startswith(a['parent'] + '-')):
                raise ValueError(f'쓸 수 없는 번호: {pid} (이미 있거나, 꼴이 다르거나, 하위 단위인데 상위 번호 {a.get("parent")}- 로 시작하지 않음)')
        elif a.get('parent'):  # 하위 단위는 상위 번호에 -a · -b … 를 붙인다(W02-a) — 번호를 정하지 않았을 때
            def letters(n):  # 0 → a … 25 → z, 26 → aa … (쪽마다 나눠 26개를 넘어도 멈추지 않는다)
                s = ''
                while True:
                    s, n = chr(97 + n % 26) + s, n // 26 - 1
                    if n < 0:
                        return s
            low = {str(x).casefold() for x in used}
            pid = next(f'{a["parent"]}-{letters(n)}' for n in itertools.count() if f'{a["parent"]}-{letters(n)}'.casefold() not in low)
        else:
            top = [int(str(x)[1:]) for x in used if re.fullmatch(r'[Ww]\d+', str(x))]  # 소문자로 직접 정한 번호(w01)도 같은 번호로 센다
            pid = f'W{max(top, default=0) + 1:02d}'
        p = {'id': pid, 'title': a['title'].strip(), 'state': 'open', 'from': ids(a.get('from'))}
        bad = [r for r in p['from'] if r not in req_map(led)]
        if bad:
            raise ValueError(f'없는 요청 id: {" · ".join(bad)} (workpacks.py sync 로 먼저 올립니다)')
        for k in ('parent', 'owner', 'kind', 'unit', 'status', 'instruction', 'inferred', 'agent', 'model', 'effort', 'needs', 'with',
                  'reader', 'outputs', 'sources', 'start-when', 'exec', 'no-redo', 'undecided', 'style', 'text-output',
                  'nontext-reason', 'inputs', 'upstream'):
            if a.get(k):
                set_field(led, p, k.replace('-', '_'), a[k])
        if a.get('size'):
            for pair in ids(a['size']):
                k, _, v = pair.partition('=')
                set_field(led, p, 'size.' + k, v)
        if a.get('after-listen'):
            p['after_listen'] = True
        if a.get('oversized'):
            p['oversized'] = True
        led['packages'].append(p)
        write_summaries(lec, led); save(lec, led)
        print(f'{pid} {p["title"]} — 정리본 {p["summary"]}')
        return 0
    if name == 'place':
        if len(pos) != 2:
            raise ValueError('place <요청 id> <작업 번호>[,<작업 번호>…]')
        if pos[0] not in req_map(led):
            raise ValueError(f'없는 요청 id: {pos[0]}')
        for pid in ids(pos[1]):
            p = pack_map(led).get(pid)
            if not p:
                raise ValueError(f'없는 작업 번호: {pid}')
            if p.get('state') != 'open' and pos[0] not in (p.get('from') or []):
                # 끝난 묶음에 요청을 더 이으면 그 요청은 하지 않았는데도 「배치됨」으로 세어진다 — 다시 열거나 새 묶음을 만든다
                raise ValueError(f'{pid} 는 이미 {STATE_KO.get(p.get("state"), p.get("state"))} 작업입니다 — 새 요청을 잇지 않습니다. '
                                 f'set {pid} state=open 으로 다시 연 뒤 잇거나, add 로 새 묶음을 만듭니다')
            if p.get('frozen') and pos[0] not in (p.get('from') or []):
                raise ValueError(f'{pid} 의 정리본은 잠겨 있습니다(손으로 만든 파일이 기준) — 그 파일({p.get("summary")})에 「{pos[0]} · 」 로 시작하는 줄을 더하거나, '
                                 f'도구가 맡게 하려면 set {pid} frozen=false')
            if pos[0] not in p.setdefault('from', []):
                p['from'].append(pos[0])
        req_map(led)[pos[0]].pop('no_work', None)
        write_summaries(lec, led); save(lec, led)
        print(f'{pos[0]} → {pos[1]}')
        return 0
    if name == 'skip':
        if len(pos) != 1 or pos[0] not in req_map(led) or not str(a.get('why') or '').strip():
            raise ValueError('skip <요청 id> --why <작업이 필요 없는 까닭>')
        req_map(led)[pos[0]]['no_work'] = value_arg(a['why'])
        save(lec, led)
        print(f'{pos[0]}: 작업 없음 — {req_map(led)[pos[0]]["no_work"]}')
        return 0
    if name == 'set':
        p = pack_map(led).get(pos[0]) if pos else None
        if not p or len(pos) < 2:
            raise ValueError('set <작업 번호> 키=값 …')
        thaw = any(x.partition('=')[0] == 'frozen' and not truth(x.partition('=')[2], 'frozen') for x in pos[1:])  # 오타는 여기서 거절된다(아무것도 바꾸기 전)
        pr0 = p.get('prompt') if isinstance(p.get('prompt'), dict) else {}
        was_approved = p.get('state') == 'open' and pr0.get('ready')
        for pair in pos[1:]:
            k, eq, v = pair.partition('=')
            if not eq:
                raise ValueError(f'키=값 꼴이 아닙니다: {pair}')
            if p.get('frozen') and not thaw and k in ('title', 'status', 'instruction'):
                raise ValueError(f'{p["id"]} 의 정리본은 잠겨 있습니다(손으로 만든 파일이 기준) — {k} 는 그 파일({p.get("summary")})에서 고칩니다. '
                                 f'도구가 맡게 하려면 set {p["id"]} frozen=false')
            set_field(led, p, k, v)
        if any(pair.partition('=')[0].startswith('style_binding.overrides') for pair in pos[1:]):
            if p.get('state') != 'open':
                raise ValueError('진행 중인 작업의 문서 선택만 바꿀 수 있습니다')
            refresh_document_branch(lec, led, p)
        if was_approved and p.get('state') == 'done':
            p['state'] = 'open'
            stale = approval_errors(lec, led, p)
            p['state'] = 'done'
        else:
            stale = []
        if stale and p.get('state') == 'done':
            raise ValueError(f'{p["id"]}: 준비 표시 뒤 이은 요청 · 배정이 바뀌었습니다 — 넘긴 지시문에 없는 요청이 「끝남」으로 넘어갑니다. handoff {p["id"]} --ready 를 다시 받은 뒤 끝내거나, '
                             f'그 지시문으로 이미 끝낸 일이면 바뀐 요청은 새 묶음으로 옮깁니다')
        write_summaries(lec, led); save(lec, led)
        print(f'{p["id"]} 고침: ' + ' · '.join(x.partition("=")[0] for x in pos[1:]))
        return 0
    if name == 'topology':
        t = led.setdefault('topology', copy.deepcopy(DEFAULT_TOPOLOGY))
        if a.get('roles'):
            roles = json.loads(read_text(a['roles']))
            if (not isinstance(roles, list) or any(not isinstance(r, dict) or not isinstance(r.get('id'), str) or not r['id'].strip() for r in roles)
                    or len({r['id'] for r in roles}) != len(roles) or sum(1 for r in roles if r.get('main') is True) != 1):
                raise ValueError('역할 목록은 [{id, name, does, main}] 객체 목록이고, id 는 겹치지 않는 글이며, 메인(main: true)이 하나 있어야 합니다')
            if roles != t.get('roles'):
                t.update(roles=roles, assumed=True, note=LEGACY_TOPOLOGY_NOTE)
                t.pop('confirmed_roles_sha256', None)
        if a.get('confirmed'):
            confirmation = value_arg(a['confirmed']).strip()
            require(confirmation, '사용자 확인 원문이 필요합니다')
            t['assumed'] = False
            t['note'] = f'사용자 확인 {today()}: {confirmation}'
            t['confirmed_roles_sha256'] = json_sha(t['roles'])
        if a.get('roles') or a.get('confirmed'):
            write_summaries(lec, led); save(lec, led)
        print(('가정(사용자 확인 전)' if t.get('assumed') else '확인됨') + f' — {t.get("note", "")}')
        for r in t.get('roles') or []:
            print(f'  {r.get("id")}{" (메인)" if r.get("main") else ""}: {r.get("name")} — {r.get("does", "")}')
        return 0
    if name == 'handoff':
        if len(pos) != 1:
            raise ValueError('handoff <작업 번호> [--ready]')
        path, problems = handoff(lec, led, pos[0], bool(a.get('ready')))
        if path:
            write_summaries(lec, led); save(lec, led)
            print(f'지시문: {path}')
        for x in problems:
            print(x)
        if a.get('ready') and not problems:
            print('넘길 준비됨 — dispatch-brief 본문을 전달한 뒤 verify-handoff --dispatch <Orca ID> 로 수신을 확인합니다')
        return 1 if problems else 0
    if name == 'summary':
        changed = write_summaries(lec, led)
        save(lec, led)
        print(f'바뀐 파일 {len(changed)}개' + ''.join(NL + '  ' + c for c in changed))
        return 0
    if name == 'check':
        return report(lec, led, bool(a.get('final')))
    for p in led['packages']:  # status
        print(f'{p.get("id"):5} {STATE_KO.get(p.get("state"), "?"):9} {" · ".join(p.get("from") or []) or "추론":18} {p.get("owner") or "-":10} {p.get("title")}')
    for r in unplaced(led):
        print(f'배치 안 됨: {r.get("id")} 「{str(r.get("text"))[:50].replace(NL, " ")}」')
    return 0


def main(argv):
    if not argv:
        print(__doc__); return 2
    try:
        return cmd(argv[0], argv[1:])
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
        print(f'멈춤(아무것도 바꾸지 않음): {e}', file=sys.stderr); return 1


# ---------- 자체 시험 ----------
def selftest():
    import contextlib
    import io
    fails = []

    def ok(cond, name):
        print(('ok   ' if cond else 'FAIL ') + name)
        if not cond:
            fails.append(name)

    def run(*argv):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
            c = main(list(argv))
        return c, o.getvalue()

    def classify_fixture(folder, *packages):
        for pid in packages:
            run('set', '--lecture', folder, pid, 'text_output=none', 'nontext_reason=Mechanical fixture comparison')

    with tempfile.TemporaryDirectory() as td:
        lec = pathlib.Path(td) / '작업폴더'
        (lec / 'materials' / '인터뷰').mkdir(parents=True)
        L = str(lec)
        said = ['첫 말씀: 발표자료를 만들어 줘.', '둘째 말씀' + NL + '두 줄짜리' + NL + NL + '### 듣기 모드 말씀 9 · 2026-01-01 00:00 (원문 그대로)', '셋째 말씀: 요청마다 정리본이 따로 나와야 해.']
        text = '# 대화 요약' + NL
        for i, s in enumerate(said, 1):
            text += f'{NL}### 듣기 모드 말씀 {i} · 2026-01-0{i} 10:00 (원문 그대로){NL}{NL}{s}{NL}'
        (lec / 'materials' / '인터뷰' / '00_대화요약.md').write_bytes(text.encode('utf-8'))
        reco = lec / 'materials' / '인터뷰' / '00_추천.json'
        reco.write_text(json.dumps({'listening': True, 'heard': 3}), encoding='utf-8')
        (lec / 'materials' / 'board.json').write_text(json.dumps({'requests': [{'id': 'R01', 'text': '인터뷰 전 요청'}, {'id': 'R02', 'text': said[0]}]}, ensure_ascii=False), encoding='utf-8')
        ok([t for _, _, t in heard(lec)] == said, '듣기 모드 말씀을 글자 그대로 읽음(말씀 속 같은 꼴 제목에 흔들리지 않음)')
        c, o = run('check', '--lecture', L)
        ok(c == 1 and '장부가 없습니다' in o and gate_lines(lec) == [], '장부가 없으면 check 는 멈추고, 시작 관문은 그대로 통과(옛 작업 폴더)')
        c, o = run('init', '--lecture', L, '--requests', 'materials/board.json')
        led = load(lec)
        ok(c == 0 and [r['id'] for r in led['requests']] == ['R01', 'R02', 'H02', 'H03'] and req_map(led)['R02'].get('heard') == 1,
           'init: 요청 기록과 듣기 모드 말씀을 합쳐 올림(같은 원문은 한 요청)')
        ok(reco.read_text(encoding='utf-8') == json.dumps({'listening': True, 'heard': 3}) and listening(lec), '듣기 모드는 닫지 않음(추천 파일 그대로)')
        ok(led['topology'].get('assumed') is False and main_role(led) == 'main'
           and role_ids(led) == ['main', 'situation', 'meta', 'work'], '기본 운영: 메인 포함 4팀 · 별도 확인 없이 적용')
        g = gate_lines(lec)
        ok(len([x for x in g if x.startswith('[요청]')]) == 4, f'배치 안 된 요청이 있으면 시작 관문이 막음({len(g)}줄)')
        run('add', '--lecture', L, '--title', '발표자료 3장', '--from', 'R01,R02', '--kind', 'slides', '--unit', 'chapter', '--size', 'pages=7', '--owner', 'main', '--status', '설계 중',
            '--instruction', '3장을 만든다.')
        run('add', '--lecture', L, '--title', '원자료 분석', '--from', 'H02', '--owner', 'work', '--after-listen', '--instruction', '받은 자료를 끝까지 읽는다.')
        c, o = run('skip', '--lecture', L, 'H03', '--why', '시험: 규칙으로만 반영')
        led = load(lec)
        s1 = read_text(lec / led['packages'][0]['summary'])
        ok(s1.startswith('# 발표자료 3장' + NL + NL + '설계 중' + NL + NL + '## 작업 지시' + NL + NL + '3장을 만든다.' + NL + NL + NL + 'R01 · 인터뷰 전 요청' + NL + NL + 'R02 · ' + said[0] + NL),
           'add: 작업별 정리본을 따로 만들고 요청 원문을 그대로 넣음')
        ok((summary_dir(lec, led) / INDEX_NAME).exists() and '발표자료 3장' in read_text(summary_dir(lec, led) / INDEX_NAME), '작업별 목록을 만듦')
        err, _ = check(lec, led)
        ok(any(e.startswith('[분할] W01') and '> 5' in e for e in err) and not any(e.startswith('[요청]') for e in err), '발표자료 한 장이 5쪽을 넘는데 하위 작업이 없으면 막음')
        ok(any('[분할]' in x for x in gate_lines(lec)), '안 나눈 큰 작업은 시작 관문도 막음')
        run('add', '--lecture', L, '--title', '3장 1절', '--parent', 'W01', '--unit', 'section', '--kind', 'slides', '--size', 'pages=4', '--owner', 'work', '--inferred', '3장을 나눈 하위 작업')
        run('add', '--lecture', L, '--title', '3장 2절', '--parent', 'W01', '--unit', '장', '--kind', 'slides', '--size', 'pages=3', '--owner', 'work', '--inferred', '3장을 나눈 하위 작업')
        err, _ = check(lec, load(lec))
        ok([p['id'] for p in load(lec)['packages']] == ['W01', 'W02', 'W01-a', 'W01-b'], '하위 단위의 번호는 상위 번호에 -a · -b')
        ok(any('W01-b' in e and '단위(unit)' in e for e in err) and any('W01:' in e and '나눈 근거' in e for e in err), '하위 작업의 단위와 나눈 근거를 봄')
        run('set', '--lecture', L, 'W01-b', 'unit=page')
        run('set', '--lecture', L, 'W01', 'split_basis=토큰을 아끼려고 둘로')
        err, _ = check(lec, load(lec))
        ok(any('토큰 · 비용 절약' in e for e in err), '나눈 근거에 토큰 절약을 대면 막음')
        run('set', '--lecture', L, 'W01', 'split_basis=의미 단위: 절마다')
        c, o = run('check', '--lecture', L)
        ok(c == 0 and '사용자 확인 전 가정' not in o and '지시문이 아직 준비되지 않았습니다' in o,
           f'나누고 근거를 대면 통과 · 기본 4팀 · 지시문 알림(종료 {c})')
        ok(gate_lines(lec) == [], '빠진 요청 · 안 나눈 작업이 없으면 시작 관문 통과')
        # 지시문
        classify_fixture(L, 'W01-a')
        c, o = run('handoff', '--lecture', L, 'W01-a', '--ready')
        f3 = lec / load(lec)['packages'][2]['prompt']['path']
        ok(c == 1 and '아직 쓰지 않은 절' in o and 'agent' in o and '읽는 이' in o and f3.exists(), '지시문: 직접 쓸 절 · 에이전트 · 모델 · 에포트 · 읽는 이 · 산출물이 비면 준비되지 않음')
        ok(all(x in read_text(f3) for x in ('- 묶음 번호: W01-a', '- 읽는 이:', '- 산출물:', '- 출처:', '- 실행:', '- 분할:', '- 미확정', '- 다시 하지 않을 것:', '## 원문에서 지킬 것', '## 실행 프롬프트')),
           '지시문의 머리 줄과 절이 배정 명세 꼴')

        def fill(prompt_body):
            t = read_text(f3)
            for name in FREE_SECTIONS:
                body = prompt_body if name == '실행 프롬프트' else name + ' 본문'
                t = re.sub(r'(?ms)^(## ' + re.escape(name) + r'\n\n).*?(?=^## )', lambda m, b=body: m.group(1) + b + NL + NL, t)
            f3.write_bytes(t.encode('utf-8'))
        run('set', '--lecture', L, 'W01-a', 'agent=sub', 'model=m1', 'effort=high', 'instruction=1절 네 쪽을 만든다.', 'reader=수업을 듣는 학생', 'outputs=slides/3장1절.html',
            'undecided=U01,U02')
        fill('목표' + NL + '- 1절을 만든다' + NL + '범위' + NL + '- 1절만')
        c, o = run('handoff', '--lecture', L, 'W01-a', '--ready')
        ok(c == 1 and '빠진 줄: 수용 기준 · 보고' in o, '지시문: 실행 프롬프트에 수용 기준 · 보고가 빠지면 준비되지 않음')
        fill(NL.join(x + NL + '- ' + x + ' 내용' for x in PROMPT_LABELS))
        c, o = run('handoff', '--lecture', L, 'W01-a', '--ready')
        led = load(lec)
        ok(c == 0 and led['packages'][2]['prompt'].get('ready') is True and '상황 묘사 본문' in read_text(f3) and '1절 네 쪽을 만든다.' in read_text(f3) and 'U01 · U02' in read_text(f3),
           f'지시문: 다시 짜도 직접 쓴 절은 그대로 · 준비됨(종료 {c})')
        # K-10: the ready check needs the plan for the way the package will be opened, and records that way.
        ok(led['packages'][2]['prompt'].get('opened_as') == 'worker', 'K-10: 준비할 때 열기 방식(별도 일꾼)을 장부에 작성')
        plan_json = json.dumps({'execution': {'work_level': 'fixture', 'providers': {
            'claude': {'model': 'claude-fixture', 'effort': 'low'}, 'codex': {'model': 'm1', 'effort': 'high'}}}})
        run('set', '--lecture', L, 'W01-a', 'launch_plans=' + plan_json)
        c, o = run('handoff', '--lecture', L, 'W01-a', '--ready')
        ok(c == 1 and 'worker 계획이 없습니다' in o, 'K-10: 별도 일꾼으로 열 묶음에 worker 계획이 없으면 준비되지 않음')
        run('set', '--lecture', L, 'W01-a', 'launch_plans=')
        c, o = run('handoff', '--lecture', L, 'W01-a', '--ready')
        ok(c == 0 and load(lec)['packages'][2]['prompt'].get('ready') is True, 'K-10: 계획을 되돌리면 다시 준비됨')
        _, nt = check(lec, load(lec))
        ok(any('미확정 2개' in x for x in nt), '미확정 번호는 알림으로 모아 보임(실행자가 정하지 않음)')
        f3.write_bytes((read_text(f3) + '덧붙임' + NL).encode('utf-8'))
        err, _ = check(lec, load(lec))
        ok(any('준비 표시 뒤 바뀌었습니다' in e for e in err), '준비 표시 뒤 지시문이 바뀌면 알림')
        run('handoff', '--lecture', L, 'W01-a', '--ready')
        c, o = run('handoff', '--lecture', L, 'W01', '--ready')
        ok(c == 1 and '하위 작업마다' in o, '하위 작업이 있는 묶음은 통째로 넘기지 않음')
        c, o = run('handoff', '--lecture', L, 'W02', '--ready')
        ok(c == 1 and '듣는 중' in o, '듣기를 닫은 뒤 시작할 작업은 듣는 중에 넘길 준비가 되지 않음')
        run('set', '--lecture', L, 'W02', 'handed=sub')
        err, _ = check(lec, load(lec))
        ok(any('W02' in e and '준비' in e for e in err), '지시문 준비 없이 넘기면 막음')
        run('set', '--lecture', L, 'W02', 'handed=')
        # 끝
        c, o = run('check', '--lecture', L, '--final')
        ok(c == 1 and o.count('미완료 사유(open_reason)') == 4, '끝낼 때: 열린 작업마다 미완료 사유')
        ok(run('set', '--lecture', L, 'W01-a', 'state=done')[0] == 1, '준비 뒤 손으로 고친 지시문을 그대로 마칠 수 없음')
        f3.write_bytes(read_text(f3)[:-len('덧붙임' + NL)].encode('utf-8'))
        run('handoff', '--lecture', L, 'W01-a', '--ready')
        run('set', '--lecture', L, 'W01-a', 'state=done')
        err, _ = check(lec, load(lec))
        ok(any('W01-a' in e and '결과(result)' in e for e in err), '끝난 작업은 결과가 있어야')
        c, o = run('set', '--lecture', L, 'W01-a', 'result=slides/3장1절.html', '모르는키=1')
        ok(c == 1 and not load(lec)['packages'][2].get('result'), '모르는 키가 섞이면 아무것도 바꾸지 않음')
        run('set', '--lecture', L, 'W01-a', 'result=slides/3장1절.html')
        s3 = read_text(lec / load(lec)['packages'][2]['summary'])
        ok('## 결과' in s3 and '읽는 이: 수업을 듣는 학생' in s3, '결과 · 읽는 이가 정리본에 들어감')
        idx = summary_dir(lec, load(lec)) / INDEX_NAME
        idx.write_bytes((read_text(idx) + NL + '## 원문 대조' + NL + NL + '- 손으로 덧붙인 줄' + NL).encode('utf-8'))
        run('set', '--lecture', L, 'W02', 'status=대기 중')
        ok(read_text(idx).endswith(NL + '## 원문 대조' + NL + NL + '- 손으로 덧붙인 줄' + NL) and '대기 중' in read_text(idx), '목록 뒤에 손으로 덧붙인 글은 다시 써도 남음')
        # 원문 보호 · 새 말씀
        (lec / 'materials' / '인터뷰' / '00_대화요약.md').write_bytes((text + f'{NL}### 듣기 모드 말씀 4 · 2026-01-04 10:00 (원문 그대로){NL}{NL}넷째 말씀{NL}').encode('utf-8'))
        reco.write_text(json.dumps({'listening': True, 'heard': 4}), encoding='utf-8')
        err, _ = check(lec, load(lec))
        ok(any('올리지 않은 요청 1개' in e for e in err), '장부에 아직 없는 새 말씀을 알림')
        n, errs = heard_sync(lec)
        ok(n == 1 and not errs and load(lec)['requests'][-1]['text'] == '넷째 말씀' and listening(lec), 'heard_sync: 새 말씀을 올리고 배치 안 된 수를 돌려줌(듣기는 그대로)')
        (lec / 'materials' / 'board.json').write_text(json.dumps({'requests': [{'id': 'R01', 'text': '고친 요청'}]}, ensure_ascii=False), encoding='utf-8')
        c, o = run('sync', '--lecture', L)
        ok(c == 1 and '원문이 장부와 다릅니다' in o and req_map(load(lec))['R01']['text'] == '인터뷰 전 요청', '요청 기록의 원문이 바뀌면 멈추고 장부 원문은 그대로')
        led = load(lec); led['requests'][0]['text'] = '몰래 고침'; save(lec, led)
        err, _ = check(lec, load(lec))
        ok(any('sha256 다름' in e for e in err), '장부의 원문을 고치면 알림')
        # 역할 짜임
        led = load(lec); led['topology']['roles'] = [r for r in led['topology']['roles'] if not r.get('main')]; save(lec, led)
        err, _ = check(lec, load(lec))
        ok(any(e.startswith('[역할]') and '메인' in e for e in err), '역할 짜임에서 메인을 빼면 막음')
        rf = pathlib.Path(td) / 'roles.json'
        rf.write_text(json.dumps([{'id': 'main', 'name': '메인', 'main': True}, {'id': 'work', 'name': '수행'}]), encoding='utf-8')
        c, o = run('topology', '--lecture', L, '--roles', str(rf), '--confirmed', '두 역할로')
        ok(c == 0 and load(lec)['topology'].get('assumed') is False and role_ids(load(lec)) == ['main', 'work'], '역할 짜임을 바꾸고 확인을 적음(수가 정해져 있지 않음)')
        # 손으로 만든 정리본 올리기
        lec2 = pathlib.Path(td) / '옛작업'
        d2 = lec2 / 'materials' / '인터뷰' / '작업별_정리'
        d2.mkdir(parents=True)
        (lec2 / 'materials' / 'b.json').write_text(json.dumps([{'id': 'R15', 'text': '요청 열다섯'}, {'id': 'R16', 'text': '요청 열여섯'}], ensure_ascii=False), encoding='utf-8')
        a1 = '# 묶음 가' + NL + NL + '설계 중' + NL + NL + '## 작업 지시' + NL + NL + '지시 글.' + NL + NL + NL + 'R15 · 요청 열다섯' + NL + NL + 'R16 · 요청 열여섯' + NL
        a2 = '# 묶음 나' + NL + NL + '확인 완료' + NL + NL + '## 작업 지시' + NL + NL + '요청 없이 한 일.' + NL + NL
        a3 = '# 묶음 다' + NL + NL + '진행' + NL + NL + '## 작업 지시' + NL + NL + '지시.' + NL + NL + NL + 'R16 · 요청 열여섯' + NL + NL + '손으로 덧붙인 줄' + NL
        idx = '# 옛 작업별 정리' + NL + NL + '- [묶음 가](./10_묶음_가.md) — 설계 중' + NL + '- [묶음 나](./12_묶음_나.md) — 확인 완료' + NL + '- [묶음 다](./13_묶음_다.md) — 진행' + NL
        for nm, body in (('10_묶음_가.md', a1), ('12_묶음_나.md', a2), ('13_묶음_다.md', a3), (INDEX_NAME, idx)):
            (d2 / nm).write_bytes(body.encode('utf-8'))
        run('init', '--lecture', str(lec2), '--requests', 'materials/b.json')
        c, o = run('adopt', '--lecture', str(lec2))
        led2 = load(lec2)
        ok(c == 0 and [p['id'] for p in led2['packages']] == ['W10', 'W12', 'W13'] and led2['packages'][0]['from'] == ['R15', 'R16'] and led2['summary_dir'] == SUMMARY_LEGACY
           and led2['index_title'] == '옛 작업별 정리', 'adopt: 손으로 만든 정리본을 장부에 올림(번호 · 요청 · 자리 · 목록 제목)')
        ok(all(p.get('frozen') is True for p in led2['packages']), 'adopt: 손으로 만든 정리본은 모두 잠가 둠(frozen)')
        before = {f.name: f.read_bytes() for f in d2.iterdir()}
        run('summary', '--lecture', str(lec2))
        ok(before == {f.name: f.read_bytes() for f in d2.iterdir()}, 'adopt 뒤 summary: 손으로 만든 정리본 · 목록이 한 글자도 바뀌지 않음')
        c, o = run('check', '--lecture', str(lec2))
        ok(c == 1 and o.count('[작업] W12') == 1 and '[요청]' not in o, '요청 없이 넣은 작업은 까닭을 요구(요청은 모두 배치)')
        run('set', '--lecture', str(lec2), 'W12', 'inferred=대화 중 따로 부탁받은 일')
        c, o = run('check', '--lecture', str(lec2))
        ok(c == 0 and before == {f.name: f.read_bytes() for f in d2.iterdir()}, f'까닭을 적으면 통과 — 잠근 정리본은 그대로(종료 {c})')
        (d2 / '10_묶음_가.md').write_bytes(a1.replace('설계 중', '설계 끝 · 구현 대기').replace('R15 · 요청 열다섯' + NL + NL, '').encode('utf-8'))
        run('summary', '--lecture', str(lec2))
        led2 = load(lec2)
        ok(led2['packages'][0]['status'] == '설계 끝 · 구현 대기' and '— 설계 끝 · 구현 대기' in read_text(d2 / INDEX_NAME) and led2['packages'][0]['from'] == ['R16']
           and any('[요청] R15' in x for x in gate_lines(lec2)),
           '잠근 정리본을 손으로 고치면 장부 · 목록이 그 파일을 따라감(파일에서 뺀 요청은 다시 「배치 안 됨」)')
        (d2 / '10_묶음_가.md').write_bytes(a1.replace(NL, chr(13) + NL).encode('utf-8'))
        ok(load(lec2)['packages'][0]['from'] == ['R15', 'R16'] and gate_lines(lec2) == [], '잠근 정리본을 CRLF 로 저장해도 그대로 따라감')
        (d2 / '10_묶음_가.md').write_bytes(b'# only a title')
        err, _ = check(lec2, load(lec2))
        ok(any('W10' in e and '꼴을 읽지 못했습니다' in e for e in err), '잠근 정리본의 꼴이 깨지면 알림(조용히 옛 값을 쓰지 않음)')
        (d2 / '10_묶음_가.md').write_bytes(a1.encode('utf-8'))
        c1, o1 = run('place', '--lecture', str(lec2), 'R15', 'W13')
        c2, o2 = run('set', '--lecture', str(lec2), 'W13', 'status=장부에서 고침')
        ok(c1 == 1 and c2 == 1 and '잠겨' in o1 and '잠겨' in o2 and load(lec2)['packages'][2]['from'] == ['R16'], '잠근 정리본에는 장부 명령으로 요청 · 상태를 덧대지 않음(파일이 기준)')
        (lec2 / 'materials' / 'b.json').rename(lec2 / 'materials' / 'b_옮김.json')
        c, o = run('sync', '--lecture', str(lec2))
        ok(c == 1 and '요청을 올렸던 요청 기록이 없습니다' in o and any('[요청]' in x for x in gate_lines(lec2)), '요청을 올렸던 요청 기록이 사라지면 알리고 막음')
        (lec2 / 'materials' / 'b_옮김.json').rename(lec2 / 'materials' / 'b.json')
        run('set', '--lecture', str(lec2), 'W12', 'frozen=false')
        ok('추론' in read_text(d2 / '12_묶음_나.md'), '잠금을 풀면(frozen=false) 도구가 정리본을 맡아 다시 씀')
        (d2 / '12_묶음_나.md').write_bytes(a2.encode('utf-8'))
        run('set', '--lecture', str(lec2), 'W12', 'frozen=true')
        run('summary', '--lecture', str(lec2))
        ok(plan_lines(lec2)[1] == '## 작업 분할' and any('| W10 |' in x for x in plan_lines(lec2)), '계획 문서에 넣을 절')
        # 손으로 쓴 배정 명세(묶음마다 한 파일)를 지시문으로 잇기
        sd = d2 / '배정명세'
        sd.mkdir()
        body = NL.join(x + NL + '- ' + x + ' 내용' for x in PROMPT_LABELS)
        spec10 = ('# W10 묶음 가 — 배정 명세' + NL + NL + '- 묶음 번호: W10 (하위 단위 W10-a · W10-b)' + NL + '- 읽는 이: 엔진 담당 · 메인' + NL + '- 산출물: 설계서' + NL
                  + '- 실행: 일꾼 모델 가 / high. 뒤 작업의 기준' + NL + '- 미확정: U01 · U17' + NL + '- 다시 하지 않을 것: 이미 한 변환' + NL + NL + '## 원문에서 지킬 것' + NL + NL + '- 지킬 말' + NL + NL
                  + '## 실행 프롬프트 — W10-a' + NL + NL + '```text' + NL + body.replace('범위', '## 코드 블록 안의 제목 꼴' + NL + '범위', 1) + NL + '```' + NL + NL + '## 실행 프롬프트 — W10-b' + NL + NL + '```text' + NL + '목표' + NL + '- 나' + NL + '```' + NL)
        spec00 = '# W00 원본 사본 보관 (추론) — 배정 명세' + NL + NL + '- 읽는 이: 메인' + NL + '- 미확정: U19' + NL
        (sd / '10_묶음_가_배정.md').write_bytes(spec10.encode('utf-8'))
        (sd / '00_원본_사본_보관_배정.md').write_bytes(spec00.encode('utf-8'))
        before = {f.name: f.read_bytes() for f in list(d2.glob('*.md')) + list(sd.glob('*.md'))}
        c, o = run('adopt', '--lecture', str(lec2), '--prompts', 'materials/인터뷰/작업별_정리/배정명세')
        led2 = load(lec2)
        p10, p00 = pack_map(led2)['W10'], pack_map(led2).get('W00')
        ok(c == 0 and p10['prompt'].get('external') is True and p10.get('reader') == '엔진 담당 · 메인' and p10.get('undecided') == ['U01', 'U17'] and p10.get('exec', '').startswith('일꾼 모델 가')
           and p00 is not None and p00.get('inferred') and p00['title'] == '원본 사본 보관 (추론)', 'adopt --prompts: 배정 명세를 지시문으로 잇고 머리 줄을 장부 칸으로(명세에만 있는 묶음도 올림)')
        ok(all(f.read_bytes() == before[f.name] for f in list(sd.glob('*.md')) + [d2 / x for x in ('10_묶음_가.md', '12_묶음_나.md', '13_묶음_다.md')]) and (lec2 / p00['summary']).exists()
           and [x for x in read_text(d2 / INDEX_NAME).split(NL) if '원본 사본 보관 (추론)' not in x] == before[INDEX_NAME].decode('utf-8').split(NL)
           and read_text(d2 / INDEX_NAME).split(NL)[2].startswith('- [원본 사본 보관 (추론)](./00_'),
           'adopt --prompts: 손으로 쓴 명세 · 정리본은 그대로, 명세에만 있던 묶음의 정리본만 새로(목록에는 한 줄이 늘어남)')
        run('set', '--lecture', str(lec2), 'W10', 'owner=work')
        # R01 N1: the exec line never stands in for the model and the effort; the ledger holds them.
        run('set', '--lecture', str(lec2), 'W10', 'agent=a', 'model=m', 'effort=high')
        classify_fixture(str(lec2), 'W10')
        c, o = run('handoff', '--lecture', str(lec2), 'W10', '--ready')
        ok(c == 1 and '실행 프롬프트 — W10-b' in o and '빠진 줄' in o and '실행 프롬프트 — W10-a' not in o and (sd / '10_묶음_가_배정.md').read_bytes() == before['10_묶음_가_배정.md'],
           '손으로 쓴 명세: 실행 프롬프트마다 꼭 있어야 하는 줄을 보고(코드 블록 안의 제목 꼴은 세지 않음) 파일은 고치지 않음')
        (sd / '10_묶음_가_배정.md').write_bytes(spec10.replace('목표' + NL + '- 나', body).encode('utf-8'))
        c, o = run('handoff', '--lecture', str(lec2), 'W10', '--ready')
        ok(c == 0 and pack_map(load(lec2))['W10']['prompt'].get('ready') is True, f'손으로 쓴 명세가 갖춰지면 준비됨(에이전트 · 모델 · 에포트는 장부에서 — 종료 {c})')
        # R01 N1: an exec line alone leaves the receiver without a model and an effort.
        n1 = copy.deepcopy(load(lec2))
        n1_pack = pack_map(n1)['W10']
        for key in ('agent', 'model', 'effort'):
            n1_pack.pop(key, None)
        n1_pack['exec'] = '아무 글'
        n1_problems = handoff_problems(lec2, n1, n1_pack, read_text(lec2 / n1_pack['prompt']['path']), check_material=False)
        ok(any('model' in e and 'effort' in e and 'exec 한 줄은' in e for e in n1_problems),
           'exec 한 줄만 있고 모델 · 에포트가 없으면 준비를 거절(N1)')
        try:
            select_package_launch(n1, n1_pack, 'execution', 'codex', None, None)
            ok(False, '모델 · 에포트 없는 옛 방식 실행을 거절(N1)')
        except ValueError:
            ok(True, '모델 · 에포트 없는 옛 방식 실행을 거절(N1)')
        # 하위 단위: 번호를 직접 정해 올리고, 상위 묶음의 명세에서 자기 절만 검사하며, 비워 둔 칸은 상위에서 물려받는다
        (sd / '10_묶음_가_배정.md').write_bytes(spec10.encode('utf-8'))  # W10-b 절에는 수용 기준 · 보고가 없다
        run('add', '--lecture', str(lec2), '--id', 'W10-a', '--parent', 'W10', '--title', '설계', '--from', 'R15')
        run('add', '--lecture', str(lec2), '--id', 'W10-b', '--parent', 'W10', '--title', '적용', '--from', 'R16')
        c0, o0 = run('add', '--lecture', str(lec2), '--id', 'W11-a', '--parent', 'W10', '--title', '잘못된 번호')
        classify_fixture(str(lec2), 'W10-a', 'W10-b')
        ca, oa = run('handoff', '--lecture', str(lec2), 'W10-a', '--ready')
        cb, ob = run('handoff', '--lecture', str(lec2), 'W10-b', '--ready')
        pa = pack_map(load(lec2))['W10-a']
        ok(c0 == 1 and ca == 0 and pa['prompt'].get('ready') is True and pa['prompt'].get('external') is True and pa['prompt']['path'].endswith('10_묶음_가_배정.md')
           and cb == 1 and '실행 프롬프트 — W10-b' in ob and 'W10-a」' not in ob and pa['summary'].endswith('/10-a_설계.md'),
           f'하위 단위: 상위 명세의 자기 절만 검사 · 맡는 쪽 · 읽는 이 · 산출물은 상위에서 물려받음 · 정리본 이름은 번호를 따름({c0} · {ca} · {cb})')
        ok((sd / '10_묶음_가_배정.md').read_bytes() == spec10.encode('utf-8'), '하위 단위의 지시문 검사도 손으로 쓴 명세를 고치지 않음')
        # ---- 교차 검토(R01)에서 고친 방어 ----
        PR = ('adopt', '--lecture', str(lec2), '--prompts', 'materials/인터뷰/작업별_정리/배정명세')
        s10 = sd / '10_묶음_가_배정.md'
        full10 = spec10.replace('목표' + NL + '- 나', body)
        c, o = run('handoff', '--lecture', str(lec2), 'W10', '--ready')
        ok(c == 1 and '하위 작업마다' in o, '손으로 쓴 명세가 있어도 하위 작업이 있는 묶음은 통째로 넘길 준비가 되지 않음')
        s10.write_bytes(full10.replace('## 실행 프롬프트 — W10-b', '## 실행 프롬프트 — 다른 단위').encode('utf-8'))
        c, o = run('handoff', '--lecture', str(lec2), 'W10-b', '--ready')
        ok(c == 1 and '절이 명세에 없습니다' in o, '하위 단위: 명세에 자기 절이 없으면 다른 단위의 절로 준비되지 않음')
        s10.write_bytes(full10.replace('## 실행 프롬프트 — W10-b', '## 실행 프롬프트 — 나머지 (W10-b ~ W10-c 공통)').encode('utf-8'))
        c, o = run('handoff', '--lecture', str(lec2), 'W10-b', '--ready')
        ok(c == 0 and names_unit('제작 이력 (W05-g1 ~ W05-g5 공통)', 'W05-g3') and not names_unit('자료별 (W05-a ~ W05-f 공통)', 'W05-g3') and not names_unit('W10-a', 'W10-ab')
           and names_unit('자료별 (W05-a ~ W05-f 공통)', 'W05-c') and not names_unit('자료별 (W05-a ~ W05-f 공통)', 'W05-z') and not names_unit('제작 이력 (W05-g1 ~ W05-g5 공통)', 'W05-g6'),
           f'하위 단위: 절 제목의 범위(W10-b ~ W10-c)도 자기 절로 봄({c})')
        s10.write_bytes(spec10.replace('목표' + NL + '- 나', NL.join(x + ':' for x in PROMPT_LABELS)).encode('utf-8'))
        c, o = run('handoff', '--lecture', str(lec2), 'W10-b', '--ready')
        ok(c == 1 and '내용이 빈 줄' in o, '실행 프롬프트에 줄 이름만 있고 내용이 비면 준비되지 않음')
        s10.write_bytes(full10.encode('utf-8'))
        run('handoff', '--lecture', str(lec2), 'W10-a', '--ready')
        run('place', '--lecture', str(lec2), 'R16', 'W10-a')
        err, _ = check(lec2, load(lec2))
        ok(any('W10-a' in e and '준비 표시 뒤 장부의' in e for e in err), '준비 표시 뒤 요청을 더 이으면 준비를 다시 받게 함(옛 지시문이 넘어가지 않게)')
        run('handoff', '--lecture', str(lec2), 'W10-a', '--ready')
        err, _ = check(lec2, load(lec2))
        ok(not any('W10-a' in e and '[지시문]' in e for e in err), '다시 준비 검사를 받으면 풀림')
        run('set', '--lecture', str(lec2), 'W10-a', 'handed=일꾼')
        run('set', '--lecture', str(lec2), 'W10', 'handed=일꾼')
        err, nt = check(lec2, load(lec2))
        ok(any('W10:' in e and '통째로 넘겼습니다' in e for e in err), '하위 작업이 있는 묶음을 통째로 넘긴 기록을 막음')
        run('set', '--lecture', str(lec2), 'W10', 'handed=')
        spec13 = ('# W13 묶음 다 — 배정 명세' + NL + NL + '- 읽는 이: 메인' + NL + '- 산출물: 정리 글' + NL + '- 실행: 일꾼 모델 나 / medium' + NL + NL
                  + '## 실행 프롬프트' + NL + NL + body + NL)
        (sd / '13_묶음_다_배정.md').write_bytes(spec13.encode('utf-8'))
        run(*PR)
        run('set', '--lecture', str(lec2), 'W13', 'owner=work', 'agent=a', 'model=m', 'effort=high')
        classify_fixture(str(lec2), 'W13')
        c, o = run('handoff', '--lecture', str(lec2), 'W13', '--ready')
        run(*PR)
        p13 = pack_map(load(lec2))['W13']
        ok(c == 0 and p13['prompt'].get('ready') is True and p13.get('outputs') == '정리 글', f'명세가 그대로면 다시 올려도 준비 표시가 남음({c})')
        (sd / '13_묶음_다_배정.md').write_bytes(spec13.replace('- 산출물: 정리 글' + NL, '').encode('utf-8'))
        run(*PR)
        c, o = run('handoff', '--lecture', str(lec2), 'W13', '--ready')
        ok(c == 1 and '산출물' in o and not pack_map(load(lec2))['W13'].get('outputs'), '명세에서 지운 칸은 다시 올리면 장부에서도 지워짐(옛 값으로 준비되지 않음)')
        (sd / '13_묶음_다_배정.md').write_bytes(spec13.encode('utf-8'))
        run(*PR)
        c, o = run('adopt', '--lecture', str(lec2), '--summaries', 'materials/없는폴더')
        c9, o9 = run('adopt', '--lecture', str(lec2), '--summaries', 'materials')
        ok(c == 1 and c9 == 1 and load(lec2)['summary_dir'] == SUMMARY_LEGACY, '없는 정리본 폴더 · 이미 정리본이 있는 장부의 폴더 바꾸기는 거절')
        # 새 작업 폴더: 듣기 기록 · 배치 판정 · 나누기 · 지시문 보호
        lec3 = pathlib.Path(td) / '새작업'
        (lec3 / 'materials' / '인터뷰').mkdir(parents=True)
        L3, hf, rf3 = str(lec3), lec3 / 'materials' / '인터뷰' / '00_대화요약.md', lec3 / 'materials' / '인터뷰' / '00_추천.json'

        def heard_file(items, n=None, crlf=False, on=False):
            t = '# 대화 요약' + NL + ''.join(f'{NL}### 듣기 모드 말씀 {i} · 2026-02-0{i} 10:00 (원문 그대로){NL}{NL}{s}{NL}' for i, s in enumerate(items, 1))
            hf.write_bytes((t.replace(NL, chr(13) + NL) if crlf else t).encode('utf-8'))
            rf3.write_text(json.dumps({'listening': on, 'heard': len(items) if n is None else n}), encoding='utf-8')
        heard_file(['가 말씀', '나 말씀' + NL + '둘째 줄'], crlf=True)
        ok([t for _, _, t in heard(lec3)] == ['가 말씀', '나 말씀' + NL + '둘째 줄'], 'CRLF 로 저장된 듣기 기록도 그대로 읽음')
        heard_file(['가 말씀', '나 말씀' + NL + '둘째 줄'], n=3)
        run('init', '--lecture', L3)
        ok(any('말씀 수가 맞지 않습니다' in x and '3개' in x and '2개' in x for x in gate_lines(lec3)) and load(lec3)['requests'] == [],
           '적힌 말씀 수와 읽힌 제목 수가 다르면 막고, 맞을 때까지 장부에 올리지 않음(잘못 합쳐진 원문이 굳지 않게)')
        heard_file(['가 말씀'], n=0)
        ok(any('말씀 수가 맞지 않습니다' in x for x in gate_lines(lec3)) and load(lec3)['requests'] == [], '적힌 수가 실제보다 작아도(옛 파일을 되돌린 경우) 막음')
        heard_file(['가 말씀', '나 말씀' + NL + '둘째 줄'])
        run('sync', '--lecture', L3)
        ok([r['text'] for r in load(lec3)['requests']] == ['가 말씀', '나 말씀' + NL + '둘째 줄'], '제목을 바로잡고 다시 맞추면 두 말씀이 모두 올라감')
        heard_file(['가 말씀' + NL + NL + '### 듣기 모드 말씀 2 · 2026-02-02 10:00 (원문 그대로)' + NL + NL + '끼어든 글', '나 말씀' + NL + '둘째 줄'])
        g = gate_lines(lec3)
        ok(any('어디서 끊을지 알 수 없습니다' in x for x in g) and not any('원문이 장부' in x for x in g) and [r['text'] for r in load(lec3)['requests']] == ['가 말씀', '나 말씀' + NL + '둘째 줄'],
           '말씀 안에 다음 번호의 제목 꼴 줄이 있으면 짐작으로 자르지 않고 알림')
        heard_file(['가 말씀', '나 말씀' + NL + '둘째 줄'])
        run('add', '--lecture', L3, '--title', '발표 한 장', '--from', 'H01', '--kind', '발표자료', '--unit', 'chapter', '--owner', 'work', '--reader', '수업을 듣는 학생', '--outputs', 'slides/한장.html',
            '--exec', '일꾼 모델 / high', '--agent', 'a', '--model', 'm', '--effort', 'high', '--instruction', '한 장을 만든다.')
        run('add', '--lecture', L3, '--title', '따로 부탁받은 일', '--from', 'H02', '--instruction', '따로 한다.')
        g = gate_lines(lec3)
        ok(pack_map(load(lec3))['W01']['kind'] == 'slides' and any('[분할] W01' in x and '분량(size.pages)' in x for x in g),
           '자료 종류의 다른 이름(발표자료)도 규칙이 알아봄 · 장의 쪽수를 적지 않으면 나눌지 볼 수 없어 막음')
        run('set', '--lecture', L3, 'W01', 'size.pages=8')
        c, o = run('handoff', '--lecture', L3, 'W01', '--ready')
        ok(c == 1 and '> 5' in o and '하위 작업이 없습니다' in o, '나눠야 할 큰 장은 넘길 준비가 되지 않음')
        run('add', '--lecture', L3, '--title', '한 장 1쪽', '--parent', 'W01', '--unit', 'page', '--size', 'pages=1', '--inferred', '장을 쪽으로 나눔')
        run('set', '--lecture', L3, 'W01', 'split_basis=의미 단위: 쪽마다')
        run('set', '--lecture', L3, 'W01-a', 'state=dropped', 'open_reason=시험으로 뺌')
        ok(any('[분할] W01' in x and '하위 작업이 없습니다' in x for x in gate_lines(lec3)), '뺀 하위 작업만 있으면 나눈 것으로 세지 않음')
        run('set', '--lecture', L3, 'W01-a', 'state=open', 'open_reason=')
        run('add', '--lecture', L3, '--title', '중간 절', '--parent', 'W01', '--unit', 'section', '--size', 'pages=4', '--inferred', '나머지 쪽')
        run('add', '--lecture', L3, '--title', '마지막 절', '--parent', 'W01', '--unit', 'section', '--size', 'pages=3', '--inferred', '나머지 쪽')
        run('add', '--lecture', L3, '--title', '발표자료 전체 구성', '--kind', 'slides', '--unit', 'deck', '--size', 'pages=12', '--inferred', '전체 구성안')
        ok(gate_lines(lec3) == [], '장 단위가 아닌 묶음(발표자료 전체)에는 5쪽 규칙을 대지 않음')
        c, o = run('handoff', '--lecture', L3, 'W01-a')
        fa = lec3 / pack_map(load(lec3))['W01-a']['prompt']['path']
        ok('- 읽는 이: 수업을 듣는 학생' in read_text(fa) and '일꾼 모델 / high' in read_text(fa) and '### H01' in read_text(fa) and '상위 묶음 W01 의 요청 원문' in read_text(fa),
           '하위 단위의 지시문에 상위에서 물려받은 읽는 이 · 실행 · 요청 원문이 실제로 들어감')
        run('set', '--lecture', L3, 'W02', 'state=dropped')
        ok(any('[요청] H02' in x for x in gate_lines(lec3)), '까닭 없이 뺀 묶음에만 걸린 요청은 배치로 세지 않음')
        run('set', '--lecture', L3, 'W02', 'open_reason=인증 토큰 만료로 자료를 열 수 없음')
        err, _ = check(lec3, load(lec3))
        ok(gate_lines(lec3) == [] and not any('토큰 · 비용 절약' in e for e in err), '까닭을 남겨 뺀 묶음은 배치로 셈 · 「인증 토큰 만료」 같은 진행 장애는 절약 사유로 보지 않음')
        run('set', '--lecture', L3, 'W02', 'open_reason=비용을 아끼려고 한 번에 함')
        err, _ = check(lec3, load(lec3))
        ok(any('W02' in e and '토큰 · 비용 절약' in e for e in err), '미완료 사유에 비용 절약을 대면 막음')
        run('set', '--lecture', L3, 'W02', 'open_reason=', 'state=open')
        c, o = run('set', '--lecture', L3, 'W02', 'title=')
        ok(c == 1 and pack_map(load(lec3))['W02']['title'] == '따로 부탁받은 일', '묶음의 이름은 비울 수 없음')
        led3 = load(lec3); led3['packages'][1].pop('title'); save(lec3, led3)
        ok(any('[요청] H02' in x for x in gate_lines(lec3)), '이름이 없는(꼴이 틀린) 묶음에만 걸린 요청은 배치로 세지 않음')
        led3 = load(lec3); led3['packages'][1]['title'] = '따로 부탁받은 일'; save(lec3, led3)
        run('set', '--lecture', L3, 'W01', 'needs=W02'); run('set', '--lecture', L3, 'W02', 'needs=W01')
        err, _ = check(lec3, load(lec3))
        ok(any(e.startswith('[작업]') and '돌고 돕니다' in e and 'needs' in e for e in err), '앞선 작업이 서로를 기다리면(순환) 알림')
        run('set', '--lecture', L3, 'W01', 'needs='); run('set', '--lecture', L3, 'W02', 'needs=')
        run('set', '--lecture', L3, 'W02', 'owner=work', 'state=done', 'result=끝')
        err, _ = check(lec3, load(lec3))
        ok(any('W02' in e and '기록 없이 끝났습니다' in e for e in err), '일꾼에게 맡긴 작업이 지시문 준비 없이 끝나면 막음')
        run('set', '--lecture', L3, 'W02', 'owner=main', 'state=open', 'result=')
        err, _ = check(lec3, load(lec3))
        ok(not any('W02' in e and '[지시문]' in e for e in err), '메인이 직접 한 작업은 지시문을 요구하지 않음')
        # 지시문: 직접 쓴 글을 지우지 않는다
        run('handoff', '--lecture', L3, 'W02')
        pf = lec3 / pack_map(load(lec3))['W02']['prompt']['path']
        pf.write_bytes(read_text(pf).replace(f'{TODO} — {FREE_WHO["상황 묘사"]})', '직접 쓴 상황').replace(NL, chr(13) + NL).encode('utf-8'))
        c, o = run('handoff', '--lecture', L3, 'W02')
        ok(c == 0 and '직접 쓴 상황' in read_text(pf), 'CRLF 로 저장한 지시문을 다시 짜도 직접 쓴 절이 남음')
        pf.write_bytes(read_text(pf).replace('## 상황 묘사' + NL, '## 상황 묘사 (고침)' + NL).encode('utf-8'))
        keep = pf.read_bytes()
        c, o = run('handoff', '--lecture', L3, 'W02')
        ok(c == 1 and '사라져 쓰지 않았습니다' in o and pf.read_bytes() == keep, '절 제목을 바꿔 직접 쓴 글이 사라질 때는 다시 짜지 않고 멈춤')
        pf.write_bytes(read_text(pf).replace('## 상황 묘사 (고침)' + NL, '## 상황 묘사' + NL).encode('utf-8'))
        run('add', '--lecture', L3, '--title', '손으로 쓴 지시문이 먼저 있던 일', '--inferred', '시험')
        p4 = pack_map(load(lec3))['W04']
        hand = lec3 / prompt_path(p4)
        hand.write_bytes(('# 내가 쓴 지시문' + NL + NL + '이 글은 도구가 만든 것이 아니다.' + NL).encode('utf-8'))
        c, o = run('handoff', '--lecture', L3, 'W04')
        ok(c == 1 and hand.read_bytes().decode('utf-8').startswith('# 내가 쓴 지시문') and not pack_map(load(lec3))['W04'].get('prompt'), '지시문 자리에 장부가 모르는 손으로 쓴 파일이 있으면 덮어쓰지 않음')
        hand.unlink()
        # 목록: 손으로 쓴 머리말 · 덧붙인 링크
        ix = summary_dir(lec3, load(lec3)) / INDEX_NAME
        rows = read_text(ix).split(NL)
        ix.write_bytes(NL.join(rows[:2] + ['손으로 쓴 머리말', ''] + rows[2:-1] + ['- [참고 자료](./참고.md)', '']).replace(NL, chr(13) + NL).encode('utf-8'))
        run('set', '--lecture', L3, 'W02', 'status=진행 중')
        t = read_text(ix)
        ok(t.count('손으로 쓴 머리말') == 1 and t.count('- [참고 자료](./참고.md)') == 1 and t.index('손으로 쓴 머리말') < t.index('- [') and '진행 중' in t
           and all(t.count(f'(./{pathlib.PurePosixPath(p["summary"]).name})') == 1 for p in load(lec3)['packages']) and t.count('# ') == 1,
           '목록: 손으로 쓴 머리말 · 덧붙인 링크 줄은 남고 묶음 줄만 한 번씩 다시 씀(CRLF 포함)')
        run('summary', '--lecture', L3)
        ok(read_text(ix) == t, '목록을 다시 써도 그대로(되풀이해도 늘지 않음)')
        # 번호
        for _ in range(27):
            run('add', '--lecture', L3, '--title', '쪽', '--parent', 'W03', '--inferred', '쪽마다')
        c, o = run('add', '--lecture', L3, '--id', 'w02', '--title', '대소문자만 다른 번호', '--inferred', '시험')
        ok('W03-aa' in pack_map(load(lec3)) and 'W03-z' in pack_map(load(lec3)) and c == 1, '하위 단위가 26개를 넘어도 번호가 이어짐(aa) · 대소문자만 다른 번호는 거절')
        led3 = load(lec3)
        ledger_path(lec3).write_bytes(ledger_path(lec3).read_bytes() + b' ')
        try:
            save(lec3, led3); hit = False
        except ValueError:
            hit = True
        ok(hit and ledger_path(lec3).read_bytes().endswith(b' '), '읽은 뒤 다른 쪽이 고친 장부는 덮어쓰지 않고 멈춤')
        ok(not list(ledger_path(lec3).parent.glob('*.tmp*')), '장부를 쓰다 만 임시 파일이 남지 않음')
        # 같은 말을 다시 한 것은 새 요청
        lec5 = pathlib.Path(td) / '되풀이'
        (lec5 / 'materials' / '인터뷰').mkdir(parents=True)
        (lec5 / 'materials' / 'b.json').write_text(json.dumps([{'id': 'R01', 'text': '같은 말'}], ensure_ascii=False), encoding='utf-8')
        run('init', '--lecture', str(lec5), '--requests', 'materials/b.json')
        run('add', '--lecture', str(lec5), '--title', '첫 번째로 한 일', '--from', 'R01', '--owner', 'main')
        run('set', '--lecture', str(lec5), 'W01', 'state=done', 'result=끝')
        (lec5 / 'materials' / '인터뷰' / '00_대화요약.md').write_bytes(f'# 대화 요약{NL}{NL}### 듣기 모드 말씀 1 · 2026-03-01 10:00 (원문 그대로){NL}{NL}같은 말{NL}'.encode('utf-8'))
        (lec5 / 'materials' / '인터뷰' / '00_추천.json').write_text(json.dumps({'listening': True, 'heard': 1}), encoding='utf-8')
        n, errs = heard_sync(lec5)
        ok(n == 1 and [r['id'] for r in load(lec5)['requests']] == ['R01', 'H01'], '이미 끝난 요청과 같은 말을 다시 하면 새 요청으로 올림(끝난 요청에 묻히지 않음)')
        g0, orig = globals(), config
        lec7 = pathlib.Path(td) / '듣기만'
        (lec7 / 'materials' / '인터뷰').mkdir(parents=True)
        g0['config'] = lambda: dict(orig(), listen_ledger=False)
        try:
            n7, e7 = heard_sync(lec7)
        finally:
            g0['config'] = orig
        ok(n7 is None and not ledger_path(lec7).exists(), '데이터 폴더 설정(listen_ledger: false)이면 듣기만으로 장부를 새로 만들지 않음')
        # 손으로 고친 장부: 꼴이 틀리거나 서로 어긋난 것
        lec6 = pathlib.Path(td) / '어긋남'
        (lec6 / 'materials' / '인터뷰').mkdir(parents=True)
        (lec6 / 'materials' / '인터뷰' / '00_추천.json').write_text(json.dumps({'listening': True}), encoding='utf-8')

        def raw(reqs, packs, **more):
            ledger_path(lec6).write_text(json.dumps(dict({'requests': reqs, 'packages': packs, 'topology': DEFAULT_TOPOLOGY}, **more), ensure_ascii=False), encoding='utf-8')
        R1 = {'id': 'R1', 'text': 'x', 'sha256': sha('x')}
        raw([R1], [{'id': 'W01', 'title': 't', 'state': 'open', 'from': [['R1']]}])
        g1 = gate_lines(lec6)
        c, o = run('check', '--lecture', str(lec6))
        ok(c == 1 and '글 목록이어야 합니다' in o, '값의 종류가 틀린 장부는 check 도 까닭을 말하고 멈춤(예외로 죽지 않음)')
        raw([R1], [], topology='네 팀')
        g2 = gate_lines(lec6)
        raw([{'id': ['R9'], 'text': 'x'}], [])
        ok(all(len(x) == 1 and '읽지 못했습니다' in x[0] for x in (g1, g2, gate_lines(lec6))), '값의 종류가 틀린 장부는 예외로 죽지 않고 시작 관문이 막음')
        W = {'title': 't', 'state': 'open', 'from': ['R1']}
        raw([R1], [dict(W, id='W01', needs=['W09']), dict(W, id='W01'), dict(W, id='W02', parent='W08', owner='ghost'), dict(W, id='W03', state='done', result='r'),
                   dict(W, id='W03-a', parent='W03'), dict(W, id='W04', after_listen=True, handed={'to': 'x'}, prompt={'path': 'p.md', 'ready': False})])
        err, _ = check(lec6, load(lec6))
        ok(all(any(k in e for e in err) for k in ('[장부]', 'needs 가 없는 작업', '상위 작업이 없습니다 — W08', "맡는 쪽 'ghost'", '하위 작업이 아직 열려', '듣는 중에 넘겼습니다'))
           and any('[장부]' in x for x in gate_lines(lec6)), '겹친 번호 · 없는 앞선 작업 · 없는 상위 · 없는 역할 · 열린 하위 · 듣는 중 넘김을 모두 알림(겹친 번호는 시작 관문도 막음)')
        raw([R1], [dict(W, id='W01', parent='W02'), dict(W, id='W02', parent='W01')])
        err, _ = check(lec6, load(lec6))
        ok(any('상위 작업(parent)이 돌고 돕니다' in e for e in err), '상위 작업이 서로를 가리키면(순환) 알림')
        # 하위 단위의 정리본 이름을 올리면 번호와 상위를 되살린다
        lec4 = pathlib.Path(td) / '하위올림'
        d4 = lec4 / 'materials' / '작업별_정리'
        d4.mkdir(parents=True)
        for nm in ('10_가.md', '10-a_나.md'):
            (d4 / nm).write_bytes(('# ' + nm + NL + NL + '진행' + NL + NL + '## 작업 지시' + NL + NL + '지시.' + NL + NL).encode('utf-8'))
        run('init', '--lecture', str(lec4))
        c, o = run('adopt', '--lecture', str(lec4), '--summaries', 'materials/없는폴더')
        ok(c == 1 and load(lec4)['summary_dir'] == SUMMARY_NEW, '아직 묶음이 없는 장부도 없는 정리본 폴더는 받지 않음(장부에 적지 않음)')
        run('adopt', '--lecture', str(lec4))
        p4 = pack_map(load(lec4))
        ok(set(p4) == {'W10', 'W10-a'} and p4['W10-a'].get('parent') == 'W10', '하위 단위의 정리본(10-a_)을 올리면 번호(W10-a)와 상위(W10)를 되살림')
        # ---- 교차 검토(R02)에서 고친 방어 ----
        import time as _time
        lec8 = pathlib.Path(td) / '두번째검토'
        (lec8 / 'materials' / '인터뷰').mkdir(parents=True)
        L8 = str(lec8)
        (lec8 / 'materials' / 'b.json').write_text(json.dumps([
            {'id': 'R01', 'text': '첫 요청' + NL + '## 메모' + NL + '원문 안의 메모 꼴 줄'},
            {'id': 'R02', 'text': f'화면의 {TODO} 표시를 지워 줘' + NL + '## 실행 프롬프트' + NL + '원문 안의 제목 꼴 줄' + NL + '## 작업 지시' + NL + '원문 안의 지시 꼴 줄'},
            {'id': 'R03', 'text': '셋째 요청'}], ensure_ascii=False), encoding='utf-8')
        run('init', '--lecture', L8, '--requests', 'materials/b.json')

        def fill(pf, extra=''):
            t = read_text(pf)
            for name, body in (('상황 묘사', '상황 글'), ('원문에서 지킬 것', '지킬 글'), ('실행 프롬프트', '목표: 가' + NL + '범위: 나' + NL + '수용 기준: 다' + NL + '보고: 라' + extra)):
                t = t.replace(f'{TODO} — {FREE_WHO[name]})', body)
            pf.write_bytes(t.encode('utf-8'))
        # 정리본 · 목록: 요청 원문 안의 「## 메모」, 이름의 괄호, 손으로 단 링크
        run('add', '--lecture', L8, '--title', '모터(실험)', '--from', 'R01', '--owner', 'main', '--instruction', '한다.')
        sf8 = lec8 / pack_map(load(lec8))['W01']['summary']
        ix8 = summary_dir(lec8, load(lec8)) / INDEX_NAME
        run('summary', '--lecture', L8); run('summary', '--lecture', L8)
        ok(read_text(sf8).count('## 메모') == 1 and read_text(ix8).count('(./01_모터(실험).md)') == 1 and not any('[정리본]' in e for e in check(lec8, load(lec8))[0]),
           '요청 원문 안의 「## 메모」 줄을 메모로 되풀이해 붙이지 않음 · 이름에 괄호가 있는 정리본도 목록에 한 번만')
        sf8.write_bytes((read_text(sf8) + NL + '## 메모' + NL + '손 메모' + NL).encode('utf-8'))
        ix8.write_bytes((read_text(ix8) + NL + '## 원문 대조' + NL + NL + '- [R01 원문 대조](./01_모터(실험).md) — 손으로 단 링크' + NL).encode('utf-8'))
        before_ix = read_text(ix8)
        run('set', '--lecture', L8, 'W01', 'status=새 상태')
        ok(read_text(sf8).count('손 메모') == 1 and read_text(sf8).count('## 메모') == 2 and read_text(ix8) == before_ix
           and any('손으로 나눠 쓴 목록' in x for x in check(lec8, load(lec8))[1]) and not any('작업별 목록' in e for e in check(lec8, load(lec8))[0]),
           '손으로 덧붙인 메모는 남음 · 어느 덩어리가 도구의 목록인지 알 수 없는 목록(길이가 같은 덩어리 둘)은 고치지 않고 알림')
        rows8 = read_text(ix8).split(NL)
        k8 = next(i for i, x in enumerate(rows8) if x.startswith('- [모터(실험)]'))
        ix8.write_bytes(NL.join(rows8[:k8] + [INDEX_BEGIN, rows8[k8], INDEX_END] + rows8[k8 + 1:]).encode('utf-8'))
        run('summary', '--lecture', L8)
        ok(read_text(ix8).count('— 새 상태') == 1 and '손으로 단 링크' in read_text(ix8) and INDEX_BEGIN in read_text(ix8) and not any('작업별 목록' in e for e in check(lec8, load(lec8))[0]),
           '목록 자리를 두 줄 표시로 알려 주면 그 사이만 다시 쓰고, 밖에 손으로 단 링크는 그대로')
        t3 = read_text(ix)
        ok(t3.index('(./03-b_') < t3.index('(./03-z_') < t3.index('(./03-aa_'), '목록의 차례: 하위 번호 z 다음이 aa (글자 순으로 섞이지 않음)')
        # 지시문: 요청 원문 안의 표시 · 제목 꼴 줄, 직접 쓴 절 안의 소제목, 돌려줄 것에 더한 줄
        run('add', '--lecture', L8, '--title', '표시 지우기', '--from', 'R02', '--owner', 'work', '--agent', 'a', '--model', 'm', '--effort', 'high', '--reader', '읽는 이', '--outputs', 'o.md', '--instruction', '지운다.')
        classify_fixture(L8, 'W02')
        run('handoff', '--lecture', L8, 'W02')
        pf8 = lec8 / pack_map(load(lec8))['W02']['prompt']['path']
        fill(pf8, NL + NL + '## 작업 지시' + NL + '소제목 아래에 쓴 글')
        c, o = run('handoff', '--lecture', L8, 'W02')
        ok(c == 0 and '소제목 아래에 쓴 글' in read_text(pf8) and '상황 글' in read_text(pf8), '직접 쓴 절 안에 「## 작업 지시」 소제목이 있어도 다시 짤 수 있고 글이 남음')
        c, o = run('handoff', '--lecture', L8, 'W02', '--ready')
        ok(c == 0, '요청 원문 안의 「(작성 필요」 · 「## 실행 프롬프트」 꼴 줄은 준비 검사가 보지 않음(원문을 그대로 옮긴 것)')
        keep = pf8.read_bytes()
        pf8.write_bytes(read_text(pf8).replace('## 돌려줄 것' + NL + NL, '## 돌려줄 것' + NL + NL + '- 원본 대조표도 함께 돌려줌' + NL).encode('utf-8'))
        added = pf8.read_bytes()
        c, o = run('handoff', '--lecture', L8, 'W02')
        ok(c == 1 and '사라져 쓰지 않았습니다' in o and pf8.read_bytes() == added, '「돌려줄 것」에 손으로 더한 줄이 사라질 때는 다시 짜지 않고 멈춤')
        pf8.write_bytes(keep)
        run('handoff', '--lecture', L8, 'W02', '--ready')
        run('set', '--lecture', L8, 'W02', 'sources=새 자료')
        ok(any('W02' in e and '준비 표시 뒤 장부' in e for e in check(lec8, load(lec8))[0]), '준비 표시 뒤 출처를 바꾸면 준비를 다시 받게 함(지시문 머리 줄이 달라진다)')
        led8 = load(lec8)
        pack_map(led8)['W02']['prompt']['ledger'] = ready_print(led8, pack_map(led8)['W02'], 1)
        save(lec8, led8)
        ok(not any('W02' in e and '준비 표시 뒤 장부' in e for e in check(lec8, load(lec8))[0]), '처음 꼴의 지문으로 준비 표시된 장부는 처음 꼴로 견줌(이미 준비된 묶음이 한꺼번에 풀리지 않음)')
        run('set', '--lecture', L8, 'W02', 'handed=work', 'state=done', 'result=끝')
        c, o = run('handoff', '--lecture', L8, 'W02')
        ok(c == 1 and pack_map(load(lec8))['W02']['prompt'].get('ready') is True, '끝난 작업의 지시문은 다시 짜지 않음(준비 기록이 지워지지 않음)')
        c, o = run('place', '--lecture', L8, 'R03', 'W02')
        ok(c == 1 and '새 요청을 잇지 않습니다' in o and [r['id'] for r in unplaced(load(lec8))] == ['R03'], '끝난 묶음에는 요청을 더 잇지 않음(하지 않은 요청이 배치된 것으로 세어지지 않게)')
        run('add', '--lecture', L8, '--title', '손으로 쓴 지시문이 먼저', '--inferred', '시험', '--owner', 'work')
        hand8 = lec8 / prompt_path(pack_map(load(lec8))['W03'])
        hand8.parent.mkdir(parents=True, exist_ok=True)
        hand8.write_bytes(('# 내 지시문' + NL + NL + '## 작업 지시' + NL + NL + '나만 쓴 지시' + NL + NL + ''.join(f'## {x}' + NL + NL + '글' + NL + NL for x in FREE_SECTIONS)).encode('utf-8'))
        keep = hand8.read_bytes()
        c, o = run('handoff', '--lecture', L8, 'W03')
        ok(c == 1 and '만든 적 없는 파일' in o and hand8.read_bytes() == keep, '장부가 만든 적 없는 파일은 절 제목이 같은 꼴이어도 다시 짜지 않음')
        hand8.unlink()
        # 잠근 정리본: 사라지면 그 파일의 요청 배치를 믿지 않는다 · frozen 오타
        hs = summary_dir(lec8, load(lec8)) / '20_손정리.md'
        hs.write_bytes(('# 손 정리' + NL + NL + '진행' + NL + NL + '## 작업 지시' + NL + NL + '지시.' + NL + NL + NL + 'R03 · 11:16:31 · 셋째' + NL + '뒤 줄' + NL).encode('utf-8'))
        run('adopt', '--lecture', L8)
        ok(pack_map(load(lec8))['W20'].get('from') == ['R03'] and not any('R03' in x for x in gate_lines(lec8)), '손으로 만든 정리본의 「R03 · 시각 · 제목」 줄로 요청이 이어짐')
        c, o = run('set', '--lecture', L8, 'W20', 'frozen=ture')
        ok(c == 1 and pack_map(load(lec8))['W20'].get('frozen') is True and '뒤 줄' in read_text(hs), 'frozen 값의 오타로 잠금이 풀리지 않음(손으로 만든 정리본을 다시 쓰지 않음)')
        hs.rename(hs.with_name('옮김.txt'))
        g = gate_lines(lec8)
        ok(any('[요청] R03' in x and '배치되지 않았습니다' in x for x in g) and any('잠근 정리본이 없거나' in e for e in check(lec8, load(lec8))[0]),
           '잠근 정리본이 사라지면 그 파일에만 이어져 있던 요청은 배치 안 됨 — 시작 관문이 막음')
        hs.with_name('옮김.txt').rename(hs)
        ok(not any('R03' in x for x in gate_lines(lec8)), '정리본을 되돌리면 다시 배치된 것으로 봄')
        # 손으로 쓴 명세를 여러 단위가 함께 쓸 때
        run('add', '--lecture', L8, '--id', 'W30', '--title', '묶음', '--inferred', '시험', '--owner', 'work', '--exec', '일꾼 / high', '--agent', 'a', '--model', 'm', '--effort', 'high', '--reader', '읽는 이', '--outputs', 'o.md')
        run('add', '--lecture', L8, '--title', '가 단위', '--parent', 'W30', '--inferred', '나눔')
        run('add', '--lecture', L8, '--title', '나 단위', '--parent', 'W30', '--inferred', '나눔')
        run('set', '--lecture', L8, 'W30', 'split_basis=의미 단위')
        labels = '목표: 가' + NL + '범위: 나' + NL + '수용 기준: 다' + NL + '보고: 라' + NL

        def spec(folder, shared, b_body, outputs='o.md'):
            d = lec8 / 'materials' / folder
            d.mkdir(parents=True, exist_ok=True)
            (d / '30_묶음.md').write_bytes(('# W30 묶음' + NL + NL + '- 읽는 이: 읽는 이' + NL + f'- 산출물: {outputs}' + NL + NL + '## 상황 묘사' + NL + NL + shared + NL + NL + '## 실행 프롬프트 — W30-a 가 단위' + NL + NL + labels + NL
                                           + '## 실행 프롬프트 — W30-b 나 단위' + NL + NL + b_body + NL).encode('utf-8'))
        spec('명세', f'{TODO} — 함께 쓰는 상황)', f'{TODO} — 나 단위)')
        run('adopt', '--lecture', L8, '--prompts', 'materials/명세')
        classify_fixture(L8, 'W30-a', 'W30-b')
        c, o = run('handoff', '--lecture', L8, 'W30-a', '--ready')
        ok(c == 1 and '아직 쓰지 않은 절' in o, '여러 단위가 함께 쓰는 절(상황 묘사)이 비어 있으면 하위 단위도 준비되지 않음')
        spec('명세', '함께 쓰는 상황 글', f'{TODO} — 나 단위)')
        run('adopt', '--lecture', L8, '--prompts', 'materials/명세')
        c, o = run('handoff', '--lecture', L8, 'W30-a', '--ready')
        ok(c == 0 and pack_map(load(lec8))['W30-a']['prompt'].get('part'), '다른 단위의 절이 비어 있어도 자기 절과 함께 쓰는 절이 찼으면 준비됨')
        spec('명세', '함께 쓰는 상황 글', labels)
        ok(not any('W30-a' in e and '[지시문]' in e for e in check(lec8, load(lec8))[0]), '같은 명세의 다른 단위 절을 고쳐도 이미 준비된 단위는 그대로')
        run('handoff', '--lecture', L8, 'W30-b', '--ready')
        spec('명세', '함께 쓰는 상황 글(고침)', labels)
        ok(any('W30-a' in e and '준비 표시 뒤 바뀌었습니다' in e for e in check(lec8, load(lec8))[0]), '함께 쓰는 절을 고치면 준비를 다시 받게 함')
        run('handoff', '--lecture', L8, 'W30-a', '--ready')
        run('set', '--lecture', L8, 'W30-a', 'handed=work', 'state=done', 'result=끝')
        spec('명세', '함께 쓰는 상황 글(또 고침)', labels)
        ok(not any('W30-a' in e and '[지시문]' in e for e in check(lec8, load(lec8))[0]), '끝난 단위는 함께 쓰는 명세를 뒤에 고쳐도 막히지 않음')
        spec('명세2', '새 명세의 상황', labels)
        run('adopt', '--lecture', L8, '--prompts', 'materials/명세2')
        ok(any('W30-b' in e and '상위 묶음의 배정 명세가 바뀌었습니다' in e for e in check(lec8, load(lec8))[0]), '상위의 명세를 다른 파일로 바꿔 이으면 하위 단위의 옛 준비를 알림')
        run('handoff', '--lecture', L8, 'W30-b', '--ready')
        ok(pack_map(load(lec8))['W30-b']['prompt'].get('path') == 'materials/명세2/30_묶음.md', '하위 단위는 넘길 때마다 지금 상위의 명세를 봄')
        led8 = load(lec8)
        pack_map(led8)['W30']['prompt'].pop('from_spec', None)
        pack_map(led8)['W30']['outputs'] = '옛 값'
        save(lec8, led8)
        c, o = run('adopt', '--lecture', L8, '--prompts', 'materials/명세2')
        ok('장부의 값과 다릅니다' in o and pack_map(load(lec8))['W30']['outputs'] == '옛 값', '어느 칸을 명세에서 가져왔는지 모르는 옛 장부는 값이 다르면 조용히 넘기지 않고 알림')
        ok(names_unit('자료별 (W05-y ~ W05-ab 공통)', 'W05-z') and names_unit('(W05-y ~ W05-ab)', 'W05-aa') and not names_unit('(W05-y ~ W05-ab)', 'W05-ac') and not names_unit('(W05-y ~ W05-ab)', 'W05-x'),
           '절 제목의 범위가 z 를 넘어가도(y ~ ab) 사이의 단위를 알아봄')
        ok(len(missing_labels([('실행 프롬프트', '목표:' + NL + '- ' + NL + '범위:' + NL + '1. ' + NL + '수용 기준:' + NL + '* ' + NL + '보고:' + NL + '-')])) == 1
           and '목표 · 범위 · 수용 기준 · 보고' in missing_labels([('실행 프롬프트', '목표:' + NL + '- ' + NL + '범위:' + NL + '1. ' + NL + '수용 기준:' + NL + '* ' + NL + '보고:' + NL + '-')])[0],
           '빈 글머리표 · 번호만 있는 줄은 내용으로 세지 않음')
        # 나누기 규칙: 단위의 다른 이름, 나눈 조각이 여전히 큰 때, 분량 없이 나눈 때, 뺀 하위 작업만 남은 때
        run('add', '--lecture', L8, '--id', 'W40', '--title', '큰 장', '--inferred', '시험', '--kind', '발표자료', '--unit', '장', '--size', 'pages=12')
        ok(pack_map(load(lec8))['W40'].get('unit') == 'chapter' and any('[분할] W40' in x and '> 5' in x for x in gate_lines(lec8)), '단위를 다른 이름(장)으로 적어도 규칙이 알아봄')
        run('add', '--lecture', L8, '--title', '큰 절', '--parent', 'W40', '--inferred', '나눔', '--kind', 'slides', '--unit', '절', '--size', 'pages=20')
        run('set', '--lecture', L8, 'W40', 'split_basis=절 단위')
        ok(any('[분할] W40-a' in x and '나눈 뒤에도' in x for x in gate_lines(lec8)), '나눈 조각이 여전히 규칙을 넘으면 더 나누게 함')
        run('set', '--lecture', L8, 'W40-a', 'size.pages=4')
        ok(any('합계 4쪽' in x for x in gate_lines(lec8)), '큰 장을 한 조각만 배정하면 누락 검출')
        for title in ('중간 절', '마지막 절'):
            run('add', '--lecture', L8, '--title', title, '--parent', 'W40', '--unit', 'section', '--size', 'pages=4', '--inferred', '나머지 쪽')
        ok(not any('[분할] W40' in x for x in gate_lines(lec8)), '규칙 안으로 나누면 통과')
        run('add', '--lecture', L8, '--id', 'W41', '--title', '분량 없는 장', '--inferred', '시험', '--kind', 'slides', '--unit', 'chapter')
        run('add', '--lecture', L8, '--title', '같은 단위의 하위', '--parent', 'W41', '--inferred', '나눔', '--unit', 'chapter')
        run('set', '--lecture', L8, 'W41', 'split_basis=나눔')
        ok(any('[분할] W41-a' in x and '단위(unit)' in x for x in gate_lines(lec8)), '분량을 적지 않은 장에 하위 작업 하나를 붙여 규칙을 비켜 가지 못함(하위 단위를 봄)')
        run('set', '--lecture', L8, 'W41-a', 'unit=section')
        run('set', '--lecture', L8, 'W41', 'unit=덩어리')
        ok(any('[분할] W41:' in x and '알아볼 수 없어' in x for x in gate_lines(lec8)), '알아볼 수 없는 단위는 조용히 규칙 밖으로 빼지 않고 알림')
        run('set', '--lecture', L8, 'W41', 'unit=chapter')
        run('add', '--lecture', L8, '--id', 'W42', '--title', '작은 장', '--inferred', '시험', '--kind', 'slides', '--unit', 'chapter', '--size', 'pages=3', '--owner', 'main', '--reader', '읽는 이', '--outputs', 'o.md')
        run('add', '--lecture', L8, '--title', '뺄 하위', '--parent', 'W42', '--inferred', '나눔')
        run('set', '--lecture', L8, 'W42-a', 'state=dropped', 'open_reason=나누지 않기로 함')
        c, o = run('handoff', '--lecture', L8, 'W42', '--ready')
        ok('하위 작업이 있는 묶음' not in o and not any('W42' in x for x in split_problems(load(lec8))), '뺀 하위 작업만 남은 묶음은 나누지 않은 묶음으로 봄(통째로 넘길 수 있음)')
        # 번호: 소문자로 정한 번호, 두 단계 아래 단위
        lec9 = pathlib.Path(td) / '번호'
        (lec9 / 'materials').mkdir(parents=True)
        L9 = str(lec9)
        run('init', '--lecture', L9)
        run('add', '--lecture', L9, '--id', 'w01', '--title', '가', '--inferred', '시험')
        run('add', '--lecture', L9, '--title', '나', '--inferred', '시험')
        ok([p['id'] for p in load(lec9)['packages']] == ['w01', 'W02'], '소문자로 직접 정한 번호(w01) 뒤의 자동 번호는 W02 (대소문자만 다른 번호를 만들지 않음)')
        run('add', '--lecture', L9, '--title', '다', '--parent', 'W02', '--inferred', '나눔')
        run('add', '--lecture', L9, '--title', '라', '--parent', 'W02-a', '--inferred', '나눔')
        p9 = pack_map(load(lec9))
        ok('W02-a-a' in p9 and pathlib.PurePosixPath(p9['W02-a-a']['summary']).name.startswith('02-a-a_'), '두 단계 아래 단위의 정리본 이름도 번호를 따름(02-a-a_)')
        lec10 = pathlib.Path(td) / '두단계올림'
        d10 = lec10 / 'materials' / '작업별_정리'
        d10.mkdir(parents=True)
        for f9 in summary_dir(lec9, load(lec9)).glob('02*.md'):
            (d10 / f9.name).write_bytes(f9.read_bytes())
        run('init', '--lecture', str(lec10)); run('adopt', '--lecture', str(lec10))
        p10 = pack_map(load(lec10))
        ok(p10.get('W02-a-a', {}).get('parent') == 'W02-a' and p10.get('W02-a', {}).get('parent') == 'W02', '두 단계 아래 단위의 정리본을 올리면 번호와 바로 위 묶음을 되살림')
        run('set', '--lecture', L9, 'w01', 'state=done', 'result=끝')
        ok(any('[역할] w01' in e and '맡는 쪽(owner)이 비었습니다' in e for e in check(lec9, load(lec9))[0]), '맡는 쪽을 비워 둔 채 끝낸 작업은 알림(지시문 검사를 그냥 지나가지 않게)')
        run('set', '--lecture', L9, 'w01', 'owner=main')
        ok(not any('[역할] w01' in e for e in check(lec9, load(lec9))[0]), '메인이 했다고 적으면 통과')
        # A repository owner enrolled one historical delivery. Use the real check entry point.
        root = pathlib.Path(td)
        (root / '.git').mkdir()
        private = root / '.claude' / ST.DATA_DIRNAME
        receipts = private / 'historical-receipts'
        receipts.mkdir(parents=True)
        historical = load(lec9)
        unit = pack_map(historical)['w01']
        unit.update(owner='work', frozen=True, prompt={'ready': False})
        artifact = root / 'delivery.bin'
        artifact.write_bytes(b'original')
        msg = {'id': 'msg_ab12', 'type': 'worker_done', 'run_id': 'run1', 'from_handle': 'writer',
               'to_handle': 'run:run1', 'delivered_at': '2020-01-01T01:00:00Z',
               'payload': {'dispatchId': 'dispatch1', 'taskId': 'task1', 'outcome': 'succeeded', 'filesModified': [artifact.name]}}
        dispatch = {'runId': 'run1', 'state': 'succeeded', 'terminal': 'writer', 'dispatchId': 'dispatch1', 'taskId': 'task1'}
        evidence = {'message': msg, 'dispatch': dispatch}
        approval = dict(receipt=msg['id'], delivered_at=msg['delivered_at'], artifact=artifact.name,
                        artifact_sha256=sha('original'), receipt_sha256=json_sha(evidence), package_sha256=json_sha(unit))
        registry = private / 'historical-completions.json'
        receipt = receipts / (msg['id'] + '.json')

        def enroll():
            registry.write_text(json.dumps({lec9.name: {unit['id']: approval}}), encoding='utf-8')

        def historical_passes():
            return not any('[지시문] w01:' in e for e in check(lec9, historical)[0])

        enroll()
        ok(not historical_passes(), '과거 승인만 있고 전달 증빙이 없으면 거절')
        receipt.write_text(json.dumps(evidence), encoding='utf-8')
        ok(historical_passes(), '등록한 과거 작업과 전달 파일이 일치하면 준비 · 인계 없이 완료만 인정')
        unit['result'] += '!'
        ok(not historical_passes(), '과거 증빙으로 바뀐 완료 범위를 인정하지 않음')
        unit['result'] = unit['result'][:-1]
        msg['subject'] = 'modified'
        receipt.write_text(json.dumps(evidence), encoding='utf-8')
        ok(not historical_passes(), '등록한 전달 증빙의 지문이 달라지면 거절')
        dispatch['terminal'] = 'stranger'
        receipt.write_text(json.dumps(evidence), encoding='utf-8')
        approval['receipt_sha256'] = json_sha(evidence)
        enroll()
        ok(not historical_passes(), '서로 다른 발신자와 작업자 기록을 거절')
        dispatch['terminal'] = 'writer'
        receipt.write_text(json.dumps(evidence), encoding='utf-8')
        approval['receipt_sha256'] = json_sha(evidence)
        approval['delivered_at'] = '2020-01-02T01:00:00Z'
        enroll()
        ok(not historical_passes(), '승인 날짜와 전달 날짜가 다르면 거절')
        approval['delivered_at'] = msg['delivered_at']
        dispatch['taskId'] = msg['payload']['taskId'] = None
        receipt.write_text(json.dumps(evidence), encoding='utf-8')
        approval['receipt_sha256'] = json_sha(evidence)
        enroll()
        ok(not historical_passes(), '전달 기록과 실행 기록 양쪽에서 작업 식별자가 비면 거절')
        dispatch['taskId'] = msg['payload']['taskId'] = 'task1'
        msg['delivered_at'] = approval['delivered_at'] = ''
        receipt.write_text(json.dumps(evidence), encoding='utf-8')
        approval['receipt_sha256'] = json_sha(evidence)
        enroll()
        ok(not historical_passes(), '전달 기록과 승인 양쪽에서 날짜가 비면 거절')
        msg['delivered_at'] = approval['delivered_at'] = '2020-01-01T01:00:00Z'
        receipt.write_text(json.dumps(evidence), encoding='utf-8')
        approval['receipt_sha256'] = json_sha(evidence)
        enroll()
        artifact.write_bytes(b'changed')
        ok(not historical_passes(), '같은 이름의 다른 산출물을 거절')
        artifact.unlink()
        ok(not historical_passes(), '산출물이 없으면 거절')
        artifact.write_bytes(b'original')
        unit['prompt']['ready'] = True
        approval['package_sha256'] = json_sha(unit)
        enroll()
        ok(not historical_passes(), '과거 완료에 소급 준비 기록을 추가하면 거절')
        unit['prompt']['ready'] = False
        unit['handed'] = {'to': 'work'}
        ok(not verified_history(root, unit, dict(approval, package_sha256=json_sha(unit))), '과거 완료 증빙을 현행 인계로 인정하지 않음')
        del unit['handed']
        approval['package_sha256'] = json_sha(unit)
        registry.write_text(json.dumps({'another_project': {unit['id']: approval}}), encoding='utf-8')
        ok(not historical_passes(), '같은 번호를 가진 다른 프로젝트에 과거 완료를 적용하지 않음')
        # 함께 고칠 때: 잠금, 저장이 거절될 때 파일을 먼저 쓰지 않음
        g0['LOCK_WAIT'] = 0.3
        try:
            with Lock(lec9):
                c, o = run('add', '--lecture', L9, '--title', '잠긴 동안', '--inferred', '시험')
                n9, e9 = None, None
                try:
                    heard_sync(lec9)
                except ValueError as e:
                    e9 = str(e)
            ok(c == 1 and '고치는 중입니다' in o and e9 and len(load(lec9)['packages']) == 4, '다른 쪽이 장부를 고치는 동안에는 기다리다 멈춤(둘이 함께 저장해 한쪽 배치가 사라지지 않게)')
            lk = ledger_path(lec9).with_name(ledger_path(lec9).name + '.lock')
            ok(not lk.exists(), '명령이 끝나면 잠금 파일이 남지 않음')
            lk.write_bytes(b'0')
            os.utime(lk, (_time.time() - 1000, _time.time() - 1000))
            c, o = run('add', '--lecture', L9, '--title', '죽은 잠금 뒤', '--inferred', '시험')
            ok(c == 0 and not lk.exists(), '죽은 프로세스가 남긴 오래된 잠금은 치우고 진행')
            lk.unlink(missing_ok=True)
        finally:
            g0['LOCK_WAIT'] = 30
        led9 = load(lec9)
        led9['packages'].append({'id': 'W09', 'title': '거절될 묶음', 'state': 'open', 'from': [], 'inferred': '시험'})
        ledger_path(lec9).write_bytes(ledger_path(lec9).read_bytes() + b' ')
        before = sorted(x.name for x in summary_dir(lec9, led9).glob('*.md'))
        try:
            write_summaries(lec9, led9); hit = False
        except ValueError:
            hit = True
        ok(hit and sorted(x.name for x in summary_dir(lec9, led9).glob('*.md')) == before, '그사이 장부가 바뀌었으면 정리본 · 목록을 쓰기 전에 멈춤(거절될 저장 앞에 파일이 남지 않음)')
        # 값의 종류 · 역할 목록 · 큰 장부
        raw([dict(R1, no_work=True)], [])
        g3 = gate_lines(lec6)
        raw([R1], [dict(W, id='W01', state='dropped', open_reason=True)])
        ok(all(len(x) == 1 and '읽지 못했습니다' in x[0] for x in (g3, gate_lines(lec6))), '까닭 칸에 글이 아닌 값(true)을 넣어 빠진 요청을 가리지 못함(시작 관문이 막음)')
        rj = lec9 / 'roles.json'
        rj.write_text(json.dumps([{'id': 'main', 'name': '메인', 'main': True}, 'work']), encoding='utf-8')
        c, o = run('topology', '--lecture', L9, '--roles', str(rj))
        c2, o2 = run('topology', '--lecture', L9)
        ok(c == 1 and c2 == 0, '객체가 아닌 역할이 섞인 목록은 저장하지 않음(다음 조회가 죽지 않음)')
        raw([R1], [dict(W, id=f'W{i:02d}', needs=[f'W{j:02d}' for j in (i + 1, i + 2) if j <= 40]) for i in range(1, 41)])
        t0 = _time.time()
        lp = loops(load(lec6), 'needs')
        ok(lp == [] and _time.time() - t0 < 2, '고리가 없는 큰 의존 그래프도 금방 봄(같은 길을 되풀이해 따라가지 않음)')
        # ---- 교차 검토(R03)에서 고친 방어 ----
        # 목록 위에 손으로 단 링크(아는 정리본을 가리킴) — 긴 덩어리가 도구의 목록
        n3 = pathlib.PurePosixPath(load(lec3)['packages'][0]['summary']).name
        ix.write_bytes(read_text(ix).replace('손으로 쓴 머리말', '손으로 쓴 머리말' + NL + NL + f'- [오늘 먼저 볼 것](./{n3})', 1).encode('utf-8'))
        run('summary', '--lecture', L3)
        t3 = read_text(ix)
        ok(t3.count('- [오늘 먼저 볼 것]') == 1 and t3.count(f'(./{n3})') == 2 and INDEX_BEGIN in t3 and t3.index('오늘 먼저 볼 것') < t3.index(INDEX_BEGIN),
           '목록 위에 손으로 단 링크 한 줄을 도구의 목록으로 잘못 보지 않음(긴 덩어리가 목록 · 표시를 둠)')
        run('summary', '--lecture', L3)
        ok(read_text(ix) == t3, '표시를 둔 목록은 다시 써도 그대로')
        ok(any('수용 기준' in x and '내용이 빈 줄' in x for x in missing_labels([('실행 프롬프트', '목표: 가' + NL + '범위: 나' + NL + '수용 기준:' + NL + '- [ ]' + NL + '보고: 라')])),
           '빈 체크 칸(- [ ])만 있는 줄은 내용으로 세지 않음')
        ok(run('handoff', '--lecture', L8, 'W02', '--ready')[0] == 1 and pack_map(load(lec8))['W02']['prompt'].get('ready') is True, '끝난 작업에 handoff --ready 를 다시 돌려도 준비 기록이 지워지지 않음')
        run('add', '--lecture', L8, '--id', 'W43', '--title', '두 번 나눈 장', '--inferred', '시험', '--kind', 'slides', '--unit', 'chapter', '--size', 'pages=12')
        run('add', '--lecture', L8, '--title', '절', '--parent', 'W43', '--inferred', '나눔', '--kind', 'slides', '--unit', 'section', '--size', 'pages=12')
        run('add', '--lecture', L8, '--title', '절의 절', '--parent', 'W43-a', '--inferred', '나눔', '--kind', 'slides', '--unit', 'section', '--size', 'pages=12')
        run('set', '--lecture', L8, 'W43', 'split_basis=절'); run('set', '--lecture', L8, 'W43-a', 'split_basis=절')
        ok(any('[분할] W43-a-a' in x and '나눈 뒤에도' in x for x in gate_lines(lec8)), '두 단계로 나눠도 맨 끝 조각이 여전히 크면 막음')
        run('set', '--lecture', L8, 'W43-a-a', 'size.pages=4')
        run('add', '--lecture', L8, '--id', 'W44', '--title', '조각의 쪽수를 안 적은 장', '--inferred', '시험', '--kind', 'slides', '--unit', 'chapter', '--size', 'pages=40')
        run('add', '--lecture', L8, '--title', '쪽수 없는 절', '--parent', 'W44', '--inferred', '나눔', '--kind', 'slides', '--unit', 'section')
        run('set', '--lecture', L8, 'W44', 'split_basis=절')
        ok(any('[분할] W44-a' in x and '여전히 큰지 볼 수 없습니다' in x for x in gate_lines(lec8)), '큰 장을 나눈 조각에 쪽수를 적지 않으면 여전히 큰지 볼 수 없어 막음')
        run('set', '--lecture', L8, 'W44-a', 'size.pages=5')
        led8 = load(lec8)
        led8['split_rules'].append({'id': 'video-3', 'kind': 'video', 'unit': 'sequence', 'measure': 'scenes', 'max': 3, 'split_into': ['scene'], 'basis': 'said'})
        save(lec8, led8)
        run('add', '--lecture', L8, '--id', 'W45', '--title', '긴 시퀀스', '--inferred', '시험', '--kind', 'video', '--unit', 'sequence', '--size', 'scenes=6')
        run('add', '--lecture', L8, '--title', '장면', '--parent', 'W45', '--inferred', '나눔', '--kind', 'video', '--unit', 'scene', '--size', 'scenes=1')
        run('set', '--lecture', L8, 'W45', 'split_basis=장면')
        ok(not any('W45' in x for x in gate_lines(lec8)), '사용자가 정한 다른 자료 종류의 규칙이 쓰는 단위(scene)는 아는 단위로 봄')
        # 새 작업 폴더: 메모 · 지시문 · 명세
        lec11 = pathlib.Path(td) / '세번째검토'
        (lec11 / 'materials' / '인터뷰').mkdir(parents=True)
        L11 = str(lec11)
        (lec11 / 'materials' / 'b.json').write_text(json.dumps([{'id': 'RA', 'text': '가 요청'}, {'id': 'RB', 'text': '나 요청' + NL + '## 메모' + NL + '원문 속 메모 꼴 줄'}], ensure_ascii=False), encoding='utf-8')
        run('init', '--lecture', L11, '--requests', 'materials/b.json')
        run('add', '--lecture', L11, '--title', '메모 붙은 일', '--from', 'RA', '--owner', 'main', '--instruction', '한다.')
        sf11 = lec11 / pack_map(load(lec11))['W01']['summary']
        sf11.write_bytes((read_text(sf11) + NL + '## 메모' + NL + '검토 의견' + NL).encode('utf-8'))
        run('place', '--lecture', L11, 'RB', 'W01')
        ok(read_text(sf11).count('검토 의견') == 1 and read_text(sf11).count('## 메모') == 2, '「## 메모」 줄이 든 요청을 새로 이어도 손으로 덧붙인 메모가 지워지지 않음')
        nested = '요청 본문' + NL + 'RB · 원문 안의 번호'
        sample = '# 예' + NL*2 + '진행' + NL*2 + '## 작업 지시' + NL*2 + '작업' + NL*3 + 'RA · ' + nested
        ok(parse_summary(sample, {'RA': {'text': nested}, 'RB': {'text':'기타'}})[3] == ['RA'],
           '요청 원문 안의 다른 요청 번호는 배치로 세지 않음')
        run('set', '--lecture', L11, 'W01', 'instruction=## 메모')
        ok(read_text(sf11).count('검토 의견') == 1, '작업 지시를 메모 제목으로 바꾸어도 기존 메모 보존')
        run('set', '--lecture', L11, 'W01', 'instruction=변경한 지시')
        ok(read_text(sf11).count('RA · 가 요청') == 1 and read_text(sf11).count('검토 의견') == 1, '메모 제목이었던 지시를 바꾸어도 옛 본문이 메모로 되살아나지 않음')
        ok(prompt_sections('## 실행 프롬프트 — DESIGN' + NL + labels, True, 'QA')[1], '사용자가 정한 다른 단위의 실행 절은 배제')
        ok(not section_has_text('☐'), '빈 유니코드 체크 칸만 있는 절을 거절')
        ledger_test = {'requests': [], 'packages': []}
        pack_test = {'id': 'W01', 'title':'시험', 'state':'open', 'instruction':'새 작업'}
        old_body = render_summary(ledger_test, pack_test, '## 메모' + NL + '직접 작성' + NL)
        pack_test['instruction'] = '## 메모'
        ok(own_memo(ledger_test, pack_test, old_body) == '## 메모' + NL + '직접 작성' + NL,
           '아직 반영되지 않은 작업 지시 제목은 손 메모로 처리')
        pack_test['instruction'] = '새 작업'
        ledger_test['requests'] = [{'id':'R1','text':'추가된 요청' + NL + '## 메모' + NL + '원문'}]
        pack_test['from'] = ['R1']
        ok(own_memo(ledger_test, pack_test, old_body) == '## 메모' + NL + '직접 작성' + NL,
           '요청이 추가된 장부로 옛 정리본을 검사해도 손 메모를 확인')
        run('add', '--lecture', L11, '--id', 'MEMO', '--title', '메모 경계', '--from', 'RA', '--instruction', '## 메모')
        memo_file = lec11 / pack_map(load(lec11))['MEMO']['summary']
        memo_file.write_bytes((read_text(memo_file) + NL + '## 메모' + NL + '손 글' + NL).encode())
        run('set', '--lecture', L11, 'MEMO', 'instruction=고친 지시')
        ok(read_text(memo_file).count('RA · 가 요청') == 1 and read_text(memo_file).count('손 글') == 1,
           '예전 작업 지시가 메모 제목이었어도 요청을 메모에 다시 복사하지 않음')
        ok(index_hand('# 목록' + NL*2 + '- [가](./a)' + NL + '- [참고](./a)', {'a'}) is None,
           '같은 정리본의 인접한 손 링크는 그대로 둠')
        ok(prompt_sections('## 실행 프롬프트 — W02' + NL + labels, True, 'W01')[1], '다른 상위 묶음만 지정한 명세로 준비할 수 없음')
        ok(own_scope('## 상황 묘사' + NL + '- [ ]' + NL + '## 실행 프롬프트' + NL + labels, True, 'W01', False)[2],
           '체크 칸만 있는 명세의 상황 묘사를 거절')
        gen = ('--owner', 'work', '--agent', 'a', '--model', 'm', '--effort', 'high', '--reader', '읽는 이', '--outputs', 'o.md', '--instruction', '한다.')
        run('add', '--lecture', L11, '--title', '도구가 만든 지시문', '--from', 'RA', *gen)
        run('handoff', '--lecture', L11, 'W02')
        pf11 = lec11 / pack_map(load(lec11))['W02']['prompt']['path']
        original_prompt = pf11.read_bytes()
        pf11.write_bytes(original_prompt.replace(b'o.md', b'user.md'))
        ok(run('handoff', '--lecture', L11, 'W02')[0] == 1 and b'user.md' in pf11.read_bytes(),
           '손으로 수정한 생성 지시문의 머리글을 재생성 전에 보호')
        pf11.write_bytes(original_prompt)
        fill(pf11)
        pf11.write_bytes(read_text(pf11).replace('## 돌려줄 것' + NL + NL, '## 돌려줄 것' + NL + NL + f'- 빠진 사진은 {TODO})로 표시한 목록을 냄' + NL).encode('utf-8'))
        keep = pf11.read_bytes()
        c, o = run('handoff', '--lecture', L11, 'W02')
        ok(c == 1 and pf11.read_bytes() == keep, '손으로 쓴 줄에 「(작성 필요」 라는 말이 들어 있어도 지키는 대상(도구의 빈 표시 줄만 뺌)')
        fill_keep = read_text(pf11).replace(f'- 빠진 사진은 {TODO})로 표시한 목록을 냄' + NL, '')
        pf11.write_bytes(fill_keep.encode('utf-8'))
        run('add', '--lecture', L11, '--title', '앞 작업을 가리키는 일', '--from', 'RA', '--needs', 'W02', *gen)
        classify_fixture(L11, 'W03')
        run('handoff', '--lecture', L11, 'W03'); fill(lec11 / pack_map(load(lec11))['W03']['prompt']['path'])
        c, o = run('handoff', '--lecture', L11, 'W03', '--ready')
        run('set', '--lecture', L11, 'W02', 'title=이름을 바꾼 앞 작업')
        ok(c == 0 and any('W03' in e and '준비 표시 뒤 장부' in e for e in check(lec11, load(lec11))[0]), '준비 표시 뒤 앞 작업의 이름이 바뀌면(지시문 머리 줄이 옛것) 준비를 다시 받게 함')
        run('handoff', '--lecture', L11, 'W03', '--ready')
        ok(run('set', '--lecture', L11, 'W03', 'outputs=new', 'state=done', 'result=ok')[0] == 1,
           '마치는 명령 안에서 산출물을 바꾸면 승인을 다시 받음')
        run('place', '--lecture', L11, 'RB', 'W03')
        c, o = run('set', '--lecture', L11, 'W03', 'state=done', 'result=끝')
        ok(c == 1 and '넘긴 지시문에 없는 요청' in o and pack_map(load(lec11))['W03']['state'] == 'open', '준비 표시 뒤 요청을 더 이은 묶음은 준비를 다시 받기 전에는 끝낼 수 없음')

        def spec11(name, body, outputs='o.md'):
            d = lec11 / 'materials' / '명세'
            d.mkdir(parents=True, exist_ok=True)
            (d / name).write_bytes(('# 명세' + NL + NL + '- 읽는 이: 읽는 이' + NL + f'- 산출물: {outputs}' + NL + NL + body).encode('utf-8'))
            return d / name
        own = ('--inferred', '시험', '--owner', 'work', '--exec', '일꾼 / high', '--agent', 'a', '--model', 'm', '--effort', 'high', '--reader', '읽는 이')
        run('add', '--lecture', L11, '--id', 'W04', '--title', '단독 명세', *own)
        spec11('04_단독.md', '## 상황 묘사' + NL + NL + '## 실행 프롬프트' + NL + NL + labels)
        run('adopt', '--lecture', L11, '--prompts', 'materials/명세')
        classify_fixture(L11, 'W04')
        c, o = run('handoff', '--lecture', L11, 'W04', '--ready')
        ok(c == 1 and '비어 있습니다' in o, '손으로 쓴 명세의 「## 상황 묘사」 가 제목만 있고 비어 있으면 준비되지 않음')
        sp4 = spec11('04_단독.md', '## 상황 묘사' + NL + NL + '상황 글' + NL + NL + '## 실행 프롬프트' + NL + NL + labels)
        run('adopt', '--lecture', L11, '--prompts', 'materials/명세')
        c, o = run('handoff', '--lecture', L11, 'W04', '--ready')
        sp4.write_bytes(read_text(sp4).replace('- 산출물: o.md', '- 산출물: 다른.pdf').encode('utf-8'))
        ok(c == 0 and any('W04' in e and '준비 표시 뒤 바뀌었습니다' in e for e in check(lec11, load(lec11))[0]), '준비 표시 뒤 명세의 머리 줄(산출물)을 바꾸면 준비를 다시 받게 함')
        sp4.write_bytes(read_text(sp4).replace('- 산출물: 다른.pdf', '- 산출물: o.md').encode('utf-8'))
        run('set', '--lecture', L11, 'W04', 'handed=work', 'state=done', 'result=끝')
        sp4.write_bytes((read_text(sp4) + NL + '끝난 뒤 덧붙인 회고 한 줄' + NL).encode('utf-8'))
        run('adopt', '--lecture', L11, '--prompts', 'materials/명세')
        ok(pack_map(load(lec11))['W04']['prompt'].get('ready') is True and not any('[지시문] W04' in e for e in check(lec11, load(lec11))[0]),
           '끝난 묶음의 명세에 글을 덧붙이고 다시 이어도 지난 준비 기록이 지워지지 않음')
        run('add', '--lecture', L11, '--id', 'W05', '--title', '단위마다 상황이 따로인 묶음', *own, '--outputs', 'o.md')
        run('add', '--lecture', L11, '--title', '가', '--parent', 'W05', '--inferred', '나눔'); run('add', '--lecture', L11, '--title', '나', '--parent', 'W05', '--inferred', '나눔')
        run('set', '--lecture', L11, 'W05', 'split_basis=의미 단위')
        run('handoff', '--lecture', L11, 'W05-b')
        draft = lec11 / pack_map(load(lec11))['W05-b']['prompt']['path']
        spec11('05_묶음.md', '## 상황 묘사 — W05-a' + NL + NL + '가의 상황' + NL + NL + '## 실행 프롬프트 — W05-a' + NL + NL + labels + NL
               + '## 상황 묘사 — W05-b' + NL + NL + f'{TODO} — 나의 상황)' + NL + NL + '## 실행 프롬프트 — W05-b' + NL + NL + labels)
        run('adopt', '--lecture', L11, '--prompts', 'materials/명세')
        classify_fixture(L11, 'W05-a', 'W05-b')
        ca, _ = run('handoff', '--lecture', L11, 'W05-a', '--ready')
        cb, ob = run('handoff', '--lecture', L11, 'W05-b', '--ready')
        ok(ca == 0 and cb == 1, '절 제목에 다른 단위의 번호가 든 상황 묘사는 그 단위의 것 — 자기 것이 비었을 때만 막음')
        ok(pack_map(load(lec11))['W05-b']['prompt'].get('path') == 'materials/명세/05_묶음.md' and draft.exists(),
           '하위 단위의 초안을 먼저 만든 뒤 상위에 명세를 이으면 그 명세를 봄(초안 파일은 그대로 둠)')
        c1, o1 = run('adopt', '--lecture', L8, '--prompts', 'materials/명세2')
        ok('장부의 값과 다릅니다' in o1, '장부의 값이 명세와 다르면(명세에서 온 값이 아님) 이을 때마다 알림')
        lec12 = pathlib.Path(td) / '한폴더'
        d12 = lec12 / 'materials' / '작업별_정리'
        d12.mkdir(parents=True)
        (d12 / '10_설계.md').write_bytes(('# 설계' + NL + NL + '진행' + NL + NL + '## 작업 지시' + NL + NL + '지시.' + NL + NL).encode('utf-8'))
        (d12 / '10_배정.md').write_bytes(('# W10 설계' + NL + NL + '## 실행 프롬프트' + NL + NL + labels).encode('utf-8'))
        run('init', '--lecture', str(lec12))
        run('adopt', '--lecture', str(lec12), '--prompts', 'materials/작업별_정리')
        ok(pack_map(load(lec12))['W10'].get('prompt', {}).get('path') == 'materials/작업별_정리/10_배정.md', '정리본과 명세를 한 폴더에 둬도 정리본을 지시문으로 잇지 않음')
        (d12 / '10_또다른_배정.md').write_bytes(('# W10 설계' + NL + NL + '## 실행 프롬프트' + NL + NL + labels).encode('utf-8'))
        c, o = run('adopt', '--lecture', str(lec12), '--prompts', 'materials/작업별_정리')
        ok('명세 파일이 2개' in o and pack_map(load(lec12))['W10']['prompt']['path'] == 'materials/작업별_정리/10_배정.md', '같은 번호의 명세가 둘이면 어느 것인지 짐작하지 않고 알림')
        lec13 = pathlib.Path(td) / '정리덧붙임'
        (lec13 / 'materials' / '인터뷰').mkdir(parents=True)
        hf13 = lec13 / 'materials' / '인터뷰' / '00_대화요약.md'
        hf13.write_bytes(('# 대화 요약' + NL + ''.join(f'{NL}### 듣기 모드 말씀 {i} · 2026-04-0{i} 10:00 (원문 그대로){NL}{NL}{s}{NL}' for i, s in enumerate(('첫 말씀', '둘째 말씀'), 1))).encode('utf-8'))
        (lec13 / 'materials' / '인터뷰' / '00_추천.json').write_text(json.dumps({'listening': False, 'heard': 2}), encoding='utf-8')
        heard_sync(lec13)
        run('add', '--lecture', str(lec13), '--title', '들은 일', '--from', 'H01,H02', '--owner', 'main')
        hf13.write_bytes((read_text(hf13) + NL + '## 정리' + NL + NL + '- 정해진 것: 3장 4쪽' + NL).encode('utf-8'))
        ok(gate_lines(lec13) == [] and [r['text'] for r in load(lec13)['requests']] == ['첫 말씀', '둘째 말씀'], '마지막 말씀 블록 아래에 정리 글을 덧붙여도 원문이 바뀐 것으로 보지 않음(스킬 3.0 의 2)')
        hf13.write_bytes(read_text(hf13).replace('둘째 말씀', '고쳐 쓴 말씀').encode('utf-8'))
        ok(any('원문이 장부' in x for x in gate_lines(lec13)), '말씀 원문 자체를 고친 것은 여전히 알림')
        closed = next(p for p in load(lec2)['packages'] if p.get('frozen'))
        run('set', '--lecture', str(lec2), closed['id'], 'state=done', 'result=완료')
        closed_file = lec2 / closed['summary']
        closed_file.write_bytes(closed_file.read_bytes() + (NL + 'EXTRA · 새 요청' + NL).encode())
        snapshot = load(lec2)
        snapshot['requests'].append({'id':'EXTRA','text':'새 요청'})
        refresh_frozen(lec2, snapshot)
        ok('EXTRA' not in pack_map(snapshot)[closed['id']]['from'], '끝난 정리본에 뒤늦게 추가한 요청은 작업 배치에서 제외')
        (ledger_path(lec2)).write_text('{', encoding='utf-8')
        ok(any('읽지 못했습니다' in x for x in gate_lines(lec2)), '깨진 장부는 시작 관문이 막음')
        sample = pathlib.Path(td) / 'style-test'
        sample.mkdir()
        folder = str(sample)
        run('init', '--lecture', folder)
        run('add', '--lecture', folder, '--title', '교재', '--style', '기존 교재 2장', '--oversized')
        ok(any('W01:' in s for s in split_problems(load(sample))), '교재에도 정성적 분할 판단 적용')
        run('add', '--lecture', folder, '--title', '실습', '--parent', 'W01', '--style', '실습지 양식')
        run('add', '--lecture', folder, '--title', '이론', '--parent', 'W01')
        for child, style in [('W01-a', '실습지 양식'), ('W01-b', '기존 교재 2장')]:
            code, prompt = run('metaprompt', '--lecture', folder, child)
            ok(code == 0 and 'Read examples' in prompt and f'- 문서 양식: {style}' in prompt,
               f'{child} 메타프롬프트에 해당 문서 양식 반영')
        answer_file = sample / 'answers.json'
        for key, answers, expected in [
            ('교재', {'base_project': {'title': '지난 교재'}}, '지난 교재'),
            ('학습지', {'document_styles': [{'document': '학습지', 'reader': '학생', 'style': '기존 양식 조합', 'reference': '부록 A'}]}, '부록 A')
        ]:
            answer_file.write_text(json.dumps(answers), encoding='utf-8')
            code, _ = run('style', '--lecture', folder, 'W01', '--answers', str(answer_file), '--document', key)
            ok(code == 0 and expected in inherited(load(sample), pack_map(load(sample))['W01-b'], 'style'), f'{key} 인터뷰와 배정 연동')
        ok(pack_map(load(sample))['W01']['reader'] == '학생', '문서별 독자가 해당 묶음에 반영됨')
        run('set', '--lecture', folder, 'W01', 'reader=교사', 'needs=PRE', 'start_when=승인', 'sources=input.pdf')
        run('set', '--lecture', folder, 'W01-b', 'start_when=승인 이후 회의')
        run('style', '--lecture', folder, 'W01-b', '--answers', str(answer_file), '--document', '학습지')
        answer_file.write_text('{"document_styles":[{"document":"B","style":"new"}]}', encoding='utf-8')
        run('style', '--lecture', folder, 'W01-b', '--answers', str(answer_file), '--document', 'B')
        doc = load(sample)
        child = pack_map(doc)['W01-b']
        ok(inherited(doc, child, 'reader') == '교사', '문서 전환 뒤 상위 독자 복원')
        run('set', '--lecture', folder, 'W01-b', 'reader=편집자')
        answer_file.write_text(json.dumps({'document_styles': [{'document':'A','reader':'학생','style':'old'},
                                                              {'document':'B','style':'new'}]}), encoding='utf-8')
        for name in ('A', 'B'):
            run('style', '--lecture', folder, 'W01-b', '--answers', str(answer_file), '--document', name)
        ok(pack_map(load(sample))['W01-b'].get('reader') == '편집자', '문서 전환 뒤 개별 작업 독자 복원')
        answer_file.write_text(json.dumps({'document_styles': [
            {'document': '수업 발표', 'language': {'P1.2.form': 'sentence', 'P1.3.terms': 'easy_first'}},
            {'document': '운영 일지', 'language': {'P1.2.form': 'outline', 'P1.3.terms': 'formal_first'}}
        ]}, ensure_ascii=False), encoding='utf-8')
        for unit, name, expected, other in [('W01-a', '수업 발표', 'easy_first', 'formal_first'),
                                            ('W01-b', '운영 일지', 'formal_first', 'easy_first')]:
            c, output = run('style', '--lecture', folder, unit, '--answers', str(answer_file), '--document', name)
            result, prompt = run('metaprompt', '--lecture', folder, unit)
            ok(c == result == 0 and expected in prompt and other not in prompt,
               f'{name} 지시문에 이 작업이 선택한 용어와 형식만 전달')
        run('set', '--lecture', folder, 'W01', 'reader=학생 발표 청중')
        run('set', '--lecture', folder, 'W01-b', 'reader=')
        answer_file.write_text(json.dumps({'document_styles': [
            {'document': '별도 안내', 'scope': 'document', 'style': '이 문서에서 정하기'}
        ]}, ensure_ascii=False), encoding='utf-8')
        c, _ = run('style', '--lecture', folder, 'W01-b', '--answers', str(answer_file), '--document', '별도 안내')
        isolated = load(sample)
        ok(c == 0 and inherited(isolated, pack_map(isolated)['W01-b'], 'reader') is None,
           '다른 자료의 독자를 새 문서의 기본 독자로 넘기지 않음')
        brief = render_prompt(doc, child)
        ok(all(s in brief for s in ['상위 W01 앞 작업: PRE', '상위 W01 시작 조건: 승인', '상위 W01 출처: input.pdf', '시작 조건: 승인 이후 회의']),
           '하위 지시문에 상위 제약과 자체 시작 조건을 함께 전달')
        child['prompt'] = {'external': True}
        ok(any('독자' in e for e in handoff_problems(sample, doc, child, '- 읽는 이: 학생')), '수기 명세의 독자 불일치 검출')
        report = load(lec8)
        pack_map(report)['W40']['size']['pages'] = 10
        ok(any('합계 12쪽' in e for e in split_problems(report)), '확정 쪽수 초과 검출')
        def fake_orca(command, *args):
            if command == 'worker-show':
                return {'dispatch': {'taskId':'T','id':'D','assigneeHandle':'A','dispatchedAt':'now'},
                        'worker': {'dispatchId':'D','agentTerminalHandle':'A','stage':'input_accepted'}}
            return {'dispatch': {'id':'D','task_id':'T'}, 'preamble':'start' + NL + '=== TASK ===' + NL + 'brief'}
        ok(dispatch_receipt('brief', 'D', fake_orca)['brief_sha256'] == sha('brief'), '수신 본문과 작업 번호 대조')
        ok(run('verify-writing-input', '--lecture', L, 'W01', '--input', '-')[0] == 1,
           '작성 전 검사 명령은 준비되지 않은 작업을 표준 입력 읽기 전에 거절')
        try:
            dispatch_receipt('different brief', 'D', fake_orca)
            ok(False, '다른 작업 지시문 수신 거부')
        except ValueError:
            ok(True, '다른 작업 지시문 수신 거부')
    # 상세 인터뷰 없는 글짓기는 격리 집필로 채택한 글만 끝난 것으로 본다(1.16.0)
    with tempfile.TemporaryDirectory() as td:
        import isolated_writer as IW
        lecw = pathlib.Path(td) / '가상글'
        (lecw / 'materials' / '인터뷰').mkdir(parents=True)
        Lw = str(lecw)
        run('init', '--lecture', Lw)
        run('add', '--lecture', Lw, '--id', 'W01', '--title', '앞서 있던 일', '--inferred', '시험', '--owner', 'main')
        (lecw / 'materials' / '인터뷰' / '00_추천.json').write_text(json.dumps({'listening': False, 'direct_writing': {
            'at': today(), 'before': {'W01': ''}, 'answers': [hashlib.sha256(b'{"old": 1}').hexdigest()]}}), encoding='utf-8')
        ok('W01' in ' '.join(writing_problems(lecw, load(lecw), True)[0]), '듣기를 닫을 때 열려 있던 묶음도 글짓기인지 적게 함')
        run('set', '--lecture', Lw, 'W01', 'text_output=none')
        run('set', '--lecture', Lw, 'W01', 'nontext_reason=시험 일')
        run('add', '--lecture', Lw, '--id', 'W02', '--title', '보고서 문안', '--inferred', '시험', '--owner', 'main')

        def writing(final=False):
            return writing_problems(lecw, load(lecw), final)
        ok(writing()[0] == [] and len(writing()[1]) == 1 and 'W02' in writing()[1][0] and 'W02' in writing(True)[0][0],
           '글짓기인지 적지 않은 묶음을 묻고, 끝 검사에서는 막음')
        for old in ('{"old": 1}', '{\n "old":1}', '{"stage": "references"}', '{}', '{'):
            (lecw / 'materials' / '인터뷰' / '01_답변.json').write_bytes(old.encode('utf-8'))
            ok(len(writing(True)[0]) == 1, f'앞 문서의 답 · 레퍼런스만 보낸 답 · 빈 답으로는 풀리지 않음: {old}')
        ok('W02' in ' '.join(slides_lines(lecw)), '격리 집필을 하나도 하지 않았으면 slides/ 쓰기를 막음')
        (lecw / 'materials' / '인터뷰' / '01_답변.json').write_text('{"new": 1}', encoding='utf-8')
        ok(writing(True) == ([], []) and slides_lines(lecw) == [], '듣기를 닫은 뒤 받은 상세 인터뷰 답이 있으면 묻지 않음')
        run('set', '--lecture', Lw, 'W02', 'text_output=author')
        ok(len(writing()[1]) == 1 and slides_lines(lecw) == [], '상세 인터뷰 답이 있어도 글짓기라고 적은 묶음은 문서에 잇거나 격리 집필을 하게 함')
        (lecw / 'materials' / '인터뷰' / '01_답변.json').unlink()
        ok(writing()[0] == [] and any('격리 집필 계획' in x for x in writing()[1]), '아직 열린 글짓기는 격리 집필을 알림')
        run('set', '--lecture', Lw, 'W02', 'state=done', 'result=메인이 씀')
        ok(any('[글짓기] W02' in x for x in gate_lines(lecw)) and any('메인이 쓰지 않습니다' in x for x in writing()[0]), '메인이 쓰고 끝냈다고 적으면 제작 관문이 막음')
        IW.write(IW.home(lecw) / IW.PLAN, IW.dump({'v': 1, 'document': '가상', 'role': '집필자', 'direction': ['가'], 'style': ['나'], 'units': [
            {'id': '1', 'pack': 'W02', 'title': '문안', 'facts': ['사실'], 'labels': [{'name': '본문', 'min': 1, 'max': 9}]}]}))
        ok(any('채택하지 않은' in x for x in writing()[0]), '계획만 있고 채택하지 않았으면 막음')
        desk = IW.Desk(lecw)
        IW.write(desk.dir / '지시문' / '1.md', IW.render(desk.plan, desk.units['1']))
        desk.put('1', brief_sha256=IW.brief_sha(desk.plan, desk.units['1']))
        desk.take('1', '본문: 사실이다', by='다른 AI')
        desk.accept('1')
        ok(writing() == ([], []) and gate_lines(lecw) == [] and slides_lines(lecw) == [], '격리 집필로 채택하면 통과')
        ok('check --in' in writing(True)[0][0], '끝 검사는 완성본과 대조했는지도 봄')
        desk.mark({})
        ok(writing(True) == ([], []), '대조한 뒤에는 끝 검사 통과')
        run('set', '--lecture', Lw, 'W01', 'text_output=author', 'state=done', 'result=옛일')
        R0 = lecw / 'materials' / '인터뷰' / '00_추천.json'
        ok(len(writing()[0]) == 1, '듣기를 닫을 때 열려 있던 글짓기도 격리 집필로 봄')
        W1 = next(p for p in load(lecw)['packages'] if p['id'] == 'W01')
        R0.write_text(R0.read_text(encoding='utf-8').replace('"W01": ""', f'"W01": "{done_mark(W1)}"'), encoding='utf-8')
        ok(writing() == ([], []), '듣기를 닫기 전에 끝난 글짓기는 다시 묻지 않음')
        run('set', '--lecture', Lw, 'W01', 'result=새로 쓴 글')
        ok(len(writing()[0]) == 1, '다시 열어 새로 쓴 글은 앞에 끝난 일로 보지 않음')
        led_path = ledger_path(lecw)
        kept = led_path.read_bytes()
        led_path.unlink()
        ok('장부가 없습니다' in ' '.join(slides_lines(lecw)), '듣기를 닫았는데 장부가 없으면 slides/ 쓰기를 막음')
        real, globals()['config'] = config, lambda: {'listen_ledger': False}
        plan_path = IW.home(lecw) / IW.PLAN
        record_path = IW.home(lecw) / IW.RECORD
        plan_kept, record_kept = plan_path.read_bytes(), record_path.read_bytes()
        ok(slides_lines(lecw) == [], '장부를 쓰지 않는 설정이면 채택한 글이 있을 때 막지 않음')
        record_path.unlink()
        ok('채택한 글이 하나도' in ' '.join(slides_lines(lecw)), '장부를 쓰지 않는 설정이어도 집필 계획을 채우지 않았으면 막음')
        plan_path.unlink()
        ok(slides_lines(lecw) == [], '장부도 집필 계획도 쓰지 않는 작업폴더는 막지 않음')
        plan_path.write_bytes(plan_kept)
        record_path.write_bytes(record_kept)
        globals()['config'] = real
        led_path.write_bytes(kept)
        good_record = (IW.home(lecw) / IW.RECORD).read_bytes()
        (IW.home(lecw) / IW.RECORD).write_bytes(b'{')
        ok('읽지 못했습니다' in ' '.join(slides_lines(lecw)), '집필 기록을 못 읽으면 slides/ 쓰기를 막고 어느 파일인지 알림')
        (IW.home(lecw) / IW.RECORD).write_bytes(good_record)
        import sayings as SY
        SY.begin(lecw)
        led_now = load(lecw)
        led_now['requests'].append({'id': 'R90', 'text': '우리끼리 아는 사정', 'sha256': sha('우리끼리 아는 사정'), 'sources': []})
        led_path.write_text(json.dumps(led_now, ensure_ascii=False), encoding='utf-8')
        ok(any('[말씀] 나누지 않은 말씀: R90' in x for x in gate_lines(lecw)), '나누지 않은 말씀이 있으면 제작 관문이 막음')
        SY.add(lecw, SY.read_split('# R90 | 프로젝트\n우리끼리 | 우리끼리 | 사정'))
        ok(not any('[말씀]' in e for e in gate_lines(lecw) + check(lecw, load(lecw), True)[0]), '나누면 통과하고, 결과물에 들어갈 말씀이 없으면 완성본을 묻지 않음')
        said_doc = SY.load(lecw)
        said_doc['pieces'].append(dict(said_doc['pieces'][0], n=2, bin='put', text='날짜'))
        SY.save(lecw, said_doc)
        ok(any('새지 않았는지' in e for e in check(lecw, load(lecw), True)[0]) and not any('[말씀]' in e for e in gate_lines(lecw)), '끝 검사는 「우리끼리」 말씀이 샜는지 보게 함')
        R0.write_text('{"listening": false}', encoding='utf-8')
        ok(writing(True) == ([], []), '1.16.0 전에 닫은 작업폴더는 막지 않음')
    print('실패 ' + str(len(fails)) if fails else '자체 시험 통과')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
