#!/usr/bin/env python3
"""인터뷰 답변 JSON → 강의 폴더 materials/00_제작계획.md 뼈대.

사용법:
  python3 answers_to_plan.py --lecture <강의폴더> --answers <답변.json> [--out <계획.md>] [--topic <낱말>]...

- 처음이면 계획 문서를 새로 만든다. 이미 있으면 <!-- taste-loop:begin --> … <!-- taste-loop:end --> 사이만 바꾼다(예전 표식 preference-evolution:begin/end 도 알아본다)
  (그 밖의 절 — 배정표·구성·시간 배분·산출물 목록·PC에서 할 일·작업현황 — 은 손으로 채우는 곳이라 건드리지 않는다).
- 적용 취향 표는 scripts/match.py 와 같은 규칙으로 계산한다. 답하지 않은 항목은 「기본값 적용」으로 표시한다.
- 환경 점검 표는 check_env.py 를 실행해 넣는다(클라우드·Linux·macOS). PC 결과는 사용자가 붙여 넣는다.
- 인터뷰 페이지에서 끌어다 넣은 것도 옮긴다: base_project(기본 양식 — 그 프로젝트 기록을 출발점으로 삼는다),
  refs(질문별 참고 — 적용 취향 표의 「참고」 칸과 「참고로 넣은 것」 절), new_refs(새 레퍼런스 메모 — 6절에서 서랍에 등록).
- 준비 완료 점검표(1.7.0, check_ready.py): 받은 자료(레퍼런스 · 메모의 참고 자료 · 「레퍼런스대로」 · 첨부자료 근거 추천 ·
  00_추천.json attachments)가 있는데 <작업폴더>/materials/00_준비점검표.json 이 없거나, 점검표가 있는데 통과하지 못하면
  아무것도 쓰지 않고 종료 코드 1 로 멈춘다. 통과하면 계획 문서에 「준비 완료 점검표」 절을 넣는다.
"""
import datetime
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # 설치 폴더(플러그인 캐시)에 __pycache__ 를 만들지 않는다
sys.path.insert(0, str(HERE))
import store as ST  # noqa: E402  엔진과 데이터 분리
import match as M  # noqa: E402
SKILL = ST.ENGINE
REPO = ST.project_root()

BEGIN, END = '<!-- taste-loop:begin -->', '<!-- taste-loop:end -->'
OLD_MARKS = ('<!-- preference-evolution:begin -->', '<!-- preference-evolution:end -->')


def mark_lines(text, mark):
    """표시가 한 줄 전체(앞뒤 공백만 허용)로 있는 자리들. 글 속에 섞인 같은 글자는 표시가 아니다."""
    return list(re.finditer(r'(?m)^[ \t]*' + re.escape(mark) + r'[ \t]*$', text))


EXT ={'html169': 'html', 'mp4_916': 'mp4', 'mp4_169': 'mp4', 'pdf': 'pdf', 'hwpx': 'hwpx', 'docx': 'docx', 'pptx': 'pptx', 'print_a4': 'pdf', 'audio_file': 'mp3'}
CHOICE = {'keep': '그대로', 'change': '이번엔 다르게', 'new': '처음 정함', 'skip': '제외', 'ref': '레퍼런스대로'}
FOLLOW = {'all': '전체 양식', 'text': '글(톤 · 양식 · 밀도)', 'design': '디자인(색 · 글꼴 · 배치)', 'structure': '구성 · 흐름', 'motion': '움직임 · 영상'}
# 질문 메모 · 기타 의견에 적은 참고 자료(파일 경로 · 주소). 예: 「"E:\…\자료집.pdf" 해당 자료 참고」 (한 프로젝트 인터뷰에서 메모 10곳)
REF_PATH = re.compile(r'[A-Za-z]:[\\/][^"\n<>|?*]*?\.(?:pdf|pptx?|hwpx?|docx?|xlsx?|png|jpe?g|gif|mp4|mov|html?|md)\b', re.I)
REF_URL = re.compile(r'https?://[^\s"<>]+')
KIND = {'project': '프로젝트', 'past_all': '지난 답변', 'past': '지난 답', 'entry': '취향', 'decision': '결정', 'lesson': '교훈', 'mistake': '실수', 'design_ref': '레퍼런스', 'template': '템플릿', 'new_ref': '새 메모'}

MANUAL_SECTIONS = """
## 배정표 (스킬 3.2절 — 단위마다 에이전트·모델·effort·예상 비용·실행 환경)

| 단위 | 에이전트 | 모델 / effort | 예상 비용 | 실행 환경 | 상태 |
|---|---|---|---|---|---|

## 구성과 시간 배분 (스킬 3.3절 — 원자료 분석 뒤 확정)

| 챕터 | 섹션 | 하위 주제 | 배분 | 비고 |
|---|---|---|---|---|

## 생성 목록·크레딧 (스킬 3.4절)

| 장면 | 무엇을 | 모델 | 예상 크레딧 | 결과 |
|---|---|---|---|---|

## 산출물 목록 (보고 끝 「확인할 결과물」 표의 원본)

| 경로 | 게시 URL | 한 줄 설명 | 확인 포인트 | 단일 파일 |
|---|---|---|---|---|

## PC에서 할 일 (클라우드에서 못 한 것 — 스킬 2절)

- (없음)

## 작업현황

- (날짜) 시작
"""


def live_value(a_, v, dv, SX):
    """학습값을 지금 보이는 선택지로만 — 여러 개면 남은 것, 한 개면 그 값이 보일 때만(없으면 None). 숨은 · 퇴역 선택지를 기본값으로 되살리지 않는다(R05 코덱스 4)."""
    opts = (a_ or {}).get('options') or []
    if not opts or v in (None, '', []):
        return v
    ok = {o['id'] for o in SX.vis(opts, dv)}
    k = [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x in ok]
    if not k:
        return None
    # 지금 질문 꼴에 맞춰 — 한 개 고르기로 바뀐 질문의 옛 목록 학습값은 하나만 남을 때만, 여러 개 고르기는 목록(인터뷰 앱 liveLearned 와 같음, R12 클로드 1)
    kind = (a_ or {}).get('type')
    if kind == 'single':
        return k[0] if len(k) == 1 else None
    if kind == 'multi':
        return k
    return k if isinstance(v, list) else k[0]


