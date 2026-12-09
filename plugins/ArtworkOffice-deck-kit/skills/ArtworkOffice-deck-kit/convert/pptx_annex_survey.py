# 붙임 문서 쪽(세로 문서를 장에 붙인 쪽)을 장마다 훑어 ① 장의 구성 ② 문단마다 기호 · 들여쓰기 · 글자 값 ③ 표의 칸 값을 뽑는다
#   python -X utf8 -I 도구/pptx_annex_survey.py <pptx> <첫 장> <끝 장> <출력 json>
# 출력 json 에는 문단 첫머리 글자(기호를 가리려고 여덟 자까지)가 들어가므로 작업자료 폴더에만 둔다
import io, json, re, sys, zipfile
import xml.etree.ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU = 360000.0


def cm(v):
    return round(int(v) / EMU, 3)


def color(node):
    if node is None:
        return None
    for ch in node:
        tag = ch.tag.replace(A, "")
        if tag == "srgbClr":
            return ch.get("val")
        if tag in ("schemeClr", "prstClr", "sysClr"):
            mods = "".join("%s%s" % (m.tag.replace(A, "")[:3], m.get("val")) for m in ch)
            return "%s:%s%s" % (tag[:3], ch.get("val"), ("/" + mods) if mods else "")
    return None


def fill(pr):
    if pr is None:
        return None
    if pr.find(A + "noFill") is not None:
        return "none"
    sf = pr.find(A + "solidFill")
    if sf is not None:
        return color(sf)
    if pr.find(A + "gradFill") is not None:
        return "grad"
    if pr.find(A + "blipFill") is not None:
        return "pic"
    if pr.find(A + "pattFill") is not None:
        return "patt"
    return None


def line(ln):
    if ln is None:
        return None
    if ln.find(A + "noFill") is not None:
        return "none"
    dash = ln.find(A + "prstDash")
    return {"w": round(int(ln.get("w", "0")) / 12700.0, 2), "c": color(ln.find(A + "solidFill")), "dash": dash.get("val") if dash is not None else None, "cmpd": ln.get("cmpd")}


def para(p):
    ppr = p.find(A + "pPr")
    d = {"marL": 0.0, "indent": 0.0, "lvl": 0, "algn": None, "lnSpc": None, "bef": None, "aft": None, "bu": None, "buFont": None, "buAuto": None}
    if ppr is not None:
        d["marL"] = cm(ppr.get("marL", "0"))
        d["indent"] = cm(ppr.get("indent", "0"))
        d["lvl"] = int(ppr.get("lvl", "0"))
        d["algn"] = ppr.get("algn")
        for key, tag in (("lnSpc", "lnSpc"), ("bef", "spcBef"), ("aft", "spcAft")):
            n = ppr.find(A + tag)
            if n is not None and len(n):
                ch = n[0]
                d[key] = ("%" if ch.tag.endswith("spcPct") else "pt") + str(round(int(ch.get("val")) / (1000.0 if ch.tag.endswith("spcPct") else 100.0), 2))
        bc = ppr.find(A + "buChar")
        if bc is not None:
            d["bu"] = bc.get("char")
        bf = ppr.find(A + "buFont")
        if bf is not None:
            d["buFont"] = bf.get("typeface")
        ba = ppr.find(A + "buAutoNum")
        if ba is not None:
            d["buAuto"] = ba.get("type")
        tabs = ppr.find(A + "tabLst")
        if tabs is not None:
            d["tabs"] = [cm(t.get("pos", "0")) for t in tabs]
    runs = []
    text = ""
    for r in p:
        if r.tag == A + "r":
            t = r.find(A + "t")
            s = t.text if t is not None and t.text else ""
            rp = r.find(A + "rPr")
            g = {"n": len(s)}
            if rp is not None:
                g["sz"] = round(int(rp.get("sz")) / 100.0, 2) if rp.get("sz") else None
                g["b"] = rp.get("b")
                g["i"] = rp.get("i")
                g["u"] = rp.get("u")
                g["spc"] = round(int(rp.get("spc")) / 100.0, 2) if rp.get("spc") else None
                g["c"] = color(rp.find(A + "solidFill"))
                lat = rp.find(A + "latin")
                ea = rp.find(A + "ea")
                g["latin"] = lat.get("typeface") if lat is not None else None
                g["ea"] = ea.get("typeface") if ea is not None else None
                g["hl"] = color(rp.find(A + "highlight"))
            g["ws"] = s.strip() == ""
            runs.append(g)
            text += s
        elif r.tag == A + "br":
            text += "\n"
    d["n"] = len(text)
    d["head"] = text[:8]
    d["lead_ws"] = len(text) - len(text.lstrip(" 　\t"))
    d["lines"] = text.count("\n") + 1
    d["runs"] = runs
    return d


