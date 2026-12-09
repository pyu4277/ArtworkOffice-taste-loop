# 붙임 문서 쪽의 값을 다시 센다 — 들여쓰기와 내어쓰기를 짝으로 · 기호 글꼴 · 줄 간격과 문단 앞의 짝 · 자간 · 글꼴 · 쪽 번호 도형 자리
#   python -X utf8 -I 도구/pptx_annex_recount.py <survey.json> [글꼴을 셀 장 번호]
# survey.json 은 pptx_annex_survey.py 가 만든 것(작업자료 폴더에만 둔다)
import io, json, re, sys
from collections import Counter, defaultdict

data = json.load(io.open(sys.argv[1], encoding="utf-8"))
font_slide = sys.argv[2] if len(sys.argv) > 2 else "73"


def walk(shapes, out):
    for s in shapes:
        if s["k"] == "grp":
            walk(s["kids"], out)
        else:
            out.append(s)


def top(counter, n=8):
    return " · ".join("%s × %d" % (k, v) for k, v in counter.most_common(n))


groups = defaultdict(list)
pageno = defaultdict(list)
spc_chars, spc_all = Counter(), 0
fonts = Counter()
insets = Counter()
for no in sorted(data, key=int):
    flat = []
    walk(data[no]["shapes"], flat)
    for s in flat:
        if s["k"] != "sp" or not s.get("p"):
            continue
        paras = [p for p in s["p"] if p["n"]]
        if len(paras) == 1 and re.fullmatch(r"-\s*\d*\s*-", paras[0]["head"].strip()):
            pageno["%.3f, %.3f · %.3f × %.3f" % tuple(s["x"])].append(no)
            continue
        if any(p.get("bu") for p in paras):
            insets["왼 %.3f · 위 %.3f · 오른 %.3f · 아래 %.3f" % tuple(s["ins"])] += 1
        for p in paras:
            if p.get("bu"):
                groups[p["bu"]].append(p)
            for r in p["runs"]:
                if r.get("ws"):
                    continue
                if p.get("bu"):
                    v = r.get("spc")
                    try:
                        v = float(v) if v not in (None, "") else 0.0
                    except ValueError:
                        v = 0.0
                    key = "0 ~ 0.09" if 0 <= v < 0.095 else "양수(0.1 이상)" if v > 0 else "−0.3 대(−0.25 ~ −0.35)" if -0.355 <= v <= -0.245 else "그 밖의 음수"
                    spc_chars[key] += r["n"]
                    spc_all += r["n"]
                if no == font_slide:
                    fonts["latin " + str(r.get("latin"))] += 1
                    fonts["ea " + str(r.get("ea"))] += 1

print("[기호별 — 들여쓰기 / 내어쓰기를 짝으로 센 문단 수]")
for bu, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    print("== %s  문단 %d" % (bu, len(items)))
    print("   짝:", top(Counter("%s / %s" % (p["marL"], p["indent"]) for p in items)))
    print("   기호 글꼴(짝마다):", top(Counter("%s / %s → %s" % (p["marL"], p["indent"], p.get("buFont")) for p in items), 6))
    print("   줄 간격 + 문단 앞:", top(Counter("%s + %s" % (p["lnSpc"], p["bef"]) for p in items), 6))
print()
print("[쪽 번호 도형 — 자리 · 크기마다 나온 장]")
for k, v in sorted(pageno.items(), key=lambda kv: -len(kv[1])):
    print("  ", k, "→", len(v), "장:", " ".join(v))
print()
print("[기호 문단의 자간 — 글자 수 기준]", " · ".join("%s %d%%" % (k, round(100.0 * v / spc_all)) for k, v in spc_chars.most_common()))
print("[%s장 글꼴 — 글 조각 수]" % font_slide, top(fonts, 10))
print("[기호 문단이 든 글 상자의 안 여백]", top(insets, 6))
