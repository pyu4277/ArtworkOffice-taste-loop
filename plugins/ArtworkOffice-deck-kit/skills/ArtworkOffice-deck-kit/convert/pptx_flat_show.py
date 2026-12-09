# pptx_flat.py 가 만든 JSON 을 한 줄에 도형 하나씩 보인다(위에서 아래, 왼쪽에서 오른쪽 순)
#   python -X utf8 -I pptx_flat_show.py <flat.json> [--order] [--y0 cm --y1 cm] [--text]
import io, json, sys


def short(v, n=70):
    s = str(v)
    return s if len(s) <= n else s[:n] + "…"


def main():
    args = sys.argv[1:]
    d = json.load(io.open(args[0], encoding="utf-8"))
    y0 = float(args[args.index("--y0") + 1]) if "--y0" in args else -99
    y1 = float(args[args.index("--y1") + 1]) if "--y1" in args else 99
    shapes = list(enumerate(d["shapes"]))
    if "--order" in args:
        shapes.sort(key=lambda t: ((t[1].get("box") or [0, 0])[1], (t[1].get("box") or [0, 0])[0]))
    for i, s in shapes:
        b = s.get("box")
        if b and not (y0 <= b[1] <= y1):
            continue
        if "--compact" in args:
            if s["k"] == "grpSp":
                continue
            bits = ["#%d" % i, "(%.2f,%.2f %.2fx%.2f)" % tuple(b) if b else "(-)", str(s.get("geom") or s["k"])]
            if s.get("adj"):
                bits.append(",".join(a.split("val ")[-1] for a in s["adj"]))
            if s.get("rot"):
                bits.append("rot" + str(s["rot"]))
            if s.get("fill"):
                bits.append("F=" + short(s["fill"], 80))
            if s.get("grad"):
                bits.append("@" + str(s["grad"].get("ang")))
            if s.get("line"):
                ln = s["line"]
                bits.append("L=" + (ln if isinstance(ln, str) else "%s/%s/%s" % (ln.get("w"), ln.get("c"), ln.get("dash"))))
            if s.get("effect"):
                bits.append("E=" + "+".join(e["k"] for e in s["effect"]))
            if s.get("sp3d"):
                bits.append("3d")
            if s.get("body"):
                bd = s["body"]
                bits.append("B=%s/%s/%s/%s/%s" % (bd.get("anchor"), bd.get("lIns"), bd.get("tIns"), bd.get("wrap"), bd.get("fit")))
            ps = [p for p in s.get("p") or [] if p["n"]]
            if ps:
                r = (ps[0].get("runs") or [{}])[0]
                bits.append("T=%s문단 sz%s b%s c=%s f=%s spc%s algn=%s ls=%s" % (len(ps), r.get("sz"), r.get("b"), r.get("c"), r.get("ea") or r.get("latin"), r.get("spc"), ps[0].get("algn"), ps[0].get("lnSpc")))
                if ps[0].get("marL") not in (None, "0") or ps[0].get("bu", {}).get("char"):
                    bits.append("mar=%s/%s bu=%s" % (ps[0].get("marL"), ps[0].get("indent"), ps[0].get("bu")))
                bits.append("「" + short(s.get("text"), 26) + "」")
            print(" ".join(bits))
            continue
        bits = ["#%d" % i, s["k"], "(%.2f,%.2f %.2fx%.2f)" % tuple(b) if b else "(-)", "d%d" % len(s.get("path") or [])]
        for k in ("geom", "rot", "flipH", "flipV", "media"):
            if s.get(k):
                bits.append(k + "=" + str(s[k]))
        if s.get("adj"):
            bits.append("adj=" + ",".join(s["adj"]))
        if s.get("fill"):
            bits.append("fill=" + short(s["fill"], 110))
        if s.get("grad"):
            bits.append("gradAng=" + str(s["grad"].get("ang")) + (" path=" + str(s["grad"].get("path")) if s["grad"].get("path") else ""))
        if s.get("line"):
            bits.append("line=" + short(s["line"], 90))
        if s.get("effect"):
            bits.append("effect=" + short(s["effect"], 200))
        if s.get("sp3d"):
            bits.append("3d=" + short(s["sp3d"], 120))
        if s.get("styleRef"):
            bits.append("style=" + short({k: v for k, v in s["styleRef"].items()}, 200))
        if s.get("body"):
            bits.append("body=" + short(s["body"], 200))
        if s.get("paths"):
            bits.append("paths=" + short(s["paths"], 400))
        print(" ".join(bits))
        for p in s.get("p") or []:
            if not p["n"]:
                if p.get("end"):
                    print("      (빈 문단) end=", p.get("end"))
                continue
            head = repr(p.get("head")) if "--text" not in args else ""
            print("      · %s %d자 br=%s lvl=%s marL=%s indent=%s algn=%s lnSpc=%s bef=%s aft=%s bu=%s" % (head, p["n"], p.get("br"), p.get("lvl"), p.get("marL"), p.get("indent"), p.get("algn"), p.get("lnSpc"), p.get("spcBef"), p.get("spcAft"), p.get("bu")))
            for r in p.get("runs") or []:
                print("          run", r)
        if "--text" in args and s.get("text"):
            print("      글:", s["text"])


if __name__ == "__main__":
    main()
