# ArtworkOffice-deck-kit — 발표자료 양식 키트

받은 PPT 발표자료를 **내용 없는 HTML 양식**으로 옮기고, 그 양식으로 만든 HTML 발표자료를 **브라우저에서 바로 고치고**, 마지막에 **발표용 최종본**으로 바꾸는 키트입니다. 취향 학습 스킬(ArtworkOffice-taste-loop)과 따로 설치해 쓸 수 있습니다.

## 설치

Claude Code

```
/plugin marketplace add pyu4277/ArtworkOffice-taste-loop
/plugin install ArtworkOffice-deck-kit@ArtworkOffice
```

설치 없이 쓰려면 `skills/ArtworkOffice-deck-kit/` 폴더를 프로젝트의 `.claude/skills/` 아래에 복사합니다. 필요한 것: Python 3.8 이상(조립 · 변환), 장 그림을 보려면 pymupdf · Pillow, 브라우저 검사(.mjs)는 ego-browser.

## 바로 해 보기

```
python -X utf8 -I skills/ArtworkOffice-deck-kit/editor/new_deck.py 내덱
python -X utf8 -I skills/ArtworkOffice-deck-kit/editor/build_deck.py 내덱
```

만들어진 `견본_01_편집양식_V001_편집본.html` 을 브라우저로 열면 편집 화면이 나옵니다.
- 위 머리 줄: 쪽 목록 · 되돌리기(Ctrl+Z) · 다시 하기(Ctrl+Y) · 글자 크게 · 작게 · 발표 보기 · PDF 인쇄 · 발표용 최종 변환
- 왼쪽: 설정 항목 나무(모든 쪽 · 정보 항목 · 이 쪽의 꼴 · 고른 항목 · 설정 파일)
- 가운데: 무대(글 상자를 눌러 고르고, 끌어서 옮기고, 두 번 눌러 글을 고침)
- 오른쪽: 고른 것의 값 패널(색 · 글꼴 · 크기 · 줄 수 · 켜고 끄기)

자세한 쓰는 법 · PPT 를 HTML 양식으로 옮기는 순서 · 쪽 문법은 `skills/ArtworkOffice-deck-kit/SKILL.md` 에 있습니다.

## 들어 있는 것

| 폴더 | 무엇 |
|---|---|
| `convert/` | PPTX 값 뽑기(도형 · 글 · 표 · 기호 · 들여쓰기 · 물려받는 색) · 원본과 나란히 견주기 · 대조표 도구 |
| `forms/` | 두 가지 양식(A: 가로 A4 계획서 발표 꼴 · B: 4:3 보고 꼴)의 부품 CSS 와 작은 그림 |
| `editor/` | 조립(build_deck.py) · 새 덱(new_deck.py) · 자체 시험(kit_selftest.py) · 편집 화면 틀과 모듈 · 발표용 변환(tools/present_only.py) |
| `sample/` | 견본 덱(쪽 다섯 — 글은 모두 자리 표시) |
