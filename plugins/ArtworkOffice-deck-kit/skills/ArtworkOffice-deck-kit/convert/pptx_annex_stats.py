# pptx_annex_survey.py 가 만든 json 을 읽어 붙임 문서 쪽의 ① 장별 구성 ② 기호별 문단 값의 가짓수 ③ 표 꼴을 센다
#   python -X utf8 -I 도구/pptx_annex_stats.py <survey.json> <부분> [장…]
#   부분: slides(장별 구성) · bullets(기호별 값) · tables(표마다 한 줄) · cells(표 안 문단 값) · heads(문단 첫머리 — 원본 글이 나오므로 화면에서만 봄)
import io, json, sys
from collections import Counter, defaultdict

CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮"
BLACK = "❶❷❸❹❺❻❼❽❾❿"
SYMS = "○●◦□■▣▪◆◇-–·ㆍ•⇨→‣▸▶※*<〈《(∙"


def sym_of(p):
    if p.get("bu"):
        return "bu:" + p["bu"]
    if p.get("buAuto"):
        return "auto:" + p["buAuto"]
    h = p["head"].lstrip(" 　\t")
    if not h:
        return "빈 줄"
    c = h[0]
    if c in CIRC:
        return "글자:①"
    if c in BLACK:
        return "글자:❶"
    if c in SYMS:
        return "글자:" + c
    if c.isdigit() and len(h) > 1 and h[1] in ".)":
        return "글자:1."
    return "기호 없음"


def main_run(p):
    rs = [r for r in p["runs"] if not r.get("ws") and r.get("sz")]
    if not rs:
        rs = [r for r in p["runs"] if r.get("sz")]
    if not rs:
        return {}
    return max(rs, key=lambda r: r["n"])


def walk(shapes, out):
    for s in shapes:
        if s["k"] == "grp":
            walk(s["kids"], out)
        else:
            out.append(s)


def top(counter, n=6):
    return " · ".join("%s×%d" % (k, v) for k, v in counter.most_common(n))


