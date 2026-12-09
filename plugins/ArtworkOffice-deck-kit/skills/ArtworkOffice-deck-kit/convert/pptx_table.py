# PPTX 한 장의 표 개체를 XML 에서 직접 읽어 자리 · 열 너비 · 줄 높이 · 칸마다의 채움 · 선 · 합친 칸 · 글 꼴을 보인다
#   python -X utf8 -I pptx_table.py <pptx> <장 번호…>
#   글은 첫 세 글자와 글자 수만 보인다(원본 글을 옮기지 않으려고)
import sys, zipfile, posixpath
import xml.etree.ElementTree as ET
from collections import Counter

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU = 360000.0


def cm(v):
    return round(int(v) / EMU, 2)


def color(el):
    if el is None:
        return None
    for k in ("srgbClr", "schemeClr", "prstClr", "sysClr"):
        c = el.find(A + k)
        if c is not None:
            mods = "".join(" %s=%s" % (m.tag.replace(A, ""), m.get("val")) for m in c)
            return (c.get("val") or c.get("lastClr") or "") + mods
    if el.find(A + "noFill") is not None:
        return "없음"
    return None


def line(el):
    if el is None:
        return None
    if el.find(A + "noFill") is not None:
        return "없음"
    w = el.get("w")
    dash = el.find(A + "prstDash")
    return "%spt %s%s" % (round(int(w) / 12700.0, 2) if w else "?", color(el.find(A + "solidFill")), " " + dash.get("val") if dash is not None and dash.get("val") != "solid" else "")


def main():
    z = zipfile.ZipFile(sys.argv[1])
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    rel = {r.get("Id"): posixpath.normpath(posixpath.join("ppt", r.get("Target"))) for r in ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))}
    slides = [rel[s.get(R + "id")] for s in pres.find(P + "sldIdLst")]
    for no in [int(a) for a in sys.argv[2:]]:
        root = ET.fromstring(z.read(slides[no - 1]))
        for gf in root.iter(P + "graphicFrame"):
            tbl = gf.find(".//" + A + "tbl")
            if tbl is None:
                continue
            x = gf.find(P + "xfrm")
            off, ext = x.find(A + "off"), x.find(A + "ext")
            cols = [cm(g.get("w")) for g in tbl.find(A + "tblGrid")]
            rows = tbl.findall(A + "tr")
            print("=== %d장 표  자리 %s, %s · 크기 %s x %s cm · %d줄 x %d칸" % (no, cm(off.get("x")), cm(off.get("y")), cm(ext.get("cx")), cm(ext.get("cy")), len(rows), len(cols)))
            print("   열 너비", cols, "합", round(sum(cols), 2))
            print("   줄 높이", [cm(r.get("h")) for r in rows], "합", round(sum(cm(r.get("h")) for r in rows), 2))
            pr = tbl.find(A + "tblPr")
            print("   tblPr", dict(pr.attrib) if pr is not None else None, "스타일", pr.findtext(A + "tableStyleId") if pr is not None else None)
            for ri, r in enumerate(rows):
                for ci, c in enumerate(r.findall(A + "tc")):
                    if c.get("hMerge") or c.get("vMerge"):
                        continue
                    tcpr = c.find(A + "tcPr")
                    fill = color(tcpr.find(A + "solidFill")) if tcpr is not None and tcpr.find(A + "solidFill") is not None else ("없음" if tcpr is not None and tcpr.find(A + "noFill") is not None else None)
                    lines = {k: line(tcpr.find(A + k)) for k in ("lnL", "lnR", "lnT", "lnB")} if tcpr is not None else {}
                    mar = {k: cm(tcpr.get(k)) for k in ("marL", "marR", "marT", "marB") if tcpr is not None and tcpr.get(k)}
                    paras = []
                    for p in c.iter(A + "p"):
                        ppr = p.find(A + "pPr")
                        runs = Counter()
                        text = ""
                        for rr in p.findall(A + "r"):
                            rp = rr.find(A + "rPr")
                            t = rr.findtext(A + "t") or ""
                            text += t
                            lat = rp.find(A + "latin") if rp is not None else None
                            key = "%s%s%s%s" % (int(rp.get("sz")) / 100.0 if rp is not None and rp.get("sz") else "?", " 굵게" if rp is not None and rp.get("b") == "1" else "",
                                                " 색 " + str(color(rp.find(A + "solidFill"))) if rp is not None and rp.find(A + "solidFill") is not None else "",
                                                " 자간 " + rp.get("spc") if rp is not None and rp.get("spc") else "") + (" " + lat.get("typeface") if lat is not None else "")
                            runs[key] += len(t)
                        if text.strip() or not paras:
                            ln = ppr.find(A + "lnSpc") if ppr is not None else None
                            lnv = (ln[0].get("val") if ln is not None and len(ln) else None)
                            paras.append("「%s」%d자 %s%s%s %s" % (text.strip()[:3], len(text), (ppr.get("algn") if ppr is not None and ppr.get("algn") else "l"),
                                                                 " marL=%s indent=%s" % (ppr.get("marL"), ppr.get("indent")) if ppr is not None and ppr.get("marL") else "",
                                                                 " 줄간격=%s" % lnv if lnv else "", dict(runs)))
                    span = ("" if not c.get("gridSpan") else " 가로합침 %s" % c.get("gridSpan")) + ("" if not c.get("rowSpan") else " 세로합침 %s" % c.get("rowSpan"))
                    print("   [%d,%d]%s 채움 %s · 세로맞춤 %s · 여백 %s · 선 %s" % (ri + 1, ci + 1, span, fill, tcpr.get("anchor") if tcpr is not None else None, mar or "기본", {k: v for k, v in lines.items() if v}))
                    for q in paras[:6]:
                        print("        ", q)


main()
