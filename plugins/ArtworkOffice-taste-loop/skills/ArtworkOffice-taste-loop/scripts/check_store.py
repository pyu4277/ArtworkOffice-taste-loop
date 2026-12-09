#!/usr/bin/env python3
"""취향 저장소 검증 + 사람용 요약 생성.

사용법:
  python3 check_store.py              검증하고 knowledge/00_취향_요약.md 를 다시 만든다
  python3 check_store.py --no-summary 검증만 한다
  python3 check_store.py --json       결과를 JSON으로 출력한다(스크립트용)

검사하는 것:
  - dimensions.json / questions.json / preferences.json 이 읽히고 id가 유일한지
  - entry의 aspect·value가 질문 은행의 선택지와 맞는지, scope 키·값이 차원에 있는지
  - strength 1~5, status, 날짜 형식, conflicts 참조
  - 같은 aspect에서 범위가 겹치는데 값이 다른 항목(충돌): 구체성이 같으면 오류, 다르면 정보
  - knowledge/recommend_log.json · recommend_rules.json(대화 추천 기록·규칙, 1.4.0): 키·신호·가중치 형식, 같은 제출 두 번, 규칙 파일이 기록보다 옛것인지
  - knowledge/choices.json(선택별 진화 기록): 키 '<aspect>|<option>'이 질문 은행과 맞는지, version·how·history·source
  - knowledge/methods.json(방법 카드, 1.13.0): 되는 말(부정 꼴 없음) · 순서 · 근거 원문 · version/history · when 의 차원 값.
    검증하면 knowledge/07_작업방법_요약.md 도 다시 만든다(journal.py)
종료 코드: 0 문제 없음(경고 가능) · 1 오류 있음
"""
import datetime
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # 설치 폴더(플러그인 캐시)에 __pycache__ 를 만들지 않는다
sys.path.insert(0, str(HERE))
import store as ST  # noqa: E402  데이터 폴더 찾기(엔진과 데이터 분리)
FILES = {
    'dimensions': ST.path('dimensions.json'),
    'questions': ST.path('questions.json'),
    'preferences': ST.path('preferences.json'),
}
SUMMARY = ST.KNOW / '00_취향_요약.md'
CHOICES = ST.path('knowledge/choices.json')
STATUSES = ('proposed', 'confirmed', 'promoted_rule', 'retired')
ACTIVE = ('proposed', 'confirmed')
ID_RE = re.compile(r'^P\d\.\d+-\d{6}-\d{2}$')
STRENGTH_LABEL = {1: '직접 말함', 2: '여러 안 중 고름', 3: '고치라고 함', 4: '말없이 수용', 5: 'Claude 추론'}



