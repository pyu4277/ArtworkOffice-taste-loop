# pptx 한 장의 도형을 한 줄씩 줄여 보인다 — 그룹 변환을 풀어 장 기준 자리(cm)로, 회전 · 뒤집기 · 테마 색 풀이까지
#   python -X utf8 -I 도구/pptx_shapes.py <pptx> <장 번호> [가장 작은 너비 cm]
# 한 줄: 종류 x,y w×h [rot] geom(adj) 채움 선 | 글(문단 수/글자 수 크기 굵기 색 자간 맞춤 줄간격 기호 여백)
#   회전한 도형은 돌리기 전 자리와 「보이는 자리」를 함께 보임 · 그룹 안 도형은 앞에 g 표시와 그룹 비례(가로 × 세로)
#   색: 테마 색은 lumMod · lumOff · tint · shade 를 풀어 hex 로(풀이 값 뒤에 원래 표기) · 글 내용은 찍지 않음(글자 수만)
import colorsys, sys, zipfile, posixpath
import xml.etree.ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU = 360000.0
z = zipfile.ZipFile(sys.argv[1])
no = int(sys.argv[2])
minw = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0


def rels(name):
    d, f = posixpath.split(name)
    rn = d + "/_rels/" + f + ".rels"
    out = {}
    if rn in z.namelist():
        for r in ET.fromstring(z.read(rn)):
            out[r.get("Id")] = (r.get("Type").rsplit("/", 1)[-1], posixpath.normpath(posixpath.join(d, r.get("Target"))))
    return out


sname = "ppt/slides/slide%d.xml" % no
srel = rels(sname)
layout = [t for k, t in srel.values() if k == "slideLayout"][0]
master = [t for k, t in rels(layout).values() if k == "slideMaster"][0]
theme = [t for k, t in rels(master).values() if k == "theme"][0]
tx = ET.fromstring(z.read(theme))
SCHEME = {}
for el in tx.find(A + "themeElements").find(A + "clrScheme"):
    c = el[0]
    SCHEME[el.tag.replace(A, "")] = c.get("lastClr") or c.get("val")
MAP = {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}
PRST = {"black": "000000", "white": "FFFFFF", "red": "FF0000", "yellow": "FFFF00", "blue": "0000FF", "green": "008000"}


def color(el):
    """solidFill 따위 안의 색 원소 하나 → 'HEX(원래 표기)'"""
    if el is None:
        return "?"
    c = None
    for ch in el:
        if ch.tag in (A + "srgbClr", A + "schemeClr", A + "prstClr", A + "sysClr"):
            c = ch
            break
    if c is None:
        return "?"
    kind = c.tag.replace(A, "")
    if kind == "srgbClr":
        hexv, src = c.get("val"), ""
    elif kind == "schemeClr":
        v = c.get("val")
        hexv, src = SCHEME.get(MAP.get(v, v), "000000"), v
    elif kind == "prstClr":
        hexv, src = PRST.get(c.get("val"), "000000"), c.get("val")
    else:
        hexv, src = c.get("lastClr") or "000000", "sys"
    r, g, b = [int(hexv[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    mods = []
    alpha = None
    for m in c:
        t, val = m.tag.replace(A, ""), int(m.get("val", "0")) / 100000.0
        if t == "alpha":
            alpha = val
            continue
        mods.append("%s%d" % (t, round(val * 100)))
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        if t == "lumMod":
            l = l * val
        elif t == "lumOff":
            l = l + val
        elif t == "tint":
            r, g, b = [x + (1 - x) * (1 - val) for x in (r, g, b)]
            continue
        elif t == "shade":
            r, g, b = [x * val for x in (r, g, b)]
            continue
        else:
            continue
        r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l)), s)
    out = "%02X%02X%02X" % tuple(int(round(max(0, min(1, x)) * 255)) for x in (r, g, b))
    if src or mods:
        out += "(" + " ".join([src] + mods).strip() + ")"
    if alpha is not None:
        out += "@%d%%" % round(alpha * 100)
    return out


