# PPTX 한 장의 도형을 묶음(그룹) 변환을 풀어 장 기준 절대 자리(cm)로 늘어놓는다 — 도형으로 그린 표 · 틀을 값으로 옮길 때 쓴다
#   python -X utf8 -I pptx_flat.py <파일.pptx> <장 번호> <출력.json> [--layout]
#   --layout 을 붙이면 그 장이 쓰는 배치 틀의 도형을 뽑는다
# 출력에는 도형마다 자리 · 크기 · 꼴 · 채움 · 선 · 그림자 값 · 글 상자 여백 · 문단(앞 4글자 · 글자 수 · 런의 크기 · 굵기 · 색 · 글꼴 · 자간)이 들어간다
# 원본 글이 조금 들어가므로 출력은 작업자료 폴더(레포에 올리지 않는 곳)에만 둔다. 표준 라이브러리만 쓴다
import io, json, os, sys, zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_dump as D

A, P, R = D.A, D.P, D.R
EMU = 360000.0


def cm(v):
    return round(v / EMU, 3)


def effects(sp_pr):
    out = []
    eff = sp_pr.find(A + "effectLst") if sp_pr is not None else None
    if eff is None:
        return out
    for e in eff:
        d = {"k": e.tag.replace(A, "")}
        for k in ("blurRad", "dist", "dir", "algn", "rad", "sx", "sy"):
            if e.get(k) is not None:
                d[k] = e.get(k)
        c = D.color(e)
        if c:
            d["c"] = c
        out.append(d)
    return out


def grad(sp_pr):
    g = sp_pr.find(A + "gradFill") if sp_pr is not None else None
    if g is None:
        return None
    d = {"stops": [[gs.get("pos"), D.color(gs)] for gs in g.iter(A + "gs")]}
    lin = g.find(A + "lin")
    if lin is not None:
        d["ang"] = lin.get("ang")
    path = g.find(A + "path")
    if path is not None:
        d["path"] = path.get("path")
    return d


def run_list(tx):
    out = []
    if tx is None:
        return out
    for p in tx.findall(A + "p"):
        ppr = p.find(A + "pPr")
        text = "".join(t.text or "" for t in p.iter(A + "t"))
        d = {"n": len(text), "head": text[:4], "br": len(p.findall(A + "br"))}
        if ppr is not None:
            for k in ("lvl", "marL", "indent", "algn"):
                if ppr.get(k) is not None:
                    d[k] = ppr.get(k)
            for k in ("lnSpc", "spcBef", "spcAft"):
                s = ppr.find(A + k)
                if s is not None and len(s):
                    d[k] = s[0].tag.replace(A, "") + "=" + str(s[0].get("val"))
            b = D.bullet(ppr)
            if b:
                d["bu"] = b
        runs = []
        for r in p.findall(A + "r"):
            rd = D.rpr(r.find(A + "rPr"))
            rpr = r.find(A + "rPr")
            if rpr is not None:
                ef = rpr.find(A + "effectLst")
                if ef is not None and len(ef):
                    rd["effect"] = effects(rpr)
                ln = rpr.find(A + "ln")
                if ln is not None:
                    rd["outline"] = D.line(ln)
            rd["n"] = len("".join(t.text or "" for t in r.iter(A + "t")))
            runs.append(rd)
        merged = []
        for rd in runs:
            key = {k: v for k, v in rd.items() if k != "n"}
            if merged and {k: v for k, v in merged[-1].items() if k != "n"} == key:
                merged[-1]["n"] += rd["n"]
            else:
                merged.append(rd)
        d["runs"] = merged
        end = p.find(A + "endParaRPr")
        if end is not None and not merged:
            d["end"] = D.rpr(end)
        out.append(d)
    return out


def own_xfrm(node, tag):
    pr = node.find(P + ("grpSpPr" if tag == "grpSp" else "spPr"))
    if pr is None and tag == "graphicFrame":
        x = node.find(P + "xfrm")
    else:
        x = pr.find(A + "xfrm") if pr is not None else None
    if x is None:
        return None
    off, ext = x.find(A + "off"), x.find(A + "ext")
    if off is None or ext is None:
        return None
    d = {"x": int(off.get("x")), "y": int(off.get("y")), "w": int(ext.get("cx")), "h": int(ext.get("cy"))}
    for k in ("rot", "flipH", "flipV"):
        if x.get(k):
            d[k] = x.get(k)
    co, ce = x.find(A + "chOff"), x.find(A + "chExt")
    if co is not None and ce is not None:
        d["ch"] = [int(co.get("x")), int(co.get("y")), int(ce.get("cx")), int(ce.get("cy"))]
    return d


