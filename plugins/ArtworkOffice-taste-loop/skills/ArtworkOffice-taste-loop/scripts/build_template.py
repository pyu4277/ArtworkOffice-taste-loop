#!/usr/bin/env python3
"""추천 양식 만들기 — 사양 JSON 하나 → 단일 HTML 하나 (기존 템플릿 활용, 엔진 1.9.0, 스킬 3.1-0b).

틀: <skill>/template_kit/kit.html (모든 양식이 같은 바꾸기 창 — 설정 목록은 그 안의 #controls)
사양(JSON):
  id · name · about(이 조합의 근거 — 어느 템플릿의 무엇을 가져왔나)
  palettes: [{name, p 주, s 보조, a 강조, bg 바탕, sf 면, tx 글자, mu 흐린 글자, ln 선}]  — 2벌 이상(#rrggbb)
  defaults: {palette: 번호, <설정 키>: 값 …}   — 키와 값은 #controls 안의 것만(--controls 로 목록)
  content: {title, subtitle, org, presenter, date, project, sections[]}
  extra_pages: [{title, type: bullets|image|table|chart|gantt, items[], caption, note, keymsg}]  — 쪽 구성에 더한 쪽(선택)
  services: [[이름, https 주소], …] (선택 — 바꾸기 창의 「서비스」)

사용법:
  python3 build_template.py <사양.json> --out <양식.html>
  python3 build_template.py --check <사양.json>        만들지 않고 검사만
  python3 build_template.py --set <사양들> --out-dir <폴더> [--min-diff 4] [--partial]
                                                        추천 양식 묶음(양식마다 따로 파일 + 00_추천양식_모음.html) — trade(「설정=값」 짝) · 큰 갈래 차이 · 고른 규칙의 포기한 쪽 검사
  python3 build_template.py --suggest [개수] [--axes k,…] 규칙에 맞고 규칙 두 쪽을 담는 서로 먼 조합
  python3 build_template.py --controls                  쓸 수 있는 설정 목록
  python3 build_template.py selftest
"""
import html
import urllib.parse
import hashlib
import json
import pathlib
import re
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
KIT = HERE.parent / 'template_kit' / 'kit.html'
COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')
EXTRA_TYPES = ('bullets', 'image', 'table', 'chart', 'gantt')
TEXT_MAX = {'text': 200, 'area': 2000}  # 틀 okVal 이 자르는 길이


def kit_text():
    return KIT.read_text(encoding='utf-8')


def controls(text=None):
    m = re.search(r'<script id="controls" type="application/json">(.*?)</script>', text or kit_text(), re.S)
    return json.loads(m.group(1))


def check(spec, CT=None):
    CT = CT or controls()
    by = {c['k']: c for c in CT['controls']}
    errs = []
    if not isinstance(spec, dict):
        return ['사양은 JSON 객체']
    if not spec.get('id') or not spec.get('name'):
        errs.append('id · name 이 있어야 함')
    pal = spec.get('palettes') or []
    if not isinstance(pal, list) or len(pal) < 2:
        errs.append('palettes 는 2벌 이상(색 조합을 바꿔 볼 수 있어야 함)')
        pal = pal if isinstance(pal, list) else []
    for i, p in enumerate(pal):
        for k in ('p', 's', 'a', 'bg', 'sf', 'tx'):
            if not COLOR.match(str((p or {}).get(k, ''))):
                errs.append(f'palettes[{i}].{k} 는 #rrggbb')
    d = spec.get('defaults') or {}
    for k, v in d.items():
        if k == 'palette':
            if not (isinstance(v, int) and 0 <= v < len(pal)):
                errs.append('defaults.palette 는 palettes 의 번호')
            continue
        c = by.get(k)
        if not c:
            errs.append(f'defaults.{k}: 틀에 없는 설정 — build_template.py --controls')
            continue
        ok = {o[0] for o in c.get('o', [])}
        if c['t'] == 'sel' and v not in ok:
            errs.append(f'defaults.{k}: {v!r} 는 틀에 없음 — {sorted(ok)}')
        elif c['t'] == 'chk' and (not isinstance(v, list) or any(x not in ok for x in v)):
            errs.append(f'defaults.{k}: 목록이고 값은 {sorted(ok)} 안에서')
        elif c['t'] in ('text', 'area') and not (isinstance(v, str) and len(v) <= TEXT_MAX[c['t']]):  # 틀(okVal)이 자르는 길이와 같게(R06 코덱스 8)
            errs.append(f'defaults.{k}: {TEXT_MAX[c["t"]]}자 이하의 글')
        elif c['t'] not in ('sel', 'chk', 'text', 'area'):
            errs.append(f'defaults.{k}: 이 도구가 모르는 설정 꼴 {c["t"]!r}')
    c = spec.get('content') or {}
    if not str(c.get('project') or '').strip():
        print('알림: content.project — 프로젝트 이름이 없으면 폴더를 옮겨 다시 만들 때 저장된 설정을 이어받지 않음', file=sys.stderr)
    if c.get('sections') is not None and not (isinstance(c['sections'], list) and c['sections']):
        errs.append('content.sections 는 비지 않은 목록')
    for i, x in enumerate(spec.get('extra_pages') or []):
        if not isinstance(x, dict) or not str(x.get('title', '')).strip():
            errs.append(f'extra_pages[{i}]: title 이 있는 객체')
        elif x.get('type', 'bullets') not in EXTRA_TYPES:
            errs.append(f'extra_pages[{i}].type 은 {EXTRA_TYPES}')
    for i, s in enumerate(spec.get('services') or []):
        if not (isinstance(s, list) and len(s) == 2 and re.match(r'^https?://', str(s[1]), re.I)):
            errs.append(f'services[{i}]: [이름, https 주소]')
    if not errs:
        errs += [f'함께 못 쓰는 설정({rid}): {why}' for rid, why in rule_violations(effective(spec, CT), CT)]
    return errs