def iso_date(v):
    """YYYY-MM-DD 만 받는다 — fromisoformat 은 3.11 부터 20261122 같은 꼴도 받아 파이썬 판마다 결과가 달랐다(R29 클로드 2)."""
    if not isinstance(v, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', v):
        raise ValueError(v)
    return datetime.date.fromisoformat(v)

def load_all():
    data, errors = {}, []
    for name, path in FILES.items():
        try:
            data[name] = json.loads(path.read_text(encoding='utf-8'))
        except Exception as e:  # noqa: BLE001
            errors.append(f'{path.name}: JSON을 읽을 수 없음 — {e}')
    if 'dimensions' in data:
        import upgrade_store as UP
        data['dimensions'], old = UP.migrate_dims(data['dimensions'])
        if old:
            UPGRADE_NOTE.append('dimensions.json 이 옛 구조(파일형식 차원 없음)입니다 — upgrade_store.py 로 올리세요(검증은 새 구조로 했습니다)')
    if 'questions' in data:
        import upgrade_store as UP
        data['questions'], oldq = UP.migrate_qs(data['questions'])
        if oldq:
            UPGRADE_NOTE.append('questions.json 이 옛 구조입니다 — upgrade_store.py 로 올리세요(검증은 새 구조로 했습니다)')
    return data, errors


UPGRADE_NOTE = []


def _ids(x):
    """문자열 id 목록이면 그대로, 아니면 None (excludes · one_of 묶음의 자료형 확인)."""
    return x if isinstance(x, list) and all(isinstance(i, str) and i for i in x) else None


def _arr(v):
    return list(v) if isinstance(v, list) else ([v] if v not in (None, '') else [])


def lock_clashes(defn, values, dims=None):
    """여러 개 고르기 인터록(GUI-Interview.html 의 lockClash 와 같은 규칙): values 안에서 함께 못 고르는 쌍.
    dims: 그 프로젝트의 1부 답(차원 id → 값). 없으면(취향 값) one_unless_many 조건은 보지 않는다 — 그 조건은 차원에만 둘 수 있다."""
    opts = {o.get('id'): o for o in defn.get('values') or defn.get('options') or [] if isinstance(o, dict)}
    groups = [g for g in (defn.get('one_of') if isinstance(defn.get('one_of'), list) else []) if _ids(g)]
    v = _arr(values)
    out = []
    for i, a in enumerate(v):
        for b in v[i + 1:]:
            if a == b:
                continue
            oa, ob = opts.get(a, {}), opts.get(b, {})
            ea, eb = _ids(oa.get('excludes')) or [], _ids(ob.get('excludes')) or []
            if oa.get('solo') is True or ob.get('solo') is True or b in ea or a in eb or any(a in g and b in g for g in groups):
                out.append((a, b))
    if isinstance(defn.get('one_unless_many'), str) and defn['one_unless_many'] and dims is not None and len(v) > 1 and lock_assign(defn, v, dims) is None:
        out.append(tuple(v))  # 결과물마다 하나로 짝지을 수 없음 — 값 전체
    return out


def lock_assign(defn, values, dims):
    """one_unless_many(결과물마다 하나): 고른 값마다 맞는 결과물을 겹치지 않게 짝지음 → {값: 결과물} 또는 None (앱 lockAssign 과 같음).
    값이 맞는 결과물 = 선택지 when 의 그 차원 값 ∩ 고른 결과물(이 질문 when 에 든 것만). 조건이 없는 값은 고른 결과물 전부."""
    k = defn.get('one_unless_many')
    w = defn.get('when')
    rel = w.get(k) if isinstance(w, dict) and isinstance(w.get(k), list) else None
    chosen = [x for x in _arr((dims or {}).get(k)) if rel is None or x in rel]
    opts = {o.get('id'): o for o in defn.get('values') or defn.get('options') or [] if isinstance(o, dict)}
    fit = {}
    for x in _arr(values):
        ow = opts.get(x, {}).get('when')
        fit[x] = [f for f in chosen if f in ow[k]] if isinstance(ow, dict) and isinstance(ow.get(k), list) else list(chosen)
    who = {}

    def take(x, seen):
        for f in fit[x]:
            if f in seen:
                continue
            seen.add(f)
            if f not in who or take(who[f], seen):
                who[f] = x
                return True
        return False
    for x in _arr(values):
        if not take(x, set()):
            return None
    return {x: f for f, x in who.items()}


def answer_clashes(dims_def, qs, dims, aspects=None, project=None):
    """한 프로젝트의 답(1부 dims · 취향 aspects · 3부 project) 안에서 함께 못 고르는 답 — [(질문 이름, (값, 값, …))].
    answers_to_plan.py(계획 문서의 「확인 필요」)와 check_store.py(지난 프로젝트 기록 경고)가 쓴다."""
    out = []
    for d in dims_def.get('dimensions', []):
        if d.get('type') == 'multi':
            out += [(d.get('name') or d['id'], g) for g in lock_clashes(d, dims.get(d['id']), dims)]
    for a in qs.get('aspects', []):
        val = (aspects or {}).get(a['id'])
        val = val.get('value') if isinstance(val, dict) else val
        if a.get('type') == 'multi' and val:
            out += [(a.get('text') or a['id'], g) for g in lock_clashes(a, val)]
    for q in qs.get('project_questions', []):
        if q.get('type') == 'multi' and (project or {}).get(q['id']):
            out += [(q.get('text') or q['id'], g) for g in lock_clashes(q, project[q['id']])]
    return out


TEMPLATE_KINDS = ('site', 'program', 'service', 'file', 'mine')


def template_store_errors(d, know):
    """knowledge/template_store.json 의 꼴: 항목 id 겹침 없음 · kind · 이름이나 주소나 파일 · 레포 안 파일은 있어야 · page_roles 는 글 목록."""
    errs = []
    if not isinstance(d.get('items'), list):
        return ['template_store: items 는 목록이어야 함']
    seen = set()
    for it in d['items']:
        iid = it.get('id') if isinstance(it, dict) else None
        if not iid or iid in seen:
            errs.append(f'template_store: 항목 id 겹침 또는 없음 {iid!r}')
        seen.add(iid)
        if not isinstance(it, dict):
            continue
        if it.get('kind') not in TEMPLATE_KINDS:
            errs.append(f'template_store[{iid}]: kind 는 {"/".join(TEMPLATE_KINDS)}')
        if not (it.get('name') or it.get('url') or it.get('path') or it.get('files')):
            errs.append(f'template_store[{iid}]: 이름 · 주소 · 파일 중 하나는 있어야 함')
        files = it.get('files') or []
        if not isinstance(files, list):
            errs.append(f'template_store[{iid}]: files 는 목록')
            files = []
        for f in files:  # 레포 안 파일은 있어야 한다(큰 파일 자리는 PC 마다 달라 여기서는 보지 않음 — templates.py tools · prepare 가 봄)
            p = f.get('path') if isinstance(f, dict) else None
            if not p or pathlib.PurePath(p).is_absolute() or '..' in pathlib.PurePath(p).parts:
                errs.append(f'template_store[{iid}]: 파일 경로는 저장소(또는 큰 파일 자리) 기준 상대 경로 {p!r}')
            elif not f.get('big') and not pathlib.PurePosixPath(p).as_posix().startswith('knowledge/template_files/'):
                errs.append(f'template_store[{iid}]: 레포 안 파일은 knowledge/template_files/ 아래만 {p!r}')
            elif not f.get('big') and not (pathlib.Path(know).parent / p).is_file():
                errs.append(f'template_store[{iid}]: 파일 없음 {p} (저장소 기준 경로)')
            elif not f.get('big') and isinstance(f.get('size'), int) and (pathlib.Path(know).parent / p).stat().st_size != f['size']:
                errs.append(f'template_store[{iid}]: 파일 크기가 기록과 다름 {p}')
    for k, v in (d.get('page_roles') or {}).items():
        if not (isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v)):
            errs.append(f'template_store: page_roles[{k}] 는 비지 않은 글 목록')
    return errs


