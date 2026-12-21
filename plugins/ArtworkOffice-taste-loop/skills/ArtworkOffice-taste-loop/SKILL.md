---
name: ArtworkOffice-taste-loop
description: 교육용 자료(발표자료·교재·보조자료·영상·보고서·워크시트 등)를 만들 때마다 사용자의 취향을 인터뷰(GUI-Interview.html — 사이드 트리·예시·지난 프로젝트를 끌어다 넣는 반응형 앱)로 확인하고, 제작 전 계획 → 제작 중 검토 → 결과물 비교 → 완료 후 저장소 갱신으로 "이건 좋아/이건 싫어"를 학습해 다음 자료의 품질을 올리는 스킬. 같은 선택을 또 골라도 그 사이 진화한 방법으로 만든다. "새 자료 만들자", "발표자료·교재·보조자료·영상·보고서", "인터뷰", "취향", "검토 페이지", "환경 점검", "프로젝트 마무리·교훈 정리" 같은 말이 나오면 이 스킬을 먼저 읽는다. 프로젝트 규칙(AGENTS.md·CLAUDE.md 등)이 있으면 그 규칙이 우선한다.
---

# ArtworkOffice-taste-loop — 취향 학습·진화 스킬

자료를 만들 때마다 ① 인터뷰로 만들 자료의 정보를 모두 얻고 → ② 만들기 전에 기존 취향을 분석해 적용 계획을 세우고 → ③ 만들면서 방향이 틀어지지 않는지 모니터링하고 사용자 검토로 피드백을 모으고 → ④ 결과물 뒤 버전별 자료와 학습 내용을 비교 분석하고 → ⑤ 완료 뒤 피드백·교훈을 정밀 분석해 저장소를 갱신한다. **갱신 = 무조건 추가가 아니다.** 품질을 떨어뜨리거나 악영향이 있을 수 있으면 반영하지 않는 판단까지 이 스킬의 일이다. 모든 단계는 **"이렇게 한다"** 로 적혀 있고, 단계마다 「완료 기준」이 있다.

## Write headings and explanations that identify the actual work

Name the object, comparison or decision that gives a heading meaning. Explain technical terms with observable examples at the reader's level. Honor the form's printed labels and any exact wording the user requires. For work in a configured project, read its private wording rules and rejected phrases before drafting. Inspect headings in figures as well as searchable text.

### Faculty teaching records

- Identify the reader and the purpose of each section. An approved plan can describe intended work. A record submitted after instruction describes what was taught, in the past tense. State why the instructor chose a particular example, comparison, control or sequence. Specify what distinction could be made, what alternative explanation was ruled out, or what design decision the evidence supported. Vary the prose according to the episode.
- Trace the order of physical work before assigning meetings. Mark when each specimen, tool or observation was available. Inspection of an intact instrument must precede disassembly; later interpretation can use earlier observations. When dates, specimens, design values or measurements differ, use available records to establish which belongs to which. Keep the original uncertainty where the evidence is inconclusive.
- Base observations on student work, recorded results or attributed reflections. A purpose stated in a plan does not establish achievement. A later reflection can illuminate earlier instruction when identified as retrospective. Distinguish measured quantities, qualitative ratings, calculations and proposed tests. Avoid inventing a learner's words, feelings or improvement.
- Apply the user's requested hierarchy, numbering and pagination consistently across the overview, plan and lesson records. If the form requires one full page per lesson, keep the heading, fields and corresponding visual together. Caption what the visual demonstrates; retain source locators privately when the submission omits them. Keep any citations the actual brief requires.
- Reopen the editable document and inspect its print rendering. Check individual headings and fields against the schedule, confirm visual counts where specified, and check for clipped text, split lessons, obsolete figure labels and wording the user rejected. Preserve accepted editions when revising.

Keep project-specific wording, institutions, schedules, image counts, pupil or staff remarks, measurements and accepted work samples in the private project store. Populate the distributable skill and its starter only with general procedures and synthetic examples.

## 위치 — 엔진과 데이터는 따로 있다

- **엔진** `<skill>`: 이 문서가 있는 폴더(SKILL.md, GUI-Interview.html, scripts/, starter/). 누구에게나 같다. 프로젝트 `.claude/skills/ArtworkOffice-taste-loop/`, 개인 `~/.claude/skills/ArtworkOffice-taste-loop/`, 플러그인 설치 중 어디에 있어도 된다.
- **데이터** `<store>`: 사용자마다 다르다(차원·질문 은행·취향 항목·선택별 진화 기록·교훈·실수·프로젝트 기록). 스크립트가 찾는 순서는 `TASTE_LOOP_STORE` 환경 변수 → `<프로젝트 루트>/.claude/ArtworkOffice-taste-loop-data/` → `~/.claude/ArtworkOffice-taste-loop-data/` → 없으면 `<skill>/starter/`(빈 저장소, 읽기만). 지금 어디를 쓰는지는 `python3 -I <skill>/scripts/store.py`가 알려 준다.
- **처음 쓸 때**: `python3 -I <skill>/scripts/init_store.py`(프로젝트용) 또는 `--personal`(여러 프로젝트에서 같은 취향). starter를 데이터 폴더로 복사하고, 이미 있는 파일은 덮어쓰지 않는다.
- **1.10.0 에서 1.11.0 으로 올릴 때**: 플러그인이나 스킬 폴더를 새 버전으로 바꾼 뒤 `python3 -I <skill>/scripts/upgrade_store.py` 를 한 번 실행한다. 새로 생기는 것은 4team1set 메인 경로 예시 `four_team.example.json` 하나이고, 이미 있는 파일과 `four_team.json` 은 바꾸지 않는다. 4team1set 은 올린 뒤에도 꺼져 있고, 4팀 훅을 등록하기 전에는 아무것도 막지 않는다. 등록과 되돌리기는 배포본 안내(README)의 「1.11.0 으로 올리기」를 따른다.
- **1.13.0 으로 올릴 때**: 같은 `upgrade_store.py` 가 방법 카드 `knowledge/methods.json`(빈 파일)을 만든다. 이미 있으면 그대로 둔다. 그 뒤 `check_store.py` 가 시작할 때 읽는 `knowledge/07_작업방법_요약.md` 를 만든다. 작업 진화 일지는 작업 폴더마다 처음 갈래를 열 때 생긴다(4-1).
- 이 문서에서 `dimensions.json`·`questions.json`·`preferences.json`·`knowledge/…`라고 쓴 것은 **모두 `<store>` 안의 파일**이다. 갱신(6절)도 `<store>`에만 한다. 엔진 폴더(특히 플러그인 설치 폴더)에는 쓰지 않는다.
- **프로젝트별 절차** `<store>/PROJECT.md`(있으면 1절에서 반드시 읽는다): 그 프로젝트의 규칙 파일과 절 번호, 작업 폴더 구조, 파일 이름 규칙, 공유본(단일 파일) 만드는 명령, 쓰는 에이전트·브라우저·생성 도구, 커밋 메시지 형식, 규칙을 고치는 곳. 이 문서와 PROJECT.md가 다르면 **PROJECT.md와 프로젝트 규칙이 이긴다.** 취향은 규칙과 충돌하면 규칙이 이긴다.
- 작업 폴더: 자료 하나를 만드는 폴더(프로젝트 루트 기준). 스크립트의 `--lecture <작업폴더>`가 이것이다. 그 안의 `materials/`에 계획·피드백·인터뷰 파일을 둔다.

## 0. 이 스킬이 다루는 지식 — 세 층

| 층 | 무엇 | 파일 | 인터뷰에서 |
|---|---|---|---|
| **A. 차원(큰 구분)과 하위 카테고리(값)** | 프로젝트를 설명하는 좌표: 파일형식·콘텐츠 유형·목적·대상(0~3세 … 어르신)·환경·발표자 유무·전체 길이·분야·언어·형식·원자료·제약·시리즈·학습 맥락·실행 모드 | `dimensions.json` | 1부: 큰 구분부터 고른다(지난 프로젝트의 값이 기본값) |
| **B. 취향 항목(entry)** | 차원 값 조건(scope) 아래에서 안정적인 선호. "이렇게 한다" 한 문장 + 범위·세기·이유·예시·출처·상태 | `preferences.json`(정본), `questions.json`(질문 은행), `knowledge/choices.json`(선택별 진화 기록), `knowledge/00_취향_요약.md`(자동 생성) | 2부: 이번 차원 값에 **맞는 항목만** 「이번에도 그대로 / 이번엔 다르게 / 항상 바꾸기」. 값이 없는 항목만 새로 묻는다 |
| **C. 프로젝트별 결정** | 주제·범위, 구성·챕터·흐름, 챕터별 시간 배분, 원자료 배치, 문구, 생성 목록, 퀴즈 내용 | 작업 폴더 `materials/00_제작계획.md` (저장소에 넣지 않는다) | 3부 + 원자료 분석 뒤 「구성 확인」 |

규칙·절차(정확성, 원자료 전수 분석, 출처·개인정보, 파일 이름, 검수 체크리스트)는 취향이 아니다. 프로젝트 규칙 파일과 이 문서의 절차에 둔다.

**취향인가, 프로젝트별 결정인가 — 판단 기준 5개** (하나라도 "아니오"면 프로젝트별 결정으로 기록한다)
1. 안정성: 같은 차원 값이면 다음 프로젝트에서도 같은 답이 나오는가?
2. 내용 독립성: 자료의 구체 내용을 몰라도 답할 수 있는가?
3. 선호인가: 사용자의 좋아/싫어인가, 아니면 사실·제약(마감·크레딧 한도·원자료 유무)인가? 사실·제약은 차원 값이나 프로젝트 기록이다.
4. 규칙 여부: 이미 프로젝트 규칙이면 entry는 그 규칙을 가리키는 참조(`source.kind: rule`)로만 둔다.
5. 근거 세기와 반복: 1 직접 말함 > 2 여러 안 중 고름 > 3 고치라고 함 > 4 말없이 받아들임 > 5 Claude 추론. 세기 4는 항목을 만들지 않고 프로젝트 기록에 count만 올린다. 세기 5는 `proposed`로 두되 **확인 질문 없이** 기본값으로 쓴다 — 사용자가 바꾸지 않고 두 프로젝트를 지나면 `confirmed`, 바꾸면 그 기록이 보정이다(자율 진화 — 6절).

판정 결과는 아홉 가지 중 하나다: 취향 등록 / 프로젝트 기록만 / 차원 값 추가(`dimensions.json`) / 질문·선택지 추가(`questions.json`) / **선택별 진화 기록 갱신**(`knowledge/choices.json` — 그 선택을 고르면 지금 어떻게 만드는지: 방법·점검·예시·이력. 방법이 나아졌으면 version을 올린다) / **방법 카드 등록**(`knowledge/methods.json` — 질문 은행의 선택지에 매이지 않는 「이 일은 이렇게 하면 원하는 결과가 나온다」: 원하는 결과 · 도구 · 순서 · 확인 · 근거 원문. 작업 진화 일지(4-1)에서 올린다) / 템플릿 등록(`knowledge/04_템플릿_목록.md`) / 규칙 승격 제안(프로젝트 규칙 파일 — 고치는 곳은 PROJECT.md) / 폐기. 같은 차원 값에서 **3회 반복**되거나 사용자가 "항상/앞으로도"라고 말하면 취향·템플릿 승격 후보다.

**진화의 뜻**: 참고 서랍에 지난 프로젝트를 쌓는 것으로 끝나지 않는다. 마무리 갱신은 트리의 **위쪽 구분까지** 올라간다 — 새 대상·환경·형식이 나왔으면 1부 값에, 새 질문·선택지가 필요했으면 2부에, 방법이 나아졌으면 선택별 진화 기록에. 그래서 **같은 선택을 또 골라도 다음 프로젝트는 진화한 방법으로 만들어진다.**

**「등등」 규칙**: 사용자가 「등등」·「etc」라고 쓰면, 쓴 항목 외에 중요한데 빠진 항목을 철저히 분석·추론해 채운다. 추론으로 넣은 것은 `source`를 「추론」으로 표시하고, 인터뷰나 보고에서 사용자가 확인할 수 있게 보여 준다. 차원의 값 목록과 질문 선택지는 이 규칙으로 유지한다.

**작업 환경**: 사용자가 쓰는 에이전트·브라우저 도구·생성 도구·요금 제약은 `<store>/PROJECT.md`에 적는다. 그런 도구 지침이 특정 PC에서만 성립하면 2절의 실행 모드로 푼다(클라우드에서 막지 않는다).

## 1. 시작할 때 반드시

1. **기록부터 읽는다.** `<store>/PROJECT.md`(있으면 전체), `knowledge/00_취향_요약.md` 전체, **`knowledge/07_작업방법_요약.md` 전체**(원하는 결과가 나온 방법 — 같은 종류의 일이면 그 카드의 순서대로 시작한다, 1.13.0), `knowledge/01_교훈_기록.md` 마지막 3건, `knowledge/05_실수_기록.md` 전체(같은 실수를 되풀이하지 않기 위해 — 읽을 때는 각 줄의 「바람직한 방법」 칸을 따른다), `dimensions.json`의 차원 목록, `python3 -I <skill>/scripts/recommend.py stats`(대화 추천 적중률 · 배운 규칙 · 갈린 칸 — 같은 상황인데 다르게 끝난 것을 단서로 풀었는지 그때그때 취향으로 두었는지 · 최근 바뀐 판단). 이어서 하는 프로젝트면 그 작업 폴더의 `materials/00_제작계획.md`와 `01_피드백_기록.md`.
2. **저장소를 확인·검증한다.** `python3 -I <skill>/scripts/store.py`로 데이터 폴더를 확인한다. starter(읽기 전용)라고 나오면 사용자에게 알리고 `init_store.py`로 만든다. 그다음 `python3 -I <skill>/scripts/check_store.py` → `문제 없음`이어야 한다. 오류가 있으면 먼저 고친다(JSON이 깨진 채로 작업하지 않는다). 「옛 구조」 경고가 나오면 `python3 -I <skill>/scripts/upgrade_store.py`로 데이터 폴더를 새 구조로 올린다(기록은 지우지 않는다. 엔진을 업데이트한 뒤 한 번). 「반영 대기 구조 편집」 정보가 나오면 그 편집은 인터뷰에 이미 보이고, 파일 반영은 6절 마무리 때 한다.
3. **환경을 점검한다.** Linux·macOS·클라우드: `python3 -I <skill>/scripts/check_env.py`. Windows도 파이썬이 있으면 `python -X utf8 -I <skill>\scripts\check_env.py`, 없으면 사용자에게 `powershell -ExecutionPolicy Bypass -File <skill>\scripts\check_env.ps1` 실행을 부탁하고 결과를 붙여 받는다. 프로젝트가 꼭 갖춰야 하는 도구는 `<store>/env_tools.json`에 적으면 두 점검이 함께 판정하고, 세션 시작 요약이 「필수 중 없음」으로 알린다 — 없으면 시작 전에 설치한다(형식은 `check_env.py` 머리말). 생성·디자인 커넥터(예: Higgsfield·Figma)는 스크립트가 못 본다 — Claude가 자기 도구 목록에서 찾아 표에 보탠다. 결과 표를 계획 문서의 「환경 점검」 절에 적는다. 기준은 `knowledge/06_환경_점검_기준.md`와 PROJECT.md.
4. **실행 모드를 제안한다**(2절). 지난 프로젝트의 선택이 기본값이다. 사용자가 인터뷰 1부에서 고른다.
5. 이번 일이 **새 프로젝트 / 이어서 / 마무리** 중 무엇인지 정한다. 새 프로젝트면 3절로, 이어서면 계획 문서의 「작업현황」부터, 마무리면 6절로 간다.

완료 기준: 데이터 폴더, 환경 표, 실행 모드 제안, 적용 후보 entry 목록(`match.py`)과 충돌 목록이 보고에 있다.

## 2. 실행 모드 — 환경 지침은 강제가 아니라 선택

세션 종류는 스크립트가 안다(클라우드 `CLAUDE_CODE_REMOTE=true`, 아니면 로컬). 그 위에서 **프로젝트마다 사용자가 고른다**(차원 `exec_mode`).

| 모드 | 쓸 수 있는 것 | 못 하는 것 → 처리 |
|---|---|---|
| **클라우드** | Claude 서브에이전트 병렬(단위마다 모델·effort 선택), 연결된 커넥터(호출 가능 여부는 점검 때 확인), 웹 검색·읽기, 세션에 설치된 도구, 게시 페이지 검토 | PC에만 있는 도구(PROJECT.md에 적힌 브라우저 화면 검수·다른 에이전트·로컬 MCP 등) → **막지 않고** 계획 문서 「PC에서 할 일」에 쌓는다. 프로젝트 규칙상 대체가 금지된 것은 "못 했다"로 보고한다 |
| **PC 멀티에이전트** | 위 전부 + PC의 도구와 다른 에이전트 | 고른 단위에 필요한 도구가 없으면 **설치 뒤 시작**(설치 안내는 PROJECT.md). 사용자가 "그냥 진행"이라고 하면 그 단위만 Claude로 대체하고 계획 문서에 적는다 |
| **혼합** | 클라우드에서 계획·분석·빌드·게시, PC에서 화면 검수·PC 전용 단위 | 인수인계는 「PC에서 할 일」 목록과 커밋으로. PC 대화가 목록을 읽고 처리한 뒤 완료 표시 |

- 배정표(3.2절)에는 단위마다 **실행 환경** 칸(클라우드 가능 / PC 전용 / 둘 다)을 둔다. 클라우드 모드에서 PC 전용 단위는 「PC에서 할 일」로 보내거나, 사용자 승인 아래 Claude 서브에이전트로 대체하고 품질·비용 차이를 적는다.
- 세션 시작 훅(`scripts/session_start.sh`)은 데이터·환경 요약을 넣을 뿐 아무것도 막지 않는다. 막는 판단은 이 절에서 모드에 따라 한다.

## 3. 인터뷰 1부 → 계획 → 원자료 분석 → 구성 → 레퍼런스

