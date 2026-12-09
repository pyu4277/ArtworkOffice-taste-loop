#!/usr/bin/env python3
"""작업 진화 일지와 방법 카드 (엔진 1.13.0).

평소와 다르게 받은 요청 하나를 「갈래」 하나로 두고, 그 갈래가 어떻게 끝났는지를 쌓는다.

  요청 원문 → 사용자 평가(좋아한 것 · 싫어한 것) → 고침 지시 → 최종으로 원한 결과 → 원하는 결과가 나온 방법

일지는 작업 폴더에 둔다(원문 그대로 — 그 프로젝트의 기록):
  <작업폴더>/materials/04_작업진화일지.json
갈래가 끝나면 방법 카드로 올린다(데이터 폴더 — 다음 프로젝트가 읽는다):
  <store>/knowledge/methods.json                카드 정본(원하는 결과 · 도구 · 순서 · 확인 + 근거 원문)
  <store>/knowledge/07_작업방법_요약.md          시작할 때 읽는 요약(되는 말만 — 근거 원문은 넣지 않음)

되는 말로 적는다: 카드의 「원하는 결과 · 순서 · 확인 · 제목」과 일지의 「원하는 결과 · 방법」은 하는 쪽 문장으로 쓴다
(「A 하지 않는다」 대신 「B 로 한다」). 싫어한 것과 고침 지시는 근거 원문으로만 남기고, 시작할 때 읽는 요약에는 넣지 않는다.
LLM 은 읽은 낱말을 그대로 끌어다 쓰기 쉬워서, 하지 말 것을 적어 두면 그 낱말이 다음 결과물에 섞일 수 있기 때문이다
(사용자 지시 2026-12-10). 검사(phrase)가 부정 꼴을 찾아 막는다 — 고쳐 쓰는 법은 막을 때 함께 알린다.

사용법 (작업 폴더는 --lecture, 프로젝트 루트 기준 또는 절대 경로):
  journal.py open    --lecture L --title T (--said S | --said-file F) [--why W] [--ref R45] [--at 2026-12-10]
  journal.py eval    --lecture L J01 (--said S | --said-file F) [--liked X]... [--disliked X]...
  journal.py correct --lecture L J01 (--said S | --said-file F)
  journal.py settle  --lecture L J01 --wanted W [--tool X]... [--step X]... [--check X]...
  journal.py drop    --lecture L J01 --why W [--once]   (--once: 이번 작업에만 쓴 일회성 요구 — 카드로 올리지 않는다)
  journal.py promote --lecture L J01 --rule R [--scope global|project] [--card M-YYMMDD-NN] [--title T] [--ff hwpx]... [--type report_result]... [--keyword 자간]...
                     (--rule: 다음 작업에 바로 적용할 규칙 1~2줄 · 되는 말 / --scope: global 전역 공통 · project 프로젝트 한정, 기본 project)
                     [--replace-when] [--what W]
                     (--card 는 이미 있는 카드만 — 그 카드의 version 을 올리고 history 한 줄을 더한다.
                      when 은 준 조건만 바꾸고, --replace-when 이면 통째로 바꾼다.
                      같은 판을 두 번 올리면 카드는 그대로 두고 일지만 맞춘다 — 멈춘 뒤 다시 실행해도 겹치지 않는다)
  eval · correct · settle 로 갈래가 바뀌면 이미 올린 갈래도 settled 로 돌아간다 — 다시 promote 해야 check --final 이 통과한다.
  쓰는 명령은 일지 · 카드 파일 옆 .lock 으로 잠근다(일지 → 카드 순서). 데이터 폴더가 읽기 전용 starter 면 promote · cards 가 쓰지 않는다.
  journal.py list    --lecture L
  journal.py check   --lecture L [--final]   (--final: 모든 갈래가 카드로 올라갔거나 까닭과 함께 닫혀야 한다)
  journal.py cards   [--check]                 카드 검사 + 요약 다시 만들기(--check 는 검사만)
  journal.py phrase  "<글>"                    부정 꼴 찾기
  journal.py selftest
종료 코드: 0 문제 없음 · 1 검사 실패 · 2 잘못 부름 · 부정 꼴로 막힘
"""
import datetime
import json
import os
import pathlib
import re
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

JOURNAL_REL = 'materials/04_작업진화일지.json'
CARDS_NAME = 'methods.json'
SUMMARY_NAME = '07_작업방법_요약.md'
STATUSES = ('open', 'settled', 'promoted', 'dropped')
CARD_RE = re.compile(r'^M-\d{6}-\d{2,}$')
THREAD_RE = re.compile(r'^J\d{2,}$')
LOCK_STALE_SEC = 120
SCOPES = {'global': '전역 공통', 'project': '프로젝트 한정'}

