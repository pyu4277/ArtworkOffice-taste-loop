#!/usr/bin/env python3
"""HTML 발표자료 편집 화면 조립 (ArtworkOffice-deck-kit 1.0.0).

덱 소스 폴더 하나(deck.json · pages/ · app/info.json …)를 양식 부품 CSS · 편집 화면 틀과 묶어 단일 HTML 을 만든다.

  python -X utf8 -I build_deck.py <덱 소스 폴더> [--out=<출력 폴더>] [--ver=V001] [--tag=편집본]
                                   [--only=1-02,1-03] [--mods=info,pick] [--preset=<설정 파일>] [--list]

  --out    결과를 둘 폴더(기본: 덱 소스 폴더의 부모)
  --tag    결과 이름 끝말(기본 편집본) · 「시험」으로 시작하면 <출력 폴더>/작업자료/ 에만 만든다
  --mods   화면 틀 모듈(app/E_<이름>.js · .css) 가운데 넣을 것(info · pick · anim · term · present). 「--mods=」 이면 틀만, 빼면 모두
  --preset 화면에서 내려받은 설정 파일의 mods 를 app/preset.json 위에 덧씌운다
  --list   쪽 순서와 쪽 파일이 있는지만 보인다

덱 소스 폴더
  deck.json          {"title", "course", "out", "tabs": ["I", …], "periods": [{"id", "name", "tab", "pages": [쪽 id …]}]}
  pages/p_<id>.html  쪽 하나(아래 쪽 문법)
  app/info.json      정보 항목(표지 · 위 띠 · 아래 칸) — 필수. app/ 의 다른 *.json(preset · palettes …)은 키트 것보다 앞선다
  logo/<이름>.svg    CI 그림(<이름>_w.svg 를 두면 어두운 띠 위에서 그것을 씀)
  art/<이름>.svg     장식 그림 · parts/<이름>.svg 작은 그림 · css/pages_*.css 쪽 꼴 · css/E_theme.css 색 기본값 · frame/E_frame.html 틀
  덱 쪽에 없으면 키트(editor/ · forms/)의 것을 쓴다.

쪽 문법
  <!-- page id="1-02" kind="본문 틀" title="쪽 제목" cap="자막 한 줄" keys="낱말|낱말" src="출처" -->
  <!-- stage --> {{frame}} … <div class="abs a-…" data-b="x y w h">…</div> … <!-- /stage -->
  data-b         원본 장의 cm 좌표(양식 A 29.7 x 21.0 · 양식 B 27.52 x 19.05) — 무대 1920 x 1080 으로 풀린다
  {{frame}}      틀(번호 상자 · 쪽 제목 · 장 탭 · 쪽 번호) · data-info="키"{{info}} · data-slot="band-l"{{slot}} 정보 항목
  {{svg:이름}}   작은 그림 · data-art="이름" 장식 그림 자리 · data-pic="이름" 그림이 아직 없는 자리
  {{p x y}} · {{px x}} · {{py y}} · {{ps cm}}   무대 안 SVG 좌표(cm → px)
  <!-- B --> … <!-- /B -->   양식 B 의 부품 구간 · <!-- script --> … <!-- /script -->   그 쪽의 조작 스크립트
색 — 양식 CSS 와 쪽 소스의 색을 계열(색상)별 구실 변수로 바꾼다(명암은 그대로)
  파랑 --e-b · 청록 --e-c · 초록 --e-g · 주황 · 노랑 --e-o · 빨강 --e-r · 보라 --e-p · 회색은 그대로
"""
import base64
import colorsys
import io
import json
import math
import os
import re
import sys

KIT = os.path.dirname(os.path.abspath(__file__))
FORMS = os.path.join(os.path.dirname(KIT), "forms")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OPT = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
if len(ARGS) != 1:
    sys.exit(__doc__)
SRC = os.path.abspath(ARGS[0])
if not os.path.isfile(os.path.join(SRC, "deck.json")):
    sys.exit("덱 소스 폴더에 deck.json 이 없음: " + SRC)
