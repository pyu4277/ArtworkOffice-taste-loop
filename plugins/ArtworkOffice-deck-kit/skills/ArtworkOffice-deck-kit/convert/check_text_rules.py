# 결과물 글 훑기 — 쓰지 않기로 한 낱말 · 개조식 마침표 · 원본의 글 · PC 경로가 남았는지 본다
#   python -X utf8 -I 도구/check_text_rules.py <원본 글 목록 json 들(작업자료/flat_N.json)…> -- <훑을 파일…>
# 원본 글 목록은 pptx_flat.py 가 남긴 json 의 text 값이다(작업자료에만 있다). 네 글자 넘는 원본 낱말이 결과물에 있으면 알린다
import io, json, os, re, sys, html

args = sys.argv[1:]
cut = args.index("--")
flats, files = args[:cut], args[cut + 1:]

words = set()


def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("text", "t") and isinstance(v, str):
                for w in re.split(r"[\s/·,()\[\]:~]+", v):
                    if len(w) >= 4 and re.search(r"[가-힣A-Za-z]", w) and not re.fullmatch(r"[0-9.%]+", w):
                        words.add(w)
            else:
                walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)


for f in flats:
    walk(json.load(io.open(f, encoding="utf-8")))
print("원본 낱말(네 글자 넘는 것)", len(words))

LOW = ["적다", "적음", "적고", "적어", "적었", "적는", "적습", "적으"]
NAMES = [n for n in os.environ.get("DECK_KIT_NAMES", "").split(",") if n]   # 결과물에 남으면 안 되는 이름(쉼표로) — 환경 변수 DECK_KIT_NAMES
total = 0
for f in files:
    raw = io.open(f, encoding="utf-8").read()
    s = re.sub(r"url\(\"data:[^\"]*\"\)", "url()", raw)
    is_html = f.lower().endswith(".html")
    if is_html:
        s = re.sub(r"<(script|style)\b.*?</\1>", " ", s, flags=re.S)
        s = re.sub(r"<pre>.*?</pre>", " ", s, flags=re.S)
        s = html.unescape(re.sub(r"<[^>]+>", "\n", s))
    found = []
    for w in LOW + NAMES:
        if w in s:
            found.append("낱말 " + w)
    for m in re.finditer(r"(?<![A-Za-z])[A-Z]:[\\/][^\s\"']{3,}", raw):
        found.append("경로 " + m.group(0)[:40])
    if "Users/" in raw or "Users\\" in raw:
        found.append("사용자 폴더 이름")
    for line in s.splitlines():
        t = line.strip()
        if not t or t.startswith(("#", "//", "/*", "*")):
            continue
        if re.search(r"(함|음|임|됨|둠|줌|씀|뺌|봄|김|름|춤|움)\.$", t) or re.search(r"(함|음|임|됨|둠|줌|씀|뺌)\. [가-힣]", t):
            found.append("마침표 " + t[:40])
    hit = sorted(w for w in words if w in s)
    if hit:
        found.append("원본 낱말 %d개: %s" % (len(hit), ", ".join(hit[:25])))
    total += len(found)
    print(("문제 %d · " % len(found) if found else "문제 없음 · ") + f)
    for x in found[:20]:
        print("   ", x)
print("모두", total)
