#!/usr/bin/env python3
"""프로젝트 현황판 — 말씀 하나가 어떻게 이어지고 어디가 아직 안 끝났는지를 한 화면으로 (사용자 지시 2026-12-20, docs/00_현황판.json R191).

화면(board_template.html)에 보이는 것:
  흐름        말씀에서 시작해 되물음 · 준비 · 안내가 오른쪽으로 이어진다. 갈래는 아래로 내려가고 다시 합쳐질 수 있다.
              마지막이 「끝 · 그만둠」 이 아닌 곳에는 전구와 테두리가 켜진다(사람이 표시하지 않아도 저절로).
  말씀 분류    말씀 카드마다 네 칸(결과물에 · 지키기 · 우리끼리 · 따로) 가운데 고른 칸을 보이고, 눌러서 고친다. 이 JSON 옆의 말씀분류/00_말씀분류.json 을 읽는다.
  결과물      만든 파일과 HTML. tabs 에 적은 HTML 은 현황판 안에서 열린다.

사용법 (레포 어디서든):
  python3 build_board.py --add <00_현황판.json> <글파일|->   말씀과 안내를 흐름에 잇고 HTML 을 다시 만든다
  python3 build_board.py <00_현황판.json>          검사하고 HTML 을 만든다(같은 데이터면 같은 파일)
  python3 build_board.py --check [<json>…]         HTML 이 데이터와 같은지(없으면 레포의 모든 현황판)
  python3 build_board.py --status [--brief]        현황판 목록 · 안 끝난 곳 · 현황판이 없는 프로젝트(세션 시작 훅)
  python3 build_board.py --init <프로젝트 폴더> --name <이름> [--title <제목>]
                                                   빈 현황판을 만든다(new-lecture.sh 가 부른다)
  python3 build_board.py --hook                    커밋 훅: 데이터만 고치고 HTML 을 다시 안 만든 현황판 · 현황판이 없는 프로젝트를 막는다
  python3 build_board.py --split <00_현황판.json> <탭 id> [--out <경로>]
                                                   현황판 안의 HTML 하나를 따로 쓸 파일로 꺼낸다
  python3 build_board.py --selftest

--add 의 글파일 — 「# 종류」 줄 아래에 글. 종류는 말씀 · 되물음 · 준비 · 안내 · 끝 · 그만
  # 말씀 < A12                  A12 뒤에 잇는다. 여러 곳을 합치려면 < A12 A15
  (사용자 원문 그대로)
  # 준비                        < 가 없으면 바로 위 글 뒤에 잇는다
  (먼저 설치하거나 정해야 하는 것)
  # 안내 < R72 + 폴더/파일.hwpx   + 는 결과물(O 번호 또는 레포 기준 경로). 같은 < 를 두 번 쓰면 갈래가 된다
  (AI 가 마지막에 드린 안내만 짧게 — 한 일을 늘어놓지 않는다)
  # 말씀 = 새 실의 이름           < 없이 = 가 있으면 새로 시작한다
  더 붙일 수 있는 것: ? 전구 옆에 쓸 말   @ 2026-12-20 14:20

데이터 (00_현황판.json):
  {"version": 2, "project": {"name", "title", "started", "updated"}, "out": "<HTML 경로 — 이 JSON 기준>",
   "requests": [{"id": "R01", "date", "at", "where", "text": "<사용자 원문 그대로>", "after": ["A01"], "name": "<실의 이름>"}],
   "steps": [{"id": "A01", "kind": "ask|prep|tell|done|stop", "text", "at", "after": ["R01"], "outputs": ["O01"], "wait": "<전구 옆에 쓸 말>"}],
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
import urllib.parse

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
SAYINGS = ('말씀분류', '00_말씀분류.json')
SAYINGS_TOOL = '.claude/skills/ArtworkOffice-taste-loop/scripts/sayings.py'
BUNDLED = (HERE.parent / 'SKILL.md').is_file()  # 취향 학습 스킬에 함께 실린 사본(설치한 곳) — 레포의 원본은 scripts/project-board
TEMPLATE = HERE / 'board_template.html'
KINDS = {'되물음': 'ask', '준비': 'prep', '안내': 'tell', '끝': 'done', '그만': 'stop'}
ID_RE = {'requests': re.compile(r'R\d{2,}'), 'steps': re.compile(r'A\d{2,}'), 'tasks': re.compile(r'T\d{2,}'), 'outputs': re.compile(r'O\d{2,}'), 'tabs': re.compile(r'H\d{2,}')}
# 옛 할 일 카드의 상태 → (흐름의 종류, 전구 옆에 쓸 말, 내 차례인가)
OLD = {'done': ('done', None, False), 'dropped': ('stop', None, False), 'todo': ('tell', '아직 시작 전', False), 'doing': ('tell', '하는 중', False),
       'review': ('tell', '내가 확인할 차례', True), 'blocked': ('tell', '막힘', True), 'pc': ('tell', 'PC에서 할 일', True)}
BLOCK = re.compile(r'(?m)^# (말씀|되물음|준비|안내|끝|그만)(?=[ \t]|\r?$)(.*)$')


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
    for s in d.get('steps') or []:
        if s.get('kind') not in KINDS.values():
            errs.append(f'{s.get("id")}: 모르는 종류 {s.get("kind")!r}')
        if not s.get('after'):
            errs.append(f'{s.get("id")}: 어느 말씀 뒤인지(after) 없음')
        if s.get('kind') not in ('done', 'stop') and not str(s.get('text') or '').strip():
            errs.append(f'{s.get("id")}: 글이 비었음')
    for t in d.get('tasks') or []:
        if t.get('status') not in OLD:
            errs.append(f'{t.get("id")}: 모르는 상태 {t.get("status")!r}')
        if not str(t.get('title') or '').strip():
            errs.append(f'{t.get("id")}: 제목이 없음')
    for x in (d.get('tasks') or []) + (d.get('tabs') or []):
        for p in x.get('from') or []:
            if seen.get(p) != 'requests':
                errs.append(f'{x.get("id")}: 없는 요청({p})')
    for x in (d.get('tasks') or []) + (d.get('steps') or []):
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
        put(r['id'], 'say', r['text'], r.get('at') or r.get('date'), r.get('after') or chain, name=r.get('name'))
        before[top(r['id'])] = [r['id']]
    for t in d.get('tasks') or []:
        kind, wait, mine = OLD[t['status']]
        seen = [f'{o.get("at", "")[:16].replace("T", " ")}  {o.get("text", "")}'.strip() for o in t.get('observations') or []]
        src = sorted(t.get('from') or [], key=order.get)
        more = [str(t.get('note') or '').strip(), *seen, '나온 말씀: ' + ' · '.join(src) if len(src) > 1 else '']
        put(t['id'], kind, t['title'], t.get('updated'), src[-1:], more='\n\n'.join(x for x in more if x), outs=t.get('outputs'), wait=wait)
        if wait:
            out[-1]['mine'] = mine
    for s in d.get('steps') or []:
        put(s['id'], s['kind'], s.get('text'), s.get('at'), s['after'], outs=s.get('outputs'), wait=s.get('wait'))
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


def open_ends(nodes):
    """아직 안 끝난 곳 — 뒤에 이어진 것이 없고 「끝 · 그만둠」 도 아닌 카드."""
    reached = {p for n in nodes for p in n['after']}
    return [n for n in nodes if n['id'] not in reached and n['k'] not in ('done', 'stop')]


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
        raise ValueError('「# 말씀」 · 「# 안내」 같은 줄로 시작해야 함(종류: 말씀 · 되물음 · 준비 · 안내 · 끝 · 그만)')
    out = []
    for i, m in enumerate(heads):
        body = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)].strip('\n')
        b = {'kind': m.group(1), 'text': body.rstrip()}
        rest = (' ' + m.group(2).strip()) if m.group(2).strip() else ''
        marks = re.split(r' ([<=?@+]) +', rest)
        if marks[0].strip():
            raise ValueError(f'「{m.group(0)}」: 모르는 말 {marks[0].strip()!r} — < 이을 곳, = 실 이름, + 결과물, ? 전구 옆에 쓸 말, @ 시각')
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


def add(json_path, text):
    """말씀 · 안내를 흐름에 잇고 → 새로 붙은 id 목록. 잘못이 있으면 아무것도 쓰지 않는다."""
    d, new = load(json_path), []
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')

    def next_id(kind, letter):
        return f'{letter}{max([int(x["id"][1:]) for x in d.get(kind) or []] or [0]) + 1:02d}'
    for b in read_blocks(text):
        say = b['kind'] == '말씀'
        after = b.get('after') or ([] if not new or (say and b.get('name')) else [new[-1]])
        at = b.get('at') or now
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?', at):
            raise ValueError(f'시각은 「2026-12-20 14:20」 꼴로 — {at}')
        outs = []
        for o in b.get('outs') or []:
            o = canon_rel(o) + ('/' if o.endswith('/') else '')
            known = next((x['id'] for x in d.get('outputs') or [] if o in (x['id'], x.get('path'))), None)
            if not known:
                if ID_RE['outputs'].fullmatch(o) or not (repo_root(pathlib.Path(json_path).resolve().parent) / o).exists():
                    raise ValueError(f'결과물이 없음 — {o}')
                known = next_id('outputs', 'O')
                d.setdefault('outputs', []).append({'id': known, 'title': posixpath.basename(o.rstrip('/')), 'path': o})
            outs.append(known)
        if say:
            if not b['text'].strip():
                raise ValueError('말씀 원문이 비었음')
            same = next((n['id'] for n in open_ends(flow_nodes(d)) if n['k'] == 'say' and n['t'] == b['text'].strip()), None)
            if same:
                raise ValueError(f'같은 말씀이 이미 {same} 로 있음 — 안내를 「< {same}」 로 잇는다')
            x = {'id': next_id('requests', 'R'), 'date': at[:10], 'at': at, 'text': b['text'], **({'after': after} if after else {}), **({'name': b['name']} if b.get('name') else {})}
            d.setdefault('requests', []).append(x)
        else:
            x = {'id': next_id('steps', 'A'), 'kind': KINDS[b['kind']], 'text': b['text'], 'at': at, 'after': after, **({'outputs': outs} if outs else {}), **({'wait': b['wait']} if b.get('wait') else {})}
            d.setdefault('steps', []).append(x)
        new.append(x['id'])
    d['version'] = 2
    d.setdefault('project', {})['updated'] = max(str(d['project'].get('updated') or ''), now[:10])
    errs, _ = validate(d)
    errs = errs or tangled(d, new)
    if errs:
        raise ValueError(' / '.join(errs))
    save(json_path, d)
    return new


def tangled(d, new):
    """답마다 다음 글을 서로 모두 이은 곳 — 무엇이 무엇에서 나왔는지 알 수 없게 된다(사용자 지시 2026-12-20, R196)."""
    after = {x['id']: set(x.get('after') or []) for x in (d.get('requests') or []) + (d.get('steps') or [])}
    for x in new:
        for y, up in after.items():
            both = sorted(after[x] & up) if y != x else []
            if len(both) > 1:
                return [f'{y} 와 {x} 가 {" · ".join(both)} 에 서로 모두 이어짐 — 실제로 이어받은 글 하나에만 잇고, 이어지지 않는 답은 「# 끝 < {both[-1]}」 으로 닫는다']
    return []


def cmd_add(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        raw = sys.stdin.buffer.read() if argv[1] == '-' else pathlib.Path(argv[1]).read_bytes()
        new = add(argv[0], raw.decode('utf-8-sig'))
    except (OSError, ValueError) as e:
        print(f'오류: {e}')
        return 1
    print('이음: ' + ' · '.join(new))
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
    new = add(jp, '# 말씀 < A03 @ 2026-12-20 11:00\n# 제목이 든 원문\n\n둘째 줄\n# 되물음 ? 내일 정함\n어느 쪽?\n# 준비 < R03 + docs/a_결과.md + docs/g\n먼저 설치\n# 말씀 = 새 실\n다른 말씀\n# 끝\n')
    x = load(jp)
    ok(new == ['R03', 'A05', 'A06', 'R04', 'A07'] and x['requests'][2]['text'] == '# 제목이 든 원문\n\n둘째 줄' and x['requests'][2]['after'] == ['A03'], '말씀을 원문 그대로 잇고 번호를 붙임')
    ok(x['steps'][4]['after'] == ['R03'] and x['steps'][4]['wait'] == '내일 정함' and x['steps'][5]['after'] == ['R03'] and x['steps'][5]['outputs'] == ['O01', 'O03'] and 'after' not in x['requests'][3] and x['steps'][6]['after'] == ['R04'], '적지 않으면 바로 위에 잇고, 같은 곳을 두 번 적으면 갈래 · 결과물 등록 · 새 실')
    ok(build(jp, quiet=True) == 0 and [n['id'] for n in open_ends(payload()['nodes'])] == ['A05', 'A06'], '이은 뒤 다시 만들면 안 끝난 곳이 바로 보임')
    before = jp.read_bytes()
    for text, word, what in (('안녕', '시작해야', '종류 없이 쓰면 멈춤'), ('# 안내\n가', '어느 말씀', '이을 곳이 없으면 멈춤'), ('# 안내 < R99\n가', '없는 곳', '없는 곳이면 멈춤'),
                             ('# 안내 < R03\n가\n# 안내 < R03\n나\n# 되물음 < A04 A05\n다\n# 되물음 < A04 A05\n라', '서로 모두 이어짐', '답마다 물음을 모두 이으면 멈춤'),
                             ('# 안내 < R03 + docs/없음.md\n가', '결과물이 없음', '없는 파일이면 멈춤'), ('# 안내 R03\n가', '모르는 말', '꺾쇠를 빠뜨리면 멈춤'), ('# 말씀 = 또\n', '비었음', '빈 말씀이면 멈춤')):
        ok(raises(lambda: add(jp, text), word) and jp.read_bytes() == before, what + '(아무것도 쓰지 않음)')
    add(jp, '# 말씀 = 셋째\n또 다른 말씀')
    ok(raises(lambda: add(jp, '# 말씀\n또 다른 말씀'), '이미 R05'), '답을 기다리는 같은 말씀을 두 번 넣지 않음')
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