def cross_clashes(qs, aspects):
    """질문끼리 어긋나는 답(questions.json cross_locks) — 걸린 규칙의 note 목록. 취향 답이 「제외」이면 보지 않는다."""
    def val(aid):
        s = (aspects or {}).get(aid)
        if isinstance(s, dict):
            return None if s.get('choice') == 'skip' else s.get('value')
        return s

    def hit(side):
        return bool(side) and all(any(x in vs for x in _arr(val(aid))) for aid, vs in side.items())
    return [c.get('note', c.get('id')) for c in qs.get('cross_locks') or [] if hit(c.get('a') or {}) and hit(c.get('b') or {})]


def check_locks(defn, where, dim_types, errors, is_dim=False):
    """인터록 규칙의 꼴: multi 질문에만, 자료형(문자열 id 목록), 선택지 id 는 있어야, one_of 묶음은 둘 이상,
    one_unless_many 는 차원에만(취향 값은 프로젝트 문맥이 없어 검사할 수 없다) · 그 값은 multi 차원."""
    opts = [o for o in defn.get('values') or defn.get('options') or [] if isinstance(o, dict)]
    oids = {o.get('id') for o in opts}
    if not (any('solo' in o or 'excludes' in o for o in opts) or 'one_of' in defn or 'one_unless_many' in defn):
        return
    if defn.get('type') != 'multi':
        errors.append(f'{where}: 인터록(solo · excludes · one_of · one_unless_many)은 multi 질문에만')
    for o in opts:
        if 'solo' in o and o['solo'] is not True:
            errors.append(f'{where}: 선택지 {o.get("id")!r} 의 solo 는 true 만')
        if 'excludes' in o:
            ex = _ids(o['excludes'])
            if ex is None:
                errors.append(f'{where}: 선택지 {o.get("id")!r} 의 excludes 는 선택지 id(문자열) 목록이어야 함')
                continue
            for x in ex:
                if x not in oids or x == o.get('id'):
                    errors.append(f'{where}: 선택지 {o.get("id")!r} 의 excludes 에 없는 선택지 {x!r}')
    if 'one_of' in defn:
        groups = defn['one_of']
        if not isinstance(groups, list):
            errors.append(f'{where}: one_of 는 묶음(선택지 id 목록)의 목록이어야 함')
            groups = []
        for g in groups:
            if _ids(g) is None or len(set(g)) < 2:
                errors.append(f'{where}: one_of 묶음은 선택지 id(문자열) 둘 이상의 목록')
                continue
            for x in g:
                if x not in oids:
                    errors.append(f'{where}: one_of 에 없는 선택지 {x!r}')
    k = defn.get('one_unless_many')
    if k is not None and not is_dim:
        errors.append(f'{where}: one_unless_many 는 차원(1부 질문)에만 — 취향 값 · 프로젝트 질문에는 결과물 수를 알 문맥이 없음')
    elif k is not None and not (isinstance(k, str) and k):
        errors.append(f'{where}: one_unless_many 는 차원 id(문자열)')
    elif k is not None and dim_types.get(k) != 'multi':
        errors.append(f'{where}: one_unless_many {k!r} 는 multi 차원이어야 함')


