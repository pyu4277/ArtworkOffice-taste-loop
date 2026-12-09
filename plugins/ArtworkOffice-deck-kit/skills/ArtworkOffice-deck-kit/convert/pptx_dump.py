# PPTX 를 풀어 장마다 도형 · 문단 · 표 · 그림의 꼴(자리 · 크기 · 글꼴 · 글자 크기 · 색 · 기호 · 들여쓰기 · 칸 색 · 테두리)을 JSON 으로 뽑는다
#   python -X utf8 -I pptx_dump.py <파일.pptx> <출력.json>
# 내용은 옮기지 않는다 — 문단마다 앞 3글자(기호를 알아보려고)와 글자 수만 남긴다. 표준 라이브러리만 쓴다
import io, json, re, sys, zipfile
import xml.etree.ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def rels(z, part):
    d, n = part.rsplit("/", 1)
    name = d + "/_rels/" + n + ".rels"
    out = {}
    if name in z.namelist():
        for r in ET.fromstring(z.read(name)):
            t = r.get("Target")
            if r.get("TargetMode") != "External":
                if t.startswith("/"):
                    t = t[1:]
                else:
                    parts = (d + "/" + t).split("/")
                    st = []
                    for x in parts:
                        if x == "..":
                            st.pop()
                        elif x != ".":
                            st.append(x)
                    t = "/".join(st)
            out[r.get("Id")] = (r.get("Type").rsplit("/", 1)[-1], t)
    return out


def color(node):
    if node is None:
        return None
    for c in node:
        tag = c.tag.replace(A, "")
        if tag == "srgbClr":
            v = c.get("val")
        elif tag == "schemeClr":
            v = "scheme:" + c.get("val")
        elif tag == "sysClr":
            v = "sys:" + (c.get("lastClr") or c.get("val"))
        elif tag == "prstClr":
            v = "prst:" + c.get("val")
        else:
            continue
        mods = []
        for m in c:
            mods.append(m.tag.replace(A, "") + "=" + (m.get("val") or ""))
        return v + ("(" + ",".join(mods) + ")" if mods else "")
    return None


def fill(sp_pr):
    if sp_pr is None:
        return None
    for c in sp_pr:
        tag = c.tag.replace(A, "")
        if tag == "solidFill":
            return color(c)
        if tag == "gradFill":
            stops = [str(g.get("pos")) + ":" + str(color(g)) for g in c.iter(A + "gs")]
            lin = c.find(A + "lin")
            return "grad[" + " ".join(stops) + "]" + ("@" + lin.get("ang") if lin is not None else "")
        if tag == "noFill":
            return "none"
        if tag == "blipFill":
            return "picture"
        if tag == "pattFill":
            return "pattern:" + str(c.get("prst"))
    return None


def line(node):
    if node is None:
        return None
    ln = node.find(A + "ln") if node.tag != A + "ln" else node
    if ln is None:
        return None
    if ln.find(A + "noFill") is not None:
        return "none"
    d = {"w": ln.get("w"), "c": color(ln.find(A + "solidFill"))}
    dash = ln.find(A + "prstDash")
    if dash is not None:
        d["dash"] = dash.get("val")
    if d["w"] is None and d["c"] is None and "dash" not in d:
        return None
    return d