OUT_DIR = os.path.abspath(OPT.get("out") or os.path.dirname(SRC))
VER, TAG = OPT.get("ver", "V001"), OPT.get("tag", "편집본")
ONLY = [s for s in OPT.get("only", "").split(",") if s]
MODS = [s for s in OPT.get("mods", "").split(",") if s] if "mods" in OPT else None
TRY = TAG.startswith("시험")

# 양식마다 원본 장의 크기(cm) — 무대 1920 x 1080 px 로 옮기는 배율(UX 가로 · UY 세로)
FORM_CM = {"A": (29.7, 21.0), "B": (27.52, 19.05)}
SCALE = dict((f, (1920 / w, 1080 / h)) for f, (w, h) in FORM_CM.items())
MEASURE_ATTRS = ("data-m", "data-pt", "data-c", "data-bg", "data-o", "data-src")


def deck_or_kit(*parts):
    """덱 소스의 파일이 있으면 그것, 없으면 키트(editor/)의 것."""
    own = os.path.join(SRC, *parts)
    return own if os.path.exists(own) else os.path.join(KIT, *parts)


def read_path(path):
    return io.open(path, encoding="utf-8").read()


def read(*parts):
    return read_path(deck_or_kit(*parts))


def have(*parts):
    return os.path.exists(os.path.join(SRC, *parts)) or os.path.exists(os.path.join(KIT, *parts))


# ---------- 양식 도우미(쪽 문법 풀기) ----------
def attrs(text):
    return dict(re.findall(r'([\w-]+)="([^"]*)"', text))


def block(src, name):
    m = re.search(r"<!-- %s -->(.*?)<!-- /%s -->" % (name, name), src, re.S)
    return m.group(1).strip() if m else ""


def num(v, digits=1):
    return ("%." + str(digits) + "f") % v


def burst_svg():
    pts = []
    for i in range(64):
        r = 50.0 if i % 2 == 0 else 37.5
        a = math.pi * 2 * i / 64 - math.pi / 2
        pts.append("%.2f,%.2f" % (50 + r * math.cos(a), 50 + r * math.sin(a)))
    return ('<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
            '<polygon points="%s" fill="#FF0000" fill-opacity=".3"/></svg>' % " ".join(pts))


def expand_boxes(text):
    def tag(m):
        t = m.group(0)
        b = re.search(r'data-b="([^"]*)"', t).group(1).split()
        if len(b) != 4:
            raise SystemExit("data-b 는 값 넷: " + t[:120])
        v = "--x:%s;--y:%s;--w:%s;--h:%s" % tuple(b)
        if re.search(r'\sstyle="', t):
            return re.sub(r'(\sstyle=")', lambda s: s.group(1) + v + ";", t, count=1)
        if t.endswith("/>"):
            return t[:-2].rstrip() + ' style="' + v + '"/>'
        return t[:-1] + ' style="' + v + '">'
    return re.sub(r'<[a-zA-Z][^<>]*\bdata-b="[^"]*"[^<>]*>', tag, text)


def strip_measure(text):
    for a in MEASURE_ATTRS:
        text = re.sub(r'\s%s="[^"]*"' % a, "", text)
    return text


def stage_macros(text, form):
    ux, uy = SCALE[form]
    text = re.sub(r"\{\{p (-?[\d.]+) (-?[\d.]+)\}\}", lambda m: "%s,%s" % (num(float(m.group(1)) * ux), num(float(m.group(2)) * uy)), text)
    text = re.sub(r"\{\{px (-?[\d.]+)\}\}", lambda m: num(float(m.group(1)) * ux), text)
    text = re.sub(r"\{\{py (-?[\d.]+)\}\}", lambda m: num(float(m.group(1)) * uy), text)
    return re.sub(r"\{\{ps (-?[\d.]+)\}\}", lambda m: num(float(m.group(1)) * uy, 2), text)


