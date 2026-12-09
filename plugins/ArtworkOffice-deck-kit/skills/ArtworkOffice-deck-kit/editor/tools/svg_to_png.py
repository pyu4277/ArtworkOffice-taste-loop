# SVG 를 확인용 PNG 로 (PyMuPDF) :  python -X utf8 -I svg_to_png.py <그림.svg> <출력.png> [너비 px=1400] [바탕색=#ffffff]
import sys

import fitz  # PyMuPDF

src, dst = sys.argv[1], sys.argv[2]
want = int(sys.argv[3]) if len(sys.argv) > 3 else 1400
doc = fitz.open(src)
page = doc[0]
z = want / page.rect.width
pix = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False)
pix.save(dst)
print(dst, pix.width, "x", pix.height)
