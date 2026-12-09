# 그림의 점 색 · 가로줄 색 경계를 읽는다(원본 장 그림과 만든 그림을 값으로 견줄 때 쓴다)
#   python -X utf8 -I img_probe.py <그림> px <x,y> [x,y …]          자리(0~1 비율)의 색
#   python -X utf8 -I img_probe.py <그림> row <y비율> [x0 x1]        그 가로줄에서 색이 바뀌는 자리(비율)
#   python -X utf8 -I img_probe.py <그림> col <x비율> [y0 y1]        그 세로줄에서 색이 바뀌는 자리(비율)
#   python -X utf8 -I img_probe.py <그림> crop <x0,y0,x1,y1> <출력.png> [배율]
import sys
from PIL import Image


def hexc(c):
    return "%02X%02X%02X" % tuple(c[:3])


def main():
    im = Image.open(sys.argv[1]).convert("RGB")
    W, H = im.size
    mode = sys.argv[2]
    if mode == "px":
        for a in sys.argv[3:]:
            x, y = [float(v) for v in a.split(",")]
            print(a, hexc(im.getpixel((min(W - 1, int(x * W)), min(H - 1, int(y * H))))))
    elif mode in ("row", "col"):
        t = float(sys.argv[3])
        a0 = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
        a1 = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
        n = W if mode == "row" else H
        prev = None
        for i in range(int(a0 * n), int(a1 * n)):
            c = im.getpixel((i, min(H - 1, int(t * H)))) if mode == "row" else im.getpixel((min(W - 1, int(t * W)), i))
            if prev is None or sum(abs(c[k] - prev[k]) for k in range(3)) > 36:
                print("%.4f" % (i / n), hexc(c))
            prev = c
    elif mode == "crop":
        x0, y0, x1, y1 = [float(v) for v in sys.argv[3].split(",")]
        k = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
        c = im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))
        if k != 1.0:
            c = c.resize((int(c.width * k), int(c.height * k)), Image.LANCZOS)
        c.save(sys.argv[4])
        print(c.size)


if __name__ == "__main__":
    main()
