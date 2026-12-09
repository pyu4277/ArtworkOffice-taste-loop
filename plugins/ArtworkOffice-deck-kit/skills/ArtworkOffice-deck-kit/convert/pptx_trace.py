# pptx 의 XML 을 직접 읽어 「물려받는 값」과 개체 종류를 따라간다 — 설명에 실은 값이 XML 값인지, 물려받은 값인지, 그림에서 잰 값인지 가리는 데 씀
#   python -X utf8 -I 도구/pptx_trace.py <pptx> <부분> <장 번호…>
#   부분: kinds(장마다 개체 종류 수 · 큰 그림 · 차트 · 표) · groups(비례가 바뀐 그룹) · textcolor(색 지정 없는 글 조각이 물려받는 색)
#         (글 조각 → 문단의 defRPr → 도형 lstStyle → 도형 style → 마스터 기본 글 꼴 → 테마 차례로 보임 · 문단의 defRPr 은 파워포인트가 그릴 때 따르지 않는 것으로 알려져 있어 따로 보임)
#         lines(굵기 지정 없는 선이 물려받는 굵기) · tables(표 스타일 · 머리 칸의 직접 서식) · theme(테마 색 · 선 꼴 · 기본 글 꼴)
# 글 내용은 찍지 않는다(글자 수만) — 출력은 화면에서만 봄
import io, re, sys, zipfile, posixpath
import xml.etree.ElementTree as ET
from collections import Counter

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU = 360000.0

z = zipfile.ZipFile(sys.argv[1])
part = sys.argv[2]
nos = [int(x) for x in sys.argv[3:]]


def xml(name):
    return ET.fromstring(z.read(name))


def rels(name):
    d, b = posixpath.split(name)
    rn = d + "/_rels/" + b + ".rels"
    out = {}
    if rn in z.namelist():
        for r in xml(rn):
            t = r.get("Target")
            out[r.get("Id")] = (r.get("Type").rsplit("/", 1)[1], t if r.get("TargetMode") == "External" else posixpath.normpath(posixpath.join(d, t)))
    return out


pres = xml("ppt/presentation.xml")
prel = rels("ppt/presentation.xml")
slides = [prel[s.get(R + "id")][1] for s in pres.find(P + "sldIdLst")]


def chain(no):
    s = slides[no - 1]
    lay = [t for k, t in rels(s).values() if k == "slideLayout"][0]
    mas = [t for k, t in rels(lay).values() if k == "slideMaster"][0]
    thm = [t for k, t in rels(mas).values() if k == "theme"][0]
    return s, lay, mas, thm


def color_of(el):
    # solidFill 또는 색 요소를 글로
    if el is None:
        return None
    for c in el.iter():
        if c.tag == A + "srgbClr":
            return c.get("val")
        if c.tag == A + "schemeClr":
            mods = "".join(" %s=%s" % (m.tag.replace(A, ""), m.get("val")) for m in c)
            return "scheme:" + c.get("val") + mods
        if c.tag == A + "sysClr":
            return "sys:" + c.get("lastClr", c.get("val"))
        if c.tag == A + "prstClr":
            return "prst:" + c.get("val") + "".join(" %s=%s" % (m.tag.replace(A, ""), m.get("val")) for m in c)
    return None


def theme_info(thm):
    t = xml(thm)
    cs = t.find(".//" + A + "clrScheme")
    colors = {c.tag.replace(A, ""): color_of(c) for c in cs}
    lns = [(ln.get("w"), ln.find(A + "prstDash").get("val") if ln.find(A + "prstDash") is not None else None) for ln in t.findall(".//" + A + "lnStyleLst/" + A + "ln")]
    od = t.find(".//" + A + "objectDefaults")
    defs = {}
    if od is not None:
        for d in od:
            ln = d.find(".//" + A + "ln")
            defs[d.tag.replace(A, "")] = {"ln_w": ln.get("w") if ln is not None else None, "has_style": d.find(A + "style") is not None,
                                          "lnRef": d.find(".//" + A + "lnRef").get("idx") if d.find(".//" + A + "lnRef") is not None else None,
                                          "fontRef_color": color_of(d.find(".//" + A + "fontRef"))}
    return colors, lns, defs


def walk(tree, mat=(1.0, 1.0, 0.0, 0.0), depth=0, path=""):
    # 그룹 변환을 곱해 가며 도형을 낱낱이 — (요소, 가로 배율, 세로 배율, 그룹 깊이, 경로)
    for el in tree:
        tag = el.tag.replace(P, "")
        if tag == "grpSp":
            x = el.find(P + "grpSpPr/" + A + "xfrm")
            m = mat
            if x is not None and x.find(A + "chExt") is not None:
                off, ext, cho, che = x.find(A + "off"), x.find(A + "ext"), x.find(A + "chOff"), x.find(A + "chExt")
                sx = float(ext.get("cx")) / float(che.get("cx")) if float(che.get("cx")) else 1.0
                sy = float(ext.get("cy")) / float(che.get("cy")) if float(che.get("cy")) else 1.0
                m = (mat[0] * sx, mat[1] * sy, 0, 0)
            yield el, m[0], m[1], depth, path + "/grp"
            for r in walk(el, m, depth + 1, path + "/grp"):
                yield r
        elif tag in ("sp", "cxnSp", "pic", "graphicFrame"):
            yield el, mat[0], mat[1], depth, path + "/" + tag