def answer_value(s, a_, learned, dv, SX):
    """답한 질문의 값 — 바꿈 · 새로 · 값 있는 「그대로」는 제출한 값, 그 밖(값 없는 「그대로」 등)은 학습값을 지금 보이는 선택지로만(R06 코덱스 1)."""
    if s.get('choice') in ('change', 'new', 'ref') or (s.get('choice') == 'keep' and s.get('value') is not None):  # 「레퍼런스대로」는 기준표로 정한 값만(없으면 None — 학습값 아님, R07)
        return s.get('value')
    return live_value(a_, learned, dv, SX)


def project_matches(values, lecture, prefs, topics=()):
    scope = {k: v if isinstance(v, list) else [v] for k, v in values.items()
             if not k.endswith(('_other', '_primary')) and v not in (None, '', [])}
    scope['lecture'] = [lecture]
    if topics:
        scope['topic'] = topics
    return M.match(scope, prefs)[0]


def lecture_name(folder):
    m = re.match(r'^\d{4}(?:\d{2})?_[^_/]+_(.+)$', folder)
    return m.group(1) if m else folder


def label_dim(dims, did, v):
    d = next((x for x in dims['dimensions'] if x['id'] == did), None)
    if not d:
        return str(v)
    if d.get('type') == 'text':
        return str(v)
    lab = {x['id']: x['label'] for x in d.get('values', [])}
    return ', '.join(lab.get(x, x) for x in v) if isinstance(v, list) else lab.get(v, str(v))


def tcell(v):
    """표 칸에 넣는 사용자 글 — 세로줄은 ¦, 줄바꿈은 빈칸으로(표가 깨지지 않게, R15 코덱스 3)."""
    return ' '.join(str(v).replace('|', '¦').split())


def ref_text(refs):
    """refs 목록 → '종류: 이름 (URL)' 들을 ' / '로 이은 글. 표 칸에 넣으므로 | 는 뺀다."""
    out = []
    for r in refs or []:
        s = f'{KIND.get(r.get("kind"), r.get("kind"))}: {r.get("label", r.get("id", ""))}'
        if r.get('url'):
            s += f' ({r["url"]})'
        out.append(s.replace('|', '¦'))
    return tcell(' / '.join(out))  # 줄바꿈도 표 칸을 깨지 않게(R19 코덱스 3)


def memo_references(asp_ans, opinions, aspects, dims):
    """취향 질문 메모(aspects[*].note)와 1부 기타 의견에서 참고 자료(파일 경로 · 주소)를 모은다 → [{where, questions}].
    3부(이번 자료) 글은 원자료 경로가 섞이므로 보지 않는다."""
    found = {}
    dname = {d['id']: d['name'] for d in dims.get('dimensions', [])}

    def scan(text, label):
        for m in list(REF_PATH.finditer(text or '')) + list(REF_URL.finditer(text or '')):
            w = m.group(0).strip().rstrip('.,)」』')
            q = found.setdefault(w, [])
            if label not in q:
                q.append(label)
    for aid, s in (asp_ans or {}).items():
        scan(s.get('note'), aspects.get(aid, {}).get('text', aid))
    for k, v in (opinions or {}).items():
        kind, _, i = k.partition(':')
        if kind == 'dim':
            scan(v, dname.get(i, i))
    return [{'where': w, 'questions': q} for w, q in found.items()]


def opt_label(aspect, v):
    lab = {o['id']: o['label'] for o in (aspect or {}).get('options', [])}
    return ', '.join(lab.get(x, str(x)) for x in v) if isinstance(v, list) else lab.get(v, str(v))


def reference_section(ans, asp_ans, opinions, aspects, dims):
    """「레퍼런스 먼저」 절 — 인터뷰 맨 앞에서 넣은 레퍼런스 · 메모에서 지정한 참고 자료 · 「레퍼런스대로」 질문 → 먼저 할 일(기준표)."""
    refs = [r for r in (ans.get('references') or []) if isinstance(r, dict) and (r.get('where') or r.get('note'))]
    memo = memo_references(asp_ans, opinions, aspects, dims)
    ref_asp = [aid for aid, s in asp_ans.items() if s.get('choice') == 'ref']
    stage = ans.get('stage') == 'references'
    if not (refs or memo or ref_asp or ans.get('ref_none') or stage):
        return []
    L = ['## 레퍼런스 먼저 (인터뷰 맨 앞 — 스킬 3.1-0)', '']
    if stage:
        L += ['- **이 답은 「레퍼런스만 먼저 보내기」다**: 레퍼런스를 분석해 질문지를 채운 인터뷰 페이지를 다시 만든다(아래 할 일). 나머지 절은 사용자가 그 페이지에서 확인 · 제출한 답으로 다시 만든다.', '']
    if ans.get('ref_none') and not refs:
        L.append('- 이번엔 레퍼런스 없이 (사용자 선택)')
    for r in refs:
        fl = ' · '.join(FOLLOW.get(f, f) for f in (r.get('follow') or ['all']))
        L.append(f'- {r.get("where") or "(주소 없음)"} — 따를 것: {fl}' + (f' — 메모: {" ".join(str(r["note"]).split())}' if r.get('note') else ''))
    for m in memo:
        L.append(f'- (질문 메모에서 지정) {m["where"]} — {" · ".join(m["questions"][:6])}' + (f' 외 {len(m["questions"]) - 6}곳' if len(m['questions']) > 6 else ''))
    if refs or memo or ref_asp:
        L += ['', '### 먼저 할 일 — 참고 자료는 기준표로 바꿔야 지켜진다', '',
              '- [ ] 레퍼런스를 끝까지 분석해 **기준표**를 먼저 만든다 → `materials/인터뷰/00_레퍼런스_기준표.md`: 「따를 것」에 맞춰 글(장당 글자 수 · 문장 꼴 · 제목 꼴 · 글머리 · 표 꼴) · 디자인(색 · 글꼴 · 배치 · 여백) · 구성(흐름 · 장 수 · 시간 배분). 읽은 범위(쪽 · 장 번호)를 적는다',
              ('- [ ] 질문지 답 초안을 `materials/인터뷰/00_레퍼런스_채움.json`({"id", "source", "doc", "references", "dimensions", "aspects": {"<질문>": {"value", "reason"}}})으로 쓰고 '
               '`build_interview.py … --prefill materials/인터뷰/00_레퍼런스_채움.json`으로 인터뷰를 다시 만든다(같은 경로 · 같은 게시 URL) → 사용자가 「레퍼런스에서」 표시를 확인해 제출')
              if stage else '- [ ] 「레퍼런스대로」로 답한 질문과 메모로 지정한 질문을 기준표에서 정해 아래 표의 「정한 값」에 적고 사용자에게 확인받는다',
              '- [ ] 제작 지시문(서브에이전트 포함)에 기준표를 그대로 넣고, 빌드 뒤 대조 스크립트로 기준표를 지켰는지 검증한다', '']
    if ref_asp:
        L += ['### 「레퍼런스대로」로 답한 질문', '', '| 질문 | 레퍼런스 분석 값 | 근거 | 정한 값 |', '|---|---|---|---|']
        for aid in ref_asp:
            s = asp_ans[aid]
            a_ = aspects.get(aid, {})
            val = opt_label(a_, s.get('value')) if s.get('value') is not None else '(기준표에서 정함)'
            L.append(f'| {tcell(a_.get("text", aid))} | {tcell(val)} | {tcell(s.get("reason") or "")} | |')  # 값도 표 칸 처리(R17 코덱스 4)
        L.append('')
    return L


