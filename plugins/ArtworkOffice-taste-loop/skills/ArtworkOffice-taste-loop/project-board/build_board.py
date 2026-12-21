#!/usr/bin/env python3
"""프로젝트 현황판 — 말씀 하나가 어떻게 이어지고 어디가 아직 안 끝났는지를 한 화면으로 (사용자 지시 2026-12-20, docs/00_현황판.json R191).

화면(board_template.html)에 보이는 것:
  흐름        말씀에서 시작해 답변이 오른쪽으로 이어진다. 갈래는 아래로 내려가고 다시 합쳐질 수 있다.
              답변은 대화에 드린 글 그대로다 — AI 가 줄이거나 다시 쓰지 않는다(사용자 지시 2026-12-21, R205).
              답에 「대표님이 하실 일」 이 있으면 그 항목마다 오른쪽에 「사용자행동」 줄이 생겨 실제로 하신 것을 적는다(R207).
              마지막이 「끝 · 그만둠」 이 아닌 곳에는 전구와 테두리가 켜진다(사람이 표시하지 않아도 저절로).
  말씀 분류    말씀 카드마다 네 칸(결과물에 · 지키기 · 우리끼리 · 따로) 가운데 고른 칸을 보이고, 눌러서 고친다. 이 JSON 옆의 말씀분류/00_말씀분류.json 을 읽는다.
  결과물      만든 파일과 HTML. tabs 에 적은 HTML 은 현황판 안에서 열린다.

사용법 (레포 어디서든):
  python3 build_board.py --add <00_현황판.json> <글파일|->   말씀을 흐름에 잇고 HTML 을 다시 만든다
  python3 build_board.py --answer                  답이 끝난 때의 훅(Stop): 방금 드린 답을 글자 그대로 그 말씀 뒤에 잇는다
  python3 build_board.py --verbatim <00_현황판.json> <대화 기록.jsonl>   손으로 줄여 쓴 옛 답을 대화 기록의 원문으로 바꾼다
  python3 build_board.py --acts <00_현황판.json> A01 [A05 …]   옛 답변에 든 「대표님이 하실 일」 로 사용자행동 줄을 만든다
  python3 build_board.py --threads <00_현황판.json>   새 말씀의 자리를 정할 때 볼 것 — 자리 판단 기준과 열린 실(안 끝난 일) 목록
  python3 build_board.py <00_현황판.json>          검사하고 HTML 을 만든다(같은 데이터면 같은 파일)
  python3 build_board.py --check [<json>…]         HTML 이 데이터와 같은지(없으면 레포의 모든 현황판)
  python3 build_board.py --status [--brief]        현황판 목록 · 안 끝난 곳 · 현황판이 없는 프로젝트(세션 시작 훅)
  python3 build_board.py --init <프로젝트 폴더> --name <이름> [--title <제목>]
                                                   빈 현황판을 만든다(new-lecture.sh 가 부른다)
  python3 build_board.py --hook                    커밋 훅: 데이터만 고치고 HTML 을 다시 안 만든 현황판 · 현황판이 없는 프로젝트를 막는다
  python3 build_board.py --split <00_현황판.json> <탭 id> [--out <경로>]
                                                   현황판 안의 HTML 하나를 따로 쓸 파일로 꺼낸다
  python3 build_board.py --selftest

--add 의 글파일 — 「# 종류」 줄 아래에 글. 종류는 말씀 · 행동 · 갈래 · 되물음 · 결과물 · 답변 · 끝 · 그만
  # 말씀 < A12 ~ 이어감: 무엇을 이어받는지     A12 의 일을 잇는다(여러 일을 함께 이어받으면 < A12 A15 ~ 합침: …)
  (사용자 원문 그대로)
  # 말씀 = 일 이름 ~ 새 일: 왜 새 일인지        새 줄 맨 앞에서 시작한다
  말씀마다 자리를 뜻으로 판단해 「~」 뒤에 적는다(맨 끝에) — 판단이 없으면 받지 않는다. 기준은 --threads 가 열린 실 목록과 함께 보여 준다(사용자 지시 2026-12-21, R210).
  # 되물음 < R72                질문 창으로 여쭌 글 — 적지 않는다. 대화 기록에서 그대로 옮긴다
  # 결과물 < R72 + 폴더/파일.hwpx  그 말씀의 답에 붙일 결과물(O 번호 또는 레포 기준 경로)
  # 끝 < A12 ~ 확인하심: 까닭    줄을 닫는다 — 닫는 판단(확인하심 · 답함 · 넘어가심)과 까닭을 맨 끝에. 글은 적지 않는다
  # 그만 < A12 ~ 그만두심: 까닭  사용자가 그만두라고 하신 일을 닫는다
  줄을 열고 · 잇고 · 합치고 · 닫는 판단은 모두 같은 틀이다 — 낱말은 정해져 있고(PLACE_RULE · CLOSE_RULE), 없으면 받지 않고, 까닭은 카드에 보인다.
  # 갈래 < R72 = 답의 제목줄       한 말씀에 서로 다른 부탁이 둘 이상일 때만, 부탁마다 하나씩
  (그 부탁에 해당하는 말씀 속 글 그대로)
  # 행동 < A05.2 = 다르게        답의 「하실 일」 을 하셨는지: 그대로 · 다르게 · 안 함 (A05 만 쓰면 그 항목의 행동 모두)
  (실제로 하신 것 — 그대로면 비워도 된다)
  더 붙일 수 있는 것: ? 전구 옆에 쓸 말   @ 2026-12-20 14:20
답은 적지 않는다: 답이 끝나면 훅이 대화에 드린 글을 그대로 카드 하나로 잇는다. 갈래를 적었으면 그 제목줄에서 자르기만 한다(글자는 그대로, 제목줄이 답에 없으면 자르지 않는다).
답에 「대표님이 하실 일」 제목과 번호 목록이 있으면 항목마다 사용자행동 줄이 저절로 생긴다(코드 칸 · 「…」라고 해 주세요 마다 행동 하나). 옛 답은 --acts <json> A01 로 만든다.
훅이 없던 곳의 답은 다음 --add 때 대화 기록에서 옮긴다. 대화 기록이 없는 AI 만 「# 답변」 아래에 드린 글 전체를 그대로 넣는다.

데이터 (00_현황판.json):
  {"version": 2, "project": {"name", "title", "started", "updated"}, "out": "<HTML 경로 — 이 JSON 기준>",
   "requests": [{"id": "R01", "date", "at", "where", "text": "<사용자 원문 그대로>", "after": ["A01"], "name": "<실의 이름>"}],
   "steps": [{"id": "A01", "kind": "reply|ask|done|stop"(옛것 prep · tell), "text", "at", "after": ["R01"], "outputs": ["O01"], "wait": "<전구 옆에 쓸 말>"},
             {"id": "A02", "kind": "act", "after": ["A01"], "no": "1.", "text": "<하실 일 항목 글>", "spot": [답의 첫 줄, 끝 줄], "acts": [{"todo" · "code" · "say": "<그 글>", "did": "same|other|skip", "note": "<실제로 하신 것>"}]}],
   "outputs": [{"id": "O01", "title", "path": "<레포 기준 경로 — 폴더면 끝에 />", "url", "note", "planned": true}],
   "tabs": [{"id": "H01", "title", "source": "<현황판 안에서 열 HTML — 레포 기준>", "from": ["R03"]}]}
  · 2026-12-20 앞의 현황판에 있던 tasks(할 일 카드)도 읽는다: 한 카드에 묶인 말씀은 차례대로 잇고 카드는 그 뒤에 보인다. 새로 쓰지는 않는다.
"""
import contextlib
import datetime
import fnmatch
import heapq
import io
import json
import os
import pathlib
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
SAYINGS = ('말씀분류', '00_말씀분류.json')
SAYINGS_TOOL = '.claude/skills/ArtworkOffice-taste-loop/scripts/sayings.py'
BUNDLED = (HERE.parent / 'SKILL.md').is_file()  # 취향 학습 스킬에 함께 실린 사본(설치한 곳) — 레포의 원본은 scripts/project-board
TEMPLATE = HERE / 'board_template.html'
KINDS = {'행동': 'act', '답변': 'reply', '되물음': 'ask', '준비': 'prep', '안내': 'tell', '끝': 'done', '그만': 'stop'}
ID_RE = {'requests': re.compile(r'R\d{2,}'), 'steps': re.compile(r'A\d{2,}'), 'tasks': re.compile(r'T\d{2,}'), 'outputs': re.compile(r'O\d{2,}'), 'tabs': re.compile(r'H\d{2,}')}
# 옛 할 일 카드의 상태 → (흐름의 종류, 전구 옆에 쓸 말, 내 차례인가)
OLD = {'done': ('done', None, False), 'dropped': ('stop', None, False), 'todo': ('tell', '아직 시작 전', False), 'doing': ('tell', '하는 중', False),
       'review': ('tell', '내가 확인할 차례', True), 'blocked': ('tell', '막힘', True), 'pc': ('tell', 'PC에서 할 일', True)}
# 새 말씀의 자리 — 위치나 최근 순서가 아니라 말씀의 뜻으로 정하고 까닭을 남긴다 (사용자 지시 2026-12-21, R210: 「셋팅은 이제 끝이났고 작업을 시작하는 새로운
# 대화의 맥락이라고 이해하고 분리된 섹션으로 맨앞의 말씀으로 시작해야 하는데 … 바로 이어서 붙여버리네?」). 「이어감」 에는 무엇을 이어받는지가 있어야 하고, 그 밖은 모두 새 일이다.
# 줄을 닫는 것도 같은 틀이다 — AI 가 「다 했다」 고 여기는 것만으로는 닫지 않는다(그런 판단 낱말이 없다)
HOW = {'이어감': 'go', '새일': 'new', '합침': 'join', '확인하심': 'ok', '답함': 'answered', '넘어가심': 'moved', '그만두심': 'quit'}
TAKES = {'말씀': ('go', 'new', 'join'), '끝': ('ok', 'answered', 'moved'), '그만': ('quit',)}  # 판단을 받는 머리줄과 쓸 수 있는 판단
JUDGE = re.compile(r'(이어감|새\s?일|합침|확인하심|답함|넘어가심|그만두심)\s*[:：]\s*(\S.*)')
PLACE_RULE = ('새 말씀의 자리는 말씀의 뜻으로 정한다 — 같은 대화를 이어 가는 것과 같은 일을 이어 가는 것은 다르다(「이 대화에서 이어 가시면 됩니다」 · 가장 최근 줄이라는 것은 근거가 아니다).\n'
              '  이어감: 이어받는 것을 까닭에 콕 집어 댈 수 있을 때만 —\n'
              '          그 줄이 기다린 것(되물음 · 질문 창 · 정해 주실 것 · 하실 일)에 대한 말씀,\n'
              '          그 줄의 결과(파일 · 화면 · 글)를 고치 · 다시 · 더 하라거나 그 결과를 두고 묻는 말씀,\n'
              '          아직 답하지 않은 부탁에 조건 · 방식 · 범위를 더하거나 되풀이 · 취소하는 말씀\n'
              '          짧은 답(선택지 글 · 「응」 · 「그거」)은 그것이 답하는 물음 · 부탁이 한 줄로 정해질 때만 잇는다\n'
              '          질문 창에 고르신 답은 「# 되물음」 으로 그 물음을 먼저 잇고 그 바로 아래에 이어감 — 도구가 대화 기록의 물음 · 답과 맞춰 본다\n'
              '          → 「# 말씀 < 그 줄의 마지막 카드 ~ 이어감: 무엇을 이어받는지」\n'
              '          한 결과물이 여러 줄에 걸치면 말씀이 가리키는 할 일(쪽 · 표 · 그림 번호 같은)의 줄, 결과물 전체면 그것을 가장 최근에 낸 줄 — 그 결과물의 답변 카드가 가장 늦은 줄 — 에 잇는다.\n'
              '          사용자가 고친 판을 주시며 고치라는 말씀도 새 판을 만들라는 말이 없으면 이어감이다\n'
              '          닫힌 줄의 결과를 고치는 말씀도 이어감이다 — 끝 카드 앞의 카드에 잇는다(줄이 다시 열린다. 아래 「최근 닫힌 줄」)\n'
              '  새 일:  그 밖 모두 — 다른 목표 · 다른 결과물, 같은 도구에 새 기능 · 새 규칙을 더하는 일, 일에서 얻은 것을 지침 · 스킬로 남기는 일,\n'
              '          앞 일을 마친 뒤의 다른 단계(셋팅을 마치고 작업 시작 · 조사를 마치고 집필 같은), 끝난 결과물을 새 판으로 다시 만드는 일\n'
              '          → 「# 말씀 = 일 이름 ~ 새 일: 왜 새 일인지」. 앞 일은 아래 닫기 기준대로 판단한다\n'
              '          대화를 다 보고도(현황판에 아직 오르지 않은 답 · 질문 창까지) 어느 줄 이야기인지 집어낼 수 없으면 새 일로 두고 까닭에 「어느 줄인지 찾지 못함」 을 적는다\n'
              '  합침:   여러 줄의 결과를 이번에 함께 쓰거나 고치라는 말씀, 여러 줄의 남은 부탁에 함께 조건 · 방식을 더하는 말씀(예로 드는 것 · 나중에 할 일은 합치지 않는다) → 「# 말씀 < A12 A15 ~ 합침: 무엇을 함께 이어받는지」\n'
              '  판단(~)은 머리줄 맨 끝에. 판단이 없거나 꼴이 맞지 않으면 도구가 받지 않는다')
CLOSE_RULE = ('줄을 닫는 것도 뜻으로 정한다 — AI 가 다 했다고 여기는 것만으로는 닫지 않는다.\n'
              '  확인하심: 말씀에 그 일이 됐다 · 끝났다는 뜻이 드러남(「셋팅을 다했으니」 · 「그건 됐고」 같은. 「최종본이야」 처럼 상태만 알리는 말은 아니다)\n'
              '            → 「# 끝 < 그 끝 카드 ~ 확인하심: 어느 말씀에서」\n'
              '  답함:     물음 하나에 답하는 것으로 끝나는 일이었고 답을 드림 → 「~ 답함: …」\n'
              '  넘어가심: 이 줄을 두고 다른 일을 시키심 — 그 줄을 떠난 첫 말씀에서 적는다. 다른 열린 줄로 돌아가 그 결과를 고치는 말씀은 넘어가심이 아니다 → 「~ 넘어가심: …」\n'
              '  그만두심: 그 일을 그만두라 · 폐기하라고 하심(그 부탁에만, 어느 줄의 결과인지 정해질 때만) → 「# 그만 < 그 끝 카드 ~ 그만두심: 어느 말씀에서」\n'
              '  답함 · 넘어가심은 끝 카드가 답변이고 기다리는 것이 없을 때만 — 기다리는 것 칸이 비어도 답 끝에 하실 일 · 「~해 주십시오」 · 「말씀해 주시면」 · 듣는 중이 있으면 기다리는 것이다(「더 필요하면 말씀하세요」 같은 인사는 아니다)\n'
              '  기다리는 것이나 아직 하지 않은 부탁이 남은 줄은 말씀이 닫으라는 뜻일 때(확인하심 · 그만두심)만 닫는다. 닫는 말씀은 그것이 가리킨 결과물의 줄에만 — 어느 줄까지인지 정해지지 않으면 닫지 않는다')
BLOCK = re.compile(r'(?m)^# (말씀|행동|갈래|되물음|결과물|답변|준비|안내|끝|그만)(?=[ \t]|\r?$)(.*)$')


def tool_rel(root):
    """안내 문구에 쓰는 이 도구의 경로(레포 기준) — 레포마다 자리가 다르다(scripts/project-board, src/utils/project_board 등)."""
    try:
        return (HERE / 'build_board.py').relative_to(pathlib.Path(root).resolve()).as_posix()
    except ValueError:
        return str(HERE / 'build_board.py')


def repo_root(start):
    p = pathlib.Path(start).resolve()
    for q in [p] + list(p.parents):
        if (q / '.git').exists():
            return q
    return p


def load_config(root):
    for c in (HERE / 'config.json', pathlib.Path(root) / 'scripts' / 'project-board' / 'config.json'):
        if c.exists():
            config = json.loads(c.read_text(encoding='utf-8-sig'))
            if not isinstance(config, dict):
                raise ValueError('설정 JSON은 객체이어야 함')
            return config
    return {}


def esc(t):
    return str(t).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


# ---------- 데이터 ----------
def load(json_path):
    d = json.loads(pathlib.Path(json_path).read_text(encoding='utf-8-sig'))
    if not isinstance(d, dict) or not isinstance(d.get('project') or {}, dict):
        raise ValueError('현황판 데이터는 객체이어야 함')
    for kind in ID_RE:
        for x in d.get(kind) or []:
            if not isinstance(x, dict) or any(not isinstance(v, list) or any(not isinstance(i, str) for i in v) for v in (x.get('after') or [], x.get('from') or [], x.get('outputs') or [])):
                raise ValueError(f'{kind}: 항목은 객체, after · from · outputs 는 글자 목록이어야 함')
    return d


def save(json_path, d):
    p = pathlib.Path(json_path)
    nl = b'\r\n' if p.is_file() and b'\r\n' in p.read_bytes() else b'\n'
    spare = p.with_name(p.name + '.tmp')
    spare.write_bytes((json.dumps(d, ensure_ascii=False, indent=1) + '\n').encode('utf-8').replace(b'\n', nl))
    os.replace(spare, p)


def relative(p):
    s = str(p or '')
    return bool(s.strip()) and not re.match(r'(?:[A-Za-z]:|[/\\]|~)', s) and '..' not in re.split(r'[/\\]', s)


def validate(d, *, require_out=True):
    """(오류 목록, 알림 목록)"""
    errs, notes, seen = [], [], {}
    if not str((d.get('project') or {}).get('name') or '').strip():
        errs.append('project.name 이 없음')
    if require_out and not d.get('out'):
        errs.append('out(HTML 경로)이 없음')
    for kind, rx in ID_RE.items():
        for x in d.get(kind) or []:
            i = x.get('id') if isinstance(x, dict) else None
            if not isinstance(i, str) or not rx.fullmatch(i):
                errs.append(f'{kind}: id 가 {rx.pattern} 꼴이 아님 — {i!r}')
            elif i in seen:
                errs.append(f'{i}: 같은 id 가 두 번')
            else:
                seen[i] = kind
    flow = {i for i, k in seen.items() if k in ('requests', 'steps', 'tasks')}
    for x in (d.get('requests') or []) + (d.get('steps') or []):
        if x.get('id') in seen:
            for p in x.get('after') or []:
                if p not in flow:
                    errs.append(f'{x["id"]}: 없는 곳({p})에 이음')
    for r in d.get('requests') or []:
        if not str(r.get('text') or '').strip():
            errs.append(f'{r.get("id")}: 말씀 원문이 비었음')
        if r.get('how') not in (None, *TAKES['말씀']) or bool(r.get('how')) != bool(str(r.get('why') or '').strip()):
            errs.append(f'{r.get("id")}: 자리 판단(how · why)이 잘못됨')
    for s in d.get('steps') or []:
        if s.get('how') not in (None, *TAKES.get({'done': '끝', 'stop': '그만'}.get(s.get('kind')), ())) or bool(s.get('how')) != bool(str(s.get('why') or '').strip()):
            errs.append(f'{s.get("id")}: 닫는 판단(how · why)이 잘못됨')
        if s.get('kind') not in KINDS.values():
            errs.append(f'{s.get("id")}: 모르는 종류 {s.get("kind")!r}')
        if not s.get('after'):
            errs.append(f'{s.get("id")}: 어느 말씀 뒤인지(after) 없음')
        if s.get('kind') not in ('done', 'stop') and not str(s.get('text') or '').strip():
            errs.append(f'{s.get("id")}: 글이 비었음')
        if s.get('kind') == 'act' and not (isinstance(s.get('acts'), list) and s['acts'] and all(isinstance(a, dict) and any(a.get(k) for k in ('todo', 'code', 'say')) and a.get('did') in (None, *DID.values()) for a in s['acts'])
                                           and isinstance(s.get('spot'), list) and [type(x) for x in s['spot']] == [int, int] and len(s.get('after') or []) == 1):
            errs.append(f'{s.get("id")}: 행동(acts) · 답에서의 자리(spot)가 잘못됨')
    for t in d.get('tasks') or []:
        if t.get('status') not in OLD:
            errs.append(f'{t.get("id")}: 모르는 상태 {t.get("status")!r}')
        if not str(t.get('title') or '').strip():
            errs.append(f'{t.get("id")}: 제목이 없음')
    for x in (d.get('tasks') or []) + (d.get('tabs') or []):
        for p in x.get('from') or []:
            if seen.get(p) != 'requests':
                errs.append(f'{x.get("id")}: 없는 요청({p})')
    for x in (d.get('tasks') or []) + (d.get('steps') or []) + (d.get('requests') or []):
        for o in x.get('outputs') or []:
            if seen.get(o) != 'outputs':
                errs.append(f'{x.get("id")}: 없는 결과물({o})')
    for o in d.get('outputs') or []:
        if not o.get('path') and not o.get('url'):
            errs.append(f'{o.get("id")}: path 나 url 이 있어야 함')
        if o.get('path') and not relative(o['path']):
            errs.append(f'{o.get("id")}: path 는 레포 기준 상대 경로로 — {o["path"]}')
        if o.get('url') and not re.match(r'https?://', str(o['url'])):
            errs.append(f'{o.get("id")}: url 은 http(s) 주소로')
    for h in d.get('tabs') or []:
        if not str(h.get('title') or '').strip():
            errs.append(f'{h.get("id")}: 탭 이름이 없음')
        if not relative(h.get('source')) or not re.search(r'(?i)\.html?$', str(h.get('source'))):
            errs.append(f'{h.get("id")}: source 는 레포 기준 상대 경로의 HTML 로')
    if not errs:
        try:
            flow_nodes(d)
        except ValueError as e:
            errs.append(str(e))
    return errs, notes


