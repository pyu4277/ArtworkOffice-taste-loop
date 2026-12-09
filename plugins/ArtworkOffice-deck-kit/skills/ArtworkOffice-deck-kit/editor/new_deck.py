#!/usr/bin/env python3
"""견본 덱을 복사해 새 덱 소스 폴더를 만든다 (ArtworkOffice-deck-kit).

  python -X utf8 -I new_deck.py <새 덱 소스 폴더>

이미 있는 폴더에는 쓰지 않는다(덮어쓰지 않음). 만든 뒤 deck.json · app/info.json · pages/ 를 고치고
build_deck.py 로 조립한다.
"""
import pathlib
import shutil
import sys

KIT = pathlib.Path(__file__).resolve().parent.parent
SAMPLE = KIT / 'sample' / 'src'


def main(argv):
    if len(argv) != 1 or argv[0].startswith('-'):
        print(__doc__, file=sys.stderr)
        return 2
    dest = pathlib.Path(argv[0]).resolve()
    if dest.exists():
        print(f'이미 있는 폴더라 쓰지 않음: {dest}', file=sys.stderr)
        return 2
    shutil.copytree(SAMPLE, dest, ignore=shutil.ignore_patterns('__pycache__'))
    print(f'만듦: {dest}')
    print(f'다음: python -X utf8 -I "{KIT / "editor" / "build_deck.py"}" "{dest}"')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