def recommend_section(ans):
    """「대화 추천」 절(1.4.0) — 추천과 최종 답의 차이. 바꾼 칸은 다음 추천이 배우도록 recommend.py record 로 기록한다."""
    rc = ans.get('recommend')
    if not isinstance(rc, dict) or not rc.get('items'):
        return []
    st = rc.get('stats') or {}
    n = st.get('recommended') or 0
    L = ['## 대화 추천 (스킬 3.0 — 추천이 골라진 채로 시작한 인터뷰)', '',
         f"- 추천 {n}칸 중 그대로 {st.get('kept', 0)} · 바꿈 {st.get('changed', 0)} · 지움 {st.get('cleared', 0)}"
         + (f" · 숨음 {st.get('hidden')}" if st.get('hidden') else '')
         + (f" → 적중률 {round(100 * st.get('kept', 0) / n)}%" if n else '')
         + (f" · 대화 요약 `{rc.get('summary')}`" if rc.get('summary') else ''),
         '- 기록: `python3 -I <skill>/scripts/recommend.py record materials/인터뷰/01_제작인터뷰_답변.json` (한 번만 — 두 번 하면 막는다)', '']
    ch = [x for x in rc['items'] if x.get('outcome') in ('changed', 'cleared')]
    if ch:
        L += ['| 칸 | 추천 | 최종 | 추천 이유 |', '|---|---|---|---|']
        for x in ch:
            fin = '(비움)' if x.get('outcome') == 'cleared' else json.dumps(x.get('final'), ensure_ascii=False)
            L.append(f"| `{tcell(x.get('key'))}` | {tcell(json.dumps(x.get('recommended'), ensure_ascii=False))} | {tcell(fin)} | {tcell(x.get('reason') or '')} |")  # 모든 칸 표 칸 처리(R18 코덱스 4)
        L.append('')
    return L


def target_label(target, dims, aspects, pq):
    if target == 'base':
        return '기본 양식'
    kind, _, tid = target.partition(':')
    if kind == 'dim':
        d = next((x for x in dims['dimensions'] if x['id'] == tid), None)
        return f'차원 · {d["name"] if d else tid}'
    if kind == 'aspect':
        return f'취향 · {aspects.get(tid, {}).get("text", tid)}'
    if kind == 'pq':
        return f'이번 자료 · {pq.get(tid, {}).get("text", tid)}'
    if kind == 'item':
        return f'항목 · {tid}'
    return target