def fill_of(sp):
    if sp is None:
        return "-"
    if sp.find(A + "noFill") is not None:
        return "없음"
    f = sp.find(A + "solidFill")
    if f is not None:
        return color(f)
    g = sp.find(A + "gradFill")
    if g is not None:
        stops = ["%s:%s" % (int(gs.get("pos")) // 1000, color(gs)) for gs in g.find(A + "gsLst")]
        lin = g.find(A + "lin")
        return "grad[" + " ".join(stops) + "]" + ("@%d°" % (int(lin.get("ang")) // 60000) if lin is not None else "@path")
    if sp.find(A + "blipFill") is not None:
        return "그림 채움"
    if sp.find(A + "pattFill") is not None:
        return "무늬 채움"
    return "(물려받음)"


def line_of(sp, style):
    ln = sp.find(A + "ln") if sp is not None else None
    if ln is None:
        if style is not None and style.find(A + "lnRef") is not None and style.find(A + "lnRef").get("idx") != "0":
            return "선(style lnRef %s %s)" % (style.find(A + "lnRef").get("idx"), color(style.find(A + "lnRef")))
        return "선-"
    if ln.find(A + "noFill") is not None:
        return "선 없음"
    w = ln.get("w")
    f = ln.find(A + "solidFill")
    d = ln.find(A + "prstDash")
    return "선 %spt %s%s" % (("%.2f" % (int(w) / 12700.0)).rstrip("0").rstrip(".") if w else "?", color(f) if f is not None else "(색 물려받음)", " " + d.get("val") if d is not None and d.get("val") != "solid" else "")


def text_of(txb):
    if txb is None:
        return ""
    ps = txb.findall(A + "p")
    n = 0
    sig = []
    for p in ps:
        ppr = p.find(A + "pPr")
        runs = p.findall(A + "r")
        chars = sum(len((r.find(A + "t").text or "")) for r in runs if r.find(A + "t") is not None)
        n += chars
        if not chars:
            continue
        bits = []
        for r in runs:
            rp = r.find(A + "rPr")
            if rp is None:
                bits.append("기본")
                continue
            b = "%s%s" % ((("%g" % (int(rp.get("sz")) / 100.0)) + "pt") if rp.get("sz") else "?pt", "B" if rp.get("b") == "1" else "")
            f = rp.find(A + "solidFill")
            if f is not None:
                b += " " + color(f)
            elif rp.find(A + "gradFill") is not None:
                b += " grad"
            if rp.get("spc"):
                b += " 자간%g" % (int(rp.get("spc")) / 100.0)
            if rp.find(A + "effectLst") is not None and len(rp.find(A + "effectLst")):
                b += " 효과"
            bits.append(b)
        uniq = []
        for b in bits:
            if b not in uniq:
                uniq.append(b)
        pp = ""
        if ppr is not None:
            if ppr.get("algn"):
                pp += " " + ppr.get("algn")
            if ppr.get("marL") or ppr.get("indent"):
                pp += " marL%.2f/ind%.2f" % (int(ppr.get("marL", "0")) / EMU, int(ppr.get("indent", "0")) / EMU)
            ls = ppr.find(A + "lnSpc")
            if ls is not None and ls[0].get("val") != "100000":
                pp += " 줄%s" % (ls[0].get("val")[:-3] + "%" if ls[0].tag == A + "spcPct" else "%gpt" % (int(ls[0].get("val")) / 100.0))
            bu = ppr.find(A + "buChar")
            if bu is not None:
                f = ppr.find(A + "buFont")
                pp += " 기호[%s U+%04X]" % (f.get("typeface") if f is not None else "", ord(bu.get("char")[0]))
            if ppr.find(A + "buAutoNum") is not None:
                pp += " 번호[%s]" % ppr.find(A + "buAutoNum").get("type")
            if ppr.get("lvl"):
                pp += " lvl%s" % ppr.get("lvl")
        s = "%d자 %s%s" % (chars, " / ".join(uniq[:3]), pp)
        sig.append(s)
    body = txb.find(A + "bodyPr")
    ins = ""
    if body is not None:
        a = [body.get(k) for k in ("lIns", "tIns", "rIns", "bIns")]
        if any(v is not None for v in a):
            ins = " 여백[" + " ".join("%.2f" % (int(v) / EMU) if v is not None else "·" for v in a) + "]"
        if body.get("anchor"):
            ins += " 세로" + body.get("anchor")
        if body.get("vert") and body.get("vert") != "horz":
            ins += " 세로쓰기" + body.get("vert")
    # 같은 꼴 문단은 묶어 센다
    cnt = []
    for s in sig:
        key = s.split("자 ", 1)[1]
        for c in cnt:
            if c[0] == key:
                c[1] += 1
                c[2].append(s.split("자 ", 1)[0])
                break
        else:
            cnt.append([key, 1, [s.split("자 ", 1)[0]]])
    if not cnt:
        return (" | 글 없음" + ins) if ins else ""
    return " | 글 %d문단 %d자%s: " % (len([s for s in sig]), n, ins) + " ; ".join("%s ×%d(%s자)" % (k, c, ",".join(l[:6])) for k, c, l in cnt[:6])


def xfrm_of(el):
    for path in (P + "spPr", P + "grpSpPr", P + "xfrm"):
        sp = el.find(path)
        if sp is not None:
            x = sp if path == P + "xfrm" else sp.find(A + "xfrm")
            if x is not None:
                return x
    return None


def walk(tree, mat, depth, scale_note):
    for el in tree:
        tag = el.tag.replace(P, "")
        if tag not in ("sp", "pic", "grpSp", "graphicFrame", "cxnSp"):
            continue
        x = xfrm_of(el)
        if x is None:
            print("  " * depth + tag + " (자리 없음 — 배치 틀의 자리 표시자를 물려받음)" + text_of(el.find(P + "txBody")))
            continue
        off, ext = x.find(A + "off"), x.find(A + "ext")
        sx, sy, ox, oy = mat
        px, py = ox + sx * int(off.get("x")), oy + sy * int(off.get("y"))
        pw, ph = sx * int(ext.get("cx")), sy * int(ext.get("cy"))
        rot = int(x.get("rot", "0")) / 60000.0
        flip = ("H" if x.get("flipH") == "1" else "") + ("V" if x.get("flipV") == "1" else "")
        pos = "%.2f,%.2f %.2f×%.2f" % (px / EMU, py / EMU, pw / EMU, ph / EMU)
        if rot:
            pos += " rot%g°" % rot
            if abs(rot % 180 - 90) < 1:
                cx, cy = px + pw / 2, py + ph / 2
                pos += "(보이는 자리 %.2f,%.2f %.2f×%.2f)" % ((cx - ph / 2) / EMU, (cy - pw / 2) / EMU, ph / EMU, pw / EMU)
        if flip:
            pos += " 뒤집기" + flip
        if tag == "grpSp":
            ch = x.find(A + "chOff"), x.find(A + "chExt")
            gsx = pw / (sx * int(ch[1].get("cx"))) if int(ch[1].get("cx")) else 1
            gsy = ph / (sy * int(ch[1].get("cy"))) if int(ch[1].get("cy")) else 1
            note = "" if abs(gsx - 1) < 0.002 and abs(gsy - 1) < 0.002 else " 비례 %.3f×%.3f" % (gsx, gsy)
            if pw / EMU >= minw:
                print("  " * depth + "그룹 " + pos + note)
            m2 = (sx * gsx, sy * gsy, px - sx * gsx * int(ch[0].get("x")), py - sy * gsy * int(ch[0].get("y")))
            walk(el, m2, depth + 1, note)
            continue
        if pw / EMU < minw:
            continue
        sp = el.find(P + "spPr")
        style = el.find(P + "style")
        line = "  " * depth + tag + " " + pos
        if tag == "graphicFrame":
            tbl = el.find(".//" + A + "tbl")
            if tbl is not None:
                cols = [int(c.get("w")) / EMU * 1 for c in tbl.find(A + "tblGrid")]
                rows = [int(r.get("h")) / EMU for r in tbl.findall(A + "tr")]
                sid = tbl.find(A + "tblPr").find(A + "tableStyleId") if tbl.find(A + "tblPr") is not None else None
                line += " 표 %d줄×%d칸 열[%s] 줄[%s] 스타일 %s" % (len(rows), len(cols), " ".join("%.2f" % c for c in cols), " ".join("%.2f" % r for r in rows), sid.text[:9] if sid is not None else "없음")
            else:
                line += " 그래픽(차트 · 다이어그램 등)"
            print(line)
            continue
        geom = sp.find(A + "prstGeom") if sp is not None else None
        if geom is not None:
            adj = ["%s" % g.get("fmla").replace("val ", "") for g in geom.find(A + "avLst")] if geom.find(A + "avLst") is not None else []
            line += " " + geom.get("prst") + ("(" + ",".join(adj) + ")" if adj else "")
        elif sp is not None and sp.find(A + "custGeom") is not None:
            line += " custom"
        if tag == "pic":
            crop = el.find(P + "blipFill").find(A + "srcRect")
            line += " 그림" + (" 자름[%s]" % " ".join("%s%s" % (k, int(v) // 1000) for k, v in crop.attrib.items()) if crop is not None and crop.attrib else "")
        else:
            line += " 채움 " + fill_of(sp)
        line += " " + line_of(sp, style)
        eff = sp.find(A + "effectLst") if sp is not None else None
        if eff is not None and len(eff):
            line += " 효과[" + ",".join(e.tag.replace(A, "") for e in eff) + "]"
        if style is not None and tag == "sp" and fill_of(sp) == "(물려받음)":
            fr = style.find(A + "fillRef")
            line += " style채움 %s" % (color(fr) if fr is not None and fr.get("idx") != "0" else "없음")
        ph = el.find(".//" + P + "ph")
        if ph is not None:
            line += " 자리표시자[%s]" % (ph.get("type") or "body")
        line += text_of(el.find(P + "txBody"))
        print(line)


root = ET.fromstring(z.read(sname))
print("%d장 · 배치 틀 %s · 마스터 %s · 테마 %s" % (no, posixpath.basename(layout), posixpath.basename(master), posixpath.basename(theme)))
walk(root.find(P + "cSld").find(P + "spTree"), (1.0, 1.0, 0.0, 0.0), 0, "")