# 부정 꼴(하지 말 것을 적은 문장). 근거 원문(said · liked · disliked)에는 쓰지 않는다.
NEG = [
    (re.compile(r'않(?:는다|는|다|게|고|도록|기|음|아|았|을|으면|습|은|으며|으므로)'), '「~하지 않는다」'),
    (re.compile(r'[가-힣]지\s*(?:마(?:라|세요|십시오)?(?=[\s.,!)]|$)|말\s*것|말고|말아|말라|말자)'), '「~하지 마라 · 말 것」'),
    (re.compile(r'말\s*것'), '「말 것」'),
    (re.compile(r'금지'), '「금지」'),
    (re.compile(r'(?<![가-힣])안\s*(?:된다|됨|돼|되게|되도록|한다|함|하고|하기|하도록|하게|쓴다|넣는다)'), '「안 된다 · 안 한다」'),
    (re.compile(r'(?<![가-힣])못\s*(?:한다|함|하게|하도록)'), '「못 한다」'),
    (re.compile(r'지양'), '「지양」'),
    (re.compile(r'(?<![가-힣])피(?:한다|하고|하도록|해야|해서|할(?![가-힣]))'), '「피한다」'),
    (re.compile(r'(?<!빠짐|빈틈|어김|틀림|거침|막힘|끊김)없(?:게|는지|도록)'), '「~없게 · 없는지」'),
    (re.compile(r'(?<![가-힣])(?:안|못)\s+(?:쓰|써|쓴|쓸|보|넣|두|둔|붙|만들|만든|고치|고친|그리|그린|읽|맞)'), '「안 · 못 + 동사」'),
    (re.compile(r"(?i)\b(?:do not|don't|never|avoid|no longer)\b"), '영어 부정(do not · never · avoid)'),
]
REWRITE_HINT = ('되는 말로 고쳐 쓴다 — 하지 말 것 대신 할 것을 적는다. 예: 「코드로 자간을 맞추지 않는다」 → '
                '「자간은 한글 화면에서 단축키로 한 줄씩 맞춘다」, 「글자가 상자를 넘지 않는지」 → 「글자가 상자 안에 드는지」')


def phrase(text):
    """부정 꼴 목록(빈 목록이면 되는 말)."""
    out = []
    for rx, name in NEG:
        if isinstance(text, str) and rx.search(text):
            out.append(name)
    return out


def today():
    return datetime.date.today().isoformat()


def iso_ok(v):
    return isinstance(v, str) and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', v))


def _read_json(p):
    try:
        return json.loads(pathlib.Path(p).read_bytes().decode('utf-8-sig'))
    except (ValueError, UnicodeDecodeError) as e:
        raise SystemExit(f'JSON 을 읽지 못함: {p} — {e}')


def write_json(p, data):
    """LF · UTF-8 로 바꿔치기 쓰기(쓰다 죽어도 옛 파일이 남는다)."""
    p = pathlib.Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix='.' + p.name + '.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write((json.dumps(data, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_text(p, text):
    """바뀐 때만 바꿔치기 쓰기(쓰다 죽어도 옛 파일이 남는다)."""
    p = pathlib.Path(p)
    old = p.read_bytes().decode('utf-8') if p.exists() else None
    if old == text:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix='.' + p.name + '.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(text.encode('utf-8'))
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return True


class file_lock:
    """프로세스 사이 잠금(잠금 파일을 O_EXCL 로 만든다). 오래된 잠금(LOCK_STALE_SEC)은 걷어 낸다.
    순서: 일지 잠금 → 카드 잠금(바꾸지 않는다 — 서로 기다리다 멈추지 않게)."""

    def __init__(self, target, wait=30.0):
        self.path = pathlib.Path(str(target) + '.lock')
        self.wait = wait
        self.held = False

    def __enter__(self):
        import time
        self.path.parent.mkdir(parents=True, exist_ok=True)
        end = time.time() + self.wait
        while True:
            try:
                fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                self.held = True
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > LOCK_STALE_SEC:
                        self.path.unlink()
                        continue
                except FileNotFoundError:
                    continue
                if time.time() > end:
                    raise SystemExit(f'잠금을 얻지 못함: {self.path} — 다른 journal.py 가 쓰는 중이다. 끝난 뒤 다시 실행한다'
                                     f'(멈춘 프로세스가 남긴 잠금이면 {LOCK_STALE_SEC}초 뒤 저절로 풀린다)')
                time.sleep(0.1)

    def __exit__(self, *exc):
        if self.held:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass
        return False


# ── 일지 ─────────────────────────────────────────────────────────────

def lecture_dir(arg, root=None):
    p = pathlib.Path(arg)
    if not p.is_absolute():
        if root is None:
            import store as ST
            root = ST.project_root()
        p = pathlib.Path(root) / p
    return p


def load_journal(lec):
    p = pathlib.Path(lec) / JOURNAL_REL
    if not p.exists():
        return p, {'version': 1, 'note': '작업 진화 일지 — journal.py 로만 고친다(엔진 SKILL.md 4절 · 6절)', 'threads': []}
    return p, _read_json(p)


def find(j, tid):
    for t in j['threads']:
        if t.get('id') == tid:
            return t
    raise SystemExit(f'갈래 {tid} 없음 — list 로 확인')


def said_of(a):
    if a.said_file:
        text = pathlib.Path(a.said_file).read_bytes().decode('utf-8-sig').replace('\r\n', '\n').strip('\n')
    elif a.said is None:
        raise SystemExit('--said 또는 --said-file 이 필요하다(사용자 말씀 원문 그대로)')
    else:
        text = a.said.replace('\r\n', '\n')
    if not text.strip():
        raise SystemExit('사용자 말씀 원문이 비어 있다 — 원문 그대로 넣는다')
    return text


def refuse_negative(fields):
    bad = [(k, v, phrase(v)) for k, v in fields if phrase(v)]
    if bad:
        for k, v, names in bad:
            print(f'막음: {k} 「{v}」 — {" · ".join(names)}', file=sys.stderr)
        print(REWRITE_HINT, file=sys.stderr)
        return True
    return False


