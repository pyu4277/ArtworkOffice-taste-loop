#!/usr/bin/env python3
"""데이터 폴더(취향 저장소)를 엔진의 새 구조로 올린다 — 사용자 기록은 지우지 않는다.

사용법:
  python3 upgrade_store.py            지금 쓰는 데이터 폴더(store.py가 찾는 곳)를 올린다
  python3 upgrade_store.py --check    올려야 하는지만 알려 준다(종료 코드 1 = 올려야 함)
  python3 upgrade_store.py --to <폴더>  그 폴더를 올린다

1.11.0: 4team1set 메인 경로 예시 four_team.example.json 이 없으면 starter 에서 복사한다(four_team.json 은 만들지도 바꾸지도 않는다).
1.13.0: 방법 카드 knowledge/methods.json 이 없으면 starter 의 빈 카드 파일을 복사한다(있으면 그대로 — 작업 진화 일지 journal.py).

버전 기록(dimensions.json · questions.json 의 "version"):
  1 → 2 (2026-11-07, 사용자 요청)
    dimensions.json
      - 목차 S1 「자료 종류」 = 파일 형식 · PDF 변환본(HTML일 때) · 콘텐츠 형태 · 활용 목적. 모두 여러 개 선택
        · 파일 형식(새 질문 file_format): HTML · PPT(X) · DOC(X) · HWP(X) · Excel 기본 + MP4 · 음성 파일 · 기타
          여러 개 = 같은 내용을 확장자만 달리 동시에 만든다
        · PDF 변환본(새 질문 pdf_export): HTML을 골랐을 때만. HTML은 PDF 변환을 항상 지원, 다른 형식은 사용자가 직접
        · 콘텐츠 형태(옛 「자료 종류」 material_type), 활용 목적(옛 「목적·용도」 purpose): 선택지를 묶음 제목(group)으로 정리
      - 새 목차 SF 「화면·지면 규격」 = 방향(orientation) → 크기·비율(옛 format, 값을 새로 정리). 고른 파일 형식·방향에 맞는 크기만 보인다
      - 새 목차 SH 「HTML 화면 구성」(파일 형식에 HTML이 있을 때만) = 넘겨 보는 방식 → 화면 틀 → 목차(메뉴) 모양 → 넣을 기능
      - 목차 S4 「분야·언어·형식」 → 「분야·언어」(크기·비율은 SF로)
      - 전체 길이·분량: 고른 파일 형식·콘텐츠 형태에 맞는 단위만 보인다 / 생성 크레딧 한도: 생성을 허용했을 때만
    questions.json
      - P2.4.theme(바탕색): 콘텐츠 형태가 화면용이거나 파일 형식이 HTML이면 묻는다
      - P2.4.layout 질문 글 「화면 배치는?」 → 「장면 안 배치는?」(HTML 화면 틀 질문과 구분)
      - P4.1.method_slides·method_doc: 고른 파일 형식에 맞는 방법만 보인다
    knowledge/projects/*.json: 옛 format 값에서 file_format · orientation · format 을 채운다
  questions.json 2 → 3 (2026-11-09, 엔진 1.3.0, 사용자 요청)
    - P2.6 움직임 질문(세기 · 장식용 · 정지 화면): 파일 형식에 HTML · MP4 · 기타가 있을 때만 묻는다(PPT(X) · 문서만이면 숨김).
      옛 applies_when(콘텐츠 형태)은 when 으로 옮기고 파일 형식 조건을 더한다. MP4 · 기타에서도 묻는 것은 사용자 확인(2026-11-09: 영상에도 움직임이 있다 · 기타는 모름 → 물음)
    - P2.7 디자인 레퍼런스 질문 2개: 2부에서 뺀다(retired). 레퍼런스는 인터뷰 맨 앞 「레퍼런스 먼저」 화면에서 둘러보고 넣는다
      (GUI-Interview.html 1.3.0). 취향 항목은 그대로 남아 계획에 적용된다
  questions.json 3 → 4 (2026-11-09, 엔진 1.4.0, 사용자 결정 「숨기지 않음으로 되돌리기」)
    - P2.6 움직임 질문의 파일 형식 조건(v3)을 뺀다 — 파일 형식과 상관없이 묻는다. 콘텐츠 형태 조건은 v3 전처럼
      applies_when(답하지 않았으면 보여 줌)으로 되돌린다. 사용자가 구조 편집으로 따로 단 파일 형식 조건(MOTION_FF 와 다른 목록)은 그대로 둔다
  dimensions.json 2 → 3 · questions.json 4 → 5 (2026-11-21, 엔진 1.9.0, 사용자 요청 — 여러 개 고르기 인터록 · 개조식)
    - 여러 개 고르는 질문에 함께 못 고르는 선택지 규칙(DIM_LOCKS · ASP_LOCKS · PQ_LOCKS). 길이 · 전달 방식 · 문서 제작 방법은 여러 개로
      (문서 제작 방법의 취향 값은 문자열 → 목록). 출처 위치 · 화면 글에 짝 선택지. 말투에 개조식, 개조식 기호 층 질문을 새로
    - 규칙이 이미 있거나(사용자 구조 편집) 선택지가 모자라면 그 질문은 건드리지 않는다
  id 는 그대로 두므로(콘텐츠 형태 material_type 등) 취향 항목의 범위(scope)·질문 조건은 그대로 맞는다.
  dimensions.json 과 questions.json 은 버전을 따로 센다(LATEST_DIMS · LATEST_QS).
  파일을 바꾸면 knowledge/02_변경이력.md 에 한 줄 남긴다.
build_interview.py · check_store.py · structure_edits.py 는 옛 구조를 읽을 때 메모리에서 올려 쓴다(파일은 안 바꿈).
"""
import copy
import json
import pathlib
import sys

sys.dont_write_bytecode = True  # 설치 폴더(플러그인 캐시)에 __pycache__ 를 만들지 않는다
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