def xfrm(node):
    if node is None:
        return None
    off, ext = node.find(A + "off"), node.find(A + "ext")
    if off is None or ext is None:
        return None
    return [cm(off.get("x")), cm(off.get("y")), cm(ext.get("cx")), cm(ext.get("cy"))]


def shape(el, out, group=None):
    tag = el.tag.replace(P, "")
    if tag == "grpSp":
        gp = el.find(P + "grpSpPr")
        g = {"k": "grp", "x": xfrm(gp.find(A + "xfrm")) if gp is not None else None, "kids": []}
        for ch in el:
            shape(ch, g["kids"], g)
        out.append(g)
        return
    if tag == "sp":
        spPr = el.find(P + "spPr")
        tx = el.find(P + "txBody")
        geom = spPr.find(A + "prstGeom") if spPr is not None else None
        d = {"k": "sp", "x": xfrm(spPr.find(A + "xfrm")) if spPr is not None else None, "geom": geom.get("prst") if geom is not None else ("cust" if spPr is not None and spPr.find(A + "custGeom") is not None else None),
             "fill": fill(spPr), "ln": line(spPr.find(A + "ln")) if spPr is not None else None}
        if tx is not None:
            bp = tx.find(A + "bodyPr")
            d["ins"] = [cm(bp.get(k, "91440" if k in ("lIns", "rIns") else "45720")) for k in ("lIns", "tIns", "rIns", "bIns")] if bp is not None else None
            d["p"] = [para(p) for p in tx.findall(A + "p")]
        out.append(d)
    elif tag == "pic":
        spPr = el.find(P + "spPr")
        d = {"k": "pic", "x": xfrm(spPr.find(A + "xfrm")), "ln": line(spPr.find(A + "ln"))}
        out.append(d)
    elif tag == "cxnSp":
        spPr = el.find(P + "spPr")
        out.append({"k": "cxn", "x": xfrm(spPr.find(A + "xfrm")), "ln": line(spPr.find(A + "ln"))})
    elif tag == "graphicFrame":
        xf = el.find(P + "xfrm")
        d = {"k": "frame", "x": xfrm(xf)}
        tbl = el.find(".//" + A + "tbl")
        if tbl is not None:
            d["k"] = "tbl"
            tp = tbl.find(A + "tblPr")
            d["pr"] = dict(tp.attrib) if tp is not None else {}
            sid = tbl.find(A + "tblPr/" + A + "tableStyleId")
            d["style"] = sid.text if sid is not None else None
            d["cols"] = [cm(g.get("w")) for g in tbl.findall(A + "tblGrid/" + A + "gridCol")]
            rows = []
            for tr in tbl.findall(A + "tr"):
                cells = []
                for tc in tr.findall(A + "tc"):
                    pr = tc.find(A + "tcPr")
                    c = {"span": int(tc.get("gridSpan", "1")), "rowSpan": int(tc.get("rowSpan", "1")), "hM": tc.get("hMerge"), "vM": tc.get("vMerge")}
                    if pr is not None:
                        c["mar"] = [cm(pr.get(k, "91440" if k in ("marL", "marR") else "45720")) for k in ("marL", "marT", "marR", "marB")]
                        c["anchor"] = pr.get("anchor")
                        c["fill"] = fill(pr)
                        for k in ("lnL", "lnR", "lnT", "lnB"):
                            c[k] = line(pr.find(A + k))
                    txb = tc.find(A + "txBody")
                    c["p"] = [para(p) for p in txb.findall(A + "p")] if txb is not None else []
                    cells.append(c)
                rows.append({"h": cm(tr.get("h", "0")), "cells": cells})
            d["rows"] = rows
        out.append(d)


def main():
    path, first, last, outp = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    z = zipfile.ZipFile(path)
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    rels = ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
    rmap = {r.get("Id"): r.get("Target") for r in rels}
    ids = [s.get(R + "id") for s in pres.find(P + "sldIdLst")]
    res = {}
    for no in range(first, last + 1):
        part = "ppt/" + rmap[ids[no - 1]]
        root = ET.fromstring(z.read(part))
        shapes = []
        for el in root.find(P + "cSld/" + P + "spTree"):
            shape(el, shapes)
        res[no] = {"part": part, "shapes": shapes}
    io.open(outp, "w", encoding="utf-8", newline="\n").write(json.dumps(res, ensure_ascii=False))
    print("장", first, "~", last, "→", outp)


if __name__ == "__main__":
    main()