def thread_problems(t, final=False):
    out = []
    st = t.get('status')
    if st not in STATUSES:
        out.append(f'{t.get("id")}: status 는 {"/".join(STATUSES)}')
    if not (t.get('request') or {}).get('said'):
        out.append(f'{t.get("id")}: 요청 원문이 비어 있음')
    if st in ('settled', 'promoted'):
        if not t.get('wanted'):
            out.append(f'{t.get("id")}: 원하는 결과(wanted)가 비어 있음')
        m = t.get('method') or {}
        if not m.get('steps'):
            out.append(f'{t.get("id")}: 방법(steps)이 비어 있음 — 원하는 결과가 나온 순서를 적는다')
        for k, v in [('wanted', t.get('wanted'))] + [(f'method.{n}', x) for n in ('tools', 'steps', 'checks') for x in m.get(n, [])]:
            names = phrase(v)
            if names:
                out.append(f'{t.get("id")}: {k} 「{v}」 가 부정 꼴({" · ".join(names)}) — 되는 말로 고쳐 쓴다')
    if st == 'promoted' and not t.get('card'):
        out.append(f'{t.get("id")}: promoted 인데 카드 번호가 없음')
    if st == 'promoted' and t.get('rev', 0) != t.get('promoted_rev', t.get('rev', 0)):
        out.append(f'{t.get("id")}: 카드로 올린 뒤 갈래가 바뀜 — promote 로 다시 올린다')
    if st == 'dropped' and not t.get('drop_reason'):
        out.append(f'{t.get("id")}: 닫은 까닭(drop_reason)이 없음')
    if final and st in ('open', 'settled'):
        out.append(f'{t.get("id")}: 아직 {"열려 있음 — 결과를 정리해 settle" if st == "open" else "카드로 올리지 않음 — promote"} (끝낼 때는 모두 카드로 올리거나 까닭과 함께 닫는다)')
    return out


# ── 카드 ─────────────────────────────────────────────────────────────

def cards_path(store=None):
    if store is None:
        import store as ST
        return ST.KNOW / CARDS_NAME
    return pathlib.Path(store) / 'knowledge' / CARDS_NAME


def store_writable(store=None):
    """기본 저장소가 엔진의 starter(읽기 전용)면 쓰지 않는다 — 사용자 원문이 엔진 폴더에 들어가면 배포본에 섞인다."""
    if store is not None:
        return True
    import store as ST
    if ST.STORE_WRITABLE:
        return True
    print(f'막음: 데이터 폴더가 읽기 전용 starter 다({ST.STORE}). 먼저 init_store.py 로 데이터 폴더를 만든다', file=sys.stderr)
    return False


def load_cards(p):
    p = pathlib.Path(p)
    if not p.exists():
        return {'version': 1, 'note': '방법 카드 — 원하는 결과가 나온 방법(되는 말). journal.py promote 로만 더한다. 근거 원문(evidence)은 요약에 넣지 않는다.', 'cards': {}}
    return _read_json(p)


def validate_cards(data, dim_values=None):
    """오류 목록. dim_values 를 주면 when 의 차원 값도 본다(경고 대신 오류 — 틀린 값이면 그 카드가 영영 안 걸린다)."""
    errs = []
    if not isinstance(data, dict):
        return ['methods.json: 맨 위는 객체']
    cards = data.get('cards')
    if not isinstance(cards, dict):
        return ['methods.json: cards 는 객체']
    for cid, c in cards.items():
        w = f'methods[{cid}]'
        if not CARD_RE.match(cid):
            errs.append(f'{w}: 번호는 M-YYMMDD-NN')
        if not isinstance(c, dict):
            errs.append(f'{w}: 카드는 객체')
            continue
        for k in ('title', 'wanted'):
            if not isinstance(c.get(k), str) or not c[k].strip():
                errs.append(f'{w}: {k} 가 비어 있음')
        if not isinstance(c.get('steps'), list) or not c['steps']:
            errs.append(f'{w}: steps(순서) 가 비어 있음')
        for k in ('tools', 'steps', 'checks'):
            if k in c and not isinstance(c[k], list):
                errs.append(f'{w}: {k} 는 목록')
            elif any(not isinstance(x, str) or not x.strip() for x in (c.get(k) or [])):
                errs.append(f'{w}: {k} 의 항목은 빈칸 아닌 글')
        when = c.get('when') if c.get('when') is not None else {}
        kws = []
        if not isinstance(when, dict):
            errs.append(f'{w}: when 은 객체')
        else:
            for k, vals in when.items():
                if not isinstance(vals, list) or any(not isinstance(v, str) or not v.strip() for v in vals):
                    errs.append(f'{w}: when.{k} 는 글 목록')
                    continue
                if k == 'keywords':
                    kws = vals
                    continue
                if dim_values:
                    if k not in dim_values:
                        errs.append(f'{w}: when 의 {k!r} 는 차원이 아님')
                        continue
                    for v in vals:
                        if v not in dim_values[k]:
                            errs.append(f'{w}: when.{k} 값 {v!r} 가 차원에 없음')
        if c.get('status', 'active') == 'active':
            for k, v in [('title', c.get('title')), ('wanted', c.get('wanted'))] + [(f'{n}', x) for n in ('tools', 'steps', 'checks') for x in (c.get(n) if isinstance(c.get(n), list) else [])] + [('keywords', x) for x in kws]:
                names = phrase(v)
                if names:
                    errs.append(f'{w}: {k} 「{v}」 가 부정 꼴({" · ".join(names)}) — 되는 말로 고쳐 쓴다')
        if c.get('scope') not in SCOPES:
            errs.append(f'{w}: scope 는 global(전역 공통)/project(프로젝트 한정)')
        if not isinstance(c.get('rule'), str) or not c['rule'].strip():
            errs.append(f'{w}: rule(다음 작업 적용 규칙 1~2줄)이 비어 있음')
        elif c.get('status', 'active') == 'active' and phrase(c['rule']):
            errs.append(f'{w}: rule 「{c["rule"]}」 가 부정 꼴({" · ".join(phrase(c["rule"]))}) — 되는 말로 고쳐 쓴다')
        if c.get('status', 'active') not in ('active', 'retired'):
            errs.append(f'{w}: status 는 active/retired')
        if not isinstance(c.get('version'), int) or isinstance(c.get('version'), bool) or c['version'] < 1:
            errs.append(f'{w}: version 은 1 이상 정수')
        hist = c.get('history')
        if not isinstance(hist, list) or not hist:
            errs.append(f'{w}: history 가 비어 있음')
        else:
            if len(hist) != c.get('version'):
                errs.append(f'{w}: history({len(hist)}건)와 version({c.get("version")})이 다름 — 고칠 때마다 version +1 과 history 한 줄')
            for h in hist:
                if not isinstance(h, dict) or not iso_ok(h.get('date')):
                    errs.append(f'{w}.history: 항목은 객체이고 date 는 YYYY-MM-DD')
        ev = c.get('evidence')
        if not isinstance(ev, list) or not ev:
            errs.append(f'{w}: evidence(근거 원문)가 비어 있음 — 출처 필수')
        elif any(not isinstance(x, dict) or not isinstance(x.get('said'), str) for x in ev):
            errs.append(f'{w}: evidence 항목은 said(원문 글)를 가진 객체')
        lf = c.get('learned_from', [])
        if not isinstance(lf, list) or any(not isinstance(x, dict) for x in lf):
            errs.append(f'{w}: learned_from 은 객체 목록')
    return errs


