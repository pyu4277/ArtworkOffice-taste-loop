"""이 PC 에서 ArtworkOffice 기록을 어느 위키에 남길지 — 설치할 때 한 번 정하고, 쓰는 동안은 그대로 따른다.

사용자 지시(2026-12-10, 원문은 레포 현황판 R179):
  1. 설치할 때 사용자에게 묻는다 — 시스템 위키가 있으면 a(우리 위키를 따로) · b(시스템 위키에 함께),
     없으면 a 또는 c(우리 위키를 시스템 위키로 승격 — 그 AI 의 전역 지침과 함께 논의해 등록).
  2. 이미 정해 쓰는 중이면 사용자가 따로 말하지 않는 한 위키 설치를 다시 생각하지 않는다 — 정한 대로만 한다.
  3. 정한 위키가 사라지면 사라졌다고 알리고, 복구 방법을 찾을지 사용자에게 물은 뒤 그 답대로 한다(스스로 새로 만들지 않는다).

선택은 PC 마다 사용자 홈의 ~/.artworkoffice/wiki.json 에 둔다(레포 · 동기화 폴더에 넣지 않는다).

명령:
  python wiki_choice.py detect                 이 PC 의 시스템 위키 후보와 고를 수 있는 방식
  python wiki_choice.py status                 정한 방식 · 위키가 있는지 (종료 0 있음 · 3 미정 · 4 사라짐)
  python wiki_choice.py set --mode own|system|promote --root <폴더> --said "<사용자 답 원문>"
      own      a. 시스템 위키와 따로, 우리 기능의 기록만 담는 위키를 만든다
      system   b. 시스템 위키에 함께 기록한다(그 위키의 구조를 그대로 쓴다 — 000_Raw 가 있어야 한다)
      promote  c. 우리 위키를 만들고 시스템 위키로 올린다 — 전역 지침에 등록할 안을 보여 준다(등록은 사용자와 논의한 뒤)
"""
import argparse
import datetime
import json
import os
import platform
import sys
import tempfile
from pathlib import Path

MODES = {
    'own': 'a. 우리 기능 전용 위키(시스템 위키와 따로)',
    'system': 'b. 시스템 위키에 함께 기록',
    'promote': 'c. 우리 위키를 시스템 위키로 승격',
}
RAW = '000_Raw'
OURS = 'ArtworkOffice'
STATE_ENV = 'ARTWORKOFFICE_WIKI_CHOICE'   # 시험이 다른 선택 파일을 쓸 때만


class WikiUndecided(ValueError):
    """이 PC 에서 위키 사용 방식을 아직 정하지 않았다."""


class WikiMissing(ValueError):
    """정한 위키가 보이지 않는다(규칙 3)."""


def state_path(env=None):
    env = os.environ if env is None else env
    if env.get(STATE_ENV):
        return Path(env[STATE_ENV]).expanduser()
    return Path.home() / '.artworkoffice' / 'wiki.json'


