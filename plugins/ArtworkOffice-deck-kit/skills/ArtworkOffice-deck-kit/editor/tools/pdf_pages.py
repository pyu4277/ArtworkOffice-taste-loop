# 인쇄 PDF 를 쪽 그림(PNG)으로 뽑고, 여러 쪽을 한 장에 모은 그림도 만든다
#   python -X utf8 -I pdf_pages.py <PDF> <출력 폴더> <머리 이름> [너비=1280] [모음 열 수=0(만들지 않음)]
#   결과 = <출력 폴더>/<머리 이름>-01.png … · 모음은 <머리 이름>-sheet.png
import os, sys
import pymupdf as fitz
from PIL import Image

pdf, out, head = sys.argv[1], sys.argv[2], sys.argv[3]
width = int(sys.argv[4]) if len(sys.argv) > 4 else 1280
cols = int(sys.argv[5]) if len(sys.argv) > 5 else 0
os.makedirs(out, exist_ok=True)
doc = fitz.open(pdf)
files = []
for i, page in enumerate(doc):
    zoom = width / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    path = os.path.join(out, "%s-%02d.png" % (head, i + 1))
    pix.save(path)
    files.append(path)
print("쪽", len(files), "· 쪽 크기", "%.0f x %.0f pt" % (doc[0].rect.width, doc[0].rect.height))
if cols:
    cell = 640
    ims = [Image.open(f).convert("RGB") for f in files]
    ch = round(cell * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell + (cols + 1) * 8, rows * ch + (rows + 1) * 8), (90, 90, 90))
    for n, im in enumerate(ims):
        sheet.paste(im.resize((cell, ch), Image.LANCZOS), (8 + (n % cols) * (cell + 8), 8 + (n // cols) * (ch + 8)))
    sheet.save(os.path.join(out, head + "-sheet.png"))
    print("모음", head + "-sheet.png", sheet.size)