def main(argv):
    a, topics = {}, []
    i = 0
    while i < len(argv):
        if argv[i] == '--topic':
            topics.append(argv[i + 1]); i += 2
        elif argv[i] in ('--lecture', '--answers', '--out'):
            a[argv[i][2:]] = argv[i + 1]; i += 2
        else:
            print(__doc__, file=sys.stderr); return 2
    if not a.get('lecture') or not a.get('answers'):
        print(__doc__, file=sys.stderr); return 2
    import upgrade_store as UP
    import structure as SX
    import structure_edits as SE
    dims, _o = UP.migrate_dims(json.loads(ST.path('dimensions.json').read_text(encoding='utf-8')))
    qs, _o = UP.migrate_qs(json.loads(ST.path('questions.json').read_text(encoding='utf-8')))
    dims, qs, _n, _p = SE.with_pending(dims, qs)  # 반영 대기 구조 편집도 인터뷰 페이지와 같게 적용
    prefs = json.loads(ST.path('preferences.json').read_text(encoding='utf-8'))
    try:
        ans = json.loads(pathlib.Path(a['answers']).read_text(encoding='utf-8-sig'))  # BOM(PowerShell 5.1) 도 읽는다
    except (ValueError, OSError) as e:
        print(f'멈춤: 답변 JSON 을 읽지 못했습니다: {a["answers"]} ({e})', file=sys.stderr)
        return 1
    if not isinstance(ans, dict):
        print(f'멈춤: 답변 JSON 은 객체여야 합니다: {a["answers"]}', file=sys.stderr)
        return 1
    aspects = {x['id']: x for x in qs['aspects']}
    pq = {x['id']: x for x in qs.get('project_questions', [])}
    name = lecture_name(a['lecture'])
    out = pathlib.Path(a.get('out') or REPO / a['lecture'] / 'materials' / '00_제작계획.md')
    # 준비 완료 점검표(1.7.0): 받은 자료가 있으면 점검표가 통과하고 사용자가 확인한 뒤에만 계획을 만든다. 통과하지 못하면 아무것도 쓰지 않는다
    if ans.get('stage') == 'references':  # 「레퍼런스만 먼저 보내기」 — 계획이 아니라 분석 단계(스킬 3.1-0의 2)
        print('멈춤: 「레퍼런스만 먼저 보내기」 답으로는 계획 문서를 만들지 않습니다. 레퍼런스를 끝까지 분석해 준비 완료 점검표 · '
              '기준표 · 채움 답(00_레퍼런스_채움.json)을 만들고 build_interview.py --prefill 로 다시 만든 인터뷰의 제출 답으로 실행합니다(스킬 3.1-0).', file=sys.stderr)
        return 1
    import check_ready as CR
    others = [o for o in CR.answer_files(REPO / a['lecture']) if o.resolve() != pathlib.Path(a['answers']).resolve()]
    others_ok, others_bad = CR.load_answers(others)
    if others_bad:  # 읽지 못한 답에 받은 자료가 있는지 알 수 없다 — check_ready 명령과 같이 멈춘다(R05)
        print('멈춤: 인터뷰 폴더의 답 파일을 읽지 못했습니다(받은 자료가 있는지 알 수 없음) — 고친 뒤 다시 실행합니다: ' + ' · '.join(str(f) for f in others_bad), file=sys.stderr)
        return 1
    ready_ok, ready_notes, ready_doc = CR.gate(REPO / a['lecture'], [ans] + others_ok)  # check_ready 명령과 같은 범위(R04)
    if not ready_ok:
        print('멈춤: 준비 완료 점검표 — 받은 자료를 다 읽고 정리 · 분석한 뒤에 시작합니다(스킬 3.0의 0-1). 계획 문서를 쓰지 않았습니다.', file=sys.stderr)
        for n in ready_notes:
            print(n, file=sys.stderr)
        return 1
    for n in ready_notes:
        print(n)
    today = datetime.date.today().isoformat()
    # 숨은 질문·선택지의 답은 뺀다(인터뷰 페이지의 cleanAnswers 와 같은 규칙)
    old_fmt = (ans.get('dimensions') or {}).get('format') if isinstance((ans.get('dimensions') or {}).get('format'), str) else (ans.get('dimensions') or {}).get('format_was')  # 옛 한 값 형식(옮기면 사라지는 PDF · A4 인쇄)을 기억 — HTML 로 바꾸지 않고 다시 고르게(R26 코덱스 3)
    dv, ans['aspects'], ans['project'] = SX.clean_answers(dims, qs, dict(ans, dimensions=UP.migrate_answers_dims(ans.get('dimensions') or {})))
    # 질문별 기타 의견('dim:<id>'·'pq:<id>') — 숨은 질문의 의견은 뺀다
    _dby = {d['id']: d for d in dims.get('dimensions', [])}
    _pqby = {q['id']: q for q in qs.get('project_questions', [])}
    opinions = {}
    for k, v in (ans.get('opinions') or {}).items():
        kind, _, i = k.partition(':')
        if not str(v or '').strip():
            continue
        if kind == 'dim' and i in _dby and not SX.dim_shown(_dby[i], dv, dims.get('screens', [])):
            continue
        if kind == 'pq' and i in _pqby and not SX.when_ok(_pqby[i], dv):
            continue
        opinions[k] = ' '.join(str(v).split())

    # 적용 취향 계산
    matches = project_matches(dv, a['lecture'], prefs, topics)

    refs = ans.get('refs') or {}
    L = [BEGIN, f'_생성: {today} · 답변: `{pathlib.Path(a["answers"]).name}` · spec: `{ans.get("spec_id", "")}` · 경로: {ans.get("client", "")}_', '']
    bp = ans.get('base_project')
    if bp:
        src = f'knowledge/projects/{bp.get("id")}.json' if bp.get('kind') == 'project' else bp.get('id', '')
        L += ['## 기본 양식 (사용자가 인터뷰에서 끌어다 놓은 지난 프로젝트)', '',
              f'- **{bp.get("title", bp.get("id"))}** (`{src}`) — 차원 {bp.get("dims_set", "?")}개 · 취향 {bp.get("aspects_set", "?")}개를 이 기록대로 맞춤 ({str(bp.get("applied_at", ""))[:10]})',
              '- 뜻: 사용자는 이 프로젝트의 설정을 **기본 셋팅**으로 원한다. 그 기록의 차원 값·적용 항목·결정·결과를 출발점으로 삼고, 아래 표에서 달라진 답만 차이로 다룬다. 추측으로 바꾸지 않는다.', '']
    if ready_doc is not None:
        L += CR.summary_lines(ready_doc, 'materials/' + CR.READY_REL[1])
    import workpacks as WP
    common_labels = dict((key, label) for key, label, _ in WP.WS.BANDS)
    if any(ans.get(k) for k in ('reader', 'audience_band', 'delivery_other')):
        L += ['## 프로젝트 공통 독자와 전달 방식', '']
        for value in (ans.get('reader'), common_labels.get(ans.get('audience_band')), ans.get('delivery_other')):
            if value:
                L.append('- ' + value)
        L.append('')
    if ans.get('document_styles'):
        L += ['## 문서별 양식', '']
        try:
            rows = WP.WS.document_rows(ans['document_styles'])
            project_style = WP.WS.project_selection(dict(ans, dimensions=dv), qs, matches)
            for row in rows:
                name = str(row.get('document') or '').strip()
                if not name:
                    raise ValueError('문서별 양식을 적용할 문서 이름을 입력하세요')
                effective = WP.WS.merge_document_selection(project_style, row)
                selection, _ = WP.describe_document(effective, dims, qs)
                fields = [effective['reader'], *effective['style_context'].values(), *selection]
                L.append(f'- **{name}** — ' + ' · '.join(v for v in fields if v))
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        L.append('')
    wp_lines = WP.plan_lines(REPO / a['lecture'])
    if wp_lines:
        L += wp_lines[1:] + ['']
    L += reference_section(ans, ans.get('aspects') or {}, opinions, aspects, dims)
    L += recommend_section(ans)
    tp = ans.get('templates') or {}  # 1.9.0 기존 템플릿 활용 — 저장소에 넣을 것 · 이번에 쓸 것 → templates.py
    if tp.get('added') or tp.get('use'):
        L += ['## 기존 템플릿 활용 (스킬 3.1-0b)', '']
        if tp.get('added'):
            L.append(f'- 저장소에 새로 넣을 것 {len(tp["added"])}개: ' + ' · '.join(f'{x.get("name") or x.get("url")}({x.get("kind")}' + (f', 파일 {len(x["files"])}' if x.get('files') else '') + ')' for x in tp['added']))
        for i, u in enumerate(tp.get('use') or [], 1):
            L.append(f'- 사용할 템플릿 {i}: {u.get("url") or u.get("ref") or "(파일)"}' + (f' · 파일 {", ".join(f["name"] for f in u["files"])}' if u.get('files') else '') + f' · 가져올 것 {", ".join(u.get("follow") or ["all"])}' + (f' — {u["note"]}' if u.get('note') else ''))
        L += [f'- 추천 양식 {tp.get("count") or 10}개 · 쪽 구성 `{tp.get("roles_key") or "slides"}`' + (f' + 더할 쪽 {", ".join(tp["extra_roles"])}' if tp.get('extra_roles') else ''),
              f'- [ ] `templates.py ingest --answers {pathlib.Path(a["answers"]).name}` → `templates.py prepare --lecture <작업폴더> --answers …` → 분석 노트를 처음부터 끝까지 → 장점 대조표 → 조합 설계 브리프 확인 → `build_template.py` 로 추천 양식', '']
        if ans.get('template_files_missing'):
            L += [f'- ⚠ 답 JSON 에 파일이 없음: {", ".join(ans["template_files_missing"])} — 사용자에게 파일을 다시 받기', '']
    import check_store as CS  # 1.9.0: 함께 못 고르는 답(인터록) — 지난 답 · 추천 · 기본 양식으로 들어온 충돌도 여기서 잡는다
    clash = CS.answer_clashes(dims, qs, dv, ans.get('aspects') or {}, ans.get('project') or {})
    if clash:
        def lab(name, v):
            for src in (dims.get('dimensions', []), qs.get('aspects', []), qs.get('project_questions', [])):
                for x in src:
                    if (x.get('name') or x.get('text') or x['id']) == name:
                        for o in x.get('values') or x.get('options') or []:
                            if o.get('id') == v:
                                return o.get('label', v)
            return v
        L += ['## ⚠ 함께 못 고르는 답 — 사용자 확인 필요', '',
              '- 아래 답은 질문의 인터록 규칙(함께 고를 수 없는 선택지)에 걸린다. 제작 전에 어느 쪽인지 사용자에게 묻고, 이 표를 지운 뒤 계획을 다시 만든다.', '']
        L += [f'- [ ] {n}: ' + ' ↔ '.join(f'「{lab(n, x)}」' for x in g) for n, g in clash] + ['']
    cross = CS.cross_clashes(qs, ans.get('aspects') or {})
    if cross:
        L += ['## ⚠ 다른 질문과 어긋난 답 — 사용자 확인 필요', ''] + [f'- [ ] {n}' for n in cross] + ['']
    other_op = {k: v for k, v in opinions.items() if not re.match(r'^(dim|pq|aspect):', k)}  # 기존 템플릿 활용 · 레퍼런스 카드 등의 기타 의견(R04 클로드 6 · 코덱스 15)
    if other_op:
        L += ['## 그 밖의 기타 의견 (질문 카드마다)', ''] + [f'- `{k}`: {v}' for k, v in sorted(other_op.items())] + ['']
    L += ['## 사양 (차원 값 — 인터뷰 1부)', '', '| 차원 | 값 | 참고·기타 의견 |', '|---|---|---|']
    for d in dims['dimensions']:
        v = dv.get(d['id'])
        if v in (None, '', []) and not opinions.get('dim:' + d['id']):
            continue
        txt = label_dim(dims, d['id'], v) if v not in (None, '', []) else '(답 없음)'
        if dv.get(d['id'] + '_other'):
            txt += f' (기타: {dv[d["id"] + "_other"]})'
        if dv.get(d['id'] + '_primary'):
            txt += f' — 주 대상: {label_dim(dims, d["id"], dv[d["id"] + "_primary"])}'
        op = opinions.get('dim:' + d['id'])
        cell = ' · '.join(x for x in (ref_text(refs.get('dim:' + d['id'])), ('의견: ' + op.replace('|', '¦')) if op else '') if x)
        L.append(f'| {tcell(d["name"])} | {tcell(txt)} | {tcell(cell)} |')
    L += ['', '## 실행 모드 (스킬 2절)', '', '- ' + (label_dim(dims, "exec_mode", dv["exec_mode"]) if dv.get("exec_mode") else '현재 세션에서 확인')
          + (f' · 함께 쓸 에이전트: {label_dim(dims, "other_agents", dv.get("other_agents"))}' if dv.get('other_agents') else '')]
    editor = dv.get('html_editor')  # 1.14.0: 편집 화면(편집 양식)을 넣기로 했으면 발표자료 양식 키트로 만드는 순서를 붙인다
    if editor in ('editor', 'present_only'):
        mods = dv.get('html_editor_mods') or []
        mods = [m for m in (mods if isinstance(mods, list) else [mods]) if m and m != 'all']
        mod_arg = '' if editor == 'present_only' else ('' if not mods or dv.get('html_editor_mods') in ('all', ['all']) else ' --mods=' + ','.join(mods))
        L += ['', '## 편집 화면 — 발표자료 양식 키트(ArtworkOffice-deck-kit)로 만든다', '',
              '- 시작: `python -X utf8 -I .claude/skills/ArtworkOffice-deck-kit/editor/new_deck.py <작업폴더>/slides/src` (견본 덱을 복사 — 쪽 문법은 키트 SKILL.md)',
              f'- 조립: `python -X utf8 -I .claude/skills/ArtworkOffice-deck-kit/editor/build_deck.py <작업폴더>/slides/src{mod_arg}`',
              '- 발표용: 화면의 「발표용 최종 변환」 단추, 또는 `editor/tools/present_only.py <편집본.html> <발표용.html>`',
              '- 레퍼런스 PPT 를 양식으로 옮길 때: 키트 SKILL.md ① 순서(장 그림 → XML 값 → 16:9 규칙 → 배경부터 레이어 → 나란히 견주기 · 대조표 → 다른 눈의 검증 → 판단 기록)',
              '- 확인: `editor/kit_selftest.py` 통과 · `editor/tools/check_deck.mjs`(쪽마다 넘친 글 · 360 · 768 · 1280px) · 쪽 그림을 직접 본다'
              + (' · 발표용 화면만 — 편집 틀 없이 발표용 파일을 최종본으로 둔다' if editor == 'present_only' else '')]
    # 환경 점검
    L += ['', '## 환경 점검 (스킬 1절 ③ — 이 세션에서 실행)', '']
    try:
        # 자식도 UTF-8 로 쓰게 하고(-X utf8) 바이트로 받아 직접 푼다. text=True 로 받으면 Windows 에서 자식의 CP949 출력을
        # UTF-8 로 읽다가 읽기 스레드가 UnicodeDecodeError 를 내고 stdout 이 None 이 되어 'NoneType … strip' 으로 실패했다(1.3.0 에서 고침)
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', str(HERE / 'check_env.py')], capture_output=True, timeout=60)
        env_out = (r.stdout or b'').decode('utf-8', 'replace').strip()
        L += env_out.splitlines() if env_out else [f'(check_env.py 출력 없음 — 종료 코드 {r.returncode}: {(r.stderr or b"").decode("utf-8", "replace").strip()[:200]})']
    except Exception as e:  # noqa: BLE001
        L.append(f'(check_env.py 실행 실패: {e})')
    L.append('- PC 점검 결과(check_env.ps1)는 사용자가 붙여 넣으면 여기에 추가한다. 커넥터(Higgsfield·Figma) 확인 결과: (적을 것)')
    # 적용 취향
    L += ['', '## 적용 취향 (인터뷰 2부 — 「처음 시도」와 「갱신 후보」는 아래 표시)', '', '| 항목 | 이번 선택 | 값 | 근거 항목 | 비고 | 참고 |', '|---|---|---|---|---|---|']
    asp_ans = ans.get('aspects') or {}
    seen = set()
    cat_of = {sid: c for c in qs.get('categories', []) for sid in (c.get('subs') or {})}

    def shown(aid):  # 지금 답에서 숨은 질문 · 숨은 묶음의 학습값은 계획에 되살리지 않는다(교차 검토 R04 코덱스 14)
        a_ = aspects.get(aid)
        if not a_:
            return True
        c = cat_of.get(a_.get('sub'))
        return SX.asp_shown(a_, dv) and (c is None or SX.when_ok(c, dv))

    def live(a_, v):
        return live_value(a_, v, dv, SX)
    for aid, r in sorted(matches.items()):
        if not shown(aid):
            seen.add(aid)
            continue
        a_ = aspects.get(aid, {})
        s = asp_ans.get(aid)
        seen.add(aid)
        rt = ref_text(refs.get('aspect:' + aid))
        if s and s.get('choice'):
            # 「그대로」도 제출한 값(숨은 선택지를 뺀 값)을 먼저 — 학습값으로 되살리지 않는다(교차 검토 R03 코덱스 18)
            val = answer_value(s, a_, r['value'], dv, SX)
            if s.get('choice') == 'ref':
                val = s.get('value') if s.get('value') is not None else '(레퍼런스 기준표에서 정함)'
            note = ('⭐항상 바꾸기 → 갱신 후보' if s.get('always') else '') + (f' 메모: {tcell(s["note"])}' if s.get('note') else '') + (f' (출처: {s["from"]})' if s.get('from') else '') + (f' 레퍼런스: {tcell(s["reason"])}' if s.get('reason') else '')
            L.append(f'| {tcell(a_.get("text", aid))} | {tcell(CHOICE.get(s["choice"], s["choice"]))} | {tcell(M.json.dumps(val, ensure_ascii=False))} | {r["winner"]} | {tcell(note)} | {tcell(rt)} |')
        else:
            memo = f' 메모: {tcell(s["note"])}' if s and s.get('note') else ''  # 답 없이 남은 의견도 계획에(R14 코덱스 5)
            lv = live(a_, r['value'])
            if lv is None:  # 학습값의 선택지가 지금 숨었거나 퇴역 — 기본값으로 되살리지 않는다(R05 코덱스 4)
                L.append(f'| {tcell(a_.get("text", aid))} | (답 없음) | — | {r["winner"]} | 학습값 {tcell(M.json.dumps(r["value"], ensure_ascii=False))} 의 선택지가 지금 없음 — 적용 안 함{memo} | {tcell(rt)} |')
                continue
            flag = '⚠충돌 — 사용자 선택 필요' if r['conflict'] else ('⚠추론 — 확인 전 적용 금지' if r['inferred'] else '기본값 적용')
            L.append(f'| {tcell(a_.get("text", aid))} | (답 없음) | {tcell(M.json.dumps(lv, ensure_ascii=False))} | {r["winner"]} | {tcell(flag + memo)} | {tcell(rt)} |')
    for aid, s in asp_ans.items():
        if aid in seen:
            continue
        if not s.get('choice'):
            if s.get('note') and aid in aspects:  # 답 없이 의견만 남은 칸(R14 코덱스 5)
                L.append(f'| {tcell(aspects[aid].get("text", aid))} | (답 없음) | — | — | 메모: {tcell(s["note"])} | {tcell(ref_text(refs.get("aspect:" + aid)))} |')
            continue
        a_ = aspects.get(aid, {})
        lab = '지난 양식 값 (지금 범위엔 학습 항목 없음)' if s['choice'] == 'keep' else CHOICE.get(s['choice'], s['choice']) + ' (처음 시도)'
        L.append(f'| {tcell(a_.get("text", aid))} | {tcell(lab)} | {tcell(M.json.dumps(s.get("value"), ensure_ascii=False))} | — | {"⭐항상 → 갱신 후보" if s.get("always") else ""}{(" 메모: " + tcell(s["note"])) if s.get("note") else ""}{(" (출처: " + s["from"] + ")") if s.get("from") else ""} | {tcell(ref_text(refs.get("aspect:" + aid)))} |')
    # 선택별 진화 기록 적용 — 답한 값마다 choices.json의 지금 버전 방법
    choices = {}
    cj = ST.path('knowledge/choices.json')
    if cj.exists():
        try:
            choices = json.loads(cj.read_text(encoding='utf-8')).get('choices', {})
        except ValueError:
            choices = {}
    L += ['', '## 선택별 진화 기록 적용 (knowledge/choices.json — 같은 선택이라도 지금 버전의 방법으로 만든다)', '']
    used = []
    for aid, s in asp_ans.items():
        if not s.get('choice') or s.get('choice') == 'skip' or (s.get('choice') == 'ref' and s.get('value') is None):
            continue  # 제외 · 아직 기준표로 정하지 않은 「레퍼런스대로」는 방법을 붙이지 않는다
        val = answer_value(s, aspects.get(aid, {}), (matches.get(aid) or {}).get('value'), dv, SX)  # 표와 같은 규칙 — 숨은 학습값(R06 코덱스 1) · 비운 새 답(R07 코덱스 3)에 방법을 붙이지 않음
        if val is None:
            continue
        for oid in (val if isinstance(val, list) else [val]):
            c = choices.get(f'{aid}|{oid}')
            if not c:
                continue
            a_ = aspects.get(aid, {})
            lab = next((o['label'] for o in a_.get('options', []) if o['id'] == oid), oid)
            used.append(f'- **{a_.get("text", aid)} = {lab}** · v{c.get("version")} ({c.get("updated")}; 배운 곳 {", ".join(c.get("learned_from", []))})')
            used += [f'  - 방법: {h}' for h in c.get('how', [])]
            used += [f'  - 점검: {h}' for h in c.get('checks', [])]
            ex = c.get('examples') or {}
            if ex.get('liked'):
                used.append('  - 좋았던 예: ' + ' / '.join(ex['liked']))
    L += used or ['- (답한 선택지에 아직 진화 기록이 없음 — 마무리 때 이번 방법을 기록하면 다음부터 여기에 나온다)']
    # 참고로 넣은 것 전체 + 새 레퍼런스 메모
    L += ['', '## 참고로 넣은 것 (인터뷰에서 끌어다 넣은 지난 내역·레퍼런스 — 제작 때 그 예시를 본다)', '']
    L += [f'- {target_label(t, dims, aspects, pq)}: {ref_text(rs)}' for t, rs in refs.items() if rs] or ['- (없음)']
    L += ['', '## 새 레퍼런스 메모 (인터뷰 서랍 「새 메모」 — 마무리(6절) 때 서랍에 등록)', '']
    L += [f'- {n.get("text", "")}' + (f' — {n["url"]}' if n.get('url') else '') for n in (ans.get('new_refs') or [])] or ['- (없음)']
    cand = [(aid, s) for aid, s in asp_ans.items() if s.get('choice') not in (None, '') and (s.get('always') or s.get('choice') in ('change', 'new'))]  # 답 없는 「항상」은 후보가 아님(R13 코덱스 3)
    L += ['', '## 취향 갱신 후보 (스킬 6절에서 판정 — 지금은 반영하지 않음)', '']
    L += [f'- {aspects.get(aid, {}).get("text", aid)}: {CHOICE.get(s.get("choice"), s.get("choice"))} → {M.json.dumps(s.get("value"), ensure_ascii=False)}'
          + (' (항상)' if s.get('always') else '') + (f' — {tcell(s["note"])}' if s.get('note') else '') for aid, s in cand] or ['- (없음)']
    # 프로젝트 사항
    pr = ans.get('project') or {}
    L += ['', '## 이번 자료에 대해 (인터뷰 3부 — 프로젝트별 결정)', '']
    for qid, q in pq.items():
        v = pr.get(qid)
        if v in (None, '', []):
            if opinions.get('pq:' + qid):  # 답은 안 골랐어도 쓴 기타 의견은 계획에 올린다(R05 코덱스 5 · 클로드 2)
                L.append(f'- {q["text"]}: (답 없음) (기타 의견: {opinions["pq:" + qid]})')
            continue
        if q.get('options'):
            lab = {o['id']: o['label'] for o in q['options']}
            v = ', '.join(lab.get(x, x) for x in v) if isinstance(v, list) else lab.get(v, v)
        L.append(f'- {q["text"]}: {v}' + (f' (기타 의견: {opinions["pq:" + qid]})' if opinions.get('pq:' + qid) else ''))
    rp = pr.get('review_plan') or ['structure', 'first', 'mid', 'final']
    lab = {o['id']: o['label'] for o in pq.get('review_plan', {}).get('options', [])}
    # 검토 페이지(👍/👎 양식)는 여럿 중 고를 때만 만든다 — 검토 의견은 대화 · 화면 캡처로 오는 일이 많다(스킬 4절 3, 1.4.2)
    L += ['', '## 검토 일정 (스킬 4절)', ''] + [f'- [ ] {lab.get(x, x)} — 결과물을 내놓고 의견 받기(여럿 중 고를 때만 검토 페이지 materials/인터뷰/03_검토_v?.html)' for x in rp]
    dv2 = dv
    ff = [x for x in (dv2.get('file_format') or []) if x != 'other'] if isinstance(dv2.get('file_format'), list) else ([dv2['file_format']] if dv2.get('file_format') else [])
    if not ff:  # 옛 형식 값(문자열)만 바꿔 읽는다 — 목록 · 「기타」만 고른 답은 HTML 로 바꾸지 않음(R24 코덱스 2)
        fv = dv2.get('format')
        lost = isinstance(old_fmt, str) and old_fmt in ('pdf', 'print_a4') and not dv2.get('file_format')
        ff = [EXT[fv]] if isinstance(fv, str) and fv in EXT else ([] if (dv2.get('file_format') or fv or lost) else ['html'])
        if lost:
            L.append(f'- ⚠ 옛 답의 형식 「{old_fmt}」은 지금 파일 형식 질문에 없는 값입니다 — 인터뷰에서 파일 형식을 다시 고르세요(HTML 로 바꿔 만들지 않음)')  # 옛 형식 id 일 때만 바꿈 — 「기타」 · 새 선택지를 HTML 로 바꾸지 않음(R25 코덱스 3)
    FEXT = {'html': 'html', 'pptx': 'pptx', 'docx': 'docx', 'hwpx': 'hwpx', 'xlsx': 'xlsx', 'mp4': 'mp4', 'audio': 'mp3'}
    fdim = next((x for x in dims.get('dimensions', []) if x['id'] == 'format'), {})
    chosen = dv2.get('format') if isinstance(dv2.get('format'), list) else ([dv2['format']] if dv2.get('format') else [])

    assign = CS.lock_assign(fdim, chosen, dv2) if fdim.get('one_unless_many') and chosen else None  # 1.9.0: 크기를 형식마다 하나씩 짝지음

    def size_for(fmt):  # 그 파일 형식에 맞는 크기·비율 답
        out = []
        for v in fdim.get('values', []):
            if v['id'] not in chosen:
                continue
            if assign is not None and assign.get(v['id']) != fmt:
                continue
            w = v.get('when') or {}
            groups = w if isinstance(w, list) else [w]
            if v['id'] == 'other' or any(fmt in (g.get('file_format') or [fmt]) for g in groups):
                out.append(v['label'] + (f" ({dv2.get('format_other')})" if v['id'] == 'other' and dv2.get('format_other') else ''))
        return ', '.join(out)
    L += ['', '## 산출물 — 파일형식마다 하나씩 (같은 내용을 확장자만 달리 동시에 만든다)', '']
    if len(ff) > 1:
        L.append(f'- 파일형식 {len(ff)}개: 내용·구성·문구는 하나로 정하고, 형식마다 같은 내용으로 만든다. 한 형식에서 고친 내용은 나머지 형식에도 똑같이 반영한다.')
    if dv2.get('file_format_other'):
        L.append(f'- 기타 형식: {dv2["file_format_other"]}')
    L += [f'- `{name}_01_<주제>.{FEXT.get(x, x)}`' + (' (공유본은 단일 파일 — 그림 · 영상을 파일 안에)' if x == 'html' else '') + (f' — 크기·비율: {size_for(x)}' if size_for(x) else '') for x in ff]
    if 'html' in ff:
        if dv2.get('pdf_export') == 'with':
            L.append(f'- `{name}_01_<주제>.pdf` — HTML의 PDF 변환본(장면마다 한 쪽). 만드는 법은 프로젝트 규칙(데이터 폴더 PROJECT.md 「PDF 변환」 — 없으면 브라우저 인쇄로 PDF 저장)')
        else:
            L.append('- PDF 변환본: 필요할 때 만든다(HTML은 언제든 PDF로 바꿀 수 있다 — 프로젝트 규칙에 방법이 없으면 브라우저 인쇄로 PDF 저장)')
    if any(x in ('pptx', 'docx', 'hwpx', 'xlsx') for x in ff):
        L.append('- HTML이 아닌 형식의 PDF: 프로젝트 규칙에 정한 방법을 따른다(없으면 그 프로그램의 PDF 저장 · 내보내기를 쓰거나 사용자에게 묻는다)')
    L += ['', '파일 이름은 확정 뒤 이름 검사로 확인한다(프로젝트 규칙에 검사 명령이 있으면 그것으로, 없으면 이름만 보고 무슨 결과물인지 알 수 있는지 직접 확인).', END]
    block = '\n'.join(L)
    if out.exists():
        s = out.read_text(encoding='utf-8')
        # 표시는 한 줄 전체일 때만 표시다. 본문 글 속 같은 글자를 표시로 보면 그 자리부터 블록 끝까지 덮어쓴다(1.4.2)
        b, e = mark_lines(s, BEGIN), mark_lines(s, END)
        if not b and not e:
            ob, oe = mark_lines(s, OLD_MARKS[0]), mark_lines(s, OLD_MARKS[1])
            if len(ob) == 1 and len(oe) == 1 and ob[0].start() < oe[0].start():
                s = s[:ob[0].start()] + BEGIN + s[ob[0].end():oe[0].start()] + END + s[oe[0].end():]
                b, e = mark_lines(s, BEGIN), mark_lines(s, END)
            elif ob or oe:
                b, e = ob, oe  # 예전 표식이 한 쌍이 아니면 아래에서 멈춘다
        if len(b) == 1 and len(e) == 1 and b[0].start() < e[0].start():
            s = s[:b[0].start()] + block + s[e[0].end():]
        elif not b and not e:
            s = s.rstrip('\n') + '\n\n' + block + '\n'
        else:
            print(f'멈춤: {out} 의 표시 블록 줄이 시작 {len(b)}개 · 끝 {len(e)}개입니다(시작 1 · 끝 1, 시작이 앞이어야 함). '
                  '문서를 고치지 않았습니다 — 표시 줄을 확인한 뒤 다시 실행하세요.', file=sys.stderr)
            return 1
        out.write_bytes(s.encode('utf-8'))  # 줄바꿈을 LF 로 고정: Windows 에서 만들어도 클라우드와 같은 파일이 된다
        print('갱신:', out)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        s = (f'# 제작 계획 — {name}\n\n이 문서는 스킬 `ArtworkOffice-taste-loop`(SKILL.md)의 계획 문서다. 표시 블록 안은 `answers_to_plan.py`가 다시 만들고, 그 밖의 절은 손으로 채운다.\n\n'
             + block + '\n' + MANUAL_SECTIONS)
        out.write_bytes(s.encode('utf-8'))
        print('생성:', out)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