def name_of(el):
    c = el.find(".//" + P + "cNvPr")
    return c.get("name") if c is not None else ""


def ext_cm(el):
    x = el.find(".//" + A + "xfrm")
    if x is None or x.find(A + "ext") is None:
        return None
    return float(x.find(A + "off").get("x")) / EMU, float(x.find(A + "off").get("y")) / EMU, float(x.find(A + "ext").get("cx")) / EMU, float(x.find(A + "ext").get("cy")) / EMU


for no in nos:
    s, lay, mas, thm = chain(no)
    root = xml(s)
    tree = root.find(P + "cSld/" + P + "spTree")
    items = list(walk(tree))
    print("=== %d장  %s · 배치 틀 %s · 마스터 %s · 테마 %s" % (no, posixpath.basename(s), posixpath.basename(lay), posixpath.basename(mas), posixpath.basename(thm)))
    if part == "kinds":
        c = Counter(p.rsplit("/", 1)[1] for el, sx, sy, d, p in items)
        print("   개체:", dict(c))
        for src, label in ((tree, "장"), (xml(lay).find(P + "cSld/" + P + "spTree"), "배치 틀"), (xml(mas).find(P + "cSld/" + P + "spTree"), "마스터")):
            for el, sx, sy, d, p in walk(src):
                tag = p.rsplit("/", 1)[1]
                e = ext_cm(el)
                if tag == "pic" and e and e[2] * e[3] > 30:
                    print("   [%s] 큰 그림 %.2f, %.2f · %.2f × %.2f cm(그룹 배율 %.3f × %.3f)" % (label, e[0], e[1], e[2], e[3], sx, sy))
                if tag == "graphicFrame":
                    g = el.find(".//" + A + "graphicData")
                    kind = g.get("uri").rsplit("/", 1)[1] if g is not None else "?"
                    print("   [%s] 그래픽 틀 — %s · %s" % (label, kind, "%.2f, %.2f · %.2f × %.2f cm" % e if e else ""))
            bg = (xml(lay) if label == "배치 틀" else xml(mas) if label == "마스터" else root).find(P + "cSld/" + P + "bg")
            if bg is not None:
                blip = bg.find(".//" + A + "blip")
                print("   [%s] 바탕 — %s" % (label, "그림 채움" if blip is not None else color_of(bg) or "그 밖"))
    elif part == "groups":
        seen = Counter()
        for el, sx, sy, d, p in items:
            if p.endswith("/grp"):
                continue
            if abs(sx - 1) > 0.005 or abs(sy - 1) > 0.005:
                seen["가로 %.3f × 세로 %.3f" % (sx, sy)] += 1
            else:
                seen["그대로(1 × 1)" if d else "그룹 밖"] += 1
        print("   ", " · ".join("%s — 도형 %d" % kv for kv in seen.most_common()))
    elif part == "textcolor":
        colors, lns, defs = theme_info(thm)
        m = xml(mas)
        cmap = m.find(P + "clrMap").attrib
        print("   테마 색 dk1 %s · lt1 %s · dk2 %s · tx1 → %s · 기본 글 상자(txDef) %s · 기본 도형(spDef) %s" % (colors.get("dk1"), colors.get("lt1"), colors.get("dk2"), cmap.get("tx1"), defs.get("txDef"), defs.get("spDef")))
        for nm in ("titleStyle", "bodyStyle", "otherStyle"):
            st = m.find(P + "txStyles/" + P + nm)
            l1 = st.find(A + "lvl1pPr/" + A + "defRPr") if st is not None else None
            print("   마스터 %s 1층 색 %s" % (nm, color_of(l1.find(A + "solidFill")) if l1 is not None and l1.find(A + "solidFill") is not None else "지정 없음"))
        dts = pres.find(P + "defaultTextStyle")
        l1 = dts.find(A + "lvl1pPr/" + A + "defRPr") if dts is not None else None
        print("   프레젠테이션 기본 글 꼴(defaultTextStyle) 1층 색 %s" % (color_of(l1.find(A + "solidFill")) if l1 is not None and l1.find(A + "solidFill") is not None else "지정 없음"))
        stat = Counter()
        for el, sx, sy, d, p in items:
            if not p.endswith("/sp"):
                continue
            ph = el.find(".//" + P + "ph")
            fref = el.find(P + "style/" + A + "fontRef")
            lst = el.find(P + "txBody/" + A + "lstStyle")
            lstc = color_of(lst.find(".//" + A + "solidFill")) if lst is not None and lst.find(".//" + A + "solidFill") is not None else None
            for para in el.findall(P + "txBody/" + A + "p"):
                dr = para.find(A + "pPr/" + A + "defRPr")
                drc = color_of(dr.find(A + "solidFill")) if dr is not None and dr.find(A + "solidFill") is not None else None
                for r in para.findall(A + "r"):
                    n = len((r.find(A + "t").text or "").strip()) if r.find(A + "t") is not None else 0
                    if not n:
                        continue
                    rp = r.find(A + "rPr")
                    own = color_of(rp.find(A + "solidFill")) if rp is not None and rp.find(A + "solidFill") is not None else None
                    bold = rp.get("b") if rp is not None else None
                    key = "굵게=%s · 조각 색 %s · 문단 defRPr 색 %s · 도형 lstStyle 색 %s · 도형 style 의 fontRef 색 %s · %s" % (
                        bold, own or "지정 없음", drc or "없음", lstc or "없음", color_of(fref) if fref is not None else "style 없음", "자리 표시자 " + str(ph.get("type")) if ph is not None else "자리 표시자 아님")
                    stat[key] += n
        for k, v in stat.most_common(14):
            print("   글자 %4d  %s" % (v, k))
    elif part == "lines":
        colors, lns, defs = theme_info(thm)
        print("   테마 선 꼴(lnStyleLst) 굵기 %s · 기본 선(lnDef) %s · 기본 도형(spDef) %s" % (" · ".join("%s EMU = %.2fpt" % (w, float(w) / 12700) for w, dsh in lns), defs.get("lnDef"), defs.get("spDef")))
        stat = Counter()
        for el, sx, sy, d, p in items:
            tag = p.rsplit("/", 1)[1]
            if tag not in ("sp", "cxnSp"):
                continue
            ln = el.find(P + "spPr/" + A + "ln")
            if ln is None or ln.find(A + "noFill") is not None:
                continue
            dash = ln.find(A + "prstDash")
            lref = el.find(P + "style/" + A + "lnRef")
            e = ext_cm(el)
            thin = e is not None and (e[2] < 0.02 or e[3] < 0.02)
            stat["%s%s · 굵기 %s · 점선 %s · 색 %s · style 의 lnRef %s · 그룹 배율 %.3f × %.3f" % (
                tag, "(선 꼴 도형)" if thin else "", ("%s EMU = %.2fpt" % (ln.get("w"), float(ln.get("w")) / 12700)) if ln.get("w") else "지정 없음",
                dash.get("val") if dash is not None else "없음", color_of(ln.find(A + "solidFill")), lref.get("idx") if lref is not None else "style 없음", sx, sy)] += 1
        for k, v in stat.most_common(16):
            print("   %3d  %s" % (v, k))
    elif part == "tables":
        names = {}
        if "ppt/tableStyles.xml" in z.namelist():
            ts = xml("ppt/tableStyles.xml")
            names = {t.get("styleId"): t.get("styleName") for t in ts}
            print("   tableStyles.xml 의 스타일:", names or "없음(기본 스타일만)", "· 기본", ts.get("def"))
        for el, sx, sy, d, p in items:
            tbl = el.find(".//" + A + "tbl")
            if tbl is None:
                continue
            pr = tbl.find(A + "tblPr")
            sid = pr.find(A + "tableStyleId").text if pr is not None and pr.find(A + "tableStyleId") is not None else None
            rows = tbl.findall(A + "tr")
            head = rows[0].findall(A + "tc")
            hb = Counter()
            for tc in head:
                tcp = tc.find(A + "tcPr")
                fill = color_of(tcp.find(A + "solidFill")) if tcp is not None and tcp.find(A + "solidFill") is not None else ("채움 없음" if tcp is not None and tcp.find(A + "noFill") is not None else "지정 없음")
                bolds = set(r.find(A + "rPr").get("b") for r in tc.iter(A + "r") if r.find(A + "rPr") is not None)
                hb["채움 %s · 굵게 %s" % (fill, "/".join(sorted(str(b) for b in bolds)) or "글 없음")] += 1
            print("   표 %d줄 × %d칸 · 스타일 id %s(%s) · tblPr 속성 %s · 머리 줄 칸: %s" % (len(rows), len(tbl.findall(A + "tblGrid/" + A + "gridCol")), sid, names.get(sid, "이 파일에 이름 없음"), dict(pr.attrib) if pr is not None else None, dict(hb)))
    elif part == "theme":
        colors, lns, defs = theme_info(thm)
        print("   색:", colors)
        print("   선 꼴:", lns)
        print("   기본 개체:", defs)
