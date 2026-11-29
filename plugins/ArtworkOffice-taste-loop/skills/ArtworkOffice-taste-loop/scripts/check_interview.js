#!/usr/bin/env node
// GUI-Interview.html 범용 검사 — 누구의 데이터에도 기대지 않는다.
// 임시 폴더에 starter + 가짜 예시 데이터(이름은 모두 demo…)로 저장소·프로젝트를 만들고, 빌드 → jsdom으로 열어
// 판정 규칙 · 앱 셸 · 사이드 트리 · 예시 타일 · 선택별 진화 기록 · 크게 보기 · 기본 양식 · 끌어 놓기 · 넣기 · 새 메모 · 제출(파일/가짜 db) · 검토·구성 모드 · 빈 저장소를 검사한다.
// 사용법: NODE_PATH=/tmp/slidecheck/node_modules node check_interview.js   (jsdom@24.1.3: npm install --prefix /tmp/slidecheck jsdom@24.1.3)
// jsdom에는 PointerEvent·elementFromPoint가 없다 → MouseEvent로 pointer 이벤트를 흉내 내고 elementFromPoint를 끼워 넣는다.
'use strict';
const {JSDOM} = require('jsdom');
const {spawnSync} = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const HERE = __dirname;
const STARTER = path.join(HERE, '..', 'starter');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'tl-check-'));
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? 'OK   ' : 'FAIL ') + msg); if (!cond) fails++; };
const writeJson = (p, o) => { fs.mkdirSync(path.dirname(p), {recursive: true}); fs.writeFileSync(p, JSON.stringify(o, null, 1)); };

// ---------- 가짜 예시 데이터 ----------
const proj = path.join(tmp, 'project'), store = path.join(tmp, 'store');
fs.cpSync(STARTER, store, {recursive: true});
const ent = (id, aspect, value, scope, strength, status, statement) => ({id, sub: aspect.split('.').slice(0, 2).join('.'), aspect, value, statement, scope, strength, status,
  reason: '테스트', examples: {liked: [], disliked: []}, source: [{file: 'test', kind: 'test'}], first: '2026-01-01', last: '2026-01-01', count: 1, conflicts: []});
const prefs = JSON.parse(fs.readFileSync(path.join(STARTER, 'preferences.json'), 'utf8'));
prefs.entries = [
  ent('P2.5-260101-01', 'P2.5.on_screen_text', 'caption', {material_type: ['video_promo']}, 1, 'confirmed', '전시 영상은 자막 한 줄'),
  ent('P2.5-260101-02', 'P2.5.on_screen_text', 'paragraph', {}, 2, 'proposed', '기본은 설명 문단'),
  ent('P1.4-260101-01', 'P1.4.ai_phrasing', ['past_ending'], {}, 5, 'proposed', '(추론) 딱딱한 끝맺음을 피한다'),
  ent('P1.1-260101-01', 'P1.1.formality', 'slogan', {material_type: ['video_promo']}, 1, 'confirmed', '전시 영상 문구는 헤드카피'),
  ent('P1.2-260101-01', 'P1.2.form', 'sentence', {material_type: ['slides']}, 1, 'confirmed', '발표자료 자막은 짧은 문장'),
];
writeJson(path.join(store, 'preferences.json'), prefs);
writeJson(path.join(store, 'knowledge', 'projects', 'demo_expo.json'), {lecture: 'demo_expo', title: '예시 전시 영상 (테스트)', created: '2026-01-01',
  dimensions: {material_type: 'video_promo', purpose: ['exhibit'], audience_age: ['adult'], audience_age_primary: 'adult', venue: ['kiosk'], format: 'mp4_916'},
  applied_entries: ['P2.5-260101-01', 'P1.1-260101-01'], decisions: ['예시 결정: 3부 구성'], deliverables: ['https://example.org/demo'], outcome: '테스트 만족', feedback: {rounds: 2, summary: '예시'}});
const ch = JSON.parse(fs.readFileSync(path.join(STARTER, 'knowledge', 'choices.json'), 'utf8'));
ch.choices = {'P1.1.formality|slogan': {aspect: 'P1.1.formality', option: 'slogan', version: 1, updated: '2026-01-01', how: ['대구·반전 구조', '소리 내어 읽어 검수'], checks: ['3초 안에 읽히는가'],
  examples: {liked: [], disliked: []}, learned_from: ['demo_expo'], source: [{file: 'test'}], history: [{date: '2026-01-01', project: 'demo_expo', change: '처음 정함'}]}};
writeJson(path.join(store, 'knowledge', 'choices.json'), ch);
const k05 = path.join(store, 'knowledge', '05_실수_기록.md');
// 번호 칸 세 형식: 「E1」 · 합칠 때 번호를 바꾼 줄 「E2 (옛 E?-demo-1)」 · 작업 공간 임시 번호 「E?-demo-2」
// E1 의 방법 칸에는 칸 속 글자 `\|` 를 넣는다(칸 구분이 아님 — 1.4.2)
fs.writeFileSync(k05, fs.readFileSync(k05, 'utf8').replace(/^(\|---.*)$/m, '$1\n| E1 | 2026-01-01 · demo | 누락 | 예시 증상 | 예시 원인 | 명령 위치(줄 머리 · `\\|` 뒤)만 본다 | 1회 |'
  + '\n| E2 (옛 E?-demo-1) | 2026-01-02 · demo | 절차 | 번호를 바꾼 예시 | 예시 원인 | 예시 방법 | 1회 |'
  + '\n| E?-demo-2 | 2026-01-03 · demo | 버그 | 임시 번호 예시 | 예시 원인 | 예시 방법 | 1회 |'));
fs.appendFileSync(path.join(store, 'knowledge', '01_교훈_기록.md'), '\n### 2026-01-01 — demo_expo / 예시\n- 예시 교훈\n');
writeJson(path.join(proj, 'demo_prev', 'materials', '인터뷰', '01_제작인터뷰_답변.json'), {mode: 'interview', lecture: 'demo_prev', submitted_at: '2026-01-02T00:00:00Z',
  dimensions: {material_type: 'slides'}, aspects: {'P1.1.energy': {choice: 'new', value: 'calm'}}, project: {topic: '예시'}});
const ENV = {TASTE_LOOP_STORE: store, TASTE_LOOP_PROJECT: proj, CLAUDE_PROJECT_DIR: proj};
// 파이썬은 이름만 보지 않고 실제로 실행해 본 뒤 고른다(Windows 의 python3 는 스토어 바로가기일 수 있다).
// -X utf8: Windows 파이썬은 파이프 입출력이 CP949 라 한글 출력 비교가 깨진다.
const PY = (process.platform === 'win32' ? ['python', 'py', 'python3'] : ['python3', 'python', 'py'])
  .find(c => spawnSync(c, ['-c', 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)']).status === 0) || 'python3';
const PYARGS = ['-X', 'utf8', '-I'];

function build(args, env) {
  const r = spawnSync(PY, [...PYARGS, path.join(HERE, 'build_interview.py'), ...args], {encoding: 'utf8', env: Object.assign({}, process.env, env || ENV)});
  if (r.status !== 0) { console.log(r.stdout, r.stderr); throw new Error('build 실패'); }
  return r.stdout.trim();
}
function open(file, withClaude, savedState = {}) {
  const html = fs.readFileSync(file, 'utf8');
  const calls = {add: [], save: []};
  const errors = [];
  const dom = new JSDOM(html, {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/',
    beforeParse(window) {
      Object.defineProperty(window, 'crypto', {value: require('node:crypto').webcrypto});
      window.TextEncoder = TextEncoder;
      for (const [key, value] of Object.entries(savedState)) window.localStorage.setItem(key, value);
      window.__y = 0; // 스크롤 흉내: scrollTo 가 정한 자리를 scrollY 로 돌려준다
      window.scrollTo = (x, y) => { window.__y = y || 0; };
      Object.defineProperty(window, 'scrollY', {configurable: true, get: () => window.__y});
      window.addEventListener('error', e => errors.push(e.message));
      if (withClaude) window.claude = {use: async name => name === 'db' ? {collection: () => ({add: async p => { calls.add.push(p); return {id: 'doc1'}; }})}
        : name === 'downloads' ? {save: async req => { calls.save.push(req); return {status: 'saved'}; }} : null};
    }});
  return {w: dom.window, d: dom.window.document, calls, errors};
}
const mouse = (w, type, x, y) => new w.MouseEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: y});

