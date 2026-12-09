# 최종본 HTML 을 「발표용」 파일로 — 편집 틀 없이 발표 보기로 열리고, 넘김 줄의 「설정」에 발표 설정(전체 화면 · PDF 인쇄 · 특수효과 없이 넘기기 · 쪽 바로 가기 등)이 붙음
# 쓰기: python -X utf8 present_only.py <원본 최종본.html> <출력 발표용.html> [--app=<app 폴더>]
#   원본은 읽기만 함 · 출력이 원본과 같은 파일이면 멈춤 · --app 을 빼면 키트의 editor/app
#
# 발표용 코드는 한 곳 — editor/app/E_present.js · E_present.css (만드는 화면의 「발표용 최종 변환」 단추와 같은 파일)
#   이 도구는 그 두 파일을 읽어 넣기만 함. 여기에 발표용 CSS · JS 를 따로 작성하지 않음
#   차이: 단추는 지금 브라우저의 값(고친 글 · 고른 색 · 정보 항목)을 담고, 이 도구는 최종본 파일에 들어 있는 값 그대로
#
# 하는 일
#  1) <html> 에 data-present-only 표식 — E_present.css 가 첫 그리기부터 편집 틀을 숨기고, E_present.js 가 발표 보기에 묶어 둠
#  2) 원본에 E_present 가 없으면(이 모듈이 생기기 전에 조립한 최종본) 머리 끝에 E_present.css, 몸 끝에 E_present.js 를 넣음
#     있으면(새 화면 틀로 조립한 최종본) 표식만 붙임
#  3) 앞 판 화면 틀의 최종본은 자료 판 이름(deck-data 의 ver)에 「-발표용」을 붙임 — 브라우저 보관 이름이 만드는 화면과 달라져, 같은 PC 에서 고친 값이 발표용 파일에 섞여 보이지 않음
#     (새 화면 틀은 발표용 파일에서 브라우저 보관을 아예 하지 않으므로 손대지 않음)
#  4) 문서 제목 앞에 [발표용]
#
# 좁은 화면(휴대폰 390 px 등): 발표 보기에서는 화면 틀의 fit() 이 쪽 너비를 화면 폭과 화면 높이(높이×16/9) 가운데 작은 쪽에 맞춤 — 따로 고칠 것이 없음
#  ※ Edge headless 의 --window-size=390,844 캡처는 믿지 않음(윈도우의 창 최소 폭 때문에 실제 배치 폭이 504 px) — 좁은 폭 확인은 CDP 의 기기 흉내(Emulation.setDeviceMetricsOverride)로 함
import io, json, os, re, sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
opt = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
if len(args) != 2:
    sys.exit("쓰기: python -X utf8 present_only.py <원본 최종본.html> <출력 발표용.html> [--app=<app 폴더>]")
src, out = args
app = opt.get("app") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")
def same_file(a, b):
    try:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b)) or (os.path.exists(b) and os.path.samefile(a, b))
    except OSError:
        return False


if same_file(src, out):
    sys.exit("멈춤: 출력이 원본과 같은 파일임 — 원본 최종본은 고치지 않음")
s = io.open(src, encoding="utf-8").read()
m_html = re.search(r"<html\b([^>]*)>", s)
assert m_html, "<html> 을 찾지 못함"
if "data-present-only" in m_html.group(1) or 'id="present-only"' in s:
    sys.exit("멈춤: 이미 발표용으로 만든 파일임 — 원본 최종본에서 다시 만들 것")

css = io.open(os.path.join(app, "E_present.css"), encoding="utf-8").read()
js = io.open(os.path.join(app, "E_present.js"), encoding="utf-8").read()
assert "DECK_PRESENT_STYLE" in css and "DECK_PRESENT_MODULE" in js, "E_present 파일의 표식이 없음"
assert "</style" not in css.lower() and "</script" not in js.lower() and "<!--" not in js, "E_present 파일에 문서 안에 넣을 수 없는 글이 있음"

has_css, has_js = "DECK_PRESENT_STYLE" in s, "DECK_PRESENT_MODULE" in s
h = s.find("</head>")
b = s.rfind("</body>")
assert 0 < m_html.end() < h < b, "</head> · </body> 자리를 찾지 못함"
add_css = "" if has_css else '<style id="E-present-css">\n' + css + "\n</style>\n"
add_js = "" if has_js else '<script id="E-present-js">\n' + js + "\n</script>\n"
s = (s[:m_html.start()] + "<html" + m_html.group(1) + ' data-present-only="cli">' + s[m_html.end():h] + add_css + s[h:b] + add_js + s[b:])

ver = ""
if not has_js:      # 앞 판 화면 틀 — 브라우저 보관 이름을 만드는 화면과 달리함
    m = re.search(r'(<script id="deck-data" type="application/json">)(.*?)(</script>)', s, re.S)
    assert m, "deck-data 를 찾지 못함"
    data = json.loads(m.group(2))
    data["ver"] = ver = str(data.get("ver", "")) + "-발표용"
    s = s[:m.start(2)] + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + s[m.end(2):]
s = s.replace("<title>", "<title>[발표용] ", 1)
io.open(out, "w", encoding="utf-8", newline="").write(s)
print("ok", len(s), "· E_present 넣음" if not has_js else "· 표식만(원본에 E_present 있음)", ("· ver " + ver) if ver else "")