LATEST_DIMS = 4
LATEST_QS = 5
LATEST = LATEST_DIMS  # 옛 이름(dimensions.json 기준) — 밖에서 쓰던 코드를 위해 남긴다
MOTION_FF = ['html', 'mp4', 'other']  # 움직임이 있는 파일 형식(HTML · 영상) + 기타(모름 → 물음). MP4 · 기타는 사용자 확인 2026-11-09
NOTES = {  # 올린 버전마다 변경이력 한 줄에 적을 말
    ('dimensions.json', 2): '구조 v2: 1부 「자료 종류」(파일 형식 · PDF 변환본 · 콘텐츠 형태 · 활용 목적) · 「화면·지면 규격」 · 「HTML 화면 구성」',
    ('questions.json', 2): '질문 은행 v2: P2.4 바탕색은 HTML이면 묻고, P4.1 제작 방법 선택지에 파일 형식 조건',
    ('questions.json', 3): '질문 은행 v3(엔진 1.3.0): P2.6 움직임 질문은 파일 형식에 HTML · MP4 · 기타가 있을 때만(MP4 · 기타는 사용자 확인) · '
                           'P2.7 레퍼런스 질문 2개는 2부에서 뺌 — 인터뷰 맨 앞 「레퍼런스 먼저」 화면으로 옮김(취향 항목은 그대로)',
    ('questions.json', 4): '질문 은행 v4(엔진 1.4.0): P2.6 움직임 질문의 파일 형식 조건을 뺌 — 파일 형식과 상관없이 묻는다(사용자 결정 2026-11-09 「숨기지 않음으로 되돌리기」)',
    ('dimensions.json', 3): '구조 v3(엔진 1.9.0): 여러 개 고르기 인터록 — 함께 못 고르는 선택지(없음 · 알아서는 혼자, 생성 허용 셋 중 하나 등), '
                            '방향 · 크기는 그 질문이 적용되는 파일 형식이 하나면 하나만, 길이는 자료 종류(영상 · 발표 · 문서)마다 하나씩',
    ('dimensions.json', 4): '구조 v4(엔진 1.14.0): 1부 「HTML 화면 구성」에 편집 화면 질문 둘 — 「편집 화면(편집 양식)」 '
                            '(편집 화면 넣기 · 발표용 화면만 · 보통 HTML) · 「편집 화면에 넣을 기능」(정보 항목 · 고른 항목 꾸미기 · 나타나는 효과 · 용어 풀이 · 발표용 최종 변환) — '
                            '고르면 발표자료 양식 키트(ArtworkOffice-deck-kit)로 만든다',
    ('questions.json', 5): '질문 은행 v5(엔진 1.9.0): 인터록(교육 장치 · 사람 표시 · 금지 목록의 「없음」 혼자, 전달 방식 여러 개 · 「모두」 혼자), '
                           '문서 제작 방법 여러 개(형식마다), 출처 「각주 + 끝에 참고문헌」 · 화면 글 「키워드 + 하단 자막」 짝 선택지, '
                           '말투에 개조식 · 개조식 기호 층 질문(P1.2.outline_marks)',
}
# ---------- 1.9.0 (2026-11-21): 여러 개 고르기 인터록 · 개조식 (사용자 2026-11-21 — 문항별 분석) ----------
# 질문 정의의 칸: 선택지 solo:true(그것만 혼자) · 선택지 excludes:[id…](서로 막음) · 질문 one_of:[[id…]…](묶음 안에서 하나만)
# · 차원 one_unless_many:'<차원 id>'(그 차원에서 이 질문이 적용되는 값을 하나만 골랐으면 이 질문도 하나만). 앱 GUI-Interview.html lockClash · 검사 check_store.py
LOCK_SRC = '사용자 2026-11-21(다중 선택 인터록 — 문항별 분석)'
DIM_LOCKS = {
    'audience_needs': {'solo': ['none']},
    'orientation': {'one_unless_many': 'file_format'},
    'format': {'one_unless_many': 'file_format'},
    'sources': {'one_of': [['gen_full', 'gen_staging', 'gen_none']],
                'excludes': {'none': ['user_docs', 'user_photos', 'user_cad', 'user_video', 'user_data']}},
    'series': {'one_of': [['single', 'part', 'new_series']]},
    'other_agents': {'solo': ['none']},  # 「알아서」는 혼자가 아님 — 지난 프로젝트 기록에 codex + auto(교차 검토 R01 클로드 6)
    'frame': {'solo': ['none']},
    'html_features': {'solo': ['none']},
    'length': {'to_multi': True,
               'one_of': [['v_1', 'v_3', 'v_10', 'v_30', 'v_30p'], ['t_15', 't_50', 't_120', 't_day'],
                          ['doc_1', 'doc_5', 'doc_20', 'doc_50', 'doc_50p']],
               'desc': '자료 종류(영상·음성 / 발표·수업 / 문서)마다 하나씩 고른다 — 같은 묶음에서는 하나만. 챕터별 시간 배분은 인터뷰 뒤에 계산해 제안한다.'},
}
ASP_LOCKS = {
    'P1.4.ai_phrasing': {'solo': ['none']},
    'P4.3.people_display': {'solo': ['none']},
    'P4.4.edu_devices': {'solo': ['none']},
    'P4.1.method_doc': {'to_multi': True},  # 형식마다 방법이 하나(선택지마다 파일 형식 조건) — 형식을 여럿 고르면 방법도 여럿
}
TO_MULTI_ASPECTS = ('P4.1.method_doc',)  # 취향 값(문자열)을 목록으로 바꿔 줄 항목
PQ_LOCKS = {'delivery': {'to_multi': True, 'solo': ['all'], 'text': '결과물 전달 방식 (여러 개)'}}
ASP_ADD_OPTS = {
    'P1.5.source_position': [('footnote', {'id': 'footnote_end', 'label': '각주 + 끝에 참고문헌 모음', 'source': LOCK_SRC})],
    'P2.5.on_screen_text': [('keywords', {'id': 'keywords_caption', 'label': '키워드 + 하단 자막 한 줄', 'source': LOCK_SRC})],
    'P1.1.formality': [('plain', {'id': 'outline', 'label': '개조식 (~ 발생 · ~ 설치 · ~함 · ~됨, 끝 마침표 없음)',
                                  'source': 'Generic report-writing formality option'})],
}
OUTLINE_MARKS = {
    'id': 'P1.2.outline_marks', 'sub': 'P1.2', 'type': 'single', 'text': '개조식 기호 층은? (글 양식 · 말투가 개조식이 아니면 「해당 없음」)',
    'source': '사용자 2026-11-21(개조식 진화) · 개조식 규칙 · 보고서 문체 기준표(공개 보고서 20편)',
    # 문서 · 발표 형식일 때만 묻는다(답하지 않았으면 보여 줌) — 대화형 영상 등에 묻지 않게(교차 검토 R02 클로드 2)
    'applies_when': {'file_format': ['docx', 'hwpx', 'pptx', 'html', 'other']},
    'options': [
        {'id': 'ox_dash', 'label': 'o / - 두 층 (IITP 사업계획서 발표자료)'},
        {'id': 'report4', 'label': '제목 → ○ → - → ⦁ (결과 보고서 네 층)'},
        {'id': 'gov', 'label': '□ → ○ → - → · (공문서 · 사업계획서)', 'source': '추론 — 공공기관 보고서 관례'},
        {'id': 'numbered', 'label': '1. → 가. → 1) → 가) (번호 체계)', 'source': '추론'},
        {'id': 'template', 'label': '받은 양식의 기호 그대로'},
        {'id': 'none', 'label': '해당 없음 (개조식을 쓰지 않음)'},
    ],
}
# 질문끼리 함께 못 고르는 답(인터록은 한 질문 안 — 이것은 두 질문 사이). 앱 · check_store · answers_to_plan 이 알린다(막지는 않음)
CROSS_LOCKS = [
    {'id': 'outline_vs_form', 'a': {'P1.1.formality': ['outline']}, 'b': {'P1.2.form': ['sentence', 'narrative', 'story', 'dialogue']},
     'note': '말투를 개조식으로 고르면 글 양식도 개조식(또는 자료마다 다른 꼴)이어야 함 — 한 문서 한 꼴'},
    {'id': 'form_vs_formality', 'a': {'P1.2.form': ['outline']}, 'b': {'P1.1.formality': ['polite_written', 'polite_spoken', 'slogan', 'plain', 'mixed']},
     'note': '글 양식이 개조식이면 끝맺음도 개조식(~ 발생 · ~함 · ~됨) — 「~합니다 · ~한다」로 끝나는 개조식은 쓰지 않음'},
    {'id': 'marks_without_outline', 'a': {'P1.2.outline_marks': ['ox_dash', 'report4', 'gov', 'numbered', 'template']},
     'b': {'P1.1.formality': ['polite_written', 'polite_spoken', 'slogan', 'plain', 'mixed'], 'P1.2.form': ['sentence', 'narrative', 'story', 'dialogue']},
     'note': '개조식 기호 층을 골랐는데 말투 · 글 양식이 모두 개조식이 아님 — 개조식을 쓰지 않으면 기호 층은 「해당 없음」'},
]
RELABEL = {  # (질문, 선택지): (옛 이름, 새 이름) — 옛 이름 그대로일 때만 바꾼다(사용자가 고친 이름은 둠)
    ('P1.2.form', 'mixed'): ('혼합', '혼합 (자료마다 다른 꼴 — 한 자료 안에서는 하나)'),
    ('format', 'mobile'): ('휴대폰 폭 우선 (세로로 내려 읽기)', '휴대폰 폭 우선 반응형 (세로로 내려 읽기)'),
}
INF = '추론'
TODAY_SRC = '사용자 2026-11-07'
ALL_VISUAL = ['html', 'pptx', 'docx', 'hwpx', 'xlsx', 'mp4', 'other']
VIDEO = ['video_explainer', 'video_promo', 'video_tutorial', 'video_lecture']
DOCS = ['textbook', 'teacher_guide', 'workbook', 'worksheet', 'quiz', 'handout', 'report_summary', 'report_result', 'proposal', 'poster', 'script']