UID = [0]


ID_RE = re.compile(r'(?<![\w:-])id\s*=\s*(["\'])([^"\']+)\1')            # data-id 같은 다른 속성은 id 가 아니다
URL_REF_RE = re.compile(r'url\(\s*(["\']?)#([^)\s"\']+)\1\s*\)')   # url(#a) · url("#a") · url( #a )
HREF_RE = re.compile(r'(?<![\w-])((?:xlink:)?href\s*=\s*)(["\'])#([^"\']+)\2')


def ids_of(t):
    return {m.group(2) for m in ID_RE.finditer(t)}


def refs_of(t):
    return {m.group(2) for m in URL_REF_RE.finditer(t)} | {m.group(3) for m in HREF_RE.finditer(t)}


def uniq_ids(frag, skip=()):
    # 쪽마다 SVG 채움 정의(그라데이션 · 마스크 · 필터)의 id 를 다르게 — 같은 id 가 여럿이면 숨은 쪽의 정의를 찾아 채움이 사라진다
    refs = refs_of(frag)
    todo = (refs & ids_of(frag)) - set(skip)
    if not todo:
        return frag
    UID[0] += 1
    sfx = "-u%d" % UID[0]
    frag = ID_RE.sub(lambda m: 'id=%s%s%s%s' % (m.group(1), m.group(2), sfx, m.group(1)) if m.group(2) in todo else m.group(0), frag)
    frag = URL_REF_RE.sub(lambda m: 'url(%s#%s%s%s)' % (m.group(1), m.group(2), sfx, m.group(1)) if m.group(2) in todo else m.group(0), frag)
    return HREF_RE.sub(lambda m: '%s%s#%s%s%s' % (m.group(1), m.group(2), m.group(3), sfx, m.group(2)) if m.group(3) in todo else m.group(0), frag)


# ---------- 색 ----------
FAMILY = [("r", 345, 18, 1.0), ("o", 18, 70, 1.0), ("g", 70, 165, 0.62), ("c", 165, 195, 0.78), ("b", 195, 258, 0.92), ("p", 258, 345, 0.55)]
HEX_RE = re.compile(r"(?<![\w&(])(?<!url\(\")(?<!url\(')(?<!url\( )#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F\w-])")
RGB_RE = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)")
COLOR_STAT = {}


CSS_REFS = set()   # 덱 CSS(양식 · 쪽 꼴 · 화면 틀)가 url(#…) 로 가리키는 id — 이름을 바꾸면 CSS 참조가 끊어진다


def uniq_svgs(stage):
    """같은 SVG 부품을 한 쪽에 두 번 넣어도 그림마다 id 를 따로 붙인다.
    다른 그림이 url(#…) · href 로 가리키는 정의(함께 쓰는 정의)는 여기서 바꾸지 않고 쪽 전체 uniq_ids 에 맡긴다."""
    refs_in = refs_of
    svg_re = re.compile(r"<svg\b.*?</svg>", flags=re.S)
    shared = refs_in(svg_re.sub("", stage)) | CSS_REFS   # SVG 밖 HTML · 덱 CSS 가 가리키는 정의
    for frag in svg_re.findall(stage):
        shared |= refs_in(frag) - ids_of(frag)   # 스스로 정의하지 않고 가리키는 정의(다른 그림의 것)
    return re.sub(r"<svg\b.*?</svg>", lambda m: uniq_ids(m.group(0), skip=shared), stage, flags=re.S)


