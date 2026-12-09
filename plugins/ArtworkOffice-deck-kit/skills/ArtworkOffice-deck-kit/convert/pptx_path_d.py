# pptx_flat.py 가 만든 JSON 에서 자유 도형(custGeom)의 경로를 SVG 의 viewBox · d 값으로 바꿔 보인다
#   python -X utf8 -I pptx_path_d.py <flat.json> <도형 순번> [도형 순번 …] [--scale 0.001]
# 도형 하나를 HTML 안의 작은 SVG 로 옮길 때 쓴다(자리 · 크기는 그 도형의 box 값을 data-b 로 따로 넣는다)
import io, json, sys


def seg_d(p, sx, sy, ox, oy):
    out = []
    for name, pts in p["seg"]:
        q = " ".join("%.3f,%.3f" % (ox + float(x) * sx, oy + float(y) * sy) for x, y in pts)
        out.append({"moveTo": "M", "lnTo": "L", "cubicBezTo": "C", "quadBezTo": "Q"}.get(name, "") + q if name != "close" else "Z")
    return " ".join(out)


def group_svg(d, idxs, fill):
    # 도형 여럿을 한 SVG 로 묶는다 — viewBox 는 도형들을 감싸는 상자(cm x 100), 묶음의 상자 값도 함께 보인다
    shapes = [d["shapes"][i] for i in idxs]
    x0 = min(s["box"][0] for s in shapes)
    y0 = min(s["box"][1] for s in shapes)
    x1 = max(s["box"][0] + s["box"][2] for s in shapes)
    y1 = max(s["box"][1] + s["box"][3] for s in shapes)
    body = []
    for s in shapes:
        bx, by, bw, bh = s["box"]
        f = fill or (s.get("fill") or "000000")[:6]
        if s.get("geom") == "ellipse":
            body.append('<ellipse cx="%.2f" cy="%.2f" rx="%.2f" ry="%.2f"/>' % ((bx - x0 + bw / 2) * 100, (by - y0 + bh / 2) * 100, bw * 50, bh * 50))
            continue
        for p in s.get("paths") or []:
            sx, sy = bw * 100 / float(p["w"]), bh * 100 / float(p["h"])
            body.append('<path d="%s"/>' % seg_d(p, sx, sy, (bx - x0) * 100, (by - y0) * 100))
    print("묶음 상자 data-b=\"%.2f %.2f %.2f %.2f\"" % (x0, y0, x1 - x0, y1 - y0))
    print('<svg viewBox="0 0 %.1f %.1f" preserveAspectRatio="none" aria-hidden="true" focusable="false" fill="#%s" fill-rule="evenodd">%s</svg>' % ((x1 - x0) * 100, (y1 - y0) * 100, fill or "000000", "".join(body)))


def main():
    args = sys.argv[1:]
    if "--group" in args:
        i = args.index("--group")
        fill = None
        if "--fill" in args:
            j = args.index("--fill")
            fill = args[j + 1]
        d = json.load(io.open(args[0], encoding="utf-8"))
        idxs = []
        for a in args[i + 1:]:
            if a.startswith("--"):
                break
            if "-" in a:
                lo, hi = a.split("-")
                idxs += list(range(int(lo), int(hi) + 1))
            else:
                idxs.append(int(a))
        return group_svg(d, idxs, fill)
    k = 1.0
    if "--scale" in args:
        i = args.index("--scale")
        k = float(args[i + 1])
        del args[i:i + 2]
    d = json.load(io.open(args[0], encoding="utf-8"))
    for a in args[1:]:
        s = d["shapes"][int(a)]
        print("#%s box=%s rot=%s flipH=%s flipV=%s fill=%s line=%s" % (a, s.get("box"), s.get("rot"), s.get("flipH"), s.get("flipV"), s.get("fill"), s.get("line")))
        for p in s.get("paths") or []:
            out = []
            for name, pts in p["seg"]:
                q = " ".join("%g,%g" % (round(float(x) * k, 2), round(float(y) * k, 2)) for x, y in pts)
                if name == "moveTo":
                    out.append("M" + q)
                elif name == "lnTo":
                    out.append("L" + q)
                elif name == "cubicBezTo":
                    out.append("C" + q)
                elif name == "quadBezTo":
                    out.append("Q" + q)
                elif name == "close":
                    out.append("Z")
                else:
                    out.append("?" + name)
            print('  viewBox="0 0 %g %g" 경로 조각 %d' % (round(float(p["w"]) * k, 2), round(float(p["h"]) * k, 2), p.get("nseg", len(p["seg"]))))
            print("  d=" + " ".join(out))


if __name__ == "__main__":
    main()