FILE_FORMAT = {
    'id': 'file_format', 'name': '파일 형식', 'type': 'multi',
    'desc': '만들 파일의 형식. 여러 개를 고르면 같은 내용을 확장자만 달리 동시에 만든다. HTML은 언제든 PDF로도 바꿀 수 있다(아래 「PDF 변환본」).',
    'source': f'{TODAY_SRC}(HTML·PPT(X)·DOC(X)·HWP(X)·Excel 기본 탑재)',
    'values': [
        {'id': 'html', 'label': 'HTML (웹·단일 파일)'},
        {'id': 'pptx', 'label': 'PPT(X) (파워포인트)'},
        {'id': 'docx', 'label': 'DOC(X) (워드)'},
        {'id': 'hwpx', 'label': 'HWP(X) (한글)'},
        {'id': 'xlsx', 'label': 'Excel (XLSX)'},
        {'id': 'mp4', 'label': 'MP4 (영상)', 'source': '기존 프로젝트 산출물(전시 영상)'},
        {'id': 'audio', 'label': '음성 파일 (MP3·WAV)', 'source': '추론(콘텐츠 형태 「음성」에 맞춤)'},
        {'id': 'other', 'label': '기타 (직접 입력)', 'free': True},
    ],
}
PDF_EXPORT = {
    'id': 'pdf_export', 'name': 'PDF 변환본 (HTML)', 'type': 'single', 'when': {'file_format': ['html']},
    'desc': 'HTML 자료는 언제나 PDF로 바꿀 수 있다(장면마다 한 쪽, 다 그려진 모습 + 자막). 이번에 PDF도 함께 만들지 고른다. 다른 형식은 그 프로그램에서 직접 PDF로 저장한다.',
    'source': f'{TODAY_SRC}(HTML만 PDF 변환을 항상 지원, 나머지는 사용자가 프로그램에서 직접 변환)',
    'values': [
        {'id': 'with', 'label': '이번에 PDF 변환본도 함께 만든다'},
        {'id': 'later', 'label': '필요할 때 변환한다 (바꿀 수 있게만 만든다)'},
    ],
}
MATERIAL_GROUP = {'slides': '발표', **{k: '영상' for k in VIDEO},
                  **{k: '교재·학습지' for k in ('textbook', 'teacher_guide', 'workbook', 'worksheet', 'quiz', 'handout')},
                  **{k: '보고·기획 문서' for k in ('report_summary', 'report_result', 'proposal')},
                  **{k: '그 밖의 형태' for k in ('poster', 'script', 'audio', 'interactive', 'other')}}
PURPOSE_ORDER = [('concept', '수업·학습'), ('lab', '수업·학습'), ('review', '수업·학습'), ('exam', '수업·학습'), ('selfstudy', '수업·학습'), ('teacher', '수업·학습'),
                 ('judged', '평가·보고'), ('report', '평가·보고'), ('persuade', '평가·보고'),
                 ('exhibit', '홍보·안내'), ('notice', '홍보·안내'), ('other', '기타')]