def role_color(r, g, b, alpha=None):
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    if s < 0.10 or l > 0.975 or l < 0.03:
        return None
    deg = h * 360.0
    fam, ref = "r", 1.0
    for name, lo, hi, ref_s in FAMILY:
        if (lo <= deg < hi) if lo < hi else (deg >= lo or deg < hi):
            fam, ref = name, ref_s
            break
    k = max(0.25, min(1.45, s / ref))
    COLOR_STAT[fam] = COLOR_STAT.get(fam, 0) + 1
    a = "" if alpha is None else " / %s" % alpha
    if fam == "r":
        # 강조 계열은 명도를 직선으로 옮길 수 있게 둔다(밝은 강조색을 고르면 css 의 --e-r-la · --e-r-lb 로 글자를 짙게) — 기본은 그대로
        return "hsl(var(--e-r-h) calc(var(--e-r-s)*%.2f) clamp(3%%, calc(%.1f%% * var(--e-r-la, 1) + var(--e-r-lb, 0%%)), 97%%)%s)" % (k, l * 100.0, a)
    return "hsl(var(--e-%s-h) calc(var(--e-%s-s)*%.2f) %.1f%%%s)" % (fam, fam, k, l * 100.0, a)


def recolor(text):
    def hx(m):
        v = m.group(1)
        if len(v) == 3:
            v = "".join(c * 2 for c in v)
        return role_color(int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)) or m.group(0)

    def rgb(m):
        return role_color(int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)) or m.group(0)
    return RGB_RE.sub(rgb, HEX_RE.sub(hx, text))


PAINT_RE = re.compile(r'\s(fill|stroke|stop-color|flood-color)="(#[0-9a-fA-F]{3,6})"')
STYLE_RE = re.compile(r'\sstyle="([^"]*)"')
TAG_RE = re.compile(r"<[a-zA-Z][^<>]*>")


def recolor_stage(html_text):
    # SVG 의 색 속성은 변수를 쓸 수 없어 style 로 옮긴 뒤 바꾼다
    def tag(m):
        t = m.group(0)
        moved = []

        def paint(pm):
            new = recolor(pm.group(2))
            if new == pm.group(2):
                return pm.group(0)
            moved.append("%s:%s" % (pm.group(1), new))
            return ""
        t = PAINT_RE.sub(paint, t)
        if STYLE_RE.search(t):
            t = STYLE_RE.sub(lambda sm: ' style="%s"' % recolor(((";".join(moved) + ";") if moved else "") + sm.group(1)), t, count=1)  # 기존 style 이 이기게 앞에 둔다
        elif moved:
            close = "/>" if t.endswith("/>") else ">"
            t = t[: -len(close)].rstrip() + ' style="%s"%s' % (";".join(moved), close)
        return t
    return TAG_RE.sub(tag, html_text)


# ---------- 쪽 ----------
DECK = json.loads(read_path(os.path.join(SRC, "deck.json")))
NAME_RE = re.compile(r"^[^\\/:*?\"<>|\x00-\x1f]+$")
for _label, _v in (("deck.json 의 out", DECK.get("out", "")), ("--ver", VER), ("--tag", TAG)):
    if not isinstance(_v, str) or not NAME_RE.fullmatch(_v) or _v in (".", "..") or _v.strip(". ") == "":
        raise SystemExit("%s 은 파일 이름 한 조각이어야 함(경로 · 드라이브 · .. 는 받지 않음): %r" % (_label, _v))
OUT_NAME = "%s_%s_%s.html" % (DECK["out"], VER, TAG)
ORDER = []
n_all = 0
for per in DECK["periods"]:
    for i, pid in enumerate(per["pages"]):
        n_all += 1
        ORDER.append((per, pid, i + 1, n_all))
ART_USED = {}
SLOT_RE = re.compile(r'(<div\b[^<>]*\bdata-(pic|art)="([^"]*)"[^<>]*>)\s*</div>')


def page_file(pid):
    return "p_%s.html" % pid


TAB_X0, TAB_X1, TAB_LAP, TAB_WIDE = 14.00, 29.70, 0.59, 7.00   # 장 탭 줄의 자리(cm) · 이웃 탭과 겹치는 폭 · 지금 장 탭의 폭


