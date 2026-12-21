#!/usr/bin/env python3
r"""말씀 분류(1.16.0) — 사용자 말씀을 네 칸으로 나눠 보여 드리고, 「우리끼리」 가 결과물에 새지 않게 본다.

  결과물에   문장이나 값으로 실제 들어갈 내용
  지키기     이렇게 만들라는 조건 — 지키되 그 말을 적지는 않는다
  우리끼리   까닭 · 속사정 · 판단 기준 — 결과물에 보이면 안 된다
  따로       기능 · 프로그램 · 질문처럼 결과물과 상관없는 일

조각마다 어떤 일인지도 넷 가운데 하나로 적는다.

  백그라운드  쓰다가 마음에 안 들거나 안 되어, 지금 쓰고 있는 기반 시스템(백그라운드 시스템)을 고치는 일
  프로젝트    그 프로젝트를 직접 하는 일
  기능보완    백그라운드로 모자라, 새 기능을 만들거나 밖에서 가져와 쓰는 일
  진화        고치고 보완한 것을 마지막으로 깃허브의 새 버전으로 올리는 일

나눈 것은 프로젝트 현황판의 그 말씀 카드에 두 줄(네 칸씩)로 보이고(고른 칸에 체크), 눌러서 고친다. add · fix 때마다 현황판도 다시 만든다.
말씀의 원문은 작업 분할 장부(materials/00_작업분할.json)의 요청이 정본이다. 여기서는 어디서 나뉘는지와 어느 칸인지를 적는다.

사용법 (python3 -I sayings.py <명령> --lecture <작업폴더> …)
  add    --file <나눔 파일|-> [--again]   말씀을 나눈다 → 대화창에 그대로 보여 드릴 글. --again 은 이미 나눈 말씀을 다시
         [--said-file <원문 파일>]        장부에 아직 없는 말씀이면 원문도 함께 올린다(나눔 파일의 번호 자리에 「# 이번 말씀」)
  show   [R46 …] [--bin 우리끼리] [--job 진화] [--full]   나눈 것 보기
  fix    "34 우리끼리, 31 진화"              사용자가 고친 것(「34 그대로」 는 확인만). add --again 으로도 바뀌지 않는다
  kind   "R46 프로젝트, 31 진화"             AI 가 작업 종류를 적는다(말씀 번호 또는 조각 번호). 사용자가 정하신 것은 그대로 둔다
  seen   "34 우리끼리"                      현황판에서 옮기신 것을 받아 일을 고쳤다고 적는다(그 사이 또 옮기셨으면 남겨 둔다)
  words  <번호> "낱말, 낱말"                 새면 드러날 낱말을 바꾼다
  left                                     아직 나누지 않은 말씀(종료 1 — 있음)
  begin                                    말씀 분류를 시작한다(이미 있으면 그대로)
  serve  [--minutes 480] [--port N]        프로젝트 현황판을 이 PC 안에서 연다 — 말씀 카드의 칸을 누르면 바로 저장된다
  check  [--in <완성본> …]                   나누지 않은 말씀 · 완성본에 샌 「우리끼리 · 따로」. 종료 0 통과 · 1 문제
  reader --in <완성본> …                     낱말을 바꿔 쓴 것까지 찾도록 다른 AI 에게 줄 글을 만든다
  selftest

나눔 파일(UTF-8) — 말씀마다 「# 요청 번호」, 그 아래 조각마다 한 줄. 조각은 첫 말부터 다음 조각의 첫 말 앞까지다(원문을 옮겨 적지 않는다).
  # R46 | 프로젝트
  지키기 | 부제는
  우리끼리 | 새로 내면 | 복잡해, 새로 내면 | 속사정
  결과물에? | 제출 날짜 | 3월 13일
  따로 · 백그라운드 | 그런데 화면이
말씀 번호 옆에 그 말씀의 작업 종류를 적고, 다른 종류가 섞인 조각만 칸 뒤에 「· 종류」 를 붙인다.
칸 | 첫 말 | 새면 드러날 낱말(우리끼리에 둘 때는 꼭) | 까닭. 헷갈리면 칸 뒤에 ? 를 붙인다 — 「우리끼리」 에 두고 확인 표시를 단다. 원문의 | 는 \| 로 적는다.
사용자가 줄 앞에 「우리끼리:」처럼 칸 이름을 붙이신 줄은 AI 판단과 상관없이 그 칸에 들어간다.
"""
import contextlib
import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(encoding='utf-8')

NL = chr(10)
HOME = ('materials', '말씀분류')
BOOK, READER, HEARD = '00_말씀분류.json', '다른AI가_읽을_글.md', '01_받은_말씀.json'
THIS = '이번 말씀'
BINS = {'put': '결과물에', 'keep': '지키기', 'own': '우리끼리', 'side': '따로'}
KEYS = {name: key for key, name in BINS.items()}
JOBS = {'base': '백그라운드', 'work': '프로젝트', 'gain': '기능보완', 'grow': '진화'}
JOB_KEYS = {name: key for key, name in JOBS.items()}
NAMES = '결과물에|지키기|우리\\s*끼리|따로|백그라운드(?:\\s*시스템)?|프로젝트|기능\\s*보완|진화'
PREFIX = re.compile(r'(?m)^[ \t]*(결과물에|지키기|우리[ \t]*끼리|따로)[ \t]*[:：]')
EXTRA = re.compile(r'(?:[\s,.·;/]|으로|로|해\s*줘|옮겨\s*줘|바꿔\s*줘)*')  # 고침 말씀에 붙어도 되는 말
FIX = re.compile(r'((?:\d+[ \t]*번?[\s,·]*)+)(?:은|는|을|를|도)?\s*(' + NAMES + '|그대로)')
RUN, SHORT = 20, 4  # 원문과 이만큼(빈칸 · 글머리를 빼고 센 글자) 똑같이 이어지면 옮겨 적은 것으로 본다. 그보다 짧은 조각은 통째로 본다
MAX_BODY = 2000


class Stop(Exception):
    """사람에게 그대로 보여 줄 막힘."""


def key_of(name):
    return KEYS.get(re.sub(r'\s+', '', name))


def job_of(name):
    return JOB_KEYS.get(re.sub(r'\s+|시스템$', '', name.strip()))


def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M')


def home(lec):
    return pathlib.Path(lec).joinpath(*HOME)


@contextlib.contextmanager
def locked(lec):
    import workpacks
    home(lec).mkdir(parents=True, exist_ok=True)
    lock = workpacks.Lock(lec)
    lock.p = home(lec) / (BOOK + '.lock')
    try:
        lock.__enter__()
    except ValueError:
        raise Stop('다른 창에서 말씀 분류를 고치는 중입니다 — 잠시 뒤 다시 실행합니다') from None
    try:
        yield
    finally:
        lock.__exit__()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    spare = path.with_name(path.name + '.tmp')
    spare.write_bytes(text.encode('utf-8'))
    os.replace(spare, path)


def load(lec):
    """분류 기록. 없으면 None(말씀 분류를 쓰지 않는 작업폴더)."""
    path = home(lec) / BOOK
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_bytes().decode('utf-8-sig'))
        if not isinstance(doc['before'], list) or not isinstance(doc['sorted'], dict) or any(p['bin'] not in BINS for p in doc['pieces']):
            raise ValueError('꼴이 다름')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Stop(f'말씀 분류 기록을 읽지 못했습니다: {path} ({type(exc).__name__}: {exc})') from None
    return doc


def need(lec):
    doc = load(lec)
    if doc is None:
        raise Stop('아직 나눈 말씀이 없습니다 — add 로 시작합니다')
    return doc


def save(lec, doc):
    write(home(lec) / BOOK, json.dumps(doc, ensure_ascii=False, indent=1) + NL)


def renew_board(lec, engine=pathlib.Path(__file__)):
    """프로젝트 현황판을 새로 만든다(말씀 카드의 칸) → 만들었으면 True. 현황판이나 그 도구가 없으면 아무것도 하지 않는다.
    레포에 도구가 있으면 이 스크립트가 그 레포의 것일 때만 돌리고(깔린 엔진이 남의 레포의 프로그램을 돌리지 않게), 없으면 엔진에 함께 실린 것을 쓴다."""
    board = pathlib.Path(lec).resolve() / 'materials' / '00_현황판.json'
    root = next((p for p in board.parents if (p / '.git').exists()), None)
    tool = root and root / 'scripts' / 'project-board' / 'build_board.py'
    if tool and tool.is_file():
        tool = tool if root in engine.resolve().parents else None
    else:
        tool = engine.resolve().parents[1] / 'project-board' / 'build_board.py'
    if not tool or not tool.is_file() or not board.is_file():
        return False
    try:
        r = subprocess.run([sys.executable, '-X', 'utf8', str(tool), str(board)], cwd=root or board.parent, capture_output=True, timeout=120)
        why = '' if r.returncode == 0 else (r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-400:] or f'종료 {r.returncode}'
    except (OSError, subprocess.SubprocessError) as exc:
        why = str(exc)
    if why:
        print(f'(AI 에게) 말씀은 나눠 두었지만 현황판의 말씀 카드는 아직 옛것입니다 — 고친 뒤 현황판을 다시 만듭니다: {why}', file=sys.stderr)
    return not why


def asked(lec, led=None):
    """장부의 말씀 {번호: 요청}. led 는 부른 쪽이 이미 읽은 장부."""
    import workpacks
    if led is None:
        if not workpacks.ledger_path(lec).exists():
            return {}
        led = workpacks.load(lec)
    return {r['id']: r for r in led['requests']}


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def begin(lec):
    """말씀 분류를 시작한다. 그 전에 있던 말씀은 나누지 않고 둔다(나누고 싶으면 add)."""
    if load(lec) is None:
        with locked(lec):
            if load(lec) is None:
                save(lec, {'v': 1, 'before': sorted(asked(lec)), 'sorted': {}, 'pieces': []})
        renew_board(lec)