ORIENTATION = {
    'id': 'orientation', 'name': '방향', 'type': 'multi', 'when': {'file_format': ALL_VISUAL},
    'desc': '가로로 만들지 세로로 만들지. 파일 형식이 여러 개면 형식마다 다를 수 있어 여러 개 고를 수 있다(예: HTML 가로 + 한글 문서 세로).',
    'source': TODAY_SRC,
    'values': [
        {'id': 'landscape', 'label': '가로'},
        {'id': 'portrait', 'label': '세로'},
        {'id': 'responsive', 'label': '화면에 맞춤 (반응형 웹)', 'when': {'file_format': ['html']}, 'source': INF},
    ],
}
SIZE_VALUES = [
    {'id': 'w169', 'label': '16:9 와이드 (1920×1080)', 'when': {'orientation': ['landscape'], 'file_format': ['html', 'pptx', 'mp4']}, 'source': '기존 프로젝트(발표자료 HTML·영상)'},
    {'id': 'w43', 'label': '4:3 (표준 슬라이드)', 'when': {'orientation': ['landscape'], 'file_format': ['html', 'pptx']}, 'source': INF},
    {'id': 'v916', 'label': '9:16 세로 (1080×1920)', 'when': {'orientation': ['portrait'], 'file_format': ['html', 'mp4']}, 'source': '기존 프로젝트(전시 세로 영상)'},
    {'id': 'a4p', 'label': 'A4 세로 (210×297mm)', 'when': {'orientation': ['portrait'], 'file_format': ['docx', 'hwpx', 'xlsx', 'pptx']}, 'source': INF},
    {'id': 'a4l', 'label': 'A4 가로 (297×210mm)', 'when': {'orientation': ['landscape'], 'file_format': ['docx', 'hwpx', 'xlsx', 'pptx']}, 'source': INF},
    {'id': 'a3', 'label': 'A3 (포스터·판넬)', 'when': {'file_format': ['pptx', 'docx', 'hwpx']}, 'source': '추론(옛 「인쇄 (A4·A3)」에서 나눔)'},
    {'id': 'fluid', 'label': '창 크기에 맞춤 (반응형)', 'when': {'orientation': ['responsive'], 'file_format': ['html']}, 'source': INF},
    {'id': 'mobile', 'label': '휴대폰 폭 우선 (세로로 내려 읽기)', 'when': {'orientation': ['portrait', 'responsive'], 'file_format': ['html']}, 'source': INF},
    {'id': 'other', 'label': '기타 (직접 입력)', 'free': True},
]
SH_DIMS = [
    {'id': 'view_mode', 'name': '넘겨 보는 방식', 'type': 'single',
     'desc': '내용을 어떤 흐름으로 보게 할지. 화면 틀·목차 모양은 이 답에 따라 묻는다.',
     'source': f'{TODAY_SRC}(한 페이지 스크롤 / 메뉴·사이드바가 있는 구성), 나머지 추론',
     'values': [
         {'id': 'scenes', 'label': '장면 자동 재생 (영상처럼 흐름 · 재생/이전/다음)', 'source': '기존 발표 형식'},
         {'id': 'slide', 'label': '한 장씩 넘김 (클릭·화살표)', 'source': INF},
         {'id': 'scroll', 'label': '한 페이지 스크롤 (위에서 아래로 읽기)'},
         {'id': 'snap', 'label': '한 화면씩 끊어 내리기', 'source': INF},
         {'id': 'app', 'label': '메뉴로 여러 화면 오가기 (앱형)'},
         {'id': 'dashboard', 'label': '한 화면에 카드 모음 (대시보드)', 'source': INF},
         {'id': 'other', 'label': '기타 (직접 입력)', 'free': True},
     ]},
    {'id': 'frame', 'name': '화면 틀', 'type': 'multi', 'when': {'view_mode': ['slide', 'scroll', 'snap', 'app', 'dashboard', 'other']},
     'desc': '본문 둘레에 고정해 둘 요소. 여러 개 고를 수 있다. 장면 자동 재생은 틀(재생 막대·자막)이 정해져 있어 묻지 않는다.',
     'source': f'{TODAY_SRC}(메뉴바·사이드바 왼쪽/오른쪽·리본메뉴), 나머지 추론',
     'values': [
         {'id': 'none', 'label': '틀 없음 (본문만)', 'source': INF},
         {'id': 'top', 'label': '위쪽 메뉴 줄'},
         {'id': 'ribbon', 'label': '리본 (도구 단추 모음)'},
         {'id': 'left', 'label': '왼쪽 사이드바'},
         {'id': 'right', 'label': '오른쪽 사이드바'},
         {'id': 'bottom', 'label': '아래 조작 막대 (이전·다음)', 'source': INF},
         {'id': 'other', 'label': '기타 (직접 입력)', 'free': True},
     ]},
    {'id': 'nav', 'name': '목차(메뉴) 모양', 'type': 'single', 'when': [{'frame': ['top', 'ribbon', 'left', 'right']}, {'view_mode': ['app']}],
     'desc': '목차·메뉴를 어떤 모양으로 보여 줄지. 메뉴가 없는 구성이면 묻지 않는다.',
     'source': f'{TODAY_SRC}(트리·목록·나열), 나머지 추론',
     'values': [
         {'id': 'tree', 'label': '접고 펴는 트리 (큰 묶음 → 작은 항목)'},
         {'id': 'list', 'label': '목록 (차례대로 한 줄씩)'},
         {'id': 'tabs', 'label': '탭 (가로로 늘어놓은 단추)'},
         {'id': 'steps', 'label': '단계 표시 (1 → 2 → 3)', 'source': INF},
         {'id': 'floating', 'label': '필요할 때 여는 목차 (떠 있는 단추)', 'source': INF},
         {'id': 'other', 'label': '기타 (직접 입력)', 'free': True},
     ]},
    {'id': 'html_features', 'name': '넣을 기능', 'type': 'multi',
     'desc': '화면에 더 넣을 기능. 장면 자동 재생은 재생·이전/다음·진행 막대·자막·키보드 조작이 기본으로 들어간다. 퀴즈 같은 교육 장치는 2부 P4.4에서 고른다.',
     'source': f'{TODAY_SRC}(에셋 등등 — 「등등」 규칙으로 추론해 채움)',
     'values': [
         {'id': 'progress', 'label': '진행 막대', 'group': '위치 알기', 'when': {'view_mode': ['slide', 'scroll', 'snap', 'app', 'dashboard', 'other']}, 'source': '기존 발표·인터뷰 페이지'},
         {'id': 'pagenum', 'label': '쪽(장면) 번호', 'group': '위치 알기', 'source': INF},
         {'id': 'toc_jump', 'label': '목차로 바로 가기', 'group': '위치 알기', 'source': INF},
         {'id': 'search', 'label': '검색', 'group': '읽기 돕기', 'source': '기존 인터뷰 페이지'},
         {'id': 'fold', 'label': '접기·펼치기', 'group': '읽기 돕기', 'source': '기존 인터뷰 페이지'},
         {'id': 'tooltip', 'label': '용어 풀이 말풍선', 'group': '읽기 돕기', 'source': INF},
         {'id': 'fontsize', 'label': '글자 크기 조절', 'group': '읽기 돕기', 'source': INF},
         {'id': 'theme_toggle', 'label': '밝게·어둡게 바꾸기 단추', 'group': '읽기 돕기', 'source': INF},
         {'id': 'timer', 'label': '타이머', 'group': '발표 돕기', 'source': INF},
         {'id': 'pen', 'label': '판서 펜', 'group': '발표 돕기', 'source': INF},
         {'id': 'fullscreen', 'label': '전체 화면 단추', 'group': '발표 돕기', 'source': INF},
         {'id': 'print_btn', 'label': '인쇄·PDF 저장 단추', 'group': '저장·공유', 'source': INF},
         {'id': 'none', 'label': '더 넣지 않음', 'group': '저장·공유'},
         {'id': 'other', 'label': '기타 (직접 입력)', 'free': True, 'group': '저장·공유'},
     ]},
]
LENGTH_WHEN = {
    'v': [{'file_format': ['mp4', 'audio']}, {'material_type': VIDEO + ['audio']}],
    't': [{'material_type': ['slides']}, {'file_format': ['pptx']}, {'purpose': ['judged']}],
    'doc': [{'file_format': ['docx', 'hwpx', 'xlsx']}, {'material_type': DOCS}],
}
# 옛 format 값 → (file_format, orientation, format)
OLD_FORMAT = {'html169': ('html', 'landscape', 'w169'), 'mp4_169': ('mp4', 'landscape', 'w169'), 'mp4_916': ('mp4', 'portrait', 'v916'),
              'pdf': (None, None, None), 'hwpx': ('hwpx', None, None), 'docx': ('docx', None, None), 'pptx': ('pptx', None, None),
              'audio_file': ('audio', None, None), 'print_a4': (None, None, None)}