def tabs_html(per):
    # 장 탭 — 지금 장만 「I. 제목」으로 넓게, 나머지는 표시만(제목은 그 장 이름에서 「I. 」 · 「N교시 」를 뗀 것)
    marks, n, on = DECK["tabs"], len(DECK["tabs"]), per.get("tab", 0)
    titles = {}
    for p in DECK["periods"]:
        m = re.match(r"^(?:\d+교시|[IVX]+\.)\s+(.+)$", p["name"])
        if m and p.get("tab"):
            titles[p["tab"]] = m.group(1)
    span = TAB_X1 - TAB_X0 + TAB_LAP * (n - 1)
    wide = on in titles
    narrow = (span - TAB_WIDE) / (n - 1) if wide and n > 1 else span / n
    out, x = [], TAB_X0
    for i, mark in enumerate(marks, 1):
        w = TAB_WIDE if (wide and i == on) else narrow
        if i == n:
            w = TAB_X1 - x
        label = "%s. %s" % (mark, titles[i]) if (wide and i == on) else mark
        tip = ("%s. %s" % (mark, titles[i])) if i in titles else mark
        out.append('  <div class="abs a-tab%s%s" data-b="%.2f 0 %.2f 0.66" title="%s"><span>%s</span></div>'
                   % (" is-on" if i == on else "", " a-tab--wide" if (wide and i == on) else "", x, w, tip, label))
        x += w - TAB_LAP
    return "\n".join(out)


def expand_frame(page, per, no, pageno):
    f = read("frame", "E_frame.html")
    f = re.sub(r"^<!--.*?-->\s*", "", f, count=1, flags=re.S)
    f = f.replace("{{no}}", page.get("no") or "%02d" % no).replace("{{title}}", page.get("title", "")).replace("{{pageno}}", str(pageno))
    return f.replace("{{course}}", DECK["course"]).replace("{{tabs}}", tabs_html(per))


# ---------- 정보 항목 ----------
INFO = json.loads(read("app", "info.json"))
INFO_BY = dict((it["key"], it) for it in INFO["items"])
LOGO_URI = {}


def logo_uri(name):
    if not re.fullmatch(r"[\w-]+", name or ""):
        raise SystemExit("CI 이름은 글자 · 숫자 · _ · - 만(경로는 받지 않음): %r" % name)
    if name not in LOGO_URI:
        path = os.path.join(SRC, "logo", name + ".svg")
        if not os.path.exists(path):
            raise SystemExit("CI 그림 없음: logo/%s.svg (info.json 의 logo 값)" % name)
        LOGO_URI[name] = "data:image/svg+xml;base64," + base64.b64encode(io.open(path, "rb").read()).decode("ascii")
    return LOGO_URI[name]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def info_inner(it, one_line):
    out = []
    if it.get("logo"):
        out.append('<img class="e-info__logo" data-logo="%s" src="%s" alt="%s">' % (it["logo"], logo_uri(it["logo"]), esc(it.get("text") or it["label"])))
    if it.get("tag"):
        out.append('<span class="e-info__k a-chip">%s</span>' % esc(it["tag"]))
    text = esc(it.get("text", ""))
    out.append('<span class="e-info__text">%s</span>' % (text.replace("\n", " ") if one_line else text.replace("\n", "<br>")))
    return "".join(out)


def expand_info(stage):
    def cover(m):
        it = INFO_BY.get(m.group(2))
        if not it:
            raise SystemExit("info.json 에 없는 항목: " + m.group(2))
        return m.group(1)[:-1] + ' data-info-as="%s"%s>' % (it["kind"], "" if it.get("on") else " hidden") + info_inner(it, False)

    def slot(m):
        key = INFO["slots"].get(m.group(2), "")
        it = INFO_BY.get(key)
        if not it:
            return m.group(1)[:-1] + ' data-info="" hidden>'
        return m.group(1)[:-1] + ' data-info="%s" data-info-as="%s">' % (key, it["kind"]) + info_inner(it, True)
    stage = re.sub(r'(<div\b[^<>]*\bdata-info="([\w-]+)"[^<>]*>)\{\{info\}\}', cover, stage)
    return re.sub(r'(<div\b[^<>]*\bdata-slot="([\w-]+)"[^<>]*>)\{\{slot\}\}', slot, stage)


