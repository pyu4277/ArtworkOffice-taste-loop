# pptx_dump.py 가 만든 JSON 을 읽어 템플릿을 만드는 데 필요한 값을 모아 보여 준다
#   python -X utf8 -I pptx_summary.py <dump.json> <부분> [장 번호…]
#   부분: master · slides · bullets · sizes · tables · shapes · slide(장 번호를 준 장의 도형을 모두 보임)
import io, json, sys
from collections import Counter, defaultdict

EMU = 360000.0


def cm(v):
    return round(v / EMU, 2)


def walk(shapes):
    for s in shapes:
        yield s
        if s.get("kids"):
            for k in walk(s["kids"]):
                yield k


def sym(p):
    bu = p.get("bu") or {}
    if bu.get("char"):
        return "자동[" + bu["char"] + "]" + ("/" + bu["font"] if bu.get("font") else "")
    if bu.get("auto"):
        return "자동번호[" + bu["auto"] + "]"
    h = (p.get("head") or "").strip()
    if not h:
        return None
    c = h[0]
    if c.isalnum() and not ("①" <= c <= "⓿"):
        if len(h) > 1 and h[0].isdigit() and h[1] in ".)":
            return "글자[1" + h[1] + "]"
        return None
    if "가" <= c <= "힣":
        return None
    if c in "(「『\"'<[":
        return None
    return "글자[" + c + "]"


def first_run(p):
    r = (p.get("runs") or [{}])[0]
    return r


def master(d):
    print("크기", cm(d["size"][0]), "x", cm(d["size"][1]), "cm")
    for t, v in d["themes"].items():
        print("테마", t, v["fonts"], {k: c for k, c in (v["colors"] or {}).items()})
    for m in d["masters"]:
        print("== 마스터", m["part"], "배경", m.get("bg"), "도형", len(m["shapes"]))
        for k in ("titleStyle", "bodyStyle"):
            for lv, st in (m.get(k) or {}).items():
                print("  ", k, lv, st)
        for s in walk(m["shapes"]):
            print("   ", line_of(s))
    use = Counter(s.get("layout") for s in d["slides"])
    for name, l in d["layouts"].items():
        print("== 배치 틀", name, "「" + str(l.get("name")) + "」", "마스터", l.get("master"), "쓰인 장", use[name], [s["no"] for s in d["slides"] if s.get("layout") == name][:40])
        print("   배경", l.get("bg"))
        for s in walk(l["shapes"]):
            print("   ", line_of(s))


def line_of(s):
    x = s.get("x")
    pos = "(%s,%s %sx%s)" % tuple(cm(v) for v in x[:4]) if x else "(-)"
    bits = [s["k"], pos]
    for k in ("ph", "geom", "fill", "media"):
        if s.get(k):
            bits.append(k + "=" + str(s[k])[:90])
    if s.get("line"):
        bits.append("line=" + str(s["line"]))
    if s.get("adj"):
        bits.append("adj=" + ",".join(s["adj"])[:60])
    if s.get("effect"):
        bits.append("effect=" + ",".join(s["effect"]))
    if s.get("styleRef"):
        bits.append("styleRef=" + str({k: v[1] for k, v in s["styleRef"].items()}))
    if s.get("body"):
        bits.append("body=" + str(s["body"]))
    if s.get("table"):
        t = s["table"]
        bits.append("표 %dx%d" % (len(t["rows"]), len(t["cols"])))
    if s.get("p"):
        ps = [p for p in s["p"] if p["n"]]
        if ps:
            r = first_run(ps[0])
            bits.append("글 %d문단 %d자 sz=%s b=%s c=%s f=%s algn=%s 첫머리=%r" % (len(ps), sum(p["n"] for p in ps), r.get("sz"), r.get("b"), r.get("c"), r.get("ea") or r.get("latin"), ps[0].get("algn"), ps[0].get("head")))
    return " ".join(bits)


def slides(d):
    for s in d["slides"]:
        c = Counter()
        chars = 0
        for sh in walk(s["shapes"]):
            if sh["k"] == "pic":
                c["그림"] += 1
            elif sh.get("table"):
                c["표"] += 1
            elif sh["k"] == "grpSp":
                c["묶음"] += 1
            elif sh.get("graphic"):
                c["그래픽:" + str(sh["graphic"])] += 1
            elif sh.get("p"):
                c["글상자"] += 1
                chars += sum(p["n"] for p in sh["p"])
            else:
                c["도형"] += 1
        title = ""
        for sh in s["shapes"]:
            if sh.get("ph", "").startswith("title") and sh.get("p"):
                title = "제목 %d자" % sum(p["n"] for p in sh["p"])
        print("%2d %s %s 글자 %d %s%s%s" % (s["no"], d["layouts"].get(s.get("layout"), {}).get("name"), dict(c), chars, title, " 숨김" if s.get("hidden") else "", " 움직임" if s.get("anim") else ""))