// 0) 저장소 검증
{
  const r = spawnSync(PY, [...PYARGS, path.join(HERE, 'check_store.py')], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  ok(r.status === 0 && /문제 없음 · 항목 5개 · 선택 기록 1개/.test(r.stdout), '가짜 저장소 검증 통과 (항목 5 · 선택 기록 1)');
  // 요약 파일은 내용이 그대로면 다시 쓰지 않는다(1.4.2 — 전에는 끝 줄바꿈 하나 차이로 실행마다 다시 써서 Windows git status 에 M)
  const r2 = spawnSync(PY, [...PYARGS, path.join(HERE, 'check_store.py')], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  ok(r2.status === 0 && /00_취향_요약\.md 변경 없음/.test(r2.stdout), '요약 파일: 두 번째 실행은 다시 쓰지 않음 (' + ((r2.stdout.match(/00_취향_요약\.md [^·\n]*/) || [''])[0]).trim() + ')');
}
// 1) 빌드·문법
// 선택지 예시: 데이터 폴더는 엔진 기본 예시를 복사하지 않는다(init_store 와 같게). 「내 예시」로 왼쪽 사이드바 v2 를 올려 본다
fs.rmSync(path.join(store, 'knowledge', 'demos'), {recursive: true, force: true});
const demoV2 = path.join(tmp, 'left_v2.html');
fs.writeFileSync(demoV2, '<style>.v2x{padding:8px}</style><div class="v2x">왼쪽 목차 v2 — 데모 프로젝트에서 만든 모습</div>');
{
  const r = spawnSync(PY, [...PYARGS, path.join(HERE, 'demos.py'), 'add', 'dim.frame|left', demoV2, '--from', 'demo_project', '--what', '접기 단추 추가'], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  ok(r.status === 0 && /v2/.test(r.stdout), '내 예시 올리기(demos.py add): 왼쪽 사이드바 → v2' + (r.status ? ': ' + r.stdout + r.stderr : ''));
}
const fileA = path.join(tmp, 'out', '01_제작인터뷰.html');
console.log(build(['--lecture', 'demo', '--mode', 'interview', '--out', fileA]));
const src = fs.readFileSync(fileA, 'utf8');
const scripts = src.match(/<script>[\s\S]*?<\/script>/g) || [];
ok(scripts.length === 1, `script 블록 ${scripts.length}개 (1이어야 함)`);
try { new Function(scripts[0].replace(/^<script>|<\/script>$/g, '')); ok(true, '스크립트 문법'); } catch (e) { ok(false, '스크립트 문법: ' + e.message); }
ok(src.startsWith('<!doctype html>') && !/__TITLE__|__SPEC__/.test(src), '파일용 doctype · 자리표시자 치환');

// 1-1) 실수 표: 괄호에 옛 표기가 붙은 줄 · 임시 번호 줄도 읽는다(1.4.1 — 전에는 괄호가 붙은 줄을 통째로 빠뜨렸다)
{
  const {w, d, errors} = open(fileA, false);
  const PE = w.PE;
  const ids = PE.store.mistakes.map(m => m.id).join(',');
  const e2 = PE.store.mistakes.find(m => m.id === 'E2');
  ok(ids === 'E1,E2,E?-demo-2' && !!e2 && e2.old === '옛 E?-demo-1' && e2.symptom === '번호를 바꾼 예시', `실수 표 번호 칸 세 형식: ${ids} · E2 옛 표기 ${e2 && e2.old}`);
  const e1 = PE.store.mistakes.find(m => m.id === 'E1');
  ok(!!e1 && e1.fix === '명령 위치(줄 머리 · | 뒤)만 본다' && e1.confirm === '1회', `칸 속 \\| 는 글자 | (칸이 밀리지 않음): 방법 「${e1 && e1.fix}」 · 확인 ${e1 && e1.confirm}`);
  PE.view('store', 'mistakes');
  ok(d.querySelectorAll('#screen .rc[data-kind="mistake"]').length === 3, '저장소 → 실수 카드 3개');
  d.querySelector('#storeq').value = 'demo-1'; d.querySelector('#storeq').dispatchEvent(new w.Event('input', {bubbles: true}));
  const cards = d.querySelectorAll('#screen .rc[data-kind="mistake"]');
  ok(cards.length === 1 && /E2/.test(cards[0].textContent) && /옛 E\?-demo-1/.test(cards[0].textContent), '옛 표기로 검색 → 그 카드 하나, 카드에 옛 표기가 보임');
  ok(errors.length === 0, '실수 표 화면 오류 없음' + (errors.length ? ': ' + errors.join(' | ') : ''));
}

// 2) 판정 규칙·질문 유형·제출
{
  const {w, d, errors} = open(fileA, false);
  const PE = w.PE;
  ok(PE.store.projects.length === 1 && PE.store.past_answers.length === 1 && PE.store.mistakes.length === 3 && PE.store.lessons.length === 1 && Object.keys(PE.store.choices).length === 1, '저장소 주입: 프로젝트·지난 답변·교훈·선택 기록 각 1 · 실수 3(번호 칸 세 형식)');
  PE.setDim('material_type', 'video_promo');
  let m = PE.matchAspect('P2.5.on_screen_text');
  ok(m && m.winner.id === 'P2.5-260101-01' && !m.conflict, '좁은 범위 항목이 이김 (전시 영상 → 자막 한 줄)');
  m = PE.matchAspect('P1.4.ai_phrasing');
  ok(m && m.inferred, '추론(세기 5) 항목은 확인 필요로 표시');
  PE.setDim('material_type', 'slides');
  ok(PE.matchAspect('P2.5.on_screen_text').winner.id === 'P2.5-260101-02', '범위가 안 맞으면 전체 범위 항목');
  ok(!PE.applicable('P4').includes('P4.1.method_slides'), '파일 형식을 안 고르면 발표자료 방법(선택지마다 파일 형식 조건)은 숨음');
  PE.setDim('file_format', ['html']);
  ok(PE.applicable('P4').includes('P4.1.method_slides') && !PE.applicable('P4').includes('P4.1.method_video'), 'applies_when: 발표자료면 발표자료 방법만');
  let cards = 0; for (let i = 0; i < PE.screens.length; i++) { PE.go(i); cards += d.querySelectorAll('#screen .card').length; }
  ok(cards > 20, `모든 화면 렌더 (카드 ${cards})`);
  PE.go(PE.screens.findIndex(s => s.id === 'P1'));
  Array.from(d.querySelectorAll('#midbtns .btn')).find(b => b.textContent === '이 묶음 모두 그대로').click();
  ok(PE.state.aspects['P1.2.form'] && PE.state.aspects['P1.2.form'].choice === 'keep', '「이 묶음 모두 그대로」');
  PE.setAspect('P1.1.formality', 'new', 'plain', true); PE.setProject('topic', '시험');
  const p = PE.payload();
  ok(p.client === 'file' && p.aspects['P1.1.formality'].always && p.project.topic === '시험' && 'refs' in p && 'base_project' in p && 'new_refs' in p, '제출 JSON 필드');
  // 파일형식(여러 개) → PDF 변환본은 HTML을 골랐을 때만 보임 → 콘텐츠 유형(여러 개) → 목적·용도
  const s1 = PE.screens.findIndex(s => s.id === 'S1');
  ok(PE.screens[s1].dimensions.slice(0, 4).join(',') === 'file_format,pdf_export,material_type,purpose', 'S1 순서: 파일형식 · PDF 변환본 · 콘텐츠 유형 · 목적·용도');
  delete PE.state.dimensions.file_format; PE.go(s1);
  const cardOf = id => d.querySelector(`#screen .card[data-drop="dim:${id}"]`);
  ok(!!cardOf('file_format') && !cardOf('pdf_export') && /여러 개/.test(cardOf('file_format').textContent) && /여러 개/.test(cardOf('material_type').textContent), '처음엔 PDF 변환본 숨김, 파일형식·콘텐츠 유형은 여러 개');
  ['HTML', 'PPT(X)', 'DOC(X)', 'HWP(X)', 'Excel'].forEach(lb => ok(Array.from(cardOf('file_format').querySelectorAll('.opt')).some(o => o.textContent.includes(lb)), `파일형식 기본 탑재: ${lb}`));
  cardOf('file_format').querySelector('.opt[data-id="pptx"]').click();
  ok(!cardOf('pdf_export'), 'PPT(X)만 고르면 PDF 변환본 질문 없음');
  cardOf('file_format').querySelector('.opt[data-id="html"]').click();
  ok(PE.state.dimensions.file_format.join(',') === 'pptx,html' && !!cardOf('pdf_export'), 'HTML도 고르면 → 두 형식 동시 + PDF 변환본 질문이 나타남');
  cardOf('material_type').querySelector('.opt[data-id="slides"]').click();
  ok(Array.isArray(PE.state.dimensions.material_type), '콘텐츠 유형 여러 개 선택(옛 한 값도 목록으로 받음)');
  ok(!!cardOf('material_type').querySelector('.ogrp') && /영상/.test(cardOf('material_type').textContent), '콘텐츠 형태 선택지에 묶음 제목');
  // 선택에 따라 다음 목록이 달라진다 — 목차·질문·선택지 모두
  const iSF = PE.screens.findIndex(s => s.id === 'SF'), iSH = PE.screens.findIndex(s => s.id === 'SH');
  const optIds = id => cardOf(id) ? Array.from(cardOf(id).querySelectorAll('.opt')).map(o => o.dataset.id) : null;
  PE.setDim('file_format', ['pptx']); PE.setDim('orientation', ['landscape']); PE.go(iSF);
  ok(!optIds('orientation').includes('responsive') && optIds('format').join() === 'w169,w43,a4l,a3,other', 'PPT(X)+가로 → 크기: 16:9 · 4:3 · A4 가로 · A3만 (반응형·9:16 없음) ' + optIds('format').join());
  PE.go(iSF - 1); d.querySelector('#next').click();
  ok(PE.index() === iSF, '다음 → 화면·지면 규격'); d.querySelector('#next').click();
  ok(PE.screens[PE.index()].id !== 'SH', 'HTML을 안 고르면 「HTML 화면 구성」 목차는 건너뜀');
  // 답을 골라 같은 화면을 다시 그려도 보던 자리를 지킨다(맨 위로 튀지 않음) — 화면을 옮길 때만 맨 위로
  PE.go(PE.screens.findIndex(s => s.id === 'S1')); w.__y = 640;
  cardOf('file_format').querySelector('.opt[data-id="html"]').click();
  ok(w.scrollY === 640 && !!cardOf('pdf_export'), '조건에 쓰이는 답(파일 형식)을 골라 화면을 다시 그려도 스크롤 자리 유지 (' + w.scrollY + ')');
  cardOf('material_type').querySelector('.opt[data-id="slides"]').click();
  ok(w.scrollY === 640, '콘텐츠 형태를 골라도 스크롤 자리 유지');
  d.querySelector('#next').click();
  ok(w.scrollY === 0, '「다음」으로 화면을 옮기면 맨 위로');
  PE.setDim('file_format', ['pptx', 'html']); PE.setDim('orientation', ['portrait']); PE.go(iSF);
  ok(optIds('orientation').includes('responsive') && optIds('format').join() === 'v916,a4p,a3,mobile,other', 'HTML 추가+세로 → 크기: 9:16 · A4 세로 · A3(PPT) · 휴대폰 폭 ' + optIds('format').join());
  PE.go(iSH);
  ok(!!cardOf('view_mode') && !cardOf('frame') && !cardOf('nav'), 'HTML 화면 구성: 처음엔 넘겨 보는 방식만');
  cardOf('view_mode').querySelector('.opt[data-id="scenes"]').click();
  ok(!cardOf('frame') && !cardOf('nav') && !optIds('html_features').includes('progress'), '장면 자동 재생 → 화면 틀·목차 모양 안 물음, 진행 막대는 기본이라 선택지에 없음');
  cardOf('view_mode').querySelector('.opt[data-id="scroll"]').click();
  ok(!!cardOf('frame') && !cardOf('nav') && cardOf('frame').classList.contains('sub') && /골라서 나온 질문/.test(cardOf('frame').textContent), '스크롤 → 화면 틀(하위 질문 표시), 목차 모양은 아직');
  cardOf('frame').querySelector('.opt[data-id="left"]').click();
  ok(!!cardOf('nav'), '왼쪽 사이드바 → 목차 모양 질문이 나타남');
  cardOf('nav').querySelector('.opt[data-id="tree"]').click();
  cardOf('view_mode').querySelector('.opt[data-id="scenes"]').click();
  const pl = PE.payload();
  ok(!('frame' in pl.dimensions) && !('nav' in pl.dimensions) && PE.state.dimensions.nav === 'tree', '숨은 질문의 답은 제출에서 빠짐(화면에는 남아 다시 고르면 살아남)');
  PE.setDim('file_format', ['pptx']);
  ok(!('view_mode' in PE.payload().dimensions), 'HTML을 빼면 그 목차 안의 답도 제출에서 빠짐');
  // 기타 의견: 선택지 바로 아래 칸, 참고 끌어다 넣기는 그 아래(카드 맨 끝). 카드와 트리가 같은 값
  PE.setDim('file_format', ['html']); PE.go(PE.screens.findIndex(s => s.id === 'S1'));
  const ffCard = cardOf('file_format'), kids = Array.from(ffCard.children);
  const iOp = kids.findIndex(e => e.matches('textarea.opinion')), iDrop = kids.findIndex(e => e.classList.contains('drop')), iOpts = kids.findIndex(e => e.classList.contains('opts'));
  ok(iOpts >= 0 && iOp > iOpts && iDrop > iOp && iDrop === kids.length - 1, `질문 카드 순서: 선택지 → 기타 의견 → 참고 칸(맨 끝) (${iOpts},${iOp},${iDrop}/${kids.length})`);
  const op = ffCard.querySelector('textarea.opinion'); op.value = 'HTML은 발표용, PPT는 배포용'; op.dispatchEvent(new w.Event('input', {bubbles: true}));
  ok(PE.state.opinions['dim:file_format'] === 'HTML은 발표용, PPT는 배포용' && PE.payload().opinions['dim:file_format'] === 'HTML은 발표용, PPT는 배포용', '기타 의견 → 답·제출 JSON(opinions)');
  PE.tree.open('part1'); PE.tree.open('scr:S1'); PE.tree.detail('dim:file_format');
  const tOp = d.querySelector('#tree [data-detail="file_format"] textarea.opinion');
  ok(tOp && tOp.value === 'HTML은 발표용, PPT는 배포용', '사이드 트리 질문에도 같은 기타 의견 칸·같은 값');
  tOp.value = '트리에서 고침'; tOp.dispatchEvent(new w.Event('input', {bubbles: true}));
  ok(PE.state.opinions['dim:file_format'] === '트리에서 고침' && ffCard.querySelector('textarea.opinion').value === '트리에서 고침', '트리에서 고치면 본문 카드 칸도 같이 바뀜');
  { // 글로 답하는 질문도 본문 · 트리 칸이 서로 맞춰짐 — 옛 글에 이어 써서 다른 쪽 고친 것을 잃지 않음(R18 코덱스 1)
    let found = null;
    for (let i = 0; i < PE.screens.length && !found; i++) { PE.go(i); found = d.querySelector('#screen [data-sync^="dim:"]'); }
    if (found) {
      const key = found.dataset.sync, did = key.slice(4);
      found.value = '첫 줄\n둘째 줄'; found.dispatchEvent(new w.Event('input', {bubbles: true}));
      PE.tree.expandAll(); PE.tree.detail('dim:' + did.replace(/_other$/, ''));
      { const t0 = [...d.querySelectorAll('#tree [data-sync]')].find(x => x.dataset.sync === key), b0 = d.querySelector(`#screen [data-sync="${key}"]`);
        ok(t0 && t0.value === '첫 줄\n둘째 줄' && b0 && b0.value === '첫 줄\n둘째 줄' && PE.state.dimensions[did] === '첫 줄\n둘째 줄', '글 답: 트리를 펼쳐도 줄바꿈이 남고 본문을 덮지 않음(R19 코덱스 2)'); }
      const tIn = [...d.querySelectorAll('#tree [data-sync]')].find(x => x.dataset.sync === key);
      const body = d.querySelector(`#screen [data-sync="${key}"]`);
      if (tIn && body) {
        tIn.value = '트리 글'; tIn.dispatchEvent(new w.Event('input', {bubbles: true}));
        ok(body.value === '트리 글' && PE.state.dimensions[did] === '트리 글', '글 답: 트리에서 고치면 본문 칸도 같은 글: ' + key);
        delete PE.state.dimensions[did]; PE.save();
      } else ok(false, '트리 · 본문의 같은 글 칸을 찾지 못함: ' + key + ' ' + !!tIn + ' ' + !!body);
      PE.tree.collapseAll();
    } else ok(false, '글로 답하는 1부 질문 칸을 찾지 못함');
    // 글 꼴(type text) 1부 질문도 트리 칸이 줄바꿈을 지킴(R19 코덱스 2)
    let tf = null;
    for (let i = 0; i < PE.screens.length && !tf; i++) { PE.go(i); tf = [...d.querySelectorAll('#screen [data-sync^="dim:"]')].find(x => !/_other$/.test(x.dataset.sync)); }
    if (tf) {
      const k2 = tf.dataset.sync, d2 = k2.slice(4);
      tf.value = '가\n나'; tf.dispatchEvent(new w.Event('input', {bubbles: true}));
      PE.tree.expandAll(); PE.tree.detail('dim:' + d2);
      const t2 = [...d.querySelectorAll('#tree [data-sync]')].find(x => x.dataset.sync === k2);
      ok(t2 && t2.value === '가\n나' && PE.state.dimensions[d2] === '가\n나', '글 꼴 1부 질문: 트리 칸도 줄바꿈을 지킴: ' + k2);
      delete PE.state.dimensions[d2]; PE.save(); PE.tree.collapseAll();
    } else ok(false, '글 꼴 1부 질문 칸을 찾지 못함');
  }
  PE.setDim('view_mode', 'scroll'); PE.state.opinions['dim:frame'] = '왼쪽 목차가 좋음'; PE.setDim('file_format', ['pptx']);
  ok(!('dim:frame' in PE.payload().opinions) && PE.payload().opinions['dim:file_format'] === '트리에서 고침', '숨은 질문(HTML 화면 틀)의 의견은 제출에서 빠짐');
  // 선택지 예시(움직이는 카드): 예시가 있는 질문만 카드로, 없는 질문(파일 형식)은 글 단추
  PE.setDim('file_format', ['html']); PE.setDim('view_mode', 'scroll'); PE.go(iSH);
  const frameCard = cardOf('frame'), dcards = frameCard.querySelectorAll('.dcard');
  ok(dcards.length === 6 && frameCard.querySelectorAll('iframe.demo').length === 6 && !!frameCard.querySelector('.drest .opt[data-id="other"]'), `화면 틀: 예시 카드 ${dcards.length}개(움직이는 예시) + 기타는 글 단추`);
  const ifr0 = frameCard.querySelector('.dcard[data-id="top"] iframe');
  ok(/demo-fade/.test(ifr0.getAttribute('srcdoc') || '') && ifr0.getAttribute('sandbox') === 'allow-scripts', '예시는 공통 바탕 CSS를 붙여 따로 떨어진 작은 화면(sandbox)에서 돈다');
  const leftCard = frameCard.querySelector('.dcard[data-id="left"]');
  ok(/방법 v2/.test(leftCard.textContent) && /내 프로젝트에서/.test(leftCard.textContent) && /접기 단추 추가/.test(leftCard.textContent), '내 예시 v2 가 엔진 기본(v1)을 이기고, 판 기록에 무엇이 달라졌는지 보임');
  const oldBtn = leftCard.querySelector('[data-oldv="1"]');
  oldBtn.click();
  ok(/지난 판 v1/.test(leftCard.textContent) && !/왼쪽 목차 v2/.test(leftCard.querySelector('iframe').getAttribute('srcdoc')), '「이 판 보기」 → 지난 판(v1) 예시로 바뀜');
  PE.go(PE.screens.findIndex(s => s.id === 'S1'));
  ok(!cardOf('file_format').querySelector('iframe') && !!cardOf('file_format').querySelector('.opt[data-id="html"]'), '파일 형식처럼 그림이 필요 없는 질문은 글 단추 그대로');
  PE.setDim('html_features', []); PE.go(iSH);
  const featCard = cardOf('html_features'), fIfr = featCard.querySelector('.dcard[data-id="search"] iframe');
  featCard.querySelector('.dcard[data-id="search"] .dpick').click();
  ok(PE.state.dimensions.html_features.includes('search') && featCard.querySelector('.dcard[data-id="search"]').getAttribute('aria-pressed') === 'true' && featCard.querySelector('.dcard[data-id="search"] iframe') === fIfr, '「이걸로 고르기」 → 답·표시 갱신, 예시 화면은 다시 불러오지 않음');
  // 1.9.0 기존 템플릿 활용: 1부와 2부 사이 최상위 목차 — 템플릿 저장소(새로운 항목 추가 · 모든 파일) · 사용할 템플릿(주소 · 파일)
  {
    const iTS = PE.screens.findIndex(s => s.id === 'TS'), iTU = PE.screens.findIndex(s => s.id === 'TU'), iP1 = PE.screens.findIndex(s => s.id === 'P1');
    const lastDim = Math.max(...PE.screens.map((s, i) => s.kind === 'dims' ? i : -1));
    ok(iTS === lastDim + 1 && iTU === iTS + 1 && iTU < iP1, '기존 템플릿 활용 = 1부 다음 · 2부 앞(사용자 결정 「1부 · 2부와 나란한 최상위」)');
    PE.go(iTS);
    const addCard = d.querySelector('#tpladd'), fileIn = addCard && addCard.querySelector('input.tplfile');
    ok(!!d.querySelector('#tplstore') && !!addCard && fileIn && fileIn.multiple && !fileIn.hasAttribute('accept'), '템플릿 저장소 + 새로운 항목 추가(파일은 여러 개 · 확장자 제한 없음)');
    const nameIn = addCard.querySelector('input[type="text"]'); nameIn.value = '시험 프로그램'; nameIn.dispatchEvent(new w.Event('input', {bubbles: true}));
    addCard.querySelector('[data-k="program"]').click();
    d.querySelector('#tpladdbtn').click();
    const tp = PE.payload().templates;
    ok(tp && tp.added.length === 1 && tp.added[0].kind === 'program' && tp.added[0].name === '시험 프로그램' && tp.use.length === 1 && tp.use[0].ref === tp.added[0].id, '새 항목 → 저장소에 넣을 것 + 「이번에도 쓰기」로 사용할 템플릿에');
    PE.setDim('material_type', ['slides']); PE.go(iTU);
    ok(!!d.querySelector('#tpluse') && d.querySelectorAll('#tpluse .refitem').length === 1, '사용할 템플릿에 고른 것이 보임');
    const styleButton = text => [...d.querySelectorAll('#document-styles button')].find(b => b.textContent === text);
    styleButton('문서 추가').click();
    const title = d.querySelector('#document-styles input');
    title.value = '교재';
    title.dispatchEvent(new w.Event('input'));
    const choice = d.querySelector('#document-styles select');
    choice.value = '기존 양식 활용';
    choice.dispatchEvent(new w.Event('change'));
    styleButton('시험 프로그램').click();
    const [selection] = PE.payload().document_styles;
    ok(selection.document === '교재' && selection.style === '기존 양식 활용' && selection.reference === '시험 프로그램', '문서별 양식에 기존 템플릿 연결');
    const scopedTerms = d.querySelector('#document-styles [data-aspect="P1.3.terms"]');
    scopedTerms.value = 'easy_first';
    scopedTerms.dispatchEvent(new w.Event('change'));
    styleButton('문서 추가').click();
    const boxes = d.querySelectorAll('#document-styles fieldset');
    const otherTitle = boxes[1].querySelector('input');
    otherTitle.value = '운영 기록';
    otherTitle.dispatchEvent(new w.Event('input'));
    const otherTerms = boxes[1].querySelector('[data-aspect="P1.3.terms"]');
    ok(otherTerms.value === '', '새 문서는 앞 문서의 용어 선택을 상속하지 않음');
    otherTerms.value = 'formal_first';
    otherTerms.dispatchEvent(new w.Event('change'));
    const [firstDoc, secondDoc] = PE.payload().document_styles;
    ok(firstDoc.language['P1.3.terms'] === 'easy_first' && secondDoc.language['P1.3.terms'] === 'formal_first', '문서마다 선택한 용어 정책을 각각 내보냄');
    d.querySelector('#tpluseadd').click();
    const uIn = d.querySelectorAll('#tpluse .refitem')[1].querySelector('input.where'); uIn.value = 'https://example.com'; uIn.dispatchEvent(new w.Event('input', {bubbles: true}));
    const tp2 = PE.payload().templates;
    ok(tp2.use.length === 2 && tp2.use[1].url === 'https://example.com' && tp2.count === 10 && tp2.roles_key === 'slides', '주소로 추가 · 추천 양식 수 기본 10 · 발표자료면 slides 쪽 구성');
    PE.go(iTU); // 분석 길은 카드를 그릴 때 정한다(입력 중에는 다시 그리지 않음 — 포커스 유지)
    ok(!!d.querySelector('#tpluse .refitem input.tplfile') && /웹 = ai-website-cloner-template/.test(d.querySelectorAll('#tpluse .refitem')[1].textContent) && /REA\(/.test(d.querySelectorAll('#tpluse .refitem')[1].textContent) && /craft-anything/.test(d.querySelectorAll('#tpluse .refitem')[0].textContent), '주소 · 파일 칸 + 분석 길(웹 = ai-website-cloner-template, REA · craft-anything 은 언제나 함께)');
    PE.setDim('material_type', []);
    // 복사에는 파일이 들어가지 않음을 알린다(교차 검토 R03)
    PE.state.tpl.use[0].files = [{key: 'fx', name: '시험.pptx', size: 10, type: ''}];
    ok(!!d.querySelector('#tpluse'), '');
  }
  // 1.9.0 묻는 질문에는 언제나 기타 의견 칸 — 모든 화면 · 모든 질문 카드
  {
    const miss = [];
    for (let i = 0; i < PE.screens.length; i++) {
      const sk = PE.screens[i].kind; if (sk === 'intro' || sk === 'summary') continue;
      PE.go(i);
      for (const card of d.querySelectorAll('#screen .card')) if (card.querySelector('.q') && !card.querySelector('textarea.opinion')) miss.push(PE.screens[i].id + ':' + (card.querySelector('.q').textContent || '').trim().slice(0, 16));
    }
    ok(!miss.length, `모든 질문 카드에 기타 의견 칸${miss.length ? ' — 빠짐 ' + miss.slice(0, 5).join(' / ') : ''}`);
    PE.go(PE.screens.findIndex(s => s.id === 'S7'));
    const txtCard = [...d.querySelectorAll('#screen .card')].find(c => c.querySelector('textarea.opinion'));
    ok(!!txtCard, '1부 카드의 기타 의견 칸');
  }
  // 사이드 트리: 지금 보는 자리 강조 + 「다음」을 누르면 따라감
  PE.go(iSH);
  const hereRow = () => d.querySelector('#tree .tr.here');
  ok(hereRow() && hereRow().parentElement.dataset.id === 'scr:SH' && /지금/.test(hereRow().textContent), '사이드 트리: 지금 보는 목차(HTML 화면 구성)가 빛나고 「지금」 표시');
  d.querySelector('#next').click();
  ok(hereRow() && hereRow().parentElement.dataset.id === 'scr:' + PE.screens[PE.index()].id && PE.screens[PE.index()].id !== 'SH', '「다음」 → 트리의 강조가 다음 목차로 옮겨감 (' + PE.screens[PE.index()].id + ')');
  // 취향 질문에도 예시 카드: 바탕색(P2.4.theme)
  PE.setDim('material_type', ['slides']); PE.go(PE.screens.findIndex(s => s.id === 'P2'));
  const thCard = d.querySelector('#screen [data-drop="aspect:P2.4.theme"]');
  ok(thCard && thCard.querySelectorAll('.dsec .dcard').length === 3, '취향 질문(바탕색)도 선택지마다 움직이는 예시 3개');
  thCard.querySelector('.dcard[data-id="light"] .dpick').click();
  ok(PE.state.aspects['P2.4.theme'] && PE.state.aspects['P2.4.theme'].value === 'light' && thCard.querySelector('.dcard[data-id="light"]').getAttribute('aria-pressed') === 'true', '예시 카드에서 고르면 취향 답이 됨');
  // 기타(직접 입력)는 여러 줄 칸
  PE.go(PE.screens.findIndex(s => s.id === 'S1')); PE.setDim('file_format', ['html', 'other']); PE.go(PE.screens.findIndex(s => s.id === 'S1'));
  ok(cardOf('file_format').querySelector('textarea.free') && !cardOf('file_format').querySelector('input[type="text"]'), '기타(직접 입력)는 여러 줄 칸(긴 말이 잘리지 않음)');
  ok(errors.length === 0, '오류 없음' + (errors.length ? ': ' + errors.join(' | ') : ''));
}
// 3) 앱 셸·트리·예시·진화 기록·크게 보기
{
  const {w, d, errors} = open(fileA, false);
  const PE = w.PE;
  ok(d.querySelectorAll('#menu .mbtn').length === 4 && d.querySelector('#ribbon') && d.querySelector('#sidetab'), '메뉴 4 · 리본 · 트리 손잡이');
  ok(PE.tree.nodes.map(n => n.id).join(',') === 'part1,partT,part2,part3,refs', '트리 최상위 5묶음(기존 템플릿 활용 = 1부와 2부 사이)');
  PE.tree.expandAll(); const vAll = PE.tree.visible().length; PE.tree.collapseAll();
  ok(vAll > 100 && PE.tree.visible().length === 5, `모두 펼치기 ${vAll} · 모두 접기 5`);
  PE.tree.expandBy({cond: 'unanswered', groups: ['part2']});
  ok(PE.tree.visible().some(x => x.startsWith('asp:')) && !PE.tree.visible().some(x => x.startsWith('dim:')) && !!d.querySelector('#t-clear'), '선택 펼치기(2부·답 안 한 것) + 필터 칩');
  d.querySelector('#t-clear').click();
  ok(!PE.ui.filter, '필터 해제');
  PE.tree.open('part2'); PE.tree.open('cat:P1'); PE.tree.open('sub:P1.1');
  ok(!!d.querySelector('#tree .tn[data-id="part2"] > .tc > .tn[data-id="cat:P1"] > .tc > .tn[data-id="sub:P1.1"] > .tc > .tn[data-id="asp:P1.1.formality"]'), '선(.tc)으로 연결된 구조');
  PE.tree.detail('asp:P1.1.formality');
  const det = d.querySelector('#tree [data-detail="P1.1.formality"]');
  ok(det && det.querySelectorAll('.tile').length === 6 && det.querySelectorAll('.pv.txt').length === 6, '예시 타일 6 (글 샘플 — 1.9.0 말투에 개조식)');
  ok(/방법 v1/.test(det.querySelector('.tile[data-oid="slogan"] .ds').textContent) && !det.querySelector('.tile[data-oid="plain"] .ds'), '진화 기록 있는 선택에만 「방법 v1」');
  det.querySelector('.tile[data-oid="slogan"]').click();
  ok(PE.state.aspects['P1.1.formality'].value === 'slogan' && PE.state.aspects['P1.1.formality'].from === 'example', '예시 클릭 → 답');
  const gd = d.querySelector('#tree [data-detail="P1.1.formality"] [data-guide]');
  ok(gd && /소리 내어/.test(gd.textContent), '고른 선택의 현재 방법 상자');
  const keepF = PE.state.aspects['P1.1.formality'];
  for (const s of [{choice: 'skip'}, {choice: 'ref', value: null}, {choice: 'change', value: null}]) {
    PE.state.aspects['P1.1.formality'] = s; PE.tree.detail('asp:P1.1.formality');
    ok(!d.querySelector('#tree [data-detail="P1.1.formality"] [data-guide]'), '제외 · 비운 답에는 지난 방법 상자 없음(R08 코덱스 7): ' + s.choice);
  }
  PE.state.aspects['P1.1.formality'] = keepF; PE.tree.detail('asp:P1.1.formality');
  { // 사이드 상세의 단추는 누른 때의 지금 답에 합친다 — 방금 쓴 의견이 사라지지 않음(R16 코덱스 1)
    const det2 = d.querySelector('#tree [data-detail="P1.1.formality"]');
    const ta = det2 && det2.querySelector('textarea[data-opinion="aspect:P1.1.formality"]');
    if (ta) {
      ta.value = '방금 쓴 의견'; ta.dispatchEvent(new w.Event('input'));
      const sk = det2.querySelector('[data-act="skip"]'); if (sk) sk.click();
      ok(PE.state.aspects['P1.1.formality'].choice === 'skip' && PE.state.aspects['P1.1.formality'].note === '방금 쓴 의견', '사이드 「제외」: 방금 쓴 의견 남음');
    } else ok(false, '사이드 상세의 의견 칸을 찾지 못함');
    PE.state.aspects['P1.1.formality'] = keepF; PE.tree.detail('asp:P1.1.formality');
  }
  const aspectsAllEarly = JSON.parse(src.match(/const SPEC = (.*?);\n/)[1]).questions.aspects;
  { const qx = JSON.parse(src.match(/const SPEC = (.*?);\n/)[1]).questions, want = (JSON.parse(fs.readFileSync(path.join(store, 'questions.json'), 'utf8')).cross_locks || []).length;
    ok(want > 0 && (qx.cross_locks || []).length === want, '인터뷰 사양에 질문끼리 함께 못 고르는 답(cross_locks)도 실림(R30 코덱스 3) ' + want); }
  { const ff = PE.state.dimensions.file_format, keep = JSON.stringify(PE.state.aspects);
    PE.setAspect('P1.2.outline_marks', 'change', 'gov'); PE.setAspect('P1.1.formality', 'change', 'plain'); PE.setAspect('P1.2.form', 'change', 'sentence');
    PE.setDim('file_format', ['html']); const on = PE.crossClashes().some(c => c.id === 'marks_without_outline');
    PE.setDim('file_format', ['mp4']); const off = !PE.crossClashes().some(c => c.id === 'marks_without_outline');
    ok(on && off, '교차 충돌: 숨은 질문(기호 층 — 영상만)의 답은 충돌로 알리지 않음, 보이면 알림(R31 코덱스 4)');
    PE.state.dimensions.file_format = ff; Object.keys(PE.state.aspects).forEach(k => delete PE.state.aspects[k]); Object.assign(PE.state.aspects, JSON.parse(keep)); PE.save(); }
  { // 「크게 보기」의 글 답 칸도 트리 칸과 맞춤(R19 클로드 1)
    const ta = aspectsAllEarly.find(x => !(x.options || []).length && x.type !== 'scale');
    if (ta) {
      PE.openGallery([ta.id]); PE.tree.expandAll(); PE.tree.detail('asp:' + ta.id);
      const g = d.querySelector(`#screen [data-gallery="${ta.id}"] [data-sync="asp:${ta.id}"]`), tr = d.querySelector(`#tree [data-sync="asp:${ta.id}"]`);
      if (g && tr) {
        PE.state.aspects[ta.id] = {choice: 'ref', value: '레퍼런스 글', from: 'reference', reason: '레퍼런스 분석 근거'};
        tr.value = '트리에서 쓴 글'; tr.dispatchEvent(new w.Event('input', {bubbles: true})); ok(g.value === '트리에서 쓴 글', '크게 보기 글 칸이 트리 칸과 같은 글: ' + ta.id);
        ok(!PE.state.aspects[ta.id].from && !PE.state.aspects[ta.id].reason, '직접 고친 글 답에는 옛 레퍼런스 출처 · 근거가 남지 않음(R22 코덱스 5)');
      }
      else ok(false, '크게 보기 · 트리의 같은 글 칸을 찾지 못함: ' + ta.id + ' ' + !!g + ' ' + !!tr);
      delete PE.state.aspects[ta.id]; PE.save(); PE.tree.collapseAll(); PE.view('flow');
      // 본문 카드의 글 답도 같은 판정 — 「그대로」를 고르고 글을 고치면 「이번엔 다르게」(R20 클로드 1)
      ok(PE.answerChoice({winner: {value: 'a'}}, ['a']) === 'keep' && PE.answerChoice({winner: {value: 'a'}, conflict: true}, 'a') === 'change' && PE.answerChoice({winner: {value: 'a'}, inferred: true}, 'a') === 'change', '선택 판정 하나: 한 칸 목록도 같은 값 · 갈린 · 추론 학습값은 「그대로」 아님(R21 코덱스 1 · 클로드 1)');
      { // 본문 카드: 다른 값을 골랐다가 학습값으로 돌아오면 「그대로」(트리 · 크게 보기와 같음)
        const aid0 = 'P2.5.on_screen_text', m0 = PE.matchAspect(aid0);
        if (m0 && !m0.conflict && !m0.inferred) {
          const A0 = aspectsAllEarly.find(x => x.id === aid0);
          PE.state.aspects[aid0] = {choice: 'change', value: (A0.options.find(o => o.id !== m0.winner.value) || {}).id}; PE.save();
          PE.view('flow'); PE.go(PE.screens.findIndex(s => s.id === A0.sub.split('.')[0]));
          const c0 = d.querySelector(`#screen [data-drop="aspect:${aid0}"]`);
          const lab = (A0.options.find(o => o.id === m0.winner.value) || {}).label;
          const ob = c0 && [...c0.querySelectorAll('button')].find(b => lab && b.textContent.trim().startsWith(lab));
          if (ob) { ob.click(); ok(PE.state.aspects[aid0].choice === 'keep' && PE.state.aspects[aid0].value === m0.winner.value, '본문 카드: 학습값으로 돌아오면 「그대로」'); }
          else ok(false, '본문 카드의 학습값 선택지를 찾지 못함: ' + lab);
          PE.state.aspects[aid0] = {choice: 'ref', value: (A0.options.find(o => o.id !== m0.winner.value) || {}).id, from: 'reference', reason: '레퍼런스 근거'}; PE.save();
          PE.go(PE.screens.findIndex(s => s.id === A0.sub.split('.')[0]));
          const ka = [...d.querySelectorAll('button')].find(b => b.textContent === '이 묶음 모두 그대로');
          if (ka) { ka.click(); ok(PE.state.aspects[aid0].choice === 'keep' && !PE.state.aspects[aid0].from && !PE.state.aspects[aid0].reason, '「이 묶음 모두 그대로」: 옛 레퍼런스 근거를 남기지 않음(R23 코덱스 5)'); }
          else ok(false, '「이 묶음 모두 그대로」 단추를 찾지 못함');
          delete PE.state.aspects[aid0]; PE.save();
        } else ok(true, '갈림 없는 학습값 질문 없음(건너뜀)');
      }
      ok(PE.textChoice({winner: {value: 'a'}}, 'a') === 'keep' && PE.textChoice({winner: {value: 'a'}}, 'b') === 'change' && PE.textChoice(null, 'b') === 'new', '글 답 선택 판정(그대로 · 바꿈 · 처음)');
      { // 추론 학습값이 있는 글 답: 「추론이 맞다 (확정)」 → 본문 칸에서 글을 고침 → 「그대로」가 남지 않음
        const SP = JSON.parse(src.match(/const SPEC = (.*?);\n/)[1]);
        SP.entries = (SP.entries || []).concat([{id: 'X-inf-1', sub: ta.sub, aspect: ta.id, value: '추론 글', statement: '(추론) 시험', scope: {}, strength: 5, status: 'proposed', first: '2026-01-01', last: '2026-01-01', count: 1, conflicts: []}]);
        const w4 = new JSDOM(src.replace(/const SPEC = (.*?);\n/, () => 'const SPEC = ' + JSON.stringify(SP).replace(/</g, '\\u003c') + ';\n'), {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', beforeParse(win) { win.scrollTo = () => {}; }}).window;
        const P4 = w4.PE, d4 = w4.document;
        P4.go(P4.screens.findIndex(s => s.id === ta.sub.split('.')[0]));
        const card4 = () => d4.querySelector(`#screen [data-drop="aspect:${ta.id}"]`);
        const conf = card4() && [...card4().querySelectorAll('button')].find(b => b.textContent.includes('추론이 맞다'));
        if (conf) conf.click();
        const bt = card4() && card4().querySelector(`[data-sync="asp:${ta.id}"]`);
        if (conf && bt) { bt.value = '고친 글'; bt.dispatchEvent(new w4.Event('input', {bubbles: true})); ok(P4.state.aspects[ta.id].choice === 'change' && P4.state.aspects[ta.id].value === '고친 글', '본문 카드: 「추론이 맞다」 뒤 글을 고치면 「이번엔 다르게」(R20 클로드 1)'); }
        else ok(false, '본문 카드의 추론 확정 단추 · 글 칸을 찾지 못함: ' + ta.id + ' ' + !!conf + ' ' + !!bt);
        w4.close();
      }
    } else ok(true, '글로 답하는 취향 질문 없음(건너뜀)');
  }
  { // 숨은 · 퇴역 선택지의 학습값은 방법 상자에 되살리지 않음(R09 코덱스 6 — 계획 문서 live_value 와 같은 규칙)
    const A = {options: [{id: 'a'}, {id: 'old', retired: true}, {id: 'b'}]};
    ok(PE.liveLearned(A, 'old') === null && PE.liveLearned(A, 'a') === 'a', '퇴역 선택지 학습값은 버림 · 보이는 값은 그대로');
    ok(JSON.stringify(PE.liveLearned(A, ['old', 'b'])) === '["b"]' && PE.liveLearned(A, ['old']) === null, '여러 개 학습값은 보이는 것만 남김');
    delete PE.state.aspects['P1.1.formality']; PE.tree.detail('asp:P1.1.formality');
    const w = (PE.matchAspect('P1.1.formality') || {winner: {}}).winner.value;
    ok((w != null) === !!d.querySelector('#tree [data-detail="P1.1.formality"] [data-guide]'), '답 안 한 질문은 학습값이 있을 때만 방법 상자: ' + JSON.stringify(w));
    // 「그대로」도 같은 규칙 — 숨은 학습값을 답으로 저장하지 않고, 저장된 「그대로」 값도 걸러 안내(R10 코덱스 5)
    ok(!PE.keepable(A, {winner: {value: 'old'}}) && PE.keepable(A, {winner: {value: 'a'}}) && !PE.keepable(A, {winner: {value: null}}) && !PE.keepable(A, {winner: {value: []}}), '숨은 · 퇴역 · 빈 학습값만 있으면 「그대로」 없음');
    { // 질문 꼴이 바뀐 학습값 — 한 개 고르기는 하나만 남을 때만 값, 여러 개 고르기는 목록(R11 코덱스 3)
      const S = Object.assign({type: 'single'}, A), M = Object.assign({type: 'multi'}, A);
      ok(PE.liveLearned(S, ['a', 'b']) === null && !PE.keepable(S, {winner: {value: ['a', 'b']}}) && PE.liveLearned(S, ['old', 'a']) === 'a', '한 개 고르기로 바뀐 질문: 여러 값 학습값은 「그대로」 없음 · 하나 남으면 그 값');
      ok(JSON.stringify(PE.liveLearned(M, 'a')) === '["a"]', '여러 개 고르기로 바뀐 질문: 한 값 학습값은 목록으로');
      const single = aspectsAllEarly.find(x => x.type === 'single' && (x.options || []).length >= 2 && !(x.options || []).some(o => o.when || o.retired));
      if (single) {
        const id = single.id, before = PE.state.aspects[id], v = PE.liveLearned(single, [single.options[0].id]);
        PE.state.aspects[id] = {choice: 'keep', value: v};
        const sent = PE.payload().aspects[id];
        ok(v === single.options[0].id && sent && sent.value === v, '「그대로」로 저장한 값이 제출에도 남음: ' + id);
        // 옛 꼴로 저장된 답(여러 개 고르기 때의 목록) — 다시 열면 화면과 제출이 같은 값(R12 코덱스 3)
        const [o0, o1] = single.options.map(o => o.id);
        PE.state.aspects[id] = {choice: 'change', value: [o0]}; PE.save();
        const reopen = () => new JSDOM(src, {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', beforeParse(win) { win.scrollTo = () => {}; const ls = d.defaultView.localStorage; for (let i = 0; i < ls.length; i++) { const k = ls.key(i); win.localStorage.setItem(k, ls.getItem(k)); } }}).window;
        let w2 = reopen();
        ok(w2.PE.state.aspects[id].value === o0 && w2.PE.payload().aspects[id].value === o0, '옛 한 칸 목록 답은 다시 열면 그 값(화면 · 제출 같음): ' + id);
        w2.close();
        PE.state.aspects[id] = {choice: 'change', value: [o0, o1]}; PE.save();
        w2 = reopen();
        ok(!(w2.PE.state.aspects[id] || {}).choice && (w2.PE.state.aspects[id] || {}).value == null && !(w2.PE.payload().aspects[id] || {}).choice, '옛 여러 값 답은 다시 열면 다시 고를 질문(답 없음으로 집계)');
        w2.close();
        // 비운 답의 「항상」은 지우고 의견은 남김 — 갱신 후보에 오르지 않음(R13 코덱스 3)
        PE.state.aspects[id] = {choice: 'change', value: [o0, o1], always: true, note: '의견'}; PE.save();
        ok(PE.state.aspects[id].note === '의견' && !PE.state.aspects[id].always && !PE.state.aspects[id].choice, '비운 옛 답: 의견은 남고 「항상」 표시는 지움');
        // 차원 · 3부 질문의 옛 꼴 답도 같은 규칙(R13 코덱스 4)
        const SPEC0 = JSON.parse(src.match(/const SPEC = (.*?);\n/)[1]);
        const dS = (SPEC0.dimensions.dimensions || SPEC0.dimensions || []).find(x => x.type === 'single' && (x.values || []).length >= 2);
        const qS = (SPEC0.questions.project_questions || []).find(x => x.type === 'single' && (x.options || []).length >= 2);
        if (dS) {
          const bd = PE.state.dimensions[dS.id];
          PE.state.dimensions[dS.id] = [dS.values[0].id]; PE.save();
          ok(PE.state.dimensions[dS.id] === dS.values[0].id, '차원 한 개 고르기의 옛 한 칸 목록 → 그 값: ' + dS.id);
          PE.state.dimensions[dS.id] = [dS.values[0].id, dS.values[1].id]; PE.save();
          ok(PE.state.dimensions[dS.id] == null, '차원 한 개 고르기의 옛 여러 값 → 다시 고름');
          if (bd === undefined) delete PE.state.dimensions[dS.id]; else PE.state.dimensions[dS.id] = bd;
        } else ok(false, '시험할 한 개 고르기 차원이 없음');
        if (qS) {
          const bq = PE.state.project[qS.id];
          PE.state.project[qS.id] = [qS.options[0].id, qS.options[1].id]; PE.save();
          ok(PE.state.project[qS.id] == null, '3부 한 개 고르기의 옛 여러 값 → 다시 고름: ' + qS.id);
          if (bq === undefined) delete PE.state.project[qS.id]; else PE.state.project[qS.id] = bq;
        } else ok(true, '한 개 고르기 3부 질문 없음(건너뜀)');
        // 기본값만 있는 첫 실행도 첫 화면 전에 지금 꼴로(R14 코덱스 3)
        if (dS) {
          const SP = JSON.parse(src.match(/const SPEC = (.*?);\n/)[1]);
          SP.defaults = Object.assign({}, SP.defaults || {}, {dimensions: Object.assign({}, (SP.defaults || {}).dimensions || {}, {[dS.id]: [dS.values[0].id, dS.values[1].id]})});
          const html3 = src.replace(/const SPEC = (.*?);\n/, () => 'const SPEC = ' + JSON.stringify(SP).replace(/</g, '\\u003c') + ';\n');
          const w3 = new JSDOM(html3, {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', beforeParse(win) { win.scrollTo = () => {}; }}).window;
          ok(w3.PE && w3.PE.state.dimensions[dS.id] == null, '기본값만 있는 첫 실행: 한 개 고르기 차원의 옛 여러 값은 다시 고름');
          w3.close();
        }
        // 학습 충돌 후보도 지금 질문 꼴로 — 쓸 후보가 없으면 빈 목록(보통 선택지로)(R14 코덱스 4)
        {
          const S1 = {type: 'single', options: [{id: 'x'}, {id: 'y'}, {id: 'z'}]};
          const mC = {conflict: true, conflictSet: [{value: ['x', 'y'], statement: 'a'}, {value: ['y', 'z'], statement: 'b'}]};
          ok(PE.conflictOpts(S1, mC).length === 0, '한 개 고르기로 바뀐 질문: 옛 여러 값 충돌 후보는 쓰지 않음');
          const mD = {conflict: true, conflictSet: [{value: ['x'], statement: 'a'}, {value: 'y', statement: 'b'}]};
          const co = PE.conflictOpts(S1, mD);
          ok(co.length === 2 && co[0].raw === 'x' && co[1].raw === 'y', '충돌 후보는 지금 꼴의 값으로(한 칸 목록 → 그 값)');
        }
        // 의견만 남은 칸은 「아직 답하지 않은 항목」(R14 코덱스 5)
        PE.state.aspects[id] = {note: '의견만'}; PE.go(PE.screens.length - 1);
        ok(/아직 답하지 않은 항목/.test(d.querySelector('#screen').textContent) && d.querySelector('#screen').textContent.includes(single.text), '의견만 남은 칸은 아직 답하지 않은 항목');
        { // 진행판의 미답 수도 같은 판정(R15 코덱스 2) · 일괄 「레퍼런스대로」가 의견을 지우지 않음(R15 코덱스 1)
          const progN = () => { PE.view('dashboard'); const t = d.body.textContent.match(/미답\(물어야 함\) (\d+)/); return t ? +t[1] : -1; };
          PE.state.aspects[id] = {note: '의견만'}; const nNote = progN();
          delete PE.state.aspects[id]; const nNone = progN();
          ok(nNote >= 0 && nNote === nNone, `진행판: 의견만 남은 칸도 미답 (${nNote} = ${nNone})`);
          PE.state.aspects[id] = {note: '일괄 전 의견'};
          ok(JSON.stringify(PE.keepNote(id)) === '{"note":"일괄 전 의견"}' && JSON.stringify(PE.keepNote('no.such')) === '{}', '답을 통째로 채울 때 남길 의견');
          const refsBak = PE.state.references; PE.state.references = [{id: 'rt1', where: 'https://example.org/ref', note: '시험', follow: []}];
          PE.view('flow'); PE.go(PE.screens.findIndex(s => s.id === single.sub.split('.')[0]));
          const rb = [...d.querySelectorAll('button')].find(b => b.textContent === '답 안 한 것 모두 레퍼런스대로');
          if (rb) { rb.click(); ok(PE.state.aspects[id].choice === 'ref' && PE.state.aspects[id].note === '일괄 전 의견', '「답 안 한 것 모두 레퍼런스대로」 뒤에도 의견 남음'); }
          else ok(false, '일괄 레퍼런스 단추를 찾지 못함');
          PE.state.references = refsBak; delete PE.state.aspects[id]; PE.save();
        }
        { // 본문 카드: 「항상」을 켠 뒤 선택을 바꿔도 「항상」이 남음 · 단추는 지금 답을 씀(R17 코덱스 1)
          PE.view('flow'); PE.go(PE.screens.findIndex(s => s.id === single.sub.split('.')[0]));
          const card = d.querySelector(`#screen [data-drop="aspect:${id}"]`);
          const btnC = card && [...card.querySelectorAll('button')].find(b => /이번엔 다르게|지금 정한다/.test(b.textContent));
          if (btnC) {
            btnC.click();
            PE.tree.expandAll(); PE.tree.detail('asp:' + id);
            const card2 = d.querySelector(`#screen [data-drop="aspect:${id}"]`), cb = card2 && card2.querySelector(`input[id="al-${id}"]`);
            if (cb) { cb.checked = true; cb.dispatchEvent(new d.defaultView.Event('change')); }
            { const tcb = d.querySelector(`#tree input[data-always="${id}"]`); ok(tcb && tcb.checked === true, '「앞으로도 항상」: 본문에서 켜면 트리 칸도 켜짐(R21 코덱스 6)'); }
            const ob = card2 && [...card2.querySelectorAll('button')].find(b => b.textContent.includes(single.options[1].label || single.options[1].id));
            if (ob) ob.click();
            ok(PE.state.aspects[id] && PE.state.aspects[id].always === true && PE.state.aspects[id].value === o1, '본문 카드: 「항상」을 켠 뒤 선택을 바꿔도 「항상」 남음');
          } else ok(false, '본문 카드의 선택 단추를 찾지 못함');
          delete PE.state.aspects[id]; PE.save();
        }
        { // 숨은 선택지 답은 빼도 같은 칸의 의견은 제출에 남음(R17 코덱스 3)
          PE.state.aspects[id] = {choice: 'change', value: 'no-such-option', note: '남는 의견'};
          const sent = PE.payload().aspects[id];
          ok(sent && sent.note === '남는 의견' && sent.value === undefined, '제출: 숨은 선택지 답은 빼고 의견은 남김');
          delete PE.state.aspects[id]; PE.save();
        }
        if (before === undefined) delete PE.state.aspects[id]; else PE.state.aspects[id] = before;
        PE.save();
      } else ok(false, '시험할 한 개 고르기 질문이 없음');
    }
    PE.state.aspects['P1.1.formality'] = {choice: 'keep', value: 'no-such-option'}; PE.tree.detail('asp:P1.1.formality');
    ok(!d.querySelector('#tree [data-detail="P1.1.formality"] [data-guide]'), '저장된 「그대로」 값이 보이는 선택지가 아니면 방법 상자 없음');
    PE.state.aspects['P1.1.formality'] = keepF; PE.tree.detail('asp:P1.1.formality');
  }
  const aspectsAll = JSON.parse(src.match(/const SPEC = (.*?);\n/)[1]).questions.aspects;
  let perr = 0; for (const a of aspectsAll) for (const o of (a.options || [])) { try { PE.preview(a.id, o.id); } catch (e) { perr++; } }
  ok(perr === 0, '모든 선택지 예시 생성 오류 0');
  PE.tree.open('cat:P2'); PE.tree.open('sub:P2.4'); PE.tree.detail('asp:P2.4.theme');
  d.querySelector('#tree [data-detail="P2.4.theme"] [data-act="gallery"]').click();
  ok(PE.ui.view === 'gallery' && d.querySelectorAll('#screen .tile.big').length === 3 && d.querySelectorAll('#screen .pv svg').length === 3, '크게 보기: 화면 그림 3');
  PE.openGallery(['P2.4.theme', 'P1.2.form']);
  ok(d.querySelectorAll('#screen [data-gallery]').length === 2, '비교: 두 질문 동시');
  PE.view('flow'); PE.go(0); PE.tree.detail('asp:P2.4.theme', false);
  d.querySelector('#tree .tn[data-id="asp:P2.4.theme"] .tr').click();
  ok(PE.screens[PE.index()].id === 'P2' && !!d.querySelector('#screen .hl'), '트리 줄 클릭 → 화면 이동·강조');
  PE.tree.search('coolors');
  ok(d.querySelectorAll('#tree .rc').length === 1, '트리 검색');
  PE.tree.search('');
  PE.view('dashboard'); ok(d.querySelectorAll('#screen .stat').length === 10 && d.querySelectorAll('#screen .sim').length === 1, '대시보드 타일 10(대화 추천 적중률 포함) · 비슷한 프로젝트 1');
  PE.view('store', 'choices'); ok(d.querySelectorAll('#screen table tr').length === 2, '저장소 → 선택 기록 표');
  PE.view('help'); ok(/선택 펼치기/.test(d.querySelector('#screen').textContent), '도움말');
  PE.side(false); ok(!d.querySelector('#sidetab').hidden, '트리 닫기 → 손잡이');
  d.querySelector('#sidetab').click(); ok(!d.querySelector('#side').classList.contains('closed'), '손잡이 → 다시 열림');
  ok(errors.length === 0, '오류 없음' + (errors.length ? ': ' + errors.join(' | ') : ''));
}
// 4) 기본 양식·끌어 놓기·넣기·새 메모
{
  const {w, d, errors} = open(fileA, false);
  const PE = w.PE;
  PE.go(PE.screens.findIndex(s => s.id === 'S1'));
  d.querySelector('#rbase').click();
  const pc = d.querySelector('#tree .rc[data-kind="project"][data-id="demo_expo"]');
  ok(!!pc, '「기본 양식 고르기」 → 트리의 지난 프로젝트 카드');
  pc.querySelector('[data-act="base"]').click();
  const b = PE.state.base_project;
  ok(b && b.id === 'demo_expo' && b.aspects_set === 2 && JSON.stringify(PE.state.dimensions.material_type) === '["video_promo"]' /* 여러 개 고르기 차원의 옛 한 값은 목록으로(R13) */ && PE.state.aspects['P2.5.on_screen_text'].choice === 'keep', '기본 양식 적용: 차원·취향 2개, 기본값과 같으면 그대로');
  PE.setDim('material_type', 'slides');
  PE.go(PE.screens.findIndex(s => s.id === 'P1'));
  PE.tree.open('refs'); PE.tree.open('refs.entries'); PE.tree.open('refs.entries.P1');
  const ec = d.querySelector('#tree .rc[data-id="P1.1-260101-01"]');
  const target = d.querySelector('#screen [data-drop="aspect:P1.1.formality"]');
  d.elementFromPoint = () => target;
  ec.querySelector('.grip').dispatchEvent(mouse(w, 'pointerdown', 10, 10));
  d.dispatchEvent(mouse(w, 'pointermove', 200, 200));
  ok(target.classList.contains('over'), '끌기: 놓을 카드 강조');
  d.dispatchEvent(mouse(w, 'pointerup', 200, 200));
  ok(PE.state.aspects['P1.1.formality'].value === 'slogan' && (PE.state.refs['aspect:P1.1.formality'] || []).length === 1 && d.querySelector('#ghost').hidden, '놓기: 답·참고 기록, 유령 숨김');
  d.querySelector('#screen [data-drop="aspect:P1.1.formality"] .rchip button').click();
  ok(!PE.state.refs['aspect:P1.1.formality'], '참고 빼기');
  PE.tree.open('refs.memo');
  { // 「추가」 전 새 메모 글은 본문을 누르는 등 트리를 다시 그려도 남음(R26 코덱스 4)
    const t0 = d.querySelector('#nr-text'); t0.value = '추가 전 글'; t0.dispatchEvent(new w.Event('input', {bubbles: true}));
    PE.go(PE.index());
    ok(d.querySelector('#nr-text') && d.querySelector('#nr-text').value === '추가 전 글', '새 메모: 「추가」 전 글이 다시 그려도 남음');
    d.querySelector('#nr-text').value = ''; d.querySelector('#nr-text').dispatchEvent(new w.Event('input', {bubbles: true}));
  }
  d.querySelector('#nr-text').value = '예시 레퍼런스'; d.querySelector('#nr-add').click();
  ok(!d.querySelector('#nr-text') || d.querySelector('#nr-text').value === '', '새 메모: 「추가」 뒤 칸은 비워짐');
  d.querySelector('#tree .rc[data-kind="new_ref"] [data-act="insert"]').click();
  const sel = d.querySelector('#pksel'); sel.value = String(PE.screens.findIndex(s => s.id === 'P2')); sel.dispatchEvent(new w.Event('change', {bubbles: true}));
  Array.from(d.querySelectorAll('#pklist .opt')).find(x => x.dataset.target === 'aspect:P2.4.density').click();
  ok(PE.state.new_refs.length === 1 && PE.state.refs['aspect:P2.4.density'][0].kind === 'new_ref', '새 메모 → 넣기(다른 화면)');
  PE.tree.open('refs.history');
  ok(d.querySelectorAll('#tree .rc[data-kind="past"]').length === 1, '지난 답 내역 카드');
  ok(errors.length === 0, '오류 없음' + (errors.length ? ': ' + errors.join(' | ') : ''));
}
// 4-1) 1.3.0: 「레퍼런스 먼저」(1부 앞) · 「레퍼런스대로」 · 「제외」 · P2.6 움직임은 HTML·MP4·기타일 때만 · P2.7 은 2부에서 빠짐 · --prefill
{
  ok(!/나중에·해당 없음/.test(src), '「나중에·해당 없음」 문구가 페이지에 없음(→ 「제외」)');
  const {w, d, errors} = open(fileA, false);
  const PE = w.PE;
  ok(PE.screens[1].id === 'R0' && PE.screens[1].kind === 'reffirst' && PE.screens[2].id === 'S1', '화면 순서: 첫 화면 → 레퍼런스 먼저 → 1부 자료 종류');
  PE.go(1);
  const links = d.querySelectorAll('#screen .reflink a[target="_blank"]');
  ok(links.length === PE.store.design_refs.length && links.length >= 20, `레퍼런스 사이트 목록 ${links.length}개(새 탭 링크)`);
  ok(d.querySelector('#refsend').disabled, '레퍼런스가 없으면 「레퍼런스만 먼저 보내기」는 꺼짐');
  d.querySelector('#addref').click();
  const inp = d.querySelector('#refs0 input.where');
  inp.value = 'https://example.org/deck'; inp.dispatchEvent(new w.Event('input', {bubbles: true}));
  ok(PE.state.references.length === 1 && PE.state.references[0].where === 'https://example.org/deck' && !d.querySelector('#refsend').disabled, '+ 레퍼런스 추가 → 주소 입력 → 보내기 단추 켜짐(다시 그리지 않음)');
  const chip = lab => Array.from(d.querySelectorAll('#refs0 .refitem .chip')).find(c => c.textContent.startsWith(lab));
  chip('디자인').click(); chip('글').click();
  ok(PE.state.references[0].follow.join() === 'design,text' && chip('전체').getAttribute('aria-pressed') === 'false', '따를 것: 디자인 + 글 (전체 양식은 꺼짐)');
  chip('전체').click();
  ok(PE.state.references[0].follow.join() === 'all', '「전체 양식」을 누르면 전체 하나만');
  PE.applyRef('ref0', PE.refObject('project', 'demo_expo'));
  const fromProj = PE.state.references.find(r => r.from === 'project:demo_expo');
  ok(!!fromProj && fromProj.where === 'https://example.org/demo', '서랍의 지난 프로젝트 카드 → 찾은 레퍼런스(결과물 주소)');
  const pr = PE.payload('references');
  ok(pr.stage === 'references' && pr.references.length === 2 && pr.references[0].follow.join() === 'all' && PE.payload().stage === 'full', '제출 JSON: stage(references/full) · references');
  // 2부: 레퍼런스가 있으면 「레퍼런스대로」, 건너뛰기는 「제외」
  PE.setDim('file_format', ['pptx']); PE.setDim('material_type', ['slides']);
  PE.go(PE.screens.findIndex(s => s.id === 'P1'));
  const card1 = d.querySelector('#screen [data-drop="aspect:P1.1.energy"]');
  const bt = (card, c) => card.querySelector(`.row .btn[data-c="${c}"]`);
  ok(bt(card1, 'ref') && bt(card1, 'skip').textContent === '제외', '취향 카드: 「레퍼런스대로」 · 「제외」 단추');
  bt(card1, 'ref').click();
  ok(PE.state.aspects['P1.1.energy'].choice === 'ref' && PE.state.aspects['P1.1.energy'].value == null && !!card1.querySelector('.refnote'), '「레퍼런스대로」 → choice ref, 값은 계획 단계에서(안내 표시)');
  PE.setAspect('P1.1.humor', 'keep', 'none');
  d.querySelector('#refall').click();
  ok(PE.state.aspects['P1.1.humor'].choice === 'keep' && PE.state.aspects['P1.1.formality'].choice === 'ref', '「답 안 한 것 모두 레퍼런스대로」: 이미 고른 답은 그대로');
  bt(d.querySelector('#screen [data-drop="aspect:P1.1.energy"]'), 'skip').click();
  ok(PE.state.aspects['P1.1.energy'].choice === 'skip' && !PE.state.aspects['P1.1.energy'].from, '「제외」로 바꾸면 레퍼런스 표시가 빠짐');
  // P2.6 · P2.7
  ok(!PE.applicable('P2').some(a => a.startsWith('P2.7.')), 'P2.7 레퍼런스 질문은 2부에 없음(맨 앞으로 옮김)');
  ok(PE.applicable('P2').includes('P2.6.motion_strength'), 'PPT(X)만이어도 P2.6 움직임 질문을 묻는다(질문 은행 v4 — 숨기지 않음)');
  PE.setDim('file_format', ['pptx', 'html']);
  ok(PE.applicable('P2').includes('P2.6.motion_strength'), 'HTML을 더해도 P2.6 움직임 질문 그대로');
  PE.setDim('file_format', ['mp4']); PE.setDim('material_type', ['video_promo']);
  ok(PE.applicable('P2').includes('P2.6.motion_still'), 'MP4 영상이면 P2.6 질문(정지 화면 검수 포함)');
  // 「이번엔 레퍼런스 없이」
  PE.go(1);
  PE.state.aspects['P1.2.form'] = {choice: 'ref', value: null, from: 'reference', note: '남길 의견'};
  d.querySelector('#refnone').click();
  ok(PE.state.aspects['P1.2.form'] && PE.state.aspects['P1.2.form'].note === '남길 의견' && !PE.state.aspects['P1.2.form'].choice, '「이번엔 레퍼런스 없이」: 값 없는 「레퍼런스대로」는 풀고 의견은 남김(R16 코덱스 2)');
  delete PE.state.aspects['P1.2.form'];
  ok(PE.state.references.length === 0 && PE.state.ref_none && PE.screens[PE.index()].id === 'S1' && !Object.values(PE.state.aspects).some(s => s.choice === 'ref' && s.value == null), '「이번엔 레퍼런스 없이」 → 비우고 다음 화면, 값 없는 「레퍼런스대로」 답도 뺌');
  PE.go(PE.screens.findIndex(s => s.id === 'P1'));
  ok(!d.querySelector('#screen .btn[data-c="ref"]') && !d.querySelector('#refall'), '레퍼런스가 없으면 「레퍼런스대로」 단추 없음');
  ok(PE.payload().ref_none === true, '제출 JSON: ref_none');
  ok(errors.length === 0, '오류 없음' + (errors.length ? ': ' + errors.join(' | ') : ''));
}
// 4-2) --prefill: 레퍼런스를 분석해 채운 답 → 빈 칸만 채우고 「레퍼런스에서」 표시
{
  const pfF = path.join(tmp, '00_레퍼런스_채움.json');
  writeJson(pfF, {id: 'pf1', source: 'materials/인터뷰/01_제작인터뷰_답변_레퍼런스.json', doc: 'materials/인터뷰/00_레퍼런스_기준표.md',
    references: [{where: 'https://example.org/ref', note: '표 꼴이 좋음', follow: ['text']}],
    dimensions: {file_format: ['pptx'], material_type: ['slides'], no_such_dim: 'x'},
    aspects: {'P1.2.form': {value: 'outline', reason: '레퍼런스는 개조식'}, 'P1.1.energy': {value: 'calm', reason: '차분한 톤'}, 'P9.9.none': {value: 'x'}, 'P2.4.density': {value: 'no_such', reason: '없는 값'}}});
  const fileP = path.join(tmp, 'out', '01_제작인터뷰_채움.html');
  const r = spawnSync(PY, [...PYARGS, path.join(HERE, 'build_interview.py'), '--lecture', 'demo', '--mode', 'interview', '--out', fileP, '--prefill', pfF], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  ok(r.status === 0 && /no_such_dim/.test(r.stderr) && /P9\.9\.none/.test(r.stderr) && /no_such/.test(r.stderr) && /취향 3개/.test(r.stderr), 'build --prefill: 없는 질문·값은 빼고 알림 (' + (r.stderr.match(/레퍼런스로 채운 답[^\n]*/) || [''])[0] + ')');
  const {w, d, errors} = open(fileP, false);
  const PE = w.PE;
  const s = PE.state;
  ok(s.aspects['P1.2.form'].choice === 'ref' && s.aspects['P1.2.form'].value === 'outline' && s.aspects['P1.2.form'].from === 'reference' && s.aspects['P2.4.density'].value == null, 'prefill: 취향 답 = 레퍼런스대로 + 분석 값(없는 값은 값 없이)');
  ok(s.dimensions.file_format.join() === 'pptx' && s.dim_from.file_format === 'reference' && s.references.length === 1 && s.references[0].follow.join() === 'text', 'prefill: 1부 값 · 레퍼런스 목록');
  PE.go(1);
  ok(/큰 구분 2개 · 취향 3개/.test(d.querySelector('#screen .cur').textContent), '레퍼런스 먼저 화면: 채운 답 요약');
  PE.go(PE.screens.findIndex(s2 => s2.id === 'S1'));
  ok(/레퍼런스에서/.test(d.querySelector('#screen [data-drop="dim:file_format"]').textContent), '1부 카드: 「레퍼런스에서」 표시');
  d.querySelector('#screen [data-drop="dim:file_format"] .opt[data-id="html"]').click();
  ok(!PE.state.dim_from.file_format, '직접 고르면 「레퍼런스에서」 표시가 빠짐');
  PE.go(PE.screens.findIndex(s2 => s2.id === 'P1'));
  const fc = d.querySelector('#screen [data-drop="aspect:P1.2.form"]');
  ok(/레퍼런스에서/.test(fc.textContent) && /개조식/.test(fc.querySelector('.refnote').textContent), '취향 카드: 「레퍼런스에서」 + 분석 근거');
  PE.setAspect('P1.1.energy', 'change', 'lively');
  const p = PE.payload();
  ok(p.prefill && p.prefill.id === 'pf1' && p.prefill.aspects_kept.includes('P1.2.form') && !p.prefill.aspects_kept.includes('P1.1.energy'), '제출 JSON: prefill(판 · 그대로 둔 답)');
  ok(errors.length === 0, '오류 없음' + (errors.length ? ': ' + errors.join(' | ') : ''));
  // 같은 기기에서 다시 열어도 사용자가 바꾼 답을 덮지 않는다(같은 판)
  const html = fs.readFileSync(fileP, 'utf8');
  const dom2 = new JSDOM(html, {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', beforeParse(win) { win.scrollTo = () => {}; for (let i = 0; i < w.localStorage.length; i++) { const k = w.localStorage.key(i); win.localStorage.setItem(k, w.localStorage.getItem(k)); } }});
  ok(dom2.window.PE.state.aspects['P1.1.energy'].value === 'lively', '다시 열어도 바꾼 답 유지(prefill 은 한 번만)');
}
// 4-3) 1.4.0 대화 추천: --recommend → 추천 답이 골라진 채로 시작 · 「대화 추천」/「추천 → 바꿈」 · 요약판 · 제출 차이 → recommend.py record/correct/suggest
{
  const RC = (args, env) => spawnSync(PY, [...PYARGS, path.join(HERE, 'recommend.py'), ...args], {encoding: 'utf8', env: Object.assign({}, process.env, env || ENV)});
  const st = RC(['selftest']);
  ok(st.status === 0 && /자체 시험 통과/.test(st.stdout), 'recommend.py 자체 시험' + (st.status ? ': ' + st.stdout.split('\n').filter(l => l.startsWith('FAIL')).join(' | ') : ''));
  const rcF = path.join(proj, 'demo', 'materials', '인터뷰', '00_추천.json');
  writeJson(rcF, {id: 'rc1', summary: 'materials/인터뷰/00_대화요약.md', signals: ['tag:강의', 'bad signal'],
    dimensions: {material_type: {value: ['slides'], reason: '강의 발표자료라고 함', basis: 'said'}, file_format: {value: ['html'], reason: '발표는 HTML', basis: 'inferred'}, no_such: {value: 'x'}},
    aspects: {'P2.4.theme': {value: 'dark', reason: '어두운 강의실', basis: 'said'}, 'P1.2.form': {value: 'sentence', reason: '짧은 문장 선호', basis: 'inferred'}, 'P9.x': {value: 'a'}, 'P1.1.energy': {value: 'no_such'}},
    project: {delivery: {value: 'artifact', reason: '휴대폰으로 봄', basis: 'inferred'}}});
  const ck = RC(['check', rcF]);
  ok(ck.status === 1 && /no_such/.test(ck.stdout) && /P9\.x/.test(ck.stdout) && /bad signal/.test(ck.stdout) && /취향 2/.test(ck.stdout), 'recommend.py check: 없는 질문·값·틀린 신호를 알림 (반대 시험)');
  const fileRc = path.join(tmp, 'out', '01_제작인터뷰_추천.html');
  const r = spawnSync(PY, [...PYARGS, path.join(HERE, 'build_interview.py'), '--lecture', 'demo', '--mode', 'interview', '--out', fileRc, '--recommend', rcF, '--like', 'demo_expo'], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  ok(r.status === 0 && /대화 추천: 1부 2개 · 취향 2개 · 3부 1개/.test(r.stderr), 'build --recommend (' + ((r.stderr.match(/대화 추천[^\n]*/) || [''])[0]) + ')');
  const {w, d, errors} = open(fileRc, false);
  const PE = w.PE, s = PE.state;
  ok(s.dimensions.material_type.join() === 'slides' && s.dim_from.material_type === 'reco' && Array.isArray(s.dimensions.purpose) && s.dimensions.purpose.join() === 'exhibit', '순서: 대화 추천(콘텐츠 형태=발표자료)이 지난 프로젝트 기본값(홍보 영상)을 이기고, 추천이 없는 칸은 기본값');
  ok(s.aspects['P1.2.form'].choice === 'keep' && s.aspects['P1.2.form'].value === 'sentence' && s.aspects['P2.4.theme'].choice === 'new' && s.aspects['P2.4.theme'].value === 'dark' && [].concat(s.project.delivery).join() === 'artifact', '취향: 학습값과 같으면 「그대로」, 처음이면 「처음 정함」으로 골라 둠 · 3부도 골라 둠');
  PE.go(PE.screens.findIndex(x => x.id === 'S1'));
  const panel = d.querySelector('#screen #recopanel');
  ok(!!panel && d.querySelector('#screen').firstElementChild === panel && /대화 추천/.test(panel.textContent) && panel.querySelector('[data-n="kept"]').textContent === '5' && panel.querySelector('[data-n="changed"]').textContent === '0', '화면 위 요약판: 대화 추천 5 · 그대로 5 · 바꿈 0');
  const mt = d.querySelector('#screen [data-drop="dim:material_type"] .recoline');
  ok(mt && mt.dataset.st === 'kept' && /대화 추천/.test(mt.textContent) && /강의 발표자료라고 함/.test(mt.textContent) && /직접 말함/.test(mt.textContent), '1부 카드: 「대화 추천」 + 한 줄 이유 + 근거(직접 말함)');
  w.__y = 300;
  d.querySelector('#screen [data-drop="dim:file_format"] .opt[data-id="pptx"]').click();
  const ff = d.querySelector('#screen [data-drop="dim:file_format"] .recoline');
  ok(ff && ff.dataset.st === 'changed' && /추천 → 바꿈/.test(ff.textContent) && d.querySelector('#recopanel [data-n="changed"]').textContent === '1', '바꾸면 「추천 → 바꿈」(추천 → 지금) · 요약판 바꿈 1');
  ok(w.scrollY === 300, '추천 칸을 바꿔 다시 그려도 스크롤 자리 유지');
  PE.go(PE.screens.findIndex(x => x.id === 'P2'));
  PE.setAspect('P2.4.theme', 'skip', null); PE.go(PE.screens.findIndex(x => x.id === 'P2'));
  const th = d.querySelector('#screen [data-drop="aspect:P2.4.theme"] .recoline');
  ok(th && th.dataset.st === 'cleared' && /\(비움\)/.test(th.textContent) && /어두운 강의실/.test(th.textContent), '취향 카드: 「제외」하면 「추천 → 바꿈」(비움) + 추천 이유');
  PE.setAspect('P2.4.theme', 'change', 'light'); PE.go(PE.screens.findIndex(x => x.id === 'P2'));
  ok(/바꾼 것 2개/.test(d.querySelector('#recopanel details summary').textContent), '요약판: 바꾼 것 목록(펼침)');
  const p = PE.payload();
  const it = k => p.recommend.items.find(x => x.key === k);
  ok(p.recommend.id === 'rc1' && p.recommend.signals.join() === 'tag:강의' && it('asp.P2.4.theme').outcome === 'changed' && it('asp.P2.4.theme').final === 'light' && it('asp.P1.2.form').outcome === 'kept'
    && it('dim.file_format').outcome === 'changed' && it('dim.file_format').final.join() === 'html,pptx' && it('pq.delivery').outcome === 'kept' && p.recommend.stats.kept === 3 && p.recommend.stats.changed === 2, '제출 JSON recommend: 항목별 추천 · 최종 · 결과(그대로 3 · 바꿈 2) · 신호');
  PE.view('dashboard');
  ok(/이번 인터뷰/.test(d.querySelector('#recodash').textContent) && /그대로 3/.test(d.querySelector('#recodash').textContent), '대시보드: 대화 추천 카드(이번 인터뷰 그대로 3)');
  PE.view('flow');
  PE.go(PE.screens.length - 1);
  ok(/대화 추천: 5개 중 그대로 3 · 바꿈 2/.test(d.querySelector('#screen').textContent), '정리 화면: 대화 추천 결과 한 줄');
  ok(errors.length === 0, '오류 없음' + (errors.length ? ': ' + errors.join(' | ') : ''));
  // 다시 열어도 바꾼 답을 덮지 않는다(추천은 한 번만)
  const html = fs.readFileSync(fileRc, 'utf8');
  const dom2 = new JSDOM(html, {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', beforeParse(win) { win.scrollTo = () => {}; for (let i = 0; i < w.localStorage.length; i++) { const k = w.localStorage.key(i); win.localStorage.setItem(k, w.localStorage.getItem(k)); } }});
  ok(dom2.window.PE.state.aspects['P2.4.theme'].value === 'light' && dom2.window.PE.state.dimensions.file_format.join() === 'html,pptx', '다시 열어도 바꾼 답 유지(추천은 한 번만)');
  // 기록 → 배우기
  const ansF = path.join(proj, 'demo', 'materials', '인터뷰', '01_제작인터뷰_답변.json');
  writeJson(ansF, p);
  const rec1 = RC(['record', ansF]);
  ok(rec1.status === 0 && /추천 그대로 3 · 바꿈 2 · 지움 0/.test(rec1.stdout) && /이번 적중률 60%/.test(rec1.stdout), 'record: 추천 결과 기록 · 적중률 60% (' + rec1.stdout.split('\n')[0] + ')');
  const planF = path.join(tmp, 'plan_rc.md');
  p.document_styles = [{document: '교재', style: '기존 양식 활용', reference: '지난 학기 교재'}, {document: '출석부', style: '새 양식'}];
  writeJson(ansF, p);
  const ap = spawnSync(PY, [...PYARGS, path.join(HERE, 'answers_to_plan.py'), '--lecture', 'demo', '--answers', ansF, '--out', planF], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  const plan = ap.status === 0 ? fs.readFileSync(planF, 'utf8') : '';
  ok(plan.includes('**교재** — 기존 양식 활용 · 지난 학기 교재') && plan.includes('**출석부** — 새 양식'), '문서 두 종류의 양식이 제작계획에 따로 표시됨');
  ok(/## 대화 추천/.test(plan) && /추천 5칸 중 그대로 3 · 바꿈 2 · 지움 0 → 적중률 60%/.test(plan) && /`asp\.P2\.4\.theme` \| "dark" \| "light"/.test(plan), '계획 문서: 「대화 추천」 절(적중률 · 바꾼 칸 표)' + (ap.status ? ': ' + ap.stderr : ''));
  // 1.6.0 첨부자료 먼저 · 더 물을 것: attached 근거는 「첨부자료에서 (파일:쪽)」로 보이고, gaps 가 핵심 빈 칸을 알려 준다
  {
    const rcA = path.join(proj, 'demo', 'materials', '인터뷰', '00_추천_첨부.json');
    const EVIL = '<img src=x onerror="globalThis.probe=1">|"q" & 자료.pdf:3'; // from 은 글로만 보여야 한다(교차 검토 R01)
    writeJson(rcA, {id: 'rcA', attachments: [{path: 'materials/공문.pdf', found: '대상 · 목적'}],
      dimensions: {purpose: {value: ['exhibit'], reason: '공문에 전시용이라고 적힘', basis: 'attached', from: '공문.pdf:2'}, material_type: {value: ['slides'], basis: 'attached'},
        file_format: {value: ['html'], basis: 'attached', from: EVIL}, sources: {value: [], reason: '원자료 없다고 함', basis: 'said'}},
      aspects: {'P2.4.theme': {value: 'dark', reason: '어두운 바탕이라고 말함', basis: 'said'}},
      rounds: [{n: 1, asked: ['pq.topic'], answered: []}, {n: 2, asked: ['pq.topic'], answered: []}]});
    const ckA = RC(['check', rcA]);
    ok(ckA.status === 1 && /근거\(from/.test(ckA.stdout), 'check: attached 인데 근거(from)가 없으면 알리고 짐작으로 내림 (반대 시험)');
    const gp = RC(['gaps', rcA, '--all', '--json']);
    let g = [], gc = null;
    try { g = JSON.parse(gp.stdout); } catch (e) { g = []; } // stdout 전체가 JSON 이어야 한다(알림은 stderr)
    const gpc = RC(['gaps', rcA, '--json']);
    try { gc = JSON.parse(gpc.stdout); } catch (e) { gc = null; }
    ok(gpc.status === 0 && Array.isArray(gc) && gc.length > 0 && gc.every(x => x.core) && gc.length < g.length && /근거\(from/.test(gpc.stderr),
      'gaps --json: stdout 은 JSON 만 · 알림은 stderr · --all 없으면 핵심 칸만 (' + (gc ? gc.length : 'JSON 아님') + '칸)');
    const gk = k => g.find(x => x.key === k);
    ok(gp.status === 0 && g.length > 0 && !gk('dim.purpose') && gk('dim.material_type') && gk('dim.material_type').state === 'inferred' && !!gk('pq.topic') && gk('pq.topic').state === 'asked2',
      'gaps: 첨부자료로 찬 칸은 빼고, 근거 없는 칸은 짐작으로, 두 번 물은 칸은 그만 묻기 (' + g.length + '칸)');
    const fileA = path.join(tmp, 'out', '01_제작인터뷰_첨부.html');
    const rA = spawnSync(PY, [...PYARGS, path.join(HERE, 'build_interview.py'), '--lecture', 'demo', '--mode', 'interview', '--out', fileA, '--recommend', rcA], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
    const oA = rA.status === 0 ? open(fileA, false) : null;
    if (oA) oA.w.PE.go(oA.w.PE.screens.findIndex(x => x.id === 'S1'));
    const pl = oA && oA.d.querySelector('#screen [data-drop="dim:purpose"] .recoline');
    let sl = null;
    if (oA) for (let i = 0; i < oA.w.PE.screens.length && !sl; i++) { oA.w.PE.go(i); sl = oA.d.querySelector('#screen [data-drop="dim:sources"] .recoline'); }
    ok(!!sl && sl.dataset.st === 'kept', '「없음」이라고 직접 말한 빈 답(said)은 그대로 두면 「대화 추천」(바꿈 아님) (' + (sl ? sl.dataset.st : '카드 없음') + ')');
    if (oA) oA.w.PE.go(oA.w.PE.screens.findIndex(x => x.id === 'S1'));
    // 레퍼런스 채움(--prefill)이 사용자가 직접 말한 「없음」(said 빈 답)을 덮지 않는다(R03)
    const pfA = path.join(proj, 'demo', 'materials', '인터뷰', '00_레퍼런스_채움_첨부.json');
    writeJson(pfA, {id: 'pfA', source: 'reference', dimensions: {sources: ['user_video']}, aspects: {'P2.4.theme': {value: 'light', reason: '레퍼런스는 밝음'}}});
    const fileP = path.join(tmp, 'out', '01_제작인터뷰_첨부_채움.html');
    const rP = spawnSync(PY, [...PYARGS, path.join(HERE, 'build_interview.py'), '--lecture', 'demo', '--mode', 'interview', '--out', fileP, '--prefill', pfA, '--recommend', rcA], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
    const oP = rP.status === 0 ? open(fileP, false) : null;
    const srcV = oP && oP.w.PE.state.dimensions.sources;
    ok(Array.isArray(srcV) && srcV.length === 0 && oP.errors.length === 0, '레퍼런스 채움이 직접 말한 「없음」 빈 답을 덮지 않음 (' + JSON.stringify(srcV) + ')' + (rP.status ? ': ' + rP.stderr : ''));
    const thV = oP && oP.w.PE.state.aspects['P2.4.theme'];
    ok(!!thV && thV.value === 'dark' && thV.choice !== 'ref', '레퍼런스 채움이 직접 말한 취향 답(said)도 덮지 않음 (' + JSON.stringify(thV && thV.value) + ')');
    const fl = oA && oA.d.querySelector('#screen [data-drop="dim:file_format"] .recoline');
    ok(!!fl && fl.textContent.includes('첨부자료에서 (' + EVIL + ')') && !fl.querySelector('img') && oA.w.probe === undefined,
      '1부 카드: from 의 < " | & 는 글로만 보임(태그 · 이벤트 실행 없음)');
    const rcL = path.join(proj, 'demo', 'materials', '인터뷰', '00_추천_듣는중.json');
    writeJson(rcL, {id: 'rcL', listening: true});
    const fileL = path.join(tmp, 'out', '01_제작인터뷰_듣는중.html');
    const rL = spawnSync(PY, [...PYARGS, path.join(HERE, 'build_interview.py'), '--lecture', 'demo', '--mode', 'interview', '--out', fileL, '--recommend', rcL], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
    ok(rL.status === 1 && !fs.existsSync(fileL) && /듣는 중/.test(rL.stderr), '듣기 모드(1.7.0): 「됐어」 전에는 인터뷰 페이지를 만들지 않음 (종료 ' + rL.status + ')');
    const itA = oA &&(oA.w.PE.payload().recommend || {items: []}).items.find(x => x.key === 'dim.file_format');
    ok(!!itA && itA.basis === 'attached' && itA.from === EVIL, '제출 JSON recommend.items: 첨부자료 칸은 근거 파일(from)도 보냄 — 준비 점검표가 그 파일을 찾는다(1.7.0)');
    ok(!!pl && /첨부자료에서 \(공문\.pdf:2\)/.test(pl.textContent) && /전시용이라고 적힘/.test(pl.textContent) && oA.errors.length === 0, '1부 카드: 근거 「첨부자료에서 (공문.pdf:2)」 + 한 줄 이유' + (rA.status ? ': ' + rA.stderr : ''));
  }
  // 표시 블록은 한 줄 전체일 때만 표시다(1.4.2): 다시 돌려도 블록 하나 · 글 속 표시 글자는 그대로 · 시작 줄이 둘이면 멈추고 안 고침
  const MARK = '<!-- taste-loop:begin -->';
  const AP = () => spawnSync(PY, [...PYARGS, path.join(HERE, 'answers_to_plan.py'), '--lecture', 'demo', '--answers', ansF, '--out', planF], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  const prose = `설명 글: 표시 ${MARK} 를 글 속에 적어도 표시가 아니다.`;
  fs.writeFileSync(planF, plan.replace(/^(# .*)$/m, `$1\n\n${prose}`));
  const ap2 = AP();
  const plan2 = fs.readFileSync(planF, 'utf8');
  const begins = plan2.split('\n').filter(l => l.trim() === MARK).length;
  ok(ap2.status === 0 && begins === 1 && plan2.includes(prose) && /## 대화 추천/.test(plan2), `계획 문서 다시 쓰기: 표시 블록 하나 · 글 속 표시 글자 그대로 (시작 줄 ${begins})` + (ap2.status ? ': ' + ap2.stderr : ''));
  const dup = plan2.replace(MARK + '\n', MARK + '\n' + MARK + '\n');
  fs.writeFileSync(planF, dup);
  const ap3 = AP();
  ok(ap3.status === 1 && fs.readFileSync(planF, 'utf8') === dup && /멈춤/.test(ap3.stderr), '표시 시작 줄이 둘 → 멈추고 문서를 고치지 않음(반대 시험)');
  { // 답 없이 의견만 남은 칸도 계획에 그 의견(R14 코덱스 5) — 학습값 있는 칸 · 없는 칸 모두
    fs.writeFileSync(planF, plan);
    const ansBak = fs.readFileSync(ansF, 'utf8'), A0 = JSON.parse(ansBak);
    const planAsp = Object.keys(A0.aspects || {});
    A0.aspects = Object.assign({}, A0.aspects, {'P1.1.formality': {note: '의견만-학습값 | 둘째\n줄'}, 'P1.2.form': {choice: 'change', value: null, note: '의견만-다른칸', reason: '분석-이유 | 둘째\n줄'}});
    A0.dimensions = Object.assign({}, A0.dimensions, {must_include: '왼쪽 | 오른쪽'});
    { const A1 = JSON.parse(JSON.stringify(A0)); A1.dimensions = Object.assign({}, A1.dimensions, {file_format: ['other'], file_format_other: 'SVG', format: 'other', format_other: '800×600'}); fs.writeFileSync(ansF, JSON.stringify(A1)); /* 한 개 고르기로 바뀐 크기 질문의 「기타」(R25 코덱스 3) */ const apO = AP(); const plO = fs.readFileSync(planF, 'utf8'); ok(apO.status === 0 && !/TypeError/.test(apO.stderr) && !/_01_<주제>\.html/.test(plO), '계획: 「기타」 형식 · 크기만 골라도 멈추지 않음(R24 코덱스 2)' + (apO.status ? ': ' + apO.stderr.slice(-200) : '')); }
    { const A2 = JSON.parse(JSON.stringify(A0)); A2.dimensions = Object.assign({}, A2.dimensions); delete A2.dimensions.file_format; A2.dimensions.format = 'pdf'; fs.writeFileSync(ansF, JSON.stringify(A2)); const apP = AP(); const plP = fs.readFileSync(planF, 'utf8'); ok(apP.status === 0 && /옛 답의 형식 「pdf」/.test(plP) && !/_01_<주제>[.]html/.test(plP), '계획: 옛 답의 PDF 형식을 HTML 로 바꾸지 않고 다시 고르게 알림(R26 코덱스 3)' + (apP.status ? ': ' + apP.stderr.slice(-200) : '')); }
    { const A3 = JSON.parse(JSON.stringify(A0)); A3.dimensions = Object.assign({}, A3.dimensions); delete A3.dimensions.file_format; delete A3.dimensions.format; A3.dimensions.format_was = 'print_a4'; fs.writeFileSync(ansF, JSON.stringify(A3)); const apQ = AP(); const plQ = fs.readFileSync(planF, 'utf8'); ok(apQ.status === 0 && /옛 답의 형식 「print_a4」/.test(plQ) && !/_01_<주제>[.]html/.test(plQ), '계획: 인터뷰를 거쳐 옮겨진 옛 형식 표시(format_was)도 다시 고르게(R27 코덱스 1)'); }
    fs.writeFileSync(ansF, JSON.stringify(A0));
    const ap4 = AP(), plan4 = fs.readFileSync(planF, 'utf8');
    ok(ap4.status === 0 && plan4.includes('메모: 의견만-학습값 ¦ 둘째 줄') && plan4.split('\n').filter(l => l.startsWith('|') && l.includes('의견만-')).length === 2 && plan4.split('\n').filter(l => l.startsWith('|') && l.includes('의견만-')).every(l => l.split('|').length === '| 항목 | 이번 선택 | 값 | 근거 항목 | 비고 | 참고 |'.split('|').length) /* 세로줄 · 줄바꿈이 표를 깨지 않음(R15 코덱스 3) */ && plan4.includes('메모: 의견만-다른칸') && plan4.split('\n').filter(l => l.startsWith('|') && l.includes('분석-이유')).length === 1 && plan4.split('\n').filter(l => l.startsWith('|') && l.includes('분석-이유')).every(l => l.split('|').length === 8) /* 레퍼런스 분석 글도(R16 클로드 3) */ && plan4.split(String.fromCharCode(10)).filter(l => l.startsWith('|') && l.includes('왼쪽')).every(l => l.includes('왼쪽 ¦ 오른쪽')) && plan4.includes('왼쪽 ¦ 오른쪽') /* 값 칸도(R17 코덱스 4) */, '계획: 답 없이 남은 의견도 표에' + (ap4.status ? ': ' + ap4.stderr : '') + ' ' + planAsp.length);
    fs.writeFileSync(ansF, ansBak); fs.writeFileSync(planF, dup);
  }
  // 1.7.0 준비 완료 점검표: 받은 자료가 있으면 점검표가 통과하고 사용자가 확인한 뒤에만 계획을 만든다(멈추면 아무것도 쓰지 않음)
  {
    const lecR = path.join(proj, 'demo_ready');
    const readyF = path.join(lecR, 'materials', '00_준비점검표.json');
    const ansR = path.join(lecR, 'materials', '인터뷰', '01_제작인터뷰_답변.json');
    const planR = path.join(tmp, 'plan_ready.md');
    const APR = () => spawnSync(PY, [...PYARGS, path.join(HERE, 'answers_to_plan.py'), '--lecture', 'demo_ready', '--answers', ansR, '--out', planR], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
    writeJson(ansR, Object.assign({}, p, {references: [{where: 'D:/자료/지난_결과물.pdf', follow: ['all']}]}));
    const r1 = APR();
    ok(r1.status === 1 && !fs.existsSync(planR) && /점검표가 없습니다/.test(r1.stderr), '준비 점검표: 레퍼런스를 받았는데 점검표 없음 → 멈추고 계획 문서를 쓰지 않음 (종료 ' + r1.status + ')');
    const good = {version: 1, materials: [{path: 'D:/자료/지난_결과물.pdf', kind: 'reference', read_by: 'leader', read: 'all', range: '1~10쪽 전부', tool: '문서 변환기'}],
      keep: [{item: '제목 꼴', value: '두 줄 제목', from: '지난_결과물.pdf:1쪽'}], change: [], subtopics: [],
      confirmed: {by: '사용자', at: '2026-01-01', said: '이대로 시작해'}};
    writeJson(readyF, Object.assign({}, good, {materials: [Object.assign({}, good.materials[0], {read_by: 'helper'})]}));
    const r2 = APR();
    ok(r2.status === 1 && !fs.existsSync(planR) && /리더가 직접 읽지 않았습니다/.test(r2.stderr), '준비 점검표: 보조가 읽은 자료 → 멈춤 (반대 시험)');
    writeJson(readyF, Object.assign({}, good, {keep: []}));
    const r2b = APR();
    ok(r2b.status === 1 && !fs.existsSync(planR) && /keep/.test(r2b.stderr), '준비 점검표: 레퍼런스 대조표(그대로 쓸 것) 없음 → 멈춤 (반대 시험)');
    writeJson(readyF, Object.assign({}, good, {confirmed: {by: '사용자', at: '2026-01-01', said: ''}}));
    const r2c = APR();
    ok(r2c.status === 1 && !fs.existsSync(planR) && /사용자 확인이 없습니다/.test(r2c.stderr), '준비 점검표: 사용자 확인 없음 → 멈춤 (반대 시험)');
    writeJson(readyF, good);
    const r3 = APR();
    const planTxt = r3.status === 0 ? fs.readFileSync(planR, 'utf8') : '';
    ok(r3.status === 0 && /## 준비 완료 점검표/.test(planTxt) && /이대로 시작해/.test(planTxt) && /## 레퍼런스 먼저/.test(planTxt), '준비 점검표 통과 → 계획 문서에 「준비 완료 점검표」 절' + (r3.status ? ': ' + r3.stderr : ''));
    writeJson(path.join(lecR, 'materials', '인터뷰', '00_추천.json'), {id: 'rr', attachments: [{path: 'materials/공문.pdf', found: '대상'}]});
    fs.rmSync(planR, {force: true});
    const r4 = APR();
    ok(r4.status === 1 && !fs.existsSync(planR) && /공문\.pdf/.test(r4.stderr), '준비 점검표: 00_추천.json 첨부자료가 점검표에 빠짐 → 멈춤 (반대 시험)');
  }
  const rec2 = RC(['record', ansF]);
  ok(rec2.status === 0 && /이미 기록한 제출/.test(rec2.stdout), 'record 두 번 → 이중 기록 막음');
  const bad = RC(['correct', '--project', 'demo', '--key', 'asp.P2.4.theme', '--value', '"purple"', '--said', '보라로']);
  ok(bad.status !== 0 && /선택지에 없는 값/.test(bad.stdout), 'correct: 없는 값은 거절(반대 시험)');
  const cor = RC(['correct', '--project', 'demo', '--key', 'pq.delivery', '--value', '"repo"', '--said', '결과물은 레포에 넣어 줘']);
  ok(cor.status === 0 && /가중치 5/.test(cor.stdout) && /규칙 R-/.test(cor.stdout), 'correct: 수정 요청 한 번(가중치 5)으로 바로 규칙');
  const sg = RC(['suggest', '--from', rcF]);
  ok(sg.status === 0 && /pq\.delivery: 짐작한 값 대신 \[?'repo'\]?/.test(sg.stdout), 'suggest: 짐작한 추천(artifact)을 수정 요청 규칙(repo)이 이김');
  const cs = spawnSync(PY, [...PYARGS, path.join(HERE, 'check_store.py'), '--no-summary'], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  ok(cs.status === 0 && /대화 추천: 기록 \d+건/.test(cs.stdout), 'check_store: 대화 추천 기록·규칙 검사 통과');
  const fileD = path.join(tmp, 'out', '01_제작인터뷰_추천2.html');
  build(['--lecture', 'demo2', '--mode', 'interview', '--out', fileD]);
  { // 지난 프로젝트(MP4)를 본보기로, 옛 답 format:'pdf' 를 불러오면 물려받은 파일 형식을 지우고 다시 고르게(R28 코덱스 1)
    const oldA = path.join(tmp, 'old_pdf_answers.json'); writeJson(oldA, {dimensions: {format: 'pdf'}});
    const fileO = path.join(tmp, 'out', '01_옛답.html'); build(['--lecture', 'demo3', '--mode', 'interview', '--like', 'demo_expo', '--answers', oldA, '--out', fileO]);
    const o = open(fileO, false);
    ok(!(o.w.PE.state.dimensions.file_format || []).length && o.w.PE.state.dimensions.format_was === 'pdf', '옛 PDF 답 + 본보기 MP4: 물려받은 파일 형식을 지우고 옛 형식 표시를 남김 (' + JSON.stringify(o.w.PE.state.dimensions.file_format) + ')');
  }
  const o2 = open(fileD, false);
  o2.w.PE.view('dashboard');
  ok(/60%/.test(o2.d.querySelector('#recodash').textContent) && !o2.d.querySelector('#recopanel') && o2.errors.length === 0, '다음 인터뷰 대시보드: 지금까지 적중률 60% · 추천 없이 열면 요약판 없음');
  // 작업 여건: 넓은 화면에서는 차분하게(calm) 3번, 휴대폰에서는 경쾌하게(lively) 3번 → 확실한 단서(기기) → 페이지가 열린 자리의 기기로 고른다
  ok(p.context && p.context.device === '넓은화면' && Number.isInteger(p.context.local_hour) && p.context.client === 'file', '제출 JSON context: 작업 여건(기기 · 시간 · 요일 · 여는 방식)');
  const logF = path.join(store, 'knowledge', 'recommend_log.json');
  const lg = JSON.parse(fs.readFileSync(logF, 'utf8'));
  const ev = (proj, day, dev, v) => ({run: proj + '@x', date: '2026-01-0' + day, project: proj, kind: 'interview', signals: ['tag:강의', 'ctx:기기=' + dev], weight: 1, key: 'asp.P1.1.energy', recommended: null, final: v, outcome: 'answered'});
  lg.events.push(ev('w1', 1, '넓은화면', 'calm'), ev('w2', 2, '넓은화면', 'calm'), ev('w3', 3, '넓은화면', 'calm'), ev('m1', 4, '휴대폰', 'lively'), ev('m2', 5, '휴대폰', 'lively'), ev('m3', 6, '휴대폰', 'lively'));
  fs.writeFileSync(logF, JSON.stringify(lg, null, 1));
  const ln = RC(['learn']);
  const stt = RC(['stats']);
  ok(ln.status === 0 && /asp\.P1\.1\.energy: 같은 칸이 2가지로 끝남 → 작업 여건·상황 차이로 판단 — 단서 ctx:기기=/.test(stt.stdout), 'learn · stats: 같은 칸이 갈린 까닭을 작업 여건(기기)으로 판단');
  const fileX = path.join(tmp, 'out', '01_제작인터뷰_여건.html');
  const rx = spawnSync(PY, [...PYARGS, path.join(HERE, 'build_interview.py'), '--lecture', 'demo3', '--mode', 'interview', '--out', fileX, '--recommend', rcF], {encoding: 'utf8', env: Object.assign({}, process.env, ENV)});
  ok(rx.status === 0 && /작업 여건 규칙 [1-9]/.test(rx.stderr), 'build --recommend: 작업 여건 규칙을 페이지에 넣음 (' + ((rx.stderr.match(/작업 여건 규칙 \d+개/) || [''])[0]) + ')');
  const openAs = narrow => { const errs = []; const dm = new JSDOM(fs.readFileSync(fileX, 'utf8'), {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/',
    beforeParse(win) { win.scrollTo = () => {}; win.addEventListener('error', e => errs.push(e.message)); win.matchMedia = q => ({matches: narrow && /max-width/.test(q), addEventListener() {}, removeEventListener() {}}); }}); return {w: dm.window, errs}; };
  const wide = openAs(false), phone = openAs(true);
  const en = o => o.w.PE.state.aspects['P1.1.energy'] || {};
  ok(en(wide).value === 'calm' && en(phone).value === 'lively' && wide.errs.length + phone.errs.length === 0, `열린 자리의 작업 여건으로 고름: 넓은 화면 → ${en(wide).value} · 휴대폰 → ${en(phone).value}`);
  phone.w.PE.go(phone.w.PE.screens.findIndex(x => x.id === 'P1'));
  const ec = phone.w.document.querySelector('#screen [data-drop="aspect:P1.1.energy"] .recoline');
  ok(ec && /작업 여건/.test(ec.textContent) && /지금 작업 여건/.test(ec.textContent), '카드: 「대화 추천」 이유에 작업 여건 규칙과 근거 표시');
  // 질문 은행 v3 → v4: P2.6 의 파일 형식 조건(v3 가 더한 것)만 빠진다
  const mg = spawnSync(PY, [...PYARGS, '-c', 'import sys,json; sys.path.insert(0, sys.argv[1]); import upgrade_store as U; q={"version":3,"categories":[],"aspects":[{"id":"P2.6.a","sub":"P2.6","when":{"material_type":["slides"],"file_format":["html","mp4","other"]}},{"id":"P2.6.b","sub":"P2.6","when":{"file_format":["pptx"]}}]}; n,_=U.migrate_qs(q); print(json.dumps(n["aspects"]))', HERE], {encoding: 'utf8'});
  const ma = JSON.parse(mg.stdout || '[]');
  ok(ma.length === 2 && !ma[0].when && ma[0].applies_when.material_type.join() === 'slides' && !ma[0].applies_when.file_format && ma[1].when.file_format.join() === 'pptx', 'upgrade v4: v3 가 더한 파일 형식 조건만 빼고(콘텐츠 형태는 applies_when), 사용자가 단 다른 조건은 그대로');
}
// 5) 빈 저장소(starter) — 처음 설치한 사람
{
  const fresh = path.join(tmp, 'fresh'); fs.mkdirSync(fresh);
  const fileF = path.join(tmp, 'out', '01_빈저장소.html');
  build(['--lecture', 'demo', '--out', fileF], {TASTE_LOOP_PROJECT: fresh, CLAUDE_PROJECT_DIR: fresh, TASTE_LOOP_STORE: ''});
  const {w, errors} = open(fileF, false);
  const PE = w.PE;
  ok(PE.store.projects.length === 0 && Object.keys(PE.store.choices).length === 0 && PE.store.design_refs.length >= 20, '빈 저장소: 개인 기록 0 · 레퍼런스 서비스만');
  for (let i = 0; i < PE.screens.length; i++) PE.go(i);
  PE.view('dashboard'); PE.view('store', 'entries'); PE.view('flow');
  ok(errors.length === 0, '빈 저장소: 모든 화면 오류 없음');
}
// 6) 가짜 db 제출·내려받기 + 검토·구성 모드
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  {
    const docStore = path.join(tmp, 'document-store');
    fs.cpSync(store, docStore, {recursive: true});
    const catalog = JSON.parse(fs.readFileSync(path.join(docStore, 'questions.json'), 'utf8'));
    if (!catalog.aspects.some(a => a.id === 'P1.2.delivery')) {
      catalog.aspects.push({id: 'P1.2.delivery', sub: 'P1.2', type: 'single', text: '전달 방식',
        options: [{id: 'document', label: '문서'}, {id: 'other', label: '기타', free: true}]});
    }
    writeJson(path.join(docStore, 'questions.json'), catalog);
    const env = {...ENV, TASTE_LOOP_STORE: docStore};
    const file = path.join(tmp, 'document-interview.html');
    build(['--lecture', 'doc_demo', '--mode', 'interview', '--out', file], env);
    const initial = open(file, true);
    const ui = initial.w.PE;
    ui.go(ui.screens.findIndex(s => s.id === 'TU'));
    const button = label => [...initial.d.querySelectorAll('#document-styles button')].find(b => b.textContent === label);
    const edit = (element, value) => {
      if (Array.isArray(value)) {
        for (const opt of element.options) opt.selected = value.includes(opt.value);
      } else element.value = value;
      element.dispatchEvent(new initial.w.Event(element.tagName === 'SELECT' ? 'change' : 'input'));
    };
    button('문서 추가').click();
    const first = selector => initial.d.querySelector('#document-styles fieldset ' + selector);
    edit(first('input'), '보고서');
    edit(first('label:nth-child(2) input'), '교사와 학생');
    const bands = ['early_child_g3', 'elementary_g4_g6', 'middle_g1_g3', 'high_g1_g3', 'adult_nonmajor', 'adult_major'];
    ok(bands.every(id => {
      edit(first('[data-field="audience_band"]'), id);
      return ui.payload().document_styles[0].audience_band === id;
    }), '여섯 독자층을 실제 선택해 독립 ID로 내보냄');
    edit(first('[data-dimension="audience_age"]'), ['high','other']);
    edit(first('[data-dimension="audience_age_primary"]'), 'high');
    edit(first('[data-field="audience_age_other"]'), '야간 학급');
    edit(first('[data-aspect="P1.2.delivery"]'), 'other');
    edit(first('[data-field="delivery_other"]'), '질의 뒤 서면 답변');
    const phrasing = first('[data-aspect="P1.4.ai_phrasing"]');
    edit(phrasing, ['past_ending']);
    edit(phrasing, ['past_ending','none']);
    ok(ui.payload().document_styles[0].language['P1.4.ai_phrasing'].join() === 'none', '문서별 다중 선택에서 해당 없음은 단독 선택');
    edit(phrasing, ['connectives','past_ending']);
    edit(first('[data-field="note"]'), '첫 줄 | 원문\n둘째 줄');
    const id = ui.payload().document_styles[0].document_id;
    edit(first('input'), '최종 보고서');
    button('문서 추가').click();
    const second = initial.d.querySelectorAll('#document-styles fieldset')[1];
    edit(second.querySelector('input'), '일지');
    edit(second.querySelector('[data-field="audience_band"]'), 'middle_g1_g3');
    const before = ui.payload().document_styles;
    ok(/^doc-[a-f0-9-]{36}$/.test(id) && id === before[0].document_id && before[1].document_id !== id, '새 행과 이름 변경 시 문서 식별 유지');
    const storage = Object.fromEntries(Object.keys(initial.w.localStorage).map(k => [k, initial.w.localStorage.getItem(k)]));
    const reopened = open(file, true, storage);
    const restored = reopened.w.PE;
    restored.go(restored.screens.length - 1);
    await restored.submit();
    const exported = reopened.calls.add[0];
    ok(JSON.stringify(exported.document_styles) === JSON.stringify(before), '다시 열린 답변과 실제 제출의 문서 선택·원문 일치');
    const row = exported.document_styles[0];
    ok(row.audience_band === 'adult_major' && row.reader === '교사와 학생' && row.dimensions.audience_age_primary === 'high'
      && row.dimensions.audience_age_other === '야간 학급' && row.dimensions.audience_age.join() === 'high,other'
      && row.language['P1.4.ai_phrasing'].length === 2 && row.delivery_other === '질의 뒤 서면 답변'
      && row.note === '첫 줄 | 원문\n둘째 줄' && before[1].language['P1.2.delivery'] === undefined, '독자·나이·주 대상·다중 문체·직접 입력 독립 보존');
    const heading = reopened.d.querySelector('#screen b[data-document-id="' + id + '"]');
    ok(heading.textContent === '최종 보고서' && heading.nextElementSibling.textContent.includes('성인 전공자'), '미리보기의 제목과 독자층을 식별자로 대조');
    const answersFile = path.join(proj, 'doc_demo', 'materials', 'answers.json');
    const planFile = path.join(tmp, 'document-plan.md');
    writeJson(answersFile, exported);
    const convert = spawnSync(PY, [...PYARGS, path.join(HERE, 'answers_to_plan.py'), '--lecture','doc_demo',
      '--answers', answersFile, '--out', planFile], {encoding: 'utf8', env: {...process.env, ...env}});
    const plan = convert.status === 0 && fs.readFileSync(planFile, 'utf8');
    ok(plan && ['최종 보고서','교사와 학생','야간 학급','성인 전공자','질의 뒤 서면 답변','첫 줄 | 원문','둘째 줄','일지'].every(v => plan.includes(v)),
      'GUI 제출 JSON을 계획으로 변환한 뒤 문서별 이름과 직접 입력 대조 ' + (convert.stderr || ''));
    const stateKey = Object.keys(storage).find(k => JSON.parse(storage[k])?.document_styles);
    const legacy = JSON.parse(storage[stateKey]);
    legacy.document_styles = [{document:'한글 문서', reader:'학생'}, {document:'같은 제목', reader:'교사'}, {document:'같은 제목', reader:'학부모'}];
    const old = open(file, true, {[stateKey]:JSON.stringify(legacy)});
    await old.w.PE.documentReady;
    const migrated = old.w.PE.state.document_styles;
    const digest = require('node:crypto').createHash('sha256').update('한글 문서').digest('hex');
    ok(migrated[0].document_id === 'doc-' + digest && !migrated[1].document_id && !migrated[2].document_id,
      '구형 고유 이름은 UTF-8 지문으로 이관하고 중복 두 행은 구분 대기');
    old.w.PE.go(old.w.PE.screens.length - 1);
    await old.w.PE.submit();
    ok(!old.calls.add.length && old.d.querySelector('#msg').textContent.includes('구분'), '중복 구형 이름의 수신 차단과 원래 독자 두 명 보존');
    initial.w.close(); reopened.w.close(); old.w.close();
  }
  const {w, d, calls} = open(fileA, true);
  w.PE.go(w.PE.screens.length - 1);
  d.querySelector('#submit').click(); await wait(50);
  ok(calls.add.length === 1 && calls.add[0].client === 'artifact', 'db: answers.add (client=artifact)');
  d.querySelector('#dl').click(); await wait(50);
  ok(calls.save.length === 1 && /01_제작인터뷰_답변\.json$/.test(calls.save[0].filename), 'downloads.save');
  { // 다른 창이 같은 인터뷰를 고치면 이 창도 그 답으로 — 옛 답으로 덮지 않음(R21 코덱스 2)
    w.PE.save();
    const key = [...Array(w.localStorage.length).keys()].map(i => w.localStorage.key(i)).find(k => { try { return !!JSON.parse(w.localStorage.getItem(k)).dimensions; } catch (e) { return false; } });
    const other = JSON.parse(w.localStorage.getItem(key)); other.overall = '다른 창에서 쓴 글';
    w.localStorage.setItem(key, JSON.stringify(other));
    let fld = null; for (let i = 0; i < w.PE.screens.length && !fld; i++) { w.PE.go(i); fld = d.querySelector('#screen [data-sync="dim:must_include"]'); }
    other.dimensions = Object.assign({}, other.dimensions, {must_include: '다른 창의 글'});
    const tplRef = w.PE.state.tpl;
    w.PE.tree.open('refs'); w.PE.tree.open('refs.memo'); const nr = d.querySelector('#nr-text'); if (nr) { nr.value = '아직 추가하지 않은 메모'; nr.focus(); }
    w.dispatchEvent(new w.StorageEvent('storage', {key, newValue: JSON.stringify(other)}));
    ok(w.PE.state.tpl === tplRef, '두 창: 받은 답을 제자리에 합침(하위 객체 그대로)');
    fld = d.querySelector('#screen [data-sync="dim:must_include"]');
    ok(fld && fld.value === '다른 창의 글', '두 창: 화면의 글 칸도 받은 답으로 맞춤 — 옛 글에 이어 써서 덮지 않음(R23 클로드 1)');
    ok(nr && d.querySelector('#nr-text') && d.querySelector('#nr-text').value === '아직 추가하지 않은 메모', '두 창: 다른 창의 저장을 받아 다시 그려도 아직 추가하지 않은 새 메모 입력이 남음(R22 코덱스 1)');
    w.PE.go(w.PE.screens.length - 1);
    if (d.querySelector('#nr-text')) d.querySelector('#nr-text').value = '';
    { const t = {a: {b: 1}, arr: [{id: 'x', v: 1}], z: 1}, ra = t.a, rx = t.arr[0];
      w.PE.mergeInto(t, {a: {b: 2}, arr: [{id: 'x', v: 2}, {id: 'y'}]});
      ok(t.a === ra && ra.b === 2 && t.arr[0] === rx && rx.v === 2 && t.arr.length === 2 && !('z' in t), '두 창: 받은 답을 제자리에 합쳐 화면이 붙든 하위 객체가 떨어지지 않음(R22 코덱스 6)'); }
    w.PE.state.notes = '이 창에서 쓴 메모'; w.PE.save();
    const fin = JSON.parse(w.localStorage.getItem(key));
    ok(fin.overall === '다른 창에서 쓴 글' && fin.notes === '이 창에서 쓴 메모', '두 창: 다른 창의 수정 뒤 이 창에서 고쳐도 둘 다 남음');
    w.PE.state.overall = ''; w.PE.state.notes = ''; w.PE.save();
  }
  { // id 없는 미저장 입력(「더 넣을 쪽」)도 다시 그린 뒤 남고 포커스 · 커서도 그대로(R24 코덱스 1 · 5)
    const key = [...Array(w.localStorage.length).keys()].map(i => w.localStorage.key(i)).find(k => { try { return !!JSON.parse(w.localStorage.getItem(k)).dimensions; } catch (e) { return false; } });
    let er = null; for (let i = 0; i < w.PE.screens.length && !er; i++) { w.PE.go(i); er = [...d.querySelectorAll('#screen input')].find(x => /^더 넣을 쪽/.test(x.placeholder || '')); }
    if (er) {
      er.value = '연차별 일정표'; er.focus(); er.setSelectionRange(2, 4);
      const other = JSON.parse(w.localStorage.getItem(key)); other.overall = '다른 창';
      w.localStorage.setItem(key, JSON.stringify(other)); w.dispatchEvent(new w.StorageEvent('storage', {key, newValue: JSON.stringify(other)}));
      const er2 = [...d.querySelectorAll('#screen input')].find(x => /^더 넣을 쪽/.test(x.placeholder || ''));
      ok(er2 && er2 !== er && er2.value === '연차별 일정표' && d.activeElement === er2 && er2.selectionStart === 2, '두 창: id 없는 미저장 입력도 남고 포커스 · 커서 그대로');
      w.PE.state.overall = ''; w.PE.save();
    } else ok(false, '「더 넣을 쪽」 칸을 찾지 못함');
    w.PE.go(w.PE.screens.length - 1);
  }
  { // 다른 창이 비운 답은 이 창 화면에도 비어 보임 — 답에 든 칸의 옛 글을 되살리지 않음(R25 클로드 1)
    const key = [...Array(w.localStorage.length).keys()].map(i => w.localStorage.key(i)).find(k => { try { return !!JSON.parse(w.localStorage.getItem(k)).dimensions; } catch (e) { return false; } });
    const refsBak = w.PE.state.references;
    w.PE.state.references = [{id: 'rOld', where: 'https://example.org/old', note: 'B 의 옛 글', follow: []}]; w.PE.save(); w.PE.go(1);
    const had = [...d.querySelectorAll('#screen textarea, #screen input')].some(t => t.value === 'B 의 옛 글');
    const other = JSON.parse(w.localStorage.getItem(key)); other.references = [{id: 'rOld', where: '', note: '', follow: []}];
    w.localStorage.setItem(key, JSON.stringify(other)); w.dispatchEvent(new w.StorageEvent('storage', {key, newValue: JSON.stringify(other)}));
    ok(had && ![...d.querySelectorAll('#screen textarea, #screen input')].some(t => t.value === 'B 의 옛 글' || t.value === 'https://example.org/old') && w.PE.state.references[0].note === '', '두 창: 다른 창이 비운 칸의 옛 글이 이 창 화면에 되살아나지 않음(R25 클로드 1)');
    w.PE.state.references = refsBak; w.PE.save(); w.PE.go(w.PE.screens.length - 1);
  }
  { // 다른 창에서 줄을 지운 뒤 이 창에서 다른 줄을 지워도 맞는 줄이 빠짐(R23 코덱스 1)
    const key = [...Array(w.localStorage.length).keys()].map(i => w.localStorage.key(i)).find(k => { try { return !!JSON.parse(w.localStorage.getItem(k)).dimensions; } catch (e) { return false; } });
    const refsBak = w.PE.state.references;
    w.PE.state.references = ['A', 'B', 'C'].map(x => ({id: 'r' + x, where: 'https://example.org/' + x, note: x, follow: []})); w.PE.save();
    w.PE.go(1);
    const other = JSON.parse(w.localStorage.getItem(key)); other.references = other.references.filter(r => r.id !== 'rA');
    w.localStorage.setItem(key, JSON.stringify(other)); w.dispatchEvent(new w.StorageEvent('storage', {key, newValue: JSON.stringify(other)}));
    const rowB = [...d.querySelectorAll('#screen [data-act="delref"]')].find(b => { const r = b.closest('.refitem') || b.parentElement.parentElement; return r && [...r.querySelectorAll('input')].some(i => /\/B$/.test(i.value)); });
    if (rowB) { rowB.click(); ok(w.PE.state.references.map(r => r.id).join() === 'rC', '두 창: 다른 창에서 A 를 지운 뒤 이 창에서 B 를 지우면 C 가 남음 (' + w.PE.state.references.map(r => r.id).join() + ')'); }
    else ok(false, '레퍼런스 빼기 단추를 찾지 못함');
    w.PE.state.references = refsBak; w.PE.save(); w.PE.go(w.PE.screens.length - 1);
  }
  { // 자동 복사가 막히면 손으로 고를 글은 지금 답(R20 코덱스 2)
    w.PE.state.overall = '정리 화면을 연 뒤 바꾼 글';
    Object.defineProperty(w.navigator, 'clipboard', {value: {writeText: () => Promise.reject(new Error('blocked'))}, configurable: true});
    d.querySelector('#copy').click(); await wait(30);
    ok(d.querySelector('#json').textContent.includes('정리 화면을 연 뒤 바꾼 글'), '복사 막힘: 고를 글이 지금 답');
    w.PE.state.overall = '';
  }
  w.PE.go(1); // 「레퍼런스만 먼저 보내기」 → db 저장 · 내려받기(이름 _레퍼런스)
  d.querySelector('#addref').click();
  const ri = d.querySelector('#refs0 input.where'); ri.value = 'D:/자료/참고_발표자료.pdf'; ri.dispatchEvent(new w.Event('input', {bubbles: true}));
  d.querySelector('#refsend').click();
  ok(!d.querySelector('#refsendbox').hidden && /"stage": "references"/.test(d.querySelector('#rjson').textContent), '레퍼런스만 먼저 보내기 → 제출 상자(JSON 미리 보기)');
  d.querySelector('#rsubmit').click(); await wait(50);
  d.querySelector('#rdl').click(); await wait(50);
  ok(calls.add.length === 2 && calls.add[1].stage === 'references' && calls.add[1].references[0].where === 'D:/자료/참고_발표자료.pdf' && calls.save.length === 2 && /01_제작인터뷰_답변_레퍼런스\.json$/.test(calls.save[1].filename), 'db · downloads: stage references, 파일 이름 _레퍼런스');
  const specR = path.join(tmp, 'review.json');
  writeJson(specR, {items: [{id: 's1', title: '장면 1'}, {id: 's2', title: '장면 2'}]});
  const fileR = path.join(tmp, 'out', '03_검토.html');
  build(['--lecture', 'demo', '--mode', 'review', '--spec', specR, '--out', fileR, '--artifact']);
  ok(fs.readFileSync(fileR, 'utf8').startsWith('<title>'), '게시용은 <title>로 시작');
  const {w: wr, d: dr, errors: er} = open(fileR, false);
  wr.PE.go(1);
  Array.from(dr.querySelectorAll('#screen .btn')).find(x => x.textContent.includes('싫다')).click();
  const memo = dr.querySelector('#screen textarea'); memo.value = '칩 전에 쓴 메모'; memo.dispatchEvent(new wr.Event('input'));
  Array.from(dr.querySelectorAll('#screen .chip')).find(x => x.textContent === '글이 AI스럽다').click();
  ok(wr.PE.payload().items.s1.reasons.includes('ai_text') && er.length === 0, '검토: 👎 + 이유 칩');
  ok(wr.PE.payload().items.s1.note === '칩 전에 쓴 메모', '검토: 메모를 쓴 뒤 이유 칩을 눌러도 메모 남음(R17 클로드 1)');
  const specS = path.join(tmp, 'structure.json');
  writeJson(specS, {items: [{id: 'A', title: '구성안 A', chapters: ['서론', '결과']}, {id: 'B', title: '구성안 B', chapters: ['문제', '해결', '결과']}]});
  const fileS = path.join(tmp, 'out', '02_구성.html');
  build(['--lecture', 'demo', '--mode', 'structure', '--spec', specS, '--out', fileS]);
  const {w: ws, d: ds} = open(fileS, false);
  ws.PE.go(1);
  Array.from(ds.querySelectorAll('#screen .opt')).find(x => x.textContent === '구성안 A').click();
  Array.from(ds.querySelectorAll('#screen .chip')).find(x => x.textContent === '▼').click();
  Array.from(ds.querySelectorAll('#screen .opt')).find(x => x.textContent === '구성안 B').click();
  ok(!ws.PE.state.items.order && !ws.PE.state.items.removed, '구성: 다른 안으로 바꾸면 앞 안의 순서 · 뺀 챕터를 넘기지 않음(R18 코덱스 2)');
  Array.from(ds.querySelectorAll('#screen .chip')).find(x => x.textContent === '▼').click();
  const ps = ws.PE.payload();
  ok(ps.items.chosen === 'B' && ps.items.order[0] === 1, '구성: 선택·순서 바꾸기');
  console.log(fails ? `실패 ${fails}개` : '오류 없음');
  fs.rmSync(tmp, {recursive: true, force: true});
  process.exit(fails ? 1 : 0);
})();