def flow_nodes(d):
    """흐름의 카드 목록 — 앞의 것이 늘 먼저 나온다. 서로 물고 도는 이음이면 ValueError."""
    out = []

    def put(i, k, t, at, after, **more):
        out.append({'id': i, 'k': k, 't': str(t or '').strip(), 'at': str(at or ''), 'after': list(dict.fromkeys(after or [])), **{a: b for a, b in more.items() if b}})
    # 옛 할 일 카드가 함께 묶어 둔 말씀들은 들어온 차례대로 오른쪽으로 잇고, 카드는 그 카드의 마지막 말씀에서 갈라져 나온다
    order = {r['id']: i for i, r in enumerate(d.get('requests') or [])}
    group = {i: i for i in order}

    def top(i):
        while group[i] != i:
            group[i] = i = group[group[i]]
        return i
    for t in d.get('tasks') or []:
        for p in (t.get('from') or [])[1:]:
            group[top(p)] = top(t['from'][0])
    before = {}
    for r in d.get('requests') or []:
        chain = [] if r.get('after') or r.get('name') else before.get(top(r['id']), [])
        put(r['id'], 'say', r['text'], r.get('at') or r.get('date'), r.get('after') or chain, name=r.get('name'), outs=r.get('outputs'), how=r.get('how'), why=r.get('why'))
        before[top(r['id'])] = [r['id']]
    for t in d.get('tasks') or []:
        kind, wait, mine = OLD[t['status']]
        seen = [f'{o.get("at", "")[:16].replace("T", " ")}  {o.get("text", "")}'.strip() for o in t.get('observations') or []]
        src = sorted(t.get('from') or [], key=order.get)
        more = [str(t.get('note') or '').strip(), *seen, '나온 말씀: ' + ' · '.join(src) if len(src) > 1 else '']
        put(t['id'], kind, t['title'], t.get('updated'), src[-1:], more='\n\n'.join(x for x in more if x), outs=t.get('outputs'), wait=wait)
        if wait:
            out[-1]['mine'] = mine
    acts, heard = deeds(d)
    for n in out:
        if n['id'] in heard:
            n['hang'] = True
    for s in d.get('steps') or []:
        put(s['id'], s['kind'], s.get('text'), s.get('at'), s['after'], **{'outs': s.get('outputs'), 'wait': s.get('wait'), 'how': s.get('how'), 'why': s.get('why'), **acts.get(s['id'], {})})
        if 'mine' in s:
            out[-1]['mine'] = bool(s['mine'])
    reached = {p for n in out for p in n['after']}
    for h in d.get('tabs') or []:  # 화면 하나로 끝난 옛 말씀 — 그 화면을 뒤에 잇는다
        alone = [r for r in h.get('from') or [] if r not in reached]
        if alone:
            put(h['id'], 'done', h['title'], '', alone, outs=[h['id']])
    byid = {n['id']: (i, n) for i, n in enumerate(out)}
    wait, kids = {n['id']: len(n['after']) for n in out}, {}
    for n in out:
        for p in n['after']:
            kids.setdefault(p, []).append(n['id'])
    heap = [(n['at'], i, n['id']) for i, n in enumerate(out) if not n['after']]
    heapq.heapify(heap)
    done = []
    while heap:
        n = byid[heapq.heappop(heap)[2]][1]
        done.append(n)
        for k in kids.get(n['id'], []):
            wait[k] -= 1
            if not wait[k]:
                heapq.heappush(heap, (byid[k][1]['at'], byid[k][0], k))
    if len(done) < len(out):
        raise ValueError('이음이 서로 물고 돎 — ' + ' · '.join(sorted(i for i, w in wait.items() if w)))
    return done


def deeds(d):
    """사용자행동 줄마다 화면에 쓸 것 → ({줄: {...}}, {「…」라고 하신 말씀이라 그 줄의 마지막 행동인 말씀})"""
    lanes, kids = {}, {}
    for x in (d.get('requests') or []) + (d.get('steps') or []):
        for p in x.get('after') or []:
            kids.setdefault(p, []).append(x)
    for s in d.get('steps') or []:
        if s.get('kind') == 'act':
            lanes.setdefault(s['after'][0], []).append(s)
    out, heard = {}, set()
    for reply, list_ in lanes.items():
        lit, moved = True, any(x['id'][0] == 'R' for p in [reply, *(s['id'] for s in list_)] for x in kids.get(p, []))
        for s in sorted(list_, key=lambda s: s['spot']):
            said = next((x['id'] for x in kids.get(s['id'], []) if x['id'][0] == 'R' and x['after'] == [s['id']]), None) if s['acts'][-1].get('say') else None
            if said:
                heard.add(said)
            list_acts = [{'n': f'{s["id"]}.{i}', **{k: v for k, v in a.items() if v}} for i, a in enumerate(s['acts'], 1)]
            left = [a for a in (list_acts[:-1] if said else list_acts) if not a.get('did')]
            out[s['id']] = {'acts': list_acts, 'spot': s['spot'], 'no': s.get('no'), 'quiet': not (left and lit), **({'wait': '하셨는지 눌러 주세요'} if moved else {})}
            lit = lit and not left  # 전구는 다음에 하실 일 하나에만 켠다
    return out, heard


def unsaid(d):
    """말씀이 이어졌는데도 하셨는지 안 적힌 행동들"""
    acts, heard = deeds(d)
    kept = {r['after'][0] for r in d.get('requests') or [] if r['id'] in heard}
    return [a['n'] for i, x in acts.items() if x.get('wait') for a in (x['acts'][:-1] if i in kept else x['acts']) if not a.get('did')]


def open_ends(nodes):
    """아직 안 끝난 곳 — 뒤에 이어진 것이 없고 「끝 · 그만둠」 도 아닌 카드. 적힌 사용자행동은 끝난 것이다."""
    reached = {p for n in nodes for p in n['after']}
    return [n for n in nodes if n['id'] not in reached and n['k'] not in ('done', 'stop') and not n.get('quiet')]


def results(d, nodes):
    """결과물 목록 — 같은 경로의 탭은 한 항목으로 합치고, 어느 카드에서 나왔는지 붙인다."""
    tabs = {canon_rel(h['source']): h for h in d.get('tabs') or []}
    made = {}

    def source(h):
        return made.get(h['id']) or next(reversed(h.get('from') or []), None)
    for n in nodes:
        for o in n.get('outs') or []:
            made.setdefault(o, n['id'])
    out = []
    for o in d.get('outputs') or []:
        h = tabs.pop(canon_rel(o.get('path')), None)
        out.append({'id': o['id'], 't': o.get('title') or posixpath.basename(str(o.get('path') or o.get('url')).rstrip('/')), 'path': o.get('path'), 'url': o.get('url'), 'note': o.get('note'), 'planned': o.get('planned'), 'doc': h and h['id'], 'from': made.get(o['id']) or h and source(h)})
    out += [{'id': h['id'], 't': h['title'], 'path': h['source'], 'doc': h['id'], 'note': h.get('note'), 'from': source(h)} for h in tabs.values()]
    return [{k: v for k, v in o.items() if v} for o in out]


# ---------- 화면 안에서 여는 HTML ----------
_BASE_TAG = re.compile(r'<base\b[^>]*>', re.I)
_BASE_HREF = re.compile(r"""(\shref\s*=\s*)(["']?)([^"'\s>]*)\2""", re.I)
_SCHEME = re.compile(r'^(?:[a-z][a-z0-9+.-]*:|//|/)', re.I)
_TAB_JS = ('<script>/* 현황판 탭: 문서 안 # 이동은 이 문서 안에서, 상대 링크는 원본 자리 기준으로 새 창에서 연다 */'
           'document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href]");if(!a)return;'
           'var h=a.getAttribute("href");if(!h||a.target&&a.target!=="_self")return;'
           'if(h.charAt(0)==="#"){e.preventDefault();var id=decodeURIComponent(h.slice(1)),t=id?(document.getElementById(id)||document.getElementsByName(id)[0]):null;'
           'if(t)t.scrollIntoView();else if(!id)window.scrollTo(0,0);return;}'
           'if(/^(javascript|mailto|tel|data|blob):/i.test(h))return;e.preventDefault();window.open(new URL(h,document.baseURI).href,"_blank");},true);</script>')


def with_base(html, rel_dir):
    """원본 HTML 을 다른 자리(현황판 · 분리본)에서 열어도 그림 · 링크 · CSS url() · 스크립트가 실행 중에 만드는 경로까지
    원본 자리 기준으로 풀리게 <base href="원본 폴더/"> 를 넣는다. <base> 때문에 「#이름」 링크가 다른 문서로 가지 않게
    누르기 처리 스크립트를 함께 넣는다. 원본에 이미 <base> 가 있으면 그 주소를 원본 폴더 기준으로 고친다."""
    if not rel_dir or rel_dir == '.':
        return html
    pre = urllib.parse.quote(rel_dir.rstrip('/') + '/', safe='/._-~')
    m = _BASE_TAG.search(html)
    if m and _BASE_HREF.search(m.group(0)):
        def fix(b):
            url = b.group(3)
            return b.group(0) if _SCHEME.match(url) else f'{b.group(1)}"{pre}{url}"'
        tag = _BASE_HREF.sub(fix, m.group(0), count=1)
        html = html[:m.start()] + tag + html[m.end():]
    else:
        tag = f'<base href="{pre}">'
        mc = re.search(r'<meta\b[^>]*charset[^>]*>', html[:2048], re.I)
        mh = re.search(r'<head\b[^>]*>', html, re.I)
        at = mc.end() if mc else mh.end() if mh else None
        html = html[:at] + tag + html[at:] if at is not None else tag + html
    mh = re.search(r'</head\s*>', html, re.I)
    return html[:mh.start()] + _TAB_JS + html[mh.start():] if mh else html + _TAB_JS


def tab_doc(root, out_dir, h):
    """탭 원본 → 현황판 안에 넣을 문서 글(원본 폴더를 <base> 로 — 경로는 원본 자리 기준으로 풀린다)."""
    src = tab_source(root, h)
    return with_base(src.read_text(encoding='utf-8-sig'), os.path.relpath(src.parent, out_dir).replace(os.sep, '/'))


def tab_source(root, tab):
    src = root / str(tab['source']).replace('\\', '/')
    if root.resolve() not in src.resolve().parents:
        raise ValueError(f"{tab['id']}: 탭 원본은 레포 안에 있어야 함")
    return src


def sayings_book(json_path):
    """현황판 데이터 옆 말씀 분류 기록의 자리. 말씀 분류를 쓰지 않는 프로젝트면 None."""
    book = pathlib.Path(json_path).resolve().parent.joinpath(*SAYINGS)
    return book if book.is_file() else None


def sorted_sayings(json_path):
    """말씀마다 나눈 조각 {요청 번호: [조각]} — 카드의 네 칸에 쓴다. 쓰지 않는 프로젝트면 None."""
    book = sayings_book(json_path)
    if book is None:
        return None
    out = {}
    try:
        for p in json.loads(book.read_bytes().decode('utf-8-sig')).get('pieces') or []:
            out.setdefault(p['from'], []).append({k: p[k] for k in ('n', 'text', 'bin', 'by', 'why', 'ask', 'guess', 'job', 'job_by') if p.get(k)})
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError(f'말씀 분류 기록을 읽지 못함 — {book.name} ({type(e).__name__}: {e})') from None
    return out


def render(json_path, d, root=None, cfg=None):
    json_path = pathlib.Path(json_path).resolve()
    root = pathlib.Path(root or repo_root(json_path.parent)).resolve()
    out = (json_path.parent / d['out']).resolve()
    nodes = flow_nodes(d)
    p = d['project']
    data = {'name': p['name'], 'title': p.get('title') or p['name'], 'out': os.path.relpath(out, root).replace(os.sep, '/'),
            'up': os.path.relpath(root, out.parent).replace(os.sep, '/') + '/', 'nodes': nodes, 'outputs': results(d, nodes)}
    packed = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    docs = [(h['id'], tab_doc(root, out.parent, h)) for h in d.get('tabs') or []]
    said = sorted_sayings(json_path)
    if said is not None:
        data['said'] = {n['id']: said[n['id']] for n in nodes if n['id'] in said}
    fill = {'__TITLE__': esc(data['title']), '__DATA__': packed(data),
            '__TABDOCS__': '\n'.join(f'<script type="application/json" id="tabdoc-{i}">{packed(text)}</script>' for i, text in docs)}
    return out, re.sub(r'__(?:TITLE|TABDOCS|DATA)__', lambda m: fill[m.group(0)], TEMPLATE.read_text(encoding='utf-8'))


def build(json_path, quiet=False):
    try:
        d = load(json_path)
    except (OSError, ValueError) as e:
        print(f'오류: {e}')
        return 1
    errs, notes = validate(d)
    root = repo_root(pathlib.Path(json_path).resolve().parent)
    if not errs:
        missing = missing_sources(root, d)
        away = unreceived_paths(root, missing)
        for h in d.get('tabs') or []:
            s = canon_rel(h.get('source'))
            if s in away:
                errs.append(f"{h.get('id')}: 탭 원본이 이 작업공간에 받지 않은 작업 기록 — {h['source']}. 먼저 python3 scripts/workspace/workspace.py link {shell_arg(record_folder(s))}")
            elif s in missing:
                errs.append(f"{h.get('id')}: 탭 원본이 없음 — {h['source']}")
        try:
            sorted_sayings(json_path)
        except ValueError as e:
            errs.append(str(e))
        for o in d.get('outputs') or []:
            if o.get('path') and not o.get('planned') and not (root / o['path']).exists() and not unreceived_paths(root, [canon_rel(o['path'])]):
                notes.append(f"{o['id']}: 파일이 없음 — {o['path']} (아직 안 만들었으면 planned: true, 옮겼으면 경로를 고친다)")
    if errs:
        for e in errs:
            print('오류: ' + e)
        return 1
    out, html = render(json_path, d, root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(html.encode('utf-8'))
    if not quiet:
        for n in notes[:3] + ([f'… 그런 것이 {len(notes) - 3}개 더 있음'] if len(notes) > 3 else []):
            print('알림: ' + n)
        nodes = flow_nodes(d)
        left = open_ends(nodes)
        print(f'현황판: {out} — 말씀 {sum(n["k"] == "say" for n in nodes)} · 안 끝난 곳 {len(left)}' + (f' ({" · ".join(n["id"] for n in left[:12])}{" …" if len(left) > 12 else ""})' if left else ''))
    return 0


# ---------- 흐름에 잇기 ----------
def read_blocks(text):
    """--add 의 글파일 → [{kind, text, after, name, wait, at, outs}]"""
    text = text.replace('\r\n', '\n').lstrip('\ufeff')
    heads = list(BLOCK.finditer(text))
    if not heads or text[:heads[0].start()].strip():
        raise ValueError('「# 말씀」 같은 줄로 시작해야 함(종류: 말씀 · 행동 · 갈래 · 되물음 · 결과물 · 답변 · 끝 · 그만)')
    out = []
    for i, m in enumerate(heads):
        body = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)].strip('\n')
        b = {'kind': m.group(1), 'text': body.rstrip()}
        rest = (' ' + m.group(2).strip()) if m.group(2).strip() else ''
        if m.group(1) in TAKES and ' ~ ' in rest + ' ':  # 판단은 머리줄 맨 끝 — 까닭 글 속의 < = ? 를 표시로 읽지 않는다
            rest, b['judge'] = (rest + ' ').split(' ~ ', 1)
            b['judge'] = b['judge'].strip()
        marks = re.split(r' ([<=?@+]) +', rest)
        if marks[0].strip():
            raise ValueError(f'「{m.group(0)}」: 모르는 말 {marks[0].strip()!r} — < 이을 곳, = 실 이름, + 결과물, ? 전구 옆에 쓸 말, @ 시각, ~ 자리 판단(맨 끝)')
        for mark, value in zip(marks[1::2], marks[2::2]):
            value = value.strip()
            if mark == '<':
                b['after'] = value.split()
            elif mark == '+':
                b.setdefault('outs', []).append(value)
            else:
                b[{'=': 'name', '?': 'wait', '@': 'at'}[mark]] = value
        out.append(b)
    return out


def next_id(d, kind, letter):
    return f'{letter}{max([int(x["id"][1:]) for x in d.get(kind) or []] or [0]) + 1:02d}'


def outputs_of(json_path, d, names):
    """결과물 이름(O 번호나 레포 기준 경로) → O 번호. 처음 나온 파일은 등록한다."""
    outs = []
    for o in names:
        o = canon_rel(o) + ('/' if o.endswith('/') else '')
        known = next((x['id'] for x in d.get('outputs') or [] if o in (x['id'], x.get('path'))), None)
        if not known:
            if ID_RE['outputs'].fullmatch(o) or not (repo_root(pathlib.Path(json_path).resolve().parent) / o).exists():
                raise ValueError(f'결과물이 없음 — {o}')
            known = next_id(d, 'outputs', 'O')
            d.setdefault('outputs', []).append({'id': known, 'title': posixpath.basename(o.rstrip('/')), 'path': o})
        outs.append(known)
    return outs


# ---------- 사용자행동: 답에 적은 「하실 일」 과 실제로 하신 것 (사용자 지시 2026-12-21, R207) ----------
DID = {'그대로': 'same', '그대로함': 'same', '다르게': 'other', '다르게함': 'other', '안함': 'skip'}
TODO_HEAD = re.compile(r'(?:(?:대표님|사용자|사람)\S*\s+)?(?:직접\s+)?(?:하실|해\s?주실|하셔야\s?할)\s?일(?:\s*[(（].*)?')
TODO_ITEM = re.compile(r'\s?(\d+[.)]|[-*+])\s+(.*)')
TODO_SAY = re.compile(r'「([^」\n]+)」\s*(?:이?라고|고)\s*(?:해|하|말씀|답|적|보내|입력|써|쳐)')
bare = lambda t: re.sub(r'^[\s#>*_-]+|[\s*_:：]+$', '', t)
flat = lambda t: re.sub(r'\s+', ' ', re.sub(r'\[Image #\d+\]', ' ', t)).strip()


def todos(text):
    """답에 적은 「대표님이 하실 일」 아래 목록 → [{no, text, spot: [첫 줄, 끝 줄], acts}]. 행동은 코드 칸마다 하나, 「…」라고 해 주세요 는 말씀 하나."""
    lines, out, i, fence = text.split('\n'), [], 0, None
    mark = lambda l: (re.match(r'\s*(`{3,})', l) or [None, None])[1]
    while i < len(lines):
        l, i = lines[i], i + 1
        if fence or mark(l):
            fence = None if fence and l.strip().startswith(fence) else fence or mark(l)
            continue
        if not TODO_HEAD.fullmatch(bare(l)):
            continue
        item = None
        while i < len(lines):
            l = lines[i]
            if mark(l) and item:
                end = next((j for j in range(i + 1, len(lines)) if lines[j].strip().startswith(mark(l))), len(lines) - 1)
                pad = len(l) - len(l.lstrip())
                item['code'].append('\n'.join(x[pad:] if not x[:pad].strip() else x for x in lines[i + 1:end]))
                i = item['end'] = end + 1
                continue
            m = TODO_ITEM.fullmatch(l)
            if m:
                item = {'no': m[1], 'text': m[2], 'at': i, 'end': i + 1, 'code': []}
                out.append(item)
            elif l.strip() and item and re.match(r'\s{2,}', l):
                item['text'] += '\n' + l.strip()
                item['end'] = i + 1
            elif l.strip():
                break
            i += 1
    for x in out:
        say, code = TODO_SAY.search(x['text']), x.pop('code')
        acts = [{'code': c} for c in code] if len(code) + bool(say) > 1 and code else [{'todo': x['text'], **({'code': code[0]} if code else {})}]
        x['acts'] = acts + ([{'say': say[1]}] if say else [])
        x['spot'] = [x.pop('at'), x.pop('end')]
    return out


def plant(d, x, now):
    """답(x)에 든 하실 일마다 사용자행동 줄을 하나씩 만든다 — 이미 있는 줄은 그대로 둔다 → 새 줄들"""
    have, new = {s['spot'][0] for s in d['steps'] if s['kind'] == 'act' and s['after'] == [x['id']]}, []
    for t in todos(x['text']):
        if t['spot'][0] not in have:
            s = {'id': next_id(d, 'steps', 'A'), 'kind': 'act', 'text': t['text'], 'at': x.get('at') or now, 'after': [x['id']], 'no': t['no'], 'spot': t['spot'], 'acts': t['acts']}
            d['steps'].append(s)
            new.append(s['id'])
    for r in d.get('requests') or []:
        seat_say(d, r)
    return new


def seat_say(d, r):
    """「…」라고 해 달라는 대로 하신 말씀은 그 행동 줄의 마지막에 잇는다."""
    for s in d.get('steps') or []:
        say = s.get('kind') == 'act' and s['acts'][-1].get('say')
        if say and s['after'][0] in (r.get('after') or []) and flat(r['text']).startswith(flat(say)) and not any(s['id'] in (q.get('after') or []) for q in d['requests']):
            r['after'] = [s['id'] if p == s['after'][0] else p for p in r['after']]


def cmd_acts(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    try:
        d, now, new = load(argv[0]), datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), []
        for i in argv[1:]:
            x = next((s for s in d.get('steps') or [] if s['id'] == i and s['kind'] == 'reply'), None)
            if not x:
                raise ValueError(f'답변 카드가 아님 — {i}')
            new += plant(d, x, now)
        put_down(argv[0], d, [], now)
    except (OSError, ValueError) as e:
        print(f'오류: {e}')
        return 1
    print('사용자행동: ' + (' · '.join(new) or '새로 만들 것이 없음'))
    return build(argv[0])