def bullets(d):
    g = defaultdict(lambda: [0, set()])
    for s in d["slides"]:
        for sh in walk(s["shapes"]):
            cells = []
            if sh.get("table"):
                for r in sh["table"]["rows"]:
                    for c in r["cells"]:
                        cells.append(("표", c.get("p") or []))
            if sh.get("p"):
                cells.append(("글", sh["p"]))
            for where, ps in cells:
                for p in ps:
                    if not p["n"]:
                        continue
                    k = sym(p)
                    if not k:
                        continue
                    r = first_run(p)
                    key = (where, k, p.get("lvl", "0"), p.get("marL"), p.get("indent"), r.get("sz"), r.get("b"), r.get("c"), (p.get("bu") or {}).get("clr"))
                    g[key][0] += 1
                    g[key][1].add(s["no"])
    for key, (n, pages) in sorted(g.items(), key=lambda kv: -kv[1][0])[:90]:
        print(n, "회", "자리=%s 기호=%s lvl=%s marL=%s indent=%s sz=%s b=%s 글색=%s 기호색=%s" % key, "장", sorted(pages)[:14])


def sizes(d):
    sz, fonts, cols = Counter(), Counter(), Counter()
    for s in d["slides"]:
        for sh in walk(s["shapes"]):
            ps = list(sh.get("p") or [])
            if sh.get("table"):
                for r in sh["table"]["rows"]:
                    for c in r["cells"]:
                        ps += c.get("p") or []
            for p in ps:
                for r in p.get("runs") or []:
                    sz[r.get("sz")] += r["n"]
                    fonts[(r.get("latin"), r.get("ea"))] += r["n"]
                    cols[r.get("c")] += r["n"]
    print("글자 크기(글자 수)", sz.most_common(24))
    print("글꼴(latin, ea)", fonts.most_common(14))
    print("글자 색", cols.most_common(24))


def tables(d):
    for s in d["slides"]:
        for sh in walk(s["shapes"]):
            t = sh.get("table")
            if not t:
                continue
            rows = t["rows"]
            x = sh.get("x")
            print("== %d장 표 %dx%d 자리(%s) 열 너비 %s 줄 높이 %s pr=%s style=%s" % (s["no"], len(rows), len(t["cols"]), ",".join(str(cm(v)) for v in x[:4]) if x else "-", [cm(c) for c in t["cols"]], sorted(set(cm(r["h"]) for r in rows)), t.get("pr"), (t.get("style") or "")[:10]))
            for ri in (0, 1, 2, len(rows) - 1):
                if ri >= len(rows) or (ri == len(rows) - 1 and ri <= 2):
                    continue
                out = []
                for c in rows[ri]["cells"][:6]:
                    ps = [p for p in c.get("p") or [] if p["n"]]
                    r = first_run(ps[0]) if ps else {}
                    ln = c.get("lnB") or {}
                    out.append("[fill=%s sz=%s b=%s c=%s algn=%s anchor=%s lnB=%s/%s span=%s 첫=%r mar=%s]" % (c.get("fill"), r.get("sz"), r.get("b"), r.get("c"), ps[0].get("algn") if ps else None, c.get("anchor"), ln.get("w") if isinstance(ln, dict) else ln, ln.get("c") if isinstance(ln, dict) else "", c.get("gridSpan") or c.get("rowSpan") or "", (ps[0].get("head") if ps else ""), c.get("marL")))
                print("   줄", ri, " ".join(out))


def shapes(d):
    g = defaultdict(lambda: [0, set()])
    for s in d["slides"]:
        for sh in walk(s["shapes"]):
            if sh["k"] not in ("sp", "cxnSp"):
                continue
            ln = sh.get("line")
            key = (sh.get("geom"), (sh.get("fill") or "")[:60], str(ln) if ln else "", "글" if sh.get("p") else "")
            g[key][0] += 1
            g[key][1].add(s["no"])
    for key, (n, pages) in sorted(g.items(), key=lambda kv: -kv[1][0])[:70]:
        print(n, "개", "꼴=%s 채움=%s 선=%s %s" % key, "장", sorted(pages)[:12], "…" if len(pages) > 12 else "")


def slide(d, nos):
    for s in d["slides"]:
        if s["no"] not in nos:
            continue
        print("=====", s["no"], "장 배치 틀", d["layouts"].get(s.get("layout"), {}).get("name"), "배경", s.get("bg"))

        def show(shs, dep):
            for sh in shs:
                print("  " * dep + line_of(sh))
                for p in sh.get("p") or []:
                    if p["n"]:
                        print("  " * dep + "    · %r %d자 lvl=%s marL=%s indent=%s algn=%s lnSpc=%s bef=%s bu=%s runs=%s" % (p.get("head"), p["n"], p.get("lvl"), p.get("marL"), p.get("indent"), p.get("algn"), p.get("lnSpc"), p.get("spcBef"), p.get("bu"), [{k: v for k, v in r.items()} for r in (p.get("runs") or [])[:3]]))
                if sh.get("kids"):
                    show(sh["kids"], dep + 1)
        show(s["shapes"], 0)


if __name__ == "__main__":
    data = json.load(io.open(sys.argv[1], encoding="utf-8"))
    part = sys.argv[2]
    if part == "slide":
        slide(data, [int(x) for x in sys.argv[3:]])
    else:
        {"master": master, "slides": slides, "bullets": bullets, "sizes": sizes, "tables": tables, "shapes": shapes}[part](data)