def effective(spec, CT):
    """틀의 기본값 + 사양 defaults → 이 양식의 처음 설정."""
    v = {c['k']: c['d'] for c in CT['controls']}
    v.update({k: x for k, x in (spec.get('defaults') or {}).items() if k != 'palette'})
    return v


def rule_violations(vals, CT):
    """함께 못 쓰는 설정(#controls rules)에 걸린 것 → [(규칙 id, 까닭)]."""
    out = []
    for r in CT.get('rules') or []:
        if all(vals.get(k) in vs for k, vs in r['if'].items()) and any(vals.get(k) in vs for k, vs in r['not'].items()):
            out.append((r['id'], r.get('why', '')))
    return out


# 양식끼리 견줄 큰 갈래 — 배치 · 꼴을 정하는 설정만(글자 크기 · 칸 높이 · 자간 같은 미세 조정은 세지 않는다 — 교차 검토 R04 코덱스 7 · 클로드 3)
MAIN_AXES = ('cover', 'toc', 'section', 'header', 'header_toc', 'title_style', 'keymsg', 'table', 'marks', 'body', 'box',
             'footer', 'pagenum', 'pagenum_pos', 'end', 'mode', 'ratio', 'bg', 'grad')


def axes(CT):
    """양식끼리 견줄 축 — 틀에 있는 큰 갈래(MAIN_AXES)."""
    have = {c['k'] for c in CT['controls'] if c['t'] == 'sel'}
    return [k for k in MAIN_AXES if k in have]


def rule_sides(CT):
    """규칙마다 두 쪽 — ('if', 규칙) 은 그 조건을 고른 양식, ('not', 규칙) 은 조건 때문에 포기되는 값을 고른 양식이 있어야 한다."""
    out = []
    for r in CT.get('rules') or []:
        out.append((r['id'], 'if', lambda v, r=r: all(v.get(k) in vs for k, vs in r['if'].items())))
        out.append((r['id'], 'not', lambda v, r=r: any(v.get(k) in vs for k, vs in r['not'].items())))
    return out


TRADE_RE = re.compile(r'^([a-z0-9_]+)=([^\s—]+)')


def trade_errors(s, e, CT):
    """trade 는 설정=값 짝으로(R05 클로드 8) — takes 는 이 양식이 실제로 고른 값, gives_up 은 틀에 있는 값인데 이 양식이 고르지 않은 값.
    짝 뒤에 「 — 설명」을 붙여도 된다. 글만 있으면 양식의 실제 설정과 대조할 수 없다."""
    by = {c['k']: c for c in CT['controls']}
    t, out = s.get('trade') or {}, []
    if not (isinstance(t.get('takes'), list) and t['takes'] and isinstance(t.get('gives_up'), list) and t['gives_up']):
        return ['trade.takes · trade.gives_up 이 있어야 함 — 이 양식이 가져온 장점과 그 때문에 포기한 것']
    for side in ('takes', 'gives_up'):
        for x in t[side]:
            m = TRADE_RE.match(str(x))
            c = by.get(m.group(1)) if m else None
            if not c or c['t'] != 'sel' or m.group(2) not in [o[0] for o in c['o']]:
                out.append(f'trade.{side} 「{x}」 — 「설정=값」 꼴이어야 함(설정 · 값은 틀에 있는 것, 뒤에 「 — 설명」 가능)')
            elif side == 'takes' and e.get(m.group(1)) != m.group(2):
                out.append(f'trade.takes 「{x}」 — 이 양식의 실제 값은 {m.group(1)}={e.get(m.group(1))}')
            elif side == 'gives_up' and e.get(m.group(1)) == m.group(2):
                out.append(f'trade.gives_up 「{x}」 — 이 양식은 그 값을 고름(포기한 것이 아님)')
    return out