def add(json_path, text, talk=None):
    """말씀을 흐름에 잇고 → 새로 붙은 id 목록. 잘못이 있으면 아무것도 쓰지 않는다. talk: 대화 기록(없는 AI 면 None)"""
    d, new = load(json_path), []
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    for b in read_blocks(text):
        kind, body = b['kind'], b['text'].strip()
        after = b.get('after') or ([] if not new or (kind == '말씀' and b.get('name')) else [new[-1]])
        at = b.get('at') or now
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?', at):
            raise ValueError(f'시각은 「2026-12-20 14:20」 꼴로 — {at}')
        outs = outputs_of(json_path, d, b.get('outs') or [])
        if kind in ('준비', '안내'):
            raise ValueError(f'「# {kind}」 는 쓰지 않음 — 답은 AI 가 다시 쓰지 않는다. 답이 끝나면 대화에 드린 글이 그대로 이어진다')
        if kind in ('끝', '그만') and body:
            raise ValueError(f'「# {kind}」 에는 글을 적지 않음 — 드린 글은 답변 카드에 그대로 있다')
        if kind in ('되물음', '답변') and body and talk:
            raise ValueError(f'「# {kind}」 에는 글을 적지 않음 — 대화 기록에서 그대로 옮긴다' + ('' if kind == '되물음' else '. 답변은 이을 것도 없이 답이 끝나면 저절로 이어진다'))
        if kind == '행동':
            m = re.fullmatch(r'(A\d+)(?:\.(\d+))?', ' '.join(b.get('after') or []))
            s = m and next((s for s in d.get('steps') or [] if s['id'] == m[1] and s['kind'] == 'act'), None)
            did = DID.get((b.get('name') or '').replace(' ', ''))
            if not s or not did or m[2] and not 0 < int(m[2]) <= len(s['acts']):
                raise ValueError(f'「# 행동 < A05.2 = 그대로|다르게|안 함」 꼴로 — {" ".join(b.get("after") or []) or "이을 곳(<)이 없음"} = {b.get("name") or "(빔)"}')
            for a in [s['acts'][int(m[2]) - 1]] if m[2] else [a for a in s['acts'] if not a.get('did')] or s['acts']:
                a['did'] = did
                a.pop('note', None)
                a.update({'note': veil(body)} if body else {})
            continue
        if kind in ('갈래', '결과물'):
            said = next((r for r in d.get('requests') or [] if [r['id']] == after), None)
            if kind == '결과물' and not (said or any([x['id']] == after for x in d.get('steps') or [])) or kind == '갈래' and not said:
                raise ValueError(f'「# {kind}」 는 있는 말씀 하나에 — {" ".join(after) or "이을 곳(<)이 없음"}')
            if kind == '결과물':
                x = said or next(x for x in d['steps'] if [x['id']] == after)
                x['outputs'] = list(dict.fromkeys((x.get('outputs') or []) + outs))
            else:
                parts = said.setdefault('parts', [])
                if not b.get('name') or not body or flat(body) not in flat(said['text']):
                    raise ValueError(f'「# 갈래 < {said["id"]} = 답의 제목줄」 아래에는 그 말씀 속 글을 그대로 — 갈래는 답의 모양이 아니라 말씀에 든 부탁대로 나눈다')
                if any(p['said'] == flat(body) or p['head'] == b['name'] for p in parts):
                    raise ValueError(f'{said["id"]}: 같은 부탁이나 같은 제목줄이 두 번 — {b["name"]}')
                parts.append({'head': b['name'], 'said': flat(body)})
            continue
        if kind == '말씀':
            if not body:
                raise ValueError('말씀 원문이 비었음')
            same = next((n['id'] for n in open_ends(flow_nodes(d)) if n['k'] == 'say' and n['t'] == body), None)
            if same:
                raise ValueError(f'같은 말씀이 이미 {same} 로 있음')
            how, why = judge(d, b, after)
            q = next((q for _, q, a in talk.picks() if flat(a) == flat(body)), None) if talk else None
            if q is not None and not (how == 'go' and len(after) == 1 and any(s['id'] == after[0] and s['kind'] == 'ask' and flat(q)[:30] in flat(s['text']) for s in d.get('steps') or [])):
                raise ValueError(f'이 말씀은 질문 창 「{q[:40]}」 에 고르신 답 — 먼저 「# 되물음」 한 줄로 그 물음을 잇고(대화 기록에서 옮겨진다), 바로 아래에 「# 말씀 ~ 이어감: 질문 창의 답」 으로 잇는다')
            x = {'id': next_id(d, 'requests', 'R'), 'date': at[:10], 'at': at, 'text': b['text'], **({'after': after} if after else {}), **({'name': b['name']} if b.get('name') else {}), 'how': how, 'why': why}
            d.setdefault('requests', []).append(x)
            seat_say(d, x)
        else:
            if kind == '되물음' and talk:
                body = talk.asked()
                if not body:
                    raise ValueError('질문 창으로 여쭌 글이 대화 기록에 없음 — 답 안에서 여쭌 것은 답변 카드에 그대로 있으므로 따로 잇지 않는다')
            x = {'id': next_id(d, 'steps', 'A'), 'kind': KINDS[kind], 'text': veil(body), 'at': at, 'after': after}
            if kind in TAKES:
                x['how'], x['why'] = judge(d, b, after)
            d.setdefault('steps', []).append(x)
        x.update({**({'outputs': outs} if outs else {}), **({'wait': b['wait']} if b.get('wait') else {})})
        new.append(x['id'])
    for r in d.get('requests') or []:
        if len(r.get('parts') or []) == 1:
            raise ValueError(f'{r["id"]}: 갈래가 하나뿐 — 부탁이 하나면 나누지 않는다')
    put_down(json_path, d, new, now)
    return new


def judge(d, b, after):
    """줄을 열고 · 잇고 · 닫는 판단 → (how, why). 판단이 없거나 꼴이 판단과 맞지 않으면 ValueError(사용자 지시 2026-12-21, R210)."""
    kind, m = b['kind'], JUDGE.fullmatch(str(b.get('judge') or '').strip())
    name = b.get('name')
    nodes = {n['id']: n for n in flow_nodes(d)}
    if kind != '말씀':
        words = ' · '.join(f'「~ {w}: …」' for w, v in HOW.items() if v in TAKES[kind])
        if not m or HOW[m[1].replace(' ', '')] not in TAKES[kind]:
            raise ValueError(f'「# {kind}」 에 닫는 판단이 없음 — 머리줄 끝에 {words} 을 적는다\n' + CLOSE_RULE + '\n' + threads_text(d, rules=False))
        how = HOW[m[1].replace(' ', '')]
        for a in after:
            n = nodes.get(a)
            if not n or n['k'] in ('done', 'stop') or any(a in (x.get('after') or []) for x in nodes.values()):
                raise ValueError(f'{a} 는 열린 줄의 끝이 아님 — 닫을 수 있는 것은 열린 줄의 마지막 카드다')
            if how in ('answered', 'moved') and (n['k'] != 'reply' or n.get('wait')):
                raise ValueError(f'{a} 는 사용자를 기다리는 곳({KIND_NAME.get(n["k"], n["k"])}{" · " + n["wait"] if n.get("wait") else ""}) — 「답함」 · 「넘어가심」 으로 닫지 않는다. 말씀에 닫으라는 뜻이 있을 때만 「확인하심」 · 「그만두심」')
        return how, m[2].strip()
    if not m or HOW[m[1].replace(' ', '')] not in TAKES[kind]:
        raise ValueError('「# 말씀」 에 자리 판단이 없음 — 머리줄 끝에 「~ 이어감: …」 · 「~ 새 일: …」 · 「~ 합침: …」 을 적는다\n' + threads_text(d))
    how, why = HOW[m[1].replace(' ', '')], m[2].strip()
    if how == 'new' and (after or not name):
        raise ValueError('「새 일」 은 앞 카드에 잇지 않고 새 줄 맨 앞에서 시작한다 — 「# 말씀 = 일 이름 ~ 새 일: …」')
    if how == 'go' and (len(after) != 1 or name) or how == 'join' and (len(after) < 2 or name):
        raise ValueError('「이어감」 은 이어받는 카드 하나(< A12), 「합침」 은 둘 이상(< A12 A15) — 실 이름(=)은 새 일에만')
    for a in after:
        if a in nodes and nodes[a]['k'] in ('done', 'stop'):
            back = ' '.join(nodes[a]['after'])
            raise ValueError(f'{a} 는 끝 카드 — 끝 카드에는 잇지 않는다. 그 결과를 고치 · 다시 · 더 하는 말씀이면 그 앞 카드({back})에 「~ 이어감」 으로 잇고(줄이 다시 열린다), 끝난 결과물을 새 판으로 다시 만드는 일이면 「~ 새 일」')
    return how, why


HOWN = {v: k.replace('새일', '새 일') for k, v in HOW.items()}


def thread_name(by, n):
    """그 카드가 든 줄의 이름 — 줄 맨 앞 말씀의 이름, 없으면 첫 문장"""
    seen = set()
    while n['after'] and n['id'] not in seen and n['after'][0] in by:
        seen.add(n['id'])
        n = by[n['after'][0]]
    return n.get('name') or re.split(r'(?<=[.?!。])\s|\n', str(n.get('t') or ''))[0][:30]


def threads(d):
    """열린 실 — [(끝 카드 id, 실 이름, 종류, 시각, 기다리는 것)]. 새 말씀의 자리를 판단할 때 보는 목록이다."""
    nodes = flow_nodes(d)
    by = {n['id']: n for n in nodes}
    out = []
    for n in open_ends(nodes):
        root, seen = n, set()
        while root['after'] and root['id'] not in seen:
            seen.add(root['id'])
            root = by.get(root['after'][0], root)
        name = root.get('name') or re.split(r'(?<=[.?!。])\s|\n', root['t'])[0][:30]
        wait = n.get('wait') or ('하실 일 ' + str(n.get('no') or '').rstrip('.') + ' 을 하셨는지' if n['k'] == 'act' else '되물음의 답' if n['k'] == 'ask' else '답을 준비하는 중' if n['k'] == 'say' else '')
        out.append((n['id'], name, KIND_NAME.get(n['k'], n['k']), n.get('at') or '', wait))
    return out


KIND_NAME = {'say': '말씀', 'reply': '답변', 'act': '사용자행동', 'ask': '되물음', 'prep': '준비', 'tell': '안내', 'done': '끝', 'stop': '그만둠'}


def threads_text(d, now=None, rules=True):
    now = now or datetime.datetime.now()

    def ago(at):
        try:
            h = (now - datetime.datetime.strptime(at[:16], '%Y-%m-%d %H:%M')).total_seconds() / 3600
        except ValueError:
            return ''
        return f'{int(h * 60)}분 전' if h < 1 else f'{int(h)}시간 전' if h < 48 else f'{int(h // 24)}일 전'
    rows = sorted(threads(d), key=lambda t: t[3], reverse=True)  # 최근 것부터 — 새 말씀이 이어받을 곳은 대개 최근 일이다
    lines = [f'  {i}  「{name}」 의 끝 · {kind}' + ''.join(f' · {x}' for x in (ago(at), f'기다리는 것: {wait}' if wait else '기다리는 것 없음') if x) for i, name, kind, at, wait in rows[:12]]
    nodes = flow_nodes(d)
    by = {n['id']: n for n in nodes}
    when = lambda n: str(n.get('at') or by[n['after'][0]].get('at') or '')
    shut = list({n['after'][0]: n for n in sorted((n for n in nodes if n['k'] in ('done', 'stop') and n['after'] and n['after'][0] in by), key=when)}.values())
    shut = sorted(shut, key=when, reverse=True)[:5]  # 같은 카드를 두 번 닫은 옛 기록은 하나로
    gone = '\n최근 닫힌 줄 — 그 결과를 고치는 말씀이면 이 카드에 이어감(줄이 다시 열린다):\n' + '\n'.join(
        f'  {n["after"][0]}  「{thread_name(by, by[n["after"][0]])}」 · ' + (HOWN.get(n.get("how")) or KIND_NAME[n["k"]]) + (f' · {ago(when(n))}' if ago(when(n)) else '') for n in shut) if shut else ''
    return (PLACE_RULE + '\n' + CLOSE_RULE + '\n' if rules else '') + (f'열린 실 {len(rows)}' + (' (최근 12)' if len(rows) > 12 else '') + ':\n' + '\n'.join(lines) if rows else '열린 실 없음 — 새 일로 시작한다') + gone