DIM_TYPES = {}  # 차원 id → type (check_dimensions 가 채우고 인터록 검사가 씀)


def check_dimensions(dims, errors):
    ids = set()
    values = {}
    for d in dims.get('dimensions', []):
        did = d.get('id')
        if not did or did in ids:
            errors.append(f'dimensions: id 중복 또는 없음: {did!r}')
        ids.add(did)
        if d.get('type') not in ('single', 'multi', 'text'):
            errors.append(f'dimensions[{did}]: type은 single/multi/text')
        vids = set()
        for v in d.get('values', []):
            if v.get('id') in vids:
                errors.append(f'dimensions[{did}]: 값 id 중복 {v.get("id")!r}')
            vids.add(v.get('id'))
        values[did] = vids
    DIM_TYPES.clear()
    DIM_TYPES.update({d.get('id'): d.get('type') for d in dims.get('dimensions', [])})
    for d in dims.get('dimensions', []):
        check_locks(d, f'dimensions[{d.get("id")}]', DIM_TYPES, errors, is_dim=True)
    # 보이는 조건(when·ask_when·applies_when)은 structure.check_conditions 가 검사한다(main)
    for s in dims.get('screens', []):
        for did in s.get('dimensions', []):
            if did not in ids:
                errors.append(f'screens[{s.get("id")}]: 차원 {did!r} 없음')
    return values


def check_questions(qs, dim_values, errors):
    subs = {}
    for c in qs.get('categories', []):
        for sid, sname in c.get('subs', {}).items():
            subs[sid] = (c['id'], sname)
    aspects = {}
    for a in qs.get('aspects', []):
        aid = a.get('id')
        if not aid or aid in aspects:
            errors.append(f'questions: aspect id 중복 또는 없음: {aid!r}')
            continue
        if a.get('sub') not in subs:
            errors.append(f'questions[{aid}]: sub {a.get("sub")!r} 가 categories에 없음')
        elif not aid.startswith(a['sub'] + '.'):
            errors.append(f'questions[{aid}]: id가 sub({a["sub"]})로 시작하지 않음')
        if a.get('type') not in ('single', 'multi', 'scale', 'text', 'rank', 'approve', 'compare'):
            errors.append(f'questions[{aid}]: type {a.get("type")!r} 지원 안 함')
        oids = set()
        for o in a.get('options', []):
            if o.get('id') in oids:
                errors.append(f'questions[{aid}]: 선택지 id 중복 {o.get("id")!r}')
            oids.add(o.get('id'))
        if a.get('type') in ('single', 'multi') and not oids:
            errors.append(f'questions[{aid}]: single/multi인데 선택지가 없음')
        check_locks(a, f'questions[{aid}]', DIM_TYPES, errors)
        aspects[aid] = a
    for q in qs.get('project_questions', []):
        check_locks(q, f'project_questions[{q.get("id")}]', DIM_TYPES, errors)
    for c in qs.get('cross_locks', []) if isinstance(qs.get('cross_locks'), list) else []:  # 1.9.0: 질문끼리 어긋나는 답
        for side in ('a', 'b'):
            for aid, vs in (c.get(side) or {}).items() if isinstance(c.get(side), dict) else []:
                if aid not in aspects:
                    errors.append(f'cross_locks[{c.get("id")}]: {side} 의 질문 {aid!r} 없음')
                elif _ids(vs) is None or not set(vs) <= {o.get('id') for o in aspects[aid].get('options', [])}:
                    errors.append(f'cross_locks[{c.get("id")}]: {side} 의 {aid} 선택지 {vs!r} 가 없거나 목록이 아님')
        if not c.get('note'):
            errors.append(f'cross_locks[{c.get("id")}]: note(사용자에게 보일 말) 없음')
    for r in qs.get('review_reasons', []):
        if r.get('aspect') and r['aspect'] not in aspects:
            errors.append(f'review_reasons[{r.get("id")}]: aspect {r["aspect"]!r} 없음')
    return subs, aspects


def scope_overlaps(a, b):
    """두 scope가 겹치는가. 한쪽에만 있는 키는 다른 쪽이 전체이므로 겹친다."""
    for k in set(a) & set(b):
        if not (set(a[k]) & set(b[k])):
            return False
    return True


def norm_value(v):
    return tuple(sorted(v)) if isinstance(v, list) else v


