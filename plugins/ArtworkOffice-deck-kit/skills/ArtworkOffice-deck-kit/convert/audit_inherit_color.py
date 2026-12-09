# 원본에서 글 조각에 색 지정이 없는(물려받는) 글 상자를 찾아, 무대의 같은 자리 조각이 무슨 색으로 실렸는지 견준다
#   python -X utf8 -I 도구/audit_inherit_color.py <flat json 폴더> <쪽 파일 폴더> [물려받는 색]
#   flat json = pptx_flat.py 가 만든 flat_<장>.json(작업자료 폴더) · 쪽 파일의 머리 ref="장 번호" 로 짝을 지음
#   물려받는 색(기본 000000) = pptx_trace.py textcolor 로 따라간 값(마스터 기본 글 꼴 → 테마 글자 색 1)
# 글 내용은 찍지 않는다(글자 수만)
import glob, io, json, os, re, sys

flat_dir, page_dir = sys.argv[1], sys.argv[2]
inherit = sys.argv[3] if len(sys.argv) > 3 else "000000"
bad = 0
for path in sorted(glob.glob(os.path.join(page_dir, "*.html"))):
    src = io.open(path, encoding="utf-8").read()
    head = re.search(r"<!-- page (.*?)-->", src, re.S)
    if not head:
        continue
    a = dict(re.findall(r'([\w-]+)="([^"]*)"', head.group(1)))
    fp = os.path.join(flat_dir, "flat_%s.json" % a.get("ref"))
    if not os.path.exists(fp):
        print("%s: flat_%s.json 없음" % (a.get("id"), a.get("ref")))
        continue
    stage = src.split("<!-- doc -->")[0]
    els = []
    for m in re.finditer(r'<[a-z]+\b[^>]*data-b="([\d. -]+)"[^>]*>', stage):
        tag = m.group(0)
        c = re.search(r'data-c="([0-9A-Fa-f]{6})"', tag)
        nm = re.search(r'data-m="([^"]*)"', tag)
        b = [float(v) for v in m.group(1).split()]
        els.append((b, c.group(1).upper() if c else None, nm.group(1) if nm else ""))
    rows = []
    for s in json.load(io.open(fp, encoding="utf-8"))["shapes"]:
        runs = [r for p in s.get("p") or [] for r in p["runs"] if r.get("n")]
        none = sum(r["n"] for r in runs if not r.get("c"))
        allc = sum(r["n"] for r in runs)
        if not none or none < 0.5 * allc:
            continue
        if (s.get("styleRef") or {}).get("fontRef", [None, None])[1]:
            continue                                   # 도형 style 이 글 색을 정한 것은 따로
        bx = s["box"]
        cx, cy = bx[0] + bx[2] / 2, bx[1] + bx[3] / 2
        hit = [e for e in els if abs(e[0][0] - bx[0]) < 0.08 and abs(e[0][1] - bx[1]) < 0.08]
        if not hit:
            # 같은 자리가 없으면 그 글 상자의 가운데를 품는 무대 조각 가운데 가장 작은 것(색 값이 있는 것만)
            inside = [e for e in els if e[1] and len(e[0]) == 4 and e[0][0] - 0.05 <= cx <= e[0][0] + e[0][2] + 0.05 and e[0][1] - 0.05 <= cy <= e[0][1] + e[0][3] + 0.05]
            hit = sorted(inside, key=lambda e: e[0][2] * e[0][3])[:1]
        rows.append((bx, none, hit))
    wrong = [(bx, n, h) for bx, n, h in rows if any(c and c != inherit for b, c, nm in h)]
    print("%s(원본 %s장) — 색 지정 없는 글 상자 %d개(글자 %d) · 무대에서 같은 자리를 찾은 것 %d개 · 그 가운데 다른 색으로 실린 것 %d개" % (
        a.get("id"), a.get("ref"), len(rows), sum(n for bx, n, h in rows), sum(1 for bx, n, h in rows if h), len(wrong)))
    for bx, n, h in wrong:
        bad += 1
        print("     %.2f, %.2f · %.2f × %.2f cm · 글자 %d → 무대 %s" % (bx[0], bx[1], bx[2], bx[3], n, " / ".join("%s(%s)" % (c, nm) for b, c, nm in h if c)))
print("다른 색으로 실린 글 상자", bad)