def flat(nodes, rel, tf, path, out):
    # tf = (ox, oy, sx, sy): 절대 = o + 값 * s
    for node in nodes:
        tag = node.tag.replace(P, "")
        if tag not in ("sp", "pic", "grpSp", "graphicFrame", "cxnSp"):
            continue
        x = own_xfrm(node, tag)
        nv = node.find(".//" + P + "cNvPr")
        name = nv.get("name") if nv is not None else ""
        if x is None:
            box = None
        else:
            box = [tf[0] + x["x"] * tf[2], tf[1] + x["y"] * tf[3], x["w"] * tf[2], x["h"] * tf[3]]
        if tag == "grpSp":
            if x is None or "ch" not in x:
                ntf = tf
            else:
                ch = x["ch"]
                sx = x["w"] / ch[2] if ch[2] else 1.0
                sy = x["h"] / ch[3] if ch[3] else 1.0
                # 절대 = tf.o + (x.off + (값 - chOff) * s) * tf.s
                ntf = (tf[0] + (x["x"] - ch[0] * sx) * tf[2], tf[1] + (x["y"] - ch[1] * sy) * tf[3], tf[2] * sx, tf[3] * sy)
            gi = len(out)
            out.append({"k": "grpSp", "name": name, "path": path, "box": [cm(v) for v in box] if box else None, "rot": (x or {}).get("rot")})
            flat(list(node), rel, ntf, path + [gi], out)
            continue
        d = {"k": tag, "name": name, "path": path, "box": [cm(v) for v in box] if box else None}
        if x:
            for k in ("rot", "flipH", "flipV"):
                if x.get(k):
                    d[k] = x[k]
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
                cg = sp_pr.find(A + "custGeom")
                pl = cg.find(A + "pathLst")
                paths = []
                if pl is not None:
                    for pth in pl.findall(A + "path"):
                        seg = []
                        for c in pth:
                            t = c.tag.replace(A, "")
                            pts = [(pt.get("x"), pt.get("y")) for pt in c.findall(A + "pt")]
                            seg.append([t, pts])
                        paths.append({"w": pth.get("w"), "h": pth.get("h"), "seg": seg[:40], "nseg": len(seg)})
                d["paths"] = paths
            f = D.fill(sp_pr)
            if f:
                d["fill"] = f
            gr = grad(sp_pr)
            if gr:
                d["grad"] = gr
            ln = D.line(sp_pr)
            if ln:
                d["line"] = ln
            ef = effects(sp_pr)
            if ef:
                d["effect"] = ef
            sc = sp_pr.find(A + "scene3d")
            s3 = sp_pr.find(A + "sp3d")
            if s3 is not None:
                bt = s3.find(A + "bevelT")
                d["sp3d"] = {"bevelT": dict(bt.attrib) if bt is not None else None, "mat": s3.get("prstMaterial")}
            if sc is not None:
                lr = sc.find(A + "lightRig")
                d["light"] = dict(lr.attrib) if lr is not None else None
        st = node.find(P + "style")
        if st is not None:
            d["styleRef"] = {c.tag.replace(A, ""): (c.get("idx"), D.color(c)) for c in st}
        if tag == "pic":
            blip = node.find(".//" + A + "blip")
            if blip is not None and blip.get(R + "embed") in rel:
                d["media"] = rel[blip.get(R + "embed")][1].rsplit("/", 1)[-1]
            sr = node.find(".//" + A + "srcRect")
            if sr is not None:
                d["crop"] = dict(sr.attrib)
        tx = node.find(P + "txBody")
        if tx is not None:
            ps = run_list(tx)
            if any(p["n"] for p in ps):
                d["p"] = ps
                d["text"] = "/".join("".join(t.text or "" for t in p.iter(A + "t")) for p in tx.findall(A + "p"))
            b = tx.find(A + "bodyPr")
            if b is not None:
                d["body"] = dict(b.attrib)
                for k in ("normAutofit", "spAutoFit", "noAutofit"):
                    if b.find(A + k) is not None:
                        d["body"]["fit"] = k
        if tag == "graphicFrame":
            tbl = node.find(".//" + A + "tbl")
            if tbl is not None:
                d["table"] = D.table(tbl)
        out.append(d)


def main(src, no, dst, layout):
    z = zipfile.ZipFile(src)
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    prel = D.rels(z, "ppt/presentation.xml")
    ids = list(pres.iter(P + "sldId"))
    part = prel[ids[no - 1].get(R + "id")][1]
    rel = D.rels(z, part)
    if layout:
        part = [t for k, t in rel.values() if k == "slideLayout"][0]
        rel = D.rels(z, part)
    root = ET.fromstring(z.read(part))
    st = root.find(".//" + P + "spTree")
    out = []
    flat(list(st), rel, (0.0, 0.0, 1.0, 1.0), [], out)
    io.open(dst, "w", encoding="utf-8", newline="\n").write(json.dumps({"part": part, "shapes": out}, ensure_ascii=False, indent=0))
    print(part, "도형", len(out))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], "--layout" in sys.argv)