def check_preferences(prefs, dim_values, extra_keys, subs, aspects, errors, warnings):
    ids = set()
    entries = prefs.get('entries', [])
    for e in entries:
        eid = e.get('id', '?')
        if eid in ids:
            errors.append(f'preferences: id 중복 {eid}')
        ids.add(eid)
        if not ID_RE.match(eid):
            errors.append(f'preferences[{eid}]: id 형식은 <sub>-<YYMMDD>-<nn>')
        if e.get('sub') not in subs:
            errors.append(f'preferences[{eid}]: sub {e.get("sub")!r} 없음')
        a = aspects.get(e.get('aspect'))
        if not a:
            errors.append(f'preferences[{eid}]: aspect {e.get("aspect")!r} 가 질문 은행에 없음')
        else:
            if a['sub'] != e.get('sub'):
                errors.append(f'preferences[{eid}]: aspect의 sub({a["sub"]})와 entry.sub({e.get("sub")})가 다름')
            oids = {o['id'] for o in a.get('options', [])}
            v = e.get('value')
            if a['type'] == 'single' and not (isinstance(v, str) and v in oids):
                errors.append(f'preferences[{eid}]: value {v!r} 는 {a["id"]} 선택지 {sorted(oids)} 중 하나여야 함')
            elif a['type'] == 'multi' and not (isinstance(v, list) and v and set(v) <= oids):
                errors.append(f'preferences[{eid}]: value {v!r} 는 {a["id"]} 선택지의 부분집합(목록)이어야 함')
            elif a['type'] == 'multi' and lock_clashes(a, v):
                errors.append(f'preferences[{eid}]: value {v!r} 에 함께 못 고르는 선택지 {lock_clashes(a, v)}')
            elif a['type'] == 'text' and not (isinstance(v, str) and v.strip()):
                errors.append(f'preferences[{eid}]: text aspect의 value는 비어 있지 않은 문자열')
        if not isinstance(e.get('statement'), str) or not e['statement'].strip():
            errors.append(f'preferences[{eid}]: statement 없음')
        scope = e.get('scope')
        if not isinstance(scope, dict):
            errors.append(f'preferences[{eid}]: scope는 객체({{}} 가능)')
        else:
            for k, vs in scope.items():
                if k in dim_values:
                    if not isinstance(vs, list) or not vs:
                        errors.append(f'preferences[{eid}].scope[{k}]: 값 목록이어야 함')
                    else:
                        for v in vs:
                            if v not in dim_values[k]:
                                errors.append(f'preferences[{eid}].scope[{k}]: 값 {v!r} 가 차원에 없음')
                elif k in extra_keys:
                    if not isinstance(vs, list) or not all(isinstance(x, str) and x for x in vs):
                        errors.append(f'preferences[{eid}].scope[{k}]: 문자열 목록이어야 함')
                else:
                    errors.append(f'preferences[{eid}].scope: 키 {k!r} 는 차원도 extra_scope_keys도 아님')
        s = e.get('strength')
        if s not in (1, 2, 3, 4, 5):
            errors.append(f'preferences[{eid}]: strength는 1~5')
        if e.get('status') not in STATUSES:
            errors.append(f'preferences[{eid}]: status는 {STATUSES}')
        if e.get('status') == 'confirmed' and s == 5:
            errors.append(f'preferences[{eid}]: 추론(strength 5) 항목은 사용자 확인 전에 confirmed가 될 수 없음')
        for key in ('first', 'last'):
            try:
                iso_date(e.get(key, ''))
            except ValueError:
                errors.append(f'preferences[{eid}]: {key} 는 YYYY-MM-DD')
        if not isinstance(e.get('count'), int):
            errors.append(f'preferences[{eid}]: count는 정수')
        if not isinstance(e.get('source'), list) or not e['source']:
            errors.append(f'preferences[{eid}]: source 목록이 비어 있음 (출처 필수)')
    for e in entries:
        for c in e.get('conflicts', []):
            if c not in ids:
                errors.append(f'preferences[{e["id"]}].conflicts: {c!r} 없음')
    # 충돌 검사: 같은 aspect, 둘 다 활성, 값이 다르고 범위가 겹침
    by_aspect = {}
    for e in entries:
        if e.get('status') in ACTIVE and isinstance(e.get('scope'), dict):
            by_aspect.setdefault(e.get('aspect'), []).append(e)
    info = []
    for aid, group in by_aspect.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if norm_value(a.get('value')) == norm_value(b.get('value')):
                    continue
                if not scope_overlaps(a['scope'], b['scope']):
                    continue
                sa, sb = len(a['scope']), len(b['scope'])
                listed = b['id'] in a.get('conflicts', []) and a['id'] in b.get('conflicts', [])
                if sa == sb:
                    msg = f'{aid}: {a["id"]} 와 {b["id"]} 는 범위가 겹치고 구체성이 같은데 값이 다름 — 사용자에게 물어 정해야 함'
                    (warnings if listed else errors).append(msg + ('' if listed else ' (conflicts에 서로 적으면 경고로 내려감)'))
                else:
                    narrow = a if sa > sb else b
                    info.append(f'{aid}: {narrow["id"]} 가 더 좁은 범위로 우선 (상대: {(b if narrow is a else a)["id"]})')
    return entries, info


