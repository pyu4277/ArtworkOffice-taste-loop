# 대조표 만들기 — 원본 값(cm · pt) → 16:9 로 옮긴 목표 값(px) → 화면에서 잰 값(px)
#   python -X utf8 -I 도구/make_compare_table.py <잰 값 json> <출력.md> [양식 이름] [판 이름] [양식 설정 json]
#   양식 설정 json(src_B/form.json 꼴)을 주면 그 양식의 원본 크기(cm) · 글자 배율 · 쪽 이름(titles) · 규칙별 쓰는 곳(rule_use)을 씀
# 잰 값 json 은 브라우저에서 무대(1920 x 1080 기준)의 요소마다 자리 · 크기 · 글자 크기 · 색을 잰 것이다
#   요소의 data-b(원본 cm "x y w h")와 옮김 규칙(클래스)으로 목표 값을 다시 셈해 잰 값과 견준다
# 원본의 글은 싣지 않는다(요소 이름 · 수치 · 색만)
import io, json, sys

UX, UY = 1920 / 29.7, 1080 / 21.0
PT = UY / (72 / 2.54)
RULE = {
    "h": "가로 자리 · 너비는 가로 배율, 세로는 세로 배율",
    "v": "크기는 세로 배율, 가운데 자리만 가로 배율",
    "vv": "자리 · 크기 모두 세로 배율(왼쪽 끝에 붙은 머리 물체)",
    "vl": "왼쪽 끝 자리만 가로 배율, 크기는 세로 배율",
    "vr": "오른쪽 끝 자리만 가로 배율, 크기는 세로 배율",
    "g": "묶음 기준 자리만 가로 배율, 묶음 안은 세로 배율",
    "o": "가로 자리 · 너비는 가로 배율, 세로는 세로 배율",
}
SHORT = {"h": "열", "v": "물체", "vv": "머리", "vl": "왼쪽 맞춤", "vr": "오른쪽 맞춤", "g": "묶음", "o": "열"}
TITLE = {
    "A00": "공통 틀", "A01": "A-01 표지(원본 1장)", "A02": "A-02 목차(원본 2장)", "A03": "A-03 대주제 표지(원본 3장)",
    "A04": "A-04 문제 → 해결(원본 4장)", "A05": "A-05 라벨 칸 + 내용 줄(원본 5장)", "A06": "A-06 연결 관계도(원본 6장)", "A07": "A-07 기관 소개(원본 7장)",
    "A08": "A-08 전면 사진(원본 10장)", "A09": "A-09 큰 그림 + 목록(원본 16장)", "A10": "A-10 목표 체계(원본 15장)", "A11": "A-11 연차 표(원본 17장)", "A15": "A-15 세 구역 도식(원본 29장)",
    "A12": "A-12 연차 열 카드(원본 18장)", "A13": "A-13 지표 표(원본 21장)", "A14": "A-14 산출물 화면(원본 22장)",
    "A16": "A-16 머리 문장 + 관계 그림(원본 31장)", "A17": "A-17 구성도 + 세 열 칸 + 아래 목록(원본 32장)", "A18": "A-18 2단 상자(원본 33장)", "A19": "A-19 도넛 그래프 + 금액 표(원본 35장)", "A20": "A-20 끝(원본 36장)",
    "A21": "A-21 붙임 구분(원본 37장)", "A22a": "A-22a 붙임 · 글 쪽(원본 73장)", "A22b": "A-22b 붙임 · 글 + 표 쪽(원본 39장)", "A22c": "A-22c 붙임 · 글 + 그림 쪽(원본 47장)",
    "A22d": "A-22d 붙임 · 그림 + 표 쪽(원본 48장)", "A22e": "A-22e 붙임 · 그림 위주 쪽(원본 38장)",
}


def target(it):
    b = [float(v) for v in it["b"].split()]
    x, y, w, h = b
    r = it["rule"]
    if r in ("h", "o"):
        return x * UX, y * UY, w * UX, h * UY
    if r == "v":
        return (x + w / 2) * UX - w * UY / 2, y * UY, w * UY, h * UY
    if r == "vv":
        return x * UY, y * UY, w * UY, h * UY
    if r == "vl":
        return x * UX, y * UY, w * UY, h * UY
    if r == "vr":
        return (x + w) * UX - w * UY, y * UY, w * UY, h * UY
    if r == "g":
        gx = float(it["gx"])
        return gx * UX + (x - gx) * UY, y * UY, w * UY, h * UY
    raise SystemExit("모르는 규칙 " + r)


def f1(v):
    return ("%.1f" % v).replace("-0.0", "0.0")