def cmd_threads(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        print(threads_text(load(argv[0])))
    except (OSError, ValueError) as e:
        print(f'오류: {e}')
        return 1
    return 0


def put_down(json_path, d, new, now):
    """검사하고 쓴다. 잘못이 있으면 쓰지 않는다."""
    d['version'] = 2
    d.setdefault('project', {})['updated'] = max(str(d['project'].get('updated') or ''), now[:10])
    errs = validate(d)[0] or tangled(d, new)
    if errs:
        raise ValueError(' / '.join(errs))
    save(json_path, d)


def tangled(d, new):
    """답마다 다음 글을 서로 모두 이은 곳 — 무엇이 무엇에서 나왔는지 알 수 없게 된다(사용자 지시 2026-12-20, R196)."""
    after = {x['id']: set(x.get('after') or []) for x in (d.get('requests') or []) + (d.get('steps') or [])}
    for x in new:
        for y, up in after.items():
            both = sorted(after[x] & up) if y != x else []
            if len(both) > 1:
                return [f'{y} 와 {x} 가 {" · ".join(both)} 에 서로 모두 이어짐 — 실제로 이어받은 글 하나에만 잇고, 이어지지 않는 답은 「# 끝 < {both[-1]} ~ 넘어가심: 까닭」 으로 닫는다']
    return []


def cmd_add(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    session = os.environ.get('CLAUDE_CODE_SESSION_ID') or ''
    try:
        raw = sys.stdin.buffer.read() if argv[1] == '-' else pathlib.Path(argv[1]).read_bytes()
        file = talk_file(session)
        talk = Talk(file) if file else None
        for board in catch_up(session, talk) if talk else []:
            print(f'훅이 없어 못 옮긴 답을 대화 기록에서 옮김: {board}')
            build(board, quiet=True)
        new = add(argv[0], raw.decode('utf-8-sig'), talk)
        with notebook(session) as note:
            note['tool'] = str(pathlib.Path(__file__).resolve())
            note['wait'] = note.get('wait', []) + [[str(pathlib.Path(argv[0]).resolve()), i, time.time()] for i in new if i[0] == 'R']
    except (OSError, ValueError) as e:
        print(f'오류: {e}')
        return 1
    print('이음: ' + (' · '.join(new) or '이미 있는 카드에 적음'))
    d = load(argv[0])
    fresh = [r for r in d.get('requests') or [] if r['id'] in new and r.get('how') == 'new']
    done_like = [t for t in threads(d) if t[2] == '답변' and not t[4] and fresh and t[0] not in new]
    if done_like:
        print('새 일을 열었음 — 앞 실을 닫을지 닫기 기준으로 판단한다(「# 끝 < 그 끝 카드 ~ 확인하심 · 넘어가심: 까닭」), 아니면 그대로 둔다: ' + ' · '.join(f'{i} 「{name}」' for i, name, *_ in done_like[-5:]))
    left = unsaid(load(argv[0]))
    if left:
        print(f'하셨는지 안 적힌 사용자행동 {len(left)} — {" · ".join(left[:8])}: 말씀이나 남은 흔적으로 알 수 있으면 「# 행동 < {left[0]} = 그대로|다르게|안 함」 으로 적는다(모르면 여쭙거나 비워 둔다)')
    return build(argv[0])


# ---------- 답변: 대화에 드린 글 그대로 (사용자 지시 2026-12-21, R205) ----------
SECRET = ((r'\b\d{6}-[1-4]\d{6}\b', '(번호 지움)'), (r'\b01[016-9][-. ]?\d{3,4}[-. ]?\d{4}\b', '(전화 지움)'), (r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', '(메일 지움)'),
          (r'\b(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-|AKIA|AIza)[\w-]{12,}', '(열쇠 지움)'), (r'(?i)([A-Z]:[\\/]Users[\\/]|/(?:c/Users|home|Users)/)[^\\/\s`"\']+', r'\1(이름)'))


def veil(text):
    """레포에 남으면 안 되는 것(주민번호 · 전화 · 메일 · 열쇠 · PC 사용자 이름)만 가린다. 나머지 글자는 그대로."""
    for rx, to in SECRET:
        text = re.sub(rx, to, text)
    return text


def carve(text, heads):
    """답을 제목줄에서 자른다 → 조각들(이으면 원문과 같다). 제목줄이 하나라도 없거나 차례가 다르면 자르지 않는다."""
    lines, at = text.splitlines(keepends=True), []
    for h in heads:
        i = next((i for i in range(at[-1] + 1 if at else 0, len(lines)) if bare(lines[i]) == bare(h)), None)
        if i is None:
            return [text]
        at.append(i)
    ends = [0, *at[1:], len(lines)]
    return [''.join(lines[a:b]) for a, b in zip(ends, ends[1:])]


def answer(json_path, said, text, at=None):
    """드린 답(text)을 그 말씀들(said) 뒤에 글자 그대로 잇는다 → 새 카드. 이미 답이 이어진 말씀은 그대로 둔다."""
    d, new = load(json_path), []
    steps = {x['id']: x for x in d.get('steps') or []}
    kids = {}
    for x in (d.get('requests') or []) + (d.get('steps') or []):
        for p in x.get('after') or []:
            kids.setdefault(p, []).append(x)
    closing = lambda x: steps.get(x['id'], {}).get('kind') in ('done', 'stop')
    spot = {}  # 말씀 → 답을 이을 곳: 그 말씀, 질문 창으로 여쭙고 답을 못 받았으면 그 되물음
    for r in d.get('requests') or []:
        below = [k for k in kids.get(r['id'], []) if not closing(k)]
        if r['id'] in said and all(steps.get(k['id'], {}).get('kind') == 'ask' and all(closing(x) for x in kids.get(k['id'], [])) for k in below):
            spot[r['id']] = [k['id'] for k in below] or [r['id']]
    open_ = [r for r in d.get('requests') or [] if r['id'] in spot]
    text = veil(text).strip('\n')
    if not open_ or not text.strip():
        return []
    heads = [(p['head'], r['id']) for r in open_ for p in r.get('parts') or []]
    parts = carve(text, [h for h, _ in heads]) if heads and all(r.get('parts') for r in open_) else [text]
    outs = {o['id']: posixpath.basename(str(o.get('path') or '').rstrip('/')) for o in d.get('outputs') or []}
    now = at or datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    wait = next((r['wait'] for r in reversed(open_) if r.get('wait')), None)
    for i, piece in enumerate(parts):
        after = [p for r in open_ for p in spot[r['id']]] if len(parts) == 1 else spot[heads[i][1]]
        x = {'id': next_id(d, 'steps', 'A'), 'kind': 'reply', 'text': piece.strip('\n'), 'at': now, 'after': after, **({'wait': wait} if wait else {})}
        d.setdefault('steps', []).append(x)
        new.append(x)
    for r in open_:
        mine = [x for x in new if set(spot[r['id']]) & set(x['after'])]
        for o in r.pop('outputs', None) or []:
            x = next((x for x in mine if outs.get(o) and outs[o] in x['text']), mine[0])
            x.setdefault('outputs', []).append(o)
        for p in spot[r['id']]:
            for k in kids.get(p, []):  # 「끝」 은 답 뒤로 옮긴다
                k['after'] = list(dict.fromkeys(i for q in k['after'] for i in ([x['id'] for x in mine] if q == p else [q])))
        r.pop('parts', None), r.pop('wait', None)
    for x in new:
        plant(d, x, now)
    put_down(json_path, d, [x['id'] for x in new], now)
    return [x['id'] for x in new]


def append(json_path, step, text):
    """같은 말씀에 이어서 드린 답(맡긴 일이 끝난 뒤의 보고 등)은 같은 카드 아래에 그대로 붙인다."""
    d = load(json_path)
    x = next((x for x in d.get('steps') or [] if x['id'] == step), None)
    text = veil(text).strip('\n')
    if not x or not text.strip() or text in x['text']:
        return False
    x['text'] += '\n\n---\n\n' + text
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    plant(d, x, now)
    put_down(json_path, d, [], now)
    return True


def note_path(session):
    return pathlib.Path(os.environ.get('CLAUDE_CONFIG_DIR') or pathlib.Path.home() / '.claude') / 'project-board' / (re.sub(r'[^\w-]', '', session) + '.json')


@contextlib.contextmanager
def notebook(session):
    """이 대화가 어느 말씀에 답할 차례인지 적어 두는 쪽지(레포 밖). 두 훅이 함께 떠도 한쪽만 쥔다 — 못 쥐면 None."""
    if not session:
        yield {}
        return
    p = note_path(session)
    held = p.with_suffix('.held')
    p.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(50):
        try:
            os.close(os.open(held, os.O_CREAT | os.O_EXCL))
            break
        except OSError:
            with contextlib.suppress(OSError):
                if time.time() - held.stat().st_mtime > 60:
                    held.unlink()
            time.sleep(.1)
    else:
        raise ValueError('이 대화의 현황판 쪽지를 다른 프로그램이 쥐고 있음')
    try:
        try:
            note = json.loads(p.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            note = {}
        yield note
        spare = p.with_suffix('.tmp')
        spare.write_text(json.dumps(note, ensure_ascii=False), encoding='utf-8')
        os.replace(spare, p)
    finally:
        with contextlib.suppress(OSError):
            held.unlink()


def talk_file(session):
    root = note_path('x').parent.parent / 'projects'
    return next(iter(sorted(root.glob(f'*/{session}.jsonl'))), None) if re.fullmatch(r'[\w-]+', session or '') else None


class Talk:
    """Claude Code 대화 기록 — 사용자 말씀 · AI 가 마지막에 드린 글 · 질문 창."""
    PROGRAM = re.compile(r'\s*(?:<task-notification>|<local-command|<system-reminder>|\[Request interrupted|This session is being continued|You have \d+ orchestration message|You are a worker started by Orca)')

    def __init__(self, path):
        self.path, self._rows, self._picks = pathlib.Path(path), None, []

    def rows(self):
        """[(때, 종류, 글)] — 종류: say 말씀 · more 일하는 중에 온 말씀 · tell 드린 답 · ask 질문 창"""
        if self._rows is not None:
            return self._rows
        out, seen = [], {}
        with open(self.path, encoding='utf-8', errors='replace') as f:
            for line in f:
                if not ('"type":"user"' in line or '"end_turn"' in line or '"queued_command"' in line or '"AskUserQuestion"' in line):
                    continue
                try:
                    x = json.loads(line)
                    when = datetime.datetime.fromisoformat(x['timestamp'].replace('Z', '+00:00')).timestamp()
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if x.get('isSidechain') or x.get('isMeta') or x.get('isCompactSummary'):
                    continue
                m = x.get('message') if isinstance(x.get('message'), dict) else {}
                c = m.get('content')
                c = [{'type': 'text', 'text': c}] if isinstance(c, str) else c if isinstance(c, list) else []
                words = '\n'.join(b.get('text') or '' for b in c if isinstance(b, dict) and b.get('type') == 'text')
                picked = x.get('toolUseResult')
                if x.get('type') == 'user' and isinstance(picked, dict) and isinstance(picked.get('answers'), dict):  # 질문 창에 고르신 답 — 물음과 짝으로
                    self._picks += [(when, str(q), str(a)) for q, a in picked['answers'].items()]
                if x.get('type') == 'user' and words and not self.PROGRAM.match(words) and (x.get('origin') or {'kind': 'human'}).get('kind') == 'human':
                    out.append((when, 'say', self.said(words)))
                elif x.get('type') == 'attachment' and (x.get('attachment') or {}).get('type') == 'queued_command':
                    q = x['attachment'].get('prompt')
                    q = q if isinstance(q, str) else '\n'.join(b.get('text') or '' for b in q or [] if isinstance(b, dict))
                    if q and not self.PROGRAM.match(q):
                        out.append((when, 'more', self.said(q)))
                elif x.get('type') == 'assistant':
                    for b in c:
                        if isinstance(b, dict) and b.get('type') == 'tool_use' and b.get('name') == 'AskUserQuestion':
                            q = [x_ for x_ in (b.get('input') or {}).get('questions') or [] if isinstance(x_, dict)]
                            out.append((when, 'ask', '\n\n'.join('\n'.join([str(a.get('question') or ''), *(f'- {o.get("label")}: {o.get("description")}' for o in a.get('options') or [])]) for a in q)))
                    if m.get('stop_reason') == 'end_turn' and words:
                        if m.get('id') in seen:
                            i = seen[m['id']]
                            out[i] = (out[i][0], 'tell', out[i][2] + '\n' + words)
                        else:
                            seen[m.get('id')] = len(out)
                            out.append((when, 'tell', words))
        self._rows = out
        return out

    @staticmethod
    def said(text):
        """슬래시 명령으로 온 말씀은 그 글만. 붙여 넣으신 글에 프로그램이 두른 꼬리표는 뗀다."""
        m = re.search(r'(?s)<command-args>(.*?)</command-args>', text)
        return re.sub(r'\n?</?pasted_content\b[^>]*>\n?', '\n', m.group(1) if m else text).strip('\n')

    def picks(self):
        """[(때, 물음, 고르신 답)] — 질문 창의 물음과 답"""
        self.rows()
        return self._picks

    def asked(self):
        return next((t for _, k, t in reversed(self.rows()) if k == 'ask'), '')

    def told(self, since):
        """since 뒤에 드린 답 — 그 다음 말씀 앞까지 모두(이어서 드린 것은 줄을 긋고 붙인다) → (처음 드린 때, 글)"""
        first, got = None, []
        for when, kind, text in self.rows():
            if when <= since:
                continue
            if kind == 'say' and got:
                break
            if kind == 'tell':
                first = first or when
                got.append(text.strip('\n'))
        return first, '\n\n---\n\n'.join(got)


clock = lambda t: datetime.datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M')


def catch_up(session, talk):
    """훅이 없던 때 드린 답을 대화 기록에서 옮긴다 → 고친 현황판들."""
    changed = []
    with notebook(session) as note:
        left, ready = [], {}
        for board, said, when in note.get('wait') or []:
            first, text = talk.told(when)
            if text and pathlib.Path(board).is_file():
                ready.setdefault((board, first), (text, []))[1].append(said)
            else:
                left.append([board, said, when])
        for (board, first), (text, said) in ready.items():
            if answer(board, said, text, clock(first)):
                changed.append(board)
        note['wait'] = [x for x in left if pathlib.Path(x[0]).is_file()]
        if ready:
            note['last'] = []
    return list(dict.fromkeys(changed))


def cmd_answer():
    """Stop 훅 — 어떤 오류에도 대화를 막지 않는다(종료 0). 못 옮긴 답은 쪽지에 남아 다음 --add 가 옮긴다."""
    try:
        event = json.loads(sys.stdin.buffer.read().decode('utf-8-sig'))
        text = str(event.get('last_assistant_message') or '')
        if not text.strip() and event.get('transcript_path'):
            text = next((t for _, k, t in reversed(Talk(event['transcript_path']).rows()) if k == 'tell'), '')
        session = str(event.get('session_id') or '')
        if not text.strip() or not session or not note_path(session).is_file():
            return 0
        with notebook(session) as note:
            wait, last, touched = note.get('wait') or [], note.get('last') or [], []
            for board in dict.fromkeys(b for b, *_ in wait):
                if pathlib.Path(board).is_file():
                    new = answer(board, [i for b, i, _ in wait if b == board], text)
                    touched += [[board, new[-1]]] if new else []
            if not wait:
                touched = [x for x in last if pathlib.Path(x[0]).is_file() and append(*x, text)]
            note['wait'], note['last'] = [], touched or last
        for board in dict.fromkeys(b for b, _ in touched):
            build(board, quiet=True)
    except Exception as e:  # noqa: BLE001 — 훅은 대화를 막지 않는다
        print(f'현황판: 드린 답을 옮기지 못함 — {type(e).__name__}: {e}', file=sys.stderr)
    return 0


def verbatim(json_path, talk):
    """손으로 줄여 쓴 옛 답 카드를 대화 기록의 원문 하나로 바꾼다 → [(말씀들, 새 카드들)]. 기록에 없는 말씀은 그대로 둔다."""
    d, when, groups = load(json_path), {}, {}
    for t, kind, text in talk.rows():
        if kind in ('say', 'more'):
            when.setdefault(flat(text), []).append(t)
    for r in d.get('requests') or []:
        if when.get(flat(r['text'])):
            first, text = talk.told(when[flat(r['text'])].pop(0))
            if text:
                groups.setdefault(first, (text, []))[1].append(r['id'])
    done = []
    for first, (text, said) in sorted(groups.items()):
        d = load(json_path)
        every = (d.get('requests') or []) + (d.get('steps') or [])
        asks, own, todo = {r['id']: r for r in d['requests']}, [], list(said)
        while todo:  # 이 말씀들에서 다음 말씀 앞까지 이어진 카드
            p = todo.pop()
            for x in every:
                if p in (x.get('after') or []) and x['id'] not in asks and x not in own:
                    own.append(x)
                    todo.append(x['id'])
        ids = {x['id'] for x in own}
        if any(x['kind'] == 'reply' for x in own) or any(set(said) & set(t.get('from') or []) for t in d.get('tasks') or []):  # 이미 원문이거나 옛 할 일 카드가 답인 말씀
            continue
        heirs = [r for r in d['requests'] if ids & set(r.get('after') or [])]
        if any(r['id'] in said for r in heirs):  # 일하는 도중의 질문 창과 그 답은 그대로 둔다
            keep, todo = set(), [p for r in heirs if r['id'] in said for p in r['after'] if p in ids]
            while todo:
                i = todo.pop()
                keep.add(i)
                todo += [p for x in own if x['id'] == i for p in x['after'] if p in ids]
            ids -= keep
            heirs = [r for r in heirs if ids & set(r['after'])]
        while True:  # 다른 말씀의 답과 함께 모인 카드는 남기고, 여기서 간 이음만 뗀다
            shared = [x for x in own if x['id'] in ids and not set(x['after']) <= ids | set(said)]
            if not shared:
                break
            ids -= {x['id'] for x in shared}
        gone = [x for x in own if x['id'] in ids]
        closed = gone and not heirs and all(x['kind'] in ('done', 'stop') for x in gone if not any(x['id'] in (y.get('after') or []) for y in gone))
        shut = next((x for x in gone if x['kind'] in ('done', 'stop') and x.get('why')), {})  # 다시 닫을 때 처음 닫은 판단을 그대로 옮긴다
        d['steps'] = [x for x in d['steps'] if x['id'] not in ids]
        for x in d['steps']:
            x['after'] = [p for p in x['after'] if p not in ids]
        leaf = [i for i in said if not any(i in (x.get('after') or []) for x in d['requests'] + d['steps'] if x not in heirs)]
        if not leaf:
            continue
        outs = list(dict.fromkeys(o for x in gone for o in x.get('outputs') or []))
        new = {'id': next_id(d, 'steps', 'A') if not ids else min(ids, key=lambda i: int(i[1:])), 'kind': 'reply', 'text': veil(text), 'at': clock(first), 'after': leaf, **({'outputs': outs} if outs else {})}
        d['steps'].append(new)
        if closed:
            d['steps'].append({'id': next_id(d, 'steps', 'A'), 'kind': 'done', 'text': '', 'at': clock(first), 'after': [new['id']], **{k: shut[k] for k in ('how', 'why') if k in shut}})
        for r in heirs:
            r['after'] = list(dict.fromkeys(new['id'] if p in ids else p for p in r['after']))
        plant(d, new, clock(first))
        d['steps'].sort(key=lambda x: int(x['id'][1:]))
        put_down(json_path, d, [], clock(first))
        done.append((leaf, new['id'], sorted(ids)))
    return done


def cmd_verbatim(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        done = verbatim(argv[0], Talk(argv[1]))
    except (OSError, ValueError) as e:
        print(f'오류: {e}')
        return 1
    for leaf, new, old in done:
        print(f'{" · ".join(leaf)} → {new} (줄여 쓴 카드 {len(old)}장 대신)')
    print(f'원문으로 바꾼 답 {len(done)}')
    return build(argv[0])


def missing_sources(root, d):
    """탭 원본 가운데 디스크에 없는 것(레포 기준 경로)."""
    out = []
    for h in d.get('tabs') or []:
        src = canon_rel(h.get('source'))
        if src and not (root / src).is_file():
            out.append(src)
    return out


def canon_rel(p):
    """레포 기준 경로를 git 이 쓰는 꼴로 — 역슬래시 · ./ · 겹친 구분자를 정리한다(git ls-files 결과와 견줄 수 있게, 교차 검토 R01-6)."""
    s = str(p or '').replace('\\', '/')  # 앞뒤 빈칸은 이름의 일부일 수 있어 그대로 둔다(render 도 그대로 읽는다, R02-4)
    if not s.strip():
        return ''
    s = posixpath.normpath(s)
    return '' if s == '.' else s


def shell_arg(s):
    """안내 명령에 넣을 인자 — 빈칸 · 셸 특수 문자가 있을 때만 따옴표(한글 이름은 그대로, R02-5).
    큰따옴표는 bash 와 PowerShell 에서 똑같이 한 인자가 된다(작은따옴표 · 빈칸 포함). 두 셸이 큰따옴표 안에서 달리 읽는
    $ ` \\ " 가 든 이름은 두 셸 꼴을 함께 보인다(R05-2)."""
    if not re.search(r"""[\s'"$`\\;&|<>()*?!#~{}\[\],=@%^]""", s):  # 중괄호 · 대괄호 확장도 따옴표로 막는다(R06-1)
        return s
    if not re.search(r'["$`\\]', s):
        return '"' + s + '"'
    return shlex.quote(s) + " (PowerShell: '" + s.replace("'", "''") + "')"


def all_sources(d):
    """현황판의 모든 탭 원본(레포 기준 경로, 정리한 꼴)."""
    return [s for s in (canon_rel(h.get('source')) for h in d.get('tabs') or []) if s]


def unreceived_paths(root, paths):
    """paths 가운데 기본 설치(일부만 받은 clone · 작업공간)가 받지 않은 것 — git 이 아는 파일이고 지금의 sparse 규칙 밖.
    git 에 없는 파일(어디에도 없는 것)이나 규칙을 물을 수 없으면 넣지 않는다(느슨해지지 않게)."""
    if not paths or not sparse_on(root) or not same_worktree(root):  # 다른 저장소 · 색인을 가리키는 git 환경이면 예외를 쓰지 않는다(R01-5)
        return set()
    tracked = git_run(root, ['ls-files', '-z', '--', *paths])
    if tracked is None:
        return set()
    tracked = set(tracked)
    inc = in_sparse_rules(root, sorted(tracked))
    if inc is None:
        return set()
    return tracked - inc


def record_folder(path):
    """작업 기록 경로가 들어 있는 link 단위 폴더 — docs/<하위 폴더> 또는 맨 위 폴더"""
    parts = path.split('/')
    return '/'.join(parts[:2]) if parts[0] == 'docs' and len(parts) > 2 else parts[0]


def check_one(json_path):
    """문제 문장 목록(없으면 최신)."""
    try:
        d = load(json_path)
    except (OSError, ValueError) as e:
        return [f'읽지 못함: {e}']
    errs, _ = validate(d)
    if errs:
        return errs
    root = repo_root(pathlib.Path(json_path).resolve().parent)
    missing = missing_sources(root, d)
    away = unreceived_paths(root, missing)
    errs += [f"탭 원본이 없음 — {m}" for m in missing if m not in away]
    if errs:
        return errs
    if away:  # 기본 설치(일부만 받은 clone)가 받지 않은 작업 기록 — 다시 만들 수 없으니 커밋된 그대로인지만 본다
        # 링크를 풀지 않은 출력 자리 — 풀면 링크로 바꿔 친 HTML 대신 링크가 가리키는 다른 파일을 검사하게 된다(R06-2)
        out = pathlib.Path(os.path.normpath(pathlib.Path(json_path).resolve().parent / d['out'])) if d.get('out') else None
        # 데이터 · HTML 에 더해 받은 탭 원본과 그리는 도구도 본다 — 받은 탭 원본만 고치면 HTML 속 그 탭이 옛것이 된다(R01-3).
        # git 을 묻지 못하면(실패 · 시간 초과) 바뀐 것으로 친다 — 「바뀐 것 없음」 으로 넘기지 않게(R01-4)
        # 받지 않은 탭 원본도 넣는다 — 디스크에 없어도 색인(스테이징)만 바뀔 수 있다(R02-1). 경로는 글자 그대로(--literal-pathspecs)
        watch = [str(pathlib.Path(json_path).resolve())] + ([str(out)] if out else []) + \
                [str(root / s) for s in all_sources(d)] + [str(pathlib.Path(__file__).resolve().parent)]
        said = sayings_book(json_path)
        watch += [str(said)] if said else []
        touched = git_run(root, ['--literal-pathspecs', 'status', '--porcelain', '-z', '--', *watch])
        # 비교할 HTML 이 디스크에 있고 git 이 아는 파일이어야 「커밋된 그대로」 라고 할 수 있다 — 만든 적 없거나 지운 채 커밋한 것은 통과시키지 않는다(R03-1)
        known = out is not None and not out.is_symlink() and out.is_file() and git_run(root, ['--literal-pathspecs', 'ls-files', '-z', '--error-unmatch', '--', str(out)]) is not None
        if touched is None or touched or not known:
            cmds = ' · '.join(f'python3 scripts/workspace/workspace.py link {shell_arg(f)}' for f in sorted({record_folder(m) for m in away}))
            return [f'탭 원본을 이 설치가 받지 않아 다시 만들 수 없음 — {cmds} 뒤 다시 만든다']
        return []
    try:
        out, html = render(json_path, d)
    except (OSError, RuntimeError, ValueError) as e:  # 경로 · 설정 오류를 문제로 돌려준다
        return [f'HTML 자리를 읽지 못함: {e}']
    # 있는지 먼저 묻지 않고 바로 읽는다 — 묻는 단계의 권한 오류도 문제로 돌려주려고(훅이 예외로 끝나면 막지 못한다, 교차 검토 R01 · R02)
    try:
        cur = out.read_bytes()
    except FileNotFoundError:
        return [f'HTML 없음: {out.name} — build_board.py {pathlib.Path(json_path).name} 로 만든다']
    except OSError as e:
        return [f'HTML 을 읽지 못함: {out.name} — {e}']
    # 줄끝만 다른 것은 옛것이 아니다 — Windows 는 체크아웃 때 LF 를 CRLF 로 바꾼다(core.autocrlf).
    # 2026-11-17: main 을 받은 직후 모든 현황판이 「옛것」으로 판정돼 커밋이 막혔다.
    if cur.replace(b'\r\n', b'\n') != html.encode('utf-8').replace(b'\r\n', b'\n'):
        return [f'HTML 이 데이터보다 옛것: {out.name} — 데이터를 고친 뒤 다시 만들지 않았음']
    return []


# ---------- 찾기 ----------
def git_run(root, args, stdin=None):
    """git 을 돌려 NUL 로 나뉜 출력 목록을 돌려준다. 실패(종료 코드 · 시간 초과 · 실행 불가)면 None — 빈 결과와 구별하려고.
    환경은 물려받은 그대로 쓴다(고치기 전과 같음). 그 git 이 정말 이 폴더의 저장소를 보는지는 same_worktree 가 따로 확인한다."""
    try:
        r = subprocess.run(['git', '-C', str(root)] + args, input=stdin, capture_output=True, timeout=20)
    except Exception:  # noqa: BLE001
        return None
    return [x for x in r.stdout.decode('utf-8', 'replace').split('\0') if x] if r.returncode == 0 else None


# git 이 어느 저장소 · 색인 · 설정을 읽는지를 바꾸지 않는 환경 변수(이름 그대로 · 이름 머리). 이 밖의 GIT_* 가 하나라도 있으면
# 「받지 않음」 예외를 쓰지 않는다 — 변수를 하나씩 따지지 않고 통째로 닫는다(GIT_DIR · GIT_WORK_TREE · GIT_INDEX_FILE · GIT_COMMON_DIR ·
# GIT_OBJECT_DIRECTORY · GIT_CONFIG_GLOBAL · GIT_CONFIG_COUNT … 무엇이든). Claude Code 는 GIT_EDITOR 를 넣어 준다.
GIT_HARMLESS = ('GIT_EDITOR', 'GIT_SEQUENCE_EDITOR', 'GIT_PAGER', 'GIT_ASKPASS', 'GIT_TERMINAL_PROMPT', 'GIT_SSH', 'GIT_SSH_COMMAND',
                'GIT_EXEC_PATH', 'GIT_OPTIONAL_LOCKS', 'GIT_FLUSH')
GIT_HARMLESS_HEAD = ('GIT_AUTHOR_', 'GIT_COMMITTER_', 'GIT_CURL_', 'GIT_HTTP_')
# 자체 시험만 채운다: 시험이 시스템 설정을 끄려고 스스로 넣는 변수(GIT_CONFIG_NOSYSTEM). 평소에는 비어 있어 그 변수도 예외를 끈다
SELFTEST_ENV_OK = frozenset()


def envkey(k):
    """환경 변수 이름 — Windows 는 대소문자를 가리지 않으므로 대문자로, 그 밖에서는 쓴 그대로(소문자 git_x 는 git 이 읽지 않는 다른 변수)."""
    return k.upper() if os.name == 'nt' else k


def redirecting_env():
    """git 이 읽는 곳을 바꿀 수 있는, 물려받은 GIT_* 환경 변수 이름들."""
    return sorted(k for k in os.environ if envkey(k).startswith('GIT_') and envkey(k) not in GIT_HARMLESS and not envkey(k).startswith(GIT_HARMLESS_HEAD) and envkey(k) not in SELFTEST_ENV_OK)


def same_worktree(root):
    """git 이 정말 이 폴더의 저장소를 보는가 — git 이 읽는 곳을 바꿀 수 있는 환경 변수를 물려받지 않았고, 작업 폴더 맨 위가 정확히 이 폴더.
    확인하지 못하면 거짓 — 그때는 「받지 않음」 예외를 쓰지 않는다(다른 저장소 · 작업공간의 표시를 이 폴더에 적용하지 않게)."""
    try:
        if redirecting_env():
            return False
        r = subprocess.run(['git', '-C', str(root), 'rev-parse', '--show-toplevel'], capture_output=True, timeout=20)
        out = r.stdout.decode('utf-8', 'replace')
        if out.endswith('\n'):  # git 이 붙인 줄 끝 하나만 뗀다(폴더 이름 끝의 빈칸 · POSIX 의 이름 끝 CR 은 그대로)
            out = out[:-1]
            if os.name == 'nt' and out.endswith('\r'):
                out = out[:-1]
        return r.returncode == 0 and bool(out) and os.path.samefile(out, root)
    except Exception:  # noqa: BLE001
        return False


def git_paths(root, args, stdin=None):
    return git_run(root, args, stdin) or []


def shown(root, b):
    """알림에 쓸 경로 — 레포 안이면 레포 기준, 밖(레포 밖을 가리키는 링크 등)이면 그대로."""
    try:
        return pathlib.Path(b).relative_to(root).as_posix()
    except ValueError:
        return str(b)


def absent(p):
    """그 경로가 「없다」 고 확인됐는가. 끊어진 링크는 있는 것이고, 권한 때문에 볼 수 없는 것은 없는 것으로 치지 않는다."""
    try:
        os.lstat(p)
        return False
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError:
        return False


def projects(root, cfg):
    """[(프로젝트 폴더, 현황판 경로, watch)] — 설정의 require 에 맞는 폴더마다."""
    out = []
    for req in cfg.get('require') or []:
        g = req.get('glob', '.')
        dirs = [root] if g in ('.', '') else sorted(p for p in root.glob(g) if p.is_dir() and not p.name.startswith(('.', '_')))
        for pd in dirs:
            out.append((pd, pd / req['board'], req.get('watch')))
    return out


def git_boards(root):
    """git 이 아는 현황판 데이터 [(표시, 경로)] — git ls-files -t 한 번으로 읽는다(훅 시간 한도 안에서 끝나게).
    표시: H 받음 · S 받지 않음(skip-worktree) · ? 아직 git 에 안 넣은 새 파일."""
    return [(x[0], x[2:]) for x in git_paths(root, ['ls-files', '-z', '-t', '--cached', '--others', '--exclude-standard', '*00_현황판.json'])
            if len(x) > 2 and x[1] == ' ']


def sparse_on(root):
    """이 작업공간이 레포의 일부만 받는 작업공간인가(9-2절 sparse-checkout)."""
    return any(x.strip().lower() == 'true' for x in git_paths(root, ['config', '--type=bool', '--get', 'core.sparseCheckout']))


def in_sparse_rules(root, paths):
    """paths 가운데 지금의 sparse 규칙이 「받는다」 고 하는 경로 — git sparse-checkout check-rules.
    물을 수 없으면(이 명령이 없는 git 2.42 미만 · 시간 초과 · 실패) None — 「받는 경로가 없다」 와 구별한다."""
    if not paths:
        return set()
    got = git_run(root, ['sparse-checkout', 'check-rules', '-z'], stdin=b''.join(p.encode('utf-8') + b'\0' for p in paths))
    return None if got is None else set(got)


def not_received(root, entries, sparse, in_rules=None, same=None):
    """이 작업공간이 받지 않은 프로젝트의 현황판 경로(레포 기준) — 그 프로젝트의 작업공간이 본다.
    다섯이 모두 맞을 때만이다: 일부만 받는 작업공간 · git 의 받지 않음 표시(S) · 디스크에 없다고 확인됨 ·
    git 이 정말 이 폴더의 저장소를 봄 · 지금의 sparse 규칙이 받지 않는 경로.
    받는 프로젝트인데 파일이 없으면(지워짐) 여기 들지 않아 「읽지 못함」 으로 잡힌다. (in_rules · same 은 시험이 값을 넣어 보는 자리)"""
    if not sparse:
        return set()
    cand = {f for tag, f in entries if tag == 'S' and absent(root / f)}
    if not cand:
        return cand
    if not (same_worktree(root) if same is None else same):
        return set()
    inc = in_sparse_rules(root, sorted(cand)) if in_rules is None else set(in_rules)
    if inc is None:
        return set()  # 규칙을 물을 수 없으면 아무것도 건너뛰지 않는다(느슨해지지 않게 — 그 git 에서는 옛 동작대로 막힌다)
    return cand - inc


def status_coded(root):
    """바뀐 파일 [(상태 두 글자, 경로)] — git status --porcelain. ?? 는 아직 git 에 안 넣은 새 파일."""
    return [(c[:2], c[3:]) for c in git_paths(root, ['status', '--porcelain', '-z', '--untracked-files=all']) if len(c) > 3]


def cfg_path(s):
    """설정에 쓴 경로를 git 이 쓰는 꼴(슬래시 · 「./」 · 끝 슬래시 · 「a/../」 없음)로. 역슬래시는 Windows 에서만 구분자다(POSIX 에서는 이름의 한 글자)."""
    s = str(s)
    return posixpath.normpath(s.replace(os.sep, '/') if os.sep != '/' else s)


def watch_scope(rel, w):
    """프로젝트 폴더(rel)에 감시 경로를 이어 git 경로로. 「.」 은 프로젝트 폴더 자체, 레포 맨 위나 그 밖을 가리키면 레포 전체('')로 본다(넓게 보는 쪽 — 막는 쪽)."""
    if w == '.':
        return rel
    s = posixpath.normpath(rel + w)
    return '' if s in ('.', '..') or s.startswith('../') else s


def board_scopes(cfg, f):
    """현황판 경로 f(레포 기준)가 설정(require)의 어느 프로젝트 것인가 → [(프로젝트 이름, 바뀐 파일을 볼 경로 머리 목록)].
    디스크의 폴더가 아니라 경로 글자와 설정만 본다(폴더가 지워졌어도 같은 답). 설정에 없는 현황판이면 빈 목록."""
    out = []
    for req in cfg.get('require') or []:
        # 설정의 경로 표기를 고르게 한다(「./m/x」 · 「p7/」 처럼 써도 projects() 가 받아 주므로 여기서도 같게)
        g = cfg_path(req.get('glob', '.'))
        board = cfg_path(req['board'])
        watch = req.get('watch')
        if g in ('.', ''):
            if f != board:
                continue
            name, rel = '레포 전체', ''
        else:
            if not f.endswith('/' + board):
                continue
            pdir = f[:-len(board) - 1]
            parts = pdir.split('/')
            if len(parts) != len(g.split('/')) or not all(fnmatch.fnmatchcase(a, b) for a, b in zip(parts, g.split('/'))) or parts[-1].startswith(('.', '_')):
                continue
            name, rel = parts[-1], pdir + '/'
        ws = [cfg_path(w) for w in watch or []]
        # 감시 경로가 없거나 「.」(그 프로젝트 전체)이면 프로젝트 폴더 자체가 범위다
        out.append((name, [watch_scope(rel, w) for w in ws] if ws else [rel]))
    return out


def in_scope(c, s):
    """바뀐 경로 c 가 범위 s 안인가. s 가 빈 글이면 레포 전체, 「폴더/」 면 그 폴더 아래, 그 밖(감시 경로)은 그 경로 자신이거나 그 아래.
    이름 앞부분만 같은 다른 폴더(scripts 와 scripts-demo)는 아니다."""
    return s == '' or (c.startswith(s) if s.endswith('/') else c == s or c.startswith(s + '/'))


def unreceived_changed(root, cfg, gone, coded, in_rules=None):
    """받지 않은 현황판의 프로젝트에서 바뀐 것이 있는데 그냥 넘어가면 안 되는 경우의 알림 목록(훅은 막고 --status 는 알린다).
    프로젝트의 범위는 설정(require)으로 정한다 — 고치기 전에도 「바뀐 파일이 있는데 현황판이 없음」 은 설정에 있는 프로젝트만 봤다.
    그 범위에서 바뀐 것이 (가) git 이 아는 파일을 고치거나 지운 것이거나 (나) 지금의 sparse 규칙이 받는 자리의 새 파일이면 알린다.
    넘어가는 것은 받지 않는 자리에 남은 새 파일(메모 등)뿐이다. 규칙을 물을 수 없으면 알린다(막는 쪽)."""
    out = []
    for f in sorted(gone):
        for name, scope in board_scopes(cfg, f):
            under = [(code, c) for code, c in coded if any(in_scope(c, s) for s in scope)]
            if not under:
                continue
            new = sorted(c for code, c in under if code == '??')
            hit = len(new) < len(under)
            if not hit:
                if any(chr(0xFFFD) in c for c in new):
                    inc = None  # UTF-8 로 읽지 못한 이름은 git 에 그대로 되물을 수 없다 — 알 수 없음으로(막는 쪽)
                else:
                    inc = in_sparse_rules(root, new) if in_rules is None else set(in_rules)
                hit = inc is None or bool(inc)
            if hit:
                out.append(f'{name}: 문제: 이 프로젝트의 파일을 고쳤는데 현황판({f})을 이 작업공간이 받지 않았음 — 프로젝트 폴더를 통째로 받은 뒤(scripts/workspace/workspace.py link) 현황판과 함께 커밋한다')
    return out


def pick_boards(root, entries, gone):
    """git 이 아는 현황판 데이터 가운데 볼 것 — 받지 않은 프로젝트의 것(gone)만 뺀다."""
    return {(root / f).resolve() for _tag, f in entries if f not in gone}


def scan(root):
    """(git 이 아는 현황판 [(표시, 경로)], 받지 않은 프로젝트의 현황판 경로) — 명령 하나에서 한 번만 읽으려고 묶었다."""
    entries = git_boards(root)
    return entries, not_received(root, entries, sparse_on(root))


def boards(root, cfg, seen=None):
    entries, gone = seen or scan(root)
    found = {b for _pd, b, _w in projects(root, cfg) if b.exists()}
    found |= pick_boards(root, entries, gone)
    return sorted(found)


def cmd_status(root, cfg, brief):
    lines, bad = [], 0
    gone = scan(root)[1]
    for pd, b, watch in projects(root, cfg):
        name = '레포 전체' if pd == root else pd.name
        rel = posixpath.normpath(b.relative_to(root).as_posix())  # 설정에 「m/../m/…」 처럼 써도 git 경로와 같게
        if not b.exists() and rel in gone and board_scopes(cfg, rel):
            continue  # 이 작업공간이 받지 않은 프로젝트(폴더만 남은 경우) — 「현황판 없음」 으로 알리지 않는다
        if not b.exists():
            lines.append(f'현황판 없음: {name} — 첫 일로 만든다: python3 {tool_rel(root)} --init {pd.relative_to(root).as_posix() or "."} --name <이름>'); bad += 1
            continue
        probs = check_one(b)
        excl = [f':(exclude){rel}']
        try:
            d = load(b)
            summ = len(open_ends(flow_nodes(d)))
            upd = (d.get('project') or {}).get('updated', '')
            if d.get('out'):
                excl.append(':(exclude)' + (b.parent / d['out']).resolve().relative_to(root).as_posix())
        except Exception:  # noqa: BLE001
            summ, upd = 0, ''
        # 최근 작업(현황판 파일 말고)이 현황판 갱신 날짜보다 뒤인가 — git 커밋 날짜로
        wpaths = [pd / w for w in watch] if watch else [pd]
        work = git_paths(root, ['log', '-1', '--format=%cs', '-z', '--', *[str(p) for p in wpaths], *excl])
        wd = work[0].strip() if work else ''
        stale = bool(wd and upd and wd > upd)
        msg = f'{name}: {rel} — 갱신 {upd or "?"}' + (f' · 안 끝난 곳 {summ}' if summ else ' · 모두 끝남')
        if probs:
            msg += ' · 문제: ' + '; '.join(probs[:3]); bad += 1
        if stale:
            msg += f' · 최근 작업({wd})보다 현황판이 옛것 — 이번 일부터 고쳐 넣는다'; bad += 1
        lines.append(msg)
    for m in unreceived_changed(root, cfg, gone, status_coded(root)) if gone else []:  # 훅이 막는 것은 여기서도 알린다
        lines.append(m)
        bad += 1
    head = f'[프로젝트 현황판] 규칙: 모든 프로젝트는 현황판을 갖고 일이 바뀔 때마다 갱신한다 — 손볼 것 {bad}개'
    print(head)
    for ln in (lines if not brief else [x for x in lines if '없음:' in x or '문제' in x or '옛것' in x] or ['모든 현황판이 최신입니다']):
        print('- ' + ln)
    return 0


def cmd_check(root, cfg, files):
    targets = [pathlib.Path(f).resolve() for f in files] or boards(root, cfg)
    bad = 0
    for b in targets:
        probs = check_one(b)
        print(('OK   ' if not probs else 'FAIL ') + str(b.relative_to(root) if root in b.parents else b) + ('' if not probs else ' — ' + ' | '.join(probs)))
        bad += bool(probs)
    if not targets:
        print('현황판이 없습니다.')
    return 1 if bad else 0


def cmd_hook(root, cfg=None):
    try:
        data = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        return 0
    cmd = (data.get('tool_input') or {}).get('command') or ''
    if data.get('tool_name') not in ('Bash', 'PowerShell') or not re.search(r'(?:^|[;&|({]|&&|\|\|)\s*git(?:\s+-[^\s]+(?:\s+[^-\s][^\s]*)?)*\s+commit\b', cmd, re.M):
        return 0
    if cfg is None:
        try:
            cfg = load_config(root)
        except (OSError, ValueError) as e:
            print(f'오류: 현황판 설정을 읽지 못함 — {e}', file=sys.stderr)
            return 2
    probs = []
    seen = scan(root)
    gone = seen[1]
    for b in boards(root, cfg, seen):
        for p in check_one(b):
            probs.append(f'{shown(root, b)}: {p}')
    coded = status_coded(root)
    changed = [c for _code, c in coded]
    probs += unreceived_changed(root, cfg, gone, coded)  # 받지 않은 현황판의 프로젝트에서 바뀐 것을 따진다
    for pd, b, watch in projects(root, cfg):
        if b.exists():
            continue
        brel = posixpath.normpath(b.relative_to(root).as_posix())
        if brel in gone and board_scopes(cfg, brel):
            continue  # 받지 않은 현황판 — 위에서 따졌다(폴더와 새 파일만 남은 경우는 막지 않는다). 위에서 못 따진 것은 아래 옛 검사로 간다
        rel = '' if pd == root else pd.relative_to(root).as_posix() + '/'
        scope = [rel + w.rstrip('/') for w in watch] if watch else [rel]
        if not any(c.startswith(s) or c == s.rstrip('/') for c in changed for s in scope):
            continue
        probs.append(f'{pd.name if pd != root else "레포 전체"}: 바뀐 파일이 있는데 프로젝트 현황판이 없음 — python3 {tool_rel(root)} --init {rel.rstrip("/") or "."} --name <이름>')
    if probs:
        print('프로젝트 현황판을 먼저 맞추세요(현황판 규칙 — 모든 프로젝트는 현황판을 갖고 일이 바뀔 때마다 갱신):', file=sys.stderr)
        for p in probs:
            print('  - ' + p, file=sys.stderr)
        print(f'데이터(00_현황판.json)를 고쳤으면 `python3 {tool_rel(root)} <데이터>` 로 HTML 을 다시 만들고 함께 스테이징합니다.', file=sys.stderr)
        return 2
    return 0


def cmd_init(root, cfg, argv):
    opt = {}
    i = 0
    while i < len(argv):
        if argv[i] in ('--name', '--title', '--purpose', '--date') and i + 1 < len(argv):
            opt[argv[i][2:]] = argv[i + 1]; i += 2
        elif 'dir' not in opt:
            opt['dir'] = argv[i]; i += 1
        else:
            print(f'모르는 인자 {argv[i]}'); return 2
    if not opt.get('dir') or not opt.get('name'):
        print(__doc__); return 2
    pd = (root / opt['dir']).resolve() if not pathlib.Path(opt['dir']).is_absolute() else pathlib.Path(opt['dir'])
    rule = next((r for r in cfg.get('require') or [] if (r.get('glob') in ('.', '') and pd == root) or (r.get('glob') not in ('.', '') and fnmatch.fnmatch(pd.name, r['glob']))), None)
    rel_board = rule['board'] if rule else 'materials/00_현황판.json' if BUNDLED else '00_현황판.json'
    b = pd / rel_board
    if b.exists():
        print(f'이미 있습니다: {b} — 그 파일을 고쳐 갱신합니다.'); return 1
    today = opt.get('date') or datetime.date.today().isoformat()
    out_name = f"{opt['name']}_00_프로젝트_현황판.html"
    out_rel = os.path.relpath(pd / out_name, b.parent).replace(os.sep, '/')
    d = {'version': 2, 'project': {'name': opt['name'], 'title': opt.get('title') or f"{opt['name']} — 프로젝트 현황판", **({'purpose': opt['purpose']} if opt.get('purpose') else {}), 'started': today, 'updated': today},
         'out': out_rel, 'requests': [], 'steps': [], 'outputs': []}
    b.parent.mkdir(parents=True, exist_ok=True)
    begin_sayings(root, pd, b)
    save(b, d)
    print(f'만듦: {b}')
    return build(b)


def begin_sayings(root, project, board):
    """새 프로젝트는 빈 말씀 분류 기록을 처음부터 갖는다(말씀이 오면 그 카드에 고른 칸이 보인다). 엔진이 없는 레포면 그것 없이 만든다."""
    tool = HERE.parent / 'scripts' / 'sayings.py' if BUNDLED else root / SAYINGS_TOOL
    if not tool.is_file() or board.parent != project / 'materials':
        return
    try:
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', str(tool), 'begin', '--lecture', str(project)], capture_output=True, timeout=60)
        why = '' if r.returncode == 0 else (r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-300:] or f'종료 {r.returncode}'
    except (OSError, subprocess.SubprocessError) as e:
        why = str(e)
    if why:
        print(f'알림: 말씀 분류를 시작하지 못함 — {why}')


def cmd_split(argv):
    if len(argv) != 2 and (len(argv) != 4 or argv[2] != '--out' or not argv[3].strip() or argv[3].startswith('--')):
        print(__doc__)
        return 2
    jp, hid = pathlib.Path(argv[0]).resolve(), argv[1]
    explicit_out = argv[3] if len(argv) == 4 else None
    try:
        d = load(jp)
    except (OSError, ValueError) as e:
        print(f'오류: 현황판 데이터를 읽지 못함 — {e}')
        return 1
    if explicit_out is None and isinstance(d, dict) and not d.get('out'):
        print('오류: 데이터의 out 또는 --out으로 출력 경로를 지정하세요')
        print(__doc__)
        return 2
    errs, _ = validate(d, require_out=explicit_out is None)
    if errs:
        for e in errs:
            print('오류: ' + e)
        return 1
    h = next((x for x in d.get('tabs') or [] if x.get('id') == hid), None)
    if not h:
        print(f'{hid}: 탭이 없음 — 있는 탭: ' + ', '.join(x.get('id', '?') for x in d.get('tabs') or [])); return 1
    root = repo_root(jp.parent)
    try:
        src = tab_source(root, h)
        if explicit_out is not None:
            out = pathlib.Path(explicit_out).resolve()
        else:
            name = re.sub(r'[^0-9A-Za-z가-힣]+', '_', str(h.get('title') or hid)).strip('_')
            out = (jp.parent / d['out']).resolve().parent / '분리본' / f"{(d.get('project') or {}).get('name', 'project')}_{hid}_{name}.html"
        protected = {jp, *(tab_source(root, tab).resolve() for tab in d.get('tabs') or [])}
        if d.get('out'):
            protected.add((jp.parent / d['out']).resolve())
        if out.resolve() in protected:
            print('분리본은 보드 데이터·통합본·탭 원본에 덮어쓸 수 없습니다 — --out 으로 다른 곳을 고르세요')
            return 1
        html = with_base(src.read_text(encoding='utf-8-sig'), os.path.relpath(src.parent, out.parent).replace(os.sep, '/'))
        payload = html.encode('utf-8')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
    except (OSError, RuntimeError, ValueError) as e:
        print(f'오류: 분리본을 만들지 못함 — {e}')
        return 1
    print(f'분리본: {out} (통합본은 현황판 탭 {hid} 에 그대로)')
    return 0


# ---------- 자체 시험 ----------
def cmd_selftest():
    global SELFTEST_ENV_OK
    """자체 시험. 물려받은 GIT_* 환경 변수를 떼고 돌리며(시험용 저장소 말고 다른 저장소를 읽지 않게), 끝나면 오류가 났어도 시험용 폴더를 지운다."""
    saved = dict(os.environ)
    for k in [k for k in os.environ if k.upper().startswith('GIT_')]:
        del os.environ[k]
    dirs = []
    try:
        # 사용자의 git 설정(전역 무시 목록 · 훅 · 서명 등)이 시험 결과를 바꾸지 않게: 빈 전역 설정 · 시스템 설정 끔
        home = pathlib.Path(tempfile.mkdtemp())
        dirs.append(home)
        # 집 폴더를 빈 임시 폴더로 돌려 ~/.gitconfig · ~/.config/git/ignore 를 읽지 않게 한다
        # (GIT_CONFIG_GLOBAL 은 쓰지 않는다 — 그런 변수를 물려받으면 도구가 「받지 않음」 예외를 끄므로 시험 자체가 달라진다)
        for k in ('HOME', 'USERPROFILE', 'XDG_CONFIG_HOME'):
            os.environ[k] = str(home)
        os.environ['GIT_CONFIG_NOSYSTEM'] = '1'
        SELFTEST_ENV_OK = frozenset({'GIT_CONFIG_NOSYSTEM'})
        return _selftest(dirs)
    finally:
        SELFTEST_ENV_OK = frozenset()
        os.environ.clear()
        os.environ.update(saved)
        for dd in dirs:  # git 이 읽기 전용으로 둔 파일은 쓰기 가능으로 바꾼 뒤 지운다
            for base, _ds, fs in os.walk(dd):
                for f in fs:
                    fp = os.path.join(base, f)
                    if os.path.islink(fp):
                        continue  # 링크는 따라가지 않는다 — 시험용 폴더 밖 파일의 권한을 바꾸지 않게
                    try:
                        os.chmod(fp, 0o666)
                    except OSError:
                        pass
            shutil.rmtree(dd, ignore_errors=True)


def _selftest(dirs):
    fails = []

    def ok(c, m):
        print(('OK   ' if c else 'FAIL ') + m)
        if not c:
            fails.append(m)

    def raises(run, word):
        try:
            run()
        except ValueError as e:
            return word in str(e)
        return False
    tmp = pathlib.Path(tempfile.mkdtemp())
    dirs.append(tmp)
    (tmp / '.git').mkdir()
    (tmp / 'docs' / 'g').mkdir(parents=True)
    (tmp / 'docs' / 'a_결과.md').write_text('x', encoding='utf-8')
    (tmp / 'docs' / 'g' / '지침.html').write_text('<!doctype html><html><head><title>지침</title></head><body><img src="pic.png"><a href="#s">s</a></body></html>', encoding='utf-8')
    d = {'version': 2, 'project': {'name': '시험', 'updated': '2026-12-20'}, 'out': '시험_00_프로젝트_현황판.html',
         'requests': [{'id': 'R01', 'date': '2026-12-20', 'text': '이거 해줘 <b>__DATA__</b>'}, {'id': 'R02', 'at': '2026-12-20 10:00', 'text': '이렇게', 'after': ['A01']}],
         'steps': [{'id': 'A01', 'kind': 'ask', 'text': '무엇으로 할까요?', 'at': '2026-12-20 09:00', 'after': ['R01']}, {'id': 'A02', 'kind': 'prep', 'text': '설치', 'after': ['R01']},
                   {'id': 'A03', 'kind': 'tell', 'text': '만들었습니다', 'after': ['R02'], 'outputs': ['O01']}, {'id': 'A04', 'kind': 'done', 'after': ['A03', 'A02']}],
         'outputs': [{'id': 'O01', 'title': '결과', 'path': 'docs/a_결과.md'}, {'id': 'O02', 'title': '지침서', 'path': 'docs/g/지침.html'}],
         'tabs': [{'id': 'H01', 'title': '지침서', 'source': 'docs/g/지침.html', 'from': ['R01']}]}
    jp, page = tmp / 'docs' / '00_현황판.json', tmp / 'docs' / '시험_00_프로젝트_현황판.html'
    copy = lambda: json.loads(json.dumps(d))
    write = lambda x: jp.write_text(json.dumps(x, ensure_ascii=False), encoding='utf-8')
    payload = lambda: json.loads(re.search(r'id="data">(.*?)</script>', page.read_text(encoding='utf-8'), re.S).group(1))
    write(d)
    ok(build(jp, quiet=True) == 0 and check_one(jp) == [], '만들기 · 만든 직후 최신')
    raw = page.read_bytes()
    page.write_bytes(raw.replace(b'\n', b'\r\n'))
    ok(check_one(jp) == [], '줄끝만 CRLF 로 바뀐 HTML(Windows 체크아웃)은 최신으로 본다')
    page.write_bytes(raw)
    got = payload()
    ok([n['id'] for n in got['nodes']] == ['R01', 'A02', 'A01', 'R02', 'A03', 'A04'] and got['nodes'][0]['t'] == '이거 해줘 <b>__DATA__</b>', '앞의 것이 늘 먼저 · 원문의 꺾쇠와 「__DATA__」 는 글자 그대로')
    ok(open_ends(got['nodes']) == [] and [n['id'] for n in open_ends(flow_nodes({**d, 'steps': d['steps'][:3]}))] == ['A02', 'A03'], '갈래마다 끝이 없으면 안 끝난 곳 · 합쳐져 끝나면 없음')
    ok(got['outputs'][0] == {'id': 'O01', 't': '결과', 'path': 'docs/a_결과.md', 'from': 'A03'} and got['outputs'][1]['doc'] == 'H01' and len(got['outputs']) == 2, '결과물은 나온 카드와 이어지고, 같은 파일의 탭은 한 항목')
    ok(got['up'] == '../' and got['out'] == 'docs/시험_00_프로젝트_현황판.html', '경로는 현황판 자리 기준(드라이브 문자 없음)')
    doc = json.loads(re.search(r'id="tabdoc-H01">(.*?)</script>', page.read_text(encoding='utf-8'), re.S).group(1))
    ok('if(h.charAt(0)===' + '"#"){e.preventDefault()' in doc and '<base href="g/">' in doc and 'src="pic.png"' in doc and doc.count('<base') == 1, '현황판 안에서 여는 HTML 은 원본 자리 기준으로 그림을 찾음')
    (tmp / 'docs' / 'a_결과.md').unlink()
    ok(check_one(jp) == [], '결과물 파일이 없어져도(다른 PC) 판정은 그대로')
    (tmp / 'docs' / 'a_결과.md').write_text('x', encoding='utf-8')
    for change, word, what in (
            (lambda x: x['steps'][0].update(after=['R09']), '없는 곳', '없는 곳에 이으면 잡음'), (lambda x: x['steps'][0].update(after=[]), '어느 말씀', '떠 있는 안내를 잡음'),
            (lambda x: x['requests'][0].update(after=['A03']), '물고', '서로 물고 도는 이음을 잡음'), (lambda x: x['steps'][1].update(text=' '), '비었음', '빈 글을 잡음'),
            (lambda x: x['requests'][1].update(id='R01'), '두 번', '같은 id 를 잡음'), (lambda x: x['outputs'][0].update(path='C:/x/y.md'), '상대 경로', '절대 경로를 잡음'),
            (lambda x: x['steps'][2].update(outputs=['O09']), '없는 결과물', '없는 결과물을 잡음'), (lambda x: x['steps'][0].update(kind='x'), '모르는 종류', '모르는 종류를 잡음')):
        x = copy()
        change(x)
        ok(any(word in e for e in validate(x)[0]), what)
    for broken in ({**d, 'steps': ['글']}, {**d, 'requests': [{'id': 'R01', 'text': 'a', 'after': 'A01'}]}, {**d, 'project': 'x'}, []):
        write(broken)
        ok(any('읽지 못함' in p for p in check_one(jp)), '꼴이 깨진 데이터는 예외로 끝나지 않고 문제로 알림')
    x = copy()
    x['steps'][0]['text'] = '고침'
    write(x)
    ok(any('옛것' in p for p in check_one(jp)), '데이터만 고치고 HTML 을 안 만들면 「옛것」(반대 시험)')
    # 2026-12-20 앞의 현황판
    old = {'version': 1, 'project': {'name': '시험'}, 'out': d['out'], 'outputs': d['outputs'], 'tabs': d['tabs'], 'log': [{'date': '2026-11-14', 'text': '기록'}],
           'requests': [{'id': f'R0{i}', 'date': '2026-11-14', 'text': f'말씀 {i}'} for i in range(1, 5)],
           'tasks': [{'id': 'T01', 'title': '이거', 'status': 'done', 'from': ['R02'], 'outputs': ['O01'], 'note': '까닭', 'observations': [{'id': 'OBS01', 'at': '2026-11-14T10:00+09:00', 'text': '본 것'}]},
                     {'id': 'T02', 'title': '저것', 'status': 'review', 'from': ['R02', 'R03']}]}
    write(old)
    ok(build(jp, quiet=True) == 0, '옛 할 일 카드가 든 현황판도 만듦')
    n = {x['id']: x for x in payload()['nodes']}
    ok(n['T01']['k'] == 'done' and '까닭' in n['T01']['more'] and '본 것' in n['T01']['more'] and n['R03']['after'] == ['R02'] and n['T01']['after'] == ['R02'] and n['T02']['after'] == ['R03'] and n['T02']['mine'] and 'R02 · R03' in n['T02']['more'], '한 카드에 묶인 말씀은 차례대로 잇고, 카드는 그 뒤에 이어지며 적어 둔 글을 잃지 않음')
    ok(n['H01']['after'] == ['R01'] and {x['id'] for x in open_ends(list(n.values()))} == {'R04', 'T02'}, '화면 하나로 끝난 말씀은 끝으로, 아무것도 안 이어진 말씀은 안 끝난 곳으로 보임')
    # 흐름에 잇기
    write(d)
    new = add(jp, '# 말씀 < A03 @ 2026-12-20 11:00 ? 내일 정함 ~ 이어감: 앞 답이 여쭌 것에 답하심\n# 제목이 든 원문\n\n둘째 줄\n# 결과물 + docs/a_결과.md + docs/g\n# 되물음\n어느 쪽?\n# 말씀 = 새 실 ~ 새 일: 다른 결과물\n다른 말씀\n# 끝 ~ 확인하심: 됐다고 하심\n')
    x = load(jp)
    ok(new == ['R03', 'A05', 'R04', 'A06'] and x['requests'][2]['text'] == '# 제목이 든 원문\n\n둘째 줄' and x['requests'][2]['after'] == ['A03'], '말씀을 원문 그대로 잇고 번호를 붙임')
    ok(x['requests'][2]['wait'] == '내일 정함' and x['requests'][2]['outputs'] == ['O01', 'O03'] and x['steps'][4]['after'] == ['R03'] and 'after' not in x['requests'][3] and x['steps'][5]['after'] == ['R04'], '적지 않으면 바로 위에 이음 · 결과물 등록 · 새 실')
    ok(build(jp, quiet=True) == 0 and [n['id'] for n in open_ends(payload()['nodes'])] == ['A05'], '이은 뒤 다시 만들면 안 끝난 곳이 바로 보임')
    before = jp.read_bytes()
    for text, word, what in (('안녕', '시작해야', '종류 없이 쓰면 멈춤'), ('# 답변\n가', '어느 말씀', '이을 곳이 없으면 멈춤'), ('# 답변 < R99\n가', '없는 곳', '없는 곳이면 멈춤'),
                             ('# 답변 < R03\n가\n# 답변 < R03\n나\n# 되물음 < A05 A06\n다\n# 되물음 < A05 A06\n라', '서로 모두 이어짐', '답마다 물음을 모두 이으면 멈춤'),
                             ('# 결과물 < R03 + docs/없음.md', '결과물이 없음', '없는 파일이면 멈춤'), ('# 답변 R03\n가', '모르는 말', '꺾쇠를 빠뜨리면 멈춤'), ('# 말씀 = 또\n', '비었음', '빈 말씀이면 멈춤'),
                             ('# 안내 < R03\n줄인 글', '다시 쓰지 않는다', '답을 손으로 줄여 쓰면 멈춤'), ('# 준비 < R03\n줄인 글', '다시 쓰지 않는다', '준비도 손으로 쓰지 않음'), ('# 끝 < R03\n줄인 글', '적지 않음', '끝에 답을 줄여 적으면 멈춤'),
                             ('# 갈래 < R03 = 결론\n답의 한 부분', '말씀 속 글', '답의 모양대로 나누면 멈춤'), ('# 갈래 < R03 = 하나\n둘째 줄', '하나뿐', '부탁이 하나면 나누지 않음'), ('# 갈래 < R03 = 하나\n둘째 줄\n# 갈래 < R03 = 둘\n둘째 줄', '두 번', '같은 부탁을 두 번 나누지 않음')):
        ok(raises(lambda: add(jp, text), word) and jp.read_bytes() == before, what + '(아무것도 쓰지 않음)')
    add(jp, '# 말씀 = 셋째 ~ 새 일: 다른 목표\n또 다른 말씀')
    ok(raises(lambda: add(jp, '# 말씀\n또 다른 말씀'), '이미 R05'), '답을 기다리는 같은 말씀을 두 번 넣지 않음')
    # 새 말씀의 자리(R210): 판단 없이 · 판단과 꼴이 어긋나게 · 끝난 곳에는 잇지 않고, 까닭을 남긴다
    x = load(jp)['requests'][-1]
    ok(x.get('how') == 'new' and x.get('why') == '다른 목표' and next(n for n in flow_nodes(load(jp)) if n['id'] == x['id']).get('why') == '다른 목표', '자리 판단과 까닭을 남기고 카드에 넘김')
    done = next(z['id'] for z in load(jp)['steps'] if z['kind'] == 'done')
    for bad, want, why in [('# 말씀 = 넷째\n새 부탁', '자리 판단이 없음', '판단이 없으면 받지 않음(앞 답에 저절로 잇지 않음)'),
                           ('# 말씀 < R05 ~ 새 일: 다른 것\n새 부탁', '새 줄 맨 앞', '새 일은 앞 카드에 잇지 않음'),
                           ('# 말씀 < R05 = 넷째 ~ 새 일: 다른 것\n새 부탁', '새 줄 맨 앞', '새 일은 이름이 있어도 앞 카드에 잇지 않음'),
                           ('# 말씀 = 넷째 ~ 이어감: 그다음\n새 부탁', '실 이름(=)은 새 일에만', '이어감은 이어받는 카드 하나에'),
                           ('# 말씀 < R05 ~ 이어서: 그다음\n새 부탁', '자리 판단이 없음', '정해진 판단 말이 아니면 판단으로 치지 않음'),
                           (f'# 말씀 < {done} ~ 이어감: 그다음\n새 부탁', '끝 카드', '끝 카드에는 잇지 않음')]:
        ok(raises(lambda: add(jp, bad), want), why)
    try:
        add(jp, '# 말씀 = 넷째\n새 부탁')
    except ValueError as e:
        ok(PLACE_RULE.splitlines()[0] in str(e) and '열린 실' in str(e), '받지 않을 때 기준과 열린 실 목록을 함께 보임')
    ok([z for z in load(jp)['steps'] if z['kind'] == 'done'][-1].get('why') == '됐다고 하심', '끝에도 닫는 판단과 까닭을 남김')
    for bad, want, why in [('# 끝 < R05\n', '닫는 판단이 없음', '판단 없이는 닫지 않음'), ('# 끝 < R05 ~ 이어감: 그다음\n', '닫는 판단이 없음', '말씀의 판단 낱말로는 닫지 않음'),
                           ('# 그만 < R05 ~ 확인하심: 됐다\n', '닫는 판단이 없음', '그만은 그만두심으로만'), ('# 끝 < R05 ~ 답함: 답을 드림\n', '기다리는 곳', '답을 기다리는 말씀을 답함으로 닫지 않음'),
                           (f'# 끝 < {done} ~ 확인하심: 됐다\n', '열린 줄의 끝이 아님', '닫힌 곳을 또 닫지 않음')]:
        ok(raises(lambda: add(jp, bad), want), why)
    try:
        add(jp, '# 끝 < R05\n')
    except ValueError as e:
        ok(CLOSE_RULE.splitlines()[0] in str(e) and '열린 실' in str(e) and PLACE_RULE.splitlines()[0] not in str(e), '닫기를 받지 않을 때 닫기 기준과 열린 실을 보임')
    ok(CLOSE_RULE.splitlines()[0] in threads_text(load(jp)), '열린 실 목록에 닫기 기준도 함께')
    backs = next(n for n in flow_nodes(load(jp)) if n['id'] == done)['after']
    back = backs[0]
    ok(raises(lambda: add(jp, f'# 말씀 < {done} ~ 이어감: 고침\n고쳐 줘'), f'그 앞 카드({" ".join(backs)})'), '끝 카드에 이으려 하면 그 앞 카드를 알려 줌')
    ok('최근 닫힌 줄' in threads_text(load(jp)) and f'  {back}  ' in threads_text(load(jp)), '열린 실 목록에 최근 닫힌 줄과 다시 열 카드')
    j3 = pathlib.Path(jp).with_name('다시.json')
    shutil.copy(jp, j3)
    r = add(j3, f'# 말씀 < {back} ~ 이어감: 닫힌 줄의 결과를 고치심\n그 결과 고쳐 줘')[0]
    ok(r in [n['id'] for n in open_ends(flow_nodes(load(j3)))], '닫힌 줄의 결과를 고치는 말씀은 그 앞 카드에 이어 줄을 다시 연다')
    j3.unlink()
    j2 = pathlib.Path(jp).with_name('자리.json')
    shutil.copy(jp, j2)
    add(j2, '# 말씀 = 다섯 ~ 새 일: 왜? 다른 결과물 = 새 표 < 아님\n다섯째 부탁')
    ok(load(j2)['requests'][-1]['why'] == '왜? 다른 결과물 = 새 표 < 아님' and load(j2)['requests'][-1]['name'] == '다섯', '까닭 글 속의 ? = < 는 표시로 읽지 않음')
    ok(any(i == load(j2)['requests'][-1]['id'] and w == '답을 준비하는 중' for i, _, _, _, w in threads(load(j2))) and '「다섯」' in threads_text(load(j2)), '열린 실 목록에 실 이름과 기다리는 것')
    j2.unlink()
    # 드린 답은 글자 그대로 (R205)
    said = '## 결론부터\n\n- **안 됨.** 1번 `a_결과.md`\n\n남은 일\n\n1. 탭을 닫습니다\n\n정해 주실 것: 이름\n'
    ok(answer(jp, ['R05'], said) == ['A07'] and load(jp)['steps'][-1]['text'] == said.strip('\n') and load(jp)['steps'][-1]['kind'] == 'reply', '할 일 · 여쭙는 것 · 안내가 섞인 답도 글자 그대로 카드 하나')
    ok(answer(jp, ['R05'], '또') == [] and len(load(jp)['steps']) == 7, '이미 답한 말씀에는 또 넣지 않음')
    ok(append(jp, 'A07', '맡긴 일이 끝났습니다.') and load(jp)['steps'][-1]['text'] == said.strip('\n') + '\n\n---\n\n맡긴 일이 끝났습니다.' and not append(jp, 'A07', '맡긴 일이 끝났습니다.'), '이어서 드린 글은 같은 카드에 붙고, 두 훅이 함께 떠도 한 번만')
    answer(jp, ['R03'], '어제 정한 대로')
    x = load(jp)
    ok(x['steps'][-1]['after'] == ['A05'] and x['steps'][-1]['outputs'] == ['O01', 'O03'] and x['steps'][-1]['wait'] == '내일 정함' and not {'outputs', 'wait'} & set(x['requests'][2]), '질문 창 뒤에도 이어지고, 말씀에 적어 둔 결과물과 전구 글은 답변으로 옮겨짐')
    answer(jp, ['R04'], '끝낼 답')
    x = load(jp)
    ok(x['steps'][-1]['after'] == ['R04'] and next(s for s in x['steps'] if s['id'] == 'A06')['after'] == [x['steps'][-1]['id']], '미리 적은 「끝」 은 답변 뒤로 감')
    add(jp, '# 말씀 = 둘 ~ 새 일: 표와 보고서\n표를 고쳐줘. 그리고 보고서는  언제 돼?\n# 갈래 < R06 = 1. 표\n표를 고쳐줘\n# 갈래 < R06 = 2. 보고서\n보고서는 언제 돼?')
    two = '머리 글\n\n### **1. 표**\n고쳤습니다.\n\n### 2. 보고서:\n내일 됩니다.'
    ok(''.join(carve(two, ['1. 표', '2. 보고서'])) == two and len(carve(two, ['1. 표', '2. 보고서'])) == 2 and carve(two, ['2. 보고서', '1. 표']) == [two] and carve(two, ['1. 표', '없음']) == [two], '갈래는 자르기만 하고(이으면 원문), 제목줄이 안 맞으면 자르지 않음')
    ok(len(answer(jp, ['R06'], two)) == 2 and [s['after'] for s in load(jp)['steps'][-2:]] == [['R06'], ['R06']] and 'parts' not in load(jp)['requests'][-1], '부탁이 둘이면 부탁마다 카드')
    ok(veil('C:\\Users\\홍길동\\a 900101-' + '1234567 010-' + '1234-5678 a.b@c.com D:\\일\\b.md 2026-12-21') == 'C:\\Users\\(이름)\\a (번호 지움) (전화 지움) (메일 지움) D:\\일\\b.md 2026-12-21', '레포에 남으면 안 되는 것만 가림')
    # 대화 기록
    stamp = lambda m: f'2026-12-20T0{m // 60}:{m % 60:02d}:00.000Z'
    row = lambda m, kind, **more: json.dumps({'type': kind, 'timestamp': stamp(m), **more}, ensure_ascii=False, separators=(',', ':'))
    told = lambda m, i, text: row(m, 'assistant', message={'id': i, 'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': text}]})
    log = tmp / 'cfg' / 'projects' / 'p' / 's1.jsonl'
    log.parent.mkdir(parents=True)
    log.write_text('\n'.join([row(1, 'user', message={'content': '이거 해줘 [Image #1] <b>__DATA__</b>'}), row(2, 'assistant', message={'id': 'q', 'stop_reason': 'tool_use', 'content': [{'type': 'text', 'text': '찾아보겠습니다'}, {'type': 'tool_use', 'name': 'AskUserQuestion', 'input': {'questions': [{'question': '어느 쪽?', 'options': [{'label': '왼쪽', 'description': '빠름'}]}]}}]}),
                              row(2, 'user', message={'content': [{'type': 'tool_result', 'content': '답함'}]}, toolUseResult={'answers': {'어느 쪽?': '왼쪽'}}),
                              told(3, 'm1', said), row(4, 'user', message={'content': '<task-notification>끝</task-notification>'}), told(5, 'm2', '다 됐습니다.'),
                              row(6, 'user', message={'content': '<command-name>/goal</command-name><command-args>\n<pasted_content id="5">\n이렇게\n</pasted_content id="5">\n</command-args>'}), row(7, 'user', message={'content': [{'type': 'tool_result', 'content': 'x'}]}), told(8, 'm3', '둘째 답')]), encoding='utf-8')
    talk = Talk(log)
    ok([k for _, k, _ in talk.rows()] == ['say', 'ask', 'tell', 'tell', 'say', 'tell'] and talk.rows()[4][2] == '이렇게' and talk.asked() == '어느 쪽?\n- 왼쪽: 빠름', '대화 기록: 사람의 말씀 · 마지막에 드린 글 · 질문 창만')
    ok(talk.told(talk.rows()[0][0])[1] == said.strip('\n') + '\n\n---\n\n다 됐습니다.', '드린 답은 다음 말씀 앞까지 모두')
    write(d)
    for text, what in (('# 되물음 < R02\n지어낸 물음', '되물음'), ('# 답변 < R02\n줄인 답', '답변')):
        ok(raises(lambda: add(jp, text, talk), '대화 기록에서'), f'대화 기록이 있으면 {what}도 손으로 쓰지 않음')
    ok(add(jp, '# 말씀 = 새 ~ 새 일: 시험\n가\n# 되물음', talk) == ['R03', 'A05'] and load(jp)['steps'][-1]['text'] == '어느 쪽?\n- 왼쪽: 빠름', '여쭌 글은 대화 기록에서 그대로')
    ok(talk.picks() and talk.picks()[0][1:] == ('어느 쪽?', '왼쪽'), '대화 기록: 질문 창의 물음과 고르신 답을 짝으로')
    ok(raises(lambda: add(jp, '# 말씀 = 딴 ~ 새 일: 다른 것\n왼쪽', talk), '질문 창 「어느 쪽?」'), '질문 창에 고르신 답을 새 일로 떼어 놓지 않음')
    ok(raises(lambda: add(jp, '# 말씀 < R03 ~ 이어감: 앞 말씀\n왼쪽', talk), '질문 창'), '질문 창에 고르신 답을 물음 카드 밖에 잇지 않음')
    ok(add(jp, '# 말씀 < A05 ~ 이어감: 질문 창 「어느 쪽?」 에 고르신 답\n왼쪽', talk) == ['R04'], '질문 창에 고르신 답은 그 물음 카드 아래에')
    write(d)
    ok([(a, b) for a, b, _ in verbatim(jp, talk)] == [(['R01'], 'A01'), (['R02'], 'A03')], '줄여 쓴 옛 답을 원문으로 바꿈')
    x = load(jp)
    ok([(s['id'], s['kind'], s['after']) for s in x['steps']] == [('A01', 'reply', ['R01']), ('A03', 'reply', ['R02']), ('A04', 'done', ['A03'])] and x['requests'][1]['after'] == ['A01'] and x['steps'][0]['text'].startswith('## 결론부터') and x['steps'][1]['outputs'] == ['O01'] and build(jp, quiet=True) == 0, '나뉘었던 카드가 하나로 · 다음 말씀과 결과물 · 끝은 그대로 이어짐')
    # 훅: 잇기 → 답 → 저절로
    keep = {k: os.environ.get(k) for k in ('CLAUDE_CONFIG_DIR', 'CLAUDE_CODE_SESSION_ID')}
    try:
        os.environ.update(CLAUDE_CONFIG_DIR=str(tmp / 'cfg'), CLAUDE_CODE_SESSION_ID='s2')
        write(d)
        (tmp / 'say.txt').write_text('# 말씀 = 훅 ~ 새 일: 시험\n해줘', encoding='utf-8')

        def stop(text, session='s2'):
            was, sys.stdin = sys.stdin, io.TextIOWrapper(io.BytesIO(json.dumps({'session_id': session, 'last_assistant_message': text}).encode()))
            try:
                return cmd_answer()
            finally:
                sys.stdin = was
        with contextlib.redirect_stdout(io.StringIO()):
            got = cmd_add([str(jp), str(tmp / 'say.txt')])
        ok(got == 0 and json.loads(note_path('s2').read_text(encoding='utf-8'))['wait'][0][1] == 'R03', '말씀을 이으면 답할 차례라고 적어 둠')
        ok(stop(said, 's9') == 0 and len(load(jp)['steps']) == 4, '다른 대화의 답은 넣지 않음')
        ok(stop(said) == 0 and load(jp)['steps'][-1] == {**load(jp)['steps'][-1], 'kind': 'reply', 'text': said.strip('\n'), 'after': ['R03']} and check_one(jp) == [], '답이 끝나면 글자 그대로 이어지고 HTML 도 최신')
        ok(stop('더 됐습니다.') == 0 and load(jp)['steps'][-1]['text'].endswith('---\n\n더 됐습니다.') and len(load(jp)['steps']) == 5, '이어서 드린 글은 같은 카드에')
        log.with_name('s2.jsonl').write_text('\n'.join([told(1, 'old', '옛 답'), json.dumps({'type': 'assistant', 'timestamp': '2999-01-01T00:00:00Z', 'message': {'id': 'n', 'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': '훅 없이 드린 답'}]}}, separators=(',', ':'))]), encoding='utf-8')
        (tmp / 'say.txt').write_text('# 말씀 = 훅 없이 ~ 새 일: 시험\n또 해줘', encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_add([str(jp), str(tmp / 'say.txt')])
            (tmp / 'say.txt').write_text('# 말씀 < A06 ~ 이어감: 그다음 단계\n그다음', encoding='utf-8')
            cmd_add([str(jp), str(tmp / 'say.txt')])
        ok([(s['id'], s['text'], s['after']) for s in load(jp)['steps'][-1:]] == [('A06', '훅 없이 드린 답', ['R04'])] and load(jp)['requests'][-1]['after'] == ['A06'], '훅이 없던 답은 다음 말씀을 이을 때 대화 기록에서 옮김')
        jp.write_text('{', encoding='utf-8')
        with contextlib.redirect_stderr(io.StringIO()):
            ok(stop('답') == 0 and json.loads(note_path('s2').read_text(encoding='utf-8'))['wait'], '깨진 데이터여도 대화를 막지 않고, 못 옮긴 답은 쪽지에 남음')
    finally:
        for k, v in keep.items():
            os.environ.pop(k, None) if v is None else os.environ.update({k: v})
    # 사용자행동 (R207)
    todo = '먼저 글\n\n**대표님이 하실 일**\n\n1. 일반 **탭**을 엽니다.\n2. 아래를 실행해 「없음」이 나오는지 봅니다.\n\n```powershell\nif (a) { 1 }\n\n# 하실 일\n```\n\n3. 「없음」이면 두 줄을 실행하고 「이어서 해줘」라고 해 주세요.\n   붙임 줄\n\n   ```\n   cd D:\\a\n   ```\n```\nrun --x\n```\n\n안 되면 알려 주세요.\n\n4. 목록 밖\n\n## 대표님이 하실 일은 없습니다\n\n1. 아님'
    t = todos(todo)
    ok([x['no'] for x in t] == ['1.', '2.', '3.'] and [todo.split('\n')[a:b][0][:2] for a, b in (x['spot'] for x in t)] == ['1.', '2.', '3.'] and todo.split('\n')[t[2]['spot'][1] - 1] == '```', '하실 일 목록만 항목마다 떼고, 답에서의 자리를 적음')
    ok([x['acts'] for x in t] == [[{'todo': '일반 **탭**을 엽니다.'}], [{'todo': '아래를 실행해 「없음」이 나오는지 봅니다.', 'code': 'if (a) { 1 }\n\n# 하실 일'}], [{'code': 'cd D:\\a'}, {'code': 'run --x'}, {'say': '이어서 해줘'}]], '코드 칸마다 · 「…」라고 하는 것마다 행동 하나')
    ok(todos('## 하실 일\n- 확인 뒤 「됐어」라고 답해 주세요') == [{'no': '-', 'text': '확인 뒤 「됐어」라고 답해 주세요', 'spot': [1, 2], 'acts': [{'todo': '확인 뒤 「됐어」라고 답해 주세요'}, {'say': '됐어'}]}] and todos('남은 일\n\n1. 가') == todos('하실 일이 많습니다\n\n1. 가') == todos('```\n하실 일\n\n1. 가\n```') == [], '제목이 「하실 일」 일 때만')
    write(d)
    add(jp, '# 말씀 = 행동 ~ 새 일: 시험\n시작해줘')
    ok(answer(jp, ['R03'], todo) == ['A05'] and [(s['id'], s['kind'], s['after']) for s in load(jp)['steps'][4:]] == [('A05', 'reply', ['R03']), *((i, 'act', ['A05']) for i in ('A06', 'A07', 'A08'))] and load(jp)['steps'][4]['text'] == todo, '답은 한 장 그대로, 하실 일마다 사용자행동 줄')
    seen = lambda: {n['id']: n for n in flow_nodes(load(jp))}
    lit = lambda: [n['id'] for n in open_ends(flow_nodes(load(jp))) if n['k'] == 'act']
    ok(lit() == ['A06'] and unsaid(load(jp)) == [] and 'wait' not in seen()['A06'], '전구는 다음에 하실 일 하나에만')
    add(jp, '# 행동 < A06 = 그대로')
    ok(lit() == ['A07'], '하신 것을 적으면 전구가 다음으로 감')
    add(jp, '# 말씀 < A05 ~ 이어감: 하실 일을 하고 이어서 해 달라 하심\n이어서 해줘 [Image #1]')
    x = seen()
    ok(x['R04']['after'] == ['A08'] and x['R04'].get('hang') and x['A07']['wait'] == '하셨는지 눌러 주세요' and unsaid(load(jp)) == ['A07.1', 'A08.1', 'A08.2'], '해 달라는 대로 하신 말씀은 그 묶음의 마지막 행동 · 안 적힌 것을 알림')
    add(jp, '# 행동 < A07 = 다르게 함\nC:\\Users\\홍길동\\b 에서 실행\n# 행동 < A08.1 = 다르게\n`cd J:\\b`\n# 행동 < A08.2 = 안 함')
    x = seen()
    ok([a.get('did') for i in ('A06', 'A07', 'A08') for a in x[i]['acts']] == ['same', 'other', 'other', 'skip', None] and x['A07']['acts'][0]['note'] == 'C:\\Users\\(이름)\\b 에서 실행' and x['A08']['acts'][0]['note'] == '`cd J:\\b`' and unsaid(load(jp)) == [] and lit() == [], '실제로 하신 것을 적고 이름은 가림')
    before = jp.read_bytes()
    for text, what in (('# 행동 < A08.4 = 그대로', '없는 행동'), ('# 행동 < A05 = 그대로', '행동이 아닌 카드'), ('# 행동 < A08.1 = 했음', '모르는 결과'), ('# 행동 = 그대로', '이을 곳 없음')):
        ok(raises(lambda: add(jp, text), '꼴로') and jp.read_bytes() == before, what + ' 이면 멈춤(아무것도 쓰지 않음)')
    ok(append(jp, 'A05', '## 하실 일\n\n1. 새 일') and [s['id'] for s in load(jp)['steps'] if s['kind'] == 'act'] == ['A06', 'A07', 'A08', 'A09'] and load(jp)['steps'][5]['acts'][0]['did'] == 'same', '이어서 드린 글의 하실 일은 더하고, 적어 둔 것은 그대로')
    x = load(jp)
    x['steps'] = [s for s in x['steps'] if s['kind'] != 'act']
    x['requests'][3]['after'] = ['A05']
    write(x)
    with contextlib.redirect_stdout(io.StringIO()):
        ok(cmd_acts([str(jp), 'A05']) == 0 and cmd_acts([str(jp), 'A05']) == 0 and load(jp)['requests'][3]['after'] == ['A08'] and len([s for s in load(jp)['steps'] if s['kind'] == 'act']) == 4 and cmd_acts([str(jp), 'A01']) == 1, '옛 답에도 만들고, 두 번 해도 그대로')
    x['steps'].append({'id': 'A09', 'kind': 'act', 'text': '가', 'after': ['A05'], 'spot': [1], 'acts': [{'todo': '가', 'did': '함'}]})
    ok(any('행동(acts)' in e for e in validate(x)[0]), '깨진 행동은 검사가 잡음')
    # 말씀 분류
    write(d)
    said = tmp / 'docs' / SAYINGS[0]
    said.mkdir()
    book = said / SAYINGS[1]
    piece = {'from': 'R01', 'n': 1, 'text': '만들어 줘', 'bin': 'keep', 'by': 'AI', 'why': '', 'words': ['새는 말'], 'spot': 0}
    book.write_text(json.dumps({'pieces': [piece, {**piece, 'from': 'R99', 'n': 2}]}), encoding='utf-8')
    ok(build(jp, quiet=True) == 0 and check_one(jp) == [] and payload()['said'] == {'R01': [{'n': 1, 'text': '만들어 줘', 'bin': 'keep', 'by': 'AI'}]}, '나눈 말씀이 그 말씀의 카드에 들어감(현황판에 없는 말씀 · 새면 찾을 낱말은 싣지 않음)')
    book.write_text(json.dumps({'pieces': [{**piece, 'bin': 'own'}]}), encoding='utf-8')
    ok(any('옛것' in p for p in check_one(jp)), '칸을 고쳤는데 그대로면 「옛것」(반대 시험)')
    book.write_text('{', encoding='utf-8')
    ok(build(jp, quiet=True) == 1 and any('말씀 분류 기록' in p for p in check_one(jp)), '기록이 깨졌으면 만들지 않고 알림')
    shutil.rmtree(said)
    ok(build(jp, quiet=True) == 0 and 'said' not in payload(), '말씀 분류를 쓰지 않는 프로젝트의 카드에는 칸이 없음')
    # 새 프로젝트
    global BUNDLED
    packed, BUNDLED = BUNDLED, False  # 설치본에서 돌려도 시험용 엔진을 쓴다
    tool = tmp / SAYINGS_TOOL
    tool.parent.mkdir(parents=True)
    tool.write_text("import pathlib, sys\nd = pathlib.Path(sys.argv[3], 'materials', '말씀분류'); d.mkdir(parents=True)\n(d / '00_말씀분류.json').write_text('{}')\n", encoding='utf-8')
    cfg_new = {'require': [{'glob': '[0-9][0-9]*_*', 'board': 'materials/00_현황판.json'}]}
    with contextlib.redirect_stdout(io.StringIO()):
        made = cmd_init(tmp, cfg_new, ['27_새강의', '--name', '새강의'])
    first = (tmp / '27_새강의' / '새강의_00_프로젝트_현황판.html').read_text(encoding='utf-8')
    ok(made == 0 and '"nodes":[]' in first and '"said":{}' in first, '새 프로젝트는 빈 흐름과 말씀 분류로 시작')
    tool.write_text("raise SystemExit('고장')", encoding='utf-8')
    note = io.StringIO()
    with contextlib.redirect_stdout(note):
        made = cmd_init(tmp, cfg_new, ['28_새강의', '--name', '새강의'])
    ok(made == 0 and '고장' in note.getvalue(), '말씀 분류를 시작하지 못해도 현황판은 만들고 알림')
    BUNDLED = packed
    # 따로 쓸 파일
    with contextlib.redirect_stdout(io.StringIO()):
        cut = cmd_split([str(jp), 'H01', '--out', str(tmp / 'cut' / '지침.html')])
        kept = cmd_split([str(jp), 'H01', '--out', str(page)])
        try:
            tab_source(tmp, {'id': 'H09', 'source': '../밖.html'})
            fenced = False
        except ValueError:
            fenced = tab_source(tmp, {'id': 'H09', 'source': 'docs/안.html'}).name == '안.html'
        broken, nowhere = tmp / 'docs' / 'b.json', tmp / 'docs' / 'c.json'
        broken.write_text(json.dumps({**d, 'project': {}}), encoding='utf-8')
        nowhere.write_text(json.dumps({k: v for k, v in d.items() if k != 'out'}), encoding='utf-8')
        stops = [cmd_split([str(jp), 'H01', '--out']), cmd_split([str(nowhere), 'H01']), cmd_split([str(broken), 'H01', '--out', str(tmp / 'x.html')])]
    ok(fenced, '레포 밖의 파일은 현황판에 넣지 않음')
    ok(stops == [2, 2, 1] and not (tmp / 'x.html').exists(), '꺼낼 자리가 없거나 데이터에 잘못이 있으면 꺼내지 않음')
    ok(cut == 0 and '<base href="../docs/g/">' in (tmp / 'cut' / '지침.html').read_text(encoding='utf-8') and kept == 1 and check_one(jp) == [], '현황판 안의 HTML 을 따로 꺼내고, 현황판에는 덮어쓰지 않음')
    d = {**d, 'outputs': [], 'tabs': [], 'steps': [{**x, 'outputs': []} for x in d['steps']]}
    # 받지 않은 프로젝트(sparse-checkout)의 현황판은 건너뛰고, 받았는데 없어진 것은 계속 잡는다
    (tmp / 'p3').mkdir()
    (tmp / 'p3' / '00_현황판.json').write_text('{}', encoding='utf-8')
    ent = [('S', 'p1/00_현황판.json'), ('H', 'p2/00_현황판.json'), ('S', 'p3/00_현황판.json')]
    got = pick_boards(tmp, ent, not_received(tmp, ent, True, in_rules=set(), same=True))
    ok(not_received(tmp, ent, True, in_rules=set(), same=True) == {'p1/00_현황판.json'}, '건너뛰는 것은 받지 않음 표시가 있고 디스크에 없는 것 하나뿐')
    ok(not_received(tmp, ent, True, in_rules=set(), same=False) == set(), 'git 이 이 폴더의 저장소를 보는 것이 아니면 아무것도 건너뛰지 않음')
    cfgs = {'require': [{'glob': '[0-9][0-9]*_*', 'board': 'm/00_현황판.json'}, {'glob': '.', 'board': 'docs/00_현황판.json', 'watch': ['scripts', 'AGENTS.md']}]}
    ok(board_scopes(cfgs, '26_가/m/00_현황판.json') == [('26_가', ['26_가/'])] and board_scopes(cfgs, 'docs/00_현황판.json') == [('레포 전체', ['scripts', 'AGENTS.md'])]
       and board_scopes(cfgs, 'x/26_가/m/00_현황판.json') == [] and board_scopes(cfgs, 'ab/m/00_현황판.json') == [],
       '현황판 경로와 설정으로 프로젝트 범위를 정함 — 무늬에 안 맞는 폴더 · 한 층 더 깊은 폴더는 아님')
    g1 = {'26_가/m/00_현황판.json'}
    ok(unreceived_changed(tmp, cfgs, g1, [('??', '26_가/메모.txt')], in_rules=set()) == [], '받지 않는 자리에 남은 새 파일은 넘어감')
    ok(len(unreceived_changed(tmp, cfgs, g1, [('??', '26_가/s/첫파일.txt')], in_rules={'26_가/s/첫파일.txt'})) == 1, '받는 자리의 새 파일은 알림(그 프로젝트의 현황판 없이 고침)')
    ok(len(unreceived_changed(tmp, cfgs, g1, [(' M', '26_가/s/a.txt')], in_rules=set())) == 1 and len(unreceived_changed(tmp, cfgs, g1, [('D ', '26_가/s/a.txt')], in_rules=set())) == 1,
       'git 이 아는 파일을 고치거나 지운 것은 알림')
    ok(unreceived_changed(tmp, cfgs, g1, [(' M', '27_나/s/a.txt'), (' M', 'scripts/a.py')], in_rules=set()) == [], '다른 프로젝트 · 공통 폴더에서 바뀐 것은 그 현황판과 무관')
    ok(len(unreceived_changed(tmp, cfgs, {'docs/00_현황판.json'}, [(' M', 'scripts/a.py')], in_rules=set())) == 1
       and unreceived_changed(tmp, cfgs, {'docs/00_현황판.json'}, [(' M', '26_가/s/a.txt')], in_rules=set()) == [], '레포 전체 현황판을 받지 않았으면 그 감시 폴더(scripts 등)에서 바뀐 것을 알림')
    ok(len(unreceived_changed(tmp / '없는폴더', cfgs, g1, [('??', '26_가/메모.txt')])) == 1, 'sparse 규칙을 물을 수 없으면 새 파일도 알림(막는 쪽)')
    for wdot in ([''], ['.'], ['./']):
        cdot = {'require': [{'glob': 'p7', 'board': 'm/00_현황판.json', 'watch': wdot}]}
        ok(board_scopes(cdot, 'p7/m/00_현황판.json') == [('p7', ['p7/'])] and len(unreceived_changed(tmp, cdot, {'p7/m/00_현황판.json'}, [(' M', 'p7/s/a')], in_rules=set())) == 1,
           f'감시 경로가 {wdot!r}(프로젝트 전체)이면 프로젝트 폴더 자체가 범위')
    cfgn = {'require': [{'glob': 'p7/', 'board': './m/00_현황판.json', 'watch': ['./s/']}]}
    ok(cfg_path('a' + chr(92) + 'b') == ('a/b' if os.sep == chr(92) else 'a' + chr(92) + 'b') and cfg_path('./a//b/') == 'a/b', '설정 경로: 역슬래시는 Windows 에서만 구분자로 봄 · 「./」 와 끝 슬래시는 뗌')
    cdd = {'require': [{'glob': 'p7', 'board': 'm/00_현황판.json', 'watch': ['s/../s', 'x/y/..']}]}
    ok(cfg_path('s/../s') == 's' and board_scopes(cdd, 'p7/m/00_현황판.json') == [('p7', ['p7/s', 'p7/x'])]
       and len(unreceived_changed(tmp, cdd, {'p7/m/00_현황판.json'}, [(' M', 'p7/s/a')], in_rules=set())) == 1, '설정 경로에 「..」 를 섞어 써도 같은 폴더로 풀어 변경을 잡음')
    cup = {'require': [{'glob': 'p7', 'board': 'm/00_현황판.json', 'watch': ['..', '../..', '../p7/s']}]}
    ok(board_scopes(cup, 'p7/m/00_현황판.json') == [('p7', ['', '', 'p7/s'])]
       and len(unreceived_changed(tmp, cup, {'p7/m/00_현황판.json'}, [(' M', 'p7/s/a')], in_rules=set())) == 1, '감시 경로가 레포 맨 위나 그 밖을 가리키면 레포 전체로 봄(변경을 놓치지 않음)')
    ok(board_scopes(cfgn, 'p7/m/00_현황판.json') == [('p7', ['p7/s'])], '설정의 경로를 「./m/…」 · 「p7/」 처럼 써도 같은 프로젝트로 알아봄')
    ok(in_scope('scripts/a.py', 'scripts') and in_scope('scripts', 'scripts') and not in_scope('scripts-demo/a.py', 'scripts')
       and in_scope('26_가/x', '26_가/') and not in_scope('26_가2/x', '26_가/') and in_scope('아무/것', ''), '범위 판정: 이름 앞부분만 같은 다른 폴더(scripts-demo)는 아님')
    ok(unreceived_changed(tmp, cfgs, {'docs/00_현황판.json'}, [(' M', 'scripts-demo/a.py')], in_rules=set()) == [], '레포 전체 현황판의 감시 폴더와 이름 앞부분만 같은 폴더는 무관')
    ok(len(unreceived_changed(tmp, cfgs, g1, [('??', '26_가/' + chr(0xFFFD) + '.txt')], in_rules=set())) == 1, 'UTF-8 로 읽지 못한 이름의 새 파일은 알 수 없음으로 보고 알림(막는 쪽)')
    ok((tmp / 'p1' / '00_현황판.json').resolve() not in got, '받지 않은 프로젝트의 현황판은 건너뜀(작업공간에서 커밋이 막히지 않게)')
    ok((tmp / 'p2' / '00_현황판.json').resolve() in got, '받은 프로젝트인데 없어진 현황판은 남겨서 잡음(반대 시험)')
    ok((tmp / 'p3' / '00_현황판.json').resolve() in got, '받지 않음 표시가 있어도 파일이 있으면 봄')
    ok(not_received(tmp, ent, False, in_rules=set(), same=True) == set(), '전체를 받은 저장소에서는 받지 않음 표시가 있어도 건너뛰지 않음(손으로 붙인 표시)')
    ok(not_received(tmp, ent, True, in_rules={'p1/00_현황판.json'}, same=True) == set(), '지금의 sparse 규칙이 받는다고 하는 경로는 표시가 있어도 건너뛰지 않음')
    # 없는 폴더에서는 git 명령이 반드시 실패한다 — 규칙을 물을 수 없을 때의 동작
    nowhere = tmp / '없는폴더'
    ok(in_sparse_rules(nowhere, ['p1/00_현황판.json']) is None and not_received(nowhere, ent, True, same=True) == set() and not same_worktree(nowhere),
       'sparse 규칙을 물을 수 없으면(git 실패) 아무것도 건너뛰지 않음')
    ok(any('읽지 못함' in p for p in check_one(tmp / 'p2' / '00_현황판.json')), '없어진 현황판은 「읽지 못함」')
    ok(absent(tmp / '없는폴더' / 'x') and absent(tmp / 'p3' / '00_현황판.json' / 'x') and not absent(tmp / 'p3'), '「없다」 판정: 없는 경로 · 파일 아래 경로는 없음, 있는 폴더는 있음')
    out_of_repo = pathlib.Path(tempfile.gettempdir()).resolve() / '레포밖' / 'x.json'
    ok(shown(tmp, tmp / 'p3' / 'a.json') == 'p3/a.json' and shown(tmp, out_of_repo) == str(out_of_repo), '알림에 쓸 경로: 레포 밖 경로도 예외 없이 그대로 보임')
    (tmp / 'p6').mkdir()
    try:
        os.symlink('없는곳', tmp / 'p6' / '00_현황판.json')
        ok(not absent(tmp / 'p6' / '00_현황판.json') and not_received(tmp, [('S', 'p6/00_현황판.json')], True, in_rules=set(), same=True) == set(), '끊어진 링크가 남아 있으면 없는 것으로 치지 않음')
    except OSError:
        print('건너뜀 끊어진 링크 시험(이 PC 는 링크를 만들 권한이 없음)')
    (tmp / 'q').mkdir()
    jq = tmp / 'q' / '00_현황판.json'
    jq.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
    hq = tmp / 'q' / '시험_00_프로젝트_현황판.html'
    ok(any('HTML 없음' in p for p in check_one(jq)), 'HTML 을 아직 안 만들었으면 「HTML 없음」')
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        build(jq, quiet=True)
    hq.unlink()
    hq.mkdir()
    ok(any('읽지 못함' in p for p in check_one(jq)), 'HTML 을 읽을 수 없으면 예외로 끝나지 않고 문제로 돌려줌(훅이 막을 수 있게)')
    # 진짜 git 저장소 + 진짜 sparse-checkout 으로: 표시 읽기 · boards() · --check · --hook 의 종료 코드까지 (교차 검토 R01)
    rp = pathlib.Path(tempfile.mkdtemp()).resolve()
    dirs.append(rp)
    genv = dict(os.environ)  # cmd_selftest 가 물려받은 GIT_* 를 모두 떼고 빈 전역 설정을 걸어 둔 환경 그대로

    def gp(*a):
        """시험용 저장소에서만 git 을 돌린다 — (종료 코드, 표준 출력). 바깥의 훅 · 서명 설정도 쓰지 않는다."""
        try:
            r = subprocess.run(['git', '-C', str(rp), '-c', 'user.name=t', '-c', 'user.email=t@example.org', '-c', 'core.autocrlf=false',
                                '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=' + str(rp / '.no-hooks'), *a],
                               capture_output=True, timeout=60, env=genv)
        except Exception as e:  # noqa: BLE001
            print(f'알림 git {" ".join(a[:2])}: {e}')
            return 1, ''
        if r.returncode:
            print(f'알림 git {" ".join(a[:2])}: ' + r.stderr.decode('utf-8', 'replace').strip()[:300])
        return r.returncode, r.stdout.decode('utf-8', 'replace')

    def g(*a):
        return gp(*a)[0]

    def put(nm, data=None):
        (rp / nm).mkdir(exist_ok=True)
        (rp / nm / '00_현황판.json').write_text(json.dumps(data or d, ensure_ascii=False), encoding='utf-8')

    def make(nm):
        put(nm)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return build(rp / nm / '00_현황판.json', quiet=True) == 0

    def rc(kind, cfg=None):
        """--check · --hook 을 조용히 돌려 종료 코드만 받는다(일부러 실패시키는 줄이 시험 출력에 섞이지 않게)."""
        old = sys.stdin
        sys.stdin = io.StringIO(json.dumps({'tool_name': 'Bash', 'tool_input': {'command': 'git commit -m x'}}))
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return cmd_hook(rp, cfg or {}) if kind == 'hook' else cmd_check(rp, cfg or {}, [])
        finally:
            sys.stdin = old
    names = ('가 나', 'p2', 'p4')
    made = g('init', '-q', '--template=') == 0  # 빈 틀로 — 사용자의 git 틀(훅 링크 등)을 시험용 저장소에 들이지 않는다
    where = gp('rev-parse', '--absolute-git-dir')[1].strip()
    top = gp('rev-parse', '--show-toplevel')[1].strip()
    made = made and bool(where) and pathlib.Path(where).resolve() == rp / '.git' and bool(top) and pathlib.Path(top).resolve() == rp
    ok(made, '시험용 git 저장소가 임시 폴더 안에 만들어짐(저장소 폴더와 작업 폴더가 정확히 그 폴더 — 실제 저장소를 건드리지 않음)')
    ok(same_worktree(rp), 'git 이 보는 작업 폴더가 정확히 이 폴더임을 확인함')
    other = pathlib.Path(tempfile.mkdtemp()).resolve()
    dirs.append(other)

    def go(*a):
        # 다른 저장소(other)에서 git 을 돌린다
        return subprocess.run(['git', '-C', str(other), '-c', 'user.name=t', '-c', 'user.email=t@example.org', '-c', 'core.autocrlf=false',
                               '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=' + str(other / '.no-hooks'), *a],
                              capture_output=True, timeout=60, env=genv).returncode == 0
    # 다른 저장소: zz 의 현황판을 받지 않는(S) 일부만 받는 저장소 — 그 표시가 이 폴더(rp)에 적용되면 안 된다
    (other / 'zz').mkdir()
    (other / 'keep').mkdir()
    (other / 'zz' / '00_현황판.json').write_text('{}', encoding='utf-8')
    (other / 'keep' / 'a.txt').write_text('a', encoding='utf-8')
    made_other = go('init', '-q', '--template=') and go('add', '-A') and go('commit', '-q', '-m', 'x') and go('sparse-checkout', 'set', '--cone', 'keep')

    @contextlib.contextmanager
    def foreign(**env):
        # 다른 저장소 · 색인을 가리키는 환경 변수를 물려받은 상황
        for k, v in env.items():
            os.environ[k] = str(v)
        try:
            yield
        finally:
            for k in env:
                del os.environ[k]
    with foreign(GIT_DIR=other / '.git', GIT_WORK_TREE=other):
        ok(made_other and not same_worktree(rp), '물려받은 GIT_DIR · GIT_WORK_TREE 가 다른 저장소를 가리키면 이 폴더의 저장소가 아니라고 봄')
    with foreign(GIT_DIR=other / '.git'):
        ent2 = git_boards(rp)
        ok(('S', 'zz/00_현황판.json') in ent2 and sparse_on(rp) and not_received(rp, ent2, True, same=True) == {'zz/00_현황판.json'},
           '(시험 조건) GIT_DIR 만 다른 저장소를 가리키면 git 은 그 저장소의 색인 · 받기 규칙으로 답함 — 확인 없이는 그 표시가 이 폴더에 적용됨')
        ok(not same_worktree(rp) and not_received(rp, ent2, True) == set(), '그때 「이 폴더의 저장소」 가 아니라고 보고 아무것도 건너뛰지 않음')
    for var, val in (('GIT_INDEX_FILE', other / '.git' / 'index'), ('GIT_COMMON_DIR', other / '.git'), ('GIT_OBJECT_DIRECTORY', other / '.git' / 'objects'),
                     ('GIT_CONFIG_GLOBAL', other / 'x'), ('GIT_CONFIG_COUNT', '0'), ('GIT_DIR', rp / '.git'), ('GIT_TRACE', '0'), ('GIT_ALGUNA_NUEVA', '1')):
        with foreign(**{var: val}):
            ok(redirecting_env() == [var] and not same_worktree(rp), f'물려받은 {var} 가 있으면 「받지 않음」 예외를 쓰지 않음(변수를 하나씩 따지지 않고 통째로 닫음)')
    kept_ok = SELFTEST_ENV_OK
    globals()['SELFTEST_ENV_OK'] = frozenset()
    try:
        ok(redirecting_env() == ['GIT_CONFIG_NOSYSTEM'] and not same_worktree(rp), '시스템 설정을 끄는 변수(GIT_CONFIG_NOSYSTEM)도 평소에는 예외를 끔(자체 시험만 스스로 넣은 것을 봐줌)')
    finally:
        globals()['SELFTEST_ENV_OK'] = kept_ok
    with foreign(GIT_EDITOR='true', GIT_PAGER='cat', GIT_TERMINAL_PROMPT='0', GIT_AUTHOR_NAME='t'):
        ok(redirecting_env() == [] and same_worktree(rp), 'git 이 읽는 곳을 바꾸지 않는 변수(GIT_EDITOR 등)는 있어도 됨')
    with foreign(git_lower_x='1'):
        ok(redirecting_env() == (['GIT_LOWER_X'] if os.name == 'nt' else []), '소문자 이름(git_x)은 Windows 에서만 같은 변수로 봄')
    (rp / '하위').mkdir()
    ok(not same_worktree(rp / '하위') and not same_worktree(other / 'keep'), '저장소 안의 하위 폴더는 「맨 위」 가 아니므로 거짓')
    (rp / '하위').rmdir()
    # p7: 현황판은 m/ 에, 다른 git 파일은 s/ 에 — 뒤에서 s/ 만 받아 「일부만 받은 프로젝트」 를 만든다
    (rp / 'p7' / 'm').mkdir(parents=True)
    (rp / 'p7' / 's').mkdir()
    (rp / 'p7' / 'm' / '00_현황판.json').write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
    (rp / 'p7' / 's' / 'a.txt').write_text('a', encoding='utf-8')
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        made = made and build(rp / 'p7' / 'm' / '00_현황판.json', quiet=True) == 0
    made = made and all(make(nm) for nm in names) and g('add', '-A') == 0 and g('commit', '-q', '-m', 'x') == 0
    ok(made, '시험용 저장소에 현황판 넷을 넣음(한글 · 빈칸 이름 하나, 하위 폴더에 둔 것 하나)')
    if made:
        b7 = (rp / 'p7' / 'm' / '00_현황판.json').resolve()
        full = sorted([(rp / nm / '00_현황판.json').resolve() for nm in names] + [b7])  # p2 · p4 · p7/m · 가 나 차례
        ok(not sparse_on(rp) and boards(rp, {}) == full and rc('check') == 0 and rc('hook') == 0, '전체를 받은 저장소: 현황판 넷을 모두 보고 통과')
        # 아직 git 에 안 넣은 새 현황판도 본다
        fresh = make('p5') and check_one(rp / 'p5' / '00_현황판.json') == []
        d2 = json.loads(json.dumps(d))
        d2['steps'][1]['text'] = '고침'
        put('p5', d2)
        ok(fresh and ('?', 'p5/00_현황판.json') in git_boards(rp) and any('옛것' in p for p in check_one(rp / 'p5' / '00_현황판.json')) and rc('check') == 1 and rc('hook') == 2,
           '아직 git 에 안 넣은 새 현황판도 봄 — 만든 직후는 최신, 데이터만 고치면 「옛것」 으로 --check 1 · --hook 2')
        for f in list((rp / 'p5').iterdir()):
            f.unlink()
        (rp / 'p5').rmdir()
        keep = (rp / '가 나' / '00_현황판.json').read_bytes()
        flagged = g('update-index', '--skip-worktree', '가 나/00_현황판.json') == 0
        (rp / '가 나' / '00_현황판.json').unlink()
        ok(flagged and ('S', '가 나/00_현황판.json') in git_boards(rp) and boards(rp, {}) == full and rc('check') == 1 and rc('hook') == 2,
           '전체를 받은 저장소: 손으로 받지 않음 표시를 붙여 지운 현황판도 잡음(--check 1 · --hook 2)')
        (rp / '가 나' / '00_현황판.json').write_bytes(keep)
        g('update-index', '--no-skip-worktree', '가 나/00_현황판.json')
        g('update-index', '-q', '--refresh')  # 다시 쓴 파일을 「바뀜」 으로 보면 sparse-checkout 이 그 파일을 남긴다
        sp = g('sparse-checkout', 'set', '--cone', 'p2', 'p4', 'p7/s') == 0 and not (rp / '가 나' / '00_현황판.json').exists() and not b7.exists()
        ok(sp and sparse_on(rp), '시험용 저장소를 일부만 받게 바꿈(sparse-checkout — p2 · p4 와 p7 의 s 폴더만)')
        if sp:
            gb = git_boards(rp)
            ok(('S', '가 나/00_현황판.json') in gb and ('S', 'p7/m/00_현황판.json') in gb and ('H', 'p2/00_현황판.json') in gb and len(gb) == 4,
               'git 의 표시를 읽음 — 받지 않은 것 S · 받은 것 H, 한글 · 빈칸 이름 그대로')
            ok(boards(rp, {}) == full[:2] and full[-1].parent.name == '가 나', '받지 않은 현황판만 빠짐')
            ok(rc('check') == 0 and rc('hook') == 0, '받지 않은 프로젝트만 없을 때: --check 0 · --hook 0(커밋을 막지 않음)')
            ok(g('config', '--worktree', 'core.sparseCheckout', '1') == 0 and sparse_on(rp) and g('config', '--worktree', 'core.sparseCheckout', 'true') == 0,
               '일부만 받는 작업공간 설정이 「1」 로 작성돼 있어도 알아봄')
            # 받는 프로젝트의 현황판에 손으로 받지 않음 표시를 붙여 지워도 잡는다(지금의 sparse 규칙이 받는 경로)
            keep2 = (rp / 'p2' / '00_현황판.json').read_bytes()
            flagged = g('update-index', '--skip-worktree', 'p2/00_현황판.json') == 0
            (rp / 'p2' / '00_현황판.json').unlink()
            ok(flagged and ('S', 'p2/00_현황판.json') in git_boards(rp) and full[0] in boards(rp, {}) and rc('check') == 1 and rc('hook') == 2,
               '받는 프로젝트의 현황판은 손으로 표시를 붙여 지워도 잡음(--check 1 · --hook 2)')
            (rp / 'p2' / '00_현황판.json').write_bytes(keep2)
            g('update-index', '--no-skip-worktree', 'p2/00_현황판.json')
            g('update-index', '-q', '--refresh')
            ok(rc('check') == 0 and rc('hook') == 0, '표시를 떼고 파일을 되돌리면 다시 통과')
            # 받지 않은 프로젝트에 폴더와 새 파일만 남은 경우: 「현황판 없음」 으로 알리지도 막지도 않는다. 현황판이 아예 없는 프로젝트는 계속 잡는다
            cfgq = {'require': [{'glob': '*', 'board': '00_현황판.json'}]}
            (rp / '가 나').mkdir()
            (rp / '가 나' / '메모.txt').write_text('x', encoding='utf-8')

            def status_text(cfg=cfgq, brief=False):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                    cmd_status(rp, cfg, brief)
                return buf.getvalue()
            with foreign(GIT_DIR=other / ".git", GIT_WORK_TREE=other):
                ok(not_received(rp, gb, True) == set(), '다른 저장소를 가리키는 환경 변수를 물려받으면 「받지 않음」 예외를 쓰지 않음(다른 작업공간의 표시를 이 폴더에 적용하지 않음)')
            ok(not_received(rp, gb, True) == {'가 나/00_현황판.json', 'p7/m/00_현황판.json'}, '보통 환경에서는 받지 않은 현황판 둘을 알아봄')
            seen_memo = any(x.endswith('메모.txt') for x in git_paths(rp, ['status', '--porcelain', '-z', '--untracked-files=all']))
            ok(seen_memo and rc('hook', cfgq) == 0 and '현황판 없음: 가 나' not in status_text(),
               '받지 않은 프로젝트에 폴더와 새 파일만 남았을 때(git 이 그 새 파일을 바뀐 것으로 봄): --hook 0 · --status 가 「현황판 없음」 으로 알리지 않음')
            (rp / 'p9').mkdir()
            (rp / 'p9' / '새글.txt').write_text('x', encoding='utf-8')
            ok(rc('hook', cfgq) == 2 and '현황판 없음: p9' in status_text(), '현황판이 아예 없는 프로젝트에 바뀐 파일이 있으면: --hook 2 · --status 가 알림(반대 시험)')
            (rp / 'p9' / '새글.txt').unlink()
            (rp / 'p9').rmdir()
            (rp / '가 나' / '메모.txt').unlink()
            (rp / '가 나').rmdir()
            # 일부만 받은 프로젝트(p7: s/ 만 받고 현황판이 든 m/ 은 받지 않음). 프로젝트의 범위는 설정으로 정한다(cfg7)
            cfg7 = {'require': [{'glob': 'p7', 'board': 'm/00_현황판.json'}]}
            ok(rc('hook', cfg7) == 0 and '손볼 것 0개' in status_text(cfg7, True), '일부만 받은 프로젝트: 고친 것이 없으면 --hook 0 · --status 는 손볼 것 0개')
            (rp / 'p7' / 's' / 'a.txt').write_text('b', encoding='utf-8')
            ok(rc('hook', cfg7) == 2 and 'p7: 문제' in status_text(cfg7, True), '그 프로젝트의 git 파일을 고치면 현황판 없이는 --hook 2 · --status 도 알림')
            ok(rc('hook') == 0, '같은 변경이라도 설정에 없는 프로젝트면 고치기 전과 같이 「바뀐 파일」 검사를 하지 않음(현황판이 옛것인지만 봄)')
            (rp / 'p7' / 's' / 'a.txt').write_text('a', encoding='utf-8')
            g('update-index', '-q', '--refresh')
            ok(rc('hook', cfg7) == 0 and '손볼 것 0개' in status_text(cfg7, True), '되돌리면 다시 --hook 0 · --status 는 손볼 것 0개')
            (rp / 'p7' / 's' / '새파일.txt').write_text('x', encoding='utf-8')
            ok(rc('hook', cfg7) == 2, '받는 자리(p7/s)에 새 파일만 더해도 현황판 없이는 --hook 2')
            (rp / 'p7' / 's' / '새파일.txt').unlink()
            (rp / 'p7' / 'x').mkdir()
            (rp / 'p7' / 'x' / '메모.txt').write_text('x', encoding='utf-8')
            ok(rc('hook', cfg7) == 0, '받지 않는 자리(p7/x)에 남은 새 파일은 막지 않음')
            cfgb = {'require': [{'glob': 'p7', 'board': 'm/../m/00_현황판.json'}]}
            ok(rc('hook', cfgb) == 0 and '손볼 것 0개' in status_text(cfgb, True), '설정의 현황판 경로에 「..」 를 섞어 써도 같은 현황판으로 알아봄(--hook 0 · --status 손볼 것 0개)')
            shutil.rmtree(rp / 'p7')
            ok(rc('hook', cfg7) == 2, '그 프로젝트 폴더를 통째로 지워도(git 파일 삭제) --hook 2 — 폴더가 디스크에 없어도 잡음')
            ok(g('checkout', '--', 'p7/s/a.txt') == 0 and rc('hook', cfg7) == 0, '되살리면 다시 --hook 0')
            ok(g('rm', '-q', 'p7/s/a.txt') == 0 and rc('hook', cfg7) == 2, '마지막으로 받은 git 파일을 지워 올려도(삭제 스테이징) --hook 2')
            ok(g('reset', '-q', 'HEAD', '--', 'p7/s/a.txt') == 0 and g('checkout', '--', 'p7/s/a.txt') == 0 and rc('hook', cfg7) == 0, '되돌리면 다시 --hook 0')
            (rp / 'p4' / '00_현황판.json').unlink()
            ok(rc('check') == 1 and rc('hook') == 2, '받은 프로젝트의 현황판이 없어지면: --check 1 · --hook 2(반대 시험)')
    print('실패 ' + str(len(fails)) if fails else '자체 시험 통과')
    return 1 if fails else 0


def main(argv):
    if not argv:
        print(__doc__); return 2
    if argv[0] == '--selftest':
        return cmd_selftest()
    root = repo_root(pathlib.Path.cwd())
    if os.environ.get('CLAUDE_PROJECT_DIR') and pathlib.Path(os.environ['CLAUDE_PROJECT_DIR']).is_dir():
        root = repo_root(os.environ['CLAUDE_PROJECT_DIR'])
    if argv[0] == '--hook':
        return cmd_hook(root)
    if argv[0] == '--add':
        return cmd_add(argv[1:])
    if argv[0] == '--answer':
        return cmd_answer()
    if argv[0] == '--acts':
        return cmd_acts(argv[1:])
    if argv[0] == '--threads':
        return cmd_threads(argv[1:])
    if argv[0] == '--verbatim':
        return cmd_verbatim(argv[1:])
    if argv[0] == '--split':
        return cmd_split(argv[1:])
    try:
        cfg = load_config(root)
    except (OSError, ValueError) as e:
        print(f'오류: 현황판 설정을 읽지 못함 — {e}', file=sys.stderr)
        return 1
    if argv[0] == '--status':
        return cmd_status(root, cfg, '--brief' in argv)
    if argv[0] == '--check':
        return cmd_check(root, cfg, argv[1:])
    if argv[0] == '--init':
        return cmd_init(root, cfg, argv[1:])
    if argv[0].startswith('--'):
        print(__doc__); return 2
    return build(argv[0])


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')
        except Exception:  # noqa: BLE001
            pass
    sys.exit(main(sys.argv[1:]))