def left(lec, doc, led=None):
    """아직 나누지 않은(또는 나눈 뒤 원문이 달라진) 말씀 번호. 작업이 필요 없다고 까닭을 적은 말씀은 묻지 않는다."""
    return [rid for rid, r in asked(lec, led).items() if not str(r.get('no_work') or '').strip() and doc['sorted'].get(rid) != sha(r['text']) and (rid in doc['sorted'] or rid not in doc['before'])]


def hear(lec, text):
    """장부에 없는 말씀을 원문 그대로 올린다 → 요청 번호. 요청 기록(현황판)이 먼저 올렸거나 방금 올린 같은 말씀이면 그 번호."""
    import workpacks as WP
    text = text.replace('\r\n', NL).strip(NL)
    if not text.strip():
        raise Stop('말씀 원문이 비었습니다')
    begin(lec)
    doc, path, source = load(lec), home(lec) / HEARD, '/'.join(HOME + (HEARD,))
    with WP.Lock(lec):
        led = WP.load(lec, create=True)
        errors = WP.sync(lec, led)[1]
        same = next((r['id'] for r in led['requests'] if r['text'] == text and r['id'] in left(lec, doc, led)), None)
        if not same and not errors:
            rows = json.loads(path.read_bytes().decode('utf-8'))['requests'] if path.is_file() else []
            taken = {r['id'] for r in led['requests'] + rows}
            same = next(f'M{n:02d}' for n in range(1, len(taken) + 2) if f'M{n:02d}' not in taken)
            write(path, json.dumps({'requests': rows + [{'id': same, 'text': text, 'date': now()[:10]}]}, ensure_ascii=False, indent=1) + NL)
            if source not in led['request_sources']:
                led['request_sources'].append(source)
            errors = WP.sync(lec, led)[1]
        if errors:
            raise Stop('말씀을 장부에 올리지 못했습니다 — ' + ' · '.join(errors))
        WP.save(lec, led)
    return same


# ---------- 나누기 ----------