def summary_text(data):
    cards = {k: c for k, c in (data.get('cards') or {}).items() if c.get('status', 'active') == 'active'}
    lines = ['# 작업 방법 요약 (자동 생성 — 고칠 때는 journal.py promote 로 카드를 고친다)', '',
             '원하는 결과가 나온 방법을 모은 것이다. 같은 종류의 일을 시작할 때 이 순서대로 한다.',
             '근거 원문은 `methods.json` 의 evidence 에 따로 있다.', '']
    if not cards:
        lines.append('_아직 카드가 없다._')
    for cid, c in sorted(cards.items()):
        when = c.get('when') or {}
        bits = [f'{k}={",".join(map(str, v)) if isinstance(v, list) else v}' for k, v in when.items() if k != 'keywords' and v]
        kw = [str(x) for x in (when.get('keywords') or [])]
        sc = SCOPES.get(c.get('scope'), str(c.get('scope')))
        if c.get('scope') == 'project':
            sc += '(' + ', '.join(sorted({str(x.get('project')) for x in c.get('learned_from') or [] if isinstance(x, dict)})) + ')'
        lines += [f'## {cid} {c.get("title")} (v{c.get("version")})', '',
                  f'- 적용 범위: {sc}',
                  f'- 다음 작업 적용 규칙: {c.get("rule")}',
                  f'- 언제: {" · ".join(bits) if bits else "모든 자료"}' + (f' · 낱말 {", ".join(kw)}' if kw else ''),
                  f'- 원하는 결과: {c.get("wanted")}']
        if c.get('tools'):
            lines.append(f'- 도구: {" · ".join(map(str, c["tools"]))}')
        lines.append('- 순서:')
        lines += [f'  {i}. {s}' for i, s in enumerate(c.get('steps') or [], 1)]
        if c.get('checks'):
            lines.append('- 확인:')
            lines += [f'  - {s}' for s in c['checks']]
        lines.append('')
    return '\n'.join(lines).rstrip('\n') + '\n'


def write_summary(store=None, data=None):
    p = cards_path(store)
    data = data if data is not None else load_cards(p)
    return write_text(p.parent / SUMMARY_NAME, summary_text(data))


def next_card_id(cards):
    stem = 'M-' + datetime.date.today().strftime('%y%m%d') + '-'
    n = 1
    while f'{stem}{n:02d}' in cards:
        n += 1
    return f'{stem}{n:02d}'


# ── 명령 ─────────────────────────────────────────────────────────────

def cmd(argv, root=None, store=None):
    import argparse
    ap = argparse.ArgumentParser(prog='journal.py', add_help=True)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def lec(p):
        p.add_argument('--lecture', required=True)
        return p

    def said(p):
        p.add_argument('--said')
        p.add_argument('--said-file')
        return p
    o = said(lec(sub.add_parser('open')))
    o.add_argument('--title', required=True)
    o.add_argument('--why', default='')
    o.add_argument('--ref', default='')
    o.add_argument('--at', default=None)
    e = said(lec(sub.add_parser('eval')))
    e.add_argument('id')
    e.add_argument('--liked', action='append', default=[])
    e.add_argument('--disliked', action='append', default=[])
    e.add_argument('--at', default=None)
    c = said(lec(sub.add_parser('correct')))
    c.add_argument('id')
    c.add_argument('--at', default=None)
    s = lec(sub.add_parser('settle'))
    s.add_argument('id')
    s.add_argument('--wanted', required=True)
    s.add_argument('--tool', action='append', default=[])
    s.add_argument('--step', action='append', default=[])
    s.add_argument('--check', action='append', default=[])
    d = lec(sub.add_parser('drop'))
    d.add_argument('id')
    d.add_argument('--why', required=True)
    d.add_argument('--once', action='store_true', help='이번 작업에만 쓴 일회성 요구')
    pr = lec(sub.add_parser('promote'))
    pr.add_argument('id')
    pr.add_argument('--card', default=None)
    pr.add_argument('--title', default=None)
    pr.add_argument('--ff', action='append', default=[])
    pr.add_argument('--type', action='append', default=[])
    pr.add_argument('--keyword', action='append', default=[])
    pr.add_argument('--rule', default=None, help='다음 작업에 바로 적용할 규칙 1~2줄(되는 말) — 새 카드는 꼭 준다')
    pr.add_argument('--scope', choices=sorted(SCOPES), default=None, help='global 전역 공통 · project 프로젝트 한정(새 카드 기본 project)')
    pr.add_argument('--replace-when', action='store_true', help='카드를 고칠 때 when 전체를 이번 값으로 바꾼다(없으면 준 조건만 바꾼다)')
    pr.add_argument('--what', default=None, help='카드를 고칠 때 history 에 남길 한 줄(무엇이 달라졌나)')
    lec(sub.add_parser('list'))
    ck = lec(sub.add_parser('check'))
    ck.add_argument('--final', action='store_true')
    cd = sub.add_parser('cards')
    cd.add_argument('--check', action='store_true')
    ph = sub.add_parser('phrase')
    ph.add_argument('text')
    a = ap.parse_args(argv)

    if a.cmd == 'phrase':
        names = phrase(a.text)
        print('되는 말' if not names else '부정 꼴: ' + ' · '.join(names) + '\n' + REWRITE_HINT)
        return 0 if not names else 2
    if a.cmd == 'cards':
        p = cards_path(store)
        data = load_cards(p)
        errs = validate_cards(data, _dim_values(store))
        for x in errs:
            print('오류:', x)
        if not errs and not a.check and store_writable(store):
            with file_lock(p):
                print(f'{SUMMARY_NAME} {"갱신함" if write_summary(store, data) else "변경 없음"}')
        print('문제 없음' if not errs else f'오류 {len(errs)}개', f'· 카드 {len(data.get("cards") or {})}개')
        return 1 if errs else 0

    L = lecture_dir(a.lecture, root)
    if not L.is_dir():
        print(f'작업 폴더가 없음: {L}', file=sys.stderr)
        return 2
    if a.cmd in ('list', 'check'):
        return _run(a, L, *load_journal(L), store)
    jp0 = pathlib.Path(L) / JOURNAL_REL
    with file_lock(jp0):  # 읽기부터 쓰기까지 한 덩어리 — 동시에 고쳐도 한쪽이 덮이지 않게
        return _run(a, L, *load_journal(L), store)