NEW_SIZE_IDS = {v['id'] for v in SIZE_VALUES}


def _by(lst):
    return {x['id']: x for x in lst}


def migrate_dims(dims):
    """dimensions.json 내용을 최신 구조로(한 단계씩). 바뀌었으면 (새 내용, True)."""
    d = copy.deepcopy(dims)
    v = int(d.get('version', 1))
    if v >= LATEST_DIMS:
        return d, False
    if v < 2:
        d, _ = _dims_1_to_2(d)
    if v < 3:
        _dims_2_to_3(d)
    _dims_3_to_4(d)
    d['version'] = LATEST_DIMS
    return d, True


def _apply_lock(x, rule, opt_key):
    """인터록 규칙 하나를 질문에 넣는다 — 선택지가 다 있을 때만, 이미 규칙이 있으면(사용자가 구조 편집으로 바꿨을 수 있음) 그대로."""
    opts = x.get(opt_key) or []
    ids = {o.get('id') for o in opts}
    if set(rule) <= {'solo'}:  # 「혼자만」 규칙만이면 있는 선택지에만(예: 옛 저장소에 「알아서」가 없으면 「없음」만)
        rule = {'solo': [i for i in rule['solo'] if i in ids]}
        if not rule['solo']:
            return
    need =set(rule.get('solo', [])) | {i for g in rule.get('one_of', []) for i in g} | set(rule.get('excludes', {}))
    need |= {i for v in rule.get('excludes', {}).values() for i in v}
    if not need <= ids or x.get('lock_source') or 'one_of' in x or 'one_unless_many' in x or any('solo' in o or 'excludes' in o for o in opts):
        return
    if rule.get('to_multi'):
        x['type'] = 'multi'
    if x.get('type') != 'multi':
        return
    for o in opts:
        if o['id'] in rule.get('solo', []):
            o['solo'] = True
        if o['id'] in rule.get('excludes', {}):
            o['excludes'] = list(rule['excludes'][o['id']])
    for k in ('one_of', 'one_unless_many', 'desc', 'text'):
        if k in rule:
            x[k] = copy.deepcopy(rule[k])
    x['lock_source'] = LOCK_SRC


EDITOR_SRC = '사용자 2026-12-10(지난 발표자료에서 만든 편집 양식을 상세 인터뷰에서 넣을지 고르게)'
EDITOR_DIMS = [
    {'id': 'html_editor', 'name': '편집 화면(편집 양식)', 'type': 'single', 'source': EDITOR_SRC,
     'desc': '만든 HTML 을 브라우저에서 바로 고치는 편집 화면을 함께 넣을지. 넣으면 발표자료 양식 키트(ArtworkOffice-deck-kit)의 화면 틀로 만들고, '
             '다 고친 뒤 「발표용 최종 변환」으로 발표용 파일을 만든다.',
     'values': [
         {'id': 'editor', 'label': '편집 화면 넣기 (양옆 사이드바 · 글 상자 바로 고치기 · 정보 항목과 CI · 발표용 최종 변환)'},
         {'id': 'present_only', 'label': '발표용 화면만 (발표 보기 · 전체 화면 · PDF 인쇄 · 특수효과 없이 넘기기)', 'source': INF},
         {'id': 'plain', 'label': '보통 HTML (읽기 화면만)', 'source': INF},
         {'id': 'other', 'label': '기타 (직접 입력)', 'free': True},
     ]},
    {'id': 'html_editor_mods', 'name': '편집 화면에 넣을 기능', 'type': 'multi', 'source': EDITOR_SRC, 'when': {'html_editor': ['editor']},
     'desc': '편집 화면의 모듈. 고른 것만 넣는다(조립 build_deck.py --mods). 화면 틀(쪽 목록 · 설정 항목 나무 · 값 패널 · 색 묶음 · 글꼴 · Ctrl+Z)은 늘 들어간다.',
     'values': [
         {'id': 'info', 'label': '정보 항목 (기관명 · 발표자 소속 · 발표일 · 청중 대상 · 분야를 글 · CI 로 켜고 끄기)'},
         {'id': 'pick', 'label': '고른 항목 꾸미기 (눌러서 옮기기 · 그 항목만 글자색 · 글꼴 · 크기 · 줄 수 · 글 고치기)'},
         {'id': 'anim', 'label': '나타나는 효과 (시간에 따라 은은하게 차례로)'},
         {'id': 'term', 'label': '용어 풀이 (낱말에 풀이 말풍선)'},
         {'id': 'present', 'label': '발표용 최종 변환 단추 (지금 값을 담은 발표용 파일 내려받기)'},
         {'id': 'all', 'label': '모두', 'solo': True},
     ]},
]


