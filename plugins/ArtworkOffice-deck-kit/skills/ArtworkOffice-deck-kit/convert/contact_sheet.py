# 장 그림 여러 장을 한 장에 모아 번호와 함께 보여 주는 모음 그림을 만든다(받은 레퍼런스 장은 git 에 올리지 않는 작업자료 폴더에만 둔다)
#   python -X utf8 -I contact_sheet.py <그림 폴더> <머리이름(ref1-)> <출력 머리이름> <열 수> <칸 너비> <한 장에 몇 칸> [시작 끝]
import os, sys
from PIL import Image, ImageDraw

src, head, out, cols, w, per = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
files = sorted(f for f in os.listdir(src) if f.startswith(head) and f.endswith(".png"))
if len(sys.argv) > 8:
    a, b = int(sys.argv[7]), int(sys.argv[8])
    files = files[a - 1:b]
    base = a
else:
    base = 1
for si in range(0, len(files), per):
    part = files[si:si + per]
    ims = []
    for f in part:
        im = Image.open(os.path.join(src, f)).convert("RGB")
        h = round(im.height * w / im.width)
        ims.append(im.resize((w, h), Image.LANCZOS))
    ch = max(i.height for i in ims) + 22
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (w + 6) + 6, rows * (ch + 6) + 6), (60, 60, 60))
    dr = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        x, y = 6 + (i % cols) * (w + 6), 6 + (i // cols) * (ch + 6)
        sheet.paste(im, (x, y + 22))
        dr.text((x + 4, y + 4), part[i].replace(".png", ""), fill=(255, 255, 255))
    name = "%s_%02d-%02d.png" % (out, base + si, base + si + len(part) - 1)
    sheet.save(name)
    print(name, sheet.size)