def _run(a, L, jp, j, store):
    if a.cmd == 'list':
        for t in j['threads']:
            print(f'{t["id"]} [{t.get("status")}{" · 일회성" if t.get("once") else ""}] {t.get("title")}' + (f' → {t["card"]}' if t.get('card') else ''))
        print(f'갈래 {len(j["threads"])}개')
        return 0
    if a.cmd == 'check':
        probs = [x for t in j['threads'] for x in thread_problems(t, a.final)]
        for x in probs:
            print('문제:', x)
        print('문제 없음' if not probs else f'문제 {len(probs)}개', f'· 갈래 {len(j["threads"])}개')
        return 1 if probs else 0
    if a.cmd == 'open':
        n = 1 + max([int(t['id'][1:]) for t in j['threads'] if THREAD_RE.match(t.get('id', ''))] or [0])
        tid = f'J{n:02d}'
        j['threads'].append({'id': tid, 'title': a.title, 'opened': a.at or today(), 'status': 'open',
                             'request': {'said': said_of(a), 'at': a.at or today(), 'ref': a.ref},
                             'why_unusual': a.why, 'evaluations': [], 'corrections': [],
                             'wanted': '', 'method': {'tools': [], 'steps': [], 'checks': []}, 'card': None})
        write_json(jp, j)
        print(tid)
        return 0
    t = find(j, a.id)
    if a.cmd in ('eval', 'correct', 'settle'):
        if a.cmd == 'settle':
            if refuse_negative([('wanted', a.wanted)] + [('tool', x) for x in a.tool] + [('step', x) for x in a.step] + [('check', x) for x in a.check]):
                return 2
            if not a.step:
                print('--step 이 하나 이상 필요하다(원하는 결과가 나온 순서)', file=sys.stderr)
                return 2
            t['wanted'], t['method'] = a.wanted, {'tools': a.tool, 'steps': a.step, 'checks': a.check}
        elif a.cmd == 'eval':
            t['evaluations'].append({'at': a.at or today(), 'said': said_of(a), 'liked': a.liked, 'disliked': a.disliked})
        else:
            t['corrections'].append({'at': a.at or today(), 'said': said_of(a)})
        t['rev'] = t.get('rev', 0) + 1  # 바뀔 때마다 — 카드로 올린 판(promoted_rev)과 견준다
        if t['status'] == 'promoted':
            t['status'] = 'settled'
            print(f'{t["id"]}: 카드 {t.get("card")} 로 올린 뒤 바뀜 — promote 로 다시 올린다', file=sys.stderr)
        elif t['status'] == 'open' and a.cmd == 'settle':
            t['status'] = 'settled'
    elif a.cmd == 'drop':
        t['status'], t['drop_reason'] = 'dropped', a.why
        if a.once:
            t['once'] = True
    elif a.cmd == 'promote':
        probs = thread_problems(t)
        if t.get('status') not in ('settled', 'promoted') or probs:
            for x in probs or [f'{t["id"]}: settle 로 원하는 결과와 방법을 먼저 적는다']:
                print('막음:', x, file=sys.stderr)
            return 2
        if not store_writable(store):
            return 2
        title = a.title or t['title']
        if refuse_negative([('title', title)] + [('keyword', x) for x in a.keyword] + ([('rule', a.rule)] if a.rule else [])):
            return 2
        project, rev = L.name, t.get('rev', 0)
        cp = cards_path(store)
        with file_lock(cp):
            cards = load_cards(cp)
            # 같은 판을 이미 올렸으면(앞 실행이 카드는 쓰고 일지를 못 쓴 채 멈춤) 카드는 그대로 두고 일지만 맞춘다
            done = [k for k, c in cards['cards'].items() if isinstance(c, dict) and any(
                isinstance(x, dict) and x.get('project') == project and x.get('thread') == t['id'] and x.get('rev', 0) == rev
                for x in c.get('learned_from', []))]
            if done:
                cid = done[0]
                print(f'{t["id"]}: 이 판은 이미 {cid} 에 올라 있음 — 일지만 맞춘다', file=sys.stderr)
            else:
                ev = [{'kind': 'request', 'said': t['request']['said'], 'at': t['request'].get('at'), 'ref': t['request'].get('ref', '')}]
                ev += [{'kind': 'evaluation', 'said': x['said'], 'at': x.get('at'), 'liked': x.get('liked', []), 'disliked': x.get('disliked', [])} for x in t['evaluations']]
                ev += [{'kind': 'correction', 'said': x['said'], 'at': x.get('at')} for x in t['corrections']]
                for x in ev:
                    x['project'] = project
                when = {k: v for k, v in (('file_format', a.ff), ('material_type', a.type), ('keywords', a.keyword)) if v}
                if a.card and a.card not in cards['cards']:
                    print(f'막음: 카드 {a.card} 가 없음 — 고칠 카드 번호를 cards · list 로 확인한다(새 카드는 --card 없이 올린다)', file=sys.stderr)
                    return 2
                if a.card and (cards['cards'][a.card] or {}).get('status') == 'retired':
                    print(f'막음: 카드 {a.card} 는 은퇴(retired) — 요약에 나오지 않는다. 되살리려면 methods.json 의 status 를 active 로 바꾼 뒤 올린다', file=sys.stderr)
                    return 2
                cid = a.card or t.get('card')
                learned = {'project': project, 'thread': t['id'], 'rev': rev}
                if cid and cid in cards['cards']:
                    c = cards['cards'][cid]
                    c.update({'title': title, 'wanted': t['wanted'], 'tools': t['method']['tools'],
                              'steps': t['method']['steps'], 'checks': t['method']['checks'], 'updated': today()})
                    if a.rule:
                        c['rule'] = a.rule
                    if a.scope:
                        c['scope'] = a.scope
                    if a.replace_when:
                        c['when'] = when
                    elif when:
                        c['when'] = {**(c.get('when') or {}), **when}
                    c['version'] += 1
                    c['history'].append({'date': today(), 'project': project, 'what': a.what or f'{t["id"]} 의 결과로 방법을 고침'})
                    known = {(x.get('kind'), x.get('said'), x.get('at'), x.get('project')) for x in c['evidence'] if isinstance(x, dict)}
                    c['evidence'] += [x for x in ev if (x['kind'], x['said'], x.get('at'), project) not in known]
                    c.setdefault('learned_from', []).append(learned)
                else:
                    if not a.rule:
                        print('막음: 새 카드는 --rule(다음 작업에 바로 적용할 규칙 1~2줄 · 되는 말)이 필요하다', file=sys.stderr)
                        return 2
                    cid = cid or next_card_id(cards['cards'])
                    cards['cards'][cid] = {'title': title, 'scope': a.scope or 'project', 'rule': a.rule, 'when': when, 'wanted': t['wanted'], 'tools': t['method']['tools'],
                                           'steps': t['method']['steps'], 'checks': t['method']['checks'], 'status': 'active',
                                           'version': 1, 'updated': today(),
                                           'history': [{'date': today(), 'project': project, 'what': a.what or '처음 기록'}],
                                           'learned_from': [learned], 'evidence': ev}
                errs = validate_cards(cards, _dim_values(store))
                if errs:
                    for x in errs:
                        print('막음:', x, file=sys.stderr)
                    return 2
                write_json(cp, cards)
            write_summary(store, cards)
        t['status'], t['card'], t['promoted_rev'] = 'promoted', cid, rev
        print(cid)
    write_json(jp, j)
    return 0