def svg_part(name):
    for path in (os.path.join(SRC, "parts", name + ".svg"), os.path.join(FORMS, "A", "parts", name + ".svg"), os.path.join(FORMS, "B", "parts", name + ".svg")):
        if os.path.exists(path):
            return read_path(path).strip()
    raise SystemExit("작은 그림 없음: " + name)


def expand_slots(text, form):
    ux, uy = SCALE[form]

    def slot(m):
        tag, kind, name = m.group(1), m.group(2), m.group(3)
        b = re.search(r'data-b="([^"]*)"', tag)
        if not b:
            raise SystemExit("data-b 없는 자리: " + tag[:120])
        x, y, w, h = [float(v) for v in b.group(1).split()]
        cls = re.search(r'class="([^"]*)"', tag).group(1).split()
        pw = w * (uy if set(cls) & {"v", "vl", "vr", "vv", "g"} else ux)
        size = "%d × %d px" % (round(pw), round(h * uy))
        if kind == "art":
            path = os.path.join(SRC, "art", name + ".svg")
            if os.path.exists(path):
                ART_USED[name] = path
                return tag.replace('class="', 'class="a-art--img ', 1) + "</div>"
            return tag.replace('class="', 'class="a-art--empty ', 1) + '<span class="a-pic__t">그림 자리 — %s</span><span class="a-pic__s">%s</span></div>' % (name, size)
        return tag + '<span class="a-pic__t">%s</span><span class="a-pic__s">%s</span></div>' % (name, size)
    return SLOT_RE.sub(slot, text)


def expand_stage(raw, form):
    raw = re.sub(r"\{\{svg:([\w-]+)\}\}", lambda m: svg_part(m.group(1)), raw)
    raw = raw.replace("{{burst}}", burst_svg())
    return stage_macros(expand_slots(expand_boxes(raw), form), form)


def build_page(per, pid, no, pageno):
    src = read_path(os.path.join(SRC, "pages", page_file(pid)))
    head = re.search(r"<!-- page (.*?)-->", src, re.S)
    if not head:
        raise SystemExit("%s: 쪽 머리(<!-- page … -->)가 없음" % page_file(pid))
    page = attrs(head.group(1))
    if page.get("id") != pid:
        raise SystemExit("%s: 쪽 머리의 id 가 파일 이름과 다름(%s)" % (page_file(pid), page.get("id")))
    form = page.get("form", "A")
    raw = block(src, "stage")
    if "{{frame}}" in raw:
        raw = raw.replace("{{frame}}", expand_frame(page, per, no, pageno))
    chunks = re.split(r"<!-- B -->(.*?)<!-- /B -->", raw, flags=re.S)
    out = []
    for i, chunk in enumerate(chunks):
        out.append('<div class="fB fB--in">%s</div>' % expand_stage(chunk, "B") if i % 2 else expand_stage(chunk, form))
    stage = "".join(out)
    stage = re.sub(r"<!--.*?-->", "", stage, flags=re.S)
    stage = recolor_stage(strip_measure(stage))
    stage = uniq_svgs(stage)
    stage = uniq_ids(stage, skip=CSS_REFS)
    stage = expand_info(stage)
    left = re.findall(r"\{\{[^}]*\}\}", stage)
    if left:
        raise SystemExit("%s: 풀리지 않은 자리 표시 %s" % (pid, left[:4]))
    page["_form"] = form
    return page, stage, block(src, "script")


def template_css():
    def form_css(form):
        folder = os.path.join(FORMS, form, "css")
        return "\n".join(read_path(os.path.join(folder, n)) for n in sorted(os.listdir(folder)) if n.endswith(".css"))
    b = re.sub(r"\.stage(?![\w-])", ".fB", form_css("B"))   # 양식 B 의 무대 규칙은 .fB 로 옮긴다
    return recolor(form_css("A")) + "\n" + recolor(b)


