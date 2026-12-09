#!/usr/bin/env python3
"""발표자료 양식 키트 자체 시험 — 임시 폴더에서만 쓴다(키트 · 견본은 읽기만).

  python -X utf8 -I kit_selftest.py

본다:
  1 new_deck.py 가 견본을 복사하고, 이미 있는 폴더에는 쓰지 않는다
  2 build_deck.py 가 견본 덱을 조립한다 — 쪽 다섯 · 화면 틀 그릇 · 자리 표시가 모두 풀림 · 정보 항목 · CI 그림
  3 --mods= 로 틀만 조립하면 모듈 코드(E_info · E_pick …)가 빠진다
  4 present_only.py 가 발표용 표식을 붙이고 원본은 그대로 둔다
  5 키트 파일에 특정 기관 · 업체 이름이 남지 않았다(DECK_KIT_NAMES 로 준 이름)
종료 코드: 0 통과 · 1 실패
"""
import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile

KIT = pathlib.Path(__file__).resolve().parent.parent
PY = [sys.executable, '-X', 'utf8', '-I']


def run(args, **kw):
    return subprocess.run(PY + [str(a) for a in args], capture_output=True, text=True, encoding='utf-8', errors='replace', **kw)


def main():
    fails = []
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        deck = td / 'deck_src'
        r = run([KIT / 'editor' / 'new_deck.py', deck])
        if r.returncode != 0 or not (deck / 'deck.json').is_file():
            fails.append('new_deck: 견본 복사 실패 ' + r.stderr[-300:])
            return report(fails)
        snap = tree_digest(deck)
        r = run([KIT / 'editor' / 'new_deck.py', deck])
        if r.returncode != 2 or tree_digest(deck) != snap:
            fails.append('new_deck: 이미 있는 폴더에 썼음(종료 %d · 파일이 바뀜 %s)' % (r.returncode, tree_digest(deck) != snap))
        out = td / 'out'
        r = run([KIT / 'editor' / 'build_deck.py', deck, '--out=' + str(out)])
        built = sorted(out.glob('*.html'))
        if r.returncode != 0 or len(built) != 1:
            fails.append('build: 조립 실패 ' + r.stdout[-300:] + r.stderr[-300:])
            return report(fails)
        html = built[0].read_text(encoding='utf-8')
        if html.count('<section class="pg"') != 5:
            fails.append('build: 쪽 수가 5 가 아님(%d)' % html.count('<section class="pg"'))
        for need in ('id="app-head"', 'id="app-tree"', 'id="app-view"', 'id="app-panel"', 'id="deck-data"', 'data-info="company"', 'data:image/svg+xml;base64,'):
            if need not in html:
                fails.append('build: 결과에 없음 ' + need)
        if re.search(r'\{\{[^}]*\}\}', html.split('<script', 1)[0]):
            fails.append('build: 풀리지 않은 자리 표시가 남음')
        heads = dict((m, (KIT / 'editor' / 'app' / (m + '.js')).read_text(encoding='utf-8').strip().splitlines()[0][:60]) for m in ('E_info', 'E_pick', 'E_anim', 'E_present'))
        for mod, head in heads.items():
            if head not in html:
                fails.append('build: 모듈 ' + mod + ' 이 빠짐')
        r = run([KIT / 'editor' / 'build_deck.py', deck, '--out=' + str(td / 'bare'), '--mods='])
        bare = sorted((td / 'bare').glob('*.html'))
        if r.returncode != 0 or not bare:
            fails.append('build --mods=: 틀만 조립 실패 ' + r.stderr[-200:])
        else:
            text = bare[0].read_text(encoding='utf-8')
            left = [m for m, head in heads.items() if head in text]
            if left:
                fails.append('build --mods=: 모듈 코드가 들어감 ' + ', '.join(left))
        before = hashlib.sha256(built[0].read_bytes()).hexdigest()
        pres = td / 'present.html'
        r = run([KIT / 'editor' / 'tools' / 'present_only.py', built[0], pres])
        if r.returncode != 0 or not pres.is_file() or not re.search(r'<html\b[^>]*\bdata-present-only', pres.read_text(encoding='utf-8')):
            fails.append('present_only: 발표용 표식 없음 ' + r.stdout[-200:] + r.stderr[-200:])
        if hashlib.sha256(built[0].read_bytes()).hexdigest() != before:
            fails.append('present_only: 원본이 바뀜')
        r = run([KIT / 'editor' / 'tools' / 'present_only.py', built[0], str(built[0]).upper() if os.name == 'nt' else built[0]])
        if r.returncode == 0 or hashlib.sha256(built[0].read_bytes()).hexdigest() != before:
            fails.append('present_only: 대소문자만 다른 같은 파일을 출력으로 받음')
        miss = td / 'miss_src'
        run([KIT / 'editor' / 'new_deck.py', miss])
        pg = sorted((miss / 'pages').glob('*.html'))[0]
        pg.write_text(pg.read_text(encoding='utf-8').replace('<!-- /stage -->', '<svg><use href="#nowhere"/></svg>\n<!-- /stage -->', 1), encoding='utf-8')
        r = run([KIT / 'editor' / 'build_deck.py', miss, '--out=' + str(td / 'miss_out')])
        if r.returncode == 0 or 'nowhere' not in r.stdout:
            fails.append('build: 정의 없는 <use href> 를 통과시킴 ' + r.stdout[-200:])
        bad = td / 'bad_src'
        run([KIT / 'editor' / 'new_deck.py', bad])
        for rel, old, new, why in (('deck.json', '"out": "견본_01_편집양식"', '"out": "../밖"', '결과 이름에 경로'),
                                   ('app/info.json', '"logo": "company"', '"logo": "../../밖"', 'CI 이름에 경로')):
            f = bad / rel
            keep = f.read_text(encoding='utf-8')
            f.write_text(keep.replace(old, new, 1), encoding='utf-8')
            (td / '밖.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding='utf-8')  # 경로가 실제로 닿는 파일이 있어도 막아야 한다
            r = run([KIT / 'editor' / 'build_deck.py', bad, '--out=' + str(td / 'bad_out')])
            if r.returncode == 0 or (td / '밖_V001_편집본.html').exists():
                fails.append('build: ' + why + '을 받음')
            f.write_text(keep, encoding='utf-8')
        sys.path.insert(0, str(KIT / 'editor'))
        probe = probe_build(deck)
        if probe:
            fails.append(probe)
    names = [n for n in os.environ.get('DECK_KIT_NAMES', '').split(',') if n]
    if names:
        for p in KIT.rglob('*'):
            if p.is_file() and p.suffix in ('.py', '.js', '.mjs', '.css', '.json', '.html', '.md', '.svg'):
                text = p.read_text(encoding='utf-8', errors='replace')
                hit = [n for n in names if n in text]
                if hit:
                    fails.append('이름 남음: %s — %s' % (p.relative_to(KIT).as_posix(), hit[:3]))
    return report(fails)


def tree_digest(folder):
    h = hashlib.sha256()
    for p in sorted(folder.rglob('*')):
        if p.is_file():
            h.update(p.relative_to(folder).as_posix().encode('utf-8') + b'\0' + p.read_bytes())
    return h.hexdigest()


def probe_build(deck):
    """조립 함수를 직접 부른다 — 자기 닫힘 태그 · 옮긴 색과 기존 style 의 차례 · SVG 마다 id."""
    import importlib.util
    keep = sys.argv
    sys.argv = ['build_deck.py', str(deck)]
    try:
        spec = importlib.util.spec_from_file_location('deck_build_probe', str(KIT / 'editor' / 'build_deck.py'))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.argv = keep
    out = mod.expand_boxes('<rect class="x" data-b="1 2 3 4"/>')
    if not out.endswith('"/>') or '/ style' in out:
        return 'build: 자기 닫힘 태그가 깨짐 ' + out
    out = mod.recolor_stage('<path fill="#ff0000" style="fill:none"/>')
    if not re.search(r'style="fill:hsl[^"]*;fill:none"', out):
        return 'build: 기존 style 이 옮긴 색에 짐 ' + out
    svg = '<svg><defs><linearGradient id="g"/></defs><rect fill="url(#g)"/></svg>'
    out = mod.uniq_svgs(svg + svg)
    ids = re.findall(r'id="([^"]+)"', out)
    if len(set(ids)) != 2:
        return 'build: 같은 SVG 두 번에 id 가 겹침 ' + str(ids)
    out = mod.uniq_ids(mod.uniq_svgs(svg + '<svg><rect fill="url(#g)"/></svg>'))
    gid = re.findall(r'id="([^"]+)"', out)
    if len(gid) != 1 or out.count('url(#%s)' % gid[0]) != 2:
        return 'build: 다른 SVG 가 함께 쓰는 정의의 참조가 끊어짐 ' + out
    out = mod.uniq_ids(mod.uniq_svgs('<div style="clip-path:url(#c)"></div>' + svg.replace('"g"', '"c"').replace('#g', '#c')))
    cid = re.findall(r'id="([^"]+)"', out)
    if len(cid) != 1 or out.count('url(#%s)' % cid[0]) != 2:
        return 'build: SVG 밖 HTML 이 가리키는 정의의 참조가 끊어짐 ' + out
    if mod.ids_of('<div data-id="x"></div><g id=\'y\'/><g id = "z"/>') != {'y', 'z'} or mod.refs_of('<use href = "#w"/>') != {'w'}:
        return 'build: data-id 를 id 로 읽음'
    if mod.refs_of('fill:url("#a");x:url( #b );<use href=\'#c\'/><use xlink:href="#d"/>') != {'a', 'b', 'c', 'd'}:
        return 'build: 따옴표 · 공백이 있는 참조를 놓침 ' + str(mod.refs_of('fill:url("#a");x:url( #b );<use href=\'#c\'/>'))
    if '#abc' not in mod.recolor('fill:url("#abc")'):
        return 'build: url("#abc") 를 색으로 바꿈 ' + mod.recolor('fill:url("#abc")')
    mod.CSS_REFS.add('k')
    out = mod.uniq_ids(mod.uniq_svgs(svg.replace('"g"', '"k"').replace('#g', '#k') * 2), skip=mod.CSS_REFS)
    mod.CSS_REFS.discard('k')
    if 'id="k"' not in out:
        return 'build: 덱 CSS 가 가리키는 정의의 이름을 바꿈 ' + out
    for bad in ('logo\n', 'deck\n'):
        try:
            mod.logo_uri(bad)
            return 'build: 끝에 줄바꿈이 붙은 CI 이름을 받음'
        except SystemExit as e:
            if 'CI 이름은' not in str(e):  # 그림이 없어서가 아니라 이름 검사로 막혀야 한다
                return 'build: 끝에 줄바꿈이 붙은 CI 이름을 이름 검사가 막지 않음 ' + str(e)
    return ''


def report(fails):
    if fails:
        print('실패 %d' % len(fails))
        for f in fails:
            print('  - ' + f)
        return 1
    print('통과 — 견본 복사 · 조립 · 틀만 조립 · 발표용 변환')
    return 0


if __name__ == '__main__':
    sys.exit(main())
