# 원본 장 그림과 만든 쪽 그림을 같은 높이로 나란히 놓은 한 장을 만든다(작업자료 폴더에만 둔다)
#   python -X utf8 -I side_by_side.py <원본.png> <만든것.png> <출력.png> [높이=640]
import sys
from PIL import Image

a, b, out = sys.argv[1], sys.argv[2], sys.argv[3]
h = int(sys.argv[4]) if len(sys.argv) > 4 else 640
ims = []
for f in (a, b):
    im = Image.open(f).convert("RGB")
    ims.append(im.resize((round(im.width * h / im.height), h), Image.LANCZOS))
sheet = Image.new("RGB", (ims[0].width + ims[1].width + 12, h), (40, 40, 40))
sheet.paste(ims[0], (0, 0))
sheet.paste(ims[1], (ims[0].width + 12, 0))
sheet.save(out)
print(out, sheet.size)