def set_report(specs, CT, min_diff, partial=False):
    """추천 양식 묶음 검사(사용자 R60 — 따로 된 파일 · 서로 겹칠 수 없는 갈래):
    ① 양식마다 trade(takes 가져온 것 · gives_up 포기한 것 — 설정=값 짝)를 적음 ② 양식끼리 큰 갈래가 min_diff 개 이상 다름
    ③ 묶음 안의 어느 양식이 함께 못 쓰는 규칙의 조건 쪽을 골랐으면, 그 때문에 포기되는 값을 고른 양식도 묶음 안에 있음 — 한 양식에 못 담는 갈래를 다른 양식에 나눠 담았는지.
    조건 쪽을 아무도 안 고른 규칙은 이 묶음과 상관없다(모든 규칙의 두 쪽을 억지로 담게 하지 않음 — R05 클로드 8). 규칙이 하나도 묶음에 걸리지 않으면 그것도 알림.
    partial=True 면 ③ 은 알림만(양식 수가 적은 시험 묶음). → (오류, 갈래별 쓰임, 양식별 실제 값, 규칙 알림)"""
    errs, A = [], axes(CT)
    ids = [s.get('id') for s in specs]
    if len(set(ids)) != len(ids):
        errs.append(f'양식 id 가 겹침 {ids}')
    eff = [effective(s, CT) for s in specs]
    for s, e in zip(specs, eff):
        errs += [f'{s.get("id")}: {x}' for x in check(s, CT)]
        if not str((s.get('content') or {}).get('project') or '').strip():
            errs.append(f'{s.get("id")}: content.project — 묶음의 양식에는 프로젝트 이름이 필요함')
        errs += [f'{s.get("id")}: {x}' for x in trade_errors(s, e, CT)]
    for i in range(len(specs)):
        for j in range(i + 1, len(specs)):
            d = sum(1 for k in A if eff[i][k] != eff[j][k])
            if d < min_diff:
                errs.append(f'{ids[i]} 와 {ids[j]} 가 큰 갈래 {d}개만 다름(최소 {min_diff}) — 서로 겹치지 않는 조합으로')
    sides = {}
    for rid, side, f in rule_sides(CT):
        sides.setdefault(rid, {})[side] = any(f(v) for v in eff)
    note = [f'규칙 {rid}: 조건 쪽을 고른 양식은 있는데 그 때문에 포기되는 값을 고른 양식이 없음 — 포기한 갈래를 다른 양식에 담기' for rid, v in sides.items() if v.get('if') and not v.get('not')]
    for s, e in zip(specs, eff):  # 한 양식이 포기한 값은 묶음의 다른 양식이 실제로 고른다 — 버려진 갈래가 묶음 밖으로 사라지지 않게(R60 · R06 클로드)
        for x in (s.get('trade') or {}).get('gives_up') or []:
            m = TRADE_RE.match(str(x))
            if m and len(specs) > 1 and not any(o.get(m.group(1)) == m.group(2) for o2, o in zip(specs, eff) if o2 is not s):
                note.append(f'{s.get("id")}: 포기한 {m.group(1)}={m.group(2)} 을 고른 다른 양식이 묶음에 없음 — 그 갈래를 담은 양식을 더하기')
    if sides and len(specs) > 1 and not any(v.get('if') for v in sides.values()):
        note.append('이 묶음에는 함께 못 쓰는 규칙에 걸리는 양식이 하나도 없음 — 한 양식에 못 담는 갈래를 나눠 담은 묶음이 아님')
    if not partial:
        errs += note
    cover = {}
    for k in A:
        opts = [o[0] for o in next(c for c in CT['controls'] if c['k'] == k)['o']]
        used = sorted({e[k] for e in eff}, key=opts.index)
        cover[k] = {'used': used, 'unused': [o for o in opts if o not in used]}
    return errs, cover, eff, note


def suggest(CT, n=10, keys=None, seed=7):
    """규칙에 맞는 조합 n 개 — 먼저 규칙의 두 쪽을 모두 담고(R60), 그다음 서로 멀게. 같은 조합은 두 번 내지 않고, 모자라면 모자란 만큼만 낸다."""
    import random
    rnd = random.Random(seed)
    keys = keys or axes(CT)
    rk = {k for r in CT.get('rules') or [] for part in (r['if'], r['not']) for k in part}
    by = {c['k']: c for c in CT['controls']}
    vary = [k for k in by if by[k]['t'] == 'sel' and (k in keys or k in rk)]
    base = {c['k']: c['d'] for c in CT['controls']}
    seen, pool = set(), []
    for _ in range(6000):
        v = dict(base)
        for k in vary:
            v[k] = rnd.choice([o[0] for o in by[k]['o']])
        sig = tuple(v[k] for k in vary)
        if sig in seen or rule_violations(v, CT):
            continue
        seen.add(sig)
        pool.append(v)
    sides = rule_sides(CT)
    dist = lambda a, b: sum(1 for k in keys if a[k] != b[k])  # noqa: E731
    picked, left = [], {(rid, s) for rid, s, _ in sides}
    while len(picked) < n and pool:
        def score(v):
            new = sum(1 for rid, s, f in sides if (rid, s) in left and f(v))
            return (new, min((dist(v, p) for p in picked), default=len(keys)))
        best = max(pool, key=score)
        picked.append(best)
        pool.remove(best)
        left -= {(rid, s) for rid, s, f in sides if f(best)}
    return [{k: v[k] for k in vary} for v in picked]


def safe_file(n):
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', str(n)).strip(' .') or '양식'
    return n[:80]


