#!/usr/bin/env python3
"""격리 집필 — 듣기 모드에서 상세 인터뷰 없이 바로 글짓기로 갈 때, 글은 메인이 아니라 격리된 AI 가 쓴다 (엔진 1.16.0).

까닭: 메인 대화는 취향 · 진화 · 교훈 · 지적받은 이력까지 모두 들고 있다. 그 상태로 글을 지으면 사용자가 원하지 않는
느낌 · 말투 · 낱말이 배어 나온다. 그래서 글을 잘게 나누고, 조각마다 그 조각에 꼭 필요한 정보만 준 새 AI 에게 맡긴 뒤 합친다.

메인이 하는 일: 단위 나누기 · 사실 추리기 · 합치기(사실 · 겹침 · 길이만 고침). 글을 짓거나 새로 쓰지 않는다.
집필자(격리 AI): 지침 · 스킬 · 훅 · 기억 · 연결 도구 없이 켜고(claude --safe-mode + 한 줄짜리 시스템 안내), Orca /orchestration 으로
지시문 하나를 받아 글 하나를 돌려준 뒤 닫는다. 앞 단위를 쓴 대화를 다음 단위에 다시 쓰지 않는다.

파일(작업폴더 materials/격리집필/ 안):
  00_집필단위.json   메인이 쓰는 계획(아래 꼴). 이 파일에 적은 글자만 집필자에게 간다(id · pack · from · base_from · allow 는 가지 않음)
  00_집필기록.json   도구가 쓴다 — 단위마다 맡긴 곳 · 지시문 지문 · 받은 글 · 채택 기록. 손으로 고치지 않는다
  지시문/<id>.md · 받은글/<id>.md · 채택글/<id>.md   보낸 것 · 받은 것 · 합친 것 그대로
  지난문서/<번호>/    다 쓴 문서의 위 파일들 — 계획 하나에 문서 하나다

  {"v": 1,
   "document": "<문서 이름>", "reader": "<읽는 사람(선택)>",
   "role": "<집필자 한 줄 — 전문대학의 교육과정 보고서를 쓰는 집필자>",
   "direction": ["<방향 1~3줄>"], "style": ["<원하는 문체 1~6줄 — 이렇게 쓴다로>"], "keep": ["<지킬 것 0~8줄>"],
   "allow": ["<내부 말처럼 보이지만 글감에 꼭 필요한 낱말(선택)>"],
   "units": [{"id": "2-5", "pack": "<작업 묶음 W## (장부가 있으면)>", "from": ["<요청 번호(선택)>"], "title": "<이 부분의 이름>",
              "background": "<이 부분만의 배경(선택, 단위끼리 같으면 안 됨)>", "facts": ["<꼭 들어갈 사실>"],
              "base": "<바탕 글(선택)>", "base_from": "<바탕 글이 나온 곳 — 사용자 자료 · 사용자가 좋다고 한 판>",
              "before": "<바로 앞 글의 끝 문장(선택, 300자까지)>",
              "labels": [{"name": "필요성", "min": 170, "max": 240, "form": "<끝맺는 꼴(선택)>"}]}]}

한도(2026-12-20 보고서 20단위 실측 — 집필자 대화가 가장 커도 2만 1천 토큰, 내용 압축 0번): 지시문 3000자 · 단위마다 글 1200자 · 이름표 6개.
넘으면 막는다. 한도를 올리지 않고 단위를 더 나눈다.

사용법 (python3 -I <skill>/scripts/isolated_writer.py <명령> --lecture <작업폴더>)
  init [--next]                         빈 계획을 만든다(있으면 덮어쓰지 않음). --next 는 다 쓴 문서를 지난문서/ 로 옮기고 다음 문서의 계획을 시작한다
  check --plan                          맡기기 전에 계획 · 지시문만 검사한다
  check [--in <완성본>…]                계획 · 채택을 검사한다. --in 은 완성본에 채택한 글이 그대로 있는지 보고, 채택하지 않은 긴 글이 섞였으면 알린다
  brief [<id>…]                         집필자가 받을 지시문을 그대로 보여 준다
  run [<id>…] [--at-once 4] [--minutes 8] [--min-free-gb 3] [--model M] [--effort E] [--again "<다시 맡기는 까닭>"]
                                        Orca 새 탭마다 집필자를 하나씩 열어 맡기고, 받고, 보관하고, 닫는다
  collect                               시간이 넘어 나온 뒤 도착한 글을 거둔다
  receive <id> --text-file F --by "<누가>" --said "<그렇게 하라고 하신 사용자 말씀>"
                                        격리 집필자를 열 수 없어 사용자가 정해 준 다른 AI 의 글을 받아 적는다(지시문은 brief 로 보여 준 것 그대로 준다)
  accept <id>… [--text-file F --why 사실|겹침|길이:<무엇을>] [--extra "<지시문에 없는 이름 · 숫자를 남기는 까닭>"]
                                        받은 글을 채택한다. 고친 글은 집필자 글자가 80% 넘게 남아야 한다(모자라면 새로 쓴 것 — 다시 맡긴다)
  status · selftest
종료 코드: 0 통과 · 1 막힘 · 2 잘못된 인자 · 3 격리 집필자를 열 수 없음(사용자에게 알리고 어떻게 할지 묻는다 — 메인이 대신 쓰지 않는다)
"""
import concurrent.futures
import contextlib
import datetime
import difflib
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import time
import zipfile

NL = chr(10)
REL = ('materials', '격리집필')
PLAN, RECORD = '00_집필단위.json', '00_집필기록.json'
LEDGER = ('materials', '00_작업분할.json')
PAST = '지난문서'
MAX_BRIEF, MAX_OUTPUT, MAX_LABELS, MAX_LINE, MAX_BEFORE = 3000, 1200, 6, 200, 300
MAX_LINES = {'direction': 3, 'style': 6, 'keep': 8}
KEPT = 0.8   # 채택한 글에 남아 있어야 하는 집필자 글자의 몫(2026-12-20 실측: 손본 글 0.85 이상 · 새로 쓴 글 0.71 이하)
PLAN_KEYS = {'v', 'document', 'reader', 'role', 'direction', 'style', 'keep', 'allow', 'units'}
UNIT_KEYS = {'id', 'pack', 'from', 'title', 'background', 'facts', 'base', 'base_from', 'before', 'labels', 'allow'}
LABEL_KEYS = {'name', 'min', 'max', 'form'}
UNIT_ID = re.compile(r'(?!(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|\Z))[0-9A-Za-z가-힣][\w가-힣.-]{0,30}\Z', re.I)  # Windows 장치 이름은 파일이 되지 못한다
WHY = ('사실', '겹침', '길이')

# 집필자에게 가면 안 되는 것. 글감에 정말 필요한 낱말이면 계획의 allow 에 그 낱말을 적는다
INTERNAL = (
    (re.compile(r'(?<![A-Za-z0-9])(?:R|T|W|H|E)\d{2,4}(?:-[a-z]\d*)?(?![A-Za-z0-9])'), '요청 · 작업 · 실수 번호'),
    (re.compile(r'(?<![A-Za-z0-9])[Vv]\d{3}(?!\d)'), '판 번호'),
    (re.compile(r'(?:AGENTS|CLAUDE|SKILL|MEMORY|PROJECT|GEMINI)\.md', re.I), '지침 파일'),
    (re.compile(r'https?://|(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\[\w.-]+\\|(?<![\w.])~/'), '경로 · 주소(집필자는 파일을 열지 않는다 — 필요한 글자를 사실에 적는다)'),
    (re.compile(r'[\w가-힣()\-]+\.(?:md|json|py|html?|hwpx?|xlsx?|docx?|pptx?|pdf|txt)(?![A-Za-z])', re.I), '파일 이름(집필자는 파일을 열지 않는다 — 필요한 글자를 사실에 적는다)'),
    (re.compile('취향|진화|교훈|실수 ?기록|현황판|변경 ?이력|점검표|작업 ?분할|듣기 ?모드|(?:상세|자율|자유|사전) ?인터뷰'), '우리 쪽 기록 · 진화 정보'),
    (re.compile('격리|오케스트레이션|orchestration|서브 ?에이전트|하위 ?에이전트|메인 ?(?:세션|대화)|프롬프트|지침', re.I), '일하는 방식에 관한 말'),
    (re.compile('지난번|지난 ?판|이전 ?판|앞선 ?판|예전 ?글|지적|반려|퇴보|마음에 안|싫어|(?:previous|earlier|last|rejected) (?:draft|version)|(?:user|client|customer)s? (?:disliked|hated|rejected|complained)', re.I), '지난 판 · 지적받은 이력'),
)
REJECTS = re.compile('쓰지 ?(?:않|말|마)|피하|피한|금지|빼고|빼 ?주|삼가')
QUOTED = re.compile('「[^」]*」|“[^”]*”|"[^"]*"|\'[^\']*\'')


class Blocked(Exception):
    """사람에게 그대로 보여 줄 막힘."""


class NoWriter(Blocked):
    """격리 집필자를 열 수 없음(종료 3)."""


def sha(text):
    return hashlib.sha256(text.replace('\r\n', NL).encode('utf-8')).hexdigest()


def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M')


def home(lec):
    return pathlib.Path(lec).joinpath(*REL)


def read_json(path, empty=None):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        if empty is not None:
            return empty
        raise Blocked(f'{path} 가 없습니다 — isolated_writer.py init --lecture <작업폴더>') from None
    except (OSError, ValueError) as exc:
        raise Blocked(f'{path} 를 읽지 못했습니다: {exc}') from None


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'{path.name}.{os.getpid()}-{threading.get_ident()}.tmp')
    tmp.write_bytes(text.encode('utf-8'))
    os.replace(tmp, path)


def share(path, text):
    """여러 집필자가 함께 읽는 파일(이름이 내용의 지문) — 이미 같은 내용이면 다시 쓰지 않는다. Windows 는 다른 쪽이 연 파일을 바꾸지 못한다."""
    for again in range(20):
        try:
            if path.read_bytes() == text.encode('utf-8'):
                return
        except OSError:
            pass
        try:
            return write(path, text)
        except PermissionError:
            time.sleep(0.05 * (again + 1))
    raise Blocked(f'{path} 를 쓰지 못했습니다')


@contextlib.contextmanager
def locked(lec):
    """기록을 바꾸는 명령은 한 번에 하나 — 두 창이 서로의 채택 · 배정을 덮지 않게. 잡은 프로세스가 죽으면 저절로 풀린다."""
    import workpacks
    home(lec).mkdir(parents=True, exist_ok=True)
    lock = workpacks.Lock(lec)
    lock.p = home(lec) / (RECORD + '.lock')
    try:
        lock.__enter__()
    except ValueError:
        raise Blocked('이 작업폴더의 격리 집필 명령이 다른 창에서 도는 중입니다 — 끝난 뒤 다시 실행합니다') from None
    try:
        yield
    finally:
        lock.__exit__()


def dump(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1) + NL


def blank_plan():
    return {'v': 1, 'document': '', 'reader': '', 'role': '', 'direction': [], 'style': [], 'keep': [], 'allow': [],
            'units': [{'id': '1', 'pack': '', 'from': [], 'title': '', 'background': '', 'facts': [], 'base': '', 'base_from': '',
                       'labels': [{'name': '본문', 'min': 100, 'max': 300, 'form': ''}]}]}


def text_of(v):
    return v.strip() if isinstance(v, str) else ''