def main():
    data = json.load(io.open(sys.argv[1], encoding="utf-8"))
    name = sys.argv[3] if len(sys.argv) > 3 else "양식 A"
    ver = sys.argv[4] if len(sys.argv) > 4 else "V001"
    use = {
        "h": "본문 틀 · 라벨 열 · 표의 머리 칸과 선 · 대주제 탭 · 카드와 상자 · 그림 자리",
        "v": "꺾쇠 · 고리 · 로고 자리 · 사람 사진 자리 · 값 강조 별 · 쪽 번호 · 작은 벡터 그림",
        "vv": "사업 이름 줄 · 번호 상자 · 쪽 제목 · 표지 위 로고 자리 · 1단계 알약과 기호",
        "vl": "2단계 알약 · 체크 기호 · 제목 띠의 접힌 모서리",
        "vr": "대주제 표지의 사업 이름 · 아이콘 줄 · 오른쪽 아래 장식, 옅은 큰 숫자",
        "g": "표지의 띠 · 제목 · 날짜 · 책임자 줄, 로고 줄, 목차 목록, 대주제 이름과 소주제 목록, 알약 속 기호",
    }
    if len(sys.argv) > 5:   # 다른 양식 — 원본 크기와 글자 배율이 다름
        global UX, UY, PT
        form = json.load(io.open(sys.argv[5], encoding="utf-8"))
        UX, UY, PT = 1920 / form["cm"][0], 1080 / form["cm"][1], form["pt_px"]
        TITLE.update(form.get("titles", {}))
        use.update(form.get("rule_use", {}))
    out = []
    out.append("# 레퍼런스 템플릿 %s 대조표 %s" % (name, ver))
    out.append("")
    out.append("원본 값 → 16:9 로 옮긴 목표 값 → 화면에서 잰 값을 요소마다 나란히 둔 표")
    out.append("")
    out.append("- 원본 값: PPT 파일에서 도형마다 읽은 자리 · 크기(cm) · 글자 크기(pt) · 색 — 묶음 안 도형은 묶음 변환을 풀어 장 기준 자리로 바꾼 값")
    out.append("- 목표 값: 무대 1920 × 1080 px 로 옮긴 값 — 가로 배율 %.4f px/cm · 세로 배율 %.4f px/cm · 글자 1pt = %.4f px" % (UX, UY, PT))
    out.append("- 잰 값: 브라우저에서 결과물 HTML 을 열어 요소의 테두리 상자 · 글자 크기 · 색을 읽은 값(무대 배율로 나눠 1920 × 1080 기준으로 고침)")
    out.append("- 차이: 자리 · 크기 네 값 가운데 목표와 가장 크게 벌어진 값(px)")
    out.append("- 선(높이나 너비가 0 인 요소)의 잰 값에는 선 굵기 1 ~ 1.5 px 가 들어감")
    out.append("- 원본의 글은 싣지 않음")
    out.append("")
    out.append("## 옮김 규칙")
    out.append("")
    out.append("| 표의 표기 | 규칙 | 쓰는 곳 |")
    out.append("|---|---|---|")
    out.append("| 열 | %s | %s |" % (RULE["h"], use["h"]))
    out.append("| 물체 | %s | %s |" % (RULE["v"], use["v"]))
    out.append("| 머리 | %s | %s |" % (RULE["vv"], use["vv"]))
    out.append("| 왼쪽 맞춤 | %s | %s |" % (RULE["vl"], use["vl"]))
    out.append("| 오른쪽 맞춤 | %s | %s |" % (RULE["vr"], use["vr"]))
    out.append("| 묶음 | %s | %s |" % (RULE["g"], use["g"]))
    out.append("")
    worst = []
    for pid in data["base"]["pages"]:
        pg = data["pages"][pid]
        out.append("## %s" % TITLE.get(pid, pid))
        out.append("")
        out.append("| 요소 | 규칙 | 원본 x, y · w × h (cm) | 목표 x, y · w × h (px) | 잰 값 x, y · w × h (px) | 차이 (px) | 글자 원본 pt → 목표 px / 잰 px | 색 원본 / 잰 값 |")
        out.append("|---|---|---|---|---|---|---|---|")
        for it in pg["items"]:
            cells = [it["m"]]
            if it["b"]:
                tx, ty, tw, th = target(it)
                b = it["b"].split()
                d = max(abs(tx - it["x"]), abs(ty - it["y"]), abs(tw - it["w"]), abs(th - it["h"]))
                cells += [SHORT[it["rule"]], "%s, %s · %s × %s" % tuple(b), "%s, %s · %s × %s" % (f1(tx), f1(ty), f1(tw), f1(th)),
                          "%s, %s · %s × %s" % (f1(it["x"]), f1(it["y"]), f1(it["w"]), f1(it["h"])), f1(d)]
                worst.append((d, pid, it["m"]))
            else:
                cells += ["–", "–", "–", "%s, %s · %s × %s" % (f1(it["x"]), f1(it["y"]), f1(it["w"]), f1(it["h"])), "–"]
            if it["pt"]:
                cells.append("%s → %s / %s" % (it["pt"], f1(float(it["pt"]) * PT), f1(it["fs"])))
            else:
                cells.append("–")
            col = []
            if it["c"]:
                col.append("글자 %s / %s" % (it["c"], it["color"]))
            if it["bg"]:
                got = it["bgc"] if it["bgc"] not in ("000000@0",) else ("그라데이션" if "gradient" in it["bgi"] else "없음")
                col.append("바탕 %s / %s" % (it["bg"], got))
            cells.append(" · ".join(col) if col else "–")
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
    worst.sort(reverse=True)
    out.append("## 차이가 큰 요소")
    out.append("")
    out.append("| 차이 (px) | 쪽 | 요소 |")
    out.append("|---|---|---|")
    for d, pid, m in worst[:12]:
        out.append("| %s | %s | %s |" % (f1(d), pid, m))
    out.append("")
    slots = [(pid, s) for pid in data["base"]["pages"] for s in data["pages"][pid].get("slots", [])]
    if slots:
        out.append("## 장식 그림 자리와 그림 자리")
        out.append("")
        out.append("- 장식 그림 자리: 원본에서 비트맵 장식이 놓인 곳 — `src_%s/art/<이름>.svg` 가 있으면 빌드가 그 자리에 넣고, 없으면 「장식 그림 자리」 표시" % name[-1])
        out.append("- 그림 자리 · 사진 자리: 원본에서 사진 · 화면 캡처 · 서류 그림이 놓인 곳 — 예시 그림 없이 자리만 표시")
        out.append("- 크기는 화면에서 잰 값(1920 × 1080 기준 px)")
        out.append("")
        out.append("| 쪽 | 종류 | 이름 | 원본 x y w h (cm) | 잰 자리 x, y (px) | 잰 크기 w × h (px) | 그림 파일 |")
        out.append("|---|---|---|---|---|---|---|")
        for pid, s in slots:
            kind, _, nm = s["kind"].partition(":")
            if kind == "art":
                out.append("| %s | 장식 그림 자리 | %s | %s | %s, %s | %s × %s | %s |" % (pid, nm, s["b"], s["x"], s["y"], s["w"], s["h"], "들어감" if s.get("img") else "없음(자리 표시)"))
            else:
                out.append("| %s | %s | – | %s | %s, %s | %s × %s | – |" % (pid, nm, s["b"], s["x"], s["y"], s["w"], s["h"]))
        out.append("")
    out.append("## 화면 너비별 확인")
    out.append("")
    out.append("| 화면 너비 (px) | 쪽 | 문서 너비 / 화면 너비 | 가로 넘침 | 설명 글 크기 (px) | 14 px 보다 작은 글 수 | 누르는 곳 최소 높이 (px) | 무대 크기 | 메뉴 탭 수 · 메뉴 안쪽 너비 / 보이는 너비 · 높이 · 고른 탭 보임 |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    for w in sorted(data.get("widths", {}), key=lambda v: int(v)):
        for pid, r in data["widths"][w].items():
            mn = r.get("menu")
            menu = "%s · %s / %s · %s · %s" % (mn["n"], mn["scrollW"], mn["clientW"], mn["h"], "보임" if mn["onVisible"] else "안 보임") if mn else "–"
            out.append("| %s | %s | %s / %s | %s | %s | %s | %s | %s | %s |" % (w, pid, r["scrollW"], r["clientW"], "있음" if r["overflow"] else "없음", f1(r["body"]), r["smallText"], r["minBtn"], r["stage"], menu))
    out.append("")
    if data.get("menuRows"):
        out.append("## 넓은 화면에서 메뉴 탭이 접히는 줄 수")
        out.append("")
        out.append("| 화면 너비 (px) | 탭 수 | 줄 수 | 탭 최소 높이 (px) | 메뉴 안 가로 밀림 | 쪽 가로 넘침 |")
        out.append("|---|---|---|---|---|---|")
        grouped = {}
        for w in sorted(data["menuRows"], key=lambda v: int(v)):
            r = data["menuRows"][w]
            if "per" in r:   # 묶음 단추 줄이 있는 판 — 줄 수 = 묶음 단추 줄 + 묶음 가운데 가장 많이 접힌 쪽 단추 줄
                grouped[w] = r
                min_h = min([r["groupMinH"]] + [p["minH"] for p in r["per"]])
                scroll = any(p["menuScroll"] for p in r["per"])
            else:
                min_h, scroll = r["minH"], r["menuScroll"]
            out.append("| %s | %s | %s | %s | %s | %s |" % (w, r["n"], r["rows"], min_h, "있음" if scroll else "없음", "있음" if r["pageOverflow"] else "없음"))
        out.append("")
        if grouped:
            out.append("묶음 단추 줄이 있는 판 — 줄 수는 묶음 단추 줄과 그 묶음의 쪽 단추 줄을 더한 값 가운데 가장 큰 값")
            out.append("")
            out.append("| 화면 너비 (px) | 묶음 단추 줄 | 묶음(쪽 수) | 쪽 단추 수 | 쪽 단추 줄 | 눌린 묶음 단추 수 |")
            out.append("|---|---|---|---|---|---|")
            for w, r in grouped.items():
                for p in r["per"]:
                    out.append("| %s | %s | %s | %s | %s | %s |" % (w, r["groupRows"], p["g"], p["shown"], p["rows"], p["pressed"]))
            out.append("")
    io.open(sys.argv[2], "w", encoding="utf-8", newline="\n").write("\n".join(out))
    n = sum(len(data["pages"][p]["items"]) for p in data["pages"])
    print("요소", n, "· 가장 큰 차이", ["%s %s %.1f" % (p, m, d) for d, p, m in worst[:14]])


if __name__ == "__main__":
    main()
