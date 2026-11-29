#!/usr/bin/env python3
"""기존 템플릿 활용 — 템플릿 저장소 · 사용할 템플릿 (엔진 1.9.0, 스킬 3.1-0b).

인터뷰의 「기존 템플릿 활용」 목차(1부와 2부 사이)에서 받은 답을 다룬다.
  ① 템플릿 저장소: 모든 프로젝트가 함께 쓰는 즐겨찾기 목록 <데이터>/knowledge/template_store.json
     항목 kind = site · program · service · file · mine(내가 만든 양식). 「새로운 항목 추가」로 넣은 것과 올린 파일(확장자 상관없이)을 받는다.
     파일 자리: GitHub 한 파일 한도(100 MB) 미만은 <데이터>/knowledge/template_files/<항목 id>/ (레포 — 다른 PC 와 공유),
               그 이상은 이 PC 의 큰 파일 자리(scripts/local-tool-locations.json 의 template-big-files)에 두고 저장소에는 그 자리 기준 경로만
               (사용자 결정 2026-11-21 — 「1번인데 작다는 기준이 3번, 3번이 막혔을때 크다는 기준을 적용」).
  ② 사용할 템플릿: 이번에 쓸 것 → 프로젝트 materials/<YYMMDD>_템플릿분석/ 에 원본 사본(100 MB 이상은 큰 파일 자리) · 분석 노트 틀 · 분석 계획.
     분석 길: 문서 = kordoc · 이음오피스 / 웹 = ai-website-cloner-template / 프로그램 · 앱 = REA / 무엇이든 = craft-anything.
     그 뒤 추천 양식 N개(기본 10)를 template_kit(build_template.py)로 만든다.
  답 JSON 의 파일(base64 — template_files)은 꺼낸 뒤 답 파일에서 지운다(레포가 불지 않게). 커서 답에 못 넣은 파일(template_files_external)과
  이 브라우저에 없던 파일은 사용자가 <작업폴더>/materials/인터뷰/템플릿/ 에 직접 두면 이름으로 찾는다(--files-dir).

사용법:
  python3 templates.py list                                   저장소 목록
  python3 templates.py tools [--json]                         분석 도구 3개(ai-website-cloner-template · REA · craft-anything) 점검 · 없으면 설치 · MCP 등록 안내(종료 4)
  python3 templates.py ingest --answers <답변.json> [--files-dir <폴더>]
                                                              새 항목 · 올린 파일을 저장소에 넣는다(같은 id 는 빠진 파일만 채움)
  python3 templates.py prepare --lecture <작업폴더> --answers <답변.json> [--files-dir <폴더>]
                                                              사용할 템플릿의 원본 사본 · 분석 노트 틀 · 00_템플릿분석_계획.md
  python3 templates.py register <파일> --name <이름> [--note <메모>] [--tags 태그,…]
                                                              만든 양식(확정본)을 「내 양식」으로 저장소에 넣는다
  python3 templates.py selftest
종료 코드: 0 = 됨 · 2 = 잘못된 입력(아무것도 쓰지 않음) · 3 = 됐지만 빠진 파일이 있음(사용자에게 다시 받기) · 4 = 분석 도구가 없음(tools)
"""
import base64
import datetime
import json
import os
import pathlib
import re
import shutil
import socket
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import store as ST  # noqa: E402

LIMIT = 100 * 1024 * 1024  # GitHub 한 파일 한도 — 이 미만은 레포, 이상은 큰 파일 자리
KINDS = ('site', 'program', 'service', 'file', 'mine')
ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')  # 항목 id 는 폴더 이름이 된다 — 경로 문자(.. / \ :)를 받지 않는다(교차 검토 R03)
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}
DOC_EXT = ('.ppt', '.pptx', '.hwp', '.hwpx', '.doc', '.docx', '.xls', '.xlsx', '.pdf', '.odt', '.odp', '.key')
WEB_EXT = ('.html', '.htm', '.mhtml')
BIN_EXT = ('.exe', '.msi', '.apk', '.ipa', '.app', '.dmg', '.dll', '.so', '.jar', '.wasm', '.zip', '.7z')


class Bad(Exception):
    """잘못된 입력 — 아무것도 쓰지 않고 멈춘다(종료 코드 2)."""


def today():
    return datetime.date.today()


def store_root():
    return pathlib.Path(ST.STORE)


def know():
    return store_root() / 'knowledge'


def writable():
    """쓰기는 초기화된 데이터 폴더에만 — 엔진 starter(배포본의 빈 저장소)는 고치지 않는다(교차 검토 R03 코덱스 5)."""
    starter = (HERE.parent / 'starter').resolve()
    if not getattr(ST, 'STORE_WRITABLE', True) or store_root().resolve() == starter:
        raise Bad('데이터 폴더가 없어 엔진 기본 저장소(starter)를 가리킵니다 — init_store.py 로 데이터 폴더를 만든 뒤 다시 실행하세요')
    return know()


def store_path():
    return know() / 'template_store.json'


def load_store():
    p = store_path()
    if p.exists():
        return json.loads(p.read_text(encoding='utf-8'))
    st = HERE.parent / 'starter' / 'knowledge' / 'template_store.json'
    return json.loads(st.read_text(encoding='utf-8')) if st.exists() else {'version': 1, 'items': [], 'page_roles': {}}


def save_store(d):
    d['updated'] = today().isoformat()
    p = writable() / 'template_store.json'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))


def safe_name(n):
    """파일 이름 하나 — 경로 문자 · 제어 문자 · Windows 예약 이름(CON · nul.txt …)을 피하고, 줄일 때 확장자를 지킨다."""
    n = pathlib.PureWindowsPath(str(n or 'file')).name  # 경로가 섞여 와도 이름만
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', n).strip(' .') or 'file'
    stem, dot, ext = n.rpartition('.')
    if not dot or len(ext) > 12:
        stem, ext = n, ''
    if stem.split('.')[0].upper() in RESERVED:
        stem = '_' + stem
    stem = stem[:max(1, 120 - len(ext) - 1)]
    return f'{stem}.{ext}' if ext else stem


def inside(base, p):
    base, p = pathlib.Path(base).resolve(), pathlib.Path(p).resolve()
    if p != base and base not in p.parents:
        raise Bad(f'정해진 폴더 밖으로 나가는 경로: {p}')
    return p


def unique(d, name):
    """같은 이름이 이미 있으면 「이름 (2).확장자」 — 서로 다른 파일이 덮어쓰지 않게(교차 검토 R03)."""
    p = d / name
    stem, dot, ext = name.rpartition('.')
    if not dot:
        stem, ext = name, ''
    k = 2
    while p.exists():
        p = d / (f'{stem} ({k}).{ext}' if ext else f'{stem} ({k})')
        k += 1
    return p