def check_choices(aspects, errors):
    """선택별 진화 기록. 파일이 없으면 빈 것으로 본다(선택 사항이 아니라 아직 안 쌓인 것)."""
    if not CHOICES.exists():
        return {}
    try:
        data = json.loads(CHOICES.read_text(encoding='utf-8'))
    except Exception as e:  # noqa: BLE001
        errors.append(f'choices.json: JSON을 읽을 수 없음 — {e}')
        return {}
    choices = data.get('choices', {})
    if not isinstance(choices, dict):
        errors.append('choices.json: choices는 객체')
        return {}
    for key, c in choices.items():
        aid, _, oid = key.partition('|')
        a = aspects.get(aid)
        if not a:
            errors.append(f'choices[{key}]: aspect {aid!r} 가 질문 은행에 없음')
            continue
        if a.get('type') in ('single', 'multi') and oid not in {o['id'] for o in a.get('options', [])}:
            errors.append(f'choices[{key}]: 선택지 {oid!r} 가 {aid} 에 없음')
        if c.get('aspect') != aid or c.get('option') != oid:
            errors.append(f'choices[{key}]: aspect/option 칸이 키와 다름')
        if not isinstance(c.get('version'), int) or c['version'] < 1:
            errors.append(f'choices[{key}]: version은 1 이상 정수')
        if not isinstance(c.get('how'), list) or not c['how']:
            errors.append(f'choices[{key}]: how(방법) 목록이 비어 있음')
        if not isinstance(c.get('source'), list) or not c['source']:
            errors.append(f'choices[{key}]: source 목록이 비어 있음 (출처 필수)')
        hist = c.get('history')
        if not isinstance(hist, list) or not hist:
            errors.append(f'choices[{key}]: history 목록이 비어 있음 (처음 정한 날과 프로젝트)')
        else:
            for h in hist:
                try:
                    iso_date(h.get('date', ''))
                except ValueError:
                    errors.append(f'choices[{key}].history: date는 YYYY-MM-DD')
            if len(hist) > c.get('version', 0):
                errors.append(f'choices[{key}]: history({len(hist)}건)가 version({c.get("version")})보다 많음 — 방법이 바뀌었으면 version을 올린다')
        try:
            iso_date(c.get('updated', ''))
        except ValueError:
            errors.append(f'choices[{key}]: updated는 YYYY-MM-DD')
    return choices


def human_scope(scope, dims):
    if not scope:
        return '전체'
    names = {d['id']: d for d in dims.get('dimensions', [])}
    parts = []
    for k, vs in scope.items():
        d = names.get(k)
        if d:
            labels = {v['id']: v['label'] for v in d.get('values', [])}
            parts.append(f'{d["name"]}={"·".join(labels.get(v, v) for v in vs)}')
        else:
            parts.append(f'{k}={"·".join(vs)}')
    return ', '.join(parts)