def main():
    data = json.load(io.open(sys.argv[1], encoding="utf-8"))
    part = sys.argv[2]
    only = set(sys.argv[3:])
    nos = [k for k in sorted(data, key=int) if not only or k in only]
    if part == "slides":
        for no in nos:
            flat = []
            walk(data[no]["shapes"], flat)
            sps = [s for s in flat if s["k"] == "sp" and s.get("p")]
            paras = [p for s in sps for p in s["p"] if p["n"]]
            tbls = [s for s in flat if s["k"] == "tbl"]
            pics = [s for s in flat if s["k"] == "pic"]
            tabs = [s for s in sps if s.get("fill") and s["fill"] not in ("none",) and s["x"] and s["x"][3] < 0.6]
            caps = [p for p in paras if p["head"].lstrip().startswith("<")]
            body = [p for p in paras if p["n"] > 8]
            big = [s for s in pics if s["x"] and s["x"][2] * s["x"][3] > 1.0]
            print("%s장 글상자 %d · 문단 %d(긴 것 %d · 글자 %d) · 표 %d%s · 그림 %d(큰 것 %d: %s) · 색 꼬리표 %d%s · 캡션 꼴 %d" % (
                no, len(sps), len(paras), len(body), sum(p["n"] for p in paras), len(tbls), "".join(" [%dx%d %.1fx%.1f]" % (len(t["cols"]), len(t["rows"]), t["x"][2], t["x"][3]) for t in tbls),
                len(pics), len(big), " ".join("%.1fx%.1f" % (s["x"][2], s["x"][3]) for s in big), len(tabs), "".join(" " + str(s["fill"]) for s in tabs), len(caps)))
    elif part in ("bullets", "heads"):
        groups = defaultdict(list)
        for no in nos:
            flat = []
            walk(data[no]["shapes"], flat)
            for s in flat:
                if s["k"] != "sp" or not s.get("p"):
                    continue
                for p in s["p"]:
                    if not p["n"]:
                        continue
                    groups[sym_of(p)].append((no, s, p))
        for sym, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            print("== %s  문단 %d · 나온 장 %d" % (sym, len(items), len(set(i[0] for i in items))))
            if part == "heads":
                print("   ", " | ".join("%s:%s" % (no, p["head"]) for no, s, p in items[:14]))
                continue
            text_x = Counter(round(s["x"][0] + s["ins"][0] + p["marL"], 2) for no, s, p in items)
            first_x = Counter(round(s["x"][0] + s["ins"][0] + p["marL"] + p["indent"], 2) for no, s, p in items)
            print("   왼쪽 여백(marL) %s" % top(Counter(p["marL"] for no, s, p in items), 8))
            print("   내어쓰기(indent) %s" % top(Counter(p["indent"] for no, s, p in items), 8))
            print("   장 기준 첫 줄 자리 %s" % top(first_x, 8))
            print("   장 기준 둘째 줄 자리 %s" % top(text_x, 8))
            mr = [main_run(p) for no, s, p in items]
            print("   글자 크기 %s / 굵게 %s / 색 %s" % (top(Counter(r.get("sz") for r in mr)), top(Counter(r.get("b") for r in mr)), top(Counter(r.get("c") for r in mr))))
            print("   글꼴 %s / 기호 글꼴 %s" % (top(Counter("%s|%s" % (r.get("latin"), r.get("ea")) for r in mr), 4), top(Counter(p.get("buFont") for no, s, p in items), 4)))
            print("   줄 간격 %s / 문단 앞 %s / 뒤 %s / 정렬 %s" % (top(Counter(p["lnSpc"] for no, s, p in items)), top(Counter(p["bef"] for no, s, p in items)), top(Counter(p["aft"] for no, s, p in items)), top(Counter(p["algn"] for no, s, p in items))))
            emph = Counter()
            for no, s, p in items:
                for r in p["runs"]:
                    if r.get("ws"):
                        continue
                    if r.get("b") == "1":
                        emph["굵게"] += 1
                    if r.get("u") not in (None, "none"):
                        emph["밑줄"] += 1
                    if r.get("c") not in (None, "prs:black", "000000"):
                        emph["색 " + str(r.get("c"))] += 1
                    if r.get("hl"):
                        emph["형광 " + str(r.get("hl"))] += 1
            print("   강조(런 수) %s" % top(emph, 8))
    elif part == "tables":
        for no in nos:
            flat = []
            walk(data[no]["shapes"], flat)
            for t in [s for s in flat if s["k"] == "tbl"]:
                cells = [c for r in t["rows"] for c in r["cells"]]
                lns = Counter()
                for c in cells:
                    for k in ("lnL", "lnR", "lnT", "lnB"):
                        v = c.get(k)
                        lns["없음" if v in (None, "none") else "%s %s %s%s" % (v["w"], v["c"], v["dash"], (" " + v["cmpd"]) if v.get("cmpd") else "")] += 1
                fills = Counter(str(c.get("fill")) for c in cells)
                head_fill = Counter(str(c.get("fill")) for c in t["rows"][0]["cells"])
                szs = Counter(main_run(p).get("sz") for c in cells for p in c["p"] if p["n"])
                hb = Counter(main_run(p).get("b") for c in t["rows"][0]["cells"] for p in c["p"] if p["n"])
                bb = Counter(main_run(p).get("b") for r in t["rows"][1:] for c in r["cells"] for p in c["p"] if p["n"])
                al = Counter(p["algn"] for r in t["rows"][1:] for c in r["cells"] for p in c["p"] if p["n"])
                mar = Counter(tuple(c.get("mar") or []) for c in cells)
                anc = Counter(c.get("anchor") for c in cells)
                merges = sum(1 for c in cells if c["span"] > 1 or c["rowSpan"] > 1)
                syms = Counter(sym_of(p) for c in cells for p in c["p"] if p["n"])
                multi = sum(1 for c in cells if len([p for p in c["p"] if p["n"]]) > 1)
                print("%s장 표 %d열 × %d줄 자리 %s · 열 %s · 줄 높이 %s" % (no, len(t["cols"]), len(t["rows"]), t["x"], t["cols"], [r["h"] for r in t["rows"]]))
                print("    선 %s" % top(lns, 5))
                print("    채움 %s / 첫 줄 채움 %s / 합친 칸 %d / 세로 맞춤 %s" % (top(fills, 4), top(head_fill, 3), merges, top(anc, 3)))
                print("    글자 %s / 첫 줄 굵게 %s / 본문 굵게 %s / 본문 정렬 %s" % (top(szs, 4), top(hb, 3), top(bb, 3), top(al, 4)))
                print("    칸 여백(왼 위 오 아래) %s" % top(mar, 4))
                print("    칸 안 기호 %s / 여러 문단 칸 %d" % (top(syms, 8), multi))
    elif part == "cells":
        groups = defaultdict(list)
        for no in nos:
            flat = []
            walk(data[no]["shapes"], flat)
            for t in [s for s in flat if s["k"] == "tbl"]:
                for ri, r in enumerate(t["rows"]):
                    for c in r["cells"]:
                        for p in c["p"]:
                            if p["n"]:
                                groups[sym_of(p)].append((no, ri, c, p))
        for sym, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            mr = [main_run(p) for no, ri, c, p in items]
            print("== 표 안 %s  문단 %d · 장 %d" % (sym, len(items), len(set(i[0] for i in items))))
            print("   marL %s / indent %s" % (top(Counter(p["marL"] for no, ri, c, p in items), 6), top(Counter(p["indent"] for no, ri, c, p in items), 6)))
            print("   글자 %s / 굵게 %s / 정렬 %s / 줄 간격 %s / 문단 앞 %s" % (top(Counter(r.get("sz") for r in mr)), top(Counter(r.get("b") for r in mr)), top(Counter(p["algn"] for no, ri, c, p in items)), top(Counter(p["lnSpc"] for no, ri, c, p in items)), top(Counter(p["bef"] for no, ri, c, p in items))))


if __name__ == "__main__":
    main()