def big_dir():
    """이 PC 의 큰 파일 자리 — scripts/local-tool-locations.json 의 template-big-files(PC 이름별). 없으면 None."""
    env = os.environ.get('TASTE_LOOP_TEMPLATE_BIG_DIR')
    if env:
        return pathlib.Path(env)
    try:
        loc = json.loads((ST.project_root() / 'scripts' / 'local-tool-locations.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    me = socket.gethostname().upper()
    for it in (loc.get('template-big-files') or {}).get('installs', []):
        if str(it.get('computer', '')).upper() == me and it.get('path'):
            return pathlib.Path(it['path'])
    return None


def need_big():
    bd = big_dir()
    if bd is None:
        raise Bad('100 MB 이상 파일이 있어 큰 파일 자리가 필요합니다 — 사용자에게 자리를 물어 scripts/local-tool-locations.json 의 '
                  'template-big-files(이 PC 이름 · path)에 적은 뒤 다시 실행하세요')
    return bd


def put_file(name, data, sub):
    """저장소 파일 하나를 크기에 맞는 자리에 → {'path', 'big'}. path 는 레포 안이면 데이터 폴더 기준, 크면 큰 파일 자리 기준(다른 PC 에서도 같은 글)."""
    if not ID_RE.match(sub):
        raise Bad(f'항목 id {sub!r} 는 영문 · 숫자 · _ · - 만(폴더 이름이 됨)')
    if len(data) < LIMIT:
        base = writable() / 'template_files'
        d = inside(base, base / sub)
        d.mkdir(parents=True, exist_ok=True)
        p = unique(d, safe_name(name))
        p.write_bytes(data)
        return {'path': p.resolve().relative_to(store_root().resolve()).as_posix(), 'big': False}  # 둘 다 풀어서 견줌 — 상대 · 연결 경로의 저장소에서도(R05 클로드)
    base = need_big()
    d = inside(base, base / sub)
    d.mkdir(parents=True, exist_ok=True)
    p = unique(d, safe_name(name))
    p.write_bytes(data)
    return {'path': p.resolve().relative_to(pathlib.Path(base).resolve()).as_posix(), 'big': True}


def file_path(f):
    """저장소 파일 기록 → 이 PC 의 실제 경로(없으면 None)."""
    if f.get('big'):
        bd = big_dir()
        return (bd / f['path']) if bd else None
    return store_root() / f['path']


def read_answers(p):
    return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))


def size_ok(f, data):
    """답에 적힌 크기가 있으면 맞아야 한다(손상 · 다른 파일을 막음 — 교차 검토 R04)."""
    return not isinstance(f.get('size'), int) or f['size'] == len(data)


def decode(ans, f, files_dir=None, base=None):
    """답 JSON 의 파일 → bytes 또는 None. 차례: ① 답의 base64(엄격히 · 크기 대조) ② 앞에서 꺼내 둔 자리(template_files_extracted — 크기 · sha256 대조)
    ③ files_dir 에서 같은 이름 · 같은 크기(커서 답에 못 넣은 파일 · 브라우저에 없던 파일). 0 바이트 파일도 파일이다(R03 코덱스 8).
    한 자리가 손상 · 크기 다름이면 그 자리만 버리고 다음 자리를 본다(R05 코덱스 7). base = 답 파일이 있는 폴더(꺼낸 자리 기록은 그 기준 상대 경로)."""
    import binascii
    import hashlib
    blob = (ans.get('template_files') or {}).get(f.get('key'))
    if isinstance(blob, dict) and 'data' in blob:
        try:  # 글자열만 받는다 — {} · [] · 0 · false · null 을 빈 파일로 받지 않는다(R07 코덱스 2)
            data = base64.b64decode(blob['data'], validate=True) if isinstance(blob['data'], str) else None  # 손상된 base64 를 빈 파일로 받지 않는다(R04 코덱스 12)
        except (binascii.Error, ValueError, TypeError):  # 숫자 · 사전 같은 엉뚱한 값도 다음 출처로(R06 코덱스 7)
            data = None
        if data is not None and size_ok(f, data):
            return data
    ext = ans.get('template_files_extracted')
    rec = ext.get(f.get('key')) if isinstance(ext, dict) else None
    if isinstance(rec, dict) and rec.get('path'):
        p = pathlib.Path(rec['path'])
        if rec.get('root') == 'big':  # 큰 파일 자리 기준(다른 드라이브 — R06 코덱스 5)
            bd = big_dir()
            p = (pathlib.Path(bd) / p) if bd is not None else None
        elif not p.is_absolute() and base is not None:
            p = pathlib.Path(base) / p
        if p is not None and p.is_file():
            data = p.read_bytes()
            if len(data) == rec.get('size') and hashlib.sha256(data).hexdigest() == rec.get('sha256') and size_ok(f, data):  # 요청 크기도(R05 코덱스 8)
                return data
    if files_dir:
        p = pathlib.Path(files_dir) / safe_name(f.get('name'))
        if p.is_file():
            data = p.read_bytes()
            if size_ok(f, data):  # 이름만 같은 다른 파일은 받지 않는다(R04 클로드 8)
                return data
    return None