def build_set(paths, out_dir, min_diff=4, partial=False):
    CT = controls()
    specs = [json.loads(pathlib.Path(p).read_text(encoding='utf-8')) for p in paths]
    errs, cover, eff, note = set_report(specs, CT, min_diff, partial)
    if errs:
        raise SystemExit('추천 양식 묶음 오류:\n  ' + '\n  '.join(errs))
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for i, s in enumerate(specs, 1):
        f = out_dir / f'{i:02d}_{safe_file(s.get("name"))}.html'
        build(s, f)
        files.append(f)
    A = axes(CT)
    lab = {c['k']: (c['l'], dict(c['o'])) for c in CT['controls'] if c['t'] == 'sel'}
    rows = ''.join(f'<tr><th>{html.escape(lab[k][0])}</th>' + ''.join(f'<td>{html.escape(lab[k][1].get(e[k], e[k]))}</td>' for e in eff) + '</tr>' for k in A)
    unused = ''.join(f'<li>{html.escape(lab[k][0])}: {html.escape(" · ".join(lab[k][1][o] for o in cover[k]["unused"]))}</li>' for k in A if cover[k]['unused'])
    rules = ''.join(f'<li>{html.escape(r.get("why", r["id"]))}</li>' for r in CT.get('rules') or [])
    head = ''.join(f'<th><a href="{html.escape(urllib.parse.quote(f.name, safe=""))}">{html.escape(s.get("id", ""))} {html.escape(s.get("name", ""))}</a></th>' for s, f in zip(specs, files))
    about = ''.join(f'<li><b>{html.escape(s.get("id", ""))}</b> {html.escape(s.get("about", ""))}<br>가져온 것: {html.escape(" · ".join((s.get("trade") or {}).get("takes", [])))}<br>포기한 것: {html.escape(" · ".join((s.get("trade") or {}).get("gives_up", [])))}</li>' for s in specs)
    index = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>추천 양식 모음</title>'
             '<style>body{font:15px/1.5 system-ui,"Malgun Gothic",sans-serif;margin:16px;color:#1b2430;background:#fff}@media (prefers-color-scheme:dark){body{background:#111827;color:#e5e7eb}}'
             '.box{overflow-x:auto}table{border-collapse:collapse;font-size:14px}th,td{border:1px solid #ccc;padding:4px 8px;white-space:nowrap}thead th{position:sticky;top:0;background:inherit}a{color:inherit}</style></head><body>'
             f'<h1>추천 양식 모음 ({len(specs)}개)</h1><p>양식마다 따로 된 파일입니다. 한 양식에 함께 담을 수 없는 갈래를 서로 다른 양식에 나눠 담았습니다 — 가장 가까운 두 양식도 큰 갈래 {min_diff}개 이상 다릅니다. 이름을 누르면 그 양식이 열립니다.</p>'
             f'<h2>조합의 근거</h2><ul>{about}</ul><h2>갈래 비교</h2><div class="box"><table><thead><tr><th>갈래</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
             f'<h2>함께 못 쓰는 설정 — 양쪽을 서로 다른 양식에 나눠 담음</h2><ul>{rules}</ul>'
             f'<h2>어느 양식에도 쓰지 않은 갈래</h2><ul>{unused or "<li>없음 — 모든 갈래를 어딘가에 썼음</li>"}</ul></body></html>')
    (out_dir / '00_추천양식_모음.html').write_bytes(index.encode('utf-8'))  # write_text(newline=) 은 3.10 부터 — 3.8 · 3.9 에서도(R30 코덱스 1)
    return files, cover, note


def storage_path(folder):
    resolved = folder.resolve()
    try:
        if resolved.samefile(str(resolved).swapcase()):
            return str(resolved).casefold()
    except OSError:
        pass
    return str(resolved)