def app_names(suffix):
    names = set(n for n in os.listdir(os.path.join(KIT, "app")) if n.endswith(suffix))
    own = os.path.join(SRC, "app")
    if os.path.isdir(own):
        names |= set(n for n in os.listdir(own) if n.endswith(suffix))
    return names


def main():
    want = [(per, pid, no, pn) for per, pid, no, pn in ORDER if os.path.exists(os.path.join(SRC, "pages", page_file(pid))) and (not ONLY or pid in ONLY)]
    if "--list" in sys.argv:
        for per, pid, no, pn in ORDER:
            print("%-6s %s %02d 쪽 %3d %s" % (pid, per["name"], no, pn, "있음" if os.path.exists(os.path.join(SRC, "pages", page_file(pid))) else "-"))
        return
    if not want:
        raise SystemExit("조립할 쪽이 없음 — pages/p_<id>.html 와 deck.json 의 쪽 id 를 맞춘다")
    css = template_css() + "\n" + read("css", "E_core.css") + "\n" + read("css", "E_theme.css")
    own_css = os.path.join(SRC, "css")
    if os.path.isdir(own_css):
        for name in sorted(n for n in os.listdir(own_css) if n.startswith("pages_") and n.endswith(".css")):
            css += "\n" + read_path(os.path.join(own_css, name))
    def mod_ok(n):
        return MODS is None or os.path.splitext(n)[0][2:] in MODS
    first_css = ["E_shell.css", "E_opts.css"]
    for name in first_css + sorted(n for n in app_names(".css") if n.startswith("E_") and n not in first_css and mod_ok(n)):
        css += "\n" + read("app", name)
    CSS_REFS.update(re.findall(r'url\(\s*["\']?#([^)\s"\']+)', css))   # 쪽을 조립하기 전에 — CSS 가 가리키는 정의는 이름을 그대로 둔다
    built = [(per, pid, no, pn) + build_page(per, pid, no, pn) for per, pid, no, pn in want]

    for name in sorted(ART_USED):
        css += '\n.a-art--img[data-art="%s"]{background-image:url("data:image/svg+xml;base64,%s")}' % (name, base64.b64encode(io.open(ART_USED[name], "rb").read()).decode("ascii"))
    sections, scripts, data_pages = [], [], {}
    for per, pid, no, pn, page, stage, script in built:
        sections.append(
            '<section class="pg" id="pg-%s" data-id="%s" data-kind="%s" data-period="%s" data-base="%s">\n'
            '<div class="stage-fit" data-fit="1920"><div class="stage%s" data-page="%s" data-kind="%s" data-base="%s">\n%s\n</div></div>\n'
            '<p class="cap" data-keys="%s">%s</p>\n</section>'
            % (pid, pid, page.get("kind", ""), per["id"], page.get("base", ""), " fB" if page["_form"] == "B" else "", pid, page.get("kind", ""), page.get("base", ""),
               stage, page.get("keys", ""), page.get("cap", "")))
        data_pages[pid] = {"id": pid, "kind": page.get("kind", ""), "title": page.get("title", ""), "cap": page.get("cap", ""),
                           "keys": [k for k in page.get("keys", "").split("|") if k], "base": page.get("base", ""), "src": page.get("src", ""), "no": no, "pageno": pn}
        if script:
            scripts.append("DECK_SCRIPTS[%s] = function (stage) {\n%s\n};" % (json.dumps(pid), script))
    data = {"title": DECK["title"], "course": DECK["course"], "ver": VER, "tag": TAG,
            "periods": [{"id": per["id"], "name": per["name"], "pages": [pid for pid in per["pages"] if pid in data_pages]} for per in DECK["periods"]],
            "pages": data_pages, "total": len(ORDER)}
    data["periods"] = [p for p in data["periods"] if p["pages"]]
    for name in sorted(app_names(".json")):
        data[name.split(".")[0]] = json.loads(read("app", name))   # app/*.json → data.<이름> (덱 쪽 파일이 앞선다)
    if OPT.get("preset"):
        over = json.loads(read_path(OPT["preset"])).get("mods", {})
        base = data.setdefault("preset", {}).setdefault("mods", {})

        def merge(a, b):
            for k, v in b.items():
                if isinstance(v, dict) and isinstance(a.get(k), dict):
                    merge(a[k], v)
                else:
                    a[k] = v
        merge(base, over)
    logo_dir = os.path.join(SRC, "logo")
    mime = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    data["logos"] = {}
    if os.path.isdir(logo_dir):
        for name in sorted(os.listdir(logo_dir)):
            stem, ext = os.path.splitext(name)
            if ext.lower() in mime:
                data["logos"][stem] = "data:%s;base64,%s" % (mime[ext.lower()], base64.b64encode(io.open(os.path.join(logo_dir, name), "rb").read()).decode("ascii"))
    for stem in sorted(data["logos"]):
        if stem + "_w" in data["logos"]:
            css += '\n.stage[data-o-topband="tone"] .e-slot:not(.e-slot--foot) .e-info__logo[data-logo="%s"]{content:url("%s")}' % (stem, data["logos"][stem + "_w"])
    js = read("app", "E_app.js")
    for name in sorted(n for n in app_names(".js") if n.startswith("E_") and n != "E_app.js" and mod_ok(n)):
        js += "\n;\n" + read("app", name)
    head = read("app", "head.html") if have("app", "head.html") else ""
    out = (
        '<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>' + esc(DECK["title"]) + '</title>\n' + head + '\n<style>\n' + css + '\n</style>\n</head>\n<body>\n'
        '<div class="app" id="app">\n<header class="app-head" id="app-head"></header>\n<nav class="app-toc" id="app-toc" aria-label="쪽 목록"></nav>\n'
        '<aside class="app-tree" id="app-tree" aria-label="설정 항목"></aside>\n'
        '<main class="app-view" id="app-view">\n' + "\n".join(sections) + '\n</main>\n<aside class="app-panel" id="app-panel" aria-label="바꾸기"></aside>\n</div>\n'
        '<script id="deck-data" type="application/json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + '</script>\n'
        '<script>\nvar DECK_SCRIPTS = {};\n' + "\n".join(scripts) + '\n</script>\n<script>\n' + js + '\n</script>\n</body>\n</html>\n')
    seen = {}
    for gid in (m.group(2) for m in ID_RE.finditer(out)):
        seen[gid] = seen.get(gid, 0) + 1
    used = {m.group(2) for m in URL_REF_RE.finditer(out)}
    for frag in re.findall(r"<svg\b.*?</svg>", out, flags=re.S):   # SVG 안의 <use href="#…"> · xlink:href 도 정의가 있어야 한다
        used |= {m.group(3) for m in HREF_RE.finditer(frag)}
    dup = sorted(g for g in used if seen.get(g, 0) > 1 and g not in CSS_REFS)   # CSS 가 가리키는 정의는 같은 부품을 되풀이한 것 — 첫 정의를 쓴다(R05-5)
    gone = sorted(g for g in used if g not in seen)
    target = os.path.join(OUT_DIR, "작업자료") if TRY else OUT_DIR
    os.makedirs(target, exist_ok=True)
    path = os.path.join(target, OUT_NAME)
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("만듦", path, "%.1f KB" % (os.path.getsize(path) / 1024.0), "· 쪽 %d / %d" % (len(built), len(ORDER)))
    print("  색 바꾼 곳(계열별)", dict(sorted(COLOR_STAT.items())), "· 그림", sorted(ART_USED), "· 채움 정의 — 여럿인 id", dup[:6], "정의 없는 id", gone[:6])
    return 1 if (dup or gone) else 0


if __name__ == "__main__":
    sys.exit(main())