def _dims_3_to_4(d):
    """1부 「HTML 화면 구성」에 편집 화면 질문 둘을 html_features 뒤에 더한다(이미 있으면 그대로)."""
    dims = d.setdefault('dimensions', [])
    at = next((i + 1 for i, x in enumerate(dims) if x.get('id') == 'html_features'), len(dims))
    for x in EDITOR_DIMS:  # 이미 있는 것을 만나면 그 다음 자리부터 — 부모 질문(html_editor) 뒤에 하위 질문이 온다
        pos = next((i for i, y in enumerate(dims) if y.get('id') == x['id']), None)
        if pos is None:
            dims.insert(at, copy.deepcopy(x))
            at += 1
        else:
            at = max(at, pos + 1)
    scr = d.setdefault('screens', [])
    sh = next((s_ for s_ in scr if s_.get('id') == 'SH'), None)
    if sh is None:  # 화면 묶음이 없으면 만든다(질문만 있고 화면에 안 걸리는 일이 없게)
        sh = {'id': 'SH', 'title': 'HTML 화면 구성', 'when': {'file_format': ['html']},
              'dimensions': [k for k in ('view_mode', 'frame', 'nav', 'html_features') if any(y.get('id') == k for y in dims)]}
        ids_ = [s_.get('id') for s_ in scr]
        scr.insert(ids_.index('SF') + 1 if 'SF' in ids_ else len(scr), sh)
    ids = sh.setdefault('dimensions', [])
    pos = ids.index('html_features') + 1 if 'html_features' in ids else len(ids)
    for x in EDITOR_DIMS:
        if x['id'] in ids:
            pos = max(pos, ids.index(x['id']) + 1)
        else:
            ids.insert(pos, x['id'])
            pos += 1


def _dims_2_to_3(d):
    for x in d.get('dimensions', []):
        if x.get('id') in DIM_LOCKS:
            _apply_lock(x, DIM_LOCKS[x['id']], 'values')
        for o in x.get('values', []):
            old, new = RELABEL.get((x.get('id'), o.get('id')), (None, None))
            if old and o.get('label') == old:
                o['label'] = new


def _qs_4_to_5(q):
    asp = q.setdefault('aspects', [])
    A = _by(asp)
    for aid, rule in ASP_LOCKS.items():
        if aid in A:
            _apply_lock(A[aid], rule, 'options')
    P = _by(q.get('project_questions', []))
    for pid, rule in PQ_LOCKS.items():
        if pid in P:
            _apply_lock(P[pid], rule, 'options')
    for aid, opts in ASP_ADD_OPTS.items():  # 함께 필요한 짝은 한 개 고르기에 짝 선택지로(취향 값이 문자열로 그대로 맞는다)
        a = A.get(aid)
        if a and a.get('type') == 'single':
            have = {o.get('id') for o in a.get('options', [])}
            for after, o in opts:
                if o['id'] not in have:
                    i = next((k + 1 for k, y in enumerate(a['options']) if y.get('id') == after), len(a['options']))
                    a['options'].insert(i, copy.deepcopy(o))
    f = A.get('P1.1.formality')
    if f:
        for o in f.get('options', []):
            if o.get('id') == 'slogan' and o.get('label') == '구호체·명사 끝맺음 (느낌표, 대구·반전)':
                o['label'] = '구호체 (느낌표 · 대구 · 반전 — 홍보 헤드카피)'
    for (qid, oid), (old, new) in RELABEL.items():
        for o in (A.get(qid) or {}).get('options', []):
            if o.get('id') == oid and o.get('label') == old:
                o['label'] = new
    if 'cross_locks' not in q:
        q['cross_locks'] = copy.deepcopy(CROSS_LOCKS)
    if 'P1.2.outline_marks' not in A and 'P1.2.form' in A:
        i = next(k for k, a in enumerate(asp) if a.get('id') == 'P1.2.form') + 1
        asp.insert(i, copy.deepcopy(OUTLINE_MARKS))


def _dims_1_to_2(dims):
    d = copy.deepcopy(dims)
    if int(d.get('version', 1)) >= 2:
        return d, False
    D = d.setdefault('dimensions', [])
    by = _by(D)
    out = []
    for x in D:
        i = x['id']
        if i == 'material_type':
            if 'file_format' not in by:
                out.append(copy.deepcopy(FILE_FORMAT))
            if 'pdf_export' not in by:
                out.append(copy.deepcopy(PDF_EXPORT))
            x['name'] = '콘텐츠 형태'
            x['type'] = 'multi'
            x['desc'] = '무엇을 담은 결과물인가. 여러 개를 고를 수 있다(예: 발표자료 + 요약 카드).'
            for v in x.get('values', []):
                if v['id'] == 'slides' and '모션그래픽 HTML' in v.get('label', ''):
                    v['label'] = '발표자료 (강의·발표용)'
                if v['id'] in MATERIAL_GROUP:
                    v['group'] = MATERIAL_GROUP[v['id']]
            order = {k: n for n, k in enumerate(MATERIAL_GROUP)}
            x['values'].sort(key=lambda v: order.get(v['id'], len(order)))
        elif i == 'purpose':
            x['name'] = '활용 목적'
            vb = _by(x.get('values', []))
            vals = []
            for vid, g in PURPOSE_ORDER:
                if vid in vb:
                    vb[vid]['group'] = g
                    vals.append(vb.pop(vid))
            x['values'] = vals + list(vb.values())
        elif i == 'format':
            if 'orientation' not in by:
                out.append(copy.deepcopy(ORIENTATION))
            x['name'] = '크기·비율'
            x['type'] = 'multi'
            x['when'] = {'file_format': ALL_VISUAL}
            x['desc'] = '고른 파일 형식과 방향에 맞는 크기만 보인다. 형식이 여러 개면 형식마다 하나씩 고른다.'
            x['source'] = f'{TODAY_SRC}(가로·세로·크기), 값은 기존 프로젝트 + 추론'
            x['values'] = copy.deepcopy(SIZE_VALUES)
        elif i == 'length':
            for v in x.get('values', []):
                k = v['id'].split('_')[0]
                if k in LENGTH_WHEN:
                    v['when'] = copy.deepcopy(LENGTH_WHEN[k])
                if k == 'v' and v.get('label', '').startswith('영상 '):
                    v['label'] = '영상·음성 ' + v['label'][3:]
                    v['group'] = '영상·음성'
        elif i == 'credits':
            x['when'] = {'sources': ['gen_full', 'gen_staging']}
        elif i == 'pdf_export' and x.get('ask_when'):
            x.pop('ask_when', None); x.pop('ask_strict', None); x['when'] = {'file_format': ['html']}
        out.append(x)
    for sd in SH_DIMS:
        if sd['id'] not in by:
            out.append(copy.deepcopy(sd))
    d['dimensions'] = out
    scr = d.setdefault('screens', [])
    for s in scr:
        dd = [k for k in s.get('dimensions', []) if k not in ('file_format', 'pdf_export', 'orientation', 'format') and k not in [x['id'] for x in SH_DIMS]]
        if s.get('id') == 'S1':
            s['title'] = '자료 종류'
            rest = [k for k in dd if k not in ('material_type', 'purpose')]
            s['dimensions'] = ['file_format', 'pdf_export', 'material_type', 'purpose'] + rest
        else:
            s['dimensions'] = dd
        if s.get('id') == 'S4' and s.get('title') == '분야·언어·형식':
            s['title'] = '분야·언어'
    ids = [s['id'] for s in scr]
    pos = ids.index('S1') + 1 if 'S1' in ids else 0
    if 'SF' not in ids:
        scr.insert(pos, {'id': 'SF', 'title': '화면·지면 규격', 'dimensions': ['orientation', 'format']})
    if 'SH' not in ids:
        scr.insert(pos + 1, {'id': 'SH', 'title': 'HTML 화면 구성', 'when': {'file_format': ['html']}, 'dimensions': [x['id'] for x in SH_DIMS]})
    d['version'] = 2
    return d, True