def strip_answers(path, ans, done):
    """꺼낸 파일의 base64 를 답 파일에서 지우고 어디에 두었는지(경로 · 크기 · sha256)를 남긴다 — 레포에 수십 MB 가 들어가지 않게,
    그리고 같은 답으로 다시 돌리거나 ingest · prepare 를 어느 순서로 돌려도 파일을 다시 찾게(R04 코덱스 9 · 클로드 4). done = {key: (경로, bytes)}."""
    import hashlib
    if not done:
        return
    tf = ans.get('template_files') or {}
    ext = ans.get('template_files_extracted')
    ext = ext if isinstance(ext, dict) else {}
    import os
    base = pathlib.Path(path).resolve().parent
    for k, (p, data) in done.items():
        q = pathlib.Path(p).resolve()
        rec = {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        bd = big_dir()
        if bd is not None:  # 큰 파일 자리 안이면 그 자리 기준(다른 드라이브여도 다시 찾음 — R06 코덱스 5)
            try:
                rec.update(root='big', path=q.relative_to(pathlib.Path(bd).resolve()).as_posix())
            except ValueError:
                pass
        if 'path' not in rec:
            try:  # 답 파일 기준 상대 경로 — 답 JSON 은 커밋되므로 PC 의 사용자 폴더 · 드라이브 문자를 남기지 않는다(AGENTS.md 10 · 11.3, R05 클로드 5)
                rec['path'] = pathlib.Path(os.path.relpath(q, base)).as_posix()
            except ValueError:  # 다른 드라이브인데 큰 파일 자리도 아님 — 다시 찾을 경로가 없다(R24 코덱스 3 · R25 코덱스 2)
                prev = ext.get(k) if isinstance(ext.get(k), dict) else {}
                pp = (base / prev['path']) if prev.get('path') and prev.get('root') != 'big' and not prev.get('kept_inline') else None
                if pp is not None and pp.is_file() and pp.stat().st_size == len(data) and hashlib.sha256(pp.read_bytes()).hexdigest() == rec['sha256']:  # 크기 · 내용 모두(R26 클로드 1)  # 앞서 꺼낸 자리가 아직 맞으면 그 기록을 그대로
                    rec = dict(prev, size=len(data), sha256=rec['sha256'])
                else:  # 답 안에 데이터를 다시 넣어 둔다 — 다음 실행이 이 데이터로 다시 꺼냄
                    rec['path'] = q.name
                    rec['kept_inline'] = True
                    import base64 as _b64  # 있던 데이터가 손상됐을 수 있으니 확보한 정상 데이터로 늘 다시 넣음(R26 코덱스 2)
                    tf[k] = {'name': (tf.get(k) or {}).get('name') or q.name, 'data': _b64.b64encode(data).decode()}
        if not rec.get('kept_inline'):
            tf.pop(k, None)
        ext[k] = rec
    ans['template_files'] = tf
    ans['template_files_extracted'] = ext
    pathlib.Path(path).write_bytes((json.dumps(ans, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))


def clean_url(u):
    """누르는 링크로 쓸 수 있는 것만 url 로 — http(s) · 이 PC 경로. javascript: 같은 것은 버린다(R03 클로드 10)."""
    u = str(u or '').strip()
    if re.match(r'^https?://', u, re.I):
        return u, ''
    if re.match(r'^[A-Za-z]:[\\/]', u) or u.startswith(('/', '\\\\', '~')):
        return '', u
    return '', ''


def cmd_list():
    d = load_store()
    for it in d.get('items', []):
        print(f"{it['id']:12} {it.get('kind', ''):8} {it.get('name', '')}  {it.get('url', '') or it.get('path', '')}  "
              + ' '.join(('[큰] ' if f.get('big') else '') + f['path'] for f in it.get('files', [])))
    print(f"{len(d.get('items', []))}개 · 쪽 구성 {', '.join(f'{k} {len(v)}' for k, v in (d.get('page_roles') or {}).items())}")
    return 0


def check_ids(tp):
    ids = [it.get('id') for it in tp.get('added') or []]
    bad = [i for i in ids if not isinstance(i, str) or not ID_RE.match(i)]
    if bad:
        raise Bad(f'새 항목 id 가 잘못됨 {bad} — 영문 · 숫자 · _ · - 만')
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise Bad(f'한 제출 안에 같은 id 가 여럿 {dup}')


def cmd_ingest(answers, files_dir=None):
    ans = read_answers(answers)
    base = pathlib.Path(answers).resolve().parent
    tp = ans.get('templates') or {}
    check_ids(tp)
    d = load_store()
    items = d.setdefault('items', [])
    by = {it['id']: it for it in items}
    added, filled, missing, done = 0, 0, [], {}
    try:
        for it in tp.get('added') or []:
            rec = by.get(it['id'])
            if rec is None:
                url, path = clean_url(it.get('url'))
                rec = {'id': it['id'], 'kind': it.get('kind') if it.get('kind') in KINDS else 'file', 'name': str(it.get('name') or url or path or '').strip(),
                       'url': url, 'note': str(it.get('note') or '').strip(), 'tags': [], 'added': today().isoformat(),
                       'source': f'인터뷰 「새로운 항목 추가」 ({pathlib.Path(answers).name})', 'files': []}
                if path:
                    rec['path'] = path
                items.append(rec)
                by[rec['id']] = rec
                added += 1
            fresh = rec.get('added') == today().isoformat() and not rec.get('files')
            for f in it.get('files') or []:  # 같은 id 를 다시 넣으면 빠졌거나 사라진 파일만 다시 채운다(R03 · R04 코덱스 10)
                old = next((x for x in rec.get('files', []) if x.get('key') == f.get('key')), None)
                if old is not None:
                    p = file_path(old)
                    if p is not None and p.is_file():
                        continue
                data = decode(ans, f, files_dir, base)
                if data is None:
                    missing.append(f.get('name'))
                    continue  # 대신할 파일을 못 찾으면 옛 기록은 그대로 둔다 — 다른 PC 에서 큰 파일 자리가 안 보일 뿐일 수 있다(R05 코덱스 1)
                put = put_file(f.get('name'), data, it['id'])
                if old is not None:
                    rec['files'].remove(old)  # 새 파일을 둔 뒤에만 바꾼다
                rec.setdefault('files', []).append(dict(put, key=f.get('key'), name=safe_name(f.get('name')), size=len(data)))
                done[f.get('key')] = (file_path(put), data)
                filled += 1
            if fresh and not rec.get('files') and not (rec.get('name') or rec.get('url') or rec.get('path')):  # 이름 · 주소 없이 파일만 있던 새 항목인데 파일이 다 빠짐 → 넣지 않는다(R05 클로드 7)
                items.remove(rec)
                by.pop(rec['id'], None)
                added -= 1
    finally:  # 가다가 멈춰도(큰 파일 자리 없음 등) 이미 둔 파일은 저장소에 기록한다(R04 클로드 11)
        save_store(d)
        strip_answers(answers, ans, done)
    print(f'저장소에 새 항목 {added}개 · 파일 {filled}개 (모두 {len(items)}개)'
          + (f' · 빠진 파일 {missing} — 사용자에게 받아 materials/인터뷰/템플릿/ 에 둔 뒤 --files-dir 로 다시 실행' if missing else ''))
    return 3 if missing else 0


def route(it):
    """분석 길 — 대상의 전문 도구부터(최상위 0절 8), 그리고 리버스 엔지니어링 두 도구(REA · craft-anything)를 언제나 겹쳐 서로 대조한다
    ."""
    names = ' '.join(str(x) for x in [it.get('url', ''), it.get('path', '')] + [f.get('name', '') for f in it.get('files', [])]).lower()
    out = []
    doc = any(e in names for e in DOC_EXT)
    web = bool(re.search(r'https?://', names)) or any(e in names for e in WEB_EXT) or it.get('kind') in ('site', 'service')
    if doc:
        out.append(('문서', 'kordoc(parse_document · render_document) · 이음오피스(ieumoffice read · convert) — 쪽마다 그림으로 렌더해 직접 보고, 글 · 표 · 기호 층 · 색 · 글꼴을 뽑는다'))
    if web:
        out.append(('웹', 'ai-website-cloner-template — 색 · 글꼴 · 간격 · 배치 · 구성 요소 · 움직임 기준표'))
    out.append(('REA', 'REA — ' + ('웹 페이지 · 번들 · 이벤트 · 네트워크(inspect_web_page · analyze_web_bundle · capture_web_screenshot)' if web else
                                    '파일 · 실행 파일 구조(inspect_artifact · binary_overview · 화면 관찰)' if not doc else '파일 구조 · 묶음 안(inspect_artifact · extract_artifact)')))
    out.append(('craft-anything', 'craft-anything — ' + ('세 너비 화면 · 배치 측정 · 다시 만들어 견주기' if web else '파일 · 앱 겉모습과 동작') + '(겉모습 기준 Clean room 이 기본, 안을 읽는 Deep 은 사용자 확인 뒤)'))
    if web and not doc:
        out.append(('사이트만 고른 경우', '주소가 갤러리 첫 화면(사이트 루트)이면 ego-browser 로 그 안을 둘러보고 후보를 그림과 함께 골라 드린 뒤 사용자가 하나를 고른다'))
    return out


def copy_in(data_or_path, name, n, work, big_work):
    """사본 하나: 100 MB 미만은 작업 폴더 원본/(레포), 이상은 큰 파일 자리(레포 밖) — 작업자료/ 가 git 무시인지 강의마다 다르다(R03)."""
    size = data_or_path.stat().st_size if isinstance(data_or_path, pathlib.Path) else len(data_or_path)
    dst_dir = work / '원본' if size < LIMIT else big_work()
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = unique(dst_dir, f'{n:02d}_{safe_name(name)}')
    if isinstance(data_or_path, pathlib.Path):
        shutil.copy2(data_or_path, dst)
    else:
        dst.write_bytes(data_or_path)
    return dst


def cmd_prepare(lecture, answers, files_dir=None):
    lec = pathlib.Path(lecture)
    ans = read_answers(answers)
    tp = ans.get('templates') or {}
    check_ids(tp)
    use = tp.get('use') or []
    if not use:
        print('사용할 템플릿이 없습니다 — 할 일 없음')
        return 0
    files_dir = files_dir or (lec / 'materials' / '인터뷰' / '템플릿')
    d = load_store()
    by = {it['id']: it for it in d.get('items', [])}
    new_by = {it['id']: it for it in tp.get('added') or []}
    stamp = f'{today():%y%m%d}_템플릿분석'
    work = lec / 'materials' / stamp
    (work / '원본').mkdir(parents=True, exist_ok=True)
    (work / '분석노트').mkdir(exist_ok=True)
    bw = []
    big_work = lambda: bw[0] if bw else bw.append(need_big() / safe_name(lec.name) / stamp) or bw[0]  # noqa: E731
    rows, notes, missing, done = [], [], [], {}
    tool_hint = {}
    for n, u in enumerate(use, 1):
        src = by.get(u.get('ref')) if u.get('ref') else None
        new = new_by.get(u.get('ref')) if u.get('ref') else None
        name = (src or new or {}).get('name') or u.get('url') or ((u.get('files') or [{}])[0].get('name')) or f'템플릿{n}'
        copies, lost = [], []
        src_keys = set()  # 저장소에서 실제로 복사한 파일의 key — 사라진 파일은 이번에 올린 같은 key 로 채운다(R06 코덱스 6)
        for f in (src or {}).get('files', []):  # 저장소 파일 사본
            p = file_path(f)
            if p is not None and p.exists():
                copies.append(copy_in(p, p.name, n, work, big_work))
                src_keys.add(f.get('key'))
            else:
                lost.append(f)
        new_files = [x for x in (new or {}).get('files') or [] if x.get('key') not in src_keys]
        new_keys = {x.get('key') for x in list(u.get('files') or []) + new_files}
        missing += [f.get('name') or f.get('path') for f in lost if f.get('key') is None or f.get('key') not in new_keys]
        for f in list(u.get('files') or []) + new_files:  # 이번에 올린 파일
            data = decode(ans, f, files_dir, pathlib.Path(answers).resolve().parent)
            if data is None:
                missing.append(f.get('name'))
                continue
            cp = copy_in(data, f.get('name'), n, work, big_work)
            copies.append(cp)
            done[f.get('key')] = (cp, data)  # 꺼낸 자리를 답에 남긴다 — 뒤의 ingest · 다시 돌리기가 여기서 찾는다
        url, path = clean_url(u.get('url') or (src or new or {}).get('url'))
        it = dict(src or new or {}, url=url, path=path or (src or {}).get('path', ''), files=[{'name': c.name} for c in copies])
        path = it['path']  # 저장소에 등록한 로컬 템플릿의 원본 경로도 표 · 노트에(R20 코덱스 5)
        rt = route(it)
        for a_, b_ in rt:  # 아래 「분석 도구」 안내도 이 템플릿의 실제 원본 · 사본으로 정한 길과 같게(R21 코덱스 5)
            tool_hint[a_] = b_
        note_p = work / '분석노트' / f'{n:02d}_{safe_name(name)}_분석.md'
        if not note_p.exists():
            note_p.write_bytes('\n'.join([
                f'# {n:02d} {name} — 분석 노트', '',
                f'- 받은 것: {url or path or ""} {" · ".join(str(c) for c in copies)}'.rstrip(),
                f'- 가져올 것: {", ".join(u.get("follow") or ["all"])}' + (f' — {u["note"]}' if u.get('note') else ''),
                f'- 분석 길: {" → ".join(a for a, _ in rt)}', '',
                '## 무엇인가', '', '## 처음부터 끝까지 정리 (쪽 · 장 · 화면 순서대로 마지막까지)', '',
                '## 쪽 구성별 장점 (page_roles 마다 — 이 템플릿이 잘한 것)', '',
                *[f'- {r}: ' for r in (d.get('page_roles') or {}).get(tp.get('roles_key') or 'slides', [])], '',
                '## 그대로 쓸 것', '', '## 바꿀 곳', '', '## 근거 (쪽 번호 · 캡처 경로)', '', '## 확인 필요', ''
            ]).encode('utf-8'))  # write_text(newline=) 은 3.10 부터 — 3.8 · 3.9 에서도(R31 코덱스 1)
        notes.append(note_p)
        rows.append(f'| {n:02d} | {tcell(name)} | {tcell(url or path or "—")} | {tcell(" · ".join(c.name + (" (큰 파일 — 레포 밖)" if bw and bw[0] in c.parents else "") for c in copies) or "—")} | {tcell(", ".join(u.get("follow") or ["all"]))} | {" → ".join(a for a, _ in rt)} | `분석노트/{note_p.name}` |')
    key = tp.get('roles_key') or 'slides'
    roles = list((d.get('page_roles') or {}).get(key, [])) + list(tp.get('extra_roles') or [])
    inf = (d.get('page_roles_inferred') or {}).get(key, [])
    count = int(tp.get('count') or d.get('recommend_count') or 10)
    tools = dict(tool_hint)
    plan = [f'# 기존 템플릿 활용 — 분석 · 추천 양식 계획 ({today():%Y-%m-%d})', '',
            '> 만든 도구: `templates.py prepare` (스킬 3.1-0b). 이 계획대로 하나씩 분석한 뒤 추천 양식을 만든다. 받은 자료는 리더가 직접 끝까지 읽는다.', '',
            '## 받은 템플릿', '', '| # | 이름 | 주소 · 경로 | 사본 | 가져올 것 | 분석 길 | 분석 노트 |', '|---|---|---|---|---|---|---|', *rows, '',
            *([f'- 100 MB 이상 사본 자리(레포 밖): `{bw[0]}`', ''] if bw else []),
            *([f'- ⚠ 빠진 파일: {", ".join(str(x) for x in missing)} — 사용자에게 받아 `materials/인터뷰/템플릿/` 에 둔 뒤 다시 실행', ''] if missing else []),
            '## 분석 도구 (대상의 전문 도구부터)', '', *[f'- **{a}**: {b}' for a, b in tools.items()], '',
            '## 만들 것', '',
            f'- 추천 양식 **{count}개** — 받은 템플릿들의 장점만 살려 HTML 로 새로 만들고, 양식마다 조합을 다르게 한다(색 · 표지 · 머리 · 표 · 기호 · 끝 쪽 …).',
            '- 양식마다 아래 쪽을 모두 담는다(쪽 수는 이 목록 이상):', '', *[f'  {i}. {r}' for i, r in enumerate(roles, 1)],
            *([''] + [f'  - (추론 — 사용자 확인 전) {r}' for r in inf] if inf else []), '',
            '- 쪽마다 바꿀 수 있어야 할 것: ' + ' · '.join(d.get('customize') or []),
            '- 만드는 법: 엔진 `template_kit/` — 양식 하나 = 사양 JSON 하나 = **따로 된 파일 하나**. 모든 양식이 같은 바꾸기 창을 갖고 있어, 바꾸다 보면 다른 양식과 같아질 수 있다. '
            '쪽 구성 목록에 있는데 틀에 없는 쪽(더한 쪽)은 사양의 `extra_pages` 로 넣는다.',
            f'- **{count}개는 서로 겹칠 수 없는 갈래로** (같은 것을 골라도 양식마다 다른 결과가 나오게 — 하나를 넣으면 다른 하나를 포기해야 하는 조합을 서로 다른 양식에 나눔): 한 양식에 함께 담을 수 없는 장점(틀의 인터록 규칙 · 받은 템플릿끼리 부딪히는 꼴)을 서로 다른 양식에 나눠 담는다. '
            '`build_template.py --suggest <개수>` 로 규칙에 맞고 서로 먼 조합을 출발점으로 받아 장점 대조표로 다듬고, `build_template.py --set <사양들> --out-dir 추천양식/` 로 묶음을 검사(양식마다 갈래 4개 이상 차이 · 쓰인 갈래와 안 쓰인 갈래) · 파일마다 만든다(`00_추천양식_모음.html` 비교표).',
            f'- 결과 자리: 이 폴더의 `추천양식/` (검토용 — 고른 뒤 확정본만 프로젝트의 파일 이름 규칙대로). 고른 양식은 `templates.py register` 로 저장소의 「내 양식」에.', '',
            '## 순서', '',
            '0. [ ] `templates.py tools` — 분석 도구 3개가 이 PC 에 있는지(없으면 설치 · MCP 등록 안내대로, 사용자 확인 뒤)',
            '1. [ ] 원본마다 분석 노트를 처음부터 끝까지 채운다(쪽 그림을 직접 보며) — 위 분석 길의 도구를 모두 겹쳐(전문 도구 + REA + craft-anything) 서로 대조',
            '   - 주소가 사이트 첫 화면(갤러리)뿐이면 ego-browser 로 둘러보고 후보 몇 개를 그림과 함께 보여 사용자가 하나를 고르게 한 뒤 그것을 분석',
            '2. [ ] 장점 대조표: page_roles 의 쪽마다 어느 템플릿이 무엇을 잘했나(근거 쪽 번호)',
            f'3. [ ] 조합 {count}개 설계 — 서로 겹치지 않게(표지 꼴 · 색 · 머리 · 표 · 기호 · 끝 쪽의 짝), 브리프로 사용자 확인(스킬 3.2-1)',
            '4. [ ] 사양 JSON → build_template.py → 화면 검수(ego-browser — 쪽마다 넘침 · 오류)',
            '5. [ ] 사용자가 고르고 바꿔 본 결과(바꾸기 창의 「설정 내보내기」 JSON)를 받아 확정 → register', '']
    (work / '00_템플릿분석_계획.md').write_bytes('\n'.join(plan).encode('utf-8'))  # 3.8 · 3.9 에서도(R31 코덱스 1)
    strip_answers(answers, ans, done)
    print(f'만듦: {work}  (원본 사본 · 분석 노트 {len(notes)}개 · 계획)' + (f' · 빠진 파일 {len(missing)}개' if missing else ''))
    return 3 if missing else 0


def cmd_register(path, name, note, tags):
    p = pathlib.Path(path)
    data = p.read_bytes()
    d = load_store()
    iid = 'mine' + datetime.datetime.now().strftime('%y%m%d%H%M%S')
    f = put_file(p.name, data, iid)
    d.setdefault('items', []).append({'id': iid, 'kind': 'mine', 'name': name, 'url': '', 'note': note or '', 'tags': tags or ['내 양식'],
                                      'added': today().isoformat(), 'source': f'templates.py register ({p.name})',
                                      'files': [dict(f, name=safe_name(p.name), size=len(data))]})
    save_store(d)
    print(f'「내 양식」으로 넣음: {iid} {name} → {f["path"]}')
    return 0


# ---------- 분석 도구 점검 · 설치 안내  ----------
TOOL_GUIDE = {
    'ai-website-cloner-template': [
        '설치: git clone https://github.com/JCodesMore/ai-website-cloner-template <분석 도구 폴더> → npm install → npm run check',
        '자리 기록: 설치한 폴더를 사용자에게 묻고, 프로젝트 맨 위 `scripts/local-tool-locations.json` 의 `ai-website-cloner-template.installs` 에 {"computer": 이 PC 이름, "path": 폴더} 로 적는다 — `templates.py tools` 가 이 파일을 읽는다'],
    'REA': [
        '설치: https://github.com/morluto/rea 의 안내대로 받는다(MCP 서버)',
        'MCP 등록: claude mcp add … (REA 안내의 명령) — Claude Code 설정을 바꾸므로 사용자에게 확인받고 한다',
        '확인: 세션을 다시 연 뒤 도구 목록에 mcp__rea__* 가 보이는지'],
    'craft-anything': [
        '받기(빌드 도구 없이): gh release download <최신 판> -R storytold/craft-anything -p "craft-anything-*-windows-x64-portable.zip" -p SHA256SUMS.txt',
        '대조: sha256sum 결과가 SHA256SUMS.txt 의 그 줄과 같아야 한다(다르면 쓰지 않는다)',
        '풀기: 분석 도구 폴더(ai-website-cloner-template 와 같은 곳 — 없으면 사용자에게 묻는다)에 풀고, 프로젝트 맨 위 `scripts/local-tool-locations.json` 의 `craft-anything.installs` 에 {"computer": 이 PC 이름, "path": 폴더} 로 기록 — `templates.py tools` 가 이 파일을 읽는다',
        '확인: craft-anything-cli doctor (healthy: true)',
        'MCP 등록(선택): craft-anything-cli setup --client claude_code — Claude Code 설정을 바꾸므로 사용자에게 확인받고 한다. 등록하지 않아도 명령줄로 쓸 수 있다',
        '소스 빌드(cargo)는 Windows 에서 MSVC C++ 빌드 도구가 있어야 한다 — 없으면 위의 portable 판'],
}


def tcell(v):
    """표 칸에 넣는 글 — 세로줄은 ¦, 줄바꿈은 빈칸으로(표가 깨지지 않게, R18 코덱스 5)."""
    return ' '.join(str(v).replace('|', '¦').split())


def tool_status():
    """세 분석 도구가 이 PC 에서 쓸 수 있는지 → [(이름, 쓸 수 있음, 설명)]."""
    out = []
    try:
        loc = json.loads((ST.project_root() / 'scripts' / 'local-tool-locations.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        loc = {}
    me = socket.gethostname().upper()

    def rec(key, need):
        for it in (loc.get(key) or {}).get('installs', []):
            if str(it.get('computer', '')).upper() == me and it.get('path'):
                p = pathlib.Path(it['path'])
                if p.exists() and all((p / n).exists() for n in need):
                    return True, str(p)
                return False, f'기록된 자리에 없음: {p}'
        return False, '이 PC 의 설치 기록 없음'
    ok, why = rec('ai-website-cloner-template', ['package.json'])
    out.append(('ai-website-cloner-template', ok, why))
    mcp = set()
    for p in (pathlib.Path.home() / '.claude.json', ST.project_root() / '.mcp.json'):
        try:
            mcp |= set((json.loads(p.read_text(encoding='utf-8')).get('mcpServers') or {}).keys())
        except (OSError, ValueError):
            pass
    out.append(('REA', 'rea' in mcp, 'MCP 서버 rea 등록됨' if 'rea' in mcp else 'MCP 서버 rea 가 Claude Code 설정에 없음'))
    ok, why = rec('craft-anything', ['craft-anything-cli.exe'] if os.name == 'nt' else ['craft-anything-cli'])
    if ok:
        why += ' · MCP ' + ('등록됨' if 'craft-anything' in mcp else '미등록(명령줄로 씀 — 등록은 사용자 확인 뒤)')
    out.append(('craft-anything', ok, why))
    return out


def cmd_tools(as_json=False):
    st = tool_status()
    if as_json:
        print(json.dumps([{'tool': n, 'ok': o, 'why': w, 'guide': [] if o else TOOL_GUIDE.get(n, [])} for n, o, w in st], ensure_ascii=False, indent=1))
    else:
        for n, o, w in st:
            print(f"{'있음' if o else '없음'}  {n} — {w}")
            if not o:
                for g in TOOL_GUIDE.get(n, []):
                    print(f'      · {g}')
        if not all(o for _, o, _ in st):
            print('없는 도구는 설치 · 등록 전에 사용자에게 확인받는다(설치 자리 · 설정 변경). 기능을 만드는 세션에서는 그 작업에 필요할 때만 설치한다.')
    return 0 if all(o for _, o, _ in st) else 4


def selftest():
    fails = []
    real = (ST.STORE, ST.KNOW, getattr(ST, 'STORE_WRITABLE', True))

    def ok(c, m):
        if not c:
            fails.append(m)
    with tempfile.TemporaryDirectory() as td:
        # store.py 는 데이터 폴더를 가져올 때 한 번 정한다(STORE) — 환경 변수로는 늦으므로 직접 임시 폴더로 돌린다(진짜 저장소를 건드리지 않게, E228)
        ST.STORE = pathlib.Path(td) / 'store'
        ST.KNOW = ST.STORE / 'knowledge'
        ST.STORE_WRITABLE = True
        (ST.KNOW).mkdir(parents=True)
        if know().resolve() == pathlib.Path(real[1]).resolve():
            print('FAIL 자체 시험이 진짜 저장소를 가리킴 — 멈춤')
            return 1
        shutil.copy(HERE.parent / 'starter' / 'knowledge' / 'template_store.json', ST.KNOW / 'template_store.json')
        os.environ['TASTE_LOOP_TEMPLATE_BIG_DIR'] = str(pathlib.Path(td) / 'big')
        b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
        a1, a2, empty = b'PK' + b'x' * 100, b'PK' + b'y' * 50, b''
        ans = {'templates': {'added': [{'id': 't1', 'kind': 'file', 'name': '양식 | 초안.pptx', 'url': 'javascript:alert(1)', 'note': '',
                                        'files': [{'key': 'f1', 'name': 'logo.png', 'size': len(a1)}, {'key': 'f2', 'name': 'logo.png', 'size': len(a2)},
                                                  {'key': 'f3', 'name': '빈.txt', 'size': 0}, {'key': 'f4', 'name': '나중.pptx', 'size': 9}]}],
                             'use': [{'id': 'u1', 'from': 'added', 'ref': 't1', 'url': '', 'follow': ['design'], 'files': []},
                                     {'id': 'u2', 'from': 'here', 'ref': '', 'url': 'https://example.com/a|b', 'follow': ['all'], 'files': [{'key': 'f5', 'name': '../CON.pptx', 'size': 3}]}],
                             'count': 3, 'roles_key': 'slides', 'extra_roles': ['연차표']},
               'template_files': {'f1': {'name': 'logo.png', 'data': b64(a1)}, 'f2': {'name': 'logo.png', 'data': b64(a2)},
                                  'f3': {'name': '빈.txt', 'data': ''}, 'f5': {'name': '../CON.pptx', 'data': b64(b'abc')}}}
        ap = pathlib.Path(td) / 'ans.json'
        ap.write_text(json.dumps(ans, ensure_ascii=False), encoding='utf-8')
        rc = cmd_ingest(ap)
        it = next((x for x in load_store()['items'] if x['id'] == 't1'), {})
        fs = it.get('files', [])
        ok(rc == 3 and len(fs) == 3, f'ingest: 파일 3개(같은 이름 둘 · 빈 파일) + 빠진 1개 → 종료 3 ({rc}, {len(fs)})')
        ok(len({f['path'] for f in fs}) == 3 and all(file_path(f).exists() for f in fs), 'ingest: 같은 이름 파일이 서로 덮어쓰지 않음')
        ok(next((file_path(f).read_bytes() for f in fs if f.get('key') == 'f3'), None) == b'', 'ingest: 0 바이트 파일도 파일')
        ok(not it.get('url'), 'ingest: javascript: 주소는 링크로 넣지 않음')
        left = read_answers(ap)
        ok(set(left.get('template_files', {})) == {'f5'} and 'f1' in left.get('template_files_extracted', []), 'ingest: 꺼낸 파일의 base64 는 답 파일에서 지움')
        fd = pathlib.Path(td) / 'later'
        fd.mkdir()
        (fd / '나중.pptx').write_bytes(b'123456789')
        rc2 = cmd_ingest(ap, fd)
        it = next((x for x in load_store()['items'] if x['id'] == 't1'), {})
        ok(rc2 == 0 and len(it.get('files', [])) == 4 and sum(1 for x in load_store()['items'] if x['id'] == 't1') == 1, 'ingest: 다시 넣으면 빠진 파일만 채움(--files-dir)')
        global LIMIT
        old, LIMIT = LIMIT, 50
        f = put_file('큰.bin', b'z' * 60, 'tbig')
        LIMIT = old
        ok(f['big'] and (pathlib.Path(td) / 'big' / f['path']).exists() and not pathlib.Path(f['path']).is_absolute(), 'put_file: 한도 이상은 큰 파일 자리(그 자리 기준 경로)')
        for bad_id in ('../../escaped', 'C:x', 'a/b'):
            try:
                put_file('x.txt', b'1', bad_id)
                fails.append(f'put_file: 잘못된 id {bad_id!r} 를 받음')
            except Bad:
                pass
        dup = dict(ans, templates=dict(ans['templates'], added=[ans['templates']['added'][0], dict(ans['templates']['added'][0])]))
        dp = pathlib.Path(td) / 'dup.json'
        dp.write_text(json.dumps(dup, ensure_ascii=False), encoding='utf-8')
        try:
            cmd_ingest(dp)
            fails.append('ingest: 한 제출 안의 같은 id 를 받음')
        except Bad:
            pass
        ok(safe_name('CON.pptx').startswith('_') and safe_name('nul.txt').startswith('_') and safe_name('a' * 300 + '.pptx').endswith('.pptx'), 'safe_name: 예약 이름 · 긴 이름의 확장자')
        lec = pathlib.Path(td) / '261121_시험_강의'
        LIMIT = 5  # 저장소의 logo.png(102 B)는 「큰 파일」 → 레포 밖 자리로
        rc3 = cmd_prepare(lec, ap)
        LIMIT = old
        work = next((lec / 'materials').glob('*_템플릿분석'), None)
        plan = (work / '00_템플릿분석_계획.md').read_text(encoding='utf-8') if work else ''
        ok(rc3 == 0 and work is not None, 'prepare: 됨')
        ok(not any(p.stat().st_size >= 5 for p in (work / '원본').iterdir()) if work else False, 'prepare: 한도 이상 사본은 레포 안(원본/)에 두지 않음')
        ok(any((pathlib.Path(td) / 'big').rglob('01_logo*.png')), 'prepare: 큰 사본은 큰 파일 자리에')
        ok('추천 양식 **3개**' in plan and '연차표' in plan and '총괄 표지' in plan and '문서' in plan and '웹' in plan, 'prepare: 계획(추천 수 · 쪽 구성 · 분석 길)')
        ok(work is not None and len(list((work / '분석노트').glob('*.md'))) == 2, 'prepare: 템플릿마다 분석 노트')
        # 저장소에 등록한 로컬 템플릿(주소 없이 원본 경로만)도 표 · 노트에 그 경로(R20 코덱스 5)
        dS = load_store(); dS.setdefault('items', []).append({'id': 'tp_local', 'kind': 'file', 'name': '로컬 양식', 'url': '', 'path': 'C:/refs/report.pdf', 'files': []}); save_store(dS)
        lecP = pathlib.Path(td) / 'lecP'; (lecP / 'materials').mkdir(parents=True)
        apP = pathlib.Path(td) / 'ansP.json'
        apP.write_text(json.dumps({'templates': {'added': [], 'use': [{'id': 'uP', 'from': 'store', 'ref': 'tp_local', 'url': '', 'follow': ['all'], 'files': []}], 'count': 2, 'roles_key': 'slides'}}, ensure_ascii=False), encoding='utf-8')
        cmd_prepare(lecP, apP)
        wP = next((x for x in (lecP / 'materials').iterdir() if x.name.endswith('_템플릿분석')), None)
        planP = (wP / '00_템플릿분석_계획.md').read_text(encoding='utf-8') if wP else ''
        noteP = ''.join(x.read_text(encoding='utf-8') for x in (wP / '분석노트').glob('*.md')) if wP else ''
        ok('C:/refs/report.pdf' in planP and 'C:/refs/report.pdf' in noteP, 'prepare: 저장소 로컬 템플릿의 원본 경로가 표 · 노트에')
        ok('- **문서**' in planP, 'prepare: 분석 도구 안내도 표와 같은 길(저장소 로컬 문서 → 문서 도구)(R21 코덱스 5)')
        if os.name == 'nt':  # 다른 드라이브로 꺼낸 파일은 다시 찾을 경로가 없으니 답 안의 데이터를 남김(R24 코덱스 3)
            apX = pathlib.Path(td) / 'ansX.json'
            ansX = {'template_files': {'fx': {'name': 'a.png', 'data': 'QUJD'}}}
            farX = ('Z:' if not str(td).upper().startswith('Z:') else 'Y:') + '/far/a.png'
            strip_answers(apX, ansX, {'fx': (farX, b'ABC')})
            jX = json.loads(apX.read_text(encoding='utf-8'))
            ok('fx' in (jX.get('template_files') or {}) and jX['template_files_extracted']['fx'].get('kept_inline'), 'strip_answers: 다른 드라이브 사본이면 답 안의 파일 데이터를 지우지 않음')
            # 같은 드라이브에 먼저 꺼내 데이터를 지운 뒤 다른 드라이브로 다시 꺼내면: 앞 자리가 맞으면 그 기록, 아니면 데이터를 다시 넣음(R25 코덱스 2)
            near = pathlib.Path(td) / 'near' / 'b.png'; near.parent.mkdir(parents=True, exist_ok=True); near.write_bytes(b'ABC')
            apY = pathlib.Path(td) / 'ansY.json'; ansY = {'template_files': {'fy': {'name': 'b.png', 'data': 'QUJD'}}}
            strip_answers(apY, ansY, {'fy': (str(near), b'ABC')})
            ansY = json.loads(apY.read_text(encoding='utf-8'))
            strip_answers(apY, ansY, {'fy': (farX.replace('a.png', 'b.png'), b'ABC')})
            jY = json.loads(apY.read_text(encoding='utf-8'))
            ok(jY['template_files_extracted']['fy'].get('path') == 'near/b.png' and not jY['template_files_extracted']['fy'].get('kept_inline'), 'strip_answers: 앞서 꺼낸 자리가 맞으면 그 기록을 지킴')
            near.unlink()
            strip_answers(apY, jY, {'fy': (farX.replace('a.png', 'b.png'), b'ABC')})
            jZ = json.loads(apY.read_text(encoding='utf-8'))
            ok('fy' in (jZ.get('template_files') or {}) and jZ['template_files_extracted']['fy'].get('kept_inline'), 'strip_answers: 앞 자리도 없으면 답 안에 데이터를 다시 넣음')
            apW = pathlib.Path(td) / 'ansW.json'; ansW = {'template_files': {'fw': {'name': 'c.png', 'data': 'WldaWg=='}}}
            strip_answers(apW, ansW, {'fw': (farX.replace('a.png', 'c.png'), b'ABC')})
            jW = json.loads(apW.read_text(encoding='utf-8'))
            ok(jW['template_files']['fw']['data'] == base64.b64encode(b'ABC').decode(), 'strip_answers: 손상된 답 안 데이터는 확보한 정상 데이터로 바꿔 넣음(R26 코덱스 2)')
        trows = [ln for ln in plan.split('\n') if re.match(r'^\| \d\d \|', ln)]
        ok(trows and all(ln.count('|') == 8 for ln in trows) and tcell('Report | Summary\n둘째') == 'Report ¦ Summary 둘째', 'prepare: 받은 템플릿 표 칸 처리(R18 코덱스 5)')
        ok(not (lec / 'materials' / 'CON.pptx').exists() and not any('..' in p.name for p in (work / '원본').iterdir()) if work else False, 'prepare: 파일 이름의 경로 · 예약 이름을 걸러 냄')
        # R04: prepare 를 먼저 돌려도 · 다시 돌려도 파일을 잃지 않음, 손상 base64 · 크기 다른 파일 · 사라진 파일
        b2 = b'PK' + b'q' * 30
        ans2 = {'templates': {'added': [{'id': 't7', 'kind': 'file', 'name': '양식7.pptx', 'files': [{'key': 'g1', 'name': '양식7.pptx', 'size': len(b2)}]}],
                              'use': [{'id': 'u7', 'from': 'added', 'ref': 't7', 'url': '', 'follow': ['all'], 'files': []}], 'count': 2, 'roles_key': 'slides'},
                'template_files': {'g1': {'name': '양식7.pptx', 'data': b64(b2)}}}
        ap2 = pathlib.Path(td) / 'ans2.json'
        ap2.write_text(json.dumps(ans2, ensure_ascii=False), encoding='utf-8')
        lec2 = pathlib.Path(td) / '261121_시험_강의2'
        ok(cmd_prepare(lec2, ap2) == 0 and 'g1' not in read_answers(ap2).get('template_files', {}), 'prepare 먼저: 파일을 꺼내고 답에서 base64 를 지움')
        ok(cmd_prepare(lec2, ap2) == 0, 'prepare 다시: 꺼내 둔 자리에서 다시 찾음')
        ok(cmd_ingest(ap2) == 0 and any(f.get('key') == 'g1' for x in load_store()['items'] if x['id'] == 't7' for f in x['files']), 'prepare 뒤 ingest: 저장소에도 파일이 들어감')
        t7 = next(x for x in load_store()['items'] if x['id'] == 't7')
        file_path(t7['files'][0]).unlink()
        a3 = read_answers(ap2)
        a3['template_files'] = {'g1': {'name': '양식7.pptx', 'data': b64(b2)}}
        ap3 = pathlib.Path(td) / 'ans3.json'
        ap3.write_text(json.dumps(a3, ensure_ascii=False), encoding='utf-8')
        ok(cmd_ingest(ap3) == 0 and file_path(next(x for x in load_store()['items'] if x['id'] == 't7')['files'][0]).is_file(), '저장소 파일이 사라졌으면 다시 넣으면 채움')
        bad = {'key': 'z', 'name': 'x.bin', 'size': 3}
        ok(decode({'template_files': {'z': {'data': '!!!!'}}}, bad) is None, '손상된 base64 는 빈 파일이 아니라 빠진 파일')
        ok(decode({'template_files': {'z': {'data': '!!!!'}}}, {'key': 'z', 'name': 'x.bin'}) is None, '크기 기록이 없어도 손상된 base64 는 빠진 파일')
        ok(decode({'template_files': {'z': {'data': b64(b'abcd')}}}, bad) is None, '크기가 다르면 빠진 파일')
        fd2 = pathlib.Path(td) / 'fd2'
        fd2.mkdir()
        (fd2 / 'x.bin').write_bytes(b'12345')
        ok(decode({}, bad, fd2) is None, 'files-dir: 이름만 같고 크기가 다르면 받지 않음')
        # R05: 손상 base64 · 크기 다름이면 다음 자리(files-dir)에서 찾음, 꺼낸 자리 기록도 요청 크기를 봄, 상대 경로로 남김
        (fd2 / 'y.bin').write_bytes(b'xyz')
        good = {'key': 'y', 'name': 'y.bin', 'size': 3}
        ok(decode({'template_files': {'y': {'data': '!!!!'}}}, good, fd2) == b'xyz', '손상 base64 여도 files-dir 의 맞는 파일로 채움')
        ok(decode({'template_files': {'y': {'data': b64(b'abcd')}}}, good, fd2) == b'xyz', '크기 다른 base64 여도 files-dir 의 맞는 파일로 채움')
        import hashlib
        rec = {'y': {'path': 'fd2/y.bin', 'size': 3, 'sha256': hashlib.sha256(b'xyz').hexdigest()}}
        ok(decode({'template_files_extracted': rec}, good, None, td) == b'xyz', '꺼낸 자리 기록(답 파일 기준 상대 경로)에서 찾음')
        ok(decode({'template_files_extracted': rec}, dict(good, size=99), None, td) is None, '꺼낸 자리 기록도 요청 크기가 다르면 받지 않음')
        ext = read_answers(ap2).get('template_files_extracted', {})
        ok(ext and all(not pathlib.Path(v['path']).is_absolute() and ':' not in v['path'] for v in ext.values()), '꺼낸 자리는 상대 경로로 남김(PC 경로 없음)')
        # R05 코덱스 1: 다시 채울 파일을 못 찾으면 옛 기록을 지우지 않음
        t7 = next(x for x in load_store()['items'] if x['id'] == 't7')
        file_path(t7['files'][0]).unlink()
        a4 = {'templates': {'added': [{'id': 't7', 'kind': 'file', 'name': '양식7.pptx', 'files': [{'key': 'g1', 'name': '양식7.pptx', 'size': len(b2)}]}]}}
        ap4 = pathlib.Path(td) / 'ans4.json'
        ap4.write_text(json.dumps(a4, ensure_ascii=False), encoding='utf-8')
        ok(cmd_ingest(ap4) == 3 and len(next(x for x in load_store()['items'] if x['id'] == 't7')['files']) == 1, '대신할 파일이 없으면 옛 파일 기록을 그대로 둠')
        # R06 코덱스 6: 저장소 파일이 사라졌고 같은 key 의 새 파일을 다시 올리면 prepare 가 새 파일로 채움
        a6 = {'templates': {'added': [{'id': 't7', 'kind': 'file', 'name': '양식7.pptx', 'files': [{'key': 'g1', 'name': '양식7.pptx', 'size': len(b2)}]}],
                            'use': [{'id': 'u7', 'from': 'added', 'ref': 't7', 'url': '', 'follow': ['all'], 'files': []}], 'count': 2, 'roles_key': 'slides'},
              'template_files': {'g1': {'name': '양식7.pptx', 'data': b64(b2)}}}
        ap6 = pathlib.Path(td) / 'ans6.json'
        ap6.write_text(json.dumps(a6, ensure_ascii=False), encoding='utf-8')
        lec6 = pathlib.Path(td) / '261121_시험_강의6'
        ok(cmd_prepare(lec6, ap6) == 0 and any(lec6.rglob('*양식7*.pptx')), 'prepare: 사라진 저장소 파일은 같은 key 로 다시 올린 파일로 채움(R06 코덱스 6)')
        # R06 코덱스 7: base64 자리에 숫자 · 사전이 와도 멈추지 않고 다음 자리로
        ok(decode({'template_files': {'y': {'data': 123}}}, good, fd2) == b'xyz' and decode({'template_files': {'y': {'data': {'a': 1}}}}, good, fd2) == b'xyz', '숫자 · 사전 base64 도 files-dir 로 넘어감')
        nos = {'key': 'n', 'name': 'b.bin'}  # 크기 기록 없음 — 거짓 값을 빈 파일로 받으면 안 됨(R07 코덱스 2)
        ok(all(decode({'template_files': {'n': {'data': v}}}, nos) is None for v in ({}, [], 0, False, None)), '{} · [] · 0 · false · null base64 를 빈 파일로 받지 않음')
        ok(decode({'template_files': {'n': {'data': ''}}}, nos) == b'', '진짜 빈 글자열은 0 바이트 파일')
        # R06 코덱스 5: 큰 파일 자리(다른 드라이브일 수 있음)에 꺼낸 파일은 그 자리 기준으로 남겨 다시 찾음
        bigf = pathlib.Path(td) / 'big' / 'x7' / 'b.bin'
        bigf.parent.mkdir(parents=True, exist_ok=True)
        bigf.write_bytes(b'BIG')
        ap7 = pathlib.Path(td) / 'sub7' / 'ans7.json'
        ap7.parent.mkdir()
        a7 = {'template_files': {'b': {'data': b64(b'BIG')}}}
        strip_answers(ap7, a7, {'b': (bigf, b'BIG')})
        r7 = read_answers(ap7)['template_files_extracted']['b']
        ok(r7.get('root') == 'big' and r7['path'] == 'x7/b.bin' and decode(read_answers(ap7), {'key': 'b', 'name': 'b.bin', 'size': 3}, None, ap7.parent) == b'BIG', '큰 파일 자리에 꺼낸 파일은 그 자리 기준 경로로 남기고 다시 찾음')
        # R05 클로드 7: 이름 없이 파일만 있던 새 항목의 파일이 빠지면 항목을 넣지 않음
        a5 = {'templates': {'added': [{'id': 't8', 'kind': 'file', 'name': '', 'files': [{'key': 'h1', 'name': '깨짐.pptx', 'size': 4}]}]}, 'template_files': {'h1': {'data': '!!!!'}}}
        ap5 = pathlib.Path(td) / 'ans5.json'
        ap5.write_text(json.dumps(a5, ensure_ascii=False), encoding='utf-8')
        ok(cmd_ingest(ap5) == 3 and not any(x['id'] == 't8' for x in load_store()['items']), '이름 없는 새 항목의 파일이 다 빠지면 항목을 넣지 않음')
        ST.STORE = HERE.parent / 'starter'
        ST.STORE_WRITABLE = False
        try:
            save_store({'items': []})
            fails.append('starter 를 가리키면 쓰지 않아야 함')
        except Bad:
            pass
        os.environ.pop('TASTE_LOOP_TEMPLATE_BIG_DIR', None)
    ST.STORE, ST.KNOW, ST.STORE_WRITABLE = real
    for f in fails:
        print('FAIL ' + f)
    if not fails:
        print('자체 시험 통과')
    return 1 if fails else 0


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]

    def opt(k, default=None):
        return rest[rest.index(k) + 1] if k in rest and rest.index(k) + 1 < len(rest) else default
    try:
        if cmd == 'list':
            return cmd_list()
        if cmd == 'tools':
            return cmd_tools('--json' in rest)
        if cmd == 'ingest':
            return cmd_ingest(opt('--answers'), opt('--files-dir'))
        if cmd == 'prepare':
            return cmd_prepare(opt('--lecture'), opt('--answers'), opt('--files-dir'))
        if cmd == 'register':
            return cmd_register(rest[0], opt('--name', pathlib.Path(rest[0]).stem), opt('--note', ''), (opt('--tags') or '').split(',') if opt('--tags') else None)
        if cmd == 'selftest':
            return selftest()
    except Bad as e:
        print(f'오류: {e}', file=sys.stderr)
        return 2
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
