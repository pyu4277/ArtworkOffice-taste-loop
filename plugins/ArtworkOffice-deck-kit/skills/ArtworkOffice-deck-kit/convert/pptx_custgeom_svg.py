# PPTX 한 장의 맨 위 묶음(그룹) 하나에 든 자유 도형(custGeom)을 16:9 무대(1920 x 1080 px) 좌표의 SVG 조각으로 옮긴다
#   python -X utf8 -I pptx_custgeom_svg.py <파일.pptx> <장 번호> <맨 위 도형 순번(0부터)> <출력.svg>
# 옮기는 규칙(양식 A 의 16:9 규칙과 같다)
#   - 묶음 바로 아래의 물체 하나하나는 크기를 세로 배율(51.4286 px/cm)로 지키고, 가운데 자리를 가로 배율(64.6465 px/cm)로 옮긴다
#   - 장 왼쪽 끝 · 오른쪽 끝에 붙은 물체는 그 끝에 붙인다. 장 너비를 다 쓰는 띠는 가로로 늘린다
# 표준 라이브러리만 쓴다
import colorsys, io, math, sys, zipfile
import xml.etree.ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU = 360000.0
UX, UY = 1920 / 29.7, 1080 / 21.0
SCHEME = {"bg1": "FFFFFF", "tx1": "000000", "lt1": "FFFFFF", "dk1": "000000", "accent3": "A5A5A5"}