def xfrm(node):
    x = node.find(".//" + A + "xfrm")
    if x is None:
        return None
    off, ext = x.find(A + "off"), x.find(A + "ext")
    if off is None or ext is None:
        return None
    r = [int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy"))]
    if x.get("rot"):
        r.append(int(x.get("rot")))
    return r


def bullet(ppr):
    if ppr is None:
        return None
    b = {}
    for c in ppr:
        tag = c.tag.replace(A, "")
        if tag == "buChar":
            b["char"] = c.get("char")
        elif tag == "buAutoNum":
            b["auto"] = c.get("type")
        elif tag == "buNone":
            b["none"] = True
        elif tag == "buFont":
            b["font"] = c.get("typeface")
        elif tag == "buClr":
            b["clr"] = color(c)
        elif tag == "buSzPct":
            b["szpct"] = c.get("val")
        elif tag == "buBlip":
            b["blip"] = True
    return b or None


def rpr(r):
    d = {}
    if r is None:
        return d
    for k in ("sz", "b", "i", "u", "spc"):
        if r.get(k) is not None:
            d[k] = r.get(k)
    c = color(r.find(A + "solidFill"))
    if c:
        d["c"] = c
    for t in ("latin", "ea"):
        f = r.find(A + t)
        if f is not None:
            d[t] = f.get("typeface")
    hl = r.find(A + "highlight")
    if hl is not None:
        d["hl"] = color(hl)
    return d


def paras(tx):
    out = []
    if tx is None:
        return out
    for p in tx.findall(A + "p"):
        ppr = p.find(A + "pPr")
        text = "".join(t.text or "" for t in p.iter(A + "t"))
        d = {"n": len(text), "head": text[:3]}
        if ppr is not None:
            for k in ("lvl", "marL", "indent", "algn"):
                if ppr.get(k) is not None:
                    d[k] = ppr.get(k)
            ls = ppr.find(A + "lnSpc")
            if ls is not None and len(ls):
                d["lnSpc"] = ls[0].tag.replace(A, "") + "=" + str(ls[0].get("val"))
            for k in ("spcBef", "spcAft"):
                s = ppr.find(A + k)
                if s is not None and len(s):
                    d[k] = s[0].tag.replace(A, "") + "=" + str(s[0].get("val"))
            b = bullet(ppr)
            if b:
                d["bu"] = b
        runs = []
        for r in p.findall(A + "r"):
            rd = rpr(r.find(A + "rPr"))
            rd["n"] = len("".join(t.text or "" for t in r.iter(A + "t")))
            runs.append(rd)
        if runs:
            # 같은 꼴의 이어진 런은 합친다
            merged = []
            for rd in runs:
                key = {k: v for k, v in rd.items() if k != "n"}
                if merged and {k: v for k, v in merged[-1].items() if k != "n"} == key:
                    merged[-1]["n"] += rd["n"]
                else:
                    merged.append(rd)
            d["runs"] = merged
        out.append(d)
    return out


def body_pr(tx):
    if tx is None:
        return None
    b = tx.find(A + "bodyPr")
    if b is None:
        return None
    d = {k: b.get(k) for k in ("anchor", "lIns", "tIns", "rIns", "bIns", "wrap", "vert") if b.get(k) is not None}
    for k in ("normAutofit", "spAutoFit", "noAutofit"):
        n = b.find(A + k)
        if n is not None:
            d["fit"] = k + ("" if not n.get("fontScale") else ":" + n.get("fontScale"))
    return d or None


def table(tbl):
    d = {"cols": [int(c.get("w")) for c in tbl.find(A + "tblGrid")], "rows": []}
    tp = tbl.find(A + "tblPr")
    if tp is not None:
        d["pr"] = {k: tp.get(k) for k in ("firstRow", "bandRow", "firstCol", "lastRow") if tp.get(k)}
        sid = tp.find(A + "tableStyleId")
        if sid is not None:
            d["style"] = sid.text
    for tr in tbl.findall(A + "tr"):
        row = {"h": int(tr.get("h")), "cells": []}
        for tc in tr.findall(A + "tc"):
            c = {}
            for k in ("gridSpan", "rowSpan", "hMerge", "vMerge"):
                if tc.get(k):
                    c[k] = tc.get(k)
            pr = tc.find(A + "tcPr")
            if pr is not None:
                for k in ("anchor", "marL", "marR", "marT", "marB"):
                    if pr.get(k) is not None:
                        c[k] = pr.get(k)
                f = fill(pr)
                if f:
                    c["fill"] = f
                for side in ("lnL", "lnR", "lnT", "lnB"):
                    ln = pr.find(A + side)
                    if ln is not None:
                        c[side] = line(ln)
            c["p"] = paras(tc.find(A + "txBody"))
            row["cells"].append(c)
        d["rows"].append(row)
    return d


def shape(node, rel):
    tag = node.tag.replace(P, "")
    d = {"k": tag}
    nv = node.find(".//" + P + "cNvPr")
    if nv is not None:
        d["name"] = nv.get("name")
    ph = node.find(".//" + P + "ph")
    if ph is not None:
        d["ph"] = (ph.get("type") or "body") + (":" + ph.get("idx") if ph.get("idx") else "")
    x = xfrm(node)
    if x:
        d["x"] = x
    if tag == "grpSp":
        d["kids"] = [shape(c, rel) for c in node if c.tag.replace(P, "") in ("sp", "pic", "grpSp", "graphicFrame", "cxnSp")]
        return d
    sp_pr = node.find(P + "spPr")
    if sp_pr is not None:
        g = sp_pr.find(A + "prstGeom")
        if g is not None:
            d["geom"] = g.get("prst")
            av = [gd.get("name") + "=" + gd.get("fmla") for gd in g.iter(A + "gd")]
            if av:
                d["adj"] = av
        elif sp_pr.find(A + "custGeom") is not None:
            d["geom"] = "custom"
        f = fill(sp_pr)
        if f:
            d["fill"] = f
        ln = line(sp_pr)
        if ln:
            d["line"] = ln
        eff = sp_pr.find(A + "effectLst")
        if eff is not None and len(eff):
            d["effect"] = [e.tag.replace(A, "") for e in eff]
    st = node.find(P + "style")
    if st is not None:
        d["styleRef"] = {c.tag.replace(A, ""): (c.get("idx"), color(c)) for c in st}
    if tag == "pic":
        blip = node.find(".//" + A + "blip")
        if blip is not None and blip.get(R + "embed") in rel:
            d["media"] = rel[blip.get(R + "embed")][1].rsplit("/", 1)[-1]
        if node.find(".//" + A + "videoFile") is not None:
            d["video"] = True
    if tag == "graphicFrame":
        tbl = node.find(".//" + A + "tbl")
        if tbl is not None:
            d["table"] = table(tbl)
        else:
            gd = node.find(".//" + A + "graphicData")
            d["graphic"] = gd.get("uri").rsplit("/", 1)[-1] if gd is not None else None
    tx = node.find(P + "txBody")
    if tx is not None:
        ps = paras(tx)
        if any(p["n"] for p in ps):
            d["p"] = ps
            bp = body_pr(tx)
            if bp:
                d["body"] = bp
    return d


def tree(z, part):
    root = ET.fromstring(z.read(part))
    rel = rels(z, part)
    st = root.find(".//" + P + "spTree")
    shapes = [shape(c, rel) for c in st if c.tag.replace(P, "") in ("sp", "pic", "grpSp", "graphicFrame", "cxnSp")]
    bg = root.find(".//" + P + "bg")
    d = {"shapes": shapes}
    if bg is not None:
        bp = bg.find(P + "bgPr")
        d["bg"] = fill(bp) if bp is not None else "ref"
    if root.find(".//" + P + "timing") is not None and root.find(".//" + P + "timing").find(".//" + P + "par") is not None:
        d["anim"] = True
    if root.find(P + "transition") is not None:
        d["transition"] = True
    return d, rel, root


def levels(node):
    out = {}
    if node is None:
        return out
    for lv in node:
        tag = lv.tag.replace(A, "")
        if not tag.startswith("lvl") and tag != "defPPr":
            continue
        d = {k: lv.get(k) for k in ("marL", "indent", "algn") if lv.get(k) is not None}
        b = bullet(lv)
        if b:
            d["bu"] = b
        d.update(rpr(lv.find(A + "defRPr")))
        out[tag] = d
    return out


def main(src, dst):
    z = zipfile.ZipFile(src)
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    prel = rels(z, "ppt/presentation.xml")
    sz = pres.find(P + "sldSz")
    out = {"size": [int(sz.get("cx")), int(sz.get("cy"))], "masters": [], "layouts": {}, "slides": []}
    th = [n for n in z.namelist() if re.match(r"ppt/theme/theme\d+\.xml$", n)]
    out["themes"] = {}
    for t in sorted(th):
        r = ET.fromstring(z.read(t))
        fs = r.find(".//" + A + "fontScheme")
        cs = r.find(".//" + A + "clrScheme")
        out["themes"][t.rsplit("/", 1)[-1]] = {
            "fonts": {k: {c.tag.replace(A, ""): c.get("typeface") for c in fs.find(A + k) if c.tag.replace(A, "") in ("latin", "ea")} for k in ("majorFont", "minorFont")} if fs is not None else None,
            "colors": {c.tag.replace(A, ""): color(c) for c in cs} if cs is not None else None,
        }
    for mid in pres.iter(P + "sldMasterId"):
        part = prel[mid.get(R + "id")][1]
        d, rel, root = tree(z, part)
        d["part"] = part.rsplit("/", 1)[-1]
        ts = root.find(P + "txStyles")
        if ts is not None:
            d["titleStyle"] = levels(ts.find(P + "titleStyle"))
            d["bodyStyle"] = levels(ts.find(P + "bodyStyle"))
            d["otherStyle"] = levels(ts.find(P + "otherStyle"))
        d["theme"] = [t for k, t in rel.values() if k == "theme"]
        out["masters"].append(d)
    for i, sid in enumerate(pres.iter(P + "sldId"), 1):
        part = prel[sid.get(R + "id")][1]
        d, rel, root = tree(z, part)
        lay = [t for k, t in rel.values() if k == "slideLayout"]
        d["no"] = i
        d["part"] = part.rsplit("/", 1)[-1]
        if root.get("show") == "0":
            d["hidden"] = True
        if lay:
            lname = lay[0].rsplit("/", 1)[-1]
            d["layout"] = lname
            if lname not in out["layouts"]:
                ld, lrel, lroot = tree(z, lay[0])
                cs = lroot.find(P + "cSld")
                ld["name"] = cs.get("name") if cs is not None else None
                ld["master"] = [t.rsplit("/", 1)[-1] for k, t in lrel.values() if k == "slideMaster"]
                out["layouts"][lname] = ld
        out["slides"].append(d)
    io.open(dst, "w", encoding="utf-8", newline="\n").write(json.dumps(out, ensure_ascii=False))
    print("장", len(out["slides"]), "· 배치 틀", len(out["layouts"]), "· 마스터", len(out["masters"]), "· 크기", out["size"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