def _dim_values(store=None):
    try:
        p = (pathlib.Path(store) if store else None)
        if p is None:
            import store as ST
            dp = ST.path('dimensions.json')
        else:
            dp = p / 'dimensions.json'
        d = json.loads(pathlib.Path(dp).read_bytes().decode('utf-8'))
        return {x['id']: {v['id'] for v in x.get('values', [])} for x in d.get('dimensions', []) if x.get('type') in ('single', 'multi')}
    except Exception:  # noqa: BLE001
        return None


# ── 자체 시험 ─────────────────────────────────────────────────────────

def selftest():
    fails = []

    def ok(cond, what):
        print(('ok   ' if cond else 'FAIL ') + what)
        if not cond:
            fails.append(what)

    ok(phrase('자간은 한글 화면에서 단축키로 한 줄씩 맞춘다') == [], '되는 말은 통과')
    for bad in ('코드로 자간을 맞추지 않는다', '글자가 상자를 넘지 않는지', '줄바꿈 금지', '그렇게 하면 안 된다',
                '바로 아래에 글을 붙이지 말 것', '임의 작도를 지양', '겹침을 피한다', '잘리지 않게', '손대지 마라',
                '원본을 수정하지 않다', '원본을 수정하지 않아요', '자동 저장 안 하기', '수정 금지',
                '하지 않습니다', '넘치지 않아', '겹치지 않은 그림을 고른다', '하지 말라', '하지 말자',
                '잘린 곳이 없는지 본다', '겹침이 없도록 둔다', '안 쓰고 화면으로 한다', '안 보이게 둔다', '못 쓴다',
                'do not use code', 'avoid code', 'Never edit'):
        ok(bool(phrase(bad)), f'부정 꼴 잡음: {bad}')
    for good in ('빈칸 없이 채운다', '안쪽 여백을 둔다', '못을 박는 그림', '마지막 줄까지 본다', '가지마다 한 줄씩 둔다',
                 '복사본을 카피한다', '피해 범위를 확인한다', '피드백을 모은다', '빠짐없게 모두 확인한다',
                 '빈틈없게 채운다', '안에 넣는다', '안내문을 읽는다', 'Alt+Shift+N 으로 줄인다', 'avoidance 표를 읽는다'):
        ok(phrase(good) == [], f'되는 말 오인 없음: {good}')
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        store = root / 'store'
        (store / 'knowledge').mkdir(parents=True)
        (store / 'dimensions.json').write_text(json.dumps({'dimensions': [
            {'id': 'file_format', 'type': 'multi', 'values': [{'id': 'hwpx'}, {'id': 'html'}]},
            {'id': 'material_type', 'type': 'single', 'values': [{'id': 'report_result'}]}]}), encoding='utf-8')
        lec = root / 'L1'
        (lec / 'materials').mkdir(parents=True)
        sf = root / 'said.txt'
        sf.write_text('자간 장평은 화면에서 직접 맞춰줘', encoding='utf-8')

        def run(*args):
            try:
                return cmd(list(args), root=root, store=store)
            except SystemExit as e:  # main 과 같게 — 안내 글이면 종료 코드 2
                return e.code if isinstance(e.code, int) else 2
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            r = run('open', '--lecture', 'L1', '--title', '한글 자간 맞추기', '--said-file', str(sf), '--ref', 'R45')
        ok(r == 0 and buf.getvalue().strip() == 'J01', '갈래 열기 J01')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run('eval', '--lecture', 'L1', 'J01', '--said', '코드로 한 건 다 실패했어', '--disliked', '코드로 한꺼번에 값 쓰기')
            run('correct', '--lecture', 'L1', 'J01', '--said', '맨 위부터 하나씩')
            r = run('settle', '--lecture', 'L1', 'J01', '--wanted', '코드로 맞추지 않는다', '--step', '맨 위 줄부터 맞춘다')
        ok(r == 2, 'settle: 부정 꼴 원하는 결과는 막음')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            r = run('settle', '--lecture', 'L1', 'J01', '--wanted', '줄마다 글자 사이가 고르다', '--step', '글자가 상자를 넘지 않게 본다')
        ok(r == 2, 'settle: 부정 꼴 순서는 막음')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            r = run('promote', '--lecture', 'L1', 'J01')
        ok(r == 2, 'promote: settle 전에는 막음')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            r = run('settle', '--lecture', 'L1', 'J01', '--wanted', '줄마다 글자 사이가 고르고 낱말이 한 줄에 든다',
                    '--tool', '한글 프로그램 창', '--step', '점검표를 만든다', '--step', '맨 위 줄부터 Alt+Shift+N · W 로 1 %씩 맞춘다',
                    '--check', '바로 아래 줄을 다시 본다')
        ok(r == 0, 'settle: 되는 말은 통과')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            r = run('check', '--lecture', 'L1', '--final')
        ok(r == 1, 'check --final: 카드로 안 올린 갈래는 실패')
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            r0 = run('promote', '--lecture', 'L1', 'J01', '--ff', 'hwpx')
            r = run('promote', '--lecture', 'L1', 'J01', '--ff', 'hwpx', '--keyword', '자간', '--scope', 'global', '--rule', '자간은 한글 화면에서 맨 위 줄부터 단축키로 맞춘다')
        cid = buf.getvalue().strip()
        ok(r0 == 2, 'promote: 새 카드는 --rule 없으면 막음')
        ok(r == 0 and CARD_RE.match(cid or ''), 'promote: 카드 번호')
        data = json.loads((store / 'knowledge' / CARDS_NAME).read_text(encoding='utf-8'))
        card = data['cards'].get(cid, {})
        ok(card.get('version') == 1 and any(e['kind'] == 'evaluation' for e in card.get('evidence', [])), '카드: version 1 · 근거에 평가 원문')
        summ = (store / 'knowledge' / SUMMARY_NAME).read_text(encoding='utf-8')
        ok('맨 위 줄부터' in summ and '다 실패' not in summ and '코드로 한꺼번에' not in summ, '요약: 되는 말만 · 근거 원문 없음')
        ok(all(not phrase(x) for x in summary_text({'cards': {}}).splitlines()), '요약 머리말도 되는 말')
        ok('적용 범위: 전역 공통' in summ and '다음 작업 적용 규칙: 자간은' in summ, '요약: 적용 범위 · 다음 작업 적용 규칙')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            r = run('open', '--lecture', 'L1', '--title', '빈 원문', '--said', '  ')
        ok(r != 0, 'open: 빈 원문은 막음')
        crlf = root / 'crlf.txt'
        crlf.write_bytes('\ufeff첫 줄\r\n둘째 줄\r\n'.encode('utf-8'))
        class A: pass
        aa = A(); aa.said_file, aa.said = str(crlf), None
        ok(said_of(aa) == '첫 줄\n둘째 줄', '--said-file: BOM · CRLF 를 걷어 원문 그대로')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            r = run('check', '--lecture', 'L1', '--final')
        ok(r == 0, 'check --final: 모두 올라가면 통과')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run('settle', '--lecture', 'L1', 'J01', '--wanted', '줄마다 글자 사이가 고르고 낱말이 한 줄에 든다', '--step', '점검표를 만든다', '--step', '맨 위 줄부터 맞춘다', '--step', '한 쪽마다 저장한다')
            r = run('promote', '--lecture', 'L1', 'J01', '--what', '한 쪽마다 저장')
        data = json.loads((store / 'knowledge' / CARDS_NAME).read_text(encoding='utf-8'))
        ok(r == 0 and data['cards'][cid]['version'] == 2 and len(data['cards'][cid]['history']) == 2, '다시 올리면 version +1 · history 한 줄')
        bad = json.loads(json.dumps(data))
        bad['cards'][cid]['steps'].append('손 줄바꿈을 쓰지 않는다')
        ok(any('부정 꼴' in x for x in validate_cards(bad)), 'validate_cards: 카드 안 부정 꼴은 오류')
        bad2 = json.loads(json.dumps(data))
        bad2['cards'][cid]['when'] = {'file_format': ['pdfx']}
        ok(any('차원에 없음' in x for x in validate_cards(bad2, _dim_values(store))), 'validate_cards: 없는 차원 값은 오류')
        bad3 = json.loads(json.dumps(data))
        bad3['cards'][cid]['evidence'] = []
        ok(any('evidence' in x for x in validate_cards(bad3)), 'validate_cards: 근거 없으면 오류')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run('open', '--lecture', 'L1', '--title', '다른 갈래', '--said', '이것도')
            r1 = run('drop', '--lecture', 'L1', 'J02', '--why', '같은 날 다른 요청으로 바뀜')
            r2 = run('check', '--lecture', 'L1', '--final')
        ok(r1 == 0 and r2 == 0, 'drop: 까닭과 함께 닫으면 --final 통과')
        # 올린 뒤 바뀌면 다시 올려야 한다
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run('eval', '--lecture', 'L1', 'J01', '--said', '좋아', '--liked', '한 줄씩')
            r = run('check', '--lecture', 'L1', '--final')
        ok(r == 1, '올린 뒤 평가가 더해지면 --final 실패(다시 promote)')
        # 같은 판을 다시 올리면(멈춘 뒤 재실행) 카드가 겹치지 않는다
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run('promote', '--lecture', 'L1', 'J01')
            jd = json.loads((lec / JOURNAL_REL).read_text(encoding='utf-8'))
            jd['threads'][0]['status'], jd['threads'][0]['card'] = 'settled', None  # 일지 쓰기 전에 멈춘 모습
            (lec / JOURNAL_REL).write_text(json.dumps(jd, ensure_ascii=False), encoding='utf-8')
            before = json.loads((store / 'knowledge' / CARDS_NAME).read_text(encoding='utf-8'))
            r = run('promote', '--lecture', 'L1', 'J01')
        after = json.loads((store / 'knowledge' / CARDS_NAME).read_text(encoding='utf-8'))
        ok(r == 0 and before == after and len(after['cards']) == 1, '같은 판 다시 올리기: 카드 그대로 · 새 카드 없음')
        # 키워드 부정 꼴 · 없는 --card · when 합치기
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run('correct', '--lecture', 'L1', 'J01', '--said', '보고서 종류에도')
            r1 = run('promote', '--lecture', 'L1', 'J01', '--keyword', '수정 금지')
            r2 = run('promote', '--lecture', 'L1', 'J01', '--card', 'M-991231-07')
            r3 = run('promote', '--lecture', 'L1', 'J01', '--type', 'report_result')
        w = json.loads((store / 'knowledge' / CARDS_NAME).read_text(encoding='utf-8'))['cards'][cid]['when']
        ok(r1 == 2, 'promote: 키워드 부정 꼴은 막음')
        ok(r2 == 2, 'promote: 없는 --card 는 막음(새 카드를 만들지 않음)')
        ok(r3 == 0 and w.get('file_format') == ['hwpx'] and w.get('keywords') == ['자간'] and w.get('material_type') == ['report_result'],
           'promote: 준 조건만 바꾸고 나머지 when 은 그대로')
        # 자료형이 틀린 카드는 예외 없이 오류로
        bad4 = {'cards': {cid: dict(after['cards'][cid], tools=[42], when={'keywords': [42]})}}
        errs4 = validate_cards(bad4)
        ok(any('tools' in x for x in errs4) and any('when.keywords' in x for x in errs4), 'validate_cards: 글 아닌 항목은 오류')
        ok(validate_cards({'cards': {cid: 'x'}}) and validate_cards({'cards': {cid: dict(after['cards'][cid], history=['x'])}}), 'validate_cards: 객체 아닌 카드 · 이력도 오류(예외 없음)')
        ok(bool(CARD_RE.match('M-261210-100')), '하루 100번째 카드 번호도 통과')
        bad5 = {'cards': {cid: dict(after['cards'][cid], when={'keywords': ['수정 금지']})}}
        ok(any('keywords' in x and '부정 꼴' in x for x in validate_cards(bad5)), 'validate_cards: 키워드 부정 꼴은 오류')
        bad6 = {'cards': {cid: {k: v for k, v in after['cards'][cid].items() if k != 'rule'}}}
        ok(any('rule' in x for x in validate_cards(bad6)), 'validate_cards: 다음 작업 규칙 없는 카드는 오류')
        import store as ST
        keep = ST.STORE_WRITABLE
        try:
            ST.STORE_WRITABLE = False
            with contextlib.redirect_stderr(io.StringIO()):
                ok(store_writable(None) is False, '데이터 폴더가 읽기 전용 starter 면 쓰지 않음')
        finally:
            ST.STORE_WRITABLE = keep
        # 잠금: 남이 잡은 잠금은 기다리다 멈춘다, 오래된 잠금은 걷어 낸다
        lk = root / 'x.json'
        pathlib.Path(str(lk) + '.lock').write_text('1')
        try:
            with file_lock(lk, wait=0.3):
                got = True
        except SystemExit:
            got = False
        ok(not got, '잠금: 남이 쥔 잠금은 얻지 못함')
        os.utime(str(lk) + '.lock', (0, 0))
        with file_lock(lk, wait=0.3):
            ok(True, '잠금: 오래된 잠금은 걷어 내고 얻음')
        ok(not pathlib.Path(str(lk) + '.lock').exists(), '잠금: 끝나면 풂')
    print('자체 시험 통과' if not fails else f'자체 시험 실패 {len(fails)}개')
    return 1 if fails else 0


def main(argv):
    if argv and argv[0] == 'selftest':
        return selftest()
    try:
        return cmd(argv)
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 2
        return e.code if isinstance(e.code, int) else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