def lines_of(v):
    return [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []


# ---------- 계획 검사 ----------

def leaks(text, allow=()):
    """집필자에게 가면 안 되는 글자 → [(글자, 까닭)]"""
    for word in sorted((a for a in allow if len(a) >= 2), key=len, reverse=True):
        text = text.replace(word, ' ')
    out = []
    for pattern, why in INTERNAL:
        out += [(m.group(0), why) for m in pattern.finditer(text)]
    return list(dict.fromkeys(out))


def rejected_quotes(text):
    """피할 표현을 인용해 늘어놓은 줄. 방향 · 문체 · 지킬 것 · 끝맺는 꼴에서만 본다(사실의 「가」를 「나」로 바꿈은 글감이다)."""
    out = []
    for line in re.split(r'[\n.]', text):
        if REJECTS.search(line) and len(QUOTED.findall(line)) >= 2:
            out.append((line.strip()[:40], '피할 표현을 인용해 늘어놓음(그 말이 오히려 배어 나온다 — 원하는 문체를 「이렇게 쓴다」로)'))
    return out


def guidance(plan, unit):
    rows = [x for key in MAX_LINES for x in lines_of(plan.get(key))]
    return NL.join(rows + [text_of(lab.get('form')) for lab in unit.get('labels') or [] if isinstance(lab, dict)])


def unit_problems(plan, unit, seen_background):
    uid = unit.get('id')
    if not isinstance(uid, str) or not UNIT_ID.match(uid):
        return [f'{uid!r}: 단위 id 는 글자 · 숫자 · - · . 로 31자까지입니다']
    err = [f'{uid}: 모르는 칸 {k!r} — 집필자에게 갈 글은 정해진 칸에만 적습니다' for k in unit if k not in UNIT_KEYS]
    if not text_of(unit.get('title')):
        err.append(f'{uid}: title(이 부분의 이름)이 비었습니다')
    base, facts = text_of(unit.get('base')), lines_of(unit.get('facts'))
    if not base and not facts:
        err.append(f'{uid}: facts(사실)나 base(바탕 글)가 있어야 합니다 — 사실 없이 맡기면 지어냅니다')
    if base and not text_of(unit.get('base_from')):
        err.append(f'{uid}: base_from(바탕 글이 나온 곳)이 비었습니다 — 메인이 새로 지은 글을 바탕으로 주지 않습니다')
    if len(text_of(unit.get('before'))) > MAX_BEFORE:
        err.append(f'{uid}: before(바로 앞 글의 끝)는 {MAX_BEFORE}자까지입니다')
    back = ' '.join(text_of(unit.get('background')).split())
    if back and back in seen_background:
        err.append(f'{uid}: 배경이 {seen_background[back]} 와 같습니다 — 같은 배경을 주면 같은 말이 되풀이됩니다')
    elif back:
        seen_background[back] = uid
    labels = unit.get('labels')
    if not isinstance(labels, list) or not labels or not all(isinstance(x, dict) for x in labels):
        return err + [f'{uid}: labels(돌려받을 이름표와 글자 수)가 있어야 합니다']
    if len(labels) > MAX_LABELS:
        err.append(f'{uid}: 이름표 {len(labels)}개 > {MAX_LABELS} — 단위를 더 나눕니다')
    names, total = [], 0
    for lab in labels:
        name, low, high = text_of(lab.get('name')), lab.get('min'), lab.get('max')
        if not name or len(name) > 20 or re.search(r'[:：\n]', name) or any(k not in LABEL_KEYS for k in lab):
            err.append(f'{uid}: 이름표 {name!r} 는 쌍점 없이 20자까지이고 칸은 name · min · max · form 뿐입니다')
        if type(low) is not int or type(high) is not int or not 0 < low <= high:
            err.append(f'{uid}: 이름표 {name!r} 의 min · max 글자 수를 적습니다')
        else:
            total += high
        names.append(name)
    if len(set(names)) != len(names):
        err.append(f'{uid}: 이름표가 겹칩니다')
    if total > MAX_OUTPUT:
        err.append(f'{uid}: 받을 글 {total}자 > {MAX_OUTPUT}자 — 단위를 더 나눕니다')
    if not err:
        size = len(render(plan, unit))
        if size > MAX_BRIEF:
            err.append(f'{uid}: 지시문 {size}자 > {MAX_BRIEF}자 — 이 부분에 꼭 필요한 것만 남기거나 단위를 더 나눕니다')
    return err


def sent_parts(plan, unit):
    """집필자에게 가는 글만 모은다(도구가 붙이는 안내 글은 뺀다)."""
    parts = [text_of(plan.get(k)) for k in ('document', 'reader', 'role')]
    for key in MAX_LINES:
        parts += lines_of(plan.get(key))
    parts += [text_of(unit.get(k)) for k in ('title', 'background', 'base', 'before')] + lines_of(unit.get('facts'))
    for lab in unit.get('labels') or []:
        if isinstance(lab, dict):
            parts += [text_of(lab.get('name')), text_of(lab.get('form'))]
    return NL.join(p for p in parts if p)


def plan_problems(plan, ledger=None):
    if not isinstance(plan, dict):
        return ['계획은 JSON 객체여야 합니다']
    err = [f'모르는 칸 {k!r} — 집필자에게 갈 글은 정해진 칸에만 적습니다' for k in plan if k not in PLAN_KEYS]
    for key, name in (('document', '문서 이름'), ('role', '집필자 한 줄')):
        if not text_of(plan.get(key)) or len(text_of(plan.get(key))) > MAX_LINE or NL in text_of(plan.get(key)):
            err.append(f'{key}({name})를 {MAX_LINE}자 안의 한 줄로 적습니다')
    for key, most in MAX_LINES.items():
        rows = lines_of(plan.get(key))
        if key != 'keep' and not rows:
            err.append(f'{key} 가 비었습니다')
        if len(rows) > most or any(len(x) > MAX_LINE for x in rows):
            err.append(f'{key} 는 {most}줄까지 · 한 줄 {MAX_LINE}자까지입니다 — 모든 단위에 되풀이되는 글이라 짧아야 합니다')
    units = plan.get('units')
    if not isinstance(units, list) or not units or not all(isinstance(u, dict) for u in units):
        return err + ['units(집필 단위)가 비었습니다']
    ids = [u.get('id') for u in units]
    if len({str(i).casefold() for i in ids}) != len(ids):
        err.append('단위 id 가 겹칩니다(대소문자만 다른 것도 — Windows 에서는 한 파일입니다)')
    packs = {p.get('id') for p in (ledger or {}).get('packages', [])}
    backgrounds = {}
    for unit in units:
        err += unit_problems(plan, unit, backgrounds)
        if ledger is not None and unit.get('pack') not in packs:
            err.append(f'{unit.get("id")}: pack(작업 묶음 번호)이 장부에 없습니다 — {unit.get("pack")!r}')
        allow = lines_of(plan.get('allow')) + lines_of(unit.get('allow'))
        for word, why in leaks(sent_parts(plan, unit), allow) + rejected_quotes(guidance(plan, unit)):
            err.append(f'{unit.get("id")}: 집필자에게 주지 않을 정보 「{word}」 — {why}. 글감에 꼭 필요한 낱말이면 allow 에 적습니다')
    return err


# ---------- 지시문 ----------

def render(plan, unit):
    out = [f'「{text_of(plan["document"])}」 가운데 아래 부분의 글을 써 주십시오.']
    if text_of(plan.get('reader')):
        out.append(f'읽는 사람: {text_of(plan["reader"])}')

    def block(title, rows):
        if rows:
            out.extend(['', '## ' + title, *rows])

    def bullets(rows):
        return ['- ' + r for r in rows]

    block('방향', bullets(lines_of(plan.get('direction'))))
    block('문체', bullets(lines_of(plan.get('style'))))
    block('지킬 것', bullets(lines_of(plan.get('keep')) + ['아래에 적힌 사실만 씁니다. 적히지 않은 이름 · 숫자 · 기관 · 통계는 보태지 않습니다.']))
    block('이 부분', [text_of(unit['title'])])
    block('이 부분의 배경', [x for x in [text_of(unit.get('background'))] if x])
    block('사실', bullets(lines_of(unit.get('facts'))))
    if text_of(unit.get('base')):
        block('바탕 글', [text_of(unit['base'])])
        out.append('(바탕 글의 사실과 뼈대를 살려 완성합니다.)')
    block('바로 앞 글의 끝', [x for x in [text_of(unit.get('before'))] if x])
    block('제출', ['아래 이름표를 그대로 쓰고 그 뒤에 글을 적습니다. 이름표와 글 말고는 아무것도 적지 않습니다.',
                 '완료 보고(worker_done)의 본문에 같은 글을 줄이지 않고 그대로 넣습니다. 파일은 만들지 않습니다.'])
    for lab in unit['labels']:
        form = text_of(lab.get('form'))
        out.append(f'{lab["name"]}: ({lab["min"]} ~ {lab["max"]}자{" · " + form if form else ""})')
    return NL.join(out) + NL


def system_text(plan):
    return (f'당신은 {text_of(plan["role"]).rstrip(".")}입니다. 요청받은 부분의 글만 씁니다. '
            '파일을 찾아보거나 자료를 조사하지 않고, 주어진 내용만으로 씁니다.' + NL)


def brief_sha(plan, unit):
    """집필자가 받는 것 전부(시스템 안내 + 지시문)의 지문."""
    return sha(system_text(plan) + render(plan, unit))


# ---------- 받은 글 ----------

def parse(body, unit):
    """이름표마다 글을 가른다 → {이름표: 글}. 이름표 앞의 글은 버린다."""
    names = sorted((lab['name'] for lab in unit['labels']), key=len, reverse=True)
    head = re.compile(r'[\s*#>-]*(' + '|'.join(re.escape(n) for n in names) + r')\**\s*[:：]\**\s?(.*)', re.S)
    out, last = {}, None
    for line in body.replace('\r\n', NL).split(NL):
        m = head.match(line)
        if m and m.group(1) not in out:
            last = m.group(1)
            out[last] = [m.group(2)]
        elif last:
            out[last].append(line)
    return {k: NL.join(v).strip() for k, v in out.items()}


NUMBER = re.compile(r'(?:(?<![\w)\]])[-−])?\d+(?:[.,]\d+)*')  # 앞이 글자 · 숫자면 빼기가 아니라 잇는 표시다(3-5)
NAME = re.compile('「([^」]{1,60})」')


def squash(text):
    return re.sub(r'\s+', '', text)


def text_problems(texts, unit, brief):
    """받은(고친) 글의 문제 → (빠짐 · 길이, 지시문에 없던 이름 · 숫자)"""
    err, extra = [], []
    brief = brief.split(NL + '## 제출' + NL)[0]  # 글자 수 한도의 숫자는 글감이 아니다
    flat, known = squash(brief), set(NUMBER.findall(brief))
    for lab in unit['labels']:
        text = texts.get(lab['name'], '')
        if not text:
            err.append(f'{lab["name"]}: 글이 없습니다')
            continue
        if not lab['min'] * 0.9 <= len(text) <= lab['max'] * 1.1:
            err.append(f'{lab["name"]}: {len(text)}자 — 정한 {lab["min"]} ~ {lab["max"]}자에서 벗어났습니다')
        extra += [f'{lab["name"]}: 숫자 {n}' for n in dict.fromkeys(NUMBER.findall(text)) if n not in known]
        extra += [f'{lab["name"]}: 「{n}」' for n in dict.fromkeys(NAME.findall(text)) if squash(n) not in flat]
    return err, extra


def kept_share(written, final):
    """고친 글에 남은 집필자 글자의 몫(지운 것은 세지 않는다)."""
    if not final or written == final:
        return 1.0
    blocks = difflib.SequenceMatcher(None, written, final, autojunk=False).get_matching_blocks()
    return sum(b.size for b in blocks if b.size >= 2) / len(final)


def final_text(unit, texts):
    return ''.join(f'{lab["name"]}: {texts[lab["name"]]}{NL}' for lab in unit['labels'] if texts.get(lab['name']))


# ---------- Orca ----------

def orca(*args, timeout=90):
    program = os.environ.get('ORCA_CLI_COMMAND') or 'orca'
    try:
        done = subprocess.run([program, *args, '--json'], capture_output=True, encoding='utf-8', errors='replace', timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise NoWriter(f'Orca 를 부르지 못했습니다({type(exc).__name__}) — 이 자리에서는 격리 집필자를 열 수 없습니다') from None
    try:
        reply = json.loads(done.stdout)
    except ValueError:
        reply = {}
    if reply.get('ok') is not True:  # 기다림이 안 채워지면 ok 인데 종료 1 이다 — 멈춘 까닭(blockedReason)은 부른 쪽이 본다
        error = reply.get('error') if isinstance(reply, dict) else None
        raise Blocked(f'orca {" ".join(args[:2])}: {(error or {}).get("message") or done.stderr.strip()[:300] or "실패"}')
    return reply['result']


def writer_command(root, system_path, model=None, effort=None, windows=None):
    """격리 집필자를 켜는 명령. 우리 지침 · 스킬 · 훅 · 기억 · 연결 도구를 싣지 않고 보통 속도로 켠다.
    --safe-mode 만으로는 레포의 .mcp.json 을 켤지 묻는 화면에서 멈춘다(2026-12-20 실측) — --strict-mcp-config 로 그 물음이 나오지 않게 한다."""
    windows = os.name == 'nt' if windows is None else windows
    program = os.environ.get('ORCA_CLI_COMMAND') or ''
    names = ['orca'] + ([program] if re.fullmatch(r'[\w-]+', program) and program != 'orca' else [])
    allowed = ','.join(f'Bash({n} orchestration {verb}:*)' for n in names for verb in ('brief', 'send'))  # 배정문 읽기 · 글 보내기만
    quote = (lambda s: "'" + str(s).replace("'", "''") + "'") if windows else (lambda s: "'" + str(s).replace("'", "'\\''") + "'")
    cmd = ('claude --safe-mode --strict-mcp-config --tools ' + quote('Bash') + ' --permission-mode dontAsk --allowedTools ' + quote(allowed)
           + ' --system-prompt-file ' + quote(system_path))
    for flag, value in (('--model', model), ('--effort', effort)):
        if value:
            if not re.fullmatch(r'[\w.\[\]-]+', value):
                raise Blocked(f'{flag} 값이 올바르지 않습니다: {value}')
            cmd += f' {flag} {quote(value)}'
    env = {'CLAUDE_CODE_DISABLE_FAST_MODE': '1', 'CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS': '1'}
    if windows:
        return '; '.join([f"$env:{k}='{v}'" for k, v in env.items()] + [f'Set-Location -LiteralPath {quote(root)}', cmd])
    return f'cd {quote(root)} && ' + ' '.join(f'{k}={v}' for k, v in env.items()) + ' ' + cmd


def free_gb():
    """남은 메모리(GB). 잴 수 없으면 None."""
    try:
        if os.name == 'nt':
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ('total', 'avail', 'pt', 'pa', 'vt', 'va', 'ext')]
            s = Status()
            s.dwLength = ctypes.sizeof(Status)
            return s.avail / 2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None
        for line in open('/proc/meminfo', encoding='ascii'):
            if line.startswith('MemAvailable:'):
                return int(line.split()[1]) / 2**20
    except (OSError, ValueError, AttributeError, ImportError):
        pass
    return None


def transcript_of(dispatch, since, env=None):
    """이 일을 맡은 집필자의 대화 파일(Claude). 못 찾으면 None."""
    try:
        import standard_evidence
        roots = standard_evidence.claude_config_roots(os.environ if env is None else env)
    except (ImportError, OSError):
        return None
    found = []
    for root in roots:
        for f in (root / 'projects').glob('*/*.jsonl') if (root / 'projects').is_dir() else ():
            try:
                if f.stat().st_mtime >= since:
                    found.append((f.stat().st_mtime, f))
            except OSError:
                continue
    for _, f in sorted(found, reverse=True, key=lambda x: x[0]):
        try:
            with open(f, encoding='utf-8', errors='replace') as h:
                head = h.read(200_000)
        except OSError:
            continue
        if dispatch in head and 'orca orchestration brief --dispatch ' + dispatch in head:
            return f
    return None


def measure(path):
    """대화 파일에서 가장 컸던 맥락 크기 · 빠른 속도 사용 · 내용 압축 여부를 잰다."""
    biggest, fast, compacted = 0, False, False
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get('subtype') == 'compact_boundary' or row.get('isCompactSummary'):
            compacted = True
        message = row.get('message') if isinstance(row.get('message'), dict) else {}
        use = message.get('usage') if isinstance(message.get('usage'), dict) else {}
        biggest = max(biggest, sum(int(use.get(k) or 0) for k in (
            'input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'output_tokens')))
        fast = fast or use.get('speed') == 'fast'
    return {'context_tokens': biggest, 'fast': fast, 'compacted': compacted}


def archive(dispatch, transcript, brief, body):
    """위키에 대화 · 지시문 · 받은 글을 보관한다 → 자리 또는 까닭. 보관이 안 되어도 글은 잃지 않는다(작업폴더에 있음)."""
    try:
        import wiki_choice
        folder = wiki_choice.resolve(os.environ) / '000_Raw' / 'ArtworkOffice' / dispatch
        folder.mkdir(parents=True, exist_ok=True)
        if transcript:
            shutil.copy2(transcript, folder / 'conversation.jsonl')
        write(folder / 'brief.md', brief)
        write(folder / 'completion.md', '# 격리 집필 결과' + NL * 2 + body + NL)
        return {'archived': f'000_Raw/ArtworkOffice/{dispatch}'}
    except Exception as exc:  # noqa: BLE001 — 위키가 없거나 정하지 않은 PC 에서도 글은 받는다
        return {'archive_missing': str(exc)[:200]}


class Desk:
    """한 작업폴더의 계획 · 기록. query 는 시험에서 바꿔 끼운다."""

    def __init__(self, lec, query=orca, find=transcript_of, keep=archive, pause=time.sleep, cache=None, folder=None):
        self.lec = pathlib.Path(lec)
        self.cache = pathlib.Path(cache or pathlib.Path.home() / '.cache' / 'artworkoffice' / 'isolated-writer')
        self.dir = folder or home(lec)
        self.query, self.find, self.keep, self.pause = query, find, keep, pause
        self.lock = threading.RLock()
        self.plan = read_json(self.dir / PLAN)
        ledger = self.lec.joinpath(*LEDGER)
        self.ledger = read_json(ledger) if ledger.is_file() else None
        self.record = read_json(self.dir / RECORD, {'v': 1, 'units': {}})
        self.units = {u['id']: u for u in self.plan.get('units') or [] if isinstance(u, dict) and isinstance(u.get('id'), str)}

    def save(self):
        with self.lock:
            write(self.dir / RECORD, dump(self.record))

    def rows(self):
        """기록의 사본 — 여러 집필자를 함께 여는 동안 다른 쪽이 줄을 더해도 흔들리지 않게(2026-12-20 실측)."""
        with self.lock:
            return {uid: dict(r) for uid, r in self.record['units'].items()}

    def waiting(self):
        return sum(1 for uid, r in self.rows().items() if r.get('state') == 'sent' and uid in self.units)

    def row(self, uid):
        return self.record['units'].get(uid) or {}

    def put(self, uid, **fields):
        with self.lock:
            self.record['units'].setdefault(uid, {}).update(fields)
            self.save()

    def fresh(self, uid, again=None, **fields):
        """새로 맡기는 줄 — 앞 시도는 history 에 남기고 그때 잰 값은 이어받지 않는다."""
        with self.lock:
            old = dict(self.row(uid))
            history = old.pop('history', [])
            if old:
                history = history + [dict(old, again=again or '지시문이 바뀜')]
            if old.get('terminal') and not old.get('closed'):
                self.record.setdefault('unclosed', []).append(old['terminal'])  # 못 닫은 탭은 sweep 이 다시 닫는다
            self.record['units'][uid] = dict(fields, at=now(), brief_sha256=brief_sha(self.plan, self.units[uid]), history=history)
            self.save()

    def digest(self):
        """지금 채택한 글 전부의 지문 — 완성본과 대조한 뒤 채택이 바뀌었는지 본다."""
        return sha(NL.join(f'{u} {(self.row(u).get("accepted") or {}).get("sha256")}' for u in sorted(self.units)))

    def mark(self, files):
        """완성본과 대조한 것을 적는다 — 그때의 채택과 파일 내용까지."""
        self.record['compared'] = {'digest': self.digest(), 'at': now(), 'files': files}
        self.save()

    def compared(self):
        """지금 채택한 글 · 지금 완성본으로 대조했는가. 지난문서는 넘길 때의 대조를 그대로 믿는다."""
        seen = self.record.get('compared')
        if not isinstance(seen, dict) or seen.get('digest') != self.digest():
            return False
        return self.dir != home(self.lec) or all(file_sha(self.lec / p) == s for p, s in (seen.get('files') or {}).items())

    def plan_errors(self):
        """계획의 문제, 없으면 지시문에 섞인 「우리끼리 · 따로」 말씀(sayings.py)."""
        import sayings
        try:
            return plan_problems(self.plan, self.ledger) or sayings.brief_problems(
                self.lec, {uid: system_text(self.plan) + render(self.plan, unit) for uid, unit in self.units.items()})
        except sayings.Stop as exc:
            return [str(exc)]

    def ready(self):
        err = self.plan_errors()
        if err:
            raise Blocked('집필 계획을 먼저 고칩니다:' + NL + NL.join('  - ' + e for e in err))

    def pick(self, ids):
        bad = [i for i in ids if i not in self.units]
        if bad:
            raise Blocked('계획에 없는 단위입니다: ' + ' · '.join(bad))
        return list(dict.fromkeys(ids)) or list(self.units)

    def state(self, uid):
        """new · changed · open · sent · received · accepted"""
        row = self.row(uid)
        if not row:
            return 'new'
        if row.get('state') in ('received', 'accepted') and row.get('brief_sha256') != brief_sha(self.plan, self.units[uid]):
            return 'changed'
        return row.get('state') or 'new'

    # 맡기기
    def send(self, uid, worktree, root, model=None, effort=None, again=None):
        unit = self.units[uid]
        brief, system = render(self.plan, unit), system_text(self.plan)
        path = self.dir / '지시문' / (uid + '.md')
        write(path, brief)
        sys_path = self.cache / (sha(system)[:16] + '.txt')
        share(sys_path, system)
        self.fresh(uid, again, state='open', started=time.time(), writer='claude --safe-mode')
        shell = ('--shell', 'powershell.exe') if os.name == 'nt' else ()
        made = self.query('terminal', 'create', '--worktree', worktree, '--title', f'집필 {uid}', *shell,
                          '--command', writer_command(root, sys_path, model, effort))
        handle = (made.get('terminal') or {}).get('handle')
        if not handle:
            raise Blocked(f'{uid}: 새 탭의 이름표를 받지 못했습니다')
        self.put(uid, terminal=handle)
        try:
            idle = self.query('terminal', 'wait', '--terminal', handle, '--for', 'tui-idle', '--timeout-ms', '60000')
            shown = self.query('terminal', 'read', '--terminal', handle, '--screen').get('terminal') or {}
            screen = NL.join(x for x in shown.get('tail') or [] if isinstance(x, str))
            wait = idle.get('wait') or {}
            if wait.get('blockedReason') == 'agent-trust-workspace' or re.search(r'trust (?:the files in )?this (?:folder|workspace)', screen, re.I):
                raise NoWriter(f'이 폴더를 믿는지 묻는 화면에서 멈췄습니다 — 사용자가 {root} 에서 claude 를 한 번 열어 직접 답해야 합니다')
            if not wait.get('satisfied'):
                raise NoWriter(f'집필자 화면이 준비되지 않았습니다({wait.get("blockedReason") or "60초 지남"}) — 화면 끝: ' + ' / '.join(x.strip() for x in screen.split(NL)[-4:] if x.strip())[:200])
            started = self.query('orchestration', 'worker-start', '--spec-file', str(path), '--task-title', f'집필 {uid}', '--terminal', handle)
        except Blocked:
            self.put(uid, state='failed')
            self.close(uid)
            raise
        self.put(uid, state='sent', dispatch=started['dispatchId'], task=started.get('taskId'), run=started.get('runId'))

    def close(self, uid):
        handle = self.row(uid).get('terminal')
        if handle and not self.row(uid).get('closed'):
            try:
                self.query('terminal', 'close', '--terminal', handle)
                self.put(uid, closed=True)
            except Blocked as exc:
                self.put(uid, close_error=str(exc)[:200])

    def sweep(self):
        """앞 실행이 글은 받고 못 닫은 탭, 계획에서 뺀 단위의 집필자를 닫는다."""
        left, old = [], self.record.pop('unclosed', [])
        for handle in old:
            try:
                self.query('terminal', 'close', '--terminal', handle)
            except Blocked as exc:
                if 'stale' not in str(exc):  # 이미 없는 탭(terminal_handle_stale)이 아니면 다음에 다시 닫는다
                    left.append(handle)
        if left:
            self.record['unclosed'] = left
        if old:
            self.save()
        for uid, row in self.rows().items():
            if uid not in self.units and row.get('state') in ('open', 'sent'):
                self.put(uid, state='failed', problems=['계획에서 뺀 단위입니다'])
                row = self.row(uid)
            if row.get('state') in ('received', 'accepted', 'failed') and row.get('terminal') and not row.get('closed'):
                self.close(uid)

    # 받기
    def gather(self):
        """도착한 글을 거둔다 → 이번에 받은 단위"""
        rows = self.rows()
        waiting = {r['dispatch']: uid for uid, r in rows.items() if r.get('state') == 'sent' and r.get('dispatch')}
        got, stopped = [], {}
        for run in dict.fromkeys(rows[u].get('run') for u in waiting.values()):
            box = self.query('orchestration', 'inbox', '--full', '--limit', '2000', *(('--run', run) if run else ()))
            for mail in box.get('messages') or []:
                load = mail.get('payload')
                if isinstance(load, str):
                    try:
                        load = json.loads(load)
                    except ValueError:
                        load = {}
                uid = waiting.get((load or {}).get('dispatchId'))
                if uid and mail.get('type') == 'escalation' and load.get('stopReason') in ('exited', 'needs-input'):
                    stopped[uid] = load['stopReason']
                if mail.get('type') != 'worker_done' or not uid or uid in got:
                    continue
                self.take(uid, str(mail.get('body') or ''), outcome=(load or {}).get('outcome'))
                got.append(uid)
        for uid in [u for u in stopped if u not in got]:
            self.put(uid, state='failed', problems=[f'글을 보내지 않고 멈췄습니다({stopped[uid]})'], extra=[])
            self.close(uid)
            got.append(uid)
        return got

    def take(self, uid, body, outcome=None, by=None):
        unit, row = self.units.get(uid), self.row(uid)
        brief = read_brief(self.dir, uid)
        write(self.dir / '받은글' / (uid + '.md'), body.rstrip() + NL)
        texts = parse(body, unit) if unit else {}
        err, extra = text_problems(texts, unit, brief) if unit else (['계획에서 빠진 단위입니다'], [])
        if outcome == 'failed':
            err.insert(0, '집필자가 실패로 보고했습니다')
        fields = {'state': 'failed' if outcome == 'failed' else 'received', 'received_at': now(), 'texts': texts, 'body_sha256': sha(body), 'problems': err, 'extra': extra}
        if by:
            fields['writer'] = by
        else:
            log = self.find(row['dispatch'], row.get('started', 0) - 5)
            if log:
                fields['measured'] = measure(log)
                if fields['measured']['compacted']:
                    err.append('집필자 대화에서 내용 압축이 일어났습니다 — 단위를 더 나눠 다시 맡깁니다')
            else:
                fields['measured'] = None
            fields.update(self.keep(row['dispatch'], log, brief, body))
        self.put(uid, **fields)
        if not by:
            self.close(uid)

    # 채택
    def accept(self, uid, texts=None, why=None, extra=None):
        unit, row = self.units[uid], self.row(uid)
        if self.state(uid) == 'changed':
            raise Blocked(f'{uid}: 맡긴 뒤 계획이 바뀌었습니다 — run {uid} 로 다시 맡깁니다')
        if row.get('state') not in ('received', 'accepted'):
            raise Blocked(f'{uid}: 아직 받은 글이 없습니다')
        if (row.get('measured') or {}).get('compacted'):
            raise Blocked(f'{uid}: 집필자 대화에서 내용 압축이 일어난 글입니다 — 단위를 더 나눠 다시 맡깁니다')
        final, share = row['texts'], 1.0
        if texts is not None:
            final = texts
            kind, _, what = str(why or '').partition(':')
            if kind.strip() not in WHY or not what.strip():
                raise Blocked('고친 글은 --why 사실:<무엇을> · 겹침:<무엇을> · 길이:<무엇을> 가운데 하나와 함께 채택합니다 — 말투 · 느낌을 바꾸려면 지시문을 고쳐 다시 맡깁니다')
            for lab in unit['labels']:
                one = kept_share(row['texts'].get(lab['name'], ''), final.get(lab['name'], ''))
                share = min(share, one)
                if one < KEPT:
                    raise Blocked(f'{uid} {lab["name"]}: 집필자 글자가 {one:.0%} 만 남았습니다 — 메인이 새로 쓴 글입니다. '
                                  f'지시문(사실 · 바탕 글 · 문체 · 글자 수)을 고쳐 run {uid} 로 다시 맡깁니다')
        err, added = text_problems(final, unit, read_brief(self.dir, uid))
        if err:
            raise Blocked(f'{uid}: ' + ' / '.join(err) + f' — 길이만 다듬어 채택하거나 run {uid} --again 으로 다시 맡깁니다')
        if added and not str(extra or '').strip():
            raise Blocked(f'{uid}: 지시문에 없던 이름 · 숫자가 있습니다 — {" · ".join(added)}. 지우고 채택하거나, 맞는 것이면 --extra "<까닭>"')
        body = final_text(unit, final)
        write(self.dir / '채택글' / (uid + '.md'), body)
        self.put(uid, state='accepted', accepted={'at': now(), 'texts': final, 'sha256': sha(body), 'kept': round(share, 3),
                                                  'why': why if texts is not None else None, 'extra': extra if added else None})
        return share


def read_brief(folder, uid):
    try:
        return (folder / '지시문' / (uid + '.md')).read_text(encoding='utf-8')
    except OSError:
        raise Blocked(f'{uid}: 보낸 지시문이 없습니다(지시문/{uid}.md)') from None


# ---------- 작업 분할 장부가 부르는 검사 ----------

def pack_problems(lec, pid):
    """이 작업 묶음의 글이 격리 집필로 채택되었는가 → 문제 목록(빈 목록이면 통과). workpacks.py check 가 부른다."""
    try:
        found = desks(lec)
    except Blocked as exc:
        return [str(exc)]
    if not found:
        return ['격리 집필 계획(materials/격리집필/00_집필단위.json)이 없습니다']
    late, any_unit = [], False
    for desk in found:
        mine = [u for u, unit in desk.units.items() if unit.get('pack') == pid]
        any_unit = any_unit or bool(mine)
        err = plan_problems(desk.plan, desk.ledger) if mine else []
        if err:
            return ['격리 집필 계획을 먼저 고칩니다 — ' + ' / '.join(err[:3])]
        late += [u for u in mine if desk.state(u) != 'accepted']
    if not any_unit:
        return ['이 작업에 이은 집필 단위(pack)가 없습니다']
    return [f'채택하지 않은 집필 단위 {len(late)}개 — {" · ".join(late)}'] if late else []


def desks(lec):
    """지금 문서와 지난 문서들의 책상."""
    folders = [home(lec), *sorted(p for p in (home(lec) / PAST).glob('*') if p.name.isdigit())]
    return [Desk(lec, folder=f) for f in folders if (f / PLAN).is_file()]


def started(lec):
    """격리 집필로 채택한 글이 하나라도 있는가."""
    return any(r.get('accepted') for desk in desks(lec) for r in desk.rows().values())


def compared(lec, packs):
    """이 작업들({번호: output_paths})의 채택한 글을 완성본과 대조했는가(check --in). 작업에 산출물 파일이 적혀 있으면 그 파일로 대조했어야 한다."""
    lec, every = pathlib.Path(lec), desks(lec)
    for pid, paths in packs.items():
        mine = [desk for desk in every if any(u.get('pack') == pid for u in desk.units.values())]
        if not all(desk.compared() for desk in mine):
            return False
        outs = {(project_root(lec) / p).resolve() for p in paths or () if pathlib.PurePosixPath(p).suffix.lower() in (*BODY, *PLAIN)}
        if not outs <= {(lec / f).resolve() for desk in mine for f in desk.record['compared'].get('files') or {}}:
            return False
    return True


def next_document(lec):
    """다 쓴 문서의 파일을 지난문서/ 로 옮긴다 — 그 문서의 채택 기록은 장부 검사가 계속 본다."""
    desk = Desk(lec)
    left = [f'{u}: {STATE_KO[desk.state(u)]}' for u in desk.units if desk.state(u) != 'accepted']
    if left:
        raise Blocked('지금 문서에 채택하지 않은 단위가 있습니다(쓰지 않을 단위는 계획에서 뺍니다) — ' + ' / '.join(left))
    if desk.units and not desk.compared():
        raise Blocked('지금 문서를 완성본과 먼저 대조합니다 — check --in <완성본>')
    still = desk.record.get('unclosed', []) + [r['terminal'] for r in desk.rows().values() if r.get('terminal') and not r.get('closed')]
    number = 1 + max([int(p.name) for p in (home(lec) / PAST).glob('*') if p.name.isdigit()], default=0)
    folder, making = home(lec) / PAST / f'{number:02d}', home(lec) / PAST / f'.{number:02d}'
    shutil.rmtree(making, ignore_errors=True)
    making.mkdir(parents=True)
    names = [n for n in (PLAN, RECORD, '지시문', '받은글', '채택글') if (home(lec) / n).exists()]
    for name in names:
        (shutil.copytree if (home(lec) / name).is_dir() else shutil.copy2)(home(lec) / name, making / name)
    os.replace(making, folder)  # 다 베낀 뒤에야 지난 문서가 된다 — 도중에 멈춰도 채택 기록을 잃지 않게
    for name in names:
        (shutil.rmtree if (home(lec) / name).is_dir() else os.unlink)(home(lec) / name)
    if still:  # 아직 못 닫은 집필자 탭은 다음 문서가 이어서 닫는다
        write(home(lec) / RECORD, dump({'v': 1, 'units': {}, 'unclosed': still}))
    return folder


def file_sha(path):
    try:
        return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def output_marks(lec, outputs):
    """{작업폴더에서 본 경로: 내용 지문}"""
    out = {}
    for p in outputs:
        try:
            name = os.path.relpath(p, lec)
        except ValueError:  # 다른 드라이브
            name = str(pathlib.Path(p).resolve())
        out[name.replace(os.sep, '/')] = file_sha(p)
    return out


BREAK = re.compile(r'</(?:[a-z]+:)?(?:p|li|td|th|tr|div|si|h[1-6])>|<br\s*/?>', re.I)
SHOWN = re.compile(r'\s(?:value|placeholder|alt|title|aria-label)\s*=\s*(?:(["\'])(.*?)\1|([^\s"\'>]+))', re.I | re.S)
TAG = re.compile(r'</?[A-Za-z!?][^<>]*>')  # 「1 < x」 같은 글은 꼬리표가 아니다
# 줄바꿈 · 글머리 · 강조 · 마침표 빼기는 글이 바뀐 것으로 보지 않는다(숫자의 부호 · 소수점 · 숫자 사이의 곱하기 · 빼기는 본다)
LOOSE = re.compile(r'(?:\A|\n)\s*(?:[#>*]+\s*)+|[\s_`|]+|(?!(?<=\s)\*\s)\*|-(?!\d)|(?<!\d)\.|\.(?!\d)')

BETWEEN = re.compile(r'(?<=\d)[ \t]*([-*])[ \t]*(?=\d)')
PARAGRAPH = re.compile(r'\n\s*\n|\n(?=[ \t]*(?:[-*#>|□○◦·※]|\d+[.)]\s))')  # 글 한 문단이 여러 줄로 나뉘어 있어도 하나로 본다


def squeeze(text):
    return LOOSE.sub('', BETWEEN.sub(lambda m: '−' if m[1] == '-' else '×', text))


BODY = {'.hwpx': r'Contents/section\d+\.xml', '.docx': r'word/(?:document|footnotes|endnotes|header\d*|footer\d*)\.xml',
        '.pptx': r'ppt/(?:slides|notesSlides)/[^/]+\.xml', '.xlsx': r'xl/worksheets/[^/]+\.xml'}  # 검토 메모 · 속성은 읽는 사람에게 가는 글이 아니다
PLAIN = ('.md', '.txt', '.html', '.htm')
GONE = re.compile(r'<w:(del|moveFrom)\b(?:[^>/]|/(?!>))*>.*?</w:\1>|<hp:deleteBegin\b.*?<hp:deleteEnd\b[^>]*>|<hp:parameters\b.*?</hp:parameters>', re.S)  # 변경 추적에서 지운 글 · 메모와 누름틀의 설정값
CELL = re.compile(r'<(?:\w+:)?c\b[^>]*\bt="s"[^>]*>\s*<(?:\w+:)?v>(\d+)</(?:\w+:)?v>')


def document_text(path):
    """완성본에서 글자만 꺼낸다(글 파일 · HTML · hwpx · docx · pptx · xlsx). 문단마다 빈 줄을 둔다."""
    body = BODY.get(path.suffix.lower())
    if body:
        with zipfile.ZipFile(path) as z:
            raw = NL.join(GONE.sub('', z.read(n).decode('utf-8', 'replace')) for n in sorted(z.namelist()) if re.fullmatch(body, n, re.I))
            if 'xl/sharedStrings.xml' in z.namelist():  # 칸이 가리키는 글을 칸마다 되살린다 — 같은 글을 쓴 두 칸을 하나로 세지 않게
                shared = re.findall(r'<(?:\w+:)?si\b[^>]*?(?:/>|>(.*?)</(?:\w+:)?si>)', z.read('xl/sharedStrings.xml').decode('utf-8', 'replace'), re.S)
                raw = CELL.sub(lambda m: '<p>' + ''.join(shared[int(m[1]):][:1]) + '</p>', raw)
    else:
        data = path.read_bytes()
        if data.startswith(b'%PDF') or b'\0' in data:
            raise Blocked(f'{path.name}: 글자를 꺼내 대조하지 못하는 파일입니다 — PDF · hwp 로 바꾸기 전의 파일(hwpx · docx · pptx · xlsx · html · md)을 넣습니다')
        raw = data.decode('utf-8-sig', 'replace')
        if path.suffix.lower() == '.txt':
            return raw
        if path.suffix.lower() in ('.html', '.htm'):  # 입력칸에 채운 값 · 그림 설명처럼 꼬리표 안에 적어 화면에 보이는 글
            raw += ''.join(NL * 2 + (m[2] or m[3] or '') for m in SHOWN.finditer(raw))
    import html
    return html.unescape(TAG.sub('', BREAK.sub(lambda m: m[0] + (NL if m[0][:3].lower() == '<br' else NL + NL), raw)))


def other_writing(text, accepted):
    """완성본에서 채택한 글이 아닌 긴 문단(60자 이상). 양식의 안내 글일 수도 있어 막지 않고 알린다."""
    parts = sorted((squeeze(t) for t in accepted), key=len, reverse=True)
    out = []
    for line in PARAGRAPH.split(text):
        rest = squeeze(line)
        if any(rest in p for p in parts):
            continue
        for p in parts:
            rest = rest.replace(p, '') if p else rest
        if len(rest) >= 60:
            out.append(' '.join(line.split())[:70])
    return list(dict.fromkeys(out))


def check(desk, outputs=(), notes=None):
    err = plan_problems(desk.plan, desk.ledger)
    if err:
        return err
    for uid in desk.units:
        state = desk.state(uid)
        if state != 'accepted':
            err.append(f'{uid}: {STATE_KO[state]}')
    if outputs and not err:
        written = NL.join(document_text(pathlib.Path(p)) for p in outputs)
        whole = NL.join(squeeze(part) for part in PARAGRAPH.split(written))
        if notes is not None:
            notes += other_writing(written, [t for uid in desk.units for t in desk.row(uid)['accepted']['texts'].values()])
        texts = [(uid, name, squeeze(t)) for uid in desk.units for name, t in desk.row(uid)['accepted']['texts'].items()]
        for uid, name, text in sorted(texts, key=lambda x: -len(x[2])):  # 긴 글부터 찾은 자리를 지운다 — 한 자리를 두 글의 증거로 쓰지 않게
            found = re.search(re.escape(text), whole) or re.search(r'\n*'.join(map(re.escape, text)), whole)  # 한 문단 안에 있는 것부터
            if found:
                whole = whole[:found.start()] + NL + whole[found.end():]
            else:
                err.append(f'{uid} {name}: 채택한 글이 완성본에 그대로 없습니다 — 합친 뒤 다시 고쳤으면 accept 로 채택을 고칩니다')
    return err


STATE_KO = {'new': '아직 맡기지 않음', 'changed': '맡긴 뒤 계획이 바뀜(다시 맡긴다)', 'open': '여는 중 멈춤(다시 맡긴다)', 'failed': '실패(다시 맡긴다)',
            'sent': '쓰는 중(답이 오래 없으면 run <id> --again "<까닭>")', 'received': '받음 — 채택 전', 'accepted': '채택'}


def run_units(desk, ids, at_once, minutes, min_free, worktree, root, model=None, effort=None, again=None, memory=free_gb, say=print):
    desk.ready()
    if again and not ids:
        raise Blocked('--again 은 다시 맡길 단위를 함께 적습니다(run <id> --again "<까닭>")')
    todo = [u for u in desk.pick(ids) if again or desk.state(u) in ('new', 'changed', 'open', 'failed')]
    stop, failed, refused = time.time() + minutes * 60, [], None
    for uid in [u for u in todo if desk.row(u).get('state') in ('open', 'sent')]:
        desk.close(uid)  # 앞 실행이 열다가 끊긴 탭 · 답이 없어 다시 맡기는 집필자
        desk.put(uid, state='failed')
    with concurrent.futures.ThreadPoolExecutor(max_workers=at_once) as pool:
        jobs = {}
        while True:
            live = desk.waiting()
            while todo and not refused and len(jobs) + live < at_once and time.time() < stop:
                room = memory()
                if room is not None and room < min_free:
                    if not jobs and not live:
                        refused = NoWriter(f'남은 메모리가 {room:.1f}GB 라 집필자를 열지 않았습니다(기준 {min_free}GB)')
                    break
                uid = todo.pop(0)
                jobs[pool.submit(desk.send, uid, worktree, root, model, effort, again)] = uid
            for job in [j for j in jobs if j.done()]:
                uid = jobs.pop(job)
                exc = job.exception()
                if isinstance(exc, NoWriter):
                    refused = exc
                elif exc:
                    failed.append(f'{uid}: {exc}')
                else:
                    say(f'{uid} 맡김')
            for uid in desk.gather():
                row = desk.row(uid)
                notes = row['problems'] + ['지시문에 없던 ' + x for x in row['extra']]
                if row['state'] == 'received' and row.get('measured') is None:
                    notes.append('집필자 대화 기록을 찾지 못해 크기를 재지 못함')
                if row['state'] == 'failed':
                    failed.append(f'{uid}: ' + ' / '.join(notes))
                else:
                    say(f'{uid} 받음' + (' — ' + ' / '.join(notes) if notes else ''))
            live = desk.waiting()
            if not jobs and not live and (not todo or refused):
                break
            if time.time() >= stop and not jobs:
                say(f'시간이 되어 나옵니다 — 쓰는 중 {live}개 · 남은 단위 {len(todo)}개(collect 로 거두고 run 을 다시 부릅니다)')
                break
            desk.pause(3)
    if refused:
        raise refused
    return failed


# ---------- 명령 ----------

def options(argv, flags=(), single=(), many=()):
    pos, opt, i = [], {}, 0
    while i < len(argv):
        a = argv[i]
        if a in flags:
            opt[a[2:]] = True
        elif a in single and i + 1 < len(argv):
            i += 1
            opt[a[2:]] = argv[i]
        elif a in many:
            while i + 1 < len(argv) and not argv[i + 1].startswith('--'):
                i += 1
                opt.setdefault(a[2:], []).append(argv[i])
        elif a.startswith('--'):
            raise ValueError(f'모르는 인자: {a}')
        else:
            pos.append(a)
        i += 1
    return pos, opt


def project_root(lec):
    import store
    root = store.project_root()
    return root if pathlib.Path(lec).resolve().is_relative_to(root) else pathlib.Path(lec).resolve()


def command(argv):
    name = argv[0] if argv else ''
    one = ('--lecture', '--at-once', '--minutes', '--min-free-gb', '--model', '--effort', '--again', '--text-file', '--by', '--said', '--why', '--extra', '--worktree')
    pos, opt = options(argv[1:], flags=('--plan', '--next'), single=one, many=('--in',))
    if name not in ('init', 'check', 'brief', 'run', 'collect', 'receive', 'accept', 'status') or not opt.get('lecture'):
        print(__doc__)
        return 2
    lec = pathlib.Path(opt['lecture'])
    if not lec.is_dir():
        raise Blocked(f'작업폴더가 없습니다: {lec}')
    if name == 'init':
        path = home(lec) / PLAN
        if opt.get('next'):
            with locked(lec):
                print(f'다 쓴 문서를 옮겼습니다: {next_document(lec)}')
        if path.exists():
            raise Blocked(f'이미 있습니다: {path}')
        write(path, dump(blank_plan()))
        print(f'빈 집필 계획을 만들었습니다: {path}')
        return 0
    if name in ('run', 'collect', 'receive', 'accept'):
        with locked(lec):
            return change(name, lec, pos, opt)
    desk = Desk(lec)
    if name == 'check':
        if opt.get('plan'):
            err = desk.plan_errors()
            print(NL.join('문제: ' + e for e in err) or f'집필 계획 통과 — 단위 {len(desk.units)}개')
            return 1 if err else 0
        notes = []
        files = output_marks(lec, opt.get('in') or ())
        err = check(desk, opt.get('in') or (), notes)
        for line in notes[:20]:
            print(f'알림: 채택한 글이 아닌 긴 글이 있습니다 — 「{line}…」 (양식의 안내 글이 아니면 격리 집필로 다시 맡깁니다)')
        if opt.get('in') and not err:  # 채택한 글이 그대로 있으면, 「우리끼리」 말씀이 샜는지도 본다
            import sayings
            try:
                err, said = sayings.check(lec, opt['in'])
            except sayings.Stop as exc:
                err, said = [str(exc)], []
            for line in said:
                print('알림: ' + line)
        if opt.get('in') and not err:
            with locked(lec):
                latest = Desk(lec)
                if latest.digest() != desk.digest():
                    raise Blocked('대조하는 동안 다른 창에서 채택이 바뀌었습니다 — 다시 대조합니다')
                past = latest.record.get('compared') or {}
                same = past.get('files', {}) if past.get('digest') == latest.digest() else {}
                latest.mark({**{f: s for f, s in same.items() if file_sha(lec / f) == s}, **files})  # 여러 파일을 나눠서 대조해도 앞의 기록이 남는다
        print(NL.join('문제: ' + e for e in err) or f'격리 집필 통과 — 단위 {len(desk.units)}개 모두 채택')
        return 1 if err else 0
    if name == 'status':
        for uid, unit in desk.units.items():
            row = desk.row(uid)
            size = (row.get('measured') or {}).get('context_tokens')
            print(f'{uid} · {unit.get("title")} · {STATE_KO[desk.state(uid)]}' + (f' · 집필자 대화 {size}토큰' if size else ''))
        return 0
    if name == 'brief':
        desk.ready()
        for uid in desk.pick(pos):
            text = render(desk.plan, desk.units[uid])
            print(f'===== {uid} · {len(text)}자{NL}[시스템 안내] {system_text(desk.plan)}{text}')
        return 0


def change(name, lec, pos, opt):
    """기록을 바꾸는 명령 — 잠금을 쥔 채 부른다."""
    desk = Desk(lec)
    if name in ('run', 'collect') and desk.record['units']:
        desk.sweep()
    if name == 'collect':
        got = desk.gather()
        print('받은 단위: ' + (' · '.join(got) or '없음'))
        return 0
    if name == 'receive':
        if len(pos) != 1 or not opt.get('text-file') or not str(opt.get('by') or '').strip() or not str(opt.get('said') or '').strip():
            print(__doc__)
            return 2
        if re.search('메인|main|본인|이 ?대화', opt['by'], re.I):
            raise Blocked('메인이 쓴 글은 받지 않습니다 — 지시문만 받은 다른 AI 의 글을 적습니다')
        desk.ready()
        uid = desk.pick(pos)[0]
        body = pathlib.Path(opt['text-file']).read_text(encoding='utf-8-sig')  # 못 읽으면 앞 기록을 건드리지 않고 멈춘다
        desk.close(uid)  # 쓰는 중이던 집필자
        write(desk.dir / '지시문' / (uid + '.md'), render(desk.plan, desk.units[uid]))
        desk.fresh(uid, '다른 AI 의 글로 받음', state='open', said=opt['said'])
        desk.take(uid, body, by=opt['by'])
        print(f'{uid} 받음 — ' + (' / '.join(desk.row(uid)['problems']) or '문제 없음'))
        return 0
    if name == 'accept':
        ids = desk.pick(pos) if pos else [u for u in desk.units if desk.state(u) == 'received']
        if opt.get('text-file') and len(ids) != 1:
            raise Blocked('고친 글은 단위 하나씩 채택합니다')
        left = []
        for uid in ids:
            texts = parse(pathlib.Path(opt['text-file']).read_text(encoding='utf-8-sig'), desk.units[uid]) if opt.get('text-file') else None
            try:
                share = desk.accept(uid, texts, opt.get('why'), opt.get('extra'))
                print(f'{uid} 채택' + (f' — 집필자 글자 {share:.0%} 남음' if texts else ''))
            except Blocked as exc:
                left.append(str(exc))
        for line in left:
            print('막힘: ' + line)
        return 1 if left else 0
    worktree = opt.get('worktree') or ('id:' + os.environ['ORCA_WORKTREE_ID'] if os.environ.get('ORCA_WORKTREE_ID') else '')
    if not worktree:
        raise NoWriter('Orca 안에서 연 대화가 아니라 격리 집필자를 열 수 없습니다(ORCA_WORKTREE_ID 없음)')
    at_once = int(opt.get('at-once') or 4)
    if not 1 <= at_once <= 8:
        raise Blocked('--at-once 는 1 ~ 8 입니다(메모리 여유만큼만 엽니다)')
    failed = run_units(desk, pos, at_once, float(opt.get('minutes') or 8), float(opt.get('min-free-gb') or 3), worktree,
                       project_root(lec), opt.get('model'), opt.get('effort'), opt.get('again'))
    for line in failed:
        print('막힘: ' + line)
    return 1 if failed else 0


def main(argv):
    if argv[:1] == ['selftest']:
        return selftest()
    if argv[:1] in (['-h'], ['--help']):
        print(__doc__)
        return 0
    try:
        return command(argv)
    except NoWriter as exc:
        print(f'{exc}{NL}사용자에게 이 사실을 알리고 어떻게 할지 묻습니다(다른 AI 에 지시문을 직접 넣기 — brief · receive / 열리는 자리에서 다시). 메인이 대신 쓰지 않습니다.')
        return 3
    except Blocked as exc:
        print(f'막힘: {exc}')
        return 1
    except (ValueError, OSError) as exc:
        print(f'잘못된 사용: {exc}')
        return 2


# ---------- 자체 시험 ----------

def selftest():
    import io
    import tempfile
    fails = []

    def ok(cond, what):
        print(('ok   ' if cond else 'FAIL ') + what)
        if not cond:
            fails.append(what)

    def blocked(call, part, kind=Blocked):
        try:
            call()
        except kind as exc:
            return part in str(exc)
        return False

    plan = {'v': 1, 'document': '가상 보고서', 'reader': '심사 위원', 'role': '공공 보고서를 쓰는 집필자', 'direction': ['현장 변화에 맞춘 개편입니다.'],
            'style': ['격식 있는 보고서 문체로 씁니다.'], 'keep': ['과목 이름은 「 」로 묶습니다.'],
            'units': [{'id': '1-1', 'pack': 'W01', 'title': '개편 필요성', 'background': '설비 전환', 'facts': ['「시퀀스제어」를 2시간에서 3시간으로 늘림'],
                       'labels': [{'name': '필요성', 'min': 20, 'max': 60, 'form': '「~할 필요」로 끝맺음'}]},
                      {'id': '1-2', 'pack': 'W01', 'title': '기대효과', 'background': '인력 수요', 'base': '숙련도 증진', 'base_from': '사용자 자료',
                       'labels': [{'name': '기대효과', 'min': 10, 'max': 40}]}]}
    ledger = {'packages': [{'id': 'W01'}]}

    def change(where=None, **fields):
        doc = json.loads(json.dumps(plan))
        (doc if where is None else doc['units'][where]).update(fields)
        return plan_problems(doc, ledger)

    ok(plan_problems(plan, ledger) == [], '올바른 계획은 통과')
    ok(any('모르는 칸' in e for e in change(history='지난 글')) and any('모르는 칸' in e for e in change(0, note='참고')), '정해지지 않은 칸으로 정보를 넣지 못함')
    for word in ('R68 요청', 'V012 판', 'AGENTS.md 7절', 'https://example.org/a', 'C:/work/a', '기준표.xlsx 참고', '취향 기록', '지적받은 표현', '메인 세션', '작업 지침', 'The previous draft was too soft', 'The user disliked it'):
        ok(any('주지 않을 정보' in e for e in change(0, facts=[word])), f'집필자에게 주지 않을 정보를 막음: {word}')
    ok(change(0, facts=['산업의 진화'], allow=['진화']) == [] and change(0, facts=['산업의 진화']) != [], '글감에 필요한 낱말은 allow 로만')
    ok(any('피할 표현' in e for e in change(style=['「가」 「나」 같은 말은 쓰지 않습니다'])) and change(style=['비유와 구어체는 쓰지 않습니다']) == [],
       '피할 표현을 인용해 늘어놓은 것만 막음')
    ok(change(0, facts=['「가」를 빼고 「나」를 새로 엶', '사용자가 단추를 누르면 켜짐']) == [], '사실 속 이름 바꿈과 흔한 낱말은 막지 않음')
    ok(any('배경이 1-1 와 같습니다' in e for e in change(1, background='설비  전환')), '단위끼리 같은 배경을 막음')
    ok(any('사실 없이' in e for e in change(0, facts=[])) and any('base_from' in e for e in change(1, base_from='')), '사실도 바탕 글도 없거나 바탕 글의 출처가 없으면 막음')
    ok(any('받을 글' in e for e in change(0, labels=[{'name': '본문', 'min': 10, 'max': MAX_OUTPUT + 1}]))
       and any('이름표 7개' in e for e in change(0, labels=[{'name': f'가{i}', 'min': 1, 'max': 2} for i in range(7)]))
       and any('지시문' in e and '더 나눕니다' in e for e in change(0, facts=['가나다라 ' * 20] * 40)), '글 · 이름표 · 지시문이 한도를 넘으면 더 나누게 함')
    ok(any('장부에 없습니다' in e for e in change(0, pack='W99')) and any('3줄까지' in e for e in change(direction=['가'] * 4)), '장부에 없는 묶음 · 긴 공통 글을 막음')
    ok(any('단위 id' in e for e in change(0, id='../x')) and any('겹칩니다' in e for e in change(0, id='1-2'))
       and any('단위 id' in e for e in change(0, id='CON')) and any('겹칩니다' in e for e in plan_problems(dict(plan, units=[dict(plan['units'][0], id='Part'), dict(plan['units'][1], id='part')]), ledger)), '단위 id 로 다른 폴더를 가리키거나 겹치지 못함')
    text = render(plan, plan['units'][0])
    ok('W01' not in text and '필요성: (20 ~ 60자 · 「~할 필요」로 끝맺음)' in text and '보태지 않습니다' in text and len(text) < 700, '지시문에 내부 번호가 없고 이름표 · 글자 수가 있음')

    win, nix = writer_command("C:/o'k", 'C:/s.txt', 'm-1', 'high', windows=True), writer_command("/o'k", '/s.txt', windows=False)
    ok("Set-Location -LiteralPath 'C:/o''k'" in win and '--safe-mode --strict-mcp-config' in win and "$env:CLAUDE_CODE_DISABLE_FAST_MODE='1'" in win and "--model 'm-1'" in win
       and '--permission-mode dontAsk' in win and 'Bash(orca orchestration brief:*),Bash(orca orchestration send:*)' in win and 'Bash(orca *)' not in win and '--add-dir' not in win and '--dangerously' not in win, '격리 · 보통 속도 · 허용 도구 하나로 켜는 명령(Windows)')
    ok(nix.startswith("cd '/o'\\''k' && CLAUDE_CODE_DISABLE_FAST_MODE=1") and '--safe-mode' in nix, '격리 명령(그 밖)')
    ok(blocked(lambda: writer_command('a', 'b', 'x; rm', windows=True), '--model'), '모델 이름에 명령을 끼우지 못함')
    ok(parse('안내\n**필요성:** 첫 줄\n둘째 줄\n기대효과: 끝', {'labels': [{'name': '필요성'}, {'name': '기대효과'}]}) == {'필요성': '첫 줄\n둘째 줄', '기대효과': '끝'},
       '이름표마다 글을 가름')
    ok(text_problems({'필요성': '「시퀀스제어」 실습을 2시간에서 60시간으로 늘릴 필요'}, plan['units'][0], text)[1] == ['필요성: 숫자 60'], '글자 수 한도(60자)의 숫자는 지시문에 있던 사실로 치지 않음')
    ok(kept_share('가나다라마바사아자차', '가나다라마바사') == 1.0 and kept_share('가나다라마바사', '하허호후히흐해') == 0.0 and kept_share('O', 'O') == 1.0, '지운 것은 고친 것으로 세지 않음')

    good = '필요성: 「시퀀스제어」 실습을 2시간에서 3시간으로 확대하여 기초 실습을 강화할 필요'

    class Fake:
        """Orca 를 흉내 낸다."""

        def __init__(self, bodies, screen='> ', reason=None, outcome='succeeded', stop=None):
            self.outcome, self.stop = outcome, stop
            self.bodies, self.screen, self.reason, self.calls, self.n, self.sent = bodies, screen, reason, [], 0, {}
            self.lock = threading.Lock()

        def __call__(self, *a):
            with self.lock:
                self.calls.append(a)
                if a[:2] == ('terminal', 'create'):
                    self.n += 1
                    return {'terminal': {'handle': f'term_{self.n}'}}
                if a[:2] == ('terminal', 'wait'):
                    return {'wait': {'satisfied': not self.reason, 'blockedReason': self.reason}}
                if a[:2] == ('terminal', 'read'):
                    return {'terminal': {'tail': [self.screen]}}
                if a[:2] == ('orchestration', 'worker-start'):
                    uid = pathlib.Path(a[a.index('--spec-file') + 1]).stem
                    self.sent['ctx_' + uid] = uid
                    return {'dispatchId': 'ctx_' + uid, 'taskId': 't', 'runId': 'run_1'}
                if a[:2] == ('orchestration', 'inbox'):
                    return {'messages': [{'type': 'worker_done', 'body': self.bodies[u], 'payload': json.dumps({'dispatchId': d, 'outcome': self.outcome})}
                                         for d, u in self.sent.items() if u in self.bodies]
                            + [{'type': 'escalation', 'payload': {'dispatchId': d, 'stopReason': self.stop}} for d in self.sent if self.stop]
                            + [{'type': 'worker_done', 'body': '남의 글', 'payload': {'dispatchId': 'ctx_other'}}]}
                return {}

    with tempfile.TemporaryDirectory() as td:
        lec = pathlib.Path(td) / '가상강의'
        (lec / 'materials').mkdir(parents=True)
        write(lec.joinpath(*LEDGER), dump(ledger))
        with contextlib.redirect_stdout(io.StringIO()):
            made = command(['init', '--lecture', str(lec)])
        ok(made == 0 and blocked(lambda: command(['init', '--lecture', str(lec)]), '이미 있습니다'), 'init 은 있는 계획을 덮어쓰지 않음')
        ok(plan_problems(json.loads((home(lec) / PLAN).read_text(encoding='utf-8')), ledger) != [], '빈 계획은 통과하지 못함')
        write(home(lec) / PLAN, dump(plan))

        logs = pathlib.Path(td) / 'log.jsonl'
        logs.write_text(json.dumps({'message': {'usage': {'input_tokens': 10, 'cache_read_input_tokens': 90, 'output_tokens': 5, 'speed': 'standard'}}}), encoding='utf-8')

        def desk(fake, log=logs):
            return Desk(lec, query=fake, find=lambda *_: log, keep=lambda *_: {'archived': 'x'}, pause=lambda _: None, cache=pathlib.Path(td) / 'cache')

        fake = Fake({'1-1': good, '1-2': '기대효과: 기초 실습 숙련도 증진과 현장 적응력 함양'})
        d = desk(fake)
        quiet = {'memory': lambda: 9.0, 'say': lambda *_: None}
        ok(pack_problems(lec, 'W01') and run_units(d, [], 2, 0.1, 3, 'id:w', '/r', **quiet) == [], '두 단위를 맡기고 받음')
        ok([d.state(u) for u in ('1-1', '1-2')] == ['received'] * 2 and d.row('1-1')['measured'] == {'context_tokens': 105, 'fast': False, 'compacted': False}
           and d.row('1-1')['problems'] == [] and d.row('1-1')['extra'] == [], '받은 글 · 집필자 대화 크기를 적음')
        ok(sum(c[:2] == ('terminal', 'create') for c in fake.calls) == 2 and sum(c[:2] == ('terminal', 'close') for c in fake.calls) == 2,
           '단위마다 새 탭을 열고 받은 뒤 닫음')
        sent = [c for c in fake.calls if c[:2] == ('terminal', 'create')][0]
        ok('--safe-mode' in sent[sent.index('--command') + 1] and sent[sent.index('--worktree') + 1] == 'id:w', '격리 명령으로 이 작업공간에 엶')
        ok((home(lec) / '지시문' / '1-1.md').read_text(encoding='utf-8') == text, '보낸 지시문을 그대로 남김')
        ok(any('채택하지 않은' in e for e in pack_problems(lec, 'W01')) and len(check(desk(fake))) == 2, '받기만 한 글은 통과하지 않음')
        ok(blocked(lambda: d.accept('1-1', {'필요성': good[5:]}, '말투:부드럽게'), '--why'), '말투를 바꾸려는 고침은 받지 않음')
        ok(blocked(lambda: d.accept('1-1', {'필요성': '산업 현장의 급격한 변화에 대응하는 새로운 교육 체계를 세울 필요'}, '사실:고침'), '메인이 새로 쓴 글'), '새로 쓴 글은 채택하지 않음')
        ok(blocked(lambda: d.accept('1-1', {'필요성': good[5:].replace('3시간', '9시간')}, '사실:시간'), '숫자 9'), '지시문에 없던 숫자는 까닭 없이 채택하지 않음')
        ok(d.accept('1-1', {'필요성': good[5:].replace('기초 실습을 강화할', '실습을 강화할')}, '겹침:기초 되풀이') > KEPT and d.accept('1-2') == 1.0, '가볍게 고친 글과 그대로의 글을 채택')
        ok(check(desk(fake)) == [] and pack_problems(lec, 'W01') == [], '모두 채택하면 통과')
        done = lec / '완성본.html'
        done.write_text('<p>' + d.row('1-1')['accepted']['texts']['필요성'].replace('실습을', '<b>실습</b>을') + '</p>', encoding='utf-8')
        ok([e[:3] for e in check(desk(fake), [done])] == ['1-2'], '완성본에 채택한 글이 그대로 있는지 봄')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = main(['check', '--lecture', str(lec), '--in', str(done)])
        ok(code == 1 and '1-2 기대효과' in out.getvalue() and started(lec) and not Desk(lec).compared(), '명령으로도 같은 검사')
        both = [t for u in ('1-1', '1-2') for t in d.row(u)['accepted']['texts'].values()]
        mine = '메인 대화가 격리 집필을 거치지 않고 완성본에 바로 적어 넣은 긴 문단으로 예순 글자를 훌쩍 넘겨 알림 대상이 되어야 하는 글이며 양식의 안내 글과는 다른 것임'
        done.write_text(''.join(f'<p>- {t}</p>' for t in [*both, mine]), encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = main(['check', '--lecture', str(lec), '--in', str(done)])
        fine = Desk(lec).compared()
        done.write_text(done.read_text(encoding='utf-8') + '<p>덧붙임</p>', encoding='utf-8')
        ok(fine and not Desk(lec).compared(), '대조한 뒤 완성본이 바뀌면 다시 대조하게 함')
        ok(code == 0 and out.getvalue().count('알림: ') == 1 and '메인 대화가' in out.getvalue(), '채택하지 않은 긴 글이 섞이면 알리고, 완성본과 대조한 것을 적음')
        sums = pathlib.Path(td) / '식.md'
        sums.write_text('The range is 1 < x < 2 and y > 0.', encoding='utf-8')
        ok(document_text(sums).count('<') == 2 and squeeze('-5 · 1.5배.') != squeeze('5 · 15배.') and squeeze('# 가.\n- 나') == squeeze('가 나')
           and squeeze('P > 3') != squeeze('P 3') and squeeze('2 * 3') != squeeze('2 3') and squeeze('5 - 3') != squeeze('5 3') and squeeze('5- 3') == squeeze('5-3') != squeeze('53')
           and squeeze('가\n  * **나** *3* 개') == squeeze('가 나 3 개'),
           '부등식 · 숫자의 부호 · 소수점은 남기고 꼴 차이만 지움')
        with contextlib.redirect_stdout(io.StringIO()):
            ok(main(['check', '--plan', '--lecture', str(lec)]) == 0, '맡기기 전에 계획만 검사')
        memo = pathlib.Path(td) / '메모.docx'
        with zipfile.ZipFile(memo, 'w') as z:
            z.writestr('word/document.xml', '<w:p><w:rPr><w:moveFrom w:id="1"/></w:rPr>본문<w:del w:id="3"><w:r><w:delText/></w:r></w:del>남음<w:del w:id="4"><w:delInstrText>지운 글</w:delInstrText></w:del><w:moveFrom w:id="2">옮긴 글</w:moveFrom></w:p>')
            z.writestr('word/comments.xml', '<w:p>검토 메모</w:p>')
        ok(document_text(memo).split() == ['본문남음'], '완성본의 검토 메모 · 변경 추적에서 지운 글은 본문으로 보지 않음')
        sheet = pathlib.Path(td) / '표.xlsx'
        with zipfile.ZipFile(sheet, 'w') as z:
            z.writestr('xl/sharedStrings.xml', '<sst><si><t>안 쓴 글</t></si><si/><si><t>같은 글</t></si></sst>')
            z.writestr('xl/worksheets/sheet1.xml', '<row><c r="A1" t="s"><v>2</v></c><c r="B1" s="1" t="s"><v>2</v></c><c r="C1"><v>7</v></c></row>')
        ok(document_text(sheet).split() == ['같은', '글', '같은', '글', '7'], '엑셀은 칸마다 보이는 글을 읽음')
        with zipfile.ZipFile(sheet, 'w') as z:
            z.writestr('xl/sharedStrings.xml', '<x:sst><x:si><x:t>안전 점검</x:t></x:si></x:sst>')
            z.writestr('xl/worksheets/sheet1.xml', '<x:row><x:c r="A1" t="s"><x:v>0</x:v></x:c></x:row>')
        ok(document_text(sheet).split() == ['안전', '점검'], '이름 앞에 머리글자가 붙은 엑셀도 읽음')
        page = pathlib.Path(td) / '줄바꿈.html'
        page.write_text('<p>' + '가' * 40 + '<br>' + '나' * 40 + '</p>', encoding='utf-8')
        ok(len(other_writing(document_text(page), [])) == 1, '한 문단 안의 줄바꿈(br)은 문단을 나누지 않음')
        (pathlib.Path(td) / '완성.pdf').write_bytes(b'%PDF-1.7 ...')
        ok(blocked(lambda: document_text(pathlib.Path(td) / '완성.pdf'), '바꾸기 전의 파일'), 'PDF 는 읽은 척하지 않고 바꾸기 전 파일을 달라고 함')
        ok(len(other_writing('가' * 40 + NL + '나' * 40 + NL + NL + '다' * 40, [])) == 1, '여러 줄로 나뉜 긴 문단도 알림')
        twin = Desk(lec)
        twin.record['units']['1-2']['accepted'] = dict(twin.row('1-1')['accepted'])
        once = pathlib.Path(td) / '한번.txt'
        once.write_text(twin.row('1-1')['accepted']['texts']['필요성'], encoding='utf-8')
        ok(len(check(twin, [once])) == 1, '같은 글을 두 자리에 채택했으면 두 번 있는지 봄')
        twin.record['units']['1-2']['accepted'] = {'texts': {'제목': twin.row('1-1')['accepted']['texts']['필요성'][:9]}}
        lacks = check(twin, [once])
        once.write_text(once.read_text(encoding='utf-8') + NL + twin.row('1-2')['accepted']['texts']['제목'], encoding='utf-8')
        ok(len(lacks) == 1 and '제목' in lacks[0] and check(twin, [once]) == [], '긴 글 속에 들어 있는 것을 짧은 글의 증거로 쓰지 않음')
        for uid, text in (('1-1', '전공 기초 실습'), ('1-2', '실습 안전')):
            twin.record['units'][uid]['accepted'] = {'texts': {'제목': text}}
        split = pathlib.Path(td) / '나뉨.txt'
        split.write_text('전공 기초\n\n실습 안전\n\n전공 기초 실습', encoding='utf-8')
        ok(check(twin, [split]) == [], '문단 경계에 걸친 자리보다 한 문단 안에 있는 자리를 먼저 씀')
        split.write_text('전공\n\n기초 실습\n\n실습 안전', encoding='utf-8')
        ok(check(twin, [split]) == [], '여러 문단으로 나눠 넣은 글도 찾음')
        ok(blocked(lambda: next_document(lec), '먼저 대조'), '대조하지 않은 문서는 넘기지 않음')
        with contextlib.redirect_stdout(io.StringIO()):
            copied = lec / '사본.html'
            shutil.copy2(done, copied)
            main(['check', '--lecture', str(lec), '--in', str(done)])
            main(['check', '--lecture', str(lec), '--in', str(copied)])
            ok(set(Desk(lec).record['compared']['files']) == {'완성본.html', '사본.html'}, '여러 완성본을 나눠서 대조해도 기록이 모두 남음')
            copied.unlink()
            main(['check', '--lecture', str(lec), '--in', str(done)])
            later = pathlib.Path(td) / '두문서'
            shutil.copytree(lec, later)
            moved_on = main(['init', '--next', '--lecture', str(later)])
        ok(moved_on == 0 and pack_problems(later, 'W01') == [] and started(later) and (home(later) / PLAN).is_file() and not (home(later) / RECORD).exists(),
           '다음 문서를 시작해도 앞 문서의 채택이 남음')
        made = os.path.relpath(later.resolve() / done.name, project_root(later)).replace(os.sep, '/')
        ok(compared(later, {'W01': None}) and compared(later, {'W01': [made]}) and not compared(later, {'W01': [made, 'V002.md']}), '다음 문서의 빈 계획은 앞 문서를 막지 않고, 대조하지 않은 산출물은 대조한 것으로 보지 않음')
        import sayings
        hushed = pathlib.Path(td) / '말씀'
        shutil.copytree(lec, hushed)
        write(sayings.home(hushed) / sayings.BOOK, dump({'v': 1, 'before': [], 'sorted': {}, 'pieces': [
            {'n': 1, 'from': 'R01', 'text': '실습 시간이 모자란 사정', 'bin': 'own', 'by': 'AI', 'words': ['모자란']},
            {'n': 2, 'from': 'R01', 'text': '안내문', 'bin': 'put', 'by': 'AI', 'words': []}]}))
        real_asked, sayings.asked = sayings.asked, lambda *a: {}
        try:
            secret = Desk(hushed)
            ok(secret.plan_errors() == [], '「우리끼리」 말씀이 섞이지 않은 지시문은 그대로 맡김')
            secret.units['1-1']['facts'] = ['시간이 모자란 까닭으로 바꿈']
            ok('1번 「우리끼리」' in ' '.join(secret.plan_errors()) and blocked(secret.ready, '1번 「우리끼리」'), '「우리끼리」 말씀이 섞인 지시문은 맡기지 않음')
            page = hushed / '완성본.html'
            page.write_text(done.read_text(encoding='utf-8') + '<input placeholder=모자란>', encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = main(['check', '--lecture', str(hushed), '--in', str(page)])
            ok(code == 1 and '1번 「우리끼리」' in out.getvalue(), '완성본에 「우리끼리」 말씀이 새면 통과하지 못함')
        finally:
            sayings.asked = real_asked
        dead = Desk(lec, query=Fake({}))
        dead.record['units']['뺀것'] = {'state': 'sent', 'dispatch': 'ctx_x', 'terminal': 'term_x'}
        dead.record['unclosed'] = ['term_y']
        ok(dead.waiting() == 0, '계획에서 뺀 단위는 함께 여는 수에 넣지 않음')
        dead.sweep()
        ok({c[-1] for c in dead.query.calls} == {'term_x', 'term_y'}, '계획에서 뺀 집필자와 못 닫은 앞 탭을 닫음')

        def refuse(*args):
            raise Blocked('orca terminal close: ' + ('terminal_handle_stale' if args[-1] == 'term_gone' else 'runtime_unavailable'))
        dead.record['unclosed'], dead.query = ['term_gone', 'term_y'], refuse
        dead.sweep()
        ok(read_json(dead.dir / RECORD)['unclosed'] == ['term_y'], '닫지 못한 탭은 남겨 두고 이미 없는 탭은 잊음')
        onward = pathlib.Path(td) / '이어닫기'
        shutil.copytree(lec, onward)
        next_document(onward)
        ok(read_json(home(onward) / RECORD) == {'v': 1, 'units': {}, 'unclosed': ['term_y']}, '문서를 넘겨도 못 닫은 탭을 이어서 닫음')
        del dead.record['unclosed']
        del dead.record['units']['뺀것']
        dead.save()
        ok(NUMBER.findall('기온 -5도, 3-5쪽') == ['-5', '3', '5'], '빼기 부호가 붙은 숫자를 다른 숫자로 봄')
        other = Desk(lec)
        other.plan['role'] = '다른 집필자'
        ok(other.state('1-1') == 'changed', '역할만 바뀌어도 다시 맡기게 함')
        with locked(lec):
            import workpacks
            wait, workpacks.LOCK_WAIT = workpacks.LOCK_WAIT, 0.2
            try:
                ok(blocked(lambda: locked(lec).__enter__(), '다른 창에서'), '두 창이 함께 기록을 바꾸지 못함')
            finally:
                workpacks.LOCK_WAIT = wait
        for fake, what in ((Fake({'1-1': good}, outcome='failed'), '실패로 보고한 글은 받은 것으로 치지 않고 다시 맡김'), (Fake({}, stop='exited'), '글을 보내지 않고 꺼진 집필자를 알아챔')):
            d = desk(fake)
            ok(run_units(d, ['1-1', '1-1'], 2, 0.1, 3, 'id:w', '/r', again='시험', **quiet) != [] and d.state('1-1') == 'failed'
               and sum(c[:2] == ('terminal', 'create') for c in fake.calls) == 1, what + '(같은 단위를 두 번 적어도 하나만 엶)')
        d.put('1-1', closed=False)
        fake.calls.clear()
        d.sweep()
        ok([c[:2] for c in fake.calls] == [('terminal', 'close')], '못 닫은 탭을 다음 실행에서 닫음')

        stuck = desk(Fake({}))
        run_units(stuck, ['1-1'], 1, 0.0, 3, 'id:w', '/r', again='시험', **quiet)
        stuck.put('1-1', state='sent', dispatch='ctx_dead', terminal='term_dead', closed=False)
        alive = Fake({'1-1': good})
        d = desk(alive)
        ok(blocked(lambda: run_units(d, [], 1, 0.1, 3, 'id:w', '/r', again='시험', **quiet), '단위를 함께'), '다시 맡길 때는 단위를 적게 함')
        run_units(d, ['1-1'], 1, 0.1, 3, 'id:w', '/r', again='답이 없음', **quiet)
        ok(d.state('1-1') == 'received' and ('terminal', 'close', '--terminal', 'term_dead') in alive.calls, '답이 없는 집필자는 닫고 다시 맡김')
        d.accept('1-1')
        moved = json.loads(json.dumps(plan))
        moved['units'][0]['facts'] = ['「시퀀스제어」를 2시간에서 4시간으로 늘림']
        write(home(lec) / PLAN, dump(moved))
        ok(desk(fake).state('1-1') == 'changed' and any('계획이 바뀜' in e for e in check(desk(fake)))
           and blocked(lambda: desk(fake).accept('1-1'), '계획이 바뀌었습니다'), '맡긴 뒤 계획이 바뀌면 채택이 풀림')
        write(home(lec) / PLAN, dump(plan))

        squeezed = pathlib.Path(td) / 'squeezed.jsonl'
        squeezed.write_text(json.dumps({'type': 'system', 'subtype': 'compact_boundary'}), encoding='utf-8')
        d = desk(Fake({'1-1': good}), squeezed)
        kept = len(d.row('1-1').get('history', []))
        run_units(d, ['1-1'], 1, 0.1, 3, 'id:w', '/r', again='시험', **quiet)
        ok(any('내용 압축' in e for e in d.row('1-1')['problems']) and len(d.row('1-1')['history']) == kept + 1 and blocked(lambda: d.accept('1-1'), '내용 압축'),
           '집필자 대화가 압축되면 채택하지 않고, 다시 맡긴 앞 기록을 남김')
        fake = Fake({'1-1': good}, screen='Do you trust the files in this folder?')
        d = desk(fake)
        ok(blocked(lambda: run_units(d, ['1-1'], 1, 0.1, 3, 'id:w', '/r', again='시험', **quiet), '믿는지 묻는 화면', NoWriter) and d.state('1-1') == 'failed'
           and any(c[:2] == ('terminal', 'close') for c in fake.calls) and not any('worker-start' in c for c in fake.calls), '폴더를 믿는지 묻는 화면에서는 대신 누르지 않고 닫고 알림')
        fake = Fake({'1-1': good}, screen='2 new MCP servers found in this project', reason='agent-startup-menu-prompt')
        ok(blocked(lambda: run_units(desk(fake), ['1-1'], 1, 0.1, 3, 'id:w', '/r', **quiet), 'agent-startup-menu-prompt', NoWriter)
           and not any('worker-start' in c for c in fake.calls), '켤 때 무언가 묻는 화면이면 맡기지 않고 까닭을 알림')
        fake = Fake({'1-1': good})
        ok(blocked(lambda: run_units(desk(fake), ['1-1'], 1, 0.1, 3, 'id:w', '/r', memory=lambda: 1.0, say=lambda *_: None), '남은 메모리', NoWriter) and not fake.calls,
           '메모리가 모자라면 열지 않음')
        reply = pathlib.Path(td) / 'r.md'
        reply.write_text(good, encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()):
            before = Desk(lec).row('1-1')
            take = ['receive', '1-1', '--lecture', str(lec), '--text-file', str(reply), '--by']
            own, bare = main(take + ['메인 대화', '--said', '그렇게 해']), main(take + ['다른 AI'])
            gone = main(['receive', '1-1', '--lecture', str(lec), '--text-file', str(reply) + 'x', '--by', '다른 AI', '--said', '그렇게 해'])
            same = Desk(lec).row('1-1') == before
            code = main(take + ['다른 AI', '--said', '그렇게 해'])
            late = main(['accept', '1-1', '--lecture', str(lec)])
        ok(bare == 2 and gone == 2 and same, '사용자 말씀 없이 받지 않고, 파일을 못 읽으면 앞 기록을 건드리지 않음')
        ok(own == 1 and code == 0 and late == 0 and Desk(lec).row('1-1')['writer'] == '다른 AI', 'Orca 밖의 다른 AI 가 쓴 글도 받아 채택')
        common = pathlib.Path(td) / '함께.txt'
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            ok(not [f.exception() for f in [pool.submit(share, common, '같은 글') for _ in range(40)] if f.exception()] and common.read_text(encoding='utf-8') == '같은 글',
               '여러 집필자를 함께 열어도 같은 안내 파일에서 부딪히지 않음')
        held = os.environ.pop('ORCA_WORKTREE_ID', None)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = main(['run', '--lecture', str(lec)])
        if held is not None:
            os.environ['ORCA_WORKTREE_ID'] = held
        ok(code == 3 and '메인이 대신 쓰지 않습니다' in out.getvalue(), 'Orca 밖이면 종료 3 — 메인이 대신 쓰지 않고 사용자에게 묻게 함')
    print(f'자체 시험 {"실패 " + str(len(fails)) + "개" if fails else "통과"}')
    return 1 if fails else 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    sys.exit(main(sys.argv[1:]))