def write_summary(data, subs, entries, info, choices=None):
    dims, qs = data['dimensions'], data['questions']
    cats = qs.get('categories', [])
    by_sub = {}
    for e in entries:
        by_sub.setdefault(e.get('sub'), []).append(e)
    lines = ['# 취향 요약 (자동 생성 — 손으로 고치지 말고 preferences.json을 고친 뒤 check_store.py 실행)', '',
             f'- 생성: {datetime.date.today().isoformat()} · 항목 {len(entries)}개 '
             f'(활성 {sum(1 for e in entries if e.get("status") in ACTIVE)}, 추론 {sum(1 for e in entries if e.get("strength") == 5)}, 폐기 {sum(1 for e in entries if e.get("status") == "retired")})',
             '- 읽는 법: **굵은 글씨**가 이렇게 한다는 문장. 괄호 안은 적용 범위 / 근거 세기 / 상태 / 출처. 규칙(AGENTS.md)과 충돌하면 규칙이 우선한다.', '']
    for c in cats:
        lines.append(f'## {c["id"]} {c["name"]}')
        lines.append('')
        for sid, sname in c.get('subs', {}).items():
            group = [e for e in by_sub.get(sid, []) if e.get('status') != 'retired']
            lines.append(f'### {sid} {sname}' + ('' if group else ' — (아직 없음: 인터뷰에서 처음 정한다)'))
            for e in sorted(group, key=lambda x: (x.get('status') != 'confirmed', x.get('strength', 9), x.get('id'))):
                src = '; '.join(f'{s.get("file", "")}' + (f':{s["line"]}' if s.get('line') else '') for s in e.get('source', []))
                flag = ' ⚠추론·확인 전 적용 금지' if e.get('strength') == 5 else ''
                lines.append(f'- **{e["statement"]}** ({human_scope(e.get("scope"), dims)} / 세기 {e.get("strength")} {STRENGTH_LABEL.get(e.get("strength"), "")} / {e.get("status")}{flag} / {src}) `{e["id"]}`')
            lines.append('')
    retired = [e for e in entries if e.get('status') == 'retired']
    if retired:
        lines.append('## 폐기된 항목')
        for e in retired:
            lines.append(f'- ~~{e["statement"]}~~ `{e["id"]}` ({e.get("reason", "")})')
        lines.append('')
    if choices:
        aspects = {a['id']: a for a in qs.get('aspects', [])}
        lines.append(f'## 선택별 진화 기록 (knowledge/choices.json — {len(choices)}개, 같은 선택도 version이 오르면 새 방법으로)')
        for key, c in sorted(choices.items()):
            a = aspects.get(c.get('aspect'), {})
            lab = next((o['label'] for o in a.get('options', []) if o['id'] == c.get('option')), c.get('option'))
            lines.append(f'- **{a.get("text", c.get("aspect"))} = {lab}** v{c.get("version")} ({c.get("updated")}; 배운 곳 {", ".join(c.get("learned_from", []))}): {c["how"][0] if c.get("how") else ""}')
        lines.append('')
    if info:
        lines.append('## 범위가 겹치는 항목 (좁은 범위가 우선)')
        lines += [f'- {x}' for x in info]
        lines.append('')
    text = '\n'.join(lines) + '\n'  # 파일에 쓰는 모양 그대로 견준다
    old = SUMMARY.read_text(encoding='utf-8') if SUMMARY.exists() else None  # read_text 는 CRLF 도 LF 로 읽는다
    # 생성 날짜 줄만 다르면 다시 쓰지 않음. 1.4.1 까지는 끝 줄바꿈 하나 차이로 늘 달라 실행마다 다시 썼다(Windows 에서 git status 에 M — 1.4.2 에서 고침)
    if old is None or old.split('\n', 3)[3:] != text.split('\n', 3)[3:]:
        SUMMARY.parent.mkdir(parents=True, exist_ok=True)
        SUMMARY.write_bytes(text.encode('utf-8'))  # 줄바꿈 LF 고정(Windows 에서도 클라우드와 같은 파일)
        return True
    return False