def migrate_qs(qs):
    """questions.json 내용을 최신 구조로(한 단계씩). 바뀌었으면 (새 내용, True)."""
    q = copy.deepcopy(qs)
    v = int(q.get('version', 1))
    if v >= LATEST_QS:
        return q, False
    if v < 2:
        _qs_1_to_2(q)
    if v < 3:
        _qs_2_to_3(q)
    if v < 4:
        _qs_3_to_4(q)
    if v < 5:
        _qs_4_to_5(q)
    q['version'] = LATEST_QS
    return q, True


def _with_ff(cond):
    """보이는 조건에 「파일 형식 ∈ MOTION_FF」를 더한다(이미 파일 형식 조건이 있으면 그대로)."""
    if isinstance(cond, list):
        return [_with_ff(c) for c in cond] if cond else [{'file_format': list(MOTION_FF)}]
    c = dict(cond or {})
    c.setdefault('file_format', list(MOTION_FF))
    return c


def _without_ff(cond):
    """v3 이 더한 「파일 형식 ∈ MOTION_FF」만 뺀다. 남은 조건이 없으면 None."""
    if isinstance(cond, list):
        out = [c for c in (_without_ff(x) for x in cond) if c]
        return out or None
    c = dict(cond or {})
    if sorted(c.get('file_format') or []) == sorted(MOTION_FF):
        c.pop('file_format')
    return c or None


def _qs_3_to_4(q):
    for a in q.get('aspects', []):
        if (a.get('sub') or '') != 'P2.6' or not a.get('when'):
            continue
        rest = _without_ff(a['when'])
        if rest == a['when']:
            continue  # v3 이 더한 조건이 없다 — 사용자가 따로 단 조건은 그대로
        a.pop('when')
        if rest:
            a['applies_when'] = rest  # v3 전처럼 「답하지 않았으면 보여 줌」


def _qs_2_to_3(q):
    for a in q.get('aspects', []):
        sub = a.get('sub') or ''
        if sub == 'P2.6':
            base = a.get('when') if a.get('when') else a.get('applies_when')
            a['when'] = _with_ff(base)
            for k in ('applies_when', 'ask_when', 'ask_strict'):
                a.pop(k, None)
        elif sub == 'P2.7' and 'retired' not in a:
            a['retired'] = True


def _qs_1_to_2(q):
    A = _by(q.get('aspects', []))
    a = A.get('P2.4.theme')
    if a and isinstance(a.get('applies_when'), dict) and 'file_format' not in a['applies_when']:
        a['applies_when'] = [a['applies_when'], {'file_format': ['html']}]
    a = A.get('P2.4.layout')
    if a and a.get('text') == '화면 배치는?':
        a['text'] = '장면 안 배치는?'
    METHOD = {'P4.1.method_slides': {'engine': ['html'], 'pptx': ['pptx'], 'pdf': ['html']},
              'P4.1.method_doc': {'md_office': ['docx'], 'hwpx': ['hwpx'], 'pptx': ['pptx'], 'html': ['html']}}
    for aid, m in METHOD.items():
        a = A.get(aid)
        if not a:
            continue
        for o in a.get('options', []):
            if o['id'] in m and not o.get('when'):
                o['when'] = {'file_format': m[o['id']]}
    q['version'] = 2


def _old_format(dv):
    """옛 format 한 값 → 새 답 조각."""
    f = dv.get('format')
    if isinstance(f, list) or f is None or f in NEW_SIZE_IDS:
        return dv, False
    if f not in OLD_FORMAT:
        return dv, False
    ff, ori, size = OLD_FORMAT[f]
    dv = dict(dv)
    if ff and 'file_format' not in dv:
        dv['file_format'] = [ff]
    if ori and 'orientation' not in dv:
        dv['orientation'] = [ori]
    if f == 'html169' and 'view_mode' not in dv:
        dv['view_mode'] = 'scenes'  # 옛 「가로 16:9 단일 HTML (모션그래픽)」 = 장면 자동 재생 발표 형식
    if size:
        dv['format'] = [size]
    else:
        dv.pop('format', None)
        if not ff:  # PDF · A4 인쇄처럼 지금 질문에 없는 값 — 표시를 남겨 계획이 HTML 로 바꾸지 않고 다시 고르게(R27 코덱스 1)
            dv['format_was'] = f
    return dv, True


def migrate_project(rec):
    """프로젝트 기록: 옛 format 값에서 file_format · orientation · format 을 채운다."""
    r = copy.deepcopy(rec)
    dv, ch = _old_format(r.get('dimensions') or {})
    if ch:
        r['dimensions'] = dv
    return r, ch


def migrate_answers_dims(dv):
    """답변·기본값의 차원 값(메모리에서만)."""
    return _old_format(dict(dv or {}))[0]