def mul(m, n):
    a, b, c, d, e, f = m
    a2, b2, c2, d2, e2, f2 = n
    return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2, a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def apply(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def xf(node, grp):
    pr = node.find(P + ("grpSpPr" if grp else "spPr"))
    x = pr.find(A + "xfrm") if pr is not None else None
    if x is None:
        return None
    off, ext = x.find(A + "off"), x.find(A + "ext")
    d = {"x": float(off.get("x")), "y": float(off.get("y")), "w": float(ext.get("cx")), "h": float(ext.get("cy")), "rot": float(x.get("rot") or 0) / 60000.0, "fh": x.get("flipH") == "1", "fv": x.get("flipV") == "1"}
    co, ce = x.find(A + "chOff"), x.find(A + "chExt")
    if co is not None and ce is not None:
        d["ch"] = (float(co.get("x")), float(co.get("y")), float(ce.get("cx")), float(ce.get("cy")))
    return d


def local(d, cw, ch, cox=0.0, coy=0.0):
    # 안쪽 좌표(cox, coy 에서 시작하는 cw x ch)를 부모 좌표로 옮기는 행렬 — 자리 · 회전 · 뒤집기 · 배율
    sx = d["w"] / cw if cw else 1.0
    sy = d["h"] / ch if ch else 1.0
    m = (sx, 0, 0, sy, -cox * sx, -coy * sy)
    cx, cy = d["w"] / 2.0, d["h"] / 2.0
    if d["fh"]:
        m = mul((-1, 0, 0, 1, d["w"], 0), m)
    if d["fv"]:
        m = mul((1, 0, 0, -1, 0, d["h"]), m)
    if d["rot"]:
        t = math.radians(d["rot"])
        c, s = math.cos(t), math.sin(t)
        r = mul((1, 0, 0, 1, cx, cy), mul((c, s, -s, c, 0, 0), (1, 0, 0, 1, -cx, -cy)))
        m = mul(r, m)
    return mul((1, 0, 0, 1, d["x"], d["y"]), m)


def color(node):
    # (hex, alpha) 또는 None
    for c in node:
        tag = c.tag.replace(A, "")
        if tag == "srgbClr":
            v = c.get("val")
        elif tag == "schemeClr":
            v = SCHEME.get(c.get("val"), "808080")
        elif tag == "prstClr":
            v = {"black": "000000", "white": "FFFFFF"}.get(c.get("val"), "808080")
        else:
            continue
        r, g, b = [int(v[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        alpha = 1.0
        for m in c:
            t = m.tag.replace(A, "")
            val = float(m.get("val") or 0) / 100000.0
            if t == "lumMod":
                l *= val
            elif t == "lumOff":
                l += val
            elif t == "alpha":
                alpha = val
        r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, l)), s)
        return ("%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255)), alpha)
    return None


def fill_of(pr, inherited):
    if pr is None:
        return inherited
    if pr.find(A + "noFill") is not None:
        return None
    sf = pr.find(A + "solidFill")
    if sf is not None:
        return color(sf)
    if pr.find(A + "grpFill") is not None:
        return inherited
    return inherited


def paths(node, m, inherited, out):
    tag = node.tag.replace(P, "")
    if tag == "grpSp":
        d = xf(node, True)
        f = fill_of(node.find(P + "grpSpPr"), inherited)
        n = m
        if d is not None:
            ch = d.get("ch") or (0, 0, d["w"], d["h"])
            n = mul(m, local(d, ch[2], ch[3], ch[0], ch[1]))
        for c in node:
            paths(c, n, f, out)
        return
    if tag != "sp":
        return
    pr = node.find(P + "spPr")
    cg = pr.find(A + "custGeom") if pr is not None else None
    d = xf(node, False)
    if cg is None or d is None:
        return
    f = fill_of(pr, inherited)
    if f is None:
        return
    pl = cg.find(A + "pathLst")
    for pth in pl.findall(A + "path"):
        pw, ph = float(pth.get("w") or d["w"]), float(pth.get("h") or d["h"])
        n = mul(m, local(d, pw, ph))
        seg = []
        for c in pth:
            t = c.tag.replace(A, "")
            pts = [apply(n, float(pt.get("x")), float(pt.get("y"))) for pt in c.findall(A + "pt")]
            if t == "moveTo":
                seg.append(("M", pts))
            elif t == "lnTo":
                seg.append(("L", pts))
            elif t == "cubicBezTo":
                seg.append(("C", pts))
            elif t == "quadBezTo":
                seg.append(("Q", pts))
            elif t == "close":
                seg.append(("Z", []))
        out.append((f, seg))


def bbox(items):
    xs = [p[0] for f, seg in items for k, pts in seg for p in pts]
    ys = [p[1] for f, seg in items for k, pts in seg for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def main(src, no, idx, dst):
    z = zipfile.ZipFile(src)
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    rels = ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
    rid = {r.get("Id"): r.get("Target") for r in rels}
    part = "ppt/" + rid[list(pres.iter(P + "sldId"))[no - 1].get(R + "id")]
    root = ET.fromstring(z.read(part))
    tree = root.find(".//" + P + "spTree")
    tops = [c for c in tree if c.tag.replace(P, "") in ("sp", "pic", "grpSp", "graphicFrame", "cxnSp")]
    grp = tops[idx]
    gd = xf(grp, True)
    ch = gd.get("ch") or (0, 0, gd["w"], gd["h"])
    gm = local(gd, ch[2], ch[3], ch[0], ch[1])
    gfill = fill_of(grp.find(P + "grpSpPr"), None)
    slide_w = 29.7 * EMU
    lines, count = [], 0
    y_min = 1e9
    for child in grp:
        items = []
        paths(child, gm, gfill, items)
        if not items:
            continue
        x0, y0, x1, y1 = bbox(items)
        w = x1 - x0
        full = x0 <= 0.02 * EMU and x1 >= slide_w - 0.02 * EMU
        if full:
            f = lambda p: (p[0] / EMU * UX, p[1] / EMU * UY)
            how = "stretch"
        else:
            if x0 <= 0.02 * EMU:
                dx = x0 / EMU * UX - x0 / EMU * UY
                how = "left"
            elif x1 >= slide_w - 0.02 * EMU:
                dx = x1 / EMU * UX - x1 / EMU * UY
                how = "right"
            else:
                c = (x0 + x1) / 2.0
                dx = c / EMU * UX - c / EMU * UY
                how = "center"
            f = lambda p, dx=dx: (p[0] / EMU * UY + dx, p[1] / EMU * UY)
        y_min = min(y_min, y0 / EMU * UY)
        lines.append("<g data-how=\"%s\" data-src-cm=\"%.2f %.2f %.2f %.2f\">" % (how, x0 / EMU, y0 / EMU, w / EMU, (y1 - y0) / EMU))
        # 같은 채움끼리 한 path 로 묶는다
        by = {}
        order = []
        for fl, seg in items:
            if fl not in by:
                by[fl] = []
                order.append(fl)
            dd = []
            for k, pts in seg:
                if k == "Z":
                    dd.append("Z")
                else:
                    dd.append(k + " ".join("%.1f %.1f" % f(p) for p in pts))
            by[fl].append("".join(dd))
            count += 1
        for fl in order:
            op = "" if fl[1] >= 0.999 else " fill-opacity=\"%.2f\"" % fl[1]
            lines.append("<path fill=\"#%s\"%s d=\"%s\"/>" % (fl[0], op, "".join(by[fl])))
        lines.append("</g>")
    head = "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 1920 1080\" width=\"1920\" height=\"1080\" aria-hidden=\"true\" focusable=\"false\">"
    io.open(dst, "w", encoding="utf-8", newline="\n").write(head + "\n" + "\n".join(lines) + "\n</svg>\n")
    print("경로", count, "· 물체", sum(1 for l in lines if l.startswith("<g")), "· 맨 위 y(px) %.1f" % y_min)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