### 3.0 자율 인터뷰 — 첨부자료 · 대화로 먼저 알아보기 → 추천이 골라진 인터뷰 (엔진 1.4.0 · 1.6.0 · 준비 완료 점검표 1.7.0 · 받은 자료 하나하나 1.8.0)
인터뷰 페이지를 만들기 **전에** 미리 받은 첨부자료와 대화로 이번 자료가 무엇을·어떻게 해야 하는지 알아보고, 더 물을 것이 없을 때까지 물은 뒤, 그 결과와 지난 기록으로 1·2·3부 답을 **미리 골라 둔 채** 정형 인터뷰를 연다(1.6.0). 사용자는 다른 것만 바꾸면 된다. 바꾼 것은 기록되어 다음 추천이 스스로 고쳐진다 — 이 진화에 **확인 질문은 하지 않는다**(6절).
0-0. **듣기 모드 — 사전 인터뷰의 기본**(1.7.0): 사전 인터뷰가 시작되면 사용자가 「됐어」(같은 뜻: 됐다 · 끝 · 이제 해 · 정리해 등)라고 할 때까지 **듣기만 한다.**
   - 듣는 동안 답 · 질문 · 요약 · 분석을 내지 않는다(내는 것은 아래 한 줄과 말씀을 나눈 목록뿐). 사용자 말씀마다 `python3 -I <skill>/scripts/recommend.py listen <작업폴더>/materials/인터뷰/00_추천.json --said-file <말씀을 글자 그대로 저장한 임시 파일>` 으로(말씀을 UTF-8 파일로 저장해 넘긴다 — 셸이 인자 속 따옴표를 지우거나(예: Windows PowerShell 5.1) 파이프가 한글을 `?` 로 바꾸는 곳에서도 원문 그대로 남는다. `--said "<원문>"` · 표준 입력 `--said -` 는 그런 문제가 없는 셸에서만. 추천 파일은 `…/인터뷰/00_추천.json` 자리여야 하고, 다른 자리면 아무것도 쓰지 않고 거절한다 — 일부러 다른 자리에 쓸 때만 `--anywhere`) `00_대화요약.md` 끝에 글자 그대로 쌓고(프로젝트에 요청 기록 · 현황판이 있으면 PROJECT.md 가 정한 곳에도 원문으로 남긴다), 화면에는 말씀을 나눈 목록(아래)과 한 줄만 쓴다: 「(듣는 중 — 「됐어」라고 하시면 정리해 드립니다)」.
   - **말씀을 네 칸으로 나눠 보여 드린다**(1.16.0 — 듣기가 끝난 뒤의 말씀도 같다): 말씀이 올 때마다 `python3 -I <skill>/scripts/sayings.py add --lecture <작업폴더> --file <나눔 파일>` 로 나누고, 나온 목록을 글자 그대로 보여 드린다. 나눔 파일에는 조각의 첫 말만 적고(원문은 장부에 있다), 말씀을 빠짐없이 나눈다. 듣기가 끝난 뒤의 말씀은 요청 기록(현황판)이 있으면 거기에 적고 `workpacks.py sync` 한 번호로, 없으면 나눔 파일에 「# 이번 말씀」 을 적고 `--said-file <원문 파일>` 을 더해 명령 하나로 올리고 나눈다. 위에서부터 물어 처음 맞는 칸에 둔다:
     1. 결과물과 상관없는 부탁 · 질문 · 기능 이야기인가 → **따로**
     2. 결과물을 보는 사람이 그 말을 읽게 되는가(이름 · 숫자 · 날짜 · 문장) → **결과물에**
     3. 만들 때 지키면 되는 조건인가(길이 · 꼴 · 순서 · 넣기 · 빼기) → **지키기** — 지키되 그 말을 적지 않는다
     4. 왜 그렇게 하는지 · 우리 사정 · 판단 기준인가 → **우리끼리** — 결과물에 드러나면 안 된다. 새면 드러날 낱말을 함께 적는다
     - 한 문장에 둘이 섞이면 나눈다(「새로 내면 복잡해져(우리끼리) / 모두 고친 항목에 적어 줘(지키기)」). 헷갈리면 칸 뒤에 `?` 를 붙인다 — 「우리끼리」 에 두고 확인 표시가 붙는다(새는 쪽보다 빠진 쪽이 고치기 쉽다). 묻느라 멈추지 않는다. 확인 표시는 목록에 보이는 것으로 끝이다 — 나중에 질문 창이나 답 끝에서 다시 여쭙지 않고, 이미 넘긴 결과물의 말씀은 칸을 여쭙지 않는다.
     - **작업 종류도 함께 적는다**: 나눔 파일의 말씀 번호 옆에 「# R46 | 프로젝트」, 다른 종류가 섞인 조각에는 「따로 · 진화 | 첫 말」. 넷 가운데 하나다 — 쓰다가 마음에 안 들거나 안 되어 지금 쓰고 있는 기반 시스템(백그라운드 시스템)을 고치는 일 → **백그라운드** / 그 프로젝트를 직접 하는 일 → **프로젝트** / 백그라운드로 모자라 새 기능을 만들거나 밖에서 가져와 쓰는 일 → **기능보완** / 고치고 보완한 것을 마지막으로 깃허브의 새 버전으로 올리는 일 → **진화**. 종류가 없는 옛 기록은 `sayings.py kind "R46 프로젝트, 31 진화"` 로 채운다(사용자가 정하신 것은 그대로 남는다).
     - 사용자가 「34 우리끼리」 「34 진화」 처럼 답하시면 `sayings.py fix` 로 바로 옮긴다. 말씀 앞에 「우리끼리:」 를 붙이신 줄은 AI 판단과 상관없이 그 칸이다. 사용자가 정하신 칸은 AI 가 바꾸지 않는다.
     - **프로젝트 현황판을 처음부터 함께 만든다**(1.17.0): 도구는 레포에 `scripts/project-board/build_board.py` 가 있으면 그것, 없으면 이 스킬에 함께 실린 `<skill>/project-board/build_board.py` 다. `<작업폴더>/materials/00_현황판.json` 이 없으면 첫 일로 `python3 <도구> --init <작업폴더> --name <이름>` 을 돌린다. 말씀이 올 때마다 **현황판에 먼저** `python3 <도구> --add <00_현황판.json> <글파일>` 로 원문을 잇고(머리줄 끝에 자리 판단 — 앞 답이 기다린 것에 대한 말씀 · 그 결과를 고치는 말씀이면 「# 말씀 < 이어받는 카드 ~ 이어감: 무엇을」, 그 밖은 「# 말씀 = 일 이름 ~ 새 일: 왜」. 같은 대화라도 다른 일이면 새 일이다. 줄을 닫을 때도 「# 끝 < 카드 ~ 확인하심|답함|넘어가심: 까닭」 · 기준과 열린 실은 `--threads`, 1.21.0) 그다음 듣기 기록 · 나누기를 한다(이 차례라야 카드와 칸이 같은 번호로 이어진다). **드린 답은 적지 않는다**(1.18.0): 답이 끝나면 훅(Stop, sayings-hook.cjs)이 대화에 나간 글을 글자 그대로 카드 하나로 잇는다 — 줄이거나 나눠 쓰지 않는다. **사용자가 하실 일**은 답에 「대표님이 하실 일」 제목과 번호 목록으로 적는다(명령마다 코드 칸 하나, 말씀은 「…」라고 해 주세요). 항목마다 「사용자행동」 줄이 저절로 생기고, 다음 말씀 때 실제로 하신 것을 「# 행동 < A05.2 = 그대로|다르게|안 함」 으로 적는다 — 모르면 짐작하지 않는다(1.19.0). 갈래는 말씀 하나에 서로 다른 부탁이 둘 이상일 때만이고(「# 갈래」), 훅도 대화 기록도 없는 AI 는 「# 답변」 아래에 드린 글 전체를 그대로 넣는다. 글파일의 꼴은 도구의 머리말에 있다. 현황판 없이 쓰던 작업폴더는 `workpacks.py init --lecture <작업폴더> --requests materials/00_현황판.json` 을 한 번 돌린다.
     - 프로젝트 현황판에는 말씀 카드마다 네 칸과 작업 종류 네 칸이 보이고 고른 칸에 체크가 붙는다(add · fix 가 현황판도 다시 만든다). 거기서 맞는 칸을 누르고 「복사」 한 글을 대화창에 붙여 넣으시면 위와 같이 옮긴다.
     - **현황판 전송 창구**(1.22.0, R214): 오르카 세션이면 말씀 훅이 말씀마다 `board_link.py ensure` 로 창구를 이 세션 것으로 켜 둔다. 그러면 파일로 연 현황판의 아래 띠가 「전송」 이 되고, 누르시면 고르신 것(번호와 칸)이 오르카 메시지로 이 세션에 온다. 훅이 「[현황판 전송] 사용자가 … 고르고 [전송]을 누르셨습니다」 라고 알리면 대화창에 붙여 주신 것과 똑같이 고친다 — 말씀 칸 · 작업 종류는 `sayings.py fix`, 하셨는지는 현황판 도구 `--add` 의 「# 행동 < A05.2 = 그대로|다르게|안 함」. 창구는 아무것도 저장하지 않고, 열쇠 파일(`*.board-link.js`)은 레포에 넣지 않는다. 오르카 세션이 아니면 지금처럼 「복사」 다.
     - 누르는 대로 저장되게 보시려면 `sayings.py serve`(백그라운드로) 가 낸 주소(현황판)를 드린다 — 말씀 카드의 칸을 누르면 바로 저장되고, 다음 말씀 때 훅이 무엇을 옮기셨는지 알린다. 그에 맞춰 일을 고친 뒤 `sayings.py seen "34 우리끼리"` 로 받았다고 적는다(그 사이 또 옮기셨으면 남는다).
     - 나누지 않은 말씀이 있으면 `workpacks.py check`(와, 프로젝트가 걸어 두었으면 `slides/` 쓰기 훅)가 막고, 「우리끼리」 가 섞인 지시문은 격리 집필이 맡기지 않는다. 분류를 시작하기 전 말씀은 묻지 않는다.
   - **들은 말씀은 모두 요청이다**(1.10.0): `listen` 이 말씀을 적을 때마다 작업 분할 장부(`materials/00_작업분할.json` — 3.2-2)의 요청으로도 올린다(화면은 한 줄 그대로, 듣기는 닫지 않는다). 듣는 중에 사용자가 지금 해 달라고 한 일(설정 고치기 · 따로 부탁한 확인 등)은 작업 묶음으로 만들어 묶음마다 정리본을 두고 하고, 받은 자료 분석처럼 「됐어」 뒤에 할 일은 `--after-listen` 묶음으로 올려만 둔다. 닫을 때 배치 안 된 요청 수가 나온다 — 계획 전에 0으로 만든다.
   - 듣는 동안 받은 첨부자료는 경로만 적어 두고(`00_추천.json` `attachments` — 말씀 속 파일 · 폴더 경로 · 주소는 `listen` 이 `read: unknown` 으로 적어 둔다) 읽기는 「됐어」 뒤에 한다.
   - 듣는 동안은 `recommend.py gaps` 가 물을 것을 내지 않고(종료 3, `--json` 은 `{"listening": true, "gaps": []}`), `check` · `suggest` 도 종료 3, `build_interview.py --recommend` 는 페이지를 만들지 않고, `check_ready.py` · `answers_to_plan.py` 가 제작을 막는다.
   - 「됐어」를 받으면 `recommend.py listen … --done` 으로 닫고(1.8.0 — 닫으면 받은 자료를 하나씩, 폴더는 안의 파일 수와 함께 보이고 하나하나 열라고 안내한다): 0 받은 자료를 하나하나 다 열어 처음부터 끝까지 분석 · 정리하고 → 들은 말씀과 함께 한 번에 분석 → 1 · 1-1 `gaps` 의 빈 핵심 칸만 **한 번에 묶어** 묻고 → 2~5 대화 요약 · 추천 · 인터뷰 페이지 → 6 답 기록 → 0-1 준비 완료 점검표 · 사용자 확인 → 3.1의 5 계획 → 제작.
   - **「됐어」 뒤 상세 인터뷰 페이지 없이 바로 글 · 보고서 · 원고를 지어 달라고 하면**(1.16.0): 자료를 다 읽고 분석하는 것까지는 똑같이 하되, 글은 메인이 쓰지 않고 3.2-3 격리 집필로 쓴다.
   - 사용자가 「듣기 말고 바로 물어봐」처럼 이 모드를 원하지 않는다고 하면 `--done` 으로 닫고 0(첨부자료를 끝까지 읽기)부터 한다 — 자료에 적힌 것은 다시 묻지 않는다.
0. **첨부자료 먼저 — 하나하나 · 처음부터 끝까지**(1.6.0 · 1.8.0): 사용자가 미리 준 자료(첨부 파일 · 지정한 폴더 · 알려 준 주소 · 지난 결과물)를 **묻기 전에 하나하나 다 열어 처음부터 끝까지 읽는다**(듣기 모드(0-0)이면 「됐어」를 받은 뒤 곧바로 — 듣는 동안은 경로만 적어 둔다) — 문서는 kordoc(3.3)·이음오피스, 그림은 직접 보고, 묶음은 전수(프로젝트 규칙의 원자료 분석). 읽은 범위(전부 / 일부와 그 까닭)를 적는다.
   - 자료에서 알 수 있는 칸은 그 값으로 채우고 `basis: "attached"` · `from: "<파일:쪽>"`(근거 없이 attached 라고 쓰면 짐작으로 내린다). 예: 공문의 대상 · 분량 · 마감, 지난 결과물의 형식 · 화면 틀, 원고의 주제 · 챕터.
   - 자료에 적혀 있는 것은 **다시 묻지 않는다**. 자료끼리 어긋나거나 자료와 요청이 어긋나면 그것만 묻는다(어긋난 곳을 쪽 번호와 함께 보여 준다).
   - `00_추천.json` 의 `attachments` 에 자료마다 `path` · `read`(all/part) · `found`(알게 된 것 한 줄)를 적는다. 자료가 없으면 비운다.
   - **하나하나**(1.8.0): 폴더 · 압축 파일은 한 건으로 세지 않는다 — 안의 파일(하위 폴더까지, zip 안까지)을 하나씩 연다. 건너뛰는 것은 잡음(`.git` · `node_modules` · 미리보기 `Thumbs.db` · `.DS_Store` · 잠금 파일 `~$…`)뿐이다. 자료가 많다고 줄이지 않는다 — 뺄 파일은 사용자에게 묻고 답 원문과 함께 점검표 `scope_cut` 에 적는다.
   - **처음부터 끝까지 · 분석 노트**: 자료마다 쪽 · 절 · 시트 · 장면 순서대로 마지막 단위까지 보고 노트 한 편을 쓴다 — `<작업폴더>/materials/<YYMMDD>_받은자료분석/<NN>_<원본이름>.md`, 절은 「무엇인가」 · 「처음부터 끝까지 정리」 · 「이 일에 그대로 쓸 것」 · 「바꿀 곳 · 근거」 · 「확인 필요」. 전체 목록은 같은 폴더의 `00_받은자료_목록.md`. `python3 -I <skill>/scripts/check_ready.py init --lecture <작업폴더>` 뒤 `check_ready.py add --lecture <작업폴더> <파일 · 폴더 · 압축 · 주소>...` 가 자료마다 한 줄 · 크기 · sha256 · 셀 수 있는 분량 · 노트 틀 · 목록을 만든다(zip 이 아닌 압축은 풀어서 더한다). 노트는 리더가 직접 채운다.
0-1. **준비 완료 점검표 — 받은 자료를 다 읽고 정리 · 분석한 뒤에 시작**(1.7.0, 하는 때: 6 다음 · 계획(3.1의 5) 전): 첨부자료 · 레퍼런스(같은 종류의 지난 결과물) · 위 문서(소주제 · 단계 · 이름을 이미 정한 계획서 같은 문서) · 양식을 받은 일은, 계획 문서(3.1의 5)와 제작 **전에** `<작업폴더>/materials/00_준비점검표.json` 을 채우고 사용자에게 보여 확인받는다. 빈 양식은 `python3 -I <skill>/scripts/check_ready.py init --lecture <작업폴더>`, 형식은 그 스크립트 머리말.
   - **받은 자료 전부**(`materials` — 1.8.0 부터 version 2: 파일 하나에 한 줄, 받은 폴더 · 압축은 `folders`): 자료마다 경로 · 종류(`reference` · `upstream` · `form` · `source` · `other`) · `read_by: "leader"`(일을 이끄는 에이전트가 직접 끝까지 읽음 — 보조 에이전트의 요약 · 기준표로 대신하지 않는다. 보조는 더 찾거나 대조하는 데 쓴다) · `read: "all"` · 읽은 범위 · **그 자료 종류의 전문 도구**(문서 변환기 · 웹사이트 분석 도구 · 영상 분석 도구 · 역공학 도구 등, 프로젝트 규칙이 정한 것. 범용 방법으로 해 보다가 모자라면 넘어가는 순서로 하지 않는다).
   - **처음부터 끝까지 증명**(1.8.0): 자료마다 분량 단위(`unit` — 쪽 · 장 · 시트 · 줄 · 분 · 초 · 그림) · 전체(`total`) · 다 본 분량(`covered` = `total`) · 분석 노트(`note`) · 분석한 때의 `size` · `sha256`. 검사가 pptx 장 · xlsx 시트 · 글 줄 · 압축 안 된 pdf 쪽 · mp4 초를 파일에서 직접 세어 `total` 과 견주고(셀 수 없으면 견주지 않는다), 분석한 뒤 파일이 바뀌면 「다시 분석」으로 막는다. 이 PC 에 없는 파일 · 폴더는 확인하지 못했다고 알리고 막지 않는다. 2026-11-18 까지 확인받은 1.7.0 점검표(version 1)는 알림만 내고 통과한다.
   - **레퍼런스 대조표**: 그대로 쓸 것(`keep` — 이름 · 직위 · 소속 · 제목 · 칸 이름 · 소주제 · 본문 부호 · 표 꼴 · 쪽 배치, 줄마다 레퍼런스의 값과 출처)을 먼저 뽑고, 바꿀 곳(`change`)은 새 값 · 근거 · 출처와 함께 적는다. 레퍼런스로 답이 나오는 것(어느 날짜를 쓰는지 등)은 사용자에게 묻지 않고 대조해서 정한다.
   - **위 문서의 소주제**(`subtopics`): 위 문서에 정해진 소주제 · 단계 · 이름은 글자 그대로 옮기고 출처를 단다. 새로 지어 넣지 않는다. 정해진 것이 없으면 `subtopics_none` 에 까닭.
   - **사용자 확인**(`confirmed`): 점검표를 보여 주고 받은 확인을 누가 · 언제 · 원문으로 적는다.
   - **「빠르게 · 간단하게 · 마감 임박」은 이 단계를 건너뛰라는 뜻이 아니다.** 빠른 초안 → 고치기 순서로 가지 않는다(준비 없이 시작하면 수정 · 토큰 · 시간이 더 든다). 시간이 모자라면 준비를 줄이지 말고 결과물의 범위를 줄일지 사용자에게 묻고, 답을 `scope_cut` 에 적는다.
   - **막는 곳**: `python3 -I <skill>/scripts/check_ready.py --lecture <작업폴더>` 이 통과(종료 0)해야 한다(답 파일을 주지 않으면 `materials/인터뷰/*답변*.json` 을 모두 읽는다). `answers_to_plan.py` 가 같은 검사(받은 답 파일과 인터뷰 폴더의 다른 답 파일을 함께)를 먼저 돌려, 받은 자료(인터뷰 「레퍼런스 먼저」 · 「레퍼런스대로」 답 · 기본 양식 · 서랍에서 넣은 지난 프로젝트 · 레퍼런스 카드 · 새 메모 · 질문 메모 · 기타 의견 · 3부 글 답에 적은 파일 경로 · 주소 · 첨부자료 근거 추천 칸 · `00_추천.json` 의 `attachments`)가 있는데 점검표가 없거나, 점검표가 있는데 통과하지 못하면(받은 자료가 점검표에 빠짐 포함) **계획 문서를 쓰지 않고 멈춘다.** 사전 인터뷰가 아직 듣는 중(0-0)이어도 막는다. 통과하면 계획 문서에 「준비 완료 점검표」 절이 들어간다. 받은 자료가 없는 일은 점검표 없이도 그대로 된다. 「레퍼런스만 먼저 보내기」 답(3.1-0)으로는 계획을 만들지 않는다 — 그 단계에서 분석한 레퍼런스가 이 점검표가 된다.
1. **대화**: 요청 원문과 지금까지의 대화, 0에서 알게 된 것을 먼저 읽고, 빠진 것만 묻는다 — 무엇을(자료 종류·파일 형식), 누구에게, 왜(목적·쓰임), 어디서 보나, 길이·마감, 원자료, 꼭 넣을 것·뺄 것, 주제·얻어 갈 것. 듣기 모드(0-0)를 닫은 뒤에, 빈 핵심 칸만 한 메시지로 묶어 자유롭게 답하게 묻는다(선택지를 내밀어 추측을 고르게 하지 않는다. 사용자가 말하는 중에 끼어들어 묻지 않는다). 사용자가 "알아서"라고 하면 묻지 않고 2로.
1-1. **더 물을 것이 없나 — 되돌기**(1.6.0): 답을 받을 때마다 `00_추천.json` 을 고치고 `python3 -I <skill>/scripts/recommend.py gaps <00_추천.json>` 으로 아직 빈 **핵심 칸**과 짐작만 한 칸을 본다(핵심 칸 = 1의 목록, `recommend.py` 의 `CORE`). 남았으면 그것만 다시 묻고(회차마다 `rounds` 에 `asked` · `answered` 를 적는다) 또 본다. 멈추는 때:
   - 핵심 칸이 모두 찼다(사용자가 말함 `said` · 첨부자료 `attached`). 짐작(`inferred`)만 한 핵심 칸은 아직 찬 것이 아니다 — 확인하는 말로 한 번 더 묻고, 답을 받으면 `said` 로 바꾼다(아무리 확실해 보여도 짐작은 짐작이다).
   - 사용자가 "알아서" · "그만 묻고 만들어"라고 했다 — 남은 칸은 짐작으로 두고 페이지에서 확인받는다.
   - 같은 칸을 두 번 물었는데 아직 `said` · `attached` 가 아니다(답이 없거나 애매해 짐작으로 남음 — `gaps` 가 「그만 묻고 페이지에서 확인」으로 보여 준다. 물은 횟수는 `rounds` 의 `asked` 로 센다) — 같은 질문을 세 번 하지 않는다.
   - 핵심이 아닌 칸(`gaps --all` 로 보임)은 대화로 묻지 않는다 — 4의 지난 기록 · 기본값으로 미리 고르고 페이지에서 확인받는다.
2. **대화 요약**: `<작업폴더>/materials/인터뷰/00_대화요약.md` — 듣기 모드 기록(`### 듣기 모드 말씀 N` 블록)은 고쳐 쓰지 않고 그 아래에 덧붙인다 — 사용자 원문 인용과 거기서 정해진 것, 첨부자료에서 알게 된 것(파일:쪽), Claude가 짐작한 것을 나눠 적고, 묻기 회차(무엇을 물어 무엇이 정해졌나)를 남긴다.
3. **추천 쓰기**: `materials/인터뷰/00_추천.json`(형식은 `scripts/recommend.py` 머리말). 칸마다 값 · 한 줄 이유 · 근거(`said` 사용자가 말함 / `attached` 첨부자료에 적힘 + `from` / `inferred` Claude가 짐작). 상황 신호(`signals`)에는 대화에서 나온 특징을 `tag:<낱말>`로 적는다(예: 마감 임박, 공모전, 휴대폰으로 봄). 짐작할 근거가 없는 칸은 비운다(지어내지 않는다). 빈 목록 · 빈 글은 「아직 안 물음」으로 읽혀 `gaps` 가 다시 묻는다 — 사용자가 「없다」고 답했으면 글 칸에는 「없음」, 고르는 칸에는 「없음」 선택지(있을 때)를 적는다.
4. **지난 기록으로 채우기**: `python3 -I <skill>/scripts/recommend.py suggest --from <00_추천.json> --write` — 배운 규칙이 비어 있는 칸을 채우고, 수정 요청이 섞인 강한 규칙은 짐작(`inferred`)을 이긴다. 사용자가 직접 말한 것(`said`)과 첨부자료에 적힌 것(`attached`)은 바꾸지 않는다. **같은 상황인데 다르게 끝난 칸**(사용자 결정 2026-11-09): 작업 여건·상황이 달랐다는 단서가 **확실하면**(단서가 있을 때·없을 때 각각 2번 이상, 양쪽 모두 80% 이상 한 값, 우연일 확률 10% 이하) 「단서 규칙」으로 나눠 반영하고, **애매하면** 「그때그때 취향」으로 기록만 쌓다가 한쪽으로 기울 확률이 80%를 넘으면 그 값을 미리 고른다(아직 반반이면 고르지 않는다). 단서 후보는 대화의 `tag:`, 1부 답, 페이지가 제출 때 보내는 작업 여건 `ctx:`(기기 · 시간대 · 요일 · 여는 방식)다. 작업 여건 규칙은 페이지가 열릴 때 그 자리의 여건으로 판정한다. 기록이 쌓여 판단이 바뀌면(그때그때 → 단서 등) `recommend_rules.json`의 history에 남는다 — `recommend.py stats`로 본다.
5. **검사 → 페이지**: `recommend.py check <00_추천.json>` → `build_interview.py … --recommend <00_추천.json>`(레퍼런스로 채운 답이 있으면 `--prefill`도 — 순서: 레퍼런스 채움 → 대화 추천 → 지난 프로젝트 기본값, 모두 답하지 않은 칸만). 페이지는 카드마다 「대화 추천」과 한 줄 이유, 바꾸면 「추천 → 바꿈」, 화면 위 요약판(추천 N · 그대로 · 바꿈)을 보여 주고, 대시보드에 적중률이 나온다.
6. **답을 받으면 곧바로 기록**: `python3 -I <skill>/scripts/recommend.py record <답변.json>` — 추천과 최종 답의 차이(그대로·바꿈·지움)와 추천 없이 답한 칸을 상황 신호와 함께 쌓고 규칙을 다시 배운다(같은 제출은 두 번 기록하지 않는다). 보고에 이번 적중률을 한 줄로 적는다.
7. **제작 중·뒤 수정 요청**: 사용자가 「이건 ○○로 바꿔」라고 고친 것이 질문 은행의 칸에 해당하면 `recommend.py correct --project <작업폴더> --key <dim.|asp.|pq.키> --value '<JSON 값>' --said "<사용자 원문>"` — 보통 기록의 **5배 무게**로 배운다(한 번이면 바로 규칙이 된다). 같은 요청은 6절 판정표로 취향 항목에도 반영한다.

### 3.1 인터뷰 페이지 만들기·전달·회수
1. `python3 -I <skill>/scripts/build_interview.py --lecture <작업폴더> --mode interview --out <작업폴더>/materials/인터뷰/01_제작인터뷰.html` (게시용은 `--artifact`를 붙여 다른 파일로). 지난 프로젝트 기본값을 쓰려면 `--like <작업폴더>`. 화면 순서는 첫 화면 → **레퍼런스 먼저**(3.1-0) → 1부 큰 구분 → 2부 취향 → 3부 이번 자료 → 정리·제출. 페이지는 **반응형 사이트형 앱**이다: 메뉴 줄(대시보드 · 인터뷰 · 저장소 · 도움말) · 리본(이전/다음·기본 양식·제출) · 왼쪽 **사이드 트리** · 본문. 안에 품는 것: 차원·질문·취향 항목 전부(판정은 활성 항목만, 규칙은 `match.py`와 같다) + 저장소(`knowledge/projects/*.json` 프로젝트 기록, 프로젝트 안 `materials/인터뷰/*답변*.json` 지난 답변, 선택별 진화 기록, 교훈·실수·점검표, 디자인 레퍼런스 서비스, 템플릿, 변경이력).
   - **사이드 트리**: 1부 큰 구분 → 화면 → 차원 / 2부 취향 → P1~P5 → 하위 → 질문 / 3부 이번 자료 / 참고 서랍(지난 프로젝트 · 지난 답 내역 · 취향 항목 · 교훈 · 실수 · 디자인 레퍼런스 · 템플릿 · 새 메모)을 선으로 연결해 보여 준다. ▾/▸로 접고 펼치며 「모두 접기」「모두 펼치기」「선택 펼치기 ▾」(묶음 체크 + 조건: 전부 / 답 안 한 항목만 / 학습된 값이 있는 항목만 / 지금 화면만)와 낱말 검색이 있다. 640px 이상에서는 옆으로 밀어 열리고, 좁으면 겹쳐 열린다.
   - **질문을 펼치면** 학습된 현재 값 · 이번 답 · **예시 줄**(글은 같은 문장을 스타일별로 바꾼 샘플, 시각물·영상은 코드로 그린 작은 화면 그림; 진화 기록이 있는 선택지에는 「방법 vN」) · 고른 선택의 현재 방법 · 지난 답·취향 카드가 나온다. 예시를 누르면 그 값이 답이 된다(학습값과 같으면 「그대로」, 다르면 「이번엔 다르게」, 없으면 「처음 정함」; `aspects[*].from = "example"`). 「크게 보기」·「비교에 추가」는 본문에 큰 격자로 펼친다(게시 페이지는 브라우저 팝업이 막혀 본문에 펼친다). 차원도 트리에서 바로 고른다.
   - 참고 카드는 **끌어다 질문 카드에 놓거나**(손잡이 ⠿, 좁은 화면은 끌기 시작과 함께 트리가 닫힘) 카드의 **「넣기 ▸」**로 넣을 질문을 고른다. 같은 항목의 취향·지난 답을 넣으면 답도 그 값이 된다. 다른 종류의 참고는 그 질문의 「참고」 칸에 붙는다.
   - **기본 양식**: 프로젝트 카드의 「이 양식으로 시작」 또는 첫 화면의 「기본 양식」 칸에 놓기 → 그 프로젝트의 차원 값과 적용 취향이 한 번에 채워진다. 대시보드는 지금 고른 차원 값과 비슷한 지난 프로젝트를 일치 수로 정렬해 보여 준다.
   - 서랍에 없는 참고는 「새 메모」(글 + 주소)로 적는다. 다음 인터뷰부터 카드로 쌓인다(6절 7).
   - 지난 프로젝트의 결과물은 게시 URL 링크와 파일 경로로 보여 준다(썸네일 저장은 아직 없다).
2. 전달 — 게시 페이지를 쓸 수 있으면(claude.ai 등) 게시한다: `capabilities: {db: {}, downloads: true}`, 제목은 `<자료 이름> 제작 인터뷰`. 게시 URL을 계획 문서에 적고 같은 URL로 갱신한다(먼저 읽고, 그 URL로 다시 게시 — 새 페이지를 또 만들지 않는다). 게시할 수 없으면 파일을 브라우저로 열도록 안내한다. 파일로 열어도 모든 기능이 동작하고 답은 JSON 내려받기·복사로 돌아온다.
3. 회수 — 게시 페이지: 사용자가 제출하면 페이지 저장소(collection `answers`)에서 읽어 `materials/인터뷰/01_제작인터뷰_답변.json`에 저장한다. 파일: 사용자가 내려받은 JSON을 `materials/인터뷰/`에 두거나 복사해 붙여 넣는다. 이미 답한 항목은 다시 묻지 않는다.
4. **답변 JSON 읽는 법** — 추측으로 채우지 않는다(끌어다 넣은 것으로 오해·오류 없이 시작).
   - `base_project` = 사용자가 **그 프로젝트의 설정을 기본 셋팅으로 원한다**는 뜻. 그 기록(`knowledge/projects/<id>.json`)의 차원 값·적용 항목·결정·결과·산출물을 출발점으로 삼고, 답변에서 달라진 값만 차이로 다룬다. `aspects[*].from`은 그 답이 어디서 왔는지(프로젝트 id, `entry:<id>`, `example`)다.
   - `refs[<질문>]` = 그 답의 근거로 삼은 지난 내역·레퍼런스 목록(`kind`: project · past · past_all · entry · decision · lesson · mistake · design_ref · template · new_ref). 계획 문서의 「참고」 칸에 옮기고, 제작 때 그 예시(산출물 경로·URL)를 직접 본다.
   - `new_refs` = 서랍에 없던 새 레퍼런스 메모. 계획 문서 「새 레퍼런스 메모」에 두고, 마무리(6절 7)에서 서랍에 등록한다.
   - `references` = 「레퍼런스 먼저」에서 넣은 레퍼런스(`where` 주소·파일 경로 · `note` · `follow` 따를 것: all 전체 양식 · text 글 · design 디자인 · structure 구성 · motion 움직임). `ref_none: true` = 이번엔 레퍼런스 없이. `stage: "references"` = 「레퍼런스만 먼저 보내기」(3.1-0의 첫 단계 — 계획을 세우지 말고 질문지를 채워 다시 보낸다).
   - `aspects[*].choice`: `keep` 그대로 · `change` 이번엔 다르게 · `new` 처음 정함 · `ref` **레퍼런스대로**(값이 없으면 기준표에서 정한다. `reason`은 분석 근거) · `skip` **제외**(이번 자료에 해당 없음 · 정하지 않음). 질문 메모에 파일 경로·주소를 적고 「해당 자료 참고」라고 쓴 것도 레퍼런스 지정으로 읽는다(`answers_to_plan.py`가 모은다).
   - **선택별 진화 기록을 적용한다**: 답한 값마다 `knowledge/choices.json`의 `<aspect>|<option>` 기록이 있으면 그 **지금 버전의 방법·점검**으로 만든다(계획 문서 「선택별 진화 기록 적용」 절에 자동으로 들어간다). 지난번과 같은 선택이라도 그 사이 version이 올랐으면 새 방법을 쓴다. 기록이 없는 선택은 이번에 쓴 방법을 마무리 때 처음 기록한다.
5. `python3 -I <skill>/scripts/answers_to_plan.py --lecture <작업폴더> --answers <작업폴더>/materials/인터뷰/01_제작인터뷰_답변.json` → (받은 자료가 있으면 준비 완료 점검표(3.0의 0-1)가 먼저 통과해야 한다 — 아니면 멈춘다) `materials/00_제작계획.md`의 뼈대(준비 완료 점검표 · 기본 양식·**레퍼런스 먼저**(레퍼런스·메모로 지정한 참고 자료·「레퍼런스대로」 질문 → 먼저 할 일: 기준표)·사양·실행 모드·환경 점검·적용 취향(참고 칸)·처음 정한 항목·선택별 진화 기록 적용·참고로 넣은 것·새 레퍼런스 메모·프로젝트 사항·검토 일정·산출물 이름 후보)가 만들어진다. 이미 작업현황 문서가 있으면 그 문서에 같은 절을 넣는다.
6. 「이번엔 다르게」·「항상 바꾸기」로 표시된 항목은 계획 문서의 「취향 갱신 후보」에 적는다(반영은 6절에서). 「레퍼런스대로」는 그 프로젝트의 결정이다 — 같은 레퍼런스 양식이 프로젝트를 넘어 반복되면 6절에서 취향 후보로 본다.

### 3.1-0 레퍼런스 먼저 — 인터뷰 맨 앞(사용자 요청 2026-11-08)
사용자가 레퍼런스를 원한 이유: **큰 구분(1부)을 고르기 전에** 레퍼런스를 모아 둔 사이트를 둘러보며 이번엔 색다른 것이 없나 찾고, 찾으면 그것만 주면 질문지가 알아서 채워져 **그 양식대로 한번 만들어 보는 것**이다. 그래서 인터뷰 첫 화면 다음이 「레퍼런스 먼저」다(2부의 옛 P2.7 레퍼런스 질문은 질문 은행 v3에서 뺐다 — `upgrade_store.py`).
1. 화면: 레퍼런스 사이트 목록(`knowledge/03_디자인_레퍼런스_서비스.md` 표, 새 탭 링크) · 「찾은 레퍼런스」(주소·파일 경로 · 메모 · 따를 것; 서랍의 지난 프로젝트·템플릿·새 메모 카드를 끌어 놓아도 된다) · 「질문지를 어떻게 채울까요?」(레퍼런스만 먼저 보내기 / 이어서 직접 답하기 / 이번엔 레퍼런스 없이). 건너뛰어도 된다.
2. **「레퍼런스만 먼저 보내기」로 오면**(`stage: "references"`, 파일 이름 `01_제작인터뷰_답변_레퍼런스.json`): ① 레퍼런스를 끝까지 분석해 **기준표**를 먼저 만든다 → `materials/인터뷰/00_레퍼런스_기준표.md`(「따를 것」에 맞춰 글: 장당 글자 수·문장 꼴·제목 꼴·글머리·표 꼴 / 디자인: 색·글꼴·배치·여백 / 구성: 흐름·장 수 — 읽은 범위와 쪽 번호를 적는다. 참고 자료는 기준표로 바꿔야 지켜진다 — 실제로 겪은 일) ② 기준표로 질문지 답 초안을 쓴다 → `materials/인터뷰/00_레퍼런스_채움.json` = `{"id", "source", "doc", "references", "dimensions": {질문: 값}, "aspects": {취향 질문: {"value", "reason"}}}`(확인 못 한 질문은 넣지 않는다 — 추측으로 채우지 않는다) ③ `build_interview.py … --prefill materials/인터뷰/00_레퍼런스_채움.json`으로 같은 경로·같은 게시 URL에 다시 만든다 → 사용자가 「레퍼런스에서」 표시를 확인·수정해 제출한다. 아직 답하지 않은 칸만 채우고, 같은 판은 한 번만 채운다(사용자가 바꾼 답을 덮지 않는다). 이 단계의 답(`stage: "references"`)으로는 `answers_to_plan.py` 가 계획을 만들지 않는다 — 분석한 레퍼런스는 준비 완료 점검표(3.0의 0-1)에 적는다.
3. **직접 답하면서** 질문마다 「레퍼런스대로」(또는 「답 안 한 것 모두 레퍼런스대로」)를 고르면 값 없이 오고, 계획 문서 「레퍼런스 먼저」 절의 표에서 기준표로 정해 확인받는다.
4. 제작 지시문(서브에이전트 포함)에 기준표를 그대로 넣고, 빌드 뒤 대조 스크립트로 지켰는지 검증한다. 레퍼런스는 영감용이다 — 다른 사람의 디자인·글을 그대로 베끼지 않고, 쓴 자산의 출처를 적는다(3.4).

### 3.1-0b 기존 템플릿 활용 — 템플릿 저장소 · 사용할 템플릿 → 추천 양식 N개 (1.9.0, 사용자 요청 2026-11-21)

인터뷰의 1부와 2부 사이 최상위 목차. HTML 이 아니어도 늘 보인다.
1. **템플릿 저장소**: 모든 프로젝트가 함께 쓰는 즐겨찾기 목록 `knowledge/template_store.json`(kind: 사이트 · 프로그램 · 서비스 · 파일 · 내 양식). 「새로운 항목 추가」로 이름 · 주소 · 메모와 파일(확장자 상관없이 여러 개)을 넣고, 「이번에 쓰기」로 이번 자료에 쓸 것을 고른다. 처음 목록은 디자인 레퍼런스 서비스 표(knowledge/03)에서 옮겼다(사용자 결정).
2. **사용할 템플릿**: 이번에 쓸 것 — 저장소에서 고른 것 + 주소 · 파일로 바로 넣은 것, 가져올 것(전체 · 글 · 디자인 · 구성 · 움직임), 추천 양식 수(기본 10), 쪽 구성(`page_roles` — 발표자료는 사용자가 정한 12항목, 「등등」으로 더한 쪽은 「추론」). 올린 파일은 브라우저 저장소(IndexedDB)에 두었다가 제출 · 내려받기 JSON 에 base64 로 붙는다(`template_files`).
3. **받은 뒤(Claude)**:
   - `templates.py ingest --answers <답>` — 새 항목 · 파일을 저장소에. 파일은 100 MB 미만이면 `knowledge/template_files/`(레포), 이상이면 이 PC 의 큰 파일 자리(`scripts/local-tool-locations.json` 의 `template-big-files`, 없으면 사용자에게 묻고 기록)에 두고 경로만(사용자 결정 2026-11-21).
   - `templates.py prepare --lecture <작업폴더> --answers <답>` — `materials/<YYMMDD>_템플릿분석/` 에 원본 사본 · 템플릿마다 분석 노트 틀 · `00_템플릿분석_계획.md`.
   - 분석은 대상의 전문 도구부터(최상위 0절 8): 문서 = kordoc · 이음오피스(쪽 그림으로 렌더해 직접 봄) / 웹 = ai-website-cloner-template / 프로그램 · 앱 = REA / 무엇이든 = craft-anything(겉모습만 보는 Clean room 이 기본, 안을 읽는 Deep 은 사용자 확인 뒤). 받은 자료는 리더가 처음부터 끝까지 직접 읽는다.
   - 장점 대조표(쪽 구성마다 어느 템플릿이 무엇을 잘했나 · 근거 쪽) → 조합 N개 설계 브리프 → 사용자 확인(3.2-1).
4. **추천 양식 만들기**: 틀 `template_kit/kit.html` + 양식마다 사양 JSON — **양식마다 따로 된 단일 HTML 파일**. 모든 양식이 같은 바꾸기 창(설정 목록 `#controls` — `build_template.py --controls`: 쪽 비율 · 여백 · 바탕 · 워터마크, 색 8가지 · 밝기 · 그라데이션, 제목 · 본문 글꼴 · 크기 · 굵기 · 줄 간격 · 자간, 표지 6꼴 · 넣을 것 · 정렬 · 로고 자리, 목차 5꼴 · 번호 꼴, 대주제 5꼴, 머리 6꼴 · 정보 · 정렬, 머리 목차 6꼴, 제목 5꼴 · 핵심 문장, 표 6꼴 · 머리 색 · 칸 높이 · 정렬 · 강조 열, 기호 층 7꼴(직접 정함 포함) · 색 · 들여쓰기, 본문 구역 6배치 · 꼴 · 모서리 · 그림 제목 · 비고, 꼬리 4꼴 · 정보, 쪽 번호 7꼴 · 5자리 · 숨길 쪽, 끝 쪽 6꼴, 그림 에셋 4가지, 서비스 링크, 「이 쪽만」 쪽마다 따로, 설정 내보내기 · 불러오기)을 가져 — 바꾸다 보면 같아질 수 있다.
   - **함께 못 쓰는 설정(인터록)**: 틀의 `rules` — 한쪽을 고르면 걸리는 다른 쪽은 포기되고(바꾼 것을 알림), 사양도 규칙에 걸리면 만들지 않는다. 규칙은 「추론」(사용자 확인 전).
   - **묶음 = 서로 겹칠 수 없는 갈래**: 한 양식에 함께 담을 수 없는 장점을 서로 다른 양식에 나눠 담는다. `build_template.py --suggest <개수>` 로 규칙에 맞고 서로 먼 조합을 받아 장점 대조표로 다듬고, `--set <사양들> --out-dir <분석 폴더>/추천양식/` 이 묶음을 검사한 뒤 양식마다 파일 + `00_추천양식_모음.html`(비교표)을 만든다.
     - 검사: 양식끼리 큰 갈래 4개 이상 차이 · 어느 양식이 함께 못 쓰는 규칙의 조건 쪽을 골랐으면 그 때문에 포기되는 값을 고른 양식도 묶음 안에 있음(조건 쪽을 아무도 안 고른 규칙은 상관없음) · 쓰인 · 안 쓰인 갈래
     - 양식마다 `trade` 를 「설정=값」 짝으로 작성: `{"takes": ["header=ribbon — 레퍼런스 4의 리본 머리"], "gives_up": ["header_align=center"]}` — takes 는 그 양식이 실제로 고른 값, gives_up 은 고르지 않은 값이어야 통과(글만 쓴 trade 는 양식 설정과 대조할 수 없어 막음)
       - 한 양식이 포기한 값은 묶음의 다른 양식이 실제로 골라야 한다 — 버려진 갈래가 묶음 밖으로 사라지지 않게(`--partial` 이면 알림만)
   - 품질 합격은 수치 검사(넘침 · 잘림)만으로 하지 않는다 — 같은 종류의 레퍼런스 쪽과 나란히 놓고 면의 깊이 · 글자 단계 · 밀도 · 장식 수준을 견준 뒤 보인다. 레퍼런스 수준이 안 되는 장식은 넣지 않는다
   - 질문 창 답 하나로 제작에 들어가지 않는다 — 선택지는 잘못 눌릴 수 있으므로, 만들기 시작은 「만들어」라는 말 또는 브리프 확인으로(같은 날 「내가 만드라고 지시 안했는데 왜 뭔가 작업하는거야?」)
   - 사양의 `about` 에 어느 템플릿의 무엇을 가져왔는지 적는다. 검수는 `check_kit.js`(jsdom — 오류 · 인터록) + ego-browser(쪽마다 넘침 · 겹침).
5. **고른 뒤**: 사용자가 바꿔 본 설정(「설정 내보내기」 JSON)으로 확정 → `templates.py register <양식.html> --name …` 로 저장소의 「내 양식」에 → 다음 프로젝트의 저장소에 보인다.

### 3.1-1 인터뷰 구조 — 고른 것에 따라 다음 목록이 달라진다
- **1부 목차**: 자료 종류(파일 형식 · PDF 변환본 · 콘텐츠 형태 · 활용 목적) → 화면·지면 규격(방향 → 크기·비율) → HTML 화면 구성(파일 형식에 HTML이 있을 때만: 넘겨 보는 방식 → 화면 틀 → 목차(메뉴) 모양 → 넣을 기능 → 편집 화면(편집 양식) → 편집 화면에 넣을 기능) → 누가 봅니까 → … 순서와 이름은 데이터 폴더의 `dimensions.json`이 정한다.
- **편집 화면(1.14.0)**: 「편집 화면(편집 양식)」에서 「편집 화면 넣기」를 고르면 계획 문서에 발표자료 양식 키트(`.claude/skills/ArtworkOffice-deck-kit/` — 따로 설치하는 플러그인 ArtworkOffice-deck-kit)로 만드는 순서가 붙는다. 넣을 기능(정보 항목 · 고른 항목 꾸미기 · 나타나는 효과 · 용어 풀이 · 발표용 최종 변환)은 조립의 `--mods` 가 된다. 받은 PPT 를 양식으로 옮기는 순서도 그 키트의 SKILL.md ①.
- **보이는 조건(`when`)** 은 모든 항목에 단다: 목차·질문·선택지(1부), 묶음·취향 질문·선택지(2부), 3부 질문·선택지. `{"질문": ["값", …], …}`은 모든 질문이 맞아야, `[{…}, {…}]`은 하나만 맞아도 보인다. 위 질문에 답하기 전에는 숨는다. 목차가 숨으면 그 안의 질문도 숨는다. 고를 선택지가 하나도 안 남은 질문은 질문째 숨는다. 옛 표기 `ask_when`·`applies_when`은 "답이 없으면 보여 줌"으로 읽는다. 하위 질문 카드는 들여 쓰고 「↳ ○○을(를) 골라서 나온 질문」이라고 보여 준다.
- **여러 개 고르기의 인터록**(1.9.0, 사용자 2026-11-21 — 함께 고르면 결과가 충돌하는 선택지): 여러 개(`multi`) 질문은 「진짜 여러 개를 함께 만들 수 있는가」로 선택지마다 따져 규칙을 단다. 선택지 `solo: true`(그것만 혼자 — 「없음」 · 「알아서」 · 「모두」) · 선택지 `excludes: [id…]`(서로 막음) · 질문 `one_of: [[id…]…]`(묶음에서 하나만) · 차원 `one_unless_many: "<차원 id>"`(그 차원에서 이 질문이 적용되는 값 — 이 질문 `when` 에 든 값 — 을 하나만 골랐으면 하나만. 예: 방향 · 크기는 화면 · 지면 형식이 하나면 하나). 앱은 넣을 때 충돌하는 것을 빼고 알리며, 카드에 규칙 한 줄과 남은 충돌(지난 답 · 추천)을 보이고, 제출 요약에 충돌이 남은 질문을 모은다. `check_store.py` 가 규칙의 꼴과 취향 값을 검사한다. 새 여러 개 질문을 만들 때 이 규칙을 함께 정한다 — 함께 필요한 짝이 한 개 고르기에 묶여 있으면 여러 개로 바꾸거나(취향 값 이관 — `upgrade_store.py`) 짝 선택지를 둔다.
- **기타 의견**: 질문 카드마다 선택지 바로 아래에 「기타 의견」 칸이 있고, 참고를 끌어다 넣는 칸은 그 아래(카드 맨 끝)에 있다. 사이드 트리의 같은 질문에도 같은 칸이 있어 어느 쪽에 적어도 같은 값이다. 제출 JSON의 `opinions`(`dim:<질문 id>`·`pq:<3부 질문 id>`)와 `aspects[id].note`(취향 질문)로 오고, 계획 문서의 사양 표 「참고·기타 의견」 칸과 3부 줄에 들어간다. 의견은 프로젝트 결정의 근거로 읽고, 반복되면 6절에서 질문·선택지 추가 후보로 본다.
- 숨은 질문·선택지의 답은 제출 JSON과 계획 문서에서 빠진다(페이지에는 남아 있어서 다시 고르면 살아난다). 규칙은 `scripts/structure.py`와 페이지 JS가 같다.
- 질문 은행 v4(엔진 1.4.0): 2부 P2.6 움직임 질문은 **파일 형식과 상관없이** 묻는다 — v3(1.3.0)이 파일 형식에 HTML·MP4·기타가 있을 때만 묻게 한 조건을 사용자 결정(2026-11-09 「숨기지 않음으로 되돌리기」)으로 뺐다. 콘텐츠 형태 조건은 v3 전처럼 「답하지 않았으면 보여 줌」. 옛 데이터 폴더는 `upgrade_store.py`가 올린다(사용자가 따로 단 조건은 그대로).
- 건너뛰기 단추 이름은 「제외」다(사용자 요청 2026-11-08). 제출 JSON의 값은 그대로 `skip`.
- 선택지에 `group`(묶음 제목)을 달면 그 제목 아래로 묶어 보인다.
- **선택지 예시(움직이는 HTML)**: 보고 골라야 하는 선택지(HTML 화면 구성·화면 규격·바탕색·배치·움직임·화면 속 글 등)는 선택지마다 **직접 눌러 보는 작은 화면**과 「누른 순간 / 나중에」, 판 번호(방법 vN)·판 기록·「지난 판 보기」가 붙은 카드로 나온다. 그림이 필요 없는 선택(파일 형식 등)은 글 단추 그대로. 예시는 `<skill>/starter/knowledge/demos/`(엔진 기본)와 `<store>/knowledge/demos/`(내 예시, 같은 키면 이쪽이 이긴다)에 있고, 키는 `dim.<질문>|<선택지>`·`asp.<취향 질문>|<선택지>`, 조각 규칙·검사는 `node <skill>/scripts/check_demos.js <demos 폴더>`.
- 사이드 트리는 지금 보는 목차를 빛나게(「지금」) 표시하고, 「다음/이전」으로 옮기면 그 자리를 펼쳐 따라간다.
- **1부에 다시 만들지 않는 것**: 바탕색(테마)·글꼴·장면 안 배치·움직임·글 톤은 2부 취향(P1·P2)에 있다. 화면 틀(메뉴·사이드바)은 1부 「HTML 화면 구성」, 장면 안 배치는 2부 P2.4로 나눈다.
- **사용자가 구조를 직접 고칠 때**(목차부터 선택지까지): `python3 -I <skill>/scripts/build_interview.py --lecture <작업폴더> --mode edit --out <작업폴더>/materials/인터뷰/05_구조편집.html` → 사용자가 이름·순서·추가·빼기·옮기기·보이는 조건을 고치고 JSON을 내보낸다 → `python3 -I <skill>/scripts/structure_edits.py add <내보낸 JSON>`으로 **반영 대기**에 쌓는다(편집 한 건마다 무엇을·언제·왜가 남는다. `structure_edits.py list`로 본다). 그 뒤 만드는 인터뷰 페이지와 계획 문서는 대기 중 편집을 적용해 보여 준다. 데이터 파일은 **6절 마무리 때** 반영한다.

### 3.2 배정표와 산출물 이름
- 독립 단위(자료별 분석, 장면별 코딩, 장면별 시각물, 검증)로 나누고 단위마다 **에이전트·모델·effort·예상 비용·실행 환경**을 적는다. 단위는 작업 분할 장부의 작업 묶음(3.2-2)과 같은 것이다 — 묶음마다 지시문과 정리본이 따로 있고, 받은 요청이 묶음에 빠짐없이 배치됐는지 장부가 대조한다. 기본 배정표가 있으면 PROJECT.md가 가리킨다. 정확성을 책임지는 단계만 높은 effort를 쓰고, 정해진 형식을 반복하는 단계는 낮게 쓴다.
- **파일 형식**(1부 첫 질문, 여러 개): 여러 개를 고르면 **같은 내용을 확장자만 달리 동시에** 만든다는 뜻이다. 내용·구성·문구는 하나로 정하고 형식마다 같은 내용으로 만들며, 한 형식에서 고친 것은 나머지에도 똑같이 반영한다. 산출물 목록에 형식마다 한 줄씩 두고, 그 형식의 크기·비율을 함께 적는다(`answers_to_plan.py`가 채운다).
- **PDF**: HTML 자료는 언제나 PDF로 바꿀 수 있어야 한다(장면마다 한 쪽, 다 그려진 모습 + 자막). 방법은 PROJECT.md 「PDF 변환」(없으면: 장면마다 마지막 모습을 그린 인쇄용 HTML을 만들어 브라우저 「PDF로 저장」이나 문서 변환 도구로 바꾼다 — 스크립트를 실행하지 않는 변환기에 발표자료를 그대로 넣으면 첫 화면만 찍힐 수 있다). 「PDF 변환본: 이번에 함께」를 골랐으면 PDF도 산출물로 만든다. HTML이 아닌 형식의 PDF는 사용자가 그 프로그램에서 직접 저장한다.
- 최종본 파일 이름을 **지금 정한다**: 이름만 보고 무슨 결과물인지 알 수 있게(`index.html`·`final` 같은 이름 금지). 프로젝트의 이름 규칙과 검사 명령은 PROJECT.md. 공유본은 파일 하나만 보내도 열려야 하므로 형식(단일 HTML / MP4 / PDF 등)을 함께 정한다.
- 사용자에게 계획을 보이고 확인받는다(완성된 사양 전체를 보여 준다 — 추측 선택지를 내밀지 않는다).

완료 기준: 차원 값, 실행 모드, 적용 취향(처음 시도 표시), 배정표, 산출물 이름·형식, 검토 일정이 계획 문서에 있고 사용자가 확인했다.

### 3.2-1 본보기와 브리프 — 만들기 전에 (엔진 1.5.0)
같은 종류의 자료를 전에 만들어 사용자가 만족한 적이 있으면, 그 **합격작(본보기)** 의 방식을 다시 쓴다. 화면만 닮게 하고 이야기 · 제작 방식을 새로 짜면 같은 지적을 되풀이해 받는다(「마음에 들게 만든 방법을 왜 다시 못 쓰느냐」는 지적이 나온 뒤에 넣은 절).
1. **본보기 찾기**: `knowledge/projects/*.json`의 `outcome` · `deliverables`, `knowledge/choices.json`, `knowledge/04_템플릿_목록.md`에서 같은 종류(영상 · 교재 · 발표자료 …)의 합격작을 찾아 계획 문서에 적는다. 없으면 「본보기 없음 — 이번 결과물이 첫 본보기」라고 적는다.
2. **브리프 한 쪽**을 계획 문서에 쓴다: 요청 원문(고쳐 쓰지 않음) · 본보기 · **세 축 대조** · 길이 · 뺄 것.
   - **화면 축**: 무대 · 구도 · 배치 · 실제 자료와 만든 그림의 비율.
   - **이야기 축**: 물음으로 시작 → 원인에서 결과로 한 단계씩 → 재료 · 조건의 성질 → 나란히 비교 → 이름 붙이기 · 정리(설명 자료 기준 — 본보기의 구조가 다르면 본보기를 따른다). 본보기의 대본 · 원고 구조를 그대로 표로 옮겨 견준다.
   - **제작 방식 축**: 도구 · 순서 · 검사(무엇을 직접 보고 무엇을 재는지).
   - 본보기와 다르게 할 곳은 이유를 적는다.
   - 받은 자료가 있는 일은 **준비 완료 점검표**(3.0의 0-1)와 받은 자료 목록(`00_받은자료_목록.md` — 자료마다 분석 노트, 1.8.0)을 브리프에 붙인다. 브리프를 보이기 전에 `check_ready.py --lecture <작업폴더>` 가 통과해야 한다(통과하지 못하면 브리프 · 제작으로 넘어가지 않는다).
3. 사용자가 브리프를 확인한 뒤 만든다. 「짧게」 · 「간단히」는 장면 수 · 반복을 줄이라는 뜻으로 읽고, 원인 사슬의 고리를 빼지 않는다. 빼야 하면 브리프에서 무엇을 빼는지 보이고 확인받는다.
4. 결과 보고에 본보기와의 세 축 대조표를 붙인다. 합격하면 마무리(6절) 때 이 결과물을 그 종류의 새 본보기로 기록한다(`choices.json`의 그 선택 기록 · 템플릿 목록 · 프로젝트 기록 `outcome`).

### 3.2-2 작업 분할 · 묶음별 지시문 · 작업별 정리 · 빠짐 검사 (엔진 1.10.0)

Standard-only execution applies across AI providers. Choose the authorized model and reasoning effort according to task difficulty. Use the provider's ordinary service speed for every main session, model switch, resume, agent and descendant. A model family such as Flash can run at ordinary service speed. Do not enable accelerated service by flag, profile, model suffix, API parameter, interactive toggle or fallback. For local Orca worker starts use `python scripts/start_standard_worker.py --run ... --worktree ... --agent ... --model ... --effort ... --spec-file ...` from this skill, with the complete generated brief. The launcher checks native safeguards before invoking Orca. The launcher starts Claude and Codex sessions (엔진 1.11.0). For Claude Code, require `CLAUDE_CODE_DISABLE_FAST_MODE=1` in the effective environment; that setting is configuration evidence only. A fresh Claude assignment stays pending after Orca accepts its input until its native responses record the approved model and effort with `usage.speed` and `usage.service_tier` both `standard`. While it is pending the worker may read its brief with the native Read tool and report through Orca, but it may not write or finish. A Codex assignment needs `service_tier=default` on every turn. Fast mode is refused for both programs. Neither program was measured in a real Fast run; other values and missing fields are refused by reproduction tests. For a provider, host or running session whose effective speed cannot be verified and locked, keep that route pending. Never use an unrestricted launcher to retry a blocked route.

Use Standard speed (Codex service tier `default`) for the coordinator and every new, resumed or delegated Codex session, including nested workers. Select model and reasoning effort independently. Never request Fast, priority or Ultrafast. Before agent dispatch, ensure the target Codex profile uses Standard with both fast feature flags disabled. For an existing terminal showing a premium tier, switch it to Standard and verify the status before assigning work. Treat a blocked or unverified worker as pending. The project and installed Codex plugin register the Standard-only guard at UserPromptSubmit; hook trust must be checked for each installation.

Apply these steps in the current session. Four-team mode starts off. When the user enables 4team1set, the main session coordinates the situation analyst, prompt writer and executor in the same Orca workspace, including work that follows an autonomous interview. Send situation evidence to Meta, then deliver the approved task-specific instruction to Execution. Record the dispatch, receipt and result at every handoff. Independent assignments can run concurrently within the existing workpack rules. When the mode is off, the main session uses the ordinary workpack workflow and starts separate workers only as needed.

### 4team1set: off until the user switches it on (엔진 1.12.0)

The mode keeps the value the user set. No timer, session end, compaction or restart changes it. Only what the user says changes it, in either of two ways (1.12.0 — 2026-11-30 user decision: 「언제 어디서든 제약없이 사용하되 사용하는 방법만 확실하면 돼 … 딱 맞아 떨어지는 단어나 문구만이 아닌 맥락을 통해 켜고 끌 수 있게」):
- One-line switch. A prompt that is exactly one switch line (`4팀 켜줘`, `4팀 꺼줘`, `4팀 상태`, `/4team1set 켜`, `$4team1set 꺼` and the rest of `scripts/four_team_switch.json`) is applied by the prompt hook at once.
- Context. A message that names the team anywhere (`4팀`, `4team1set`, `4팀1체제`, `사팀`, `four team`) gets a one-time token in the hook's context. Read the whole message: when the user clearly asks to turn the mode on or off, run `python -X utf8 <skill>/scripts/four_team_switch.py on --token <token>` (or `off`) and report the result in one line. When the user only asks about the mode, describes it or the meaning is unclear, do not switch (`four_team_switch.py status` shows the state). The token is valid for that one message and 30 minutes. The state records the user's words (`said`) next to the canonical line.

An agent never types, pastes or sends a switch line into another session; the hook refuses any shell or Orca command that would deliver text containing `4team1set` or `4팀1체제` to an agent's input, and allows the phrase in ordinary commands such as a search or a commit message.

Any session the user types in can switch, with or without Orca: everything except a registered role tab, a session started by the launcher (`ORCA_AGENT_LAUNCH_TOKEN`) and a tab Orca lists as a dispatched worker. Their input is written by agents, so the same words there change nothing and they never receive a token. Native prompt fields do not separate a typed prompt from an Orca assignment (Claude reported `promptSource=typed` and `turnOrigin=human` for an assignment), so the hook decides from the role registry, the launch token and Orca's worker list; when Orca cannot answer, a session without a launch token counts as the user's.

Each session that switches on runs its own set (2026-11-30: 「내가 4팀체제를 다른 프로젝트와 동시에 여러개를 부를 수도 있는데?」): the state lists those sessions (`owners`: session id and terminal), and each set has its own main tab, run, work folder and role registry. The mode holds those sessions, their role tabs, their pending tabs and every launched worker in the folder; every other session works as if the mode were off (the 2026-11-30 case: a period-change document in another tab was refused as "execution's write"), and a status line there says the mode belongs to other tabs. A one-line off turns off the speaking tab's own set and leaves the others running; a tab with no set changes nothing and is told so; `four_team_switch.py off --all` (when the user says 모두 · 전부) ends every set. A state written before 1.12.0 has no owners: it belongs to the main tabs named in the folder's role registries (no new switch line needed — 2026-11-30 「더 말 없이 풀리게 고쳐」), or to the whole folder when there is no registry.

The state is kept per PC, outside every project and synced folder: `~/.artworkoffice/four-team/<key>.json`, where `<key>` is the SHA-256 of the project root path; the role registry of each set is `<key>.roles.<16 hex of its main tab>.json` beside it (a set registered before 1.12.0 keeps `<key>.roles.json`). A role tab or a main tab finds its set by its terminal; a launched worker by the run it was started for. Neither is stored in the repository, the data store, the plugin copy or an export. The override `ARTWORKOFFICE_FOUR_TEAM_STATE_TEST_DIR` is for tests only, is accepted only for a folder inside the system temporary folder, and every hook message then says so. Project settings must not set it.

While the mode is on the hook enforces these rules:
- Writes by role. Main writes the ledger, package summaries, boards, the interview record, handoff text, the paths of the project policy (`main_paths`) and the outputs of a package the ledger assigns to main; those outputs must lie inside the work folder. Situation writes `materials/상황정리/`. Meta writes `materials/작업지시문/`. Execution writes the outputs of its own package. A sub-worker opened through the launcher writes exactly what the session at the top of its chain (main or a role) may write, and an independent check writes only its report (see «Sub-workers and independent checks»). A managed worker without an opening record of the launcher may not write inside the project.
- Locked for every session whatever the ledger says: this engine folder, the plugin copy, `.claude/settings.json`, `.claude/settings.local.json`, `.claude/hooks/`, `.codex/`, the project policy file, and the state and registry files.
- Order. No instruction without a situation and no execution without an approved instruction (`handoff --ready`, `verify-handoff`).
- Failure. While on, or when a state file exists but cannot be read, any failure of the hook itself (exception, timeout, missing Python, unreadable answer) refuses the tool call with a message that names the way out. Without a state file nothing is refused. Prompt and session-start events keep their notices: `4team1set 켜짐` on every prompt while on, and the role's persona line in a role tab.
- Native sub-agents (the Agent tool) stay refused in every mode. Sub-workers are separate Orca sessions opened through the launcher, and every role is a separate session.

The hook reads tool input. It recognises native edit and patch tools, shell writers whose target appears in the command (also behind `env`, `cmd /c`, `bash -c` and `pwsh -Command`), unknown tools that carry a path field, and inline interpreter code; inline code with a write call but no literal target is refused while on. It cannot see what a started script, build tool or editor writes, or a path a shell builds at run time. Only the end-of-work checks catch those: `workpacks.py check --final` and the team evidence check. Every process runs as the same OS user, so the state, registry and evidence files do not resist that user. Live checks of the registered hook in real Claude Code and Codex sessions, and the Codex trust screen, are pending until the user approves the registration.

The project policy is `<project root>/.claude/ArtworkOffice-taste-loop-data/four_team.json` with a `main_paths` list. The hook reads only that file, also when the data store is personal or set by `TASTE_LOOP_STORE`. `starter/four_team.example.json` shows the form and is never read. Paths are relative to the project root; a leading `**/` means the current work folder; a trailing `/` means the whole folder. Locked paths stay locked when they are listed.

When the tools themselves are broken the user can leave by hand. In an ordinary terminal outside any agent session, print the two file names with `python -X utf8 -B -c "import sys; sys.path.insert(0, '<skill>/scripts'); import four_team_state as s; p = s.state_path(s.project_root('.')); print(p); print(p.with_suffix('.roles.json'))"` run from the project root; a refusal for an unreadable state also names the state file. Close the agent sessions of this project, then delete both files. Without a state file the mode is off and nothing is refused. Deleting the registry does not close open role tabs; close them in Orca. Deleting the whole folder `~/.artworkoffice/four-team/` turns the mode off for every project on this PC.

사용자 안내(한국어): 4팀(4team1set)은 처음에 꺼져 있습니다. 메인으로 쓸 탭에서 「4팀 켜줘」라고 말하면 켜지고, 「4팀 꺼줘」로 끄며, 「4팀 상태」로 지금 상태를 봅니다. 정해진 말이 아니어도 됩니다 — 「오늘은 4팀으로 돌려 보자」, 「4팀 이제 그만 쓰고 혼자 해 줘」처럼 문장 속에서 말해도 AI 가 앞뒤 뜻을 읽고 켜거나 끕니다(뜻이 애매하면 묻습니다). Orca 안이든 밖이든 어느 탭에서나 됩니다. 4팀은 켠 그 탭에만 걸립니다 — 같은 폴더의 다른 탭은 4팀 규칙 없이 평소대로 일합니다. 여러 프로젝트를 동시에 4팀으로 돌릴 수 있습니다: 탭마다 「4팀 켜줘」라고 하면 탭마다 따로 4팀이 돌고, 서로 끊지 않습니다. 「4팀 꺼줘」는 그 탭의 4팀만 끄고, 「4팀 모두 꺼줘」는 모두 끕니다. 켜 둔 상태는 시간이 지나도, 세션을 새로 열어도, PC를 다시 켜도 그대로입니다. 역할 탭이나 일꾼에게 전달된 글로는 바뀌지 않습니다.

When Orca delegation is authorized, use the complete output of `dispatch-brief --lecture <folder> <id>` as the task specification. After the worker accepts input, run `verify-handoff --lecture <folder> <id> --dispatch <Orca dispatch ID>`. This checks the specific worker and delivered task body against the approved brief. Use `audit-handoffs --lecture <folder>` to inspect delegation coverage. A manual recipient entry alone is insufficient for actual delivery. If a worker is already settled, its accepted successful dispatch can still be checked. Keep a superseded approval pending until its updated brief has been reviewed.

### Prepare a situation description when 4team1set is on

Use `templates/situation-description.md`. Save the completed document in the work folder as `materials/상황정리/<package-id>_상황묘사.md`. In the header give the exact package ID, the linked request IDs separated by commas, and one `참조 파일` line per existing source file. Write references relative to the project root with `/`. A source may be outside the work folder if it is inside the project. Absolute paths, `.` and `..` path components, and links outside the project are invalid. The situation file itself must resolve inside the work folder’s `materials/상황정리` directory.

Fill the five required sections with the sequence of decisions, prior and connected evidence, preceding and parallel work, downstream dependencies and shared-file conflicts, the outcome, and how to verify it. `정해지지 않은 것` is optional. Read the applicable request verbatim and verify that the description explains why the sources and dependencies affect this package. The tool checks headings, nonblank content, IDs and file existence. Meta checks the meaning and accuracy before writing the execution brief.

`workpacks.py handoff --ready` checks the situation before writing the instruction or its approval while 4team1set is on. The dispatch check reads it again. Earlier `03-b_상황묘사.md`-style files can use a package ID in the title, a direct request in the introduction, and a verifiable file cited in `이어지는 지난 자료`. Use the template for new files.

### Start, inspect, recover and close the three retained role tabs

After the user enables 4team1set, start each role's first scoped assignment from the local Orca main terminal and repository root. Use the same run and work folder for all three roles. Meta proposes the options per role for the package's `launch_plans` in its finish report and main records them (`situation`, `meta`, `execution`, and `worker` for a separate worker): the work level and, for both `claude` and `codex`, the model and reasoning effort, plus `native_model` where the native record uses another name. Main binds them with `workpacks.py set --lecture <folder> <package> launch_plans=@<json>` and approves again with `handoff --ready` after any change; while the mode is on the hook lets a role session run only the worker launcher, so a role never runs `workpacks.py set` or `handoff --ready` itself. At every new opening the launcher reads the remaining usage of both programs and opens the one with more left, with that program's approved model and effort and Standard speed; `--agent`, `--model` and `--effort`, when given, must agree with that choice and the approval. Use repository-relative output paths and give each role its own scope. The launcher verifies Standard and retains the tab after the assignment settles. Its private per-project registry records the Orca workspace, terminal and process and the exact dispatch.

```text
python -X utf8 <skill>/scripts/four_team_roles.py start --role <situation|meta|execution> --lecture <work-folder> --run <run-id> --package <package-id> --output <file-or-directory/> --spec-file <brief> [--agent <claude|codex>] [--model <model>] [--effort <level>]
python -X utf8 <skill>/scripts/four_team_roles.py status
python -X utf8 <skill>/scripts/four_team_roles.py next --role <situation|meta|execution> --lecture <work-folder> --run <run-id> --package <package-id> --output <file-or-directory/> --spec-file <brief>
python -X utf8 <skill>/scripts/four_team_roles.py recover --role <role> --after-dispatch <old-dispatch> --lecture <work-folder> --run <run-id> --package <package-id> --output <file-or-directory/> --spec-file <brief> [--agent <claude|codex>] [--model <model>] [--effort <level>]
python -X utf8 <skill>/scripts/four_team_roles.py reconcile --role <role> --dispatch <pending-dispatch>
python -X utf8 <skill>/scripts/four_team_roles.py resolve-pending --role <role> [--dispatch <pending-dispatch>]
python -X utf8 <skill>/scripts/four_team_roles.py adopt --lecture <work-folder>
python -X utf8 <skill>/scripts/four_team_roles.py close
```

How the remaining usage is compared (package W03-k; the coordinator's reading, waiting for the user's confirmation, is marked): the launcher reads the usage rows Orca holds for both programs, takes the remaining share against the limit, and compares the lowest remaining share of the windows that apply to the approved model. A window for another model family (such as a window for one model only) does not count for a model outside it; an unknown window counts for every model. Reading: a reading older than 360 seconds or more than 60 seconds in the future is not comparable, an unreadable side is read again at most twice within about 12 seconds, and when only one side is valid that side is used (coordinator's reading). Nothing is opened when neither side has room, and the launcher never falls back to the other program after a Standard lock or start of the chosen one fails. On a tie a fixed order decides (coordinator's reading). Main may exclude one program for one opening with `--exclude-agent <program> --exclude-code <code>`, where the code comes from the closed exclusion-code table; a free-text reason is refused and `--exclude-reason` exists only to report that refusal (decision E9). The exclusion appears in `status` and in the final ledger check. The decision is written before the opening and archived as `usage-decision.json` beside the start and settings records; a decision cannot be reused for another assignment. Reconciling an issued assignment keeps the stored choice and does not read usage again.

Situation and Meta briefs use the managed archive header, the matching role header and a `Role scope:` line. The launcher adds their role rules and locators for the shared project rules, ledger, interview record and boards. Execution uses the exact `dispatch-brief` output. Include any shared-context and role instructions inside its workpack instruction before approval. Run `verify-handoff` against the Execution dispatch before writing. Read the same project files in all four sessions.

Inspect `status` after each start. A retained role tab that finished stays registered and open. Give it its next assignment with `next` from main: the role keeps its live session and what it learned. `next` checks that the role is registered, its tab is live, kept open and finished, the archive of the current assignment verifies, the work folder and run match the registry, the approved launch plan of the next package (program, model, effort) is what the tab runs, and the brief is a managed brief with the role header. It sends the brief as an Orca follow-up to the role's current dispatch, accepts only a receipt with `delivery` `follow_up`, `followUpOf` the current dispatch and the same terminal, writes the opening record of the new dispatch and registers it; the earlier dispatches stay in `previous` (shown by `status`). The tab finishes the continued assignment through `archive_worker.py finish`, which archives that assignment's own part of the session in its own folder. `start` for a registered role is refused with `This role is already registered.` and the plain message `완료한 역할 탭은 열어 둡니다. 같은 탭에 다음 배정을 맡기려면 메인에서 four_team_roles.py next를 실행해 주세요. 닫힌 탭이나 다른 실행 계획에는 recover를 씁니다.` Use `recover` for a closed tab or when the next package needs another program, model or effort: close that role's tab in Orca after its archive verifies, then `recover` it in a new tab with the new brief. Sub-workers opened under any assignment of the role, earlier or continued, keep working, and the workspace preflight counts a continued Claude assignment as Standard when its first assignment has verified Standard evidence on the same process. The team check (`verify-teams`) accepts a continued assignment as a role step: it follows `followUpOf` from that dispatch to the first assignment of the same tab on the same terminal and process, validates the first assignment's Standard start and archive with the first assignment's binding, requires the continued archive receipt to chain to that origin, and compares the package named in the continued assignment's archived opening record with its approved plan (program, model, effort) as for a first assignment. A continued assignment needs no usage decision of its own; give the dispatch of the continued assignment to `verify-teams`. Codex continued assignments are not measured yet. Separate work goes to a separately started worker (`start_standard_worker.py`); a role may open such workers itself (see «Sub-workers and independent checks»). Recover only when Orca confirms the old terminal closed and the previous dispatch archive verifies. A lookup failure appears as unknown. If a Standard launch returns a pending dispatch, inspect it and run `reconcile --role <role> --dispatch <pending-id>` only after Orca confirms its input was accepted. The command rechecks the managed brief and Standard on that exact process.

사용자에게 안내할 한 줄: 「끝난 역할 탭은 닫지 않고 next 로 다음 일을 맡기면, 같은 대화가 이어져 앞의 일을 기억합니다.」

After the user turns the mode off, run `close` from the same main workspace and run. It verifies each settled dispatch archive, releases that exact registered role terminal and confirms closure. Active and unverifiable entries remain registered for another check. Temporary dedicated workers use their existing archive and automatic release path. `close` while the mode is on is refused. If the main tab was closed, open a new main tab in the same worktree and run `adopt --lecture <work-folder>`; it moves the registry only after Orca reports the old coordinator terminal gone and records the transfer. A role tab that Orca reports exited before it archived can be recovered or closed; the loss is recorded in the registry history and the team check of that package keeps refusing until the recovered role archives. `resolve-pending` without `--dispatch` looks for the launch in Orca by its brief digest.

### Sub-workers and independent checks (R152)

Who may open. Main, every registered role (Situation, Meta, Execution) and every sub-worker may open sub-workers with `start_standard_worker.py` whenever the work needs them; no separately approved sub-package is needed and there is no depth limit. The role tabs themselves are still opened only by main through the role tool. A sub-worker opened by a role or by another sub-worker uses the opener's own task as `--parent`, the opener's package as `--evidence-package` and the registry's work folder as `--lecture`; the launcher fills `--parent` when it is left out and refuses another value. `--keep-open`, `--from`, `--evidence-role` and the three `--exclude-*` options stay main-only. Model and effort come from the package's `launch_plans.worker`; when the package has none, from the plan of the opener's role in the same `launch_plans` table.

Range. A sub-worker writes exactly what the session at the top of its chain may write: main's range for a chain that starts at main, the role's range for a chain that starts at a role. What a role may not write, its sub-workers may not write either.

Opening record. For every opening the launcher writes `<key>.usage/<dispatch>.opening.json` in the private state folder beside the registry (never in the repository) as soon as Orca names the dispatch, before the new tab may write or finish (a Codex draft is still unsent, a Claude start is still pending). It holds the opener (terminal, dispatch, role: main, situation, meta, execution or worker), the kind, the package and the work folder, and for an independent check the report path, the frozen copy (folder, every file with size and SHA-256, one digest over the list), the builder and whether the same program had to be used. While on, the hook recognises a sub-worker only when Orca shows it as a live managed worker of this run and its openers lead up through these records to main or a registered role's dispatch; any break makes it an unknown worker. `archive_worker.py finish` copies the record into the archive as `opening-record.json`.

Two kinds. Every opening is `--kind shared` (default) or `--kind independent`.
- `shared`: the issued text gets a short first block that names the situation document of the package and its summary file, when the ledger has them. Nothing else is added.
- `independent`: `--kind independent --target <file-or-folder> [--target ...] --report <file> [--built-by claude|codex]`, only with `--spec-file`. It always opens a new tab. The launcher copies the targets into `<key>.frozen/<attempt>/files/` in the private state folder (`.git`, `node_modules` and similar tool folders are skipped, and so is the report of every other independent check; a target outside the workspace is refused) and issues a fixed block (the frozen copy, its digest, the report path, and the rules: judge the frozen copy, write the report and nothing else, no report of another checker and no conversation of the builders is given on purpose) followed by the opener's own text with the criteria. The shared context block is never added.
- `--built-by` opens the other program (exclusion code `independent-check`, which works only together with the independent kind and may be used by any opener). When the other program cannot be used, the launcher opens the same program and records that fact (`same_vendor`, `other_unavailable`).
- A sub-worker of an independent worker inherits the kind, the frozen copy and the report path.

Work that judges what was built is opened as `independent` and never done by the session that built it: inspection, audit, review, verification, evaluation, test verdicts, cross-checks and any other work of the same nature.

Completion. Whether 4team1set is on or off, `archive_worker.py finish` accepts an independent opening only when the modified files, after the path normalisation, are exactly its report file (`--report-path`, when given, must be that file too). A failed check may report no file but never another file. The refusal names the report path.

Limits. The opener chooses the kind: the hook cannot tell when judging work was opened as `shared`; the role notes, this section and the kind in the opening record are the rule. An independent worker is told to judge only the frozen copy, but reading other files of the workspace is not blocked; only writing is. The depth of sub-workers has no limit; the chain stays in the opening records.

사용자 안내(한국어): 4team1set이 켜져 있어도 메인 · 세 역할 · 하위 일꾼은 필요할 때 언제나 실행 도구로 하위 일꾼을 엽니다. 하위 일꾼이 쓸 수 있는 곳은 그 일꾼을 연 쪽(맨 위의 역할 또는 메인)이 쓸 수 있는 곳과 같습니다. 검수 · 감사 · 검토처럼 만든 것을 판정하는 일은 「독립」 종류로 열고, 만든 세션이 스스로 판정하지 않습니다. 독립 일꾼은 열 때 얼린 사본을 보고 자기 보고서 파일 하나만 작성하며, 다른 파일을 바꿨다고 보고하면 완료가 거절됩니다.

Standard evidence (package W03-h). The launcher checks the Orca dispatch, tab and process before and after input is accepted, reads the program's model, effort and speed, and writes a start record per assignment with the brief and delivered-body digests. The archive helper reads the settings of every turn from the same native session it archives, including first-turn settings that appear before the assignment message and one compaction refresh per window with identical settings (Codex). It keeps `standard-start.json`, `standard-settings.json` and `usage-decision.json` with the transcript. The team check compares those bytes with the dispatch, role, model and effort again, also after the tabs are closed. Evidence cannot be added afterwards to an assignment that has no start record. A handoff message names the archived artifact path with `artifact_sha256` and the receiver brief with `received_brief_sha256`, and the receiver brief names the same artifact and digest. A message to the run address must show Orca's `delivered_at` before the next assignment starts; a message to the receiving dispatch is sent after it starts and must be delivered before it completes. Check the real `delivered_at` of every new handoff.

### Archive and settle one dedicated Orca worker

Before dispatch, write a version-1 four-team manifest JSON for this project and run. Bind it to the current `team_scope.scope_sha256`. It must name the Situation, Meta and Execution dispatches, each node's bounded role scope, path-boundary-safe project-relative output prefixes, selected model, reasoning effort and Standard/default tier, plus the two Situation→Meta and Meta→Execution handoff message IDs. A role split into smaller assignments adds child nodes with a same-role parent relation; do not collapse those assignments into one fixed worker slot. The child must actually be created by its parent dispatch and terminal; a coordinator-created peer carrying a parent label is invalid. Put the exact `Role scope: <scope>` line in every managed brief. At the end, bind the manifest, actual dispatch IDs and handoffs with `workpacks.py verify-teams --lecture <folder> --manifest <json> --run <run> --situation <dispatch> --meta <dispatch> --execution <dispatch> --situation-message <message> --meta-message <message>`. The verifier rejects every reported file outside the lecture, hashes every output at archive time, and records output evidence as `path` plus `sha256`. Every preserved handoff body must explicitly transmit `artifact_sha256`, and `received_brief_sha256` for the exact receiver brief; the receiver brief itself must name the artifact path and the same digest. A path-only message or a digest added after transmission is not evidence. Replacing bytes after completion invalidates the final gate. It accepts only successful native worker reports whose project outputs stay within the manifest scope, whose managed transcript archive has passed disk read-back, and whose handoffs identify the producer output consumed by the next role. The final workpack check replays the manifest, current scope, task text, archive receipts, artifact bytes and handoff bodies without trusting mutable live state. A follow-up or request/assignment change requires new evidence.

In the detailed interview, each document row can override the existing form, sentence ending, terminology, depth and outline mark choices. Select them for that document and bind the row to its work package with `workpacks.py style`. The plan uses the existing option labels, and the task prompt carries the individual selections from the same catalog. A sibling document can have different choices.

The Standard launcher stores long or multi-paragraph managed briefs by content hash and passes their location in a short assignment. The worker reads the full file and checks its SHA-256 before starting. For a prior launch split across terminal inputs, deliver the exact original brief by file, and have the worker read it in its bound session as a complete native tool result. The archive helper checks the dispatch, the recorded prefix, and the full recovered text before submission. The coordinator handles recovery without asking the user to submit the worker's composer.

For a single-task local worker, launch a fresh supervised agent terminal with the entire generated brief only through the managed launcher, which verifies native Standard evidence for Claude and Codex. Put the approved options for both programs in the package's `launch_plans.worker` and start with `start_standard_worker.py --run <run> --worktree id:<worktree> --lecture <work-folder> --evidence-package <package> --spec-file <brief>`; the launcher reads the remaining usage and opens the program with more left. A pending start whose dispatch Orca confirms is settled with `--reconcile <dispatch> --agent <program> --run <run> --worktree id:<worktree>`, which uses the stored model and effort. The managed brief binds the archive requirement to that dispatch. Use a separate terminal for each assignment. The helper discovers the unique registered Obsidian vault containing `000_Raw`. Set `ARTWORKOFFICE_WIKI_ROOT` in the launch environment for a custom registry or multiple qualifying vaults. Enable the project's approved PreToolUse hooks, or the installed plugin's hooks. Use the engine directory containing this SKILL.md for script paths.

Check hook trust on the execution host before choosing the worker lifecycle. If trust or tool-hook coverage is unknown, add `--keep-open` to `orca orchestration worker-start` at launch. This prevents Orca from scheduling automatic release even if a completion reaches it outside the hook. Keep that terminal retained for user review. Use native auto-release for fresh workers launched after coverage is confirmed.

After checking the assigned deliverables, run `python scripts/archive_worker.py finish --dispatch <dispatch-id> --outcome succeeded --subject "<subject>" --body "<three-sentence report>"` with the script path resolved against the engine. Use `failed` for a terminal failure. The helper also accepts `--files-modified` and `--report-path`. It verifies the native transcript from the dispatch prompt through submission and stores it with the outcome report under `000_Raw/ArtworkOffice/<dispatch-id>/`. Orca receives worker_done only after disk read-back. Stop, a question, a pause or inactivity never submits an outcome.

A plain Orca worker, which is a Claude terminal Orca started for an ordinary task rather than through the managed launcher, may read its own brief with `orca orchestration brief --dispatch <its dispatch>` and finish with its own raw `worker_done` from its own terminal, naming its own task and dispatch (1.21.1, user decision 2026-12-21: 「오르카 일꾼은 허용」). The hook allows only those two commands, and only when that terminal holds exactly one plain dispatch and no managed one. Every other write or command of a pending Claude worker stays held, and a managed worker still finishes only through the archive helper.

The wiki that receives these archives is chosen once per PC at install time (1.15.0) and recorded in `~/.artworkoffice/wiki.json` by `scripts/wiki_choice.py set`. Ask the user: when the PC already has a system wiki, a (a separate wiki only for this skill) or b (write into the system wiki, using its structure); when it has none, a or c (create our wiki and promote it to the system wiki; register it in the AI global instructions only after discussing that with the user). After the choice, never reconsider wiki setup unless the user asks. If the chosen wiki is missing, the session start hook says so and archiving stops: tell the user the wiki is missing and ask whether to look for a way to restore it; do not create a new wiki on your own. `ARTWORKOFFICE_WIKI_ROOT` still overrides the choice; with no choice and exactly one Obsidian vault containing `000_Raw`, that vault is used as before.

For consecutive assignments on a dedicated Orca worker terminal, resolve the managed origin and every intervening assignment from native dispatch history. Verify the archived digests and the native conversation boundaries before recording the current assignment separately. Refuse completion when ownership, ancestry or transcript boundaries cannot be verified.

On archive failure keep the assignment open, repair the reported cause and retry the helper. On an ambiguous send, inspect the exact dispatch and Orca mutation receipt before retrying. After acceptance, leave reclamation to Orca's native guarded auto-release. Retained workers stay open. On hosts without native auto-release leave the terminal open. Never clear keep-open, stop a worker, close a main/shared tab, or use raw worker_done as an archive fallback.

In the template interview, record each deliverable's style under **문서별 양식**. Reuse the existing base project, references and selected template sources when requested. Read the document rows in the generated plan and link each to its package using `style --lecture <folder> <id> --answers <json> --document <name>`. Older answers without document entries supply the common choices. For a choice made in conversation, use `add --style` or `set <id> style=…`. Include its source and the user's modifications. Children inherit the nearest document choice. Handwritten legacy specifications can supply the same value in their `- 문서 양식: …` header.

For every leaf, the prompt writer runs `metaprompt --lecture <folder> <id>`, uses the resulting instructions and source material to complete that package's handoff, and reports its recommended program, model and effort; main records them (`set exec=…`, `text_output=…`) and checks the handoff with `handoff --ready`. Treat examples, including unmarked examples, as evidence of the intended scope. Preserve closed lists, exact specifications and permission boundaries. For any deliverable too large for one assignment, use `add --oversized` or `set <id> oversized=true`, create bounded children, and record the split basis. Quantitative rules apply where a limit is established.
큰 일을 한 덩어리로 맡기면 내용에 눌려 품질이 떨어지고, 대화로 받은 요청 가운데 빠지는 것이 생긴다. 그래서 **받은 요청 원문 → 작업 묶음 → 결과(또는 미완료 사유)** 를 장부 `<작업폴더>/materials/00_작업분할.json` 으로 양쪽에서 대조한다. 도구는 `python3 -I <skill>/scripts/workpacks.py <명령> --lecture <작업폴더>`(형식 · 명령은 그 스크립트 머리말). 제작 단계만이 아니라 **사전 인터뷰 듣기 모드(3.0의 0-0) 중에도** 한다 — 듣기를 닫지 않는다.
1. **요청을 하나도 빼지 않고 올린다**: 듣기 모드 말씀은 `recommend.py listen` 이 적을 때마다 장부의 요청으로 함께 올라간다(화면은 한 줄 그대로). 그 밖의 요청 기록(프로젝트의 요청 기록 · 현황판 — 자리는 PROJECT.md, 데이터 폴더 `workpacks.json` 의 `request_sources`)은 `workpacks.py init --requests <기록>` · `sync` 로 올린다. 같은 원문은 한 요청으로 합치고(원문의 앞뒤 빈 줄은 뗀다 — 이미 끝났거나 「작업 없음」으로 닫은 요청 · 다른 날의 요청과 같은 말은 합치지 않고 새 요청으로 올린다), 올린 원문은 고치지 않는다(바뀌면 검사가 멈춘다). 듣기 기록을 믿고 읽을 수 없을 때 — 적힌 말씀 수와 읽힌 제목 수가 다름(많아도 적어도) · 말씀 안에 다음 번호의 제목과 같은 꼴 줄이 있어 어디서 끊을지 모름 · 요청을 올렸던 요청 기록이 사라짐 — 는 짐작하지 않고 알리며 시작 관문이 막는다(수가 맞을 때까지 그 듣기 기록의 말씀은 장부에 올리지 않는다 — 잘못 합쳐진 원문이 굳지 않게). 듣는 동안에는 장부 알림도 화면에 내지 않고, 듣기를 닫을 때와 `workpacks.py check` 에서 낸다. 마지막 말씀 블록 아래에 정리 글을 덧붙이는 것(3.0의 2)은 원문을 고친 것으로 보지 않는다 — 다만 말씀이 장부에 올라간 뒤에 덧붙인다(듣기 모드는 말씀을 적을 때마다 올리므로 보통 그렇다. 장부가 아직 없는 때 덧붙이면 그 글이 마지막 말씀의 일부로 읽힌다). 장부가 없는 저장소 전체에서 듣기만으로 장부를 만들지 않게 하려면 데이터 폴더 `workpacks.json` 에 `"listen_ledger": false` 를 둔다. 작업이 필요 없는 말(「응」 · 되묻기)은 `skip <요청> --why <까닭>` 으로 까닭을 남긴다 — 말없이 빼지 않는다.
2. **작업 묶음으로 나눈다 — 기준은 의미 단위와 의존성**: `add --title … --from <요청,요청> [--parent <상위>] [--kind <자료 종류> --unit <단위> --size pages=<쪽>] [--needs <앞선 작업>] [--with <함께 가는 작업>]`. 한 요청이 여러 묶음에, 한 묶음이 여러 요청에 이어질 수 있다. 요청 없이 넣은 묶음은 `--inferred <까닭>`(「추론」으로 보인다). 묶음 번호는 `W01` 꼴이고 하위 단위는 상위 번호에 `-a` · `-b` 를 붙인다(`W02-a`). 이미 번호가 정해진 묶음(손으로 쓴 명세의 `W05-g1` 등)은 `--id <번호>` 로 그 번호를 그대로 쓴다.
   - **묶음마다 따로 정하는 칸**: 결과를 읽는 쪽(`reader` — 같은 프로젝트라도 학생이 읽는 자료와 담당자가 읽는 기록은 다르다) · 나올 것(`outputs`) · 출처(`sources`) · 시작 조건(`start_when` — 사용자 확인을 기다리는 조건도 여기에) · 다시 하지 않을 것(`no_redo`) · **미확정 번호**(`undecided` — 사용자가 아직 정하지 않은 선택. 실행자가 정하지 않고 보고의 「정해 주실 것」에 올린다).
   - **토큰 · 비용 절약은 나누지 않는 까닭이 될 수 없다.** 나눈 근거(`split_basis`)와 미완료 사유에 그 말을 쓰면 검사가 막는다.
   - **수치 규칙**: 발표자료 한 장(챕터)이 5쪽을 넘으면 섹션 · 쪽 단위 하위 작업으로 나눠 하위 담당이 따로 만든다(`kind=slides`, 하위 작업의 `unit` 은 `section` · `page`). 이 수치는 사용자가 말한 예이고, 뜻은 「한 담당이 한 번에 맡기에 큰 것은 나눈다」다 — 다른 자료 종류(보고서 · 교재 · 영상 · 워크시트 …)도 장 · 절 · 장면 · 차시 같은 의미 단위와 앞뒤 의존성으로 나눈다. 다른 종류의 수치는 지어 넣지 않고, 사용자가 정하면 장부 `split_rules`(또는 데이터 폴더 `workpacks.json`)에 더한다. 이 규칙이 재는 것은 장 단위(`unit=chapter`)다 — 발표자료 전체(`unit=deck`) 같은 묶음에는 대지 않는다. 장 묶음은 쪽수(`--size pages=<수>`)를 적어야 하고(적지 않으면 나눌지 볼 수 없어 막는다), `kind` 는 발표자료 · 슬라이드 · presentation 으로 적어도 `slides` 로, `unit` 은 장 · 챕터 / 절 · 섹션 / 쪽 · 페이지 / 전체로 적어도 `chapter` · `section` · `page` · `deck` 로 맞춰진다(알아볼 수 없는 단위는 조용히 규칙 밖으로 빼지 않고 알린다). 뺀(`dropped`) 하위 작업은 나눈 것으로 세지 않는다. 나눈 조각은 몇 단계로 나눴든 맨 끝 조각까지 따라가 본다 — 조각마다 쪽수를 적어야 하고(적지 않으면 여전히 큰지 볼 수 없어 막는다), 여전히 5쪽을 넘으면 더 나누게 한다. 쪽수를 적지 않은 채 나눈 장도 하위 작업의 단위가 섹션 · 쪽인지 본다. 사용자가 정해 `split_rules` 에 더한 다른 자료 종류의 규칙이 쓰는 단위(예: `sequence` · `scene`)는 아는 단위로 본다.
   - 하위 작업으로 나눈 묶음에는 나눈 근거를 적는다(`set <묶음> split_basis=<의미 단위 · 의존성 · 규칙>`). 맡은 쪽이 해 보다 벅차면 혼자 줄여서 끝내지 않고 멈춰 더 나눌 단위를 제안한다(지시문 「돌려줄 것」에 들어 있다).
3. **4team1set이 켜지면 네 역할을 운영한다.** 메인이 조정하고 상황 정리팀이 앞뒤 작업과 근거를 연결한다. 메타프롬프트팀이 작업별 지시와 모델·에포트를 정하고 실행팀이 수행한다. 각 담당의 실제 배정과 수신 및 종료 증거를 장부에 연결한다.
   - 상황 · 요청 정리: 시간 흐름, 앞선 작업 · 함께 가는 작업 · 뒤 작업, 이어진 지난 자료를 살펴 그 묶음이 **지금** 해야 할 일을 받는 쪽이 되묻지 않아도 될 만큼 묘사한다.
   - 작업 지시문 작성: 그 묘사로 묶음 하나만을 위한 실행 프롬프트를 쓰고, 받는 쪽의 에이전트 · 모델 · 에포트를 작업의 수준에 맞게 정해 근거와 함께 적는다(`set <묶음> owner=<역할> agent=… model=… effort=…`, 근거까지 한 줄로 적으려면 `exec=<에이전트 · 모델 / 에포트 · 근거>`).
4. **묶음마다 지시문을 따로 넘긴다**: `handoff <묶음>` 이 `materials/작업지시문/<번호>_<이름>.md` 를 만든다.
   - 머리 줄(장부에서 채움): 묶음 번호 · 정리본 · 상태 · 시작 조건 · 읽는 이 · 산출물 · 앞 작업 · 함께 가는 작업 · 뒤 작업 · 출처 · 실행 · 분할 · 미확정 · 다시 하지 않을 것. 이어서 요청 원문(이해용)과 작업 지시.
   - 직접 쓰는 세 절(다시 짜도 남는다): 「상황 묘사」 · 「원문에서 지킬 것」 · 「실행 프롬프트」. 실행 프롬프트는 목표 · 범위 · 입력 · 할 일 · 산출물 · 수용 기준 · 보고 순서로 쓰고, 그 가운데 **목표 · 범위 · 수용 기준 · 보고** 줄은 꼭 있어야 한다(산출물은 장부 칸 `outputs` 가 따로 요구한다). 수용 기준은 실행 프롬프트 한 곳에만 둔다.
   - `handoff <묶음> --ready` 가 통과해야 넘긴다: 빈 절 없음 · 실행 프롬프트의 목표 · 범위 · 수용 기준 · 보고 줄 · 맡는 쪽이 역할 짜임에 있음 · 메인이 아닌 쪽이면 에이전트 · 모델 · 에포트(또는 `exec` 한 줄) · 읽는 이와 산출물 · 하위 작업이 있는 묶음은 통째로 넘기지 않음(하위 작업마다) · 듣기를 닫은 뒤 시작할 묶음(`--after-listen` — 받은 자료 분석처럼 「됐어」 뒤에 하는 일)은 듣는 중에 넘기지 않음. Orca 전달 후 `verify-handoff <묶음> --dispatch <ID>`로 수신 본문을 확인한다. 지시문을 넘긴 뒤 고쳤으면 `--ready` 를 다시 받는다. 준비 검사는 이것도 본다: 줄 이름만 있고 내용이 빈 줄 · 나눠야 할 큰 장(5쪽 규칙)을 통째로 넘기려는 것. 준비 표시 뒤에 그 묶음의 이은 요청 · 맡는 쪽 · 읽는 이 · 산출물 · 앞뒤 작업이 바뀌면 `check` 가 준비를 다시 받게 한다(옛 지시문이 넘어가지 않게). `handoff` 는 직접 쓴 글을 지우지 않는다 — 다시 짜면 사라질 줄이 있으면(절 제목을 바꿨거나 「돌려줄 것」에 줄을 더했을 때) 쓰지 않고 멈추고, 장부가 만든 적 없는 파일이 그 자리에 있으면 꼴이 비슷해도 다시 짜지 않는다. 줄 끝이 CRLF 로 저장된 파일도 그대로 읽는다. 도구가 만든 지시문에서 머리 줄과 「## 작업 지시」 글은 장부가 기준이다(고치려면 장부를 고친다 — 파일에서 고친 것은 다시 짤 때 장부의 값으로 바뀐다). 준비 검사는 도구의 「## 작업 지시」 뒤만 본다 — 앞쪽에 그대로 옮긴 요청 원문 안의 글은 검사하지 않는다. 빈 글머리표 · 번호만 있는 줄은 내용으로 세지 않는다. 도구가 만든 지시문은 준비 표시 뒤에 도구가 짜는 글(머리 줄 · 요청 원문 · 작업 지시 — 출처 · 뒤 작업 · 이어진 묶음의 이름 · 한 줄 상태까지)이 달라지면 준비를 다시 받는다. 끝났거나 뺀 묶음에는 `handoff`(`--ready` 포함)를 받지 않는다(다시 하려면 `set <묶음> state=open`). 「(작성 필요」 라는 말이 든 손 글도 지키는 대상이다(도구가 넣은 빈 표시 줄만 뺀다).
   - **이미 손으로 쓴 배정 명세가 있으면**(묶음마다 한 파일 `NN_<이름>.md`, 한 파일에 하위 단위의 실행 프롬프트 여럿도 된다) `adopt --prompts <폴더>` 로 같은 번호의 묶음에 잇는다 — 머리 줄(읽는 이 · 산출물 · 출처 · 실행 · 미확정 · 다시 하지 않을 것 · 시작 조건)을 장부 칸으로 옮기고, 파일은 고치지 않으며, `--ready` 는 실행 프롬프트마다 꼭 있어야 하는 줄을 검사한다. 하위 단위(`add --parent`)는 따로 파일을 만들지 않고 상위 묶음에 이은 명세에서 **제목에 자기 번호가 든 실행 프롬프트 절**(번호 그대로, 또는 「W05-a ~ W05-f」 같은 범위)만 검사하며 — 자기 절이 없으면 다른 단위의 절로 대신하지 않는다 — 비워 둔 맡는 쪽 · 실행 · 읽는 이 · 산출물은 상위 묶음의 값을 물려받는다. 여러 단위가 함께 쓰는 절(「상황 묘사」처럼 실행 프롬프트가 아닌 절)이 비어 있으면(「(작성 필요」 표시 · 제목만 있고 글 없음) 하위 단위도 준비되지 않는다. 제목에 단위 번호가 든 절(「## 상황 묘사 — W05-b」)은 그 단위의 것이라 다른 단위의 검사에 들어가지 않는다. 준비 표시는 그 단위가 보는 글(명세의 머리 줄 + 자기 실행 프롬프트 절 + 함께 쓰는 절)만의 지문으로 남는다 — 같은 파일의 다른 단위 절을 고쳐도 이미 준비된 단위는 그대로이고, 머리 줄이나 함께 쓰는 절을 고치면 준비를 다시 받는다. 상위 묶음에 명세가 이어져 있으면 하위 단위는 언제나 그 명세를 본다(명세를 다른 파일로 바꿔 이었거나, 하위 단위의 초안을 먼저 만들어 둔 때도 — 초안 파일은 그대로 둔다). 끝난 묶음의 명세에 글을 덧붙이고 다시 이어도 지난 준비 기록은 남는다. 정리본과 명세를 한 폴더에 둬도 정리본을 명세로 잇지 않고, 같은 번호의 명세가 둘이면 잇지 않고 알린다. 장부의 값이 명세와 다르면(명세에서 가져온 값이 아닌 때) 이을 때마다 알린다.
5. **묶음마다 정리본이 따로 나온다**: `materials/작업별_정리/NN_<이름>.md`(이름 · 한 줄 상태 · 작업 지시 · 요청 원문 · 작업 정보 · 결과 · 미완료 사유)와 `00_작업별_목록.md`(파일 이름의 번호는 묶음 번호를 따른다 — `W02` → `02_`, `W02-a` → `02-a_` — 그래서 목록에서 하위 단위가 상위 묶음 바로 아래에 온다). 장부를 고치는 명령이 함께 다시 쓴다(손으로 덧붙일 글은 「## 메모」 아래에). 끝난 묶음은 `set <묶음> state=done result=<결과 · 경로>`, 못 끝낸 · 뺀 묶음은 `open_reason=<까닭>`(뺀 것은 `state=dropped`).
   - 이미 손으로 만든 정리본이 있으면 `adopt [--summaries <폴더>]` 로 장부에 올린다 — 그 파일들은 잠가 두고(`frozen`) 도구가 고치지 않는다. 잠근 정리본은 파일이 기준이다: 손으로 고친 이름 · 한 줄 상태 · 작업 지시 · 요청 번호를 장부와 목록이 따라간다(요청 번호도 파일 그대로다 — 파일에서 뺀 요청은 다시 「배치 안 됨」이 된다). 잠근 묶음에는 `place` · `set title/status/instruction` 을 쓰지 않는다(거절된다) — 그 파일에서 고친다. 도구가 맡게 하려면 `set <묶음> frozen=false`(값은 `true` · `false` 만 받는다 — 오타는 거절한다). 잠근 정리본 파일이 없어지거나 꼴을 읽을 수 없게 되면 그 파일에만 이어져 있던 요청은 배치되지 않은 것으로 보고 시작 관문이 막는다(파일을 되돌리면 풀린다). 목록 파일에서 도구가 바꾸는 것은 도구의 목록 한 덩어리뿐이다 — 손으로 쓴 머리말 · 목록 뒤의 글 · 그 덩어리 밖에 손으로 단 링크 줄은 다시 써도 남는다. 덩어리는 장부의 정리본을 가리키는 줄이 가장 길게 이어진 곳이고, 밖에 같은 꼴 줄이 있으면 도구가 목록 앞뒤에 표시 두 줄(`<!-- 작업별 목록: … -->`)을 둔다. 길이가 같은 덩어리가 여럿인 목록(단계별로 나눠 손으로 쓴 목록)은 도구가 고치지 않고 `check` 가 알린다 — 도구가 다시 쓰게 하려면 목록이 들어갈 자리에 그 표시 두 줄을 넣는다. 요청 원문 안에 「## 메모」 줄이 있어도 정리본의 메모로 잘못 가져오지 않는다.
6. **빠짐 검사 · 막는 곳**: `workpacks.py check`(끝낼 때는 `--final`) — 장부에 없는 새 요청 · 어느 묶음에도 배치되지 않은 요청 · 요청도 까닭도 없는 묶음 · 나누지 않은 큰 작업 · 정리본이 없거나 장부와 다름 · 준비 없이 넘긴 지시문 · 결과 없는 「끝남」 · 일꾼에게 맡겼는데 준비된 지시문 없이 끝난 묶음 · 서로를 기다리는 묶음(앞선 작업 · 상위 작업의 순환) · 겹친 번호 · (`--final`) 미완료 사유 없는 열린 묶음. 꼴이 틀린(이름 · 상태 없는) 묶음과 까닭 없이 뺀 묶음에만 걸린 요청은 배치된 것으로 세지 않는다. 이 가운데 **빠진 요청 · 나누지 않은 큰 작업 · 겹친 번호**는 준비 완료 점검표 관문(3.0의 0-1 — `check_ready.py` · `answers_to_plan.py`)이 함께 막아, 통과하기 전에는 계획 · 제작으로 넘어가지 않는다. 장부가 없는 옛 작업 폴더는 그대로 된다. 맡는 쪽(`owner`)을 비운 채 끝낸 묶음도 알린다(메인이 직접 했으면 `owner=main` — 비워 두면 「맡긴 작업은 준비된 지시문이 있어야 한다」 는 검사를 그냥 지나가기 때문이다). 끝났거나 뺀 묶음에는 `place` 로 요청을 더 잇지 않는다(다시 열거나 새 묶음을 만든다). 장부는 여러 쪽이 함께 고친다 — 장부를 고치는 명령은 잠금(`00_작업분할.json.lock`)을 잡고 읽기부터 저장까지 한 번에 하나만 돈다. 다른 쪽이 고치는 중이면 30초까지 기다리다 멈춘다(같은 명령을 다시 실행). 잠금은 운영체제의 파일 잠금이라 잡은 프로세스가 죽으면 저절로 풀린다. 준비 표시 뒤에 요청을 더 이은 묶음은 준비를 다시 받기 전에는 `state=done` 으로 끝낼 수 없다. 장부 파일을 손으로 고쳐 그사이 바뀌었으면 명령이 정리본 · 지시문을 쓰기 전에 멈춘다. 계획 문서에는 「작업 분할」 표가 들어간다.
7. **보고**: 보고의 「한 것」 · 「못 한 것」은 `workpacks.py status` 의 묶음 단위로 적고, 배치 안 된 요청이 0인지, 역할 짜임이 아직 가정인지, 열린 묶음의 미확정 번호(「정해 주실 것」)를 함께 적는다.

완료 기준: 받은 요청이 모두 묶음에 배치됐거나 까닭이 남았고, 묶음마다 정리본이 있고, 넘긴 묶음마다 준비된 지시문이 있고, `workpacks.py check` 가 통과한다(마무리 때는 `--final`).

### 3.2-3 격리 집필 — 상세 인터뷰 없이 바로 글짓기 (엔진 1.16.0)
듣기 모드에서 상세 인터뷰 없이 바로 글짓기를 부탁받으면 메인은 글을 쓰지 않는다. 메인 대화에는 취향 · 교훈 · 지적받은 말이 쌓여 있어 그 말투가 글에 배어 나온다(2026-12-20 사용자 지적: 더 알려 줄수록 원하는 방향에서 멀어짐). 글을 잘게 나눠 조각마다 **꼭 필요한 정보만 준 새 AI** 에게 Orca 로 맡기고 합친다. 도구는 `python3 -I <skill>/scripts/isolated_writer.py <명령> --lecture <작업폴더>`(계획의 꼴 · 명령은 그 스크립트 머리말).
1. **나눈다**: 작업 묶음에 `set <W##> text_output=author` 를 적고(담당은 main 그대로 — 글만 격리 집필자가 쓴다), `init` 으로 만든 `materials/격리집필/00_집필단위.json` 에 글을 조각으로 적는다. 나누는 크기는 표 한 칸 · 문단 하나 · 항목 하나다. 한 조각은 글 1200자 · 지시문 3000자 · 이름표 6개까지이고, 넘으면 한도를 올리지 않고 더 나눈다(실측: 20조각 보고서에서 집필자 대화가 가장 커도 2만 1천 토큰, 내용 압축 0번).
2. **추린다**: 조각마다 이름 · 사실 · (있으면) 바탕 글 · 그 조각만의 배경 · 돌려받을 이름표와 글자 수만 적는다. 모든 조각에 함께 가는 글은 방향 1~3줄 · 문체 1~6줄 · 지킬 것 8줄까지다. 사실은 「결과물에」, 지킬 것은 「지키기」 칸의 말씀에서만 고른다(`sayings.py show --bin 결과물에 --full`). 「우리끼리」 는 방향 한 줄로 바꾸거나 빼고, 「따로」 는 넣지 않는다 — `check --plan` 이 섞인 말을 찾아 막는다. 바탕 글은 사용자가 준 글이나 좋다고 한 판만 쓰고 메인이 새로 짓지 않는다(`base_from`).
   - 배경을 조각마다 다르게 준다. 같은 배경을 주면 같은 말이 조각마다 되풀이된다.
   - 피할 표현을 인용해 늘어놓지 않는다(그 말이 오히려 나온다). 「이렇게 쓴다」로 적는다.
3. **맡긴다**: `check --plan` 으로 계획을 보고 `brief` 로 집필자가 받을 글을 읽어 본 뒤 `run` 한다. 조각마다 새 탭에 지침 · 스킬 · 훅 · 기억 · 연결 도구 없이 켠 보통 속도의 AI 하나가 글 하나를 쓰고, 글을 받으면 대화를 위키에 보관하고 탭을 닫는다. 남은 메모리를 재며 기본 4개까지 함께 연다(`--at-once`). 시간이 되어 나오면 `collect` 로 거두고 `run` 을 다시 부른다. 답이 오래 없는 조각은 `run <id> --again "<까닭>"` 으로 닫고 다시 맡긴다.
4. **합친다**: 받은 글을 읽고 `accept` 한다. 고쳐야 하면 사실 · 겹침 · 길이만 고치고 `--why` 에 무엇을 고쳤는지 적는다. 집필자 글자가 80% 넘게 남아야 하며, 모자라면 새로 쓴 글로 보고 막는다 — 지시문을 고쳐 `run <id>` 로 다시 맡긴다. 지시문에 없던 이름 · 숫자가 있으면 지우거나 까닭을 적는다.
5. **확인한다**: 완성본을 만든 뒤 `check --in <완성본>` 으로 채택한 글이 그대로 들어갔는지와 「우리끼리 · 따로」 말씀이 새지 않았는지 본다(격리 집필이 아닌 결과물은 `sayings.py check --in <완성본>`). 낱말을 바꿔 쓴 것은 기계가 찾지 못하므로, 밖으로 나가는 글은 `sayings.py reader --in <완성본>` 이 만든 글을 새 탭의 다른 AI 에게 주어 한 번 더 본다. 채택하지 않은 긴 글이 섞였으면 알려 준다. 글을 채택하지 않은 묶음은 끝낼 수 없고(`workpacks.py check` 의 [글짓기]), 격리 집필을 하나도 하지 않은 채 `slides/` 에 쓰면 훅이 막는다(프로젝트가 그 훅을 걸어 두었을 때). 완성본을 고치면 다시 대조한다. 계획 하나에 문서 하나이므로, 같은 작업폴더에서 다른 문서를 쓰려면 `init --next` 로 다 쓴 문서를 `지난문서/` 로 옮기고 새 계획을 시작한다.
- **열 수 없을 때**(종료 3 — Orca 밖 · 폴더를 믿는지 묻는 화면 · 메모리 부족): 메인이 대신 쓰지 않는다. 사용자에게 알리고 묻는다. 다른 AI 에 `brief` 의 글을 그대로 넣고 돌아온 글을 `receive --by "<누가>" --said "<사용자 말씀>"` 로 적는 길이 있다 — 사용자가 그렇게 하라고 하셨을 때만 쓴다. 화면의 물음에 대신 답하지 않는다.
- 상세 인터뷰 답이 있는 글은 이 절이 아니라 3.2-2 의 문서 양식을 따른다.

### 3.3 원자료 분석 → 구성안 → 구성 확인 → 시간 배분
0. **원자료를 PC·드라이브에서 찾아 모아야 하면(전수조사)** 프로젝트 규칙이 정한 조사 방법을 순서 그대로 따른다. 낱말 하나로 한 번 찾고 끝내지 않는다 — 새로 드러난 이름을 다음 바퀴의 낱말로 넓히고(수렴할 때까지), 날짜와 말한 쪽(사용자 · AI · 도구)을 붙이고, 쓴 쪽이 아닌 별도 검증을 거친다.
   - 조사 · 정리 중에 생기는 **모든 결과물(보고서 · 표 · 도구 · 중간 자료 · 로그 · 임시 파일)은 그 프로젝트 폴더 안에** 만든다. PC의 다른 곳에 따로 만들지 않는다.
   - 찾은 자료는 **복사본**을 프로젝트 안에 보관한다. 원본은 옮기거나 고치지 않고, 사본마다 원래 위치 · 날짜 · 크기 · sha256 대조를 목록에 적는다.
   - 파일 이름과 자리는 프로젝트 규칙(PROJECT.md)을 따른다. 이름만 보고 무엇인지 알 수 있게 짓고, 버전은 새 파일로 남긴다. 사본 이름을 여러 개 바꿀 때는 대조표를 먼저 보여 확인받는다.
1. 원자료는 끝까지 분석하고 읽은 범위를 적는다(프로젝트 규칙이 정한 방법이 있으면 그대로). 분석 전에 문구를 쓰지 않는다.
2. 분석 결과로 **구성안 2~3개**(챕터 목록·순서·강조점)를 만든다. 구성·흐름은 프로젝트별 결정이다(저장소에 넣지 않는다).
3. `build_interview.py --mode structure --spec <구성안 JSON>`로 「구성 확인」 페이지를 만들어 사용자가 고르고 순서를 바꾸고 뺄 것을 표시하게 한다. 짧으면 대화로 확인해도 된다.
4. 확정된 구성에 **시간 배분 표**(챕터 → 섹션 → 필요하면 하위 주제, 분·초 또는 쪽)를 전체 길이(차원 `length`)에서 계산해 계획 문서에 넣는다. 발표자료는 장면 수와 장면당 초, 문서는 절별 쪽수.

### 3.4 디자인 레퍼런스 탐색 (`knowledge/03_디자인_레퍼런스_서비스.md`)
사용자가 인터뷰 「레퍼런스 먼저」(3.1-0)에서 레퍼런스를 줬으면 그 기준표가 출발점이다 — 보드는 사용자가 후보를 더 원하거나 기준표로 정하지 못한 디자인 항목이 남았을 때만 만든다. 레퍼런스를 주지 않았으면: 디자인(색·글꼴·배치·모션·구성)을 정하기 전에 서비스 2~3곳에서 후보 8~12개를 모아 **레퍼런스 보드**(`materials/인터뷰/레퍼런스보드_v1.md` 또는 `--mode review` 페이지)를 만든다. 항목마다 링크·요점·무엇을 가져올지·주의. 사용자가 👍/👎와 이유 칩을 고르면 프로젝트 기록(`P2.7.reference_board`)에 적고, 반복되는 선호는 6절에서 취향(P2.4·P2.6)으로 올린다. 레퍼런스는 영감용이고 다른 사람의 디자인을 그대로 베끼지 않는다. 가져다 쓴 자산은 출처를 적는다(적는 곳은 PROJECT.md). 브라우저 화면을 볼 수 없는 환경에서는 링크와 글 설명만 모으고 스크린샷은 「PC에서 할 일」로 보낸다. 이미지 사용 정책은 프로젝트 규칙을 따른다.

## 4. 제작 중 모니터링·검토

검토 시점은 인터뷰 3부의 `review_plan`(기본: 구성안 확정 후 / 첫 완성 장면·절 / 중간 / 최종). 시점마다 이렇게 한다.

1. **자가 점검표**를 계획 문서에 채운다: 적용 취향 각각 ✓/✗(어긴 것은 이유), 고른 선택의 진화 기록 「점검」 항목, AI스러운 말투 목록(`P1.4`) 검사, 수치·출처 정확성, 파일 이름 검사, 공유본 단일 파일 검사(명령은 PROJECT.md), 실수 기록의 「시작 전 점검표」.
2. 산출물을 사용자가 볼 수 있게 내놓는다(게시 페이지는 같은 URL 갱신, 영상·문서는 파일 전송).
3. **의견을 받는다 — 검토 페이지는 여럿 중 고를 때만**(1.4.2: 검토 의견은 대화와 화면 캡처로 오는 일이 많고, 👍/👎 답 칸은 고를 것이 많을 때 말고는 쓰이지 않았다). 기본은 2에서 내놓은 결과물을 사용자가 보고 대화 · 화면 캡처로 준 의견을 4처럼 기록하는 것이다. A/B 시안 · 레퍼런스 카드처럼 여럿 중 고르게 할 때나 사용자가 원할 때 **검토 페이지**를 만든다: `build_interview.py --mode review --spec <항목 JSON>` — 장면·절·레퍼런스 카드마다 👍/👎/수정 요청 + 이유 칩 + 메모 + 전체 평. 카드에 게시 URL·시각(`?t=`)을 링크한다.
4. 답변을 `materials/01_피드백_기록.md`에 **버전 표식**(v1, v2 …)과 함께 추가한다: 항목 · 👍/👎 · 이유 칩 · 메모 · 조치(고침/보류 이유). 이유 칩 `wrong`(사실·수치 오류)은 취향이 아니라 오류다 → `knowledge/05_실수_기록.md`에도 적는다.
5. 조치한 뒤 다음 버전을 만든다. 같은 👎가 두 번 나오면 원인을 다시 찾는다(같은 방법을 세 번 넘게 반복하지 않는다).

만들면서 지키는 것(엔진 1.5.0 — 영상을 여러 번 다시 만든 뒤에 넣음):
- **비싼 것은 싼 미리보기 먼저**: 고화질 렌더 · 유료 생성 · 긴 음성처럼 다시 만들기 비싼 결과물은, 낮은 화질 · 임시 소리로 **처음부터 끝까지 이어 붙인 전체 미리보기**를 먼저 보이고 확인받은 뒤 본 제작을 한다. 장면 · 조각을 따로따로 보내지 않고 이어 붙인 한 편으로 보인다(무엇이 아직 빠졌는지 함께 적는다). 사용자가 휴대폰으로 보면 작은 사본을 함께 보낸다.
- **대화 속 말은 문장이 아니다**: 대화에서 사용자가 AI에게 설명한 말(사정 · 수정 이유)과 구성 지시(「세 번 반복」 · 「느리게」 · 「크게」)는 화면 · 소리 · 배치로 실행하고, 결과물의 문장(화면 글 · 자막 · 소리 · 대본)에 옮기지 않는다. 자가 점검표에서 결과물 문장을 요청 원문과 대조해 섞인 말을 뺀다. 보조 에이전트에게 원문을 붙여 줄 때는 「원문은 이해용, 결과물 문구로 넣지 않음」을 함께 적는다.
- **이야기 구조 대조**: 화면을 본보기와 견주는 것과 따로, 대본 · 원고의 이야기 구조를 본보기(3.2-1)와 견준다. 화면 검사가 통과해도 설명의 흐름이 통과한 것은 아니다.
- **움직임은 움직임으로 확인**: 평균 밝기 · 좌표 같은 수치 통과는 「움직임이 읽힌다」의 증거가 아니다. 사건보다 촘촘한 간격의 연속 화면과 화면 위치–시간 그래프로 직접 본다.
- **검토 사본 이름**: 만드는 중에 보내는 검토 사본은 이름에 버전 · 내용을 넣는다. 같은 이름을 다른 버전에 다시 쓰지 않는다(사용자가 옛 것을 새 것으로 잘못 연다). 최종본의 이름 규칙은 프로젝트 규칙을 따른다.

완료 기준: 모든 👎에 조치 또는 보류 이유가 적혀 있다. 각 검토의 버전 표식이 피드백 기록과 산출물 이름(게시 페이지 버전)에서 같다. 평소와 다른 요청마다 작업 진화 일지에 갈래가 있다(4-1).

### 4-1. 작업 진화 일지 — 평소와 다른 요청이 어떻게 끝났는지 쌓는다 (엔진 1.13.0)

사용자 요구(2026-12-10): 그 작업에서만 얻을 수 있었던 교훈을 다음 일의 향상된 기능으로 쓰려면, 평소와 다르게 받은 요청마다 ① 사용자가 무엇을 요청했고 ② 결과를 어떻게 평가했으며(무엇을 좋아하고 무엇을 싫어했나) ③ 어떻게 다시 고치라고 했고 ④ 결국 어떤 결과를 원했던 것이며 ⑤ 마음에 들게 됐을 때 어떤 도구로 어떤 순서로 했는가가 남아야 한다. 그래야 다음에는 싫어했던 과정을 건너뛰고 원하는 결과로 곧장 가서 시간 · 품질 · 토큰을 아낀다.

1. **갈래 열기**: 평소와 다른 요청(처음 보는 방식 · 지난번과 다른 방법 지정 · 고치는 방향을 바꾸라는 말 · 결과물의 새 기준)을 받으면 곧바로 갈래를 연다 — `python3 -I <skill>/scripts/journal.py open --lecture <작업폴더> --title "<무슨 일>" --said-file <원문 파일> --ref <요청 번호> --why "<평소와 다른 점>"`. 일지는 `<작업폴더>/materials/04_작업진화일지.json`(원문 그대로 — 그 프로젝트의 기록).
2. **평가 · 고침을 그때그때 붙인다**: 결과를 본 사용자의 말은 `eval <갈래> --said-file … --liked "<좋아한 것>" --disliked "<싫어한 것>"`, 다시 고치라는 말은 `correct <갈래> --said-file …`. 원문을 고쳐 쓰지 않는다.
3. **원하는 결과와 방법을 정리한다**: 사용자가 만족했거나(「좋아」 · 「확정」) 방향이 분명해지면 `settle <갈래> --wanted "<원하는 결과>" --tool … --step … --check …` — 원하는 결과가 나온 도구 · 순서 · 확인을 남이 그대로 따라 할 수 있게 적는다(쓴 스크립트는 레포에 남긴 자리의 경로로).
4. **카드로 올린다**(6절 5): `promote <갈래> --rule "<다음 작업에 바로 적용할 규칙 1~2줄>" --scope <global|project> [--ff <파일 형식>] [--type <자료 종류>] [--keyword <낱말>]`. 데이터 폴더 `knowledge/methods.json` 에 방법 카드가 생기고, 시작할 때 읽는 `knowledge/07_작업방법_요약.md` 가 다시 만들어진다.
   - **적용 범위**: 모든 프로젝트에 쓸 교훈은 `global`(전역 공통), 특정 프로젝트 · 분야에만 맞는 것은 `project`(프로젝트 한정, 기본값)로 올린다. 요약은 카드마다 적용 범위 · 다음 작업 적용 규칙 · 언제 · 원하는 결과 · 도구 · 순서 · 확인을 보인다.
   - **합치고 최신 판으로**: 비슷한 교훈은 카드를 늘리지 않고 기존 카드를 고친다 — `--card <번호> --what "<무엇이 달라졌나>"` 로 version +1, `when` 은 준 조건만 바꾼다(통째로 바꿀 때 `--replace-when`). 없는 번호 · 은퇴 카드는 막는다. 사용자의 취향 · 방식이 바뀌면 그 카드의 규칙과 순서를 최신 기준으로 바꾼다(지난 판은 `history` 와 근거에 남는다).
   - 싫어한 것 · 고침 원문은 카드의 근거(`evidence`)에만 남고 요약에는 들어가지 않는다. 같은 판을 두 번 올리면(멈춘 뒤 다시 실행) 카드는 그대로 두고 일지만 맞춘다. 올린 뒤 `eval` · `correct` · `settle` 로 갈래가 바뀌면 갈래가 `settled` 로 돌아가므로 다시 올린다.
   - 카드 번호는 날짜 + 그 데이터 폴더 안 차례라, 다른 작업공간이 같은 날 같은 번호를 쓸 수 있다. main 에 합치기 직전에 main 의 `methods.json` 번호를 보고, 겹치면 이쪽 카드 번호와 일지의 `card` 를 다음 번호로 바꾼다(실수 번호 E 를 병합 때 매기는 것과 같은 방식 — 최상위 AGENTS.md 1절).
5. **되는 말로 적는다**: 일지의 원하는 결과 · 방법과 카드는 하는 쪽 문장으로 쓴다 — 「A 하지 않는다」 대신 「B 로 한다」, 「넘지 않는지」 대신 「안에 드는지」. LLM 은 읽은 낱말을 다음 결과물에 끌어다 쓰기 쉬워서, 하지 말 것을 적어 두면 그 낱말이 섞일 수 있기 때문이다(사용자 지시 2026-12-10). `journal.py` 가 부정 꼴(「~않는다 · 말 것 · 금지 · 안 된다 · 지양 · 피한다」 등)을 찾아 막고 고쳐 쓰는 법을 알린다. 같은 원칙으로 취향 항목의 문장(`statement`) · 선택별 진화 기록의 방법 · 점검 · 교훈의 「다음에 바꿀 것」 · 실수 기록의 「바람직한 방법」 칸과 시작 전 점검표도 새로 쓰거나 고칠 때 되는 말로 쓴다. 취향 문장을 고쳐 쓸 때는 원문을 그 항목의 `statement_was` 에 남긴다(요약에는 나오지 않는다). `check_store.py` 가 부정 꼴이 든 활성 취향 문장을 경고로 알린다.
6. 갈래를 일로 이어 가지 않기로 했으면 `drop <갈래> --why "<까닭>"` 으로 닫는다. 이번 작업에만 쓴 일회성 요구는 카드로 올리지 않고 `drop <갈래> --once --why "<이번 작업에만 쓴 까닭>"` 으로 닫는다(목록에 「일회성」으로 보인다 — 앞으로 되풀이할 취향 · 원칙만 카드가 된다). 끝낼 때 `journal.py check --lecture <작업폴더> --final` 이 통과해야 한다(모든 갈래가 카드로 올라갔거나 까닭과 함께 닫힘).

## 5. 결과물 뒤 — 공유본과 비교 분석

1. **공유용 단일 파일**을 만든다(파일 하나만 보내도 열리게). 만드는 명령과 크기 상한은 PROJECT.md. 영상 산출물은 MP4 자체가, 문서는 PDF·DOCX·HWPX가 단일 파일이다.
2. `materials/02_버전비교.md`: v1→vN 표(바뀐 것 | 계기가 된 피드백 번호 | 결과), 학습된 취향 대비(지킨 것 / 어긴 것과 이유 / 이번에 새로 드러난 것).
3. 작업 폴더의 목차 문서와 계획 문서의 「산출물 목록」을 최종 경로로 갱신한다.

완료 기준: 단일 파일 검사 통과, 버전비교 문서, 산출물 목록이 있다.

## 6. 마무리·업데이트 — 기록하고 진화한다

1. **교훈·실수 분석**: 피드백 기록 전체 · 버전비교 · **작업 진화 일지**(4-1)를 읽고, 항목마다 0절의 판단 기준 5개로 분류한다. 일지에서 아직 열려 있는 갈래는 사용자의 마지막 평가로 원하는 결과와 방법을 정리(`settle`)한 뒤 카드로 올린다(`promote`).
2. **`materials/03_취향_업데이트_제안.md`**를 쓴다. 항목마다: 제안 문장("이렇게 한다" — 되는 말, 4-1의 5) · 분류(0절의 아홉 가지) · 범위(scope) · 세기 · 근거(피드백 번호·원문 인용) · **회귀 확인**(같은 범위의 지난 프로젝트 결과물 중 사용자가 만족이라 한 것이 이 제안을 어기는가 → 어기면 범위 축소 또는 보류) · 판정(반영 / 범위 축소 반영 / 보류 / 미반영 + 이유).
3. 판정 규칙:

| 입력 | 판정 |
|---|---|
| 사용자가 "항상/앞으로도" 직접 말함 | `confirmed`, scope = 말한 범위(없으면 현재 차원 값), 세기 1 |
| 이번 자료에서 고치라고 함(수정 요청) | `confirmed`, scope = 현재 차원 값(좁게), 세기 3. 질문 은행 칸이면 `recommend.py correct`로도 기록(가중치 5 — 보통 기록의 5배) |
| 여러 안 중 고름 | `proposed`, 세기 2 |
| 말없이 받아들임 | 항목을 만들지 않는다. 프로젝트 기록에 count만 |
| Claude 추론 | `proposed`, 세기 5. 확인 질문 없이 기본값으로 쓴다 — 다음 두 프로젝트에서 바뀌지 않으면 `confirmed`, 바뀌면 그 값으로 보정 |
| 기존 항목과 충돌 | 범위가 더 좁으면 예외 항목으로 둘 다 유지(`conflicts`에 서로 적음). 같은 범위면 **묻지 않고** 대화 추천 기록(`recommend.py stats` — 최근 기록·수정 요청이 무거움)으로 Claude가 고르고 이유를 변경이력에 적는다. 기록으로도 갈리면 3.0의 4 기준으로 판단한다 — 확실한 단서가 있으면 그 단서로 범위를 나눠 둘 다 두고, 애매하면 그때그때 취향으로 두어 기우는 쪽을 기본값으로 쓴다. "바뀌었다"면 기존 `retired` + 새 `confirmed` |
| 회귀 확인에 걸림 | 범위 축소 또는 보류 |
| 품질 위험(정확성·규칙과 충돌, 비용 급증, 가독성·접근성 저하) | 미반영 + 이유 |
| `confirmed`이고 3회 이상·넓은 범위 | 규칙 승격 제안 — 프로젝트 규칙 파일에 반영하는 곳은 PROJECT.md |
| 사용자가 반대로 고침(수정 요청 1회) 또는 인터뷰에서 반대로 2회 | 기존 `retired`(기록은 남긴다) + 새 값 `confirmed` |

4. **자율 반영 — 확인 질문을 하지 않는다**. Claude가 판정표대로 바로 반영한다. 승인 페이지(`--mode approve`)·「사용자가 정할 것」 목록을 만들지 않는다(사용자가 직접 원할 때만 쓴다). 대신 ① 모든 변경을 `02_변경이력.md`에 근거와 함께 남겨 되돌릴 수 있게 하고 ② 보고의 「한 것」에 바뀐 취향·구조를 한 줄씩 적고 ③ 사용자가 나중에 고치면 그것이 가장 무거운 보정이다(3.0의 7). 반영 대기 구조 편집도 판정표대로 Claude가 `apply --yes` 또는 `reject <묶음> <이유>`로 끝낸다.
   - **버전 관리를 쓰면**: 저장소 갱신은 작업 브랜치에서 커밋 → PR(기준 브랜치로). PR 본문에는 바뀐 것과 근거만 적는다(묻는 항목 없음). 저장소 갱신 PR은 작게, 빨리 병합한다(다른 작업공간도 같은 파일을 고친다 — 실수 번호처럼 병합 때 겹침을 푼다).
5. **반영 절차**(모두 `<store>` 안): 버전 관리를 쓰면 먼저 최신에 맞춤 → **반영 대기 구조 편집**이 있으면 `python3 -I <skill>/scripts/structure_edits.py preview` 결과(편집 문장 목록 + 검사)를 제안 문서에 넣고 판정표대로 → `structure_edits.py apply --yes`(dimensions.json·questions.json 반영, 변경이력 표 끝에 자동 기록 — 확인자 칸은 `--by <확인자>`, 없으면 「Claude 판정(자율 반영)」. 반영하지 않을 묶음은 `reject <묶음 id> <이유>`) → `preferences.json`·`dimensions.json`·`questions.json` 수정(새 항목은 끝에, id는 `<sub>-<YYMMDD>-<nn>`, 출처 필수). **`preferences.json`·`knowledge/choices.json`은 손 정렬 형식(항목마다 6줄)이라 `json.load → json.dump`로 다시 쓰지 않는다** — `python3 -I <skill>/scripts/store_write.py entry-add <항목.json>` · `entry-set <id> '{"status": "confirmed"}'` · `choice-add` · `choice-set <키> … --history "<무엇이 달라졌나>" --project <작업폴더>`로 고친 항목만 쓴다(이미 풀렸으면 `store_write.py fmt`, 확인은 `fmt --check`) → `python3 -I <skill>/scripts/check_store.py` 오류 0(요약 자동 갱신) → `knowledge/02_변경이력.md`에 한 줄 → `knowledge/01_교훈_기록.md` 맨 아래에 한 건(양식은 파일 안) → 새 실수는 `knowledge/05_실수_기록.md`(이미 있으면 확인 횟수. 번호 칸은 `E12`. 여러 작업 공간이 한 저장소를 함께 쓰면 `E?-<작업 공간>-<순번>`으로 적었다가 합칠 때 다음 번호로 바꾸고 `E12 (옛 E?-<작업 공간>-1)`처럼 옛 표기를 괄호에 남긴다 — 인터뷰 페이지는 세 형식을 모두 읽는다) → `knowledge/projects/<작업폴더>.json`(차원 값·적용 항목·결정·피드백 통계·결과·산출물·비용·PC 할 일) → 커밋(메시지 형식은 PROJECT.md, 없으면 `taste-loop: <무엇을 배웠나>`). **미반영도 이유와 함께 기록한다.** 사용자가 "항상 바꾸기"를 고른 항목도 이 절차로만 반영한다. **대화 추천 기록**: 인터뷰 답을 아직 기록하지 않았으면 `recommend.py record`, 제작 중 수정 요청은 `recommend.py correct`로 남기고 `recommend.py learn` → `check_store.py`가 기록·규칙을 함께 검사한다.
6. 새 템플릿을 만들었으면 `knowledge/04_템플릿_목록.md`에 등록한다.
7. **서랍에 쌓기**: 답변 JSON의 `new_refs`와 제작 중 새로 쓴 레퍼런스를 종류별로 등록한다 — 디자인 서비스·사이트는 `knowledge/03_디자인_레퍼런스_서비스.md` 표, 재사용 틀은 `04_템플릿_목록.md`, 좋았던·싫었던 작품 예시는 해당 entry의 `examples.liked / disliked`(경로·URL), 프로젝트 기록에는 `references`(이번에 쓴 참고 목록)와 `outcome`(사용자가 말한 만족 여부). 답변 JSON은 `materials/인터뷰/`에 그대로 둔다(다음 인터뷰의 「내역」이 읽는다). 등록하지 않기로 한 메모도 이유와 함께 교훈 기록에 남긴다.
8. **진화 점검표 — 트리의 위쪽까지 고친다.** 제안 문서 끝에 아래 여덟 줄을 두고 각각 「추가함 / 올림 / 해당 없음」을 적는다.
   1. 1부 큰 구분(`dimensions.json`): 이번에 새 대상·환경·형식·원자료·제약 값이 나왔나 → 값을 끝에 추가(「추론」 아님, 실제 나온 것만). 특정 선택에서만 필요한 질문·선택지면 `when`을 단다(모두에게 필요하면 달지 않는다).
   2. 2부 질문·선택지(`questions.json`): 묻지 못한 취향, 고를 수 없던 선택지가 있었나 → aspect·option 추가(필요하면 `when`).
   3. 선택별 진화 기록(`knowledge/choices.json`): 이번에 고른 선택지마다 — 기록이 없으면 이번 방법·점검·예시로 **처음 기록**(version 1), 있는데 방법이 나아졌으면 **version +1**과 history 한 줄(날짜·프로젝트·무엇이 달라졌나), 같으면 learned_from에 프로젝트만 추가. 다음 프로젝트가 같은 선택을 해도 이 버전으로 만든다.
   4. 취향 항목(`preferences.json`): 3항의 판정 표대로.
   5. 참고 서랍: 7항(레퍼런스 서비스·템플릿·examples·프로젝트 기록·새 메모).
   6. 프로젝트 기록(`knowledge/projects/<작업폴더>.json`): `applied_entries`·`choices_used`(고른 `<aspect>|<option>@v<version>`)·`outcome`·`deliverables`.
   7. 선택지 예시(`knowledge/demos`): 이번에 고른 선택지 가운데 **실제로 만든 모습이 예시보다 나아졌거나 달라진 것**(예: 이번 프로젝트의 위쪽 메뉴 줄·목차 트리·자막 모양)이 있으면, 결과물에서 그 부분을 16KB 이하 조각으로 줄여(개인 정보·실제 이름은 빼고) `python3 -I <skill>/scripts/demos.py add <키> <조각.html> --from <작업폴더> --what "<무엇이 달라졌나>"`로 새 판을 올린다 → `node <skill>/scripts/check_demos.js <store>/knowledge/demos` 통과. 다음 인터뷰에서는 그 모습이 예시로 나온다.
   8. 방법 카드(`knowledge/methods.json`, 1.13.0): 작업 진화 일지의 갈래마다 카드로 올렸나(`journal.py promote`) — 같은 일의 카드가 있으면 새로 만들지 않고 `--card <번호>` 로 version 을 올린다. 쓴 스크립트는 레포에 남긴 자리의 경로를 카드의 도구 칸에 적는다(작업 중 임시 자리 · 레포에서 뺀 자리에만 있으면 옮겨 둔다).
   `check_store.py`가 choices.json · methods.json 도 검증한다(키·version·history·출처, 카드는 되는 말 · 근거 원문). 점검표는 여덟 줄이다.
9. **「마무리」의 범위**: 사용자가 「마무리」라고 하면 이 절의 저장소 갱신에 더해 프로젝트 규칙(PROJECT.md가 가리키는 규칙 파일)의 마무리 정의를 따른다. 정의가 없으면 기본은 셋이다(사용자 정의 2026-11-10): ① 버전 관리 반영 — 커밋 · push · PR · 병합까지 하고, 커밋 안 한 변경 · 열린 PR이 남지 않게 한다. ② 열린 세션 — 세션마다 다음 할 일을 계획 문서 「작업현황」에 남기고 대화 기록을 보관한 뒤 닫는다. ③ 에이전트 제어 프로그램(Orca 등)으로 띄운 세션 · 터미널을 닫는다. 질문 창이 떠 있거나 일하는 중인 세션은 닫지 않고 기다리거나 묻는다. 지금 대화하는 세션은 보고를 남긴 뒤 사용자가 닫는다.

완료 기준: 작업 분할 장부가 있으면 `workpacks.py check --final` 이 통과하고(끝나지 않은 묶음마다 미완료 사유 — 3.2-2), 작업 진화 일지가 있으면 `journal.py check --final` 이 통과하고(4-1), 제안 문서에 모든 항목의 판정과 이유가 있고, 저장소 검증(choices.json 포함)이 통과하고, 변경이력·교훈·프로젝트 기록이 추가됐고, 새 레퍼런스가 서랍에 등록됐고, 진화 점검표 여덟 줄이 채워졌다.

## 7. 통합·정리

프로젝트 5개마다, 또는 활성 항목이 150개를 넘으면: 같은 aspect·같은 범위의 중복을 합치고, 6개월 넘게 `proposed`인 항목을 폐기 제안하고, 3회 이상 확인된 넓은 범위 항목을 규칙 승격 제안으로 올린다. 질문 은행에서 한 번도 쓰이지 않은 질문은 지우거나 `ask_if_unknown: false`로 내린다.

## 8. 보고 양식 (모든 보고 공통)

순서: ① 한 것 ② 직접 확인한 것(무엇을 어떻게) ③ 못 한 것·막힌 것(이유) ④ 쓴 비용(생성 크레딧·유료 도구 사용·생성 횟수) ⑤ 사용자가 정할 것 → **맨 마지막에 「확인할 결과물」 표**: 경로(프로젝트 상대 경로) · 게시 URL · 한 줄 설명 · 확인 포인트 · 단일 파일 여부. 그 아래 「PC에서 할 일」 남은 수. 확인한 범위만 "확인했다"고 쓴다. 추측은 `> [확인 필요]`. 답변 언어는 사용자 취향(`P5.1.language`)을 따른다.

- **바로가기**(엔진 1.5.0): 최종 보고뿐 아니라 중간 안내 · 진행 보고에서도 파일 · 폴더를 가리키면 그 줄(표면 오른쪽 끝 칸)에 바로가기를 단다 — 누르는 링크(파일이면 「열기」 와 그 파일이 든 폴더를 여는 「폴더 열기」, 폴더면 「폴더 열기」 하나)와 복사할 수 있는 **전체 절대 경로**를 함께. 경로를 「…」로 줄이지 않는다. 링크 주소의 한글 · 공백은 퍼센트 인코딩하고, 안내하기 전에 그 파일이 실제로 있는지 확인한다. 사용자 화면에서 링크가 열리지 않으면(터미널은 Ctrl+클릭이 필요한 곳이 많다) 경로 복사로 열 수 있게 하고, 요청하면 직접 열어 준다. 절대 경로와 파일 링크는 대화 보고에 쓰고, 저장소에 넣는 문서에는 프로젝트 기준 경로를 쓴다(PC 의 드라이브 문자 · 사용자 폴더 이름을 문서에 남기지 않는다). 프로젝트 규칙에 양식이 있으면 그 양식을 따른다.
- **버전 관리 상태 한 줄**: 버전 관리를 쓰면 보고 끝에 마지막 커밋 · 올렸는지(push) · 열린 병합 요청을 한 줄로 적는다. 올리지 않은 작업이 있으면 무엇이 이 PC에만 있는지 적는다.

## 9. 습관 — 이중수행과 실수를 막는다

- 게시 전에 작업현황 문서의 URL을 찾는다. 생성 전에 생성 기록·출처 기록을 찾는다. 질문 전에 `materials/인터뷰/`의 답변 JSON을 찾는다. (같은 일을 두 번 하지 않는다)
- 커밋 전에 스테이징 범위를 확인한다. 커밋 단위는 뜻이 하나씩. 저장소 갱신은 다른 변경과 섞지 않는다.
- 저장소 파일을 고치기 전에 최신에 맞추고, 합친 뒤 `check_store.py`를 다시 돌린다.
- 경로는 변수에 담아 하나인지 확인한 뒤 쓴다. 한글·공백 경로는 따옴표.
- 환경·제품에 대한 사실은 확인한 것만 쓴다. 확인 못 하면 "확인하지 못했다"고 쓴다.
- 보조 에이전트에게는 최종 응답 언어와 인용 형식(파일:행)을 지시하고, 받은 내용을 직접 대조한 뒤 쓴다.
- **확인받은 결과물은 그날 올린다**(엔진 1.5.0): 사용자가 「좋아」 · 「확정」이라고 한 결과물은 그날 버전 관리에 커밋하고 **작업 브랜치**에 올린다(push). 보조 에이전트에게 준 「커밋 금지」는 「리더가 확인한 뒤 커밋한다」는 뜻이다 — 확인이 끝나면 리더가 커밋한다. 며칠 치 작업을 한 PC에만 두지 않는다. 기준 브랜치에 합치는 일은 프로젝트 규칙(병합 요청)대로 하되, 한 주에 한 번은 합쳐 다른 프로젝트가 교훈을 읽을 수 있게 한다.
  - 내용을 확인받은 것과 밖에 내보내도 된다고 확인받은 것은 다르다. 원격 저장소가 공개이거나 올리는 일이 곧 게시인 프로젝트에서는, 올려도 되는 범위를 사용자가 정해 둔 경우에만 올린다. 아니면 커밋까지만 하고 올릴지 묻는다.
- **세 번 되풀이된 실수는 도구로 막는다**: 같은 실수가 세 번 나오면 기록만 늘리지 말고(기록은 계속 적는다) 설정 · 검사 · 훅으로 막고, 막은 곳을 실수 기록의 그 행에 적는다. 훅 · 설정을 고치는 일은 사용자 확인을 받고 한다.
- **「준비까지」와 「실행」을 나눈다**: 되돌리기 어렵거나 밖으로 나가는 행동(실물 출력 · 파일을 한꺼번에 지우기 · 외부 공유 · 유료 생성 · 게시)은 준비를 마친 뒤 실행 전에 한 번 확인한다. 「알아서 끝까지」라는 말도 이 확인을 풀지 않는다.

## 10. 파일 구성

```
<skill>/  (엔진 — 누구에게나 같다)
├── SKILL.md                      이 문서
├── GUI-Structure.html            구조 편집기: 목차 → 질문 → 선택지(1·2·3부)의 이름·순서·추가·빼기·옮기기·보이는 조건·묶음 제목을 고치고 미리 보기, 편집 기록 JSON 내보내기(자리표시자 __TITLE__, __SPEC__)
├── demo_base.css                 선택지 예시의 공통 바탕(페이지가 예시 앞에 붙인다)
├── GUI-Interview.html            반응형 앱 엔진: 메뉴·리본·사이드 트리(접기·펼치기·선택 펼치기·검색, 예시 줄·방법 vN)·크게 보기·대시보드·저장소 열람·도움말 + 인터뷰·구성 확인·검토·승인 흐름(자리표시자 __TITLE__, __SPEC__)
├── scripts/
│   ├── store.py                  엔진·데이터·프로젝트 루트 찾기(모든 스크립트가 쓴다)
│   ├── init_store.py             starter → 데이터 폴더 만들기(덮어쓰지 않음)
│   ├── upgrade_store.py          데이터 폴더를 엔진의 새 구조로 올리기(기록은 지우지 않음, --check 로 확인만)
│   ├── demos.py                  선택지 예시 판 관리: list · show · add(실제로 만든 모습을 새 판으로)
│   ├── check_demos.js            예시 검사(조각 규칙·스크립트 문법·실행) + 한눈에 보기 페이지(--gallery)
│   ├── structure.py              보이는 조건 판정·숨은 답 빼기·구조 편집 기록 적용(페이지 JS와 같은 규칙)
│   ├── structure_edits.py        구조 편집 기록 모음: add · list · preview · apply --yes · reject
│   ├── store_write.py            preferences.json · choices.json 을 손 정렬 형식 그대로 고치기: entry-add · entry-set · choice-add · choice-set · fmt [--check] · selftest
│   ├── check_store.py            저장소 검증 + 요약 생성
│   ├── match.py                  차원 값 → 적용 항목
│   ├── build_interview.py        인터뷰·구성·검토·승인·구조 편집(--mode edit) 페이지 생성(게시용 --artifact, 레퍼런스로 채운 답 --prefill, 대화 추천 --recommend). 저장소와 반영 대기 구조 편집을 페이지 안에 넣는다
│   ├── recommend.py              대화 추천: listen(사전 인터뷰 듣기 모드) · check · suggest(지난 기록의 규칙으로 채우기) · record(추천과 최종 답의 차이) · correct(수정 요청, 가중치 5) · learn · stats · selftest
│   ├── answers_to_plan.py        답변 JSON → materials/00_제작계획.md 뼈대(준비 완료 점검표가 통과하지 못하면 멈춤)
│   ├── check_ready.py            준비 완료 점검표 검사(받은 자료 전부 · 하나하나(폴더 속 파일) · 자료마다 분석 노트 · 처음부터 끝까지(분량) · 새로움(sha256) · 리더가 직접 읽음 · 레퍼런스 대조표 · 위 문서 소주제 · 사용자 확인): init · add · index · template · selftest
│   ├── journal.py                작업 진화 일지 · 방법 카드(1.13.0): open · eval · correct · settle · drop · promote · list · check [--final] · cards · phrase(부정 꼴 찾기) · selftest
│   ├── (옆 폴더 project-board/)   프로젝트 현황판 도구(1.17.0) — 설치본에만 실린다. 원본 레포에서는 레포의 scripts/project-board/ 를 쓴다
│   ├── sayings.py                말씀 분류(1.16.0): 사용자 말씀을 네 칸(결과물에 · 지키기 · 우리끼리 · 따로)으로 나눠 보여 드리고 새는지 봄 — add · show · fix · kind · words · left · serve · check · reader · selftest. 화면은 프로젝트 현황판의 말씀 카드, 말씀이 올 때 알리는 훅은 sayings-hook.cjs
│   ├── isolated_writer.py        격리 집필(1.16.0): 상세 인터뷰 없는 글짓기를 잘게 나눠 격리 AI 에게 맡김 — init · check · brief · run · collect · receive · accept · status · selftest
│   ├── workpacks.py              작업 분할 장부(1.10.0): 요청 원문 → 작업 묶음 → 묶음별 지시문 · 작업별 정리본 · 빠짐 검사 — init · sync · adopt [--summaries · --prompts] · add · place · skip · set · topology · handoff [--ready] · summary · check [--final] · status · selftest
│   ├── check_interview.js        jsdom 검사(질문 유형·앱 셸·트리·예시·기본 양식·끌어 놓기·보이는 조건·제출 JSON)
│   ├── check_structure.js        jsdom 검사(구조 편집기 · JS/파이썬 적용 결과 대조 · 기록 모음 반영 · 반영 뒤 인터뷰 조건)
│   ├── check_env.py / check_env.ps1  환경 점검(Linux·macOS·클라우드 / Windows)
│   ├── four_team_state.py        4team1set 상태(PC마다 사용자 홈에 둠, 닫힌 전환 문법) — 1.11.0
│   ├── four_team_hook.py / four-team-hook.cjs  4team1set 훅(전환 · 켜짐 알림 · 역할별 쓰기 제한, 켜져 있으면 실패 시 막음) — 등록은 사용자 확인 뒤
│   ├── four_team_persona.py      역할별 페르소나 읽기(personas/)
│   ├── four_team_roles.py        세 역할 탭: start · status · recover · reconcile · resolve-pending · adopt · close
│   ├── hook_tool_names.json      두 훅이 함께 쓰는 도구 이름 표
│   ├── start_standard_worker.py  보통 속도 일꾼 열기(Claude · Codex, 남은 사용량으로 선택)
│   ├── launch_usage.py / usage_window_families.json  열 때마다 두 프로그램의 남은 사용량 읽기와 비교
│   ├── standard_evidence.py / standard_tier.py  보통 속도 시작 기록과 턴별 설정 검사
│   ├── archive_worker.py / archive-worker-hook.cjs  끝낼 때 대화와 결과를 위키에 보관한 뒤 완료 보고
│   ├── dispatch-speed-hook.cjs / standard-tier-hook.cjs  하위 에이전트 · 직접 시작 · 빠른 속도를 막는 훅
│   └── session_start.sh          SessionStart 훅(요약 주입, 막지 않음)
├── personas/                     역할별 페르소나: main-team · situation-team · meta-team · execution-team
├── templates/situation-description.md  상황 묘사 틀(다섯 절)
├── starter/four_team.example.json  4team1set 메인 경로 정책 예시(읽히지 않음 — 1.11.0)
└── starter/                      빈 저장소(기본 차원·질문 은행, 빈 취향·기록) — init_store.py가 복사한다. knowledge/demos(엔진 기본 선택지 예시)는 복사하지 않고 그대로 읽는다

<store>/  (데이터 — 사용자마다 다르다. 기본: <프로젝트>/.claude/ArtworkOffice-taste-loop-data/)
├── PROJECT.md                    프로젝트별 절차(규칙 파일·작업 폴더·파일 이름·단일 파일 명령·도구·커밋 형식)
├── dimensions.json               A층 차원·값·화면 묶음(목차) · 보이는 조건(when)
├── questions.json                B층 질문 은행(aspect·선택지·적용 조건), 검토 이유 칩, 3부 질문
├── preferences.json              B층 취향 항목 정본
├── env_tools.json                (있으면) 이 프로젝트의 필수 도구 — 환경 점검이 엔진 기본 목록에 더해 판정
├── workpacks.json                (있으면) 작업 분할의 기본값 — 요청 기록 자리(request_sources) · 역할 짜임(topology) · 나누는 수치(split_rules). 새 장부가 이 값을 쓴다
└── knowledge/
    ├── 00_취향_요약.md            check_store.py가 만든다(손으로 고치지 않는다)
    ├── 01_교훈_기록.md · 02_변경이력.md · 03_디자인_레퍼런스_서비스.md · 04_템플릿_목록.md · 05_실수_기록.md · 06_환경_점검_기준.md
    ├── methods.json               방법 카드(1.13.0 — 원하는 결과 · 도구 · 순서 · 확인 · 근거 원문 · version · history). journal.py promote 로만 더한다
    ├── 07_작업방법_요약.md         방법 카드의 되는 말만 모은 요약 — journal.py · check_store.py 가 만든다(손으로 고치지 않는다), 시작할 때 읽는다
    ├── choices.json               선택별 진화 기록(<aspect>|<option> → version·방법·점검·예시·배운 곳·이력)
    ├── recommend_log.json         대화 추천 기록(한 줄에 한 건 — recommend.py 로만 쓴다) · recommend_rules.json(배운 규칙 · 갈린 칸(단서 / 그때그때) · 적중률 · 바뀐 판단 history — learn 이 다시 만든다)
    ├── structure_edits.json       구조 편집 기록 모음(묶음마다 반영 대기·반영됨·반영 안 함 + 편집 목록). structure_edits.py 로만 고친다
    └── projects/<작업폴더>.json   프로젝트 기록(기본값 학습·승격 판단용)

<작업폴더>/materials/
├── 00_준비점검표.json(받은 자료가 있을 때) · 00_제작계획.md · 01_피드백_기록.md · 02_버전비교.md · 03_취향_업데이트_제안.md
├── 04_작업진화일지.json(평소와 다른 요청의 갈래 — journal.py 로만 고친다, 4-1)
├── 00_작업분할.json(작업 분할 장부 — workpacks.py 로만 고친다) · 작업별_정리/NN_<이름>.md · 00_작업별_목록.md · 작업지시문/<번호>_<이름>.md
└── 인터뷰/          00_대화요약.md·00_추천.json, 01_제작인터뷰.html·_답변.json(·_답변_레퍼런스.json), 00_레퍼런스_기준표.md·00_레퍼런스_채움.json, 02_구성확인…, 03_검토_v1…, 05_구조편집.html·.json, 레퍼런스보드_v1…
```