def main(argv):
    as_json = '--json' in argv
    data, errors = load_all()
    warnings, info, entries, choices = [], [], [], {}
    if not errors:
        dim_values = check_dimensions(data['dimensions'], errors)
        extra = set(data['dimensions'].get('extra_scope_keys', []))
        subs, aspects = check_questions(data['questions'], dim_values, errors)
        import structure as SX
        ce, cw = SX.check_conditions(data['dimensions'], data['questions'])
        errors += ce
        warnings += cw
        pre_info = []  # check_preferences 가 info 를 새로 만들므로 따로 모았다가 붙인다
        try:  # 선택지 예시(움직이는 HTML): 내 예시의 파일이 있는지
            import demos as DM
            m = DM.merged()
            mine = [k for k, it in m.items() if it['_origin'] == 'user']
            for k in mine:
                it = m[k]
                if not (pathlib.Path(it['_dir']) / it['file']).exists():
                    errors.append(f"knowledge/demos: {k} 의 파일 없음 {it['file']}")
            pre_info.append(f'선택지 예시 {len(m)}개 (내 프로젝트에서 올린 것 {len(mine)}개)')
        except Exception as e:  # noqa: BLE001
            warnings.append(f'선택지 예시를 읽지 못함: {e}')
        pj = ST.path('knowledge') / 'projects'  # 1.9.0: 지난 프로젝트 기록의 답이 인터록에 걸리면 알린다(기본 양식으로 끌어 쓰면 그대로 들어가므로)
        if pj.exists() and isinstance(data.get('dimensions'), dict) and isinstance(data.get('questions'), dict):
            for f in sorted(pj.glob('*.json')):
                try:
                    rec = json.loads(f.read_text(encoding='utf-8'))
                except ValueError:
                    continue
                dv = rec.get('dimensions') if isinstance(rec.get('dimensions'), dict) else {}
                for n, g in answer_clashes(data['dimensions'], data['questions'], dv):
                    warnings.append(f'knowledge/projects/{f.name}: 함께 못 고르는 답 — {n}: {" ↔ ".join(g)} (기본 양식으로 쓰면 인터뷰 · 계획에 충돌 표시)')
        tsp = ST.path('knowledge') / 'template_store.json'  # 1.9.0: 템플릿 저장소(기존 템플릿 활용)
        if tsp.exists():
            try:
                tsd = json.loads(tsp.read_text(encoding='utf-8'))
            except ValueError as e:
                errors.append(f'knowledge/template_store.json 읽기 실패: {e}')
                tsd = None
            if tsd is not None:
                errors += template_store_errors(tsd, ST.path('knowledge'))
                pre_info.append(f"템플릿 저장소 {len(tsd.get('items') or [])}개")
        led = ST.path('knowledge') / 'structure_edits.json'
        if led.exists():
            try:
                bs = json.loads(led.read_text(encoding='utf-8')).get('batches', [])
                pend = [b for b in bs if b.get('status') == 'pending']
                if pend:
                    pre_info.append(f"반영 대기 구조 편집 {len(pend)}묶음 · {sum(len(b.get('ops', [])) for b in pend)}건 (마무리 때 structure_edits.py apply)")
            except Exception as e:  # noqa: BLE001
                errors.append(f'knowledge/structure_edits.json 읽기 실패: {e}')
        try:  # 대화 추천 기록·규칙(recommend.py — 엔진 1.4.0)
            import recommend as RC
            re_, ri = RC.validate(ST.KNOW)
            errors += re_
            pre_info += [x for x in ri if not x.startswith('recommend_log.json 없음')]
        except Exception as e:  # noqa: BLE001
            errors.append(f'대화 추천 기록을 읽지 못함: {e}')
        entries, info = check_preferences(data['preferences'], dim_values, extra, subs, aspects, errors, warnings)
        info += pre_info
        choices = check_choices(aspects, errors)
        method_cards = None
        try:  # 1.13.0: 방법 카드(작업 진화 일지에서 올린 것 — 되는 말 · 근거 원문 · version/history)
            import journal as JR
            mp = ST.KNOW / JR.CARDS_NAME
            if mp.exists():
                method_cards = JR.load_cards(mp)
                errors += JR.validate_cards(method_cards, dim_values)
                info.append(f"방법 카드 {len(method_cards.get('cards') or {})}개 (knowledge/{JR.CARDS_NAME})")
            # 활성 취향 문장도 되는 말로(1.13.0 — 경고: 옛 저장소를 막지 않고 고쳐 쓸 곳을 알린다. 원문은 statement_was 에 남긴다)
            for e in entries:
                if e.get('status') in ACTIVE and JR.phrase(e.get('statement')):
                    warnings.append(f"preferences[{e.get('id')}]: 문장에 부정 꼴({' · '.join(JR.phrase(e.get('statement')))}) — 되는 말로 고쳐 쓰고 원문은 statement_was 에 둔다(SKILL.md 4-1 의 5)")
        except Exception as e:  # noqa: BLE001
            errors.append(f'knowledge/methods.json 읽기 실패: {e}')
        if not errors and '--no-summary' not in argv and ST.STORE_WRITABLE:
            changed = write_summary(data, subs, entries, info, choices)
            info.append(f'00_취향_요약.md {"갱신함" if changed else "변경 없음"}')
            if method_cards is not None:
                info.append(f'{JR.SUMMARY_NAME} {"갱신함" if JR.write_summary(ST.STORE, method_cards) else "변경 없음"}')
    info.insert(0, f'데이터: {ST.STORE} ({ST.STORE_HOW})')
    warnings.extend(UPGRADE_NOTE)
    if as_json:
        print(json.dumps({'errors': errors, 'warnings': warnings, 'info': info, 'entries': len(entries), 'choices': len(choices) if not errors else None}, ensure_ascii=False, indent=1))
    else:
        for e in errors:
            print('오류:', e)
        for w in warnings:
            print('경고:', w)
        for i in info:
            print('정보:', i)
        print(f'{"오류 " + str(len(errors)) + "개" if errors else "문제 없음"} · 항목 {len(entries)}개 · 선택 기록 {len(choices) if not errors else "?"}개 · 경고 {len(warnings)}개')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