def build(spec, out):
    errs = check(spec)
    if errs:
        raise SystemExit('사양 오류:\n  ' + '\n  '.join(errs))
    text = kit_text()
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    spec = {k: v for k, v in spec.items() if k not in ('storage_hash', 'storage_legacy_keys')}
    legacy_spec = {k: v for k, v in spec.items() if k != 'storage_namespace'}
    spec['storage_hash'] = hashlib.sha256(json.dumps(legacy_spec, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()[:16]
    # Bundle and project identity stay independent of editable description/defaults.
    identity = [storage_path(out.parent), str((spec.get('content') or {}).get('project') or '')]
    # Original records use string keys; pending edits use a separate IndexedDB array key.
    explicit_namespace = spec.get('storage_namespace')
    spec['storage_namespace'] = spec.get('storage_namespace') or hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]
    legacy_keys = []
    if out.exists():
        try:
            prior = json.loads(re.search(r'<script id="spec" type="application/json">(.*?)</script>', out.read_text(encoding='utf-8'), re.S).group(1))
            same_project = str((prior.get('content') or {}).get('project') or '') == identity[1]
            if prior.get('id') == spec.get('id') and same_project and (not explicit_namespace or prior.get('storage_namespace', explicit_namespace) == explicit_namespace):
                if identity[1] and prior.get('storage_namespace') and not explicit_namespace:
                    spec['storage_namespace'] = prior['storage_namespace']
                if not identity[1] and prior.get('storage_namespace') not in (None, spec['storage_namespace']):
                    prior = {}
                legacy_keys = prior.get('storage_legacy_keys', [])[:]
                if prior.get('storage_hash'):
                    legacy_keys.insert(0, 'tplkit:' + str(spec.get('id') or 'x') + ':' + prior['storage_hash'])
                elif prior and not prior.get('storage_namespace'):
                    legacy_keys.insert(0, 'tplkit:' + str(spec.get('id') or 'x'))
        except (ValueError, AttributeError, OSError):
            pass
    spec['storage_legacy_keys'] = list(dict.fromkeys(legacy_keys))

    # 사양의 모든 「<」 를 < 로 — 글 · 이름에 </script> · <!-- 가 있어도 스크립트가 끊기지 않는다(교차 검토 R03 클로드 8)
    blob = json.dumps(spec, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    text = re.sub(r'<script id="spec" type="application/json">.*?</script>', lambda m: f'<script id="spec" type="application/json">{blob}</script>', text, count=1, flags=re.S)
    title = html.escape(str(spec.get('name') or '추천 양식'))
    text = re.sub(r'<title>.*?</title>', lambda m: f'<title>{title}</title>', text, count=1)  # 함수로 넣어 이름의 역슬래시가 깨지지 않게(R03 코덱스 23)
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(text.encode('utf-8'))
    return out


SAMPLE = {
    'id': 'T00', 'name': '시험 양식', 'about': '자체 시험용',
    'palettes': [{'name': '남색', 'p': '#1f3a68', 's': '#3d7cc9', 'a': '#f2a900', 'bg': '#ffffff', 'sf': '#f3f6fa', 'tx': '#1b2430', 'mu': '#64748b', 'ln': '#d7dee8'},
                 {'name': '초록', 'p': '#1d5c45', 's': '#3e9b74', 'a': '#e8743b', 'bg': '#ffffff', 'sf': '#eef6f2', 'tx': '#18231e', 'mu': '#5f6f67', 'ln': '#d3e3da'}],
    'defaults': {'palette': 1, 'cover': 'split', 'table': 'cards', 'marks': 'report4', 'header_info': ['section', 'org'], 'end': 'qna'},
    'content': {'title': '시험 제목', 'project': '시험 프로젝트', 'sections': ['가', '나', '다']},
    'extra_pages': [{'title': '연차별 추진 일정', 'type': 'gantt'}, {'title': '성과 그래프', 'type': 'chart', 'items': ['1차', '2차', '3차']}]}


def selftest():
    import contextlib
    import io
    fails = []
    CT = controls()
    for kind, limit in [('text', 200), ('area', 2000)]:
        key = next(c['k'] for c in CT['controls'] if c['t'] == kind)
        probe = json.loads(json.dumps(SAMPLE))
        probe['defaults'][key] = 'A' + chr(0x1f600) * (limit - 1)
        if check(probe, CT):
            fails.append('codepoint boundary rejected: ' + kind)
        probe['defaults'][key] += 'B'
        if not check(probe, CT):
            fails.append('codepoint overflow accepted: ' + kind)
    with tempfile.TemporaryDirectory() as temp:
        target = pathlib.Path(temp) / 'bundle' / 'sample.html'
        def embedded(path):
            return json.loads(re.search(r'<script id="spec" type="application/json">(.*?)</script>', path.read_text(encoding='utf-8'), re.S).group(1))
        original = embedded(build(SAMPLE, target))
        sibling = embedded(build(SAMPLE, target.with_name('sibling.html')))
        if sibling['storage_namespace'] != original['storage_namespace']:
            fails.append('new and existing bundle folder identity must match')
        anonymous_input = dict(SAMPLE, content=dict(SAMPLE['content'], project=''))
        anonymous_source = pathlib.Path(temp) / 'anonymous-source' / 'sample.html'
        warning = io.StringIO()
        with contextlib.redirect_stderr(warning):
            if check(anonymous_input, CT):
                fails.append('missing project must warn without rejecting single template')
        if '프로젝트 이름이 없으면 폴더를 옮겨 다시 만들 때 저장된 설정을 이어받지 않음' not in warning.getvalue():
            fails.append('missing project check warning')
        warning = io.StringIO()
        with contextlib.redirect_stderr(warning):
            anonymous_original = embedded(build(anonymous_input, anonymous_source))
        if '프로젝트 이름이 없으면 폴더를 옮겨 다시 만들 때 저장된 설정을 이어받지 않음' not in warning.getvalue():
            fails.append('missing project build warning')
        for value in (None, '', '  '):
            no_project = dict(SAMPLE, content=dict(SAMPLE['content'], project=value))
            with contextlib.redirect_stderr(io.StringIO()):
                if not any('content.project' in x for x in set_report([no_project], CT, 0, True)[0]):
                    fails.append('missing project bundle accepted: ' + repr(value))
        anonymous = pathlib.Path(temp) / 'anonymous' / 'sample.html'
        anonymous.parent.mkdir()
        anonymous.write_bytes(anonymous_source.read_bytes())
        with contextlib.redirect_stderr(io.StringIO()):
            anonymous_spec = embedded(build(anonymous_input, anonymous))
        if anonymous_spec['storage_namespace'] == anonymous_original['storage_namespace'] or anonymous_spec['storage_legacy_keys']:
            fails.append('anonymous copied output must not inherit namespace or legacy keys')
        named = dict(SAMPLE, content=dict(SAMPLE['content'], project='Named project'))
        named_source = pathlib.Path(temp) / 'named' / 'sample.html'
        named_original = embedded(build(named, named_source))
        moved = pathlib.Path(temp) / 'moved' / 'sample.html'
        moved.parent.mkdir()
        moved.write_bytes(named_source.read_bytes())
        if embedded(build(dict(named, about='Moved output'), moved))['storage_namespace'] != named_original['storage_namespace']:
            fails.append('moved output must inherit namespace')
        if embedded(build(dict(SAMPLE, storage_namespace='explicit'), moved))['storage_namespace'] != 'explicit':
            fails.append('explicit namespace must override moved output')
        for namespace in ('work', 'work:pending-assets'):
            probe = build(dict(SAMPLE, storage_namespace=namespace), moved)
            if embedded(probe)['storage_namespace'] != namespace:
                fails.append('namespace suffix must remain supported without overlay collision')
        from unittest.mock import patch, Mock
        for insensitive in (True, False):
            # Exercise both filesystem identity results even on a Windows test host.
            with patch.object(pathlib.Path, 'samefile', return_value=insensitive):
                upper = storage_path(Mock(resolve=lambda: pathlib.Path(temp) / 'CASE'))
                lower = storage_path(Mock(resolve=lambda: pathlib.Path(temp) / 'case'))
                if (upper == lower) != insensitive:
                    fails.append('filesystem case identity: ' + str(insensitive))
        rebuilt = embedded(build(dict(SAMPLE, about='Revised description'), target))
        newest = embedded(build(dict(SAMPLE, about='Third revision'), target))
        if newest['storage_legacy_keys'][0] != 'tplkit:' + SAMPLE['id'] + ':' + rebuilt['storage_hash']:
            fails.append('most recent legacy revision must precede older lineage')
        other = embedded(build(SAMPLE, pathlib.Path(temp) / 'other' / 'sample.html'))
        project = embedded(build(dict(SAMPLE, content=dict(SAMPLE['content'], project='Another project')), target))
        if original['storage_namespace'] != rebuilt['storage_namespace'] or original['storage_namespace'] == other['storage_namespace'] or original['storage_namespace'] == project['storage_namespace']:
            fails.append('stable bundle storage namespace')
        if 'tplkit:' + SAMPLE['id'] + ':' + original['storage_hash'] not in rebuilt['storage_legacy_keys']:
            fails.append('previous hash migration whitelist')
        legacy = pathlib.Path(temp) / 'legacy' / 'sample.html'
        build(SAMPLE, legacy)
        legacy_text = re.sub(r'<script id="spec" type="application/json">.*?</script>', lambda m: '<script id="spec" type="application/json">' + json.dumps(SAMPLE) + '</script>', legacy.read_text(encoding='utf-8'), count=1, flags=re.S)
        legacy.write_text(legacy_text, encoding='utf-8')
        migrated = embedded(build(dict(SAMPLE, about='Updated legacy'), legacy))
        if 'tplkit:' + SAMPLE['id'] not in migrated['storage_legacy_keys']:
            fails.append('hashless previous output migration whitelist')
        foreign = pathlib.Path(temp) / 'foreign' / 'sample.html'  # 같은 자리 · 같은 id 라도 다른 프로젝트의 옛 판(이름공간 없음) 열쇠는 넘기지 않음(R07 클로드 1)
        build(SAMPLE, foreign)
        fspec = dict(SAMPLE, content=dict(SAMPLE['content'], project='Old other project'))
        foreign.write_text(re.sub(r'<script id="spec" type="application/json">.*?</script>', lambda m: '<script id="spec" type="application/json">' + json.dumps(fspec) + '</script>', foreign.read_text(encoding='utf-8'), count=1, flags=re.S), encoding='utf-8')
        if embedded(build(SAMPLE, foreign))['storage_legacy_keys']:
            fails.append('foreign project legacy keys must not migrate')
    if check(SAMPLE, CT):
        fails.append(f'바른 사양이 걸림 {check(SAMPLE, CT)}')
    bad = json.loads(json.dumps(SAMPLE))
    bad['defaults']['cover'] = '없는꼴'
    bad['defaults']['없는설정'] = 1
    bad['palettes'] = bad['palettes'][:1]
    bad['extra_pages'] = [{'title': 'x', 'type': '없는종류'}]
    bad['services'] = [['나쁜 링크', 'javascript:alert(1)']]
    e = check(bad, CT)
    for need in ('cover', '없는설정', '2벌', 'extra_pages', 'services'):
        if not any(need in x for x in e):
            fails.append(f'「{need}」 오류를 못 잡음 {e}')
    for v in ({'a': 1}, 'x' * 2001):  # area 설정도 글 · 틀과 같은 길이 한도(R06 코덱스 8)
        ar = json.loads(json.dumps(SAMPLE))
        ar['defaults']['qna_items'] = v
        if not any('qna_items' in x for x in check(ar, CT)):
            fails.append(f'area 설정의 잘못된 값 {type(v).__name__} 을 못 잡음')
    ar = json.loads(json.dumps(SAMPLE))
    ar['defaults']['qna_items'] = '질문 | 답'
    if any('qna_items' in x for x in check(ar, CT)):
        fails.append('바른 area 값이 걸림')
    clash = json.loads(json.dumps(SAMPLE))
    clash['defaults'].update(mode='dark', end='light')
    if not any('dark_light_end' in x for x in check(clash, CT)):
        fails.append('함께 못 쓰는 설정(어두운 바탕 + 밝은 끝 쪽)을 못 잡음')
    sug = suggest(CT, 10)
    base = {c['k']: c['d'] for c in CT['controls']}
    if len(sug) != 10 or any(rule_violations(dict(base, **s), CT) for s in sug) or len({tuple(sorted(s.items())) for s in sug}) != 10:
        fails.append('suggest: 규칙에 맞고 서로 다른 조합 10개')
    def tr(d):  # 시험용 trade — 이 양식이 고른 큰 갈래 값 하나 · 고르지 않은 값 하나
        e = dict(base, **d)
        k = axes(CT)[0]
        other = next(o[0] for o in next(c for c in CT['controls'] if c['k'] == k)['o'] if o[0] != e[k])
        return {'takes': [f'{k}={e[k]} — 시험'], 'gives_up': [f'{k}={other}']}
    if set_report([dict(SAMPLE, id=f'Q{i}', defaults=dict(s, palette=0), trade=tr(s)) for i, s in enumerate(sug)], CT, 0, True)[3]:
        fails.append('suggest: 조건 쪽을 고른 규칙의 포기되는 쪽을 담지 못함')
    if len(suggest(CT, 10, ['mode'])) > 10 or len({tuple(sorted(s.items())) for s in suggest(CT, 10, ['mode'])}) != len(suggest(CT, 10, ['mode'])):
        fails.append('suggest: 축이 적어도 같은 조합을 되풀이하지 않음')
    A = axes(CT)
    if min(sum(1 for k in A if a.get(k, base[k]) != b.get(k, base[k])) for i, a in enumerate(sug) for b in sug[i + 1:]) < 4:
        fails.append('suggest: 조합끼리 큰 갈래 4개 이상 다름')
    with tempfile.TemporaryDirectory() as td:
        sp = []
        for i, s in enumerate(sug):
            x = json.loads(json.dumps(SAMPLE))
            x.update(id=f'S{i}', name=(f'묶음 시험 #{i} 50%20' if i == 0 else f'묶음 시험 {i}'), defaults=dict(s, palette=0), extra_pages=[], trade=tr(s))
            p = pathlib.Path(td) / f's{i}.json'
            p.write_text(json.dumps(x, ensure_ascii=False), encoding='utf-8')
            sp.append(p)
        files, cover, _ = build_set(sp, pathlib.Path(td) / 'set', 4)
        hrefs = re.findall(r'<a href="([^"]+)"', (pathlib.Path(td) / 'set' / '00_추천양식_모음.html').read_text(encoding='utf-8'))
        if not hrefs or not all((pathlib.Path(td) / 'set' / urllib.parse.unquote(html.unescape(h))).exists() for h in hrefs if not h.startswith('http')):
            fails.append('build_set: 모음 쪽 링크가 # · % 가 든 양식 파일 이름에도 맞음(R27 코덱스 2)')
        if main(['--set', *map(str, sp), '--out-dir', str(pathlib.Path(td) / 'setcli')]) != 0 or main(['--set', *map(str, sp[:2]), '--out-dir', str(pathlib.Path(td) / 'setcli2'), '--partial']) != 0:
            fails.append('--set: 명령으로 돌려도 끝까지(R05 코덱스 2)')
        bad = json.loads(sp[0].read_text(encoding='utf-8'))
        for t in ({'takes': ['장점'], 'gives_up': ['포기']}, dict(tr(sug[0]), takes=[f'{axes(CT)[0]}=__x']), dict(tr(sug[0]), takes=tr(sug[0])['gives_up']), dict(tr(sug[0]), gives_up=tr(sug[0])['takes'])):
            if not trade_errors(dict(bad, trade=t), effective(bad, CT), CT):
                fails.append(f'trade: 설정=값 짝이 아니거나 실제 값과 다른 trade 를 받음 {t}')
        specs = [json.loads(p.read_text(encoding='utf-8')) for p in sp]
        k0, un = next((k, v['unused'][0]) for k, v in cover.items() if v['unused'])
        specs[0]['trade'] = dict(specs[0]['trade'], gives_up=[f'{k0}={un}'])
        if not any('포기한' in x for x in set_report(specs, CT, 4)[0]):
            fails.append('set_report: 포기한 값을 고른 다른 양식이 없는 묶음을 받음(R60)')
        if len(files) != 10 or not all(f.exists() for f in files) or not (pathlib.Path(td) / 'set' / '00_추천양식_모음.html').exists():
            fails.append('build_set: 양식 10개 따로 파일 + 모음 쪽(규칙 두 쪽 · 큰 갈래 차이 통과)')
        two = []  # 둘 다 밝은 바탕 — 「어두운 바탕」 쪽을 담은 양식이 없는 묶음
        for i, d in enumerate([{'mode': 'light', 'cover': 'band', 'toc': 'badge', 'section': 'bignum', 'header': 'bar', 'table': 'grid', 'marks': 'gov', 'body': 'two', 'end': 'both'},
                               {'mode': 'light', 'cover': 'full', 'toc': 'cards', 'section': 'side', 'header': 'line', 'table': 'zebra', 'marks': 'ox', 'body': 'three', 'end': 'thanks'}]):
            x = json.loads(json.dumps(SAMPLE))
            x.update(id=f'L{i}', name=f'밝은 {i}', defaults=dict(d, palette=0), extra_pages=[], trade=tr(d))
            p = pathlib.Path(td) / f'l{i}.json'
            p.write_text(json.dumps(x, ensure_ascii=False), encoding='utf-8')
            two.append(p)
        try:
            build_set(two, pathlib.Path(td) / 'set3', 4)
            fails.append('build_set: 규칙 두 쪽을 다 담지 못한 묶음을 받음')
        except SystemExit:
            pass
        build_set(two, pathlib.Path(td) / 'set3p', 4, partial=True)
        notrade = json.loads(sp[1].read_text(encoding='utf-8'))
        notrade.pop('trade')
        ntp = pathlib.Path(td) / 'nt.json'
        ntp.write_text(json.dumps(notrade, ensure_ascii=False), encoding='utf-8')
        try:
            build_set([sp[0], ntp], pathlib.Path(td) / 'set4', 4, partial=True)
            fails.append('build_set: trade(가져온 것 · 포기한 것) 없는 양식을 받음')
        except SystemExit:
            pass
        twin = json.loads(sp[0].read_text(encoding='utf-8'))
        twin['id'] = 'S99'
        twin['defaults'].update(scale='1.3', lh='1.7', ls='0.02em', rd='0', pad='1.3', td='1.4', ta='center')  # 미세 조정만 다름(R04)
        tp = pathlib.Path(td) / 'twin.json'
        tp.write_text(json.dumps(twin, ensure_ascii=False), encoding='utf-8')
        try:
            build_set([sp[0], tp], pathlib.Path(td) / 'set2', 4, partial=True)
            fails.append('build_set: 미세 조정만 다른 두 양식을 받음')
        except SystemExit:
            pass
        evil = json.loads(json.dumps(SAMPLE))
        evil['name'] = '이름 \\1 \\g<0> <b>'
        evil['content']['title'] = '</script><script>window.BAD=1</script><!--'
        out = build(evil, pathlib.Path(td) / '시험.html')
        t = out.read_text(encoding='utf-8')
        if '"id": "T00"' not in t:
            fails.append('사양이 HTML 에 안 들어감')
        if '<title>이름 \\1 \\g&lt;0&gt; &lt;b&gt;</title>' not in t:
            fails.append('이름의 역슬래시 · 꺾쇠가 제목에 그대로(또는 깨짐)')
        spec_part = re.search(r'<script id="spec" type="application/json">(.*?)</script>', t, re.S).group(1)
        if '<' in spec_part or json.loads(spec_part)['content']['title'] != evil['content']['title']:
            fails.append('사양 안의 「<」 가 그대로이거나 글이 바뀜')
        if re.search(r'<(script|link)[^>]+(src|href)="https?://', t):
            fails.append('바깥 스크립트 · 스타일 참조(단일 파일 아님)')
    for f in fails:
        print('FAIL ' + f)
    if not fails:
        print('자체 시험 통과')
    return 1 if fails else 0


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    if argv[0] == 'selftest':
        return selftest()
    if argv[0] == '--controls':
        CT = controls()
        for gid, gname in CT['groups']:
            print(f'[{gname}]')
            for c in CT['controls']:
                if c['g'] == gid:
                    print(f"  {c['k']} ({c['t']}) {c['l']}: " + (' · '.join(f'{a}({b})' for a, b in c.get('o', [])) or '글'))
        return 0
    if argv[0] == '--set':  # 추천 양식 묶음: 사양 여럿 → 양식마다 따로 파일 + 00_추천양식_모음.html
        paths = [a for i, a in enumerate(argv) if i > 0 and not a.startswith('--') and argv[i - 1] not in ('--out-dir', '--min-diff')]
        out = argv[argv.index('--out-dir') + 1] if '--out-dir' in argv else None
        md = int(argv[argv.index('--min-diff') + 1]) if '--min-diff' in argv else 4
        if not out or not paths:
            print('--set <사양.json> … --out-dir <폴더> [--min-diff 4]')
            return 2
        files, cover, note = build_set(paths, out, md, '--partial' in argv)
        print(f'만듦: 양식 {len(files)}개 + 00_추천양식_모음.html → {out}')
        for k, v in cover.items():
            if v['unused']:
                print(f'  안 쓴 갈래 {k}: {", ".join(v["unused"])}')
        for x in note:  # --partial 일 때 알림만 한 규칙(R05 코덱스 2 — 전에는 여기서 멈췄다)
            print('  알림: ' + x)
        return 0
    if argv[0] == '--suggest':  # 규칙에 맞고 서로 먼 조합 n 개(설계 출발점)
        n = int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else 10
        keys = argv[argv.index('--axes') + 1].split(',') if '--axes' in argv else None
        print(json.dumps(suggest(controls(), n, keys), ensure_ascii=False, indent=1))
        return 0
    if argv[0] == '--check':
        e = check(json.loads(pathlib.Path(argv[1]).read_text(encoding='utf-8')))
        print('\n'.join(e) if e else '문제 없음')
        return 1 if e else 0
    spec = json.loads(pathlib.Path(argv[0]).read_text(encoding='utf-8'))
    out = argv[argv.index('--out') + 1] if '--out' in argv else None
    if not out:
        print('--out <양식.html> 이 필요합니다')
        return 2
    print(f'만듦: {build(spec, out)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