def upgrade(store, check_only=False):
    store = pathlib.Path(store)
    changed, notes = [], []
    for name, fn in (('dimensions.json', migrate_dims), ('questions.json', migrate_qs)):
        p = store / name
        if p.exists():
            old = json.loads(p.read_text(encoding='utf-8'))
            new, ch = fn(old)
            if ch:
                changed.append(name)
                notes += [NOTES[(name, v)] for v in range(int(old.get('version', 1)) + 1, int(new.get('version', 1)) + 1) if (name, v) in NOTES]
                if not check_only:  # 줄바꿈 LF 고정: Windows 의 write_text 는 CRLF 로 쓴다
                    p.write_bytes((json.dumps(new, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    ts = store / 'knowledge' / 'template_store.json'  # 1.9.0: 템플릿 저장소가 없으면 엔진의 빈 저장소로 만든다(기존 템플릿 활용)
    st_ts = HERE.parent / 'starter' / 'knowledge' / 'template_store.json'
    if not ts.exists() and st_ts.exists() and ts.parent.exists():
        changed.append('knowledge/template_store.json')
        notes.append('템플릿 저장소(knowledge/template_store.json) 새로 — 「기존 템플릿 활용」 목차')
        if not check_only:
            ts.write_bytes(st_ts.read_bytes())
    mc = store / 'knowledge' / 'methods.json'  # 1.13.0: 방법 카드가 없으면 빈 카드 파일(작업 진화 일지 journal.py promote 가 채운다)
    st_mc = HERE.parent / 'starter' / 'knowledge' / 'methods.json'
    if not mc.exists() and st_mc.exists() and mc.parent.exists():
        changed.append('knowledge/methods.json')
        notes.append('방법 카드(knowledge/methods.json) 새로 — 작업 진화 일지에서 원하는 결과가 나온 방법을 올리는 자리')
        if not check_only:
            mc.write_bytes(st_mc.read_bytes())
    ft = store / 'four_team.example.json'  # 1.11.0: example policy for 4team1set main paths. four_team.json itself is never written
    st_ft = HERE.parent / 'starter' / 'four_team.example.json'
    if not ft.exists() and st_ft.exists():
        changed.append('four_team.example.json')
        notes.append('4team1set 메인 경로 예시(four_team.example.json) 새로 — 읽히지 않는 예시, four_team.json 은 그대로')
        if not check_only:
            ft.write_bytes(st_ft.read_bytes())
    pp = store / 'preferences.json'  # 1.9.0: 여러 개로 바뀐 취향 질문의 값(문자열) → 목록. 손 정렬은 고친 항목만 다시 쓴다
    if pp.exists():
        import store_write as SW
        text = pp.read_bytes().decode('utf-8').replace('\r\n', '\n')
        try:
            head, blocks, tail = SW.split_entries(text)
        except SW.FormatError:
            blocks = None
        if blocks is not None:
            hit = 0
            for b in blocks:
                e = b['obj']
                b['keep'] = not (e.get('aspect') in TO_MULTI_ASPECTS and isinstance(e.get('value'), str))
                if not b['keep']:
                    e['value'] = [e['value']]
                    hit += 1
            if hit:
                changed.append('preferences.json')
                notes.append(f'취향 값 {hit}개를 목록으로({", ".join(TO_MULTI_ASPECTS)} — 여러 개 고르기로 바뀜)')
                if not check_only:
                    pp.write_bytes(SW.join_blocks(head, blocks, tail, SW.keep_or_fmt_entry).encode('utf-8'))
        else:  # 손 정렬이 아닌 보통 JSON — 건너뛰지 않고 값만 바꿔 그대로의 꼴(들여쓰기 2)로 쓴다(교차 검토 R02 코덱스 6)
            try:
                pdoc = json.loads(text)
            except ValueError:
                pdoc = None
                notes.append('preferences.json 을 읽지 못해 취향 값 이관을 못 함 — check_store.py 로 확인')
            hit = 0
            for e in (pdoc or {}).get('entries', []):
                if e.get('aspect') in TO_MULTI_ASPECTS and isinstance(e.get('value'), str):
                    e['value'] = [e['value']]
                    hit += 1
            if hit:
                changed.append('preferences.json')
                notes.append(f'취향 값 {hit}개를 목록으로({", ".join(TO_MULTI_ASPECTS)}) — 손 정렬은 store_write.py fmt 로 되돌림')
                if not check_only:
                    pp.write_bytes((json.dumps(pdoc, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    pj = store / 'knowledge' / 'projects'
    for f in sorted(pj.glob('*.json')) if pj.exists() else []:
        new, ch = migrate_project(json.loads(f.read_text(encoding='utf-8')))
        if ch:
            changed.append(f'knowledge/projects/{f.name}')
            if not check_only:  # 줄바꿈 LF 고정
                f.write_bytes((json.dumps(new, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    hist = store / 'knowledge' / '02_변경이력.md'
    # 엔진의 starter(빈 저장소 — 배포본)를 올릴 때는 변경이력을 쓰지 않는다: 새 사용자의 빈 기록에 엔진 일이 남지 않게(1.4.0)
    is_starter = store.resolve() == (HERE.parent / 'starter').resolve()
    if changed and not check_only and hist.exists() and not is_starter:
        import datetime
        row = (f"| {datetime.date.today().isoformat()} | (엔진 업데이트) | {', '.join(changed)} | 구조 올림(upgrade_store.py, 기록은 지우지 않음) | "
               f"{' / '.join(notes) if notes else '엔진의 새 구조'} | 엔진 |".replace('\n', ' '))
        text = hist.read_bytes().decode('utf-8').replace('\r\n', '\n')
        hist.write_bytes((text.rstrip('\n') + '\n' + row + '\n').encode('utf-8'))
    return changed


def main(argv):
    import store as S
    if '--to' in argv:
        target = pathlib.Path(argv[argv.index('--to') + 1]).expanduser().resolve()
    else:
        target = S.STORE
        if not S.STORE_WRITABLE:
            print(f'데이터 폴더가 없습니다(starter를 쓰는 중). 먼저 init_store.py 로 만드세요: {S.STORE}')
            return 0
    check = '--check' in argv
    ch = upgrade(target, check_only=check)
    if check:
        print(f'올려야 할 파일 {len(ch)}개' + (': ' + ', '.join(ch) if ch else ' — 최신입니다'))
        return 1 if ch else 0
    print(f'데이터 폴더: {target}')
    print(f'바꾼 파일 {len(ch)}개' + (': ' + ', '.join(ch) if ch else ' — 이미 최신입니다'))
    if ch:
        print('다음: python3 check_store.py  (검증과 요약 다시 만들기) → 인터뷰 페이지를 다시 만든다(build_interview.py)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