def load(env=None):
    p = state_path(env)
    try:
        d = json.loads(p.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise WikiUndecided(f'위키 선택 파일을 읽지 못했습니다: {p} — {e}') from e
    root = d.get('root') if isinstance(d, dict) else None
    if (not isinstance(d, dict) or d.get('mode') not in MODES or not isinstance(root, str) or not root.strip()
            or not Path(root).is_absolute()):   # 상대 경로면 실행 폴더마다 다른 위키가 된다(R01-2)
        raise WikiUndecided(f'위키 선택 파일의 꼴이 틀렸습니다: {p}')
    return d


def obsidian_vaults(env=None):
    """옵시디언에 등록된 볼트 [(경로, 000_Raw 있음)] — 못 읽으면 빈 목록."""
    env = os.environ if env is None else env
    if sys.platform == 'win32':
        config = Path(env.get('APPDATA', ''))
    elif sys.platform == 'darwin':
        config = Path.home() / 'Library/Application Support'
    else:
        config = Path(env.get('XDG_CONFIG_HOME', Path.home() / '.config'))
    try:
        entries = json.loads((config / 'obsidian/obsidian.json').read_text('utf-8'))['vaults']
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if not isinstance(entries, dict):   # 꼴이 틀린 옵시디언 설정은 후보 없음으로(R01-4)
        return []
    out = []
    for v in entries.values():
        path = v.get('path') if isinstance(v, dict) else None
        if not isinstance(path, str) or not path:
            continue
        p = Path(path)
        if p.is_absolute():
            out.append((p, (p / RAW).is_dir()))
    return out


def legacy_root(env):
    """선택 파일이 없는 옛 설치: 옵시디언 볼트 가운데 000_Raw 가 있는 것이 꼭 하나면 그것(1.15.0 전과 같은 동작)."""
    roots = {p.resolve() for p, raw in obsidian_vaults(env) if raw}
    return roots.pop() if len(roots) == 1 else None


def resolve(env=None):
    """ArtworkOffice 기록을 남길 위키 폴더. 정하지 않았으면 WikiUndecided, 정한 위키가 없으면 WikiMissing."""
    env = os.environ if env is None else env
    if env.get('ARTWORKOFFICE_WIKI_ROOT'):   # 시험 · 옛 설정이 직접 준 위키
        root = Path(env['ARTWORKOFFICE_WIKI_ROOT']).expanduser()
        if not (root.is_absolute() and (root / RAW).is_dir()):
            raise WikiMissing(f'ARTWORKOFFICE_WIKI_ROOT 가 가리키는 위키({root})에 {RAW} 가 없습니다')
        return root.resolve()
    choice = load(env)
    if choice is None:
        old = legacy_root(env)
        if old:
            return old
        raise WikiUndecided('이 PC 에서 ArtworkOffice 기록을 남길 위키를 아직 정하지 않았습니다 — '
                            '설치 안내(docs/install/README.md 「위키 정하기」)대로 사용자에게 묻고 '
                            'wiki_choice.py set 으로 정한다')
    root = Path(choice['root'])
    if not (root / RAW).is_dir():
        raise WikiMissing(f'정해 둔 위키가 보이지 않습니다: {root} ({MODES[choice["mode"]]}) — '
                          '사용자에게 위키가 사라졌다고 알리고, 복구 방법을 찾을지 물은 뒤 그 답대로 한다. '
                          '스스로 새 위키를 만들지 않는다')
    return root.resolve()


def system_candidates(env=None):
    """이 PC 의 시스템 위키 후보 [(경로, 근거)] — 000_Raw 가 있는 것만."""
    env = os.environ if env is None else env
    seen, out = set(), []

    def add(p, why):
        p = Path(p).expanduser()
        if p.is_absolute() and (p / RAW).is_dir() and p.resolve() not in seen:
            seen.add(p.resolve())
            out.append((p.resolve(), why))
    if env.get('WIKI_ROOT'):
        add(env['WIKI_ROOT'], '환경 변수 WIKI_ROOT')
    for p, raw in obsidian_vaults(env):
        if raw:
            add(p, '옵시디언 볼트')
    return out


def global_rule():
    """이 PC 의 AI 전역 지침에 위키 규칙이 있는가(Claude Code 공용 규칙 wiki-root-config.md)."""
    p = Path.home() / '.claude' / 'rules' / 'common' / 'wiki-root-config.md'
    return p if p.is_file() else None


def cmd_detect(a):
    cands = system_candidates()
    rule = global_rule()
    print('시스템 위키 후보(000_Raw 가 있는 폴더):')
    for p, why in cands:
        print(f'  - {p}  ({why})')
    if not cands:
        print('  (없음)')
    print(f'AI 전역 지침의 위키 규칙: {rule if rule else "없음"}')
    cur = None
    try:
        cur = load()
    except WikiUndecided as e:
        print(f'지금 선택: 읽지 못함 — {e}')
    if cur:
        print(f'지금 선택: {MODES[cur["mode"]]} · {cur["root"]} — 이미 정해 쓰는 중이면 사용자가 따로 말하지 않는 한 다시 묻지 않는다')
    else:
        print('지금 선택: 없음 — 사용자에게 물어 정한다')
        print('물을 선택지: ' + (' / '.join([MODES['own'], MODES['system']]) if cands else ' / '.join([MODES['own'], MODES['promote']])))
    return 0


def cmd_status(a):
    """보관이 실제로 쓰는 판정(resolve)과 같은 결과를 보인다(R01-1)."""
    try:
        root = resolve(os.environ)
    except WikiMissing as e:
        print(f'위키: {e}')
        return 4
    except WikiUndecided as e:
        print(f'위키: {e}')
        return 3
    how = '환경 변수 ARTWORKOFFICE_WIKI_ROOT' if os.environ.get('ARTWORKOFFICE_WIKI_ROOT') else None
    if not how:
        cur = load()
        how = MODES[cur['mode']] if cur else '따로 정하지 않음 — 옵시디언에 하나뿐인 위키(정해 두려면 사용자에게 묻는다)'
    print(f'위키: {root} · {how} · 있음')
    return 0


def scaffold(root):
    """우리 위키 구조 — 000_Raw/ArtworkOffice(일꾼 대화 · 결과 보관) + 안내 한 장. 있는 파일은 건드리지 않는다."""
    (root / RAW / OURS).mkdir(parents=True, exist_ok=True)
    readme = root / 'README.md'
    if not readme.exists():
        readme.write_text('# ArtworkOffice 위키\n\n'
                          '- `000_Raw/ArtworkOffice/<배정 번호>/` — 일꾼의 대화 원문과 결과 보고(archive_worker.py 가 남김)\n'
                          '- `000_Raw/` — 세션 대화 원문(마무리 때)\n\n'
                          '이 위키를 어떻게 쓰기로 했는지는 이 PC 의 `~/.artworkoffice/wiki.json` 에 있다.\n', encoding='utf-8')


def cmd_set(a):
    root = Path(a.root).expanduser()
    if not root.is_absolute():
        sys.exit('위키 폴더는 절대 경로로 준다')
    if not a.said.strip():
        sys.exit('--said 에 사용자 답 원문을 그대로 준다(고른 까닭을 나중에 볼 수 있게)')
    if a.mode == 'system':
        if not (root / RAW).is_dir():
            sys.exit(f'시스템 위키에는 {RAW} 가 있어야 합니다: {root} — 시스템 위키가 아니면 own 이나 promote 를 고른다')
    else:
        if (root / RAW).is_dir() and any(p == root.resolve() for p, _ in system_candidates()) and a.mode == 'own':
            sys.exit(f'{root} 는 시스템 위키입니다 — 따로 쓰려면 다른 폴더를, 함께 쓰려면 --mode system 을 준다')
        scaffold(root)
    d = {'version': 1, 'mode': a.mode, 'root': str(root.resolve()), 'said': a.said,
         'decided_at': datetime.datetime.now().isoformat(timespec='seconds'), 'pc': platform.node()}
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    # 임시 파일에 다 쓴 뒤 바꿔 끼운다 — 쓰다 멈춰도 앞의 선택이 깨지지 않게(R01-3)
    fd, tmp = tempfile.mkstemp(prefix=p.name + '.', suffix='.tmp', dir=p.parent)   # 부를 때마다 다른 임시 파일(R02-2)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(json.dumps(d, ensure_ascii=False, indent=1) + '\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    print(f'정함: {MODES[a.mode]} · {d["root"]} (기록: {p})')
    if a.mode == 'promote':
        rule = global_rule()
        print('다음 — 전역 지침에 등록할 안(사용자와 논의한 뒤 등록한다. 이 도구는 전역 파일을 고치지 않는다):')
        print(f'  1. 사용자 환경 변수 WIKI_ROOT = {d["root"]}')
        print('  2. ' + (f'전역 위키 규칙({rule})의 기본 위키를 이 폴더로' if rule else 'AI 전역 지침(예: ~/.claude/CLAUDE.md)에 「위키 = 이 폴더, 000_Raw 에 원문」 한 절'))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('detect')
    sub.add_parser('status')
    s = sub.add_parser('set')
    s.add_argument('--mode', required=True, choices=sorted(MODES))
    s.add_argument('--root', required=True)
    s.add_argument('--said', required=True)
    a = ap.parse_args(argv)
    return {'detect': cmd_detect, 'status': cmd_status, 'set': cmd_set}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