def read_split(text):
    """나눔 파일 → {요청 번호: [(칸, 헷갈림, 첫 말, 낱말, 까닭, 작업 종류)]}"""
    out, rid, main = {}, None, None
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith('#'):
            rid, _, kind = (x.strip() for x in line.strip('# \t').partition('|'))
            main = job_of(kind)
            if kind and not main:
                raise Stop(f'모르는 작업 종류입니다: {kind!r} — {" · ".join(JOBS.values())}')
            if rid in out:
                raise Stop(f'{rid} 이(가) 나눔 파일에 두 번 있습니다')
            out[rid] = []
            continue
        cell = [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', line)]
        bin_, _, kind = (x.strip() for x in cell[0].partition('·'))
        key, job = key_of(bin_.rstrip('? ')), job_of(kind.rstrip('? ')) if kind else main
        if rid is None or key is None or len(cell) < 2 or not cell[1] or kind and not job:
            raise Stop(f'나눔 파일의 줄을 읽지 못했습니다: {line!r} — 「# R46 | 프로젝트」 아래에 「칸 | 첫 말 | 낱말 | 까닭」')
        if not job:
            raise Stop(f'{rid}: 작업 종류가 없습니다 — 「# {rid} | 프로젝트」 처럼 적습니다({" · ".join(JOBS.values())})')
        words = [w for w in re.split(r'\s*,\s*', cell[2]) if w] if len(cell) > 2 else []
        out[rid].append((key, '?' in cell[0], cell[1], words, ' | '.join(cell[3:]), job))
    if not out or not all(out.values()):
        raise Stop('나눔 파일에 조각이 없는 말씀이 있습니다')
    return out


def cut(rid, text, rows):
    """말씀 하나를 첫 말마다 자른다 — 빠진 글이 없게 처음부터 끝까지."""
    spots = []
    for _, _, start, *_ in rows:
        pattern = re.compile(r'\s+'.join(map(re.escape, start.split())))
        found = [m.start() for m in pattern.finditer(text, spots[-1] + 1 if spots else 0)]
        if not found:
            raise Stop(f'{rid}: 「{start}」 을(를) 말씀에서(앞 조각 뒤에서) 찾지 못했습니다 — 원문의 글자 그대로 적습니다')
        if len(found) > 1 and found[0] != len(text) - len(text.lstrip()):
            raise Stop(f'{rid}: 「{start}」 이(가) {len(found)}번 나옵니다 — 한 번만 나오게 더 길게(다음 조각의 말까지 이어도 됩니다) 적습니다')
        spots.append(found[0])
    if text[:spots[0]].strip():
        raise Stop(f'{rid}: 말씀의 앞부분이 빠졌습니다 — 「{text[:spots[0]].strip()[:40]}」')
    named = []  # 사용자가 칸 이름을 붙이신 줄 [(처음, 끝, 칸)]
    for m in PREFIX.finditer(text):
        end = text.find(NL, m.end())
        named.append((m.start(1), len(text) if end < 0 else end, key_of(m[1])))
        if m.start(1) not in spots:
            raise Stop(f'{rid}: 「{m[1]}:」 로 시작한 말씀은 거기서 조각을 나눕니다')
    for _, end, key in named:
        after = len(text[:end]) + len(text[end:]) - len(text[end:].lstrip())
        if text[end:].strip() and after not in spots:
            raise Stop(f'{rid}: 「{BINS[key]}:」 를 붙이신 줄 다음은 새 조각으로 나눕니다 — 「{text[after:after + 20]}」')
    out = []
    for (key, ask, _, words, why, job), at, end in zip(rows, spots, spots[1:] + [len(text)]):
        told_bin = next((k for a, b, k in named if a <= at < b), None)
        piece = {'from': rid, 'spot': at, 'text': text[at:end].strip(), 'bin': told_bin or ('own' if ask else key), 'by': '사용자' if told_bin else 'AI',
                 'why': why, 'words': words, 'job': job, 'job_by': 'AI', 'at': now()}
        if ask and not told_bin:
            piece.update(ask=True, guess=key)
        if piece['bin'] == 'own' and not words:
            raise Stop(f'{rid}: 「우리끼리」 에 두는 조각에는 새면 드러날 낱말을 적습니다 — 「{piece["text"][:30]}」')
        if any(len(w) < 2 for w in words):
            raise Stop(f'{rid}: 낱말은 두 글자부터입니다 — {" · ".join(words)}')
        out.append(piece)
    return out


def mine(p):
    """사용자가 칸이나 작업 종류를 정하신 조각인가."""
    return '사용자' in (p['by'], p.get('job_by'))


def kind(lec, text):
    """AI 가 작업 종류를 적는다 「R46 프로젝트, 31 진화」 → 적은 조각. 사용자가 정하신 것은 그대로 둔다. 하나라도 못 읽으면 아무것도 적지 않는다."""
    rows = [x.split(None, 1) for x in re.split(r'[,\n]', text) if x.strip()]
    with locked(lec):
        doc, out = need(lec), []
        for row in rows:
            job = job_of(row[1]) if len(row) == 2 else None
            hits = [p for p in doc['pieces'] if row[0] in (p['from'], str(p['n']))]
            if not job or not hits:
                raise Stop(f'읽지 못했습니다: {" ".join(row)!r} — 「R46 프로젝트, 31 진화」 처럼 있는 번호와 {" · ".join(JOBS.values())} 가운데 하나를 적습니다')
            for p in hits:
                if p.get('job_by') != '사용자':
                    p.update(job=job, job_by='AI')
                    out.append(p)
        if not rows:
            raise Stop('「R46 프로젝트, 31 진화」 처럼 적습니다')
        save(lec, doc)
    return list({p['n']: p for p in out}.values())


def catch_up(lec):
    """요청 기록(현황판)에 새로 이은 말씀을 장부에 올린다. 장부가 없으면 만든다 — 새 프로젝트의 첫 말씀도 바로 나눈다."""
    import workpacks as WP
    with WP.Lock(lec):
        led = WP.load(lec, create=True)
        errors = WP.sync(lec, led)[1]
        if errors:
            raise Stop('말씀을 장부에 올리지 못했습니다 — ' + ' · '.join(errors))
        WP.save(lec, led)


def add(lec, split, again=False):
    """→ 이번에 나눈 조각"""
    said = asked(lec)
    if any(rid not in said for rid in split):
        catch_up(lec)
        said = asked(lec)
    with locked(lec):
        doc = load(lec) or {'v': 1, 'before': sorted(said), 'sorted': {}, 'pieces': []}
        new = []
        for rid, rows in split.items():
            if rid not in said:
                raise Stop(f'장부에 없는 말씀입니다: {rid} — 요청 기록(현황판)에 먼저 적습니다')
            if rid in doc['sorted'] and not again:
                raise Stop(f'{rid} 은(는) 이미 나눴습니다 — 사용자가 고친 것은 fix, AI 가 다시 나누려면 --again')
            fresh = cut(rid, said[rid]['text'], rows)
            same = doc['sorted'].get(rid) == sha(said[rid]['text'])
            old = {}  # 글이 같은 조각이 여럿이면 원문의 같은 자리끼리(원문이 달라졌으면 나온 차례대로) 짝짓는다
            for p in doc['pieces']:
                if p['from'] == rid:
                    old.setdefault(p['text'], []).append(p)
            at = next((i for i, p in enumerate(doc['pieces']) if p['from'] == rid), len(doc['pieces']))
            doc['pieces'] = [p for p in doc['pieces'] if p['from'] != rid]
            for p in fresh:
                was = next((q for q in old.get(p['text'], []) if not same or q['spot'] == p['spot']), None)
                if was:
                    old[p['text']].remove(was)
                    p['words'] = was['words'] if was.get('reworded') else p['words'] or was['words']
                    p.update({k: was[k] for k in ('reworded',) if k in was})
                if was and was['by'] == '사용자':
                    p.update({k: was[k] for k in ('bin', 'by') if k in was})
                    p.pop('ask', None)
                if was and was.get('job_by') == '사용자':
                    p.update(job=was['job'], job_by='사용자')
                if was and mine(was):
                    p.update({k: was[k] for k in ('history', 'board') if k in was})
                doc['top'] = doc.get('top', 0) + (not was)
                p['n'] = was['n'] if was else doc['top']
            lost = [p for rest in old.values() for p in rest if mine(p)]
            if lost:
                raise Stop(f'{lost[0]["n"]}번은 사용자가 정하신 조각입니다 — 그 조각은 그대로 두고 나눕니다: 「{lost[0]["text"][:40]}」')
            doc['pieces'][at:at] = fresh
            doc['sorted'][rid] = sha(said[rid]['text'])
            new += fresh
        save(lec, doc)
    return new


def moves_of(text):
    """「34 우리끼리, 31 결과물에」 → [(번호, 칸 이름)]. 읽지 못한 말이 남으면 아무것도 하지 않게 멈춘다."""
    moves = [(int(n), m[2]) for m in FIX.finditer(text) for n in re.findall(r'\d+', m[1])]
    if not moves or not EXTRA.fullmatch(FIX.sub('', text)):
        raise Stop(f'읽지 못했습니다: {text!r} — 「34 우리끼리, 31 결과물에」처럼 번호와 칸 이름만 적습니다')
    return moves


def sides(p):
    """현황판에서 옮기셨지만 AI 가 아직 받지 않은 것 — bin(말씀의 칸) · job(작업 종류)."""
    return ['bin'] if p.get('board') is True else p.get('board') or []


def seen(lec, text):
    """현황판에서 옮기신 것을 받았다고 적는다 → 그 사이 또 옮기셔서 남겨 둔 조각"""
    moves = moves_of(text)
    with locked(lec):
        doc = need(lec)
        now_ = {p['n']: p for p in doc['pieces']}
        for n, name in moves:
            p, side = now_.get(n), 'job' if job_of(name) else 'bin'
            if p and p.get(side) == (job_of(name) or key_of(name)):
                left_ = [s for s in sides(p) if s != side]
                p.update(board=left_) if left_ else p.pop('board', None)
        save(lec, doc)
    return [now_[n] for n, _ in moves if n in now_ and now_[n].get('board')]


def fix(lec, text, board=False):
    """사용자가 고친 것 「34 우리끼리, 31 결과물에」 → 바뀐 조각. 현황판에서 고친 것은 AI 가 받을 때까지 board 로 남긴다(말씀 훅이 알린다)."""
    moves = moves_of(text)
    with locked(lec):
        doc = need(lec)
        pieces = {p['n']: p for p in doc['pieces']}
        gone = [str(n) for n, _ in moves if n not in pieces]
        if gone:
            raise Stop('없는 번호입니다: ' + ' · '.join(gone))
        for n, name in moves:
            p, job = pieces[n], job_of(name)
            side, key = ('job', job) if job else ('bin', key_of(name) or p['bin'])  # 「그대로」 는 확인만
            p.setdefault('history', []).append({'at': now(), 'was': p.get(side), 'to': key})
            if job:
                p.update(job=job, job_by='사용자')
            else:
                p.update(bin=key, by='사용자')
                p.pop('ask', None)
            wait = [s for s in sides(p) if s != side] + ([side] if board else [])
            p.pop('board', None)
            if wait:
                p['board'] = wait
        save(lec, doc)
    return [pieces[n] for n in dict.fromkeys(n for n, _ in moves)]


def line_of(p, full=False):
    text = ' '.join(p['text'].split())
    text = text if full or len(text) <= 60 else text[:59] + '…'
    maybe = f' — 「{BINS[p["guess"]]}」 일 수도 있습니다' if p.get('ask') and p.get('guess') not in (None, 'own') else ''
    job = f' · {JOBS[p["job"]]}' if p.get('job') in JOBS else ''
    return f'{p["n"]} {BINS[p["bin"]]}{"(확인)" if p.get("ask") else ""}{job} · {text}{maybe}'


# ---------- 새는지 보기 ----------

def flat(text):
    from isolated_writer import PARAGRAPH, squeeze
    return NL.join(squeeze(x) for x in PARAGRAPH.split(text)).lower()


def dull(doc):
    """「결과물에」 말씀에도 있어 찾을 수 없는 낱말 [(번호, 낱말)]"""
    put = flat((NL * 2).join(p['text'] for p in doc['pieces'] if p['bin'] == 'put'))
    return [(p['n'], w) for p in doc['pieces'] if p['bin'] in ('own', 'side') for w in p['words'] if flat(w) in put]


def leaks(doc, text, bins=('own', 'side'), given=False):
    """글에 드러난 말씀 [(조각, 드러난 말)] — 적어 둔 낱말, 또는 원문을 그대로 옮긴 곳. given 은 「지키기」 말씀을 그대로 적어도 되는 글(집필 지시문)."""
    whole, skip = flat(text), set(dull(doc))
    kept = [x for p in doc['pieces'] if given and p['bin'] == 'keep' for x in flat(p['text']).split(NL) if x]
    fine = NL.join([flat((NL * 2).join(p['text'] for p in doc['pieces'] if p['bin'] == 'put'))] + kept)

    def shown(word):
        rest = whole
        for part in kept:  # 그 낱말이 든 「지키기」 말씀을 그대로 적은 자리는 뺀다
            rest = rest.replace(part, NL) if word in part else rest
        return word in rest
    out = []
    for p in (p for p in doc['pieces'] if p['bin'] in bins):
        seen = [w for w in p['words'] if p['bin'] in ('own', 'side') and (p['n'], w) not in skip and shown(flat(w))]
        raw = flat(p['text'])
        size = min(RUN, len(raw))
        runs = (raw[i:i + size] for i in range(len(raw) - size + 1) if size >= SHORT or raw in whole.split(NL))
        run = next((r for r in runs if r in whole and r not in fine), None)
        out += [(p, w) for w in seen] or ([(p, run)] if run else [])
    return out


def told(rows, where, text):
    """드러난 곳마다 사람이 찾을 수 있게 그 문장을 함께 적는다."""
    from isolated_writer import PARAGRAPH
    parts = [(' '.join(x.split()), flat(x)) for x in PARAGRAPH.split(text)]
    out = []
    for p, w in rows:
        found = [raw for raw, plain in parts if flat(w) in plain]
        line = found[0] if found else ''
        at = max(0, line.lower().find(w.lower()) - 24)
        out.append(f'{where}: {p["n"]}번 「{BINS[p["bin"]]}」 말씀 — {"…" if at else ""}{line[at:at + 70]}{"…" if len(line) > at + 70 else ""} (「{w}」{f" {len(found)}곳" if len(found) > 1 else ""})')
    return out


def open_lines(lec, led=None):
    """나누지 않은 말씀이 있으면 그 까닭(작업 분할 장부의 관문이 부른다). 말씀 분류를 쓰지 않는 작업폴더는 빈 목록."""
    try:
        doc = load(lec)
        rest = left(lec, doc, led) if doc else []
    except Stop as exc:
        return [f'[말씀] {exc}']
    return [f'[말씀] 나누지 않은 말씀: {" · ".join(rest)} — sayings.py add 로 네 칸에 나눠 사용자에게 보여 드립니다(스킬 3.0 의 0-0)'] if rest else []


def brief_problems(lec, briefs):
    """격리 집필자에게 줄 글({단위: 지시문})에 「우리끼리 · 따로」 가 섞였는가."""
    doc = load(lec)
    if not doc:
        return []
    return open_lines(lec) + [e for uid, text in briefs.items() for e in told(leaks(doc, text, given=True), f'{uid} 지시문에 샘', text)]


def digest(doc):
    return sha(json.dumps([[p['n'], p['bin'], p['text'], p['words']] for p in doc['pieces']], ensure_ascii=False))


def check(lec, outputs=()):
    """→ (문제, 알림). 완성본까지 보고 문제가 없으면 본 것을 적어 둔다."""
    import isolated_writer as IW
    doc = load(lec)
    if not doc:
        return [], []
    err = open_lines(lec)
    note = [f'{n}번의 「{w}」 은(는) 「결과물에」 말씀에도 있어 찾지 않습니다 — words {n} 로 다른 낱말을 적습니다' for n, w in dull(doc)]
    none = [str(p['n']) for p in doc['pieces'] if p.get('job') not in JOBS]
    note += [f'작업 종류를 적지 않은 말씀: {" · ".join(none)} — kind "{none[0]} 프로젝트" 로 적습니다'] if none else []
    note += [f'{p["n"]}번 「우리끼리」 말씀에 새면 드러날 낱말이 없습니다 — words {p["n"]} 로 적습니다' for p in doc['pieces'] if p['bin'] == 'own' and not p['words']]
    if not outputs:
        return err, note
    files, before = IW.output_marks(lec, outputs), digest(doc)
    for path in map(pathlib.Path, outputs):
        text = IW.document_text(path)
        err += told(leaks(doc, text), f'완성본에 샘 · {path.name}', text)
        note += told(leaks(doc, text, ('keep',)), f'조건을 그대로 옮겨 적음 · {path.name}', text)
    if not err:
        with locked(lec):
            doc = need(lec)
            if digest(doc) != before:
                raise Stop('보는 동안 말씀의 칸이 바뀌었습니다 — 다시 봅니다')
            past = doc.get('checked') or {}
            doc['checked'] = {'digest': before, 'at': now(), 'files': {**(past.get('files', {}) if past.get('digest') == before else {}), **files}}
            save(lec, doc)
    return err, note


def final_lines(lec, led=None):
    """끝 검사 — 지금 완성본으로 「우리끼리」 가 새지 않았는지 보았는가."""
    import isolated_writer as IW
    lec, err = pathlib.Path(lec), open_lines(lec, led)
    doc = None if err else load(lec)
    bins = {p['bin'] for p in doc['pieces']} if doc else set()
    if not bins & {'own', 'side'}:
        return err
    # 글을 짓는 작업의 산출물로 적어 둔 파일은 모두 보았어야 한다. 적어 둔 것이 없으면 결과물에 들어갈 말씀이 있을 때 하나라도 보았어야 한다
    papers = [pathlib.Path(IW.project_root(lec)) / o for p in (led or {}).get('packages', []) if p.get('text_output') == 'author' and p.get('state') == 'done'
              for o in p.get('output_paths') or [] if pathlib.PurePosixPath(o).suffix.lower() in (*IW.BODY, *IW.PLAIN, '.csv')]
    if not papers and 'put' not in bins:
        return err
    past = doc.get('checked') or {}
    files = past.get('files', {}) if past.get('digest') == digest(doc) else {}
    good = {(lec / f).resolve() for f, s in files.items() if IW.file_sha(lec / f) == s}
    stale = [pathlib.PurePosixPath(f).name for f in files if (lec / f).is_file() and (lec / f).resolve() not in good]
    blind = [p.name for p in papers if p.resolve() not in good]
    if blind if papers else stale or not good:
        names = ' · '.join(blind if papers else stale) or '완성본'
        err.append(f'[말씀] 「우리끼리 · 따로」 말씀이 새지 않았는지 보지 않았습니다(또는 그 뒤에 바뀌었습니다): {names} — sayings.py check --in <완성본>')
    return err


def reader_text(doc, outputs):
    import isolated_writer as IW
    rows = ['아래 「숨길 사정」이 「완성본」에 드러나는 곳을 찾아 주십시오. 낱말이 달라도 뜻이 같으면 찾습니다. 문장을 고쳐 쓰지는 않습니다.',
            '찾은 곳마다 한 줄씩 「번호 | 완성본의 문장 그대로 | 드러난 까닭」 으로 적고, 하나도 없으면 「없음」 이라고만 적습니다.', '', '## 숨길 사정', '']
    rows += [f'{p["n"]} | {" ".join(p["text"].split())}' for p in doc['pieces'] if p['bin'] in ('own', 'side')]
    for path in map(pathlib.Path, outputs):
        rows += ['', f'## 완성본 — {path.name}', '', re.sub(r'\n\s*\n+', NL, IW.document_text(path)).strip()]
    return NL.join(rows) + NL


# ---------- 현황판에서 고치기 ----------

def board_of(lec):
    """→ (레포, 현황판 HTML, 열어도 되는 자리). 현황판에 보이는 것만 연다: 결과물 · 안에서 여는 HTML 의 폴더."""
    data = pathlib.Path(lec).resolve() / 'materials' / '00_현황판.json'
    root = next((p for p in data.parents if (p / '.git').exists()), None)
    if root is None or not data.is_file():
        raise Stop('프로젝트 현황판이 없습니다 — 대화창에 「34 우리끼리」처럼 답하시면 옮깁니다')
    d = json.loads(data.read_bytes().decode('utf-8-sig'))
    spots = [root / o['path'] for o in d.get('outputs') or [] if o.get('path')] + [(root / t['source']).parent for t in d.get('tabs') or []]
    return root, (data.parent / d['out']).resolve(), [p.resolve() for p in spots]


def make_server(lec, port=0):
    """이 PC 안에서만 여는 현황판 → (서버, 주소). 말씀 카드의 칸을 누르면 바로 저장된다. 열쇠가 없거나 다른 웹 페이지가 보낸 요청은 거절한다."""
    import hmac
    import http.server
    import mimetypes
    import secrets
    import threading
    from urllib.parse import quote, unquote
    root, page, _ = board_of(lec)
    token, redraw = secrets.token_urlsafe(24), threading.Lock()

    class Server(http.server.ThreadingHTTPServer):
        allow_reuse_address = False
        daemon_threads = True

        def handle_error(self, request, client_address):
            pass  # 브라우저가 연결을 먼저 끊은 것 — 대화창에 오류를 쏟지 않는다

    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *args):
            pass

        def reply(self, code, body, kind='application/json'):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            for k, v in (('Content-Type', kind + ('; charset=utf-8' if kind.startswith('text/') or kind.endswith('json') else '')), ('Content-Length', str(len(data))), ('Cache-Control', 'no-store'),
                         ('X-Content-Type-Options', 'nosniff'), ('X-Frame-Options', 'DENY'), ('Referrer-Policy', 'no-referrer')):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def here(self):
            return self.headers.get_all('Host') == [f'127.0.0.1:{self.server.server_port}']

        def do_GET(self):
            file = (root / unquote(self.path.split('?')[0]).lstrip('/')).resolve()
            try:
                spots = [page] + board_of(lec)[2]
                if not (self.here() and file.is_file() and root in file.parents and any(s == file or s in file.parents for s in spots)):
                    return self.reply(404, {'error': '없는 자리입니다'})
                self.reply(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            except (Stop, OSError, ValueError, KeyError) as exc:
                self.reply(500, {'error': str(exc)})

        def do_POST(self):
            size = self.headers.get('Content-Length') or ''
            mine = hmac.compare_digest((self.headers.get('X-Said-Key') or '').encode('utf-8', 'replace'), token.encode())
            if not (mine and self.here() and self.path == '/fix' and self.headers.get_all('Origin') == [f'http://127.0.0.1:{self.server.server_port}']
                    and re.fullmatch('[0-9]{1,4}', size) and int(size) <= MAX_BODY):
                return self.reply(403, {'error': '받지 않은 요청입니다'})
            try:
                said = json.loads(self.rfile.read(int(size)).decode('utf-8'))
                number, side = said['n'], 'job' if 'job' in said else 'bin'
                name = (JOBS if side == 'job' else BINS)[said[side]]
                if type(number) is not int or number < 1:
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                return self.reply(400, {'error': '번호와 칸을 읽지 못했습니다'})
            try:
                fix(lec, f'{number} {name}', board=True)
                self.reply(200, {'n': number, side: said[side]})
            except (Stop, OSError) as exc:
                return self.reply(409, {'error': str(exc)})
            with redraw:  # 답을 먼저 드리고 현황판은 한 번에 하나씩 새로 만든다
                renew_board(lec)

    server = Server(('127.0.0.1', port), Handler)
    return server, f'http://127.0.0.1:{server.server_port}/{quote(page.relative_to(root).as_posix())}#k={token}'


# ---------- 명령 ----------

COMMANDS = ('begin', 'add', 'show', 'fix', 'kind', 'seen', 'words', 'left', 'serve', 'check', 'reader')


def options(argv):
    pos, opt, i = [], {}, 0
    while i < len(argv):
        a = argv[i]
        if a in ('--again', '--full'):
            opt[a[2:]] = True
        elif a in ('--lecture', '--file', '--said-file', '--bin', '--job', '--minutes', '--port') and i + 1 < len(argv):
            i += 1
            opt[a[2:]] = argv[i]
        elif a == '--in' and i + 1 < len(argv):
            i += 1
            opt.setdefault('in', []).append(argv[i])
        elif a.startswith('--'):
            raise Stop(f'모르는 옵션이거나 값이 빠졌습니다: {a}')
        else:
            pos.append(a)
        i += 1
    return pos, opt


def command(argv):
    name = argv[0] if argv else ''
    pos, opt = options(argv[1:])
    if name not in COMMANDS or not opt.get('lecture'):
        print(__doc__)
        return 2
    lec, outputs = pathlib.Path(opt['lecture']), opt.get('in') or []
    if not lec.is_dir():
        raise Stop(f'작업폴더가 없습니다: {lec}')
    if name == 'begin':
        begin(lec)
        print(f'말씀 분류: {home(lec) / BOOK}')
        return 0
    if name == 'add':
        if not opt.get('file'):
            raise Stop('나눔 파일을 --file 로 줍니다')
        raw = sys.stdin.buffer.read() if opt['file'] == '-' else pathlib.Path(opt['file']).read_bytes()
        split = read_split(raw.decode('utf-8-sig'))
        if (THIS in split) != ('said-file' in opt):
            raise Stop(f'장부에 없는 말씀은 나눔 파일에 「# {THIS}」 로 적고 원문을 --said-file 로 함께 줍니다')
        if THIS in split:
            rid = hear(lec, pathlib.Path(opt['said-file']).read_bytes().decode('utf-8-sig'))
            split = {rid if k == THIS else k: rows for k, rows in split.items()}
        new = add(lec, split, opt.get('again'))
        print(f'말씀을 이렇게 나눴습니다 — 틀린 것만 「{new[0]["n"]} 우리끼리」처럼 답하시면 바로 옮깁니다.')
        print(NL.join(line_of(p) for p in new))
        for n, w in dull(need(lec)):
            if n in {p['n'] for p in new}:
                print(f'(AI 에게) {n}번의 「{w}」 은(는) 「결과물에」 말씀에도 있어 찾지 못합니다 — words {n} 로 바꿉니다', file=sys.stderr)
        renew_board(lec)
        return 0
    if name == 'check':
        doc = load(lec)
        if doc is None:
            print('말씀 분류를 쓰지 않는 작업폴더입니다')
            return 0
        err, note = check(lec, outputs)
        print(NL.join(['알림: ' + x for x in note] + ['문제: ' + e for e in err]) or '문제 없음')
        waiting = sum(bool(p.get('ask')) for p in doc['pieces'])
        print(' · '.join(f'{v} {sum(p["bin"] == k for p in doc["pieces"])}' for k, v in BINS.items()) + (f' · 헷갈려 「우리끼리」 에 둔 것 {waiting}(결과물에 넣지 않으면 됨 — 따로 여쭙지 않음)' if waiting else ''))
        return 1 if err else 0
    doc = need(lec)
    if name == 'fix':
        for p in fix(lec, ' '.join(pos)):
            print(f'옮겼습니다 — {line_of(p)}')
            if p['bin'] == 'own' and not p['words']:
                print(f'(AI 에게) 새면 드러날 낱말을 적습니다 — words {p["n"]} "낱말, 낱말"', file=sys.stderr)
        renew_board(lec)
    elif name == 'kind':
        done = kind(lec, ' '.join(pos))
        print(f'작업 종류를 적었습니다 — 조각 {len(done)}개')
        renew_board(lec)
    elif name == 'seen':
        again = seen(lec, ' '.join(pos))
        print(NL.join(f'그 사이 또 옮기셨습니다 — {line_of(p)}' for p in again) or '받았다고 적었습니다')
        return 1 if again else 0
    elif name == 'words':
        words = [w for w in re.split(r'\s*,\s*', pos[1].strip()) if w] if len(pos) == 2 and pos[0].isdigit() else []
        with locked(lec):
            doc = need(lec)
            mine = [p for p in doc['pieces'] if words and p['n'] == int(pos[0])]
            if not mine or any(len(w) < 2 for w in words):
                raise Stop('words <번호> "낱말, 낱말" — 있는 번호와 두 글자부터의 낱말을 적습니다')
            mine[0].update(words=words, reworded=True)  # 다시 나눠도 나눔 파일의 낱말로 되돌아가지 않는다
            save(lec, doc)
        print(f'{pos[0]}번 낱말: {" · ".join(words)}')
    elif name == 'show':
        key, job = key_of(opt.get('bin', '')), job_of(opt.get('job', ''))
        if opt.get('bin') and not key or opt.get('job') and not job:
            raise Stop(f'모르는 칸입니다: {opt["job"] if key or not opt.get("bin") else opt["bin"]}')
        rows = [p for p in doc['pieces'] if (not pos or p['from'] in pos) and (not key or p['bin'] == key) and (not job or p.get('job') == job)]
        print(NL.join(line_of(p, opt.get('full')) for p in rows) or '해당하는 말씀이 없습니다')
    elif name == 'left':
        rest, older = left(lec, doc), len(set(doc['before']) - set(doc['sorted']))
        print('나누지 않은 말씀: ' + (' · '.join(rest) or '없음') + (f' (분류를 시작하기 전 말씀 {older}개는 나누지 않고 둠)' if older else ''))
        return 1 if rest else 0
    elif name == 'reader':
        if not outputs:
            raise Stop('완성본을 --in 으로 줍니다')
        write(home(lec) / READER, reader_text(doc, outputs))
        print(f'{home(lec) / READER}{NL}새 탭의 다른 AI 에게 이 글만 그대로 줍니다(Orca — 스킬 3.2-2). 돌아온 곳을 고치고 check --in 을 다시 합니다')
    else:
        import threading
        server, url = make_server(lec, int(opt.get('port') or 0))
        minutes = float(opt.get('minutes') or 480)
        print(f'현황판: {url}{NL}(이 PC 에서만 열립니다 — 말씀 카드의 칸을 누르면 바로 저장됩니다. {minutes:g}분 뒤 닫힙니다)', flush=True)
        timer = threading.Timer(minutes * 60, server.shutdown)
        timer.daemon = True
        timer.start()
        with contextlib.suppress(KeyboardInterrupt):
            server.serve_forever()
        server.server_close()
    return 0


def main(argv):
    if argv[:1] == ['selftest']:
        return selftest()
    from isolated_writer import Blocked
    try:
        return command(argv)
    except (Stop, Blocked) as exc:
        print(exc)
    except (OSError, ValueError) as exc:
        print(f'{type(exc).__name__}: {exc}')
    return 1


def selftest():
    import http.client
    import io
    import tempfile
    import threading
    import workpacks as WP
    fails = []

    def ok(good, what):
        print(('ok   ' if good else 'FAIL ') + what)
        if not good:
            fails.append(what)

    def stopped(run, word):
        try:
            run()
        except Stop as exc:
            return word in str(exc)
        return False

    def quiet(argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            return main(argv), out.getvalue()

    with tempfile.TemporaryDirectory() as td:
        lec = pathlib.Path(td) / '가상강의'
        (lec / 'materials').mkdir(parents=True)
        said = {'R01': '옛 말씀', 'R02': '부제는 빈칸으로. 새로 내면 복잡해지니까 모두 고친 항목에 차례대로 써 줘.\n제출 날짜는 3월 13일.',
                'R03': '우리끼리: 작년엔 신청이 모자라서 고치는 거야. 모임 이름은 두 달 모두 함께 걷는 아침II로 맞춰.\n이건 무슨 뜻이야?', 'R04': '필요 없는 일'}

        def ledger(*ids):
            led = WP.new_ledger(lec)
            led['requests'] = [dict({'id': i, 'text': said[i], 'sha256': sha(said[i]), 'sources': []}, **({'no_work': '시험'} if i == 'R04' else {})) for i in ids]
            WP.ledger_path(lec).write_text(json.dumps(led, ensure_ascii=False), encoding='utf-8')
        ok(open_lines(lec) == [] and final_lines(lec) == [] and check(lec) == ([], []) and brief_problems(lec, {'1': '가'}) == [], '말씀 분류를 쓰지 않는 작업폴더는 막지 않음')
        ledger('R01')
        begin(lec)
        ok(load(lec)['before'] == ['R01'] and open_lines(lec) == [], '시작하기 전에 있던 말씀은 나누지 않고 둠')
        ledger('R01', 'R02', 'R03', 'R04')
        begin(lec)
        ok(left(lec, load(lec)) == ['R02', 'R03'] and 'R02 · R03' in open_lines(lec)[0], '새 말씀은 나눌 때까지 막고, 작업이 필요 없는 요청은 뺌')

        good = '# R02 | 프로젝트\n지키기 | 부제는\n우리끼리 | 새로  내면 | 복잡 | 속사정\n지키기 | 모두 고친\n결과물에? | 제출 날짜는 | 제출 날짜'
        for text, word, what in (
                (good.replace('지키기 | 부제는\n', ''), '앞부분', '말씀의 앞부분이 빠지면 멈춤'), (good.replace('모두 고친', '전부 고친'), '찾지 못', '원문에 없는 첫 말이면 멈춤'),
                (good.replace(' | 복잡 | 속사정', ''), '낱말을 적', '우리끼리에 낱말이 없으면 멈춤'), (good.replace('복잡', '복'), '두 글자', '한 글자 낱말이면 멈춤'),
                (good.replace('# R02', '# R09'), '장부에 없는', '장부에 없는 말씀이면 멈춤'), ('지키기 | 가', '읽지 못', '요청 번호가 없으면 멈춤'), (good.replace(' | 프로젝트', ''), '작업 종류가 없', '작업 종류를 적지 않으면 멈춤'), (good.replace('프로젝트', '아무'), '모르는 작업', '없는 작업 종류면 멈춤'),
                (good.replace('결과물에?', '결과물에? · 아무'), '읽지 못', '조각에 붙인 종류를 모르면 멈춤'),
                (good.replace('모두 고친', '코드'), '찾지 못', '앞 조각보다 앞에 있는 첫 말이면 멈춤'), (good.replace('제출 날짜는 |', '3 |'), '번 나옵', '여러 번 나오는 첫 말이면 멈춤'),
                ('# R03 | 프로젝트\n우리끼리 | 우리끼리: | 모자라', '새 조각', '「우리끼리:」 줄의 다음 줄을 함께 묶지 않음')):
            ok(stopped(lambda: add(lec, read_split(text)), word), what)
        ok(load(lec)['pieces'] == [], '멈춘 나눔은 아무것도 적지 않음')
        new = add(lec, read_split(good))
        ok([p['n'] for p in new] == [1, 2, 3, 4] and ''.join(''.join(p['text'].split()) for p in new) == ''.join(said['R02'].split()), '첫 말만 적어도 원문 그대로 빠짐없이 나뉨')
        ok(new[3]['bin'] == 'own' and new[3]['ask'] and '(확인)' in line_of(new[3]) and '「결과물에」 일 수도' in line_of(new[3]), '헷갈리는 말씀은 우리끼리에 두고 확인 표시')
        ok(stopped(lambda: add(lec, read_split(good)), '이미 나눴'), '이미 나눈 말씀을 모르고 다시 나누지 않음')
        mine = add(lec, read_split('# R03 | 프로젝트\n지키기 | 우리끼리: 작년엔 | 모자라\n결과물에 | 모임 이름은 | 함께 걷는\n따로 · 진화 | 이건 무슨'))
        ok([p['bin'] for p in mine] == ['own', 'own', 'side'] and [p['by'] for p in mine] == ['사용자', '사용자', 'AI'], '「우리끼리:」 를 붙이신 줄은 AI 판단과 상관없이 그 칸')
        ok([p['job'] for p in mine] == ['work', 'work', 'grow'] and '따로 · 진화 · 이건' in line_of(mine[2]), '말씀마다 작업 종류 하나, 다른 조각에는 따로 붙인 종류')
        ok(open_lines(lec) == [], '모두 나누면 통과')
        job = lambda: {p['n']: (p['bin'], p['job'], p['by'], p['job_by']) for p in load(lec)['pieces']}
        was = job()
        fix(lec, '7 백그라운드 시스템, 5번은 기능 보완')
        ok(job() == {**was, 7: ('side', 'base', 'AI', '사용자'), 5: ('own', 'gain', '사용자', '사용자')}, '작업 종류만 고치면 말씀의 칸은 그대로')
        ok(stopped(lambda: kind(lec, 'R03 진화, 99 진화'), '읽지 못') and stopped(lambda: kind(lec, 'R03 아무'), '읽지 못') and job()[6][1] == 'work', '읽지 못한 종류는 아무것도 바꾸지 않음')
        ok([p['n'] for p in kind(lec, 'R03 프로젝트, 6 진화')] == [6] and job()[7][1] == 'base' and job()[6][1] == 'grow', 'AI 가 말씀 번호로 종류를 적어도 사용자가 정하신 것은 그대로')
        back = add(lec, read_split('# R03 | 프로젝트\n지키기 | 우리끼리: 작년엔 | 모자라\n결과물에 | 모임 이름은 | 함께 걷는\n따로 | 이건 무슨'), True)
        ok([p['job'] for p in back] == ['gain', 'work', 'base'] and [p['n'] for p in back] == [5, 6, 7], '다시 나눠도 사용자가 정하신 종류는 그대로')
        bare = load(lec)
        bare['pieces'][0].pop('job')
        save(lec, bare)
        ok(any('작업 종류를 적지 않은 말씀: 1 ' in x for x in check(lec)[1]) and open_lines(lec) == [], '종류가 없는 옛 기록은 막지 않고 알림')
        kind(lec, '1 프로젝트')

        moved = fix(lec, '4번은 결과물에, 1·3 그대로')
        ok([p['n'] for p in moved] == [4, 1, 3] and moved[0]['bin'] == 'put' and not moved[0].get('ask') and moved[1]['bin'] == 'keep', '대화창 한 줄로 고침')
        ok(stopped(lambda: fix(lec, '4 따로 말고 지키기'), '읽지 못') and stopped(lambda: fix(lec, '4 따로, 99 따로'), '없는 번호') and stopped(lambda: fix(lec, '4 따로 5'), '읽지 못') and load(lec)['pieces'][3]['bin'] == 'put', '읽지 못한 고침은 아무것도 바꾸지 않음')
        again = add(lec, read_split(good), True)
        ok([p['n'] for p in again] == [1, 2, 3, 4] and again[3]['bin'] == 'put' and again[3]['by'] == '사용자', '다시 나눠도 사용자가 정하신 칸과 번호는 그대로')
        ok(stopped(lambda: add(lec, read_split('# R02 | 프로젝트\n지키기 | 부제는'), True), '사용자가 정하신'), '사용자가 정하신 조각을 합쳐 없애지 않음')

        doc = load(lec)
        ok([p['n'] for p, _ in leaks(doc, '절차가 **복 잡**하여')] == [2], '강조 · 띄어쓰기가 달라도 낱말을 찾음')
        doc['pieces'][5]['words'] = []
        ok([p['n'] for p, _ in leaks(doc, '이 모임 이름은 두 달 모두 함께 걷는 아침II로 맞춰짐')] == [6] and leaks(doc, '모임 이름은 두 달 모두 정함') == [], '낱말이 없어도 원문을 그대로 옮긴 곳을 찾음')
        ok(leaks(doc, '제출 날짜는 3월 13일. 부제는 빈칸으로.') == [], '결과물에 · 지키기 말씀은 새는 것으로 보지 않음')
        doc['pieces'][6]['text'] = '서버 고장'
        ok([p['n'] for p, _ in leaks(doc, '- 서버 고장')] == [7], '낱말 없는 짧은 조각도 통째로 옮기면 찾음')
        doc['pieces'][1]['words'] = ['고친']
        doc['pieces'][6]['text'] = '가안임'
        ok([p['n'] for p, _ in leaks(doc, '첫 줄\n\n가안임')] == [7] and leaks(doc, '첫 줄은 가안임을 밝힘') == [], '아주 짧은 조각은 한 줄로 통째로 옮겼을 때만 찾음')
        ok(leaks(doc, '모두 고친 항목에 차례대로 써 줘. 까닭 없음', given=True) == [] and len(leaks(doc, '고친 까닭', given=True)) == 1 and len(leaks(doc, '모두 고친 항목에 차례대로 써 줘.')) == 1, '지시문에 「지키기」 말씀을 그대로 적은 것은 새는 것이 아님')
        ok(len(brief_problems(lec, {'1': '복잡한 사정을 피합니다', '2': '날짜는 3월 13일'})) == 1, '집필 지시문에 섞인 우리끼리 말씀을 막음')
        done = lec / '완성.md'
        done.write_text('과정이 복잡해지므로 변경함', encoding='utf-8')
        ok(len(check(lec, [done])[0]) == 1 and '보지 않았' in final_lines(lec)[0], '완성본에 샜으면 통과하지 못함')
        done.write_text('제출 날짜는 3월 13일.\n\n모두 고친 항목에 차례대로 써 줘', encoding='utf-8')
        err, note = check(lec, [done])
        ok(err == [] and final_lines(lec) == [], '새지 않았으면 본 것을 적고 끝 검사 통과')
        ok(len(note) == 1 and '3번 「지키기」' in note[0] and '항목에 차례대로' in note[0], '지키기 말씀을 그대로 옮긴 곳은 막지 않고 알림')
        done.write_text('복잡', encoding='utf-8')
        ok(len(final_lines(lec)) == 1, '그 뒤 완성본이 바뀌면 다시 보게 함')
        done.write_text('날짜', encoding='utf-8')
        check(lec, [done])
        extra = lec / '부록.md'
        extra.write_text('부록', encoding='utf-8')
        real = [{'id': 'W1', 'text_output': 'author', 'state': 'done', 'output_paths': ['완성.md', '부록.md']}]
        ok('부록.md' in final_lines(lec, {**WP.load(lec), 'packages': real})[0], '산출물로 적은 파일을 하나라도 보지 않았으면 끝나지 않음')
        check(lec, [extra])
        ok(final_lines(lec, {**WP.load(lec), 'packages': real}) == [], '나눠서 보아도 모두 보았으면 통과')
        extra.unlink()
        ok('부록.md' in final_lines(lec, {**WP.load(lec), 'packages': real})[0], '본 뒤 사라진 산출물은 본 것으로 치지 않음')
        real[0]['output_paths'] = ['부록.md']
        extra.write_text('부록', encoding='utf-8')
        done.write_text('날짜 초안', encoding='utf-8')
        ok(final_lines(lec, {**WP.load(lec), 'packages': real}) == [] and len(final_lines(lec)) == 1, '산출물로 적지 않은 초안이 바뀐 것은 적은 산출물을 막지 않음')
        fix(lec, '4 지키기')
        ok(len(final_lines(lec, {**WP.load(lec), 'packages': real})) == 1, '그 뒤 말씀의 칸이 바뀌면 다시 보게 함')
        fix(lec, '4 결과물에, 3 우리끼리')
        ok(any('3번 「우리끼리」 말씀에 새면' in x for x in check(lec)[1]), '낱말 없이 우리끼리로 옮기신 조각은 낱말을 적으라고 알림')
        keep = load(lec)
        keep['pieces'][1]['words'] = ['제출 날짜']
        ok(dull(keep) == [(2, '제출 날짜')] and leaks(keep, '제출 날짜') == [], '결과물에 들어갈 말과 겹치는 낱말은 찾지 않고 알림')
        sheet = reader_text(load(lec), [done])
        ok('2 | 새로 내면' in sheet and '무슨 뜻' in sheet and '부제' not in sheet and sheet.rstrip().endswith('날짜 초안'), '다른 AI 에게는 우리끼리 · 따로 말씀과 완성본만 줌')

        ok(stopped(lambda: make_server(lec), '현황판이 없습니다'), '현황판이 없으면 열지 않고 대화창으로 고치게 알림')
        (pathlib.Path(td) / '.git').mkdir()
        shown = lec / 'materials' / '00_현황판.json'
        shown.write_text(json.dumps({'out': '../현황판.html', 'outputs': [{'path': '가상강의/완성.md'}], 'tabs': [{'source': '가상강의/materials/화면/안.html'}]}), encoding='utf-8')
        (lec / '현황판.html').write_text('<p>현황판</p>', encoding='utf-8')
        (lec / 'materials' / '화면').mkdir()
        (lec / 'materials' / '화면' / '그림.txt').write_text('그림', encoding='utf-8')
        server, url = make_server(lec)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port, key = server.server_port, url.split('#k=')[1]

        def post(body, **change):
            head = {'Host': f'127.0.0.1:{port}', 'Origin': f'http://127.0.0.1:{port}', 'X-Said-Key': key, **{k.replace('_', '-'): v for k, v in change.items()}}
            link = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
            link.request('POST', '/fix', body=json.dumps(body), headers=head)
            got = link.getresponse()
            return got.status, got.read().decode('utf-8')
        ok([post({'n': 3, 'bin': 'keep'}, **c)[0] for c in ({'X_Said_Key': 'x'}, {'Origin': 'https://example.org'}, {'Host': 'evil.example'})] == [403] * 3
           and load(lec)['pieces'][2]['bin'] == 'own', '열쇠 · 보낸 곳 · 주소가 다르면 받지 않음')
        code, body = post({'n': 3, 'bin': 'keep'})
        ok(code == 200 and load(lec)['pieces'][2]['bin'] == 'keep' and load(lec)['pieces'][2]['by'] == '사용자', '현황판에서 누르면 바로 저장됨')
        ok(post({'n': 3, 'job': 'grow'})[0] == 200 and (load(lec)['pieces'][2]['bin'], load(lec)['pieces'][2]['job'], load(lec)['pieces'][2]['board']) == ('keep', 'grow', ['bin', 'job']), '현황판에서 누른 작업 종류도 바로 저장됨')
        ok([post(b)[0] for b in ({'n': 3, 'job': 'put'}, {'n': 3, 'job': 'x'})] == [400] * 2, '없는 종류는 거절')
        ok([post(b)[0] for b in ({'n': 99, 'bin': 'keep'}, {'n': '3', 'bin': 'keep'}, {'n': 3, 'bin': 'x'})] == [409, 400, 400], '없는 번호 · 칸은 거절')
        from urllib.parse import quote, urlsplit

        def get(path, **head):
            link = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
            link.request('GET', path, headers=head)
            got = link.getresponse()
            return got.status, got.read().decode('utf-8')
        ok(get(urlsplit(url).path) == (200, '<p>현황판</p>') and key not in urlsplit(url).path, '현황판을 열고, 열쇠는 화면 글에 싣지 않음')
        ok(get(quote('/가상강의/완성.md'))[0] == 200 and get(quote('/가상강의/materials/화면/그림.txt'))[0] == 200, '현황판에 보이는 결과물과 안에서 여는 화면의 그림도 열림')
        ok([get(quote(p))[0] for p in ('/', '/가상강의/materials/말씀분류/00_말씀분류.json', '/가상강의/../.git', '/../말씀.txt')] == [404] * 4 and get(urlsplit(url).path, Host='evil.example')[0] == 404, '현황판에 없는 파일 · 다른 이름으로 온 요청은 열지 않음')
        server.shutdown()
        server.server_close()
        shown.unlink()

        import shutil
        import subprocess
        node = shutil.which('node')

        plain = {k: v for k, v in os.environ.items() if k != 'ORCA_TERMINAL_HANDLE'}  # 시험하는 세션의 오르카 터미널로 창구를 켜지 않게

        def hook(prompt, cwd):
            done_ = subprocess.run([node, str(pathlib.Path(__file__).with_name('sayings-hook.cjs'))], input=json.dumps({'prompt': prompt, 'cwd': str(cwd)}).encode(), capture_output=True, timeout=30, env=plain)
            return done_.returncode, done_.stdout.decode('utf-8')
        if node:
            code, body = hook('날짜를 고쳐 줘', td)
            ok(code == 0 and '가상강의' in json.loads(body)['hookSpecificOutput']['additionalContext'] and '3 지키기, 3 진화' in body, '말씀이 들어오면 나누라고 알리고, 현황판에서 옮기신 것을 전함')
            ok(quiet(['seen', '3 우리끼리', '--lecture', str(lec)])[0] == 1 and '3 지키기, 3 진화' in hook('날짜를 고쳐 줘', td)[1], '알린 뒤 또 옮기셨으면 남겨 둠')
            ok(quiet(['seen', '3 지키기', '--lecture', str(lec)])[0] == 1 and '옮기신 것: 3 진화.' in json.loads(hook('날짜를 고쳐 줘', td)[1])['hookSpecificOutput']['additionalContext'], '받은 것만 빼고 남은 것을 전함')
            ok(quiet(['seen', '3 진화', '--lecture', str(lec)])[0] == 0 and '현황판에서' not in hook('날짜를 고쳐 줘', td)[1], '받았다고 적으면 다시 전하지 않음')
            shutil.copytree(lec, pathlib.Path(td) / '둘째강의')
            ok(all(x in hook('따로 orca orchestration 쓰는 법도 알려 줘', td)[1] for x in ('가상강의', '둘째강의')), '작업폴더가 여럿이면 하나를 고르지 않고 모두 적음')
            empty = pathlib.Path(td) / '빈 곳'
            empty.mkdir()
            board = lec / 'materials' / '00_현황판.json'
            board.write_text('{}', encoding='utf-8')
            packed = pathlib.Path(__file__).resolve().parents[1] / 'project-board' / 'build_board.py'
            ok(('현황판 흐름' in hook('가', td)[1]) == packed.is_file(), '현황판 도구가 함께 실린 엔진만 도구가 없는 곳에서도 흐름에 이으라고 알림')
            board.unlink()
            ok(('--init' in hook('가', td)[1]) == packed.is_file(), '도구가 함께 실린 엔진은 현황판이 없으면 먼저 만들라고 알림')
            board.write_text('{}', encoding='utf-8')
            tool = pathlib.Path(td) / 'scripts' / 'project-board' / 'build_board.py'
            tool.parent.mkdir(parents=True)
            tool.write_text('', encoding='utf-8')
            ok('현황판 흐름' in hook('가', td)[1] and '--add' in hook('가', td)[1], '현황판이 있으면 말씀을 흐름에 이으라고 알림')
            ok('# 안내' not in (flow := hook('가', td)[1].split('현황판 흐름')[1]) and '드린 답은 적지 않습니다' in flow and '부탁이 하나면' in flow, '드린 답은 손으로 적지 않고 나누지 않는다고 알림')
            real = next((p for p in (packed, pathlib.Path(__file__).resolve().parents[4] / 'scripts' / 'project-board' / 'build_board.py') if p.is_file()), None)
            if real:  # 새 말씀의 자리(R210): 기준과 열린 실을 도구가 낸 그대로 보이고, 앞 말씀이 현황판에 없으면 알린다
                shutil.copy(real, tool)
                board.write_text(json.dumps({'version': 2, 'project': {'name': '가상'}, 'out': 'b.html', 'requests': [{'id': 'R01', 'text': '준비해 줘', 'name': '자리 준비', 'how': 'new', 'why': '시험'}],
                                             'steps': [{'id': 'A01', 'kind': 'reply', 'text': '준비했습니다', 'after': ['R01']}]}, ensure_ascii=False), encoding='utf-8')
                flow = json.loads(hook('가', td)[1])['hookSpecificOutput']['additionalContext']
                ok('새 일:' in flow and '이어감:' in flow and '열린 실 1' in flow and 'A01  「자리 준비」' in flow, '말씀마다 자리 판단 기준과 열린 실 목록을 보임')
                cfg = pathlib.Path(td) / 'cfg2'
                (cfg / 'project-board').mkdir(parents=True)
                (cfg / 'project-board' / 's2.json').write_text(json.dumps({'tool': str(tool), 'said': '현황판에 안 올린 앞 말씀'}, ensure_ascii=False), encoding='utf-8')

                def told(prompt):
                    r = subprocess.run([node, str(pathlib.Path(__file__).with_name('sayings-hook.cjs'))], input=json.dumps({'session_id': 's2', 'prompt': prompt, 'cwd': str(td)}, ensure_ascii=False).encode(), capture_output=True, timeout=60, env={**plain, 'CLAUDE_CONFIG_DIR': str(cfg)})
                    return r.stdout.decode('utf-8')
                ok('앞 말씀 「현황판에안올린앞말씀…」 이 현황판에 없습니다' in told('다음 말씀') and json.loads((cfg / 'project-board' / 's2.json').read_text(encoding='utf-8'))['said'] == '다음 말씀', '앞 말씀이 현황판에 없으면 다음 말씀 때 알림')
                told('준비해 줘')
                ok('현황판에 없습니다' not in told('또 다른 말씀'), '현황판에 오른 앞 말씀은 알리지 않음')
                if real.with_name('board_link.py').is_file():  # 현황판 전송 창구(1.22.0, R214): 오르카 세션이면 말씀마다 켜 두고, 전송이 오면 사용자가 고르신 것이라고 알림
                    import time
                    linker = tool.with_name('board_link.py')
                    shutil.copy(real.with_name('board_link.py'), linker)
                    (board.parent / 'b.html').write_text('<!DOCTYPE html>', encoding='utf-8')
                    linkf = board.parent / 'b.board-link.js'
                    subprocess.run([node, str(pathlib.Path(__file__).with_name('sayings-hook.cjs'))], input=json.dumps({'prompt': '가', 'cwd': str(td)}).encode(), capture_output=True, timeout=60,
                                   env={**plain, 'ORCA_TERMINAL_HANDLE': 'term_test-1234'})
                    end = time.time() + 20
                    while not linkf.exists() and time.time() < end:
                        time.sleep(0.1)
                    up = re.search(r'= (\{.*\});', linkf.read_text(encoding='utf-8')) if linkf.exists() else None
                    ok(up and json.loads(up[1]).get('terminal') == 'term_test-1234', '오르카 세션이면 말씀마다 현황판 전송 창구를 이 세션 것으로 켜 둠')
                    subprocess.run([sys.executable, '-X', 'utf8', str(linker), 'stop', str(board)], capture_output=True, timeout=30)
                    end = time.time() + 10
                    while linkf.exists() and time.time() < end:
                        time.sleep(0.1)
                    ok(not linkf.exists(), '창구를 끄면 창구 파일이 사라짐')
                    hook('가', td)
                    time.sleep(1)
                    ok(not linkf.exists(), '오르카 세션이 아니면 창구를 켜지 않음')

                    def mail(ago):
                        at = (datetime.datetime.now() - datetime.timedelta(minutes=ago)).strftime('%Y-%m-%d %H:%M:%S')
                        linkf.write_text('window.BOARD_LINK = ' + json.dumps({'port': 9, 'key': 'k', 'sent': [{'at': at, 'message': 'msg_9', 'text': '3 지키기, A01.1 그대로 함'}]}, ensure_ascii=False) + ';\n', encoding='utf-8')
                        return hook('You have 1 orchestration message. Run `orca orchestration check`', td)
                    got_ = mail(1)[1]
                    ok('[현황판 전송]' in got_ and '「3 지키기, A01.1 그대로 함」' in got_ and 'msg_9' in got_ and 'sayings.py fix' in got_, '현황판에서 전송하신 것이 오르카 메시지로 오면 사용자가 고르신 것이라고 알림')
                    ok(mail(30) == (0, '') and '현황판 전송' not in hook('다음 말씀', td)[1], '오래된 전송이나 사람의 말씀에는 알리지 않음')
                    linkf.unlink()
            shutil.rmtree(tool.parent.parent)
            board.unlink()
            ok(hook('가', empty) == (0, '') and hook('You have 1 orchestration message. Run `orca orchestration check`', td) == (0, ''), '말씀 분류를 쓰지 않는 곳 · 프로그램이 보낸 글에는 조용함')
            kept = (home(lec) / BOOK).read_bytes()
            (home(lec) / BOOK).write_text('{', encoding='utf-8')
            ok(hook('가', td)[0] == 0 and '가상강의' in hook('가', td)[1], '기록이 깨져도 말씀을 막지 않음')
            fake, got, note = pathlib.Path(td) / 'x' / 'build_board.py', pathlib.Path(td) / 'x' / 'got', pathlib.Path(td) / 'cfg' / 'project-board' / 's.json'
            fake.parent.mkdir()
            note.parent.mkdir(parents=True)
            fake.write_text(f'import sys, pathlib\npathlib.Path({str(got)!r}).write_bytes(sys.argv[1].encode() + sys.stdin.buffer.read())\n', encoding='utf-8')

            def event(state, **more):
                note.write_text(json.dumps({'tool': str(fake), **state}), encoding='utf-8')
                got.unlink(missing_ok=True)
                r = subprocess.run([node, str(pathlib.Path(__file__).with_name('sayings-hook.cjs'))], input=json.dumps({'session_id': 's', 'cwd': str(empty), **more}, ensure_ascii=False).encode(), capture_output=True, timeout=60, env={**plain, 'CLAUDE_CONFIG_DIR': str(note.parent.parent)})
                return (r.returncode, r.stdout) == (0, b'') and (got.read_bytes().decode() if got.exists() else '')
            sent = event({'wait': [['b', 'R01', 1]]}, hook_event_name='Stop', last_assistant_message='드린 **답**')
            ok(sent.startswith('--answer') and json.loads(sent[8:])['last_assistant_message'] == '드린 **답**', '답이 끝나면 드린 글을 그대로 현황판 도구에 넘김')
            ok(event({'wait': [], 'last': [['b', 'A01']]}, hook_event_name='Stop', last_assistant_message='가') and event({'wait': [], 'last': []}, hook_event_name='Stop', last_assistant_message='가') == '', '답할 말씀이 없는 대화에서는 아무것도 하지 않음')
            event({'wait': [['b', 'R02', 1]], 'last': [['b', 'A01']]}, hook_event_name='UserPromptSubmit', prompt='새 말씀')
            ok([json.loads(note.read_text(encoding='utf-8'))[k] for k in ('wait', 'last')] == [[['b', 'R02', 1]], []], '새 말씀이 오면 앞 답에는 더 붙이지 않음')
            event({'last': [['b', 'A01']]}, hook_event_name='UserPromptSubmit', prompt='<task-notification>끝</task-notification>')
            ok(json.loads(note.read_text(encoding='utf-8'))['last'], '맡긴 일이 끝났다는 알림은 새 말씀이 아님')
            (home(lec) / BOOK).write_bytes(kept)

        codes = [quiet(x + ['--lecture', str(lec)]) for x in (['show', '--bin', '우리끼리'], ['fix', '2 따로'], ['words', '2', '복잡, 새로 내'], ['left'],
                                                              ['check', '--in', str(done)], ['reader', '--in', str(done)], ['words', '2', '복'], ['show', '--bin', '아무'], ['kind', 'R02 프로젝트'], ['show', '--job', '진화'], ['show', '--job', '아무'])]
        ok([c for c, _ in codes] == [0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 1] and '옮겼습니다 — 2 따로' in codes[1][1], f'명령으로도 같은 일 {[c for c, _ in codes]}')
        table = '| 이름 | 개수 |\n까닭은 모자라서'
        said['R05'] = table
        ledger('R01', 'R02', 'R03', 'R04', 'R05')
        add(lec, read_split('# R05 | 프로젝트\n결과물에 | \\| 이름\n우리끼리 | 까닭은 | 모자라'))
        ok(load(lec)['pieces'][-2]['text'] == '| 이름 | 개수 |', '| 로 시작하는 표도 나눔')
        add(lec, read_split('# R04 | 프로젝트\n우리끼리 | 필요 | 필요 없'))
        ok(load(lec)['pieces'][-1]['from'] == 'R04', '작업이 필요 없는 말씀도 나누라고 하시면 나눔')
        said['R07'] = '반영 요청\n다음\n반영 요청'
        ledger('R01', 'R02', 'R03', 'R04', 'R05', 'R07')
        same = '# R07 | 프로젝트\n결과물에 | 반영\n지키기 | 다음\n결과물에 | 반영'
        first = [p['n'] for p in add(lec, read_split(same))]
        fix(lec, f'{first[0]} 우리끼리')
        quiet(['words', str(first[0]), '요청', '--lecture', str(lec)])
        back = add(lec, read_split(same), True)
        ok([p['n'] for p in back] == first and [p['bin'] for p in back] == ['own', 'keep', 'put'] and back[0]['words'] == ['요청'] and stopped(lambda: add(lec, read_split('# R07 | 프로젝트\n지키기 | 반영\n결과물에 | 반영'), True), '사용자가 정하신'), '같은 말이 두 번 나와도 번호 · 칸 · 낱말이 섞이지 않음')
        said['R02'] += ' 하나 더.'
        ledger('R01', 'R02', 'R03', 'R04')
        ok(left(lec, load(lec)) == ['R02'] and quiet(['left', '--lecture', str(lec)])[0] == 1, '나눈 뒤 원문이 달라졌으면 다시 나누게 함')
        split = pathlib.Path(td) / '나눔.txt'
        split.write_text(good, encoding='utf-8')
        code, out = quiet(['add', '--lecture', str(lec), '--file', str(split), '--again'])
        ok(code == 1 and '4번은 사용자가 정하신' in out, '원문이 달라져 사용자가 정하신 조각이 바뀌면 멈추고 알림')
        chat = pathlib.Path(td) / '평소대화'
        (chat / 'materials').mkdir(parents=True)
        talk = pathlib.Path(td) / '말씀.txt'
        talk.write_bytes('날짜는 3월 13일.\r\n자리가 모자라서 그래.\r\n'.encode())
        line = ['add', '--lecture', str(chat), '--file', str(split), '--said-file', str(talk)]
        split.write_text('# 이번 말씀 | 프로젝트\n결과물에 | 날자는\n우리끼리 | 자리가 | 모자', encoding='utf-8')
        ok(quiet(line)[0] == 1 and left(chat, load(chat)) == ['M01'], '나누다 멈춰도 말씀 원문은 장부에 남음')
        split.write_text('# 이번 말씀 | 프로젝트\n결과물에 | 날짜는\n우리끼리 | 자리가 | 모자', encoding='utf-8')
        code, out = quiet(line)
        ok(code == 0 and [r['id'] for r in WP.load(chat)['requests']] == ['M01'] and '2 우리끼리 · 프로젝트 · 자리가 모자라서 그래.' in out, '평소 대화의 말씀도 명령 하나로 올리고 나눔 — 같은 말씀을 두 번 올리지 않음')
        ok(quiet(line)[0] == 0 and [r['id'] for r in WP.load(chat)['requests']] == ['M01', 'M02'] and WP.sync(chat, WP.load(chat))[1] == [], '나눈 뒤 다시 하신 같은 말씀은 새 말씀')
        ok(quiet(line[:5])[0] == 1, '원문 없이 「이번 말씀」 만 적으면 멈춤')
        first = pathlib.Path(td) / '첫말씀'
        (first / 'materials').mkdir(parents=True)
        (first / 'materials' / '00_현황판.json').write_text(json.dumps({'requests': [{'id': 'R01', 'text': '날짜는 3월 13일.'}]}, ensure_ascii=False), encoding='utf-8')
        split.write_text('# R01 | 프로젝트\n결과물에 | 날짜는', encoding='utf-8')
        begin(first)
        ok(quiet(['add', '--lecture', str(first), '--file', str(split)])[0] == 0 and [p['from'] for p in load(first)['pieces']] == ['R01'], '장부가 없는 새 프로젝트의 첫 말씀도 현황판에서 올려 나눔')
        tree, told = pathlib.Path(td) / '레포', io.StringIO()
        mine, fake = tree / '강의' / 'materials', tree / 'scripts' / 'project-board' / 'build_board.py'
        for folder in (mine, fake.parent, tree / '.git'):
            folder.mkdir(parents=True)
        fake.write_text("import pathlib, sys\npathlib.Path(sys.argv[1] + '.새로').write_text('1')\n", encoding='utf-8')
        inside, seen_new = tree / '.claude' / 'sayings.py', mine / '00_현황판.json.새로'
        ok(not renew_board(mine.parent, inside), '현황판이 없는 작업폴더에서는 아무것도 하지 않음')
        (mine / '00_현황판.json').write_text('{}', encoding='utf-8')
        ok(not renew_board(mine.parent) and not seen_new.exists(), '다른 곳에 깔린 엔진은 그 레포의 프로그램을 돌리지 않음')
        ok(renew_board(mine.parent, inside) and seen_new.exists(), '같은 레포면 프로젝트 현황판을 새로 만듦')
        kit, plain = pathlib.Path(td) / '설치한 곳', pathlib.Path(td) / '도구 없는 곳' / '일' / 'materials'
        for folder in (kit / 'project-board', plain):
            folder.mkdir(parents=True)
        shutil.copy2(fake, kit / 'project-board')
        (plain / '00_현황판.json').write_text('{}', encoding='utf-8')
        ok(renew_board(plain.parent, kit / 'scripts' / 'sayings.py') and (plain / '00_현황판.json.새로').exists(), '레포에 도구가 없으면 엔진에 함께 실린 것으로 만듦')
        seen_new.unlink()
        ok(not renew_board(mine.parent, kit / 'scripts' / 'sayings.py') and not seen_new.exists(), '레포에 도구가 있으면 깔린 엔진은 손대지 않음')
        fake.write_text("raise SystemExit('고장')", encoding='utf-8')
        with contextlib.redirect_stderr(told):
            ok(not renew_board(mine.parent, inside) and '고장' in told.getvalue() and '옛것' in told.getvalue(), '현황판을 새로 만들지 못하면 알림')
        mine_board, calls = globals()['renew_board'], []
        globals()['renew_board'] = lambda where: calls.append(pathlib.Path(where).name)
        try:
            split.write_text('# 이번 말씀 | 프로젝트\n결과물에 | 탭에', encoding='utf-8')
            talk.write_text('탭에 넣을 말씀', encoding='utf-8')
            codes = [quiet(x)[0] for x in (line, ['fix', '1 지키기', '--lecture', str(chat)])]
            ok(codes == [0, 0] and calls == ['평소대화'] * 2, f'나누고 고칠 때마다 현황판도 새로 만듦 {codes} {calls}')
            fresh = pathlib.Path(td) / '새 프로젝트'
            fresh.mkdir()
            ok(quiet(['begin', '--lecture', str(fresh)])[0] == 0 and load(fresh)['pieces'] == [] and calls[2:] == ['새 프로젝트'], '새 프로젝트는 빈 분류로 시작')
            kept_book = (home(chat) / BOOK).read_bytes()
            ok(quiet(['begin', '--lecture', str(chat)])[0] == 0 and (home(chat) / BOOK).read_bytes() == kept_book and len(calls) == 3, '이미 쓰는 작업폴더에서 begin 은 아무것도 바꾸지 않음')
            (chat / 'materials' / '00_현황판.json').write_text('{"out": "../현황판.html"}', encoding='utf-8')
            server, url = make_server(chat)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            con = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
            con.request('POST', '/fix', json.dumps({'n': 1, 'bin': 'own'}), {'X-Said-Key': url.split('#k=')[1], 'Origin': f'http://127.0.0.1:{server.server_port}'})
            code = con.getresponse().status
            con.close()
            server.shutdown()
            server.server_close()
            for _ in range(50):
                if len(calls) > 3:
                    break
                threading.Event().wait(0.1)
            ok(code == 200 and calls[3:] == ['평소대화'], '누르신 것이 다시 만든 현황판에도 들어감')
        finally:
            globals()['renew_board'] = mine_board
        (home(lec) / BOOK).write_text('{', encoding='utf-8')
        ok('읽지 못' in open_lines(lec)[0] and quiet(['check', '--lecture', str(lec)])[0] == 1, '분류 기록이 깨지면 통과시키지 않음')
    print(f'자체 시험 실패 {len(fails)}개' if fails else '자체 시험 통과')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
