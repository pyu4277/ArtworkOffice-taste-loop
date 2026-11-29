#!/usr/bin/env node
// 여러 개 고르기 인터록 시험 — GUI-Interview.html 의 인터록 함수만 꺼내 진짜 질문 데이터(취향 저장소)로 돌린다(jsdom 없이).
// 사용법: node check_locks.js selftest   (scripts/check-tools.py 의 locks 묶음이 부른다)

const fs = require('fs'), vm = require('vm');
const root = require('path').resolve(__dirname, '..', '..', '..', '..');
const html = fs.readFileSync(root + '/.claude/skills/ArtworkOffice-taste-loop/GUI-Interview.html', 'utf8');
const scripts = [...html.matchAll(/<script(?![^>]*src)[^>]*>([\s\S]*?)<\/script>/g)].map(m => m[1]);
for (const s of scripts) { try { new vm.Script(s); } catch (e) { console.log('FAIL 문법', e.message); process.exit(1); } }
console.log('OK 스크립트 문법', scripts.length);
const main = scripts.find(s => s.includes('function lockClash'));
const a = main.indexOf('const lockOpts'), b = main.indexOf('// ---------- 답 기록');
const body = main.slice(a, main.indexOf('\n', main.indexOf('function lockHead')) + 1);
const lh = main.indexOf('function lockHead'); const NL = String.fromCharCode(10); const lockEnd = main.indexOf(NL + '}', lh) + 2;
const code = main.slice(a, lockEnd);
const D = JSON.parse(fs.readFileSync(root + '/.claude/ArtworkOffice-taste-loop-data/dimensions.json', 'utf8'));
const Q = JSON.parse(fs.readFileSync(root + '/.claude/ArtworkOffice-taste-loop-data/questions.json', 'utf8'));
const toasts = [];
const ctx = {state: {dimensions: {}, aspects: {}, project: {}}, asArr: v => v == null || v === '' ? [] : (Array.isArray(v) ? v : [v]), toast: m => toasts.push(m),
  esc: s => String(s), hidden: new Set(), cleanAnswers: () => ({aspects: Object.fromEntries(Object.entries(ctx.state.aspects).filter(([k]) => !ctx.hidden.has(k)))}) /* 제출과 같은 답 — 무엇이 숨는지는 check_interview.js 가 봄 */, dimById: Object.fromEntries(D.dimensions.map(d => [d.id, d])), SPEC: {questions: Q, dimensions: D}};
vm.createContext(ctx); vm.runInContext(code + '\nthis.T = {multiToggle, lockClashes, lockHint, lockHead, lockAssign, crossClashes};', ctx);
const T = ctx.T, dim = id => D.dimensions.find(d => d.id === id), asp = id => Q.aspects.find(x => x.id === id), pq = id => Q.project_questions.find(x => x.id === id);
let fail = 0; const ok = (c, m) => { console.log((c ? 'OK   ' : 'FAIL ') + m); if (!c) fail++; };
const eq = (x, y) => JSON.stringify(x) === JSON.stringify(y);
ok(eq(T.multiToggle(dim('audience_needs'), ['foreign', 'access'], 'none'), ['none']), '특수 요구: 없음 → 나머지 빠짐');
ok(eq(T.multiToggle(dim('audience_needs'), ['none'], 'foreign'), ['foreign']), '특수 요구: 다른 것 → 없음 빠짐');
ok(eq(T.multiToggle(dim('sources'), ['user_docs', 'gen_full'], 'gen_none'), ['user_docs', 'gen_none']), '원자료: 생성 셋 중 하나만');
ok(eq(T.multiToggle(dim('sources'), ['user_docs', 'web_search_ok'], 'none'), ['web_search_ok', 'none']), '원자료: 원자료 없음 ↔ 사용자 자료');
ok(eq(T.multiToggle(dim('sources'), ['user_docs'], 'user_photos'), ['user_docs', 'user_photos']), '원자료: 사용자 자료끼리는 함께');
ok(eq(T.multiToggle(dim('series'), ['single', 'compile'], 'part'), ['compile', 'part']), '시리즈: 단독 · 일부 · 새 시리즈 하나만, 엮기는 함께');
ok(eq(T.multiToggle(dim('other_agents'), ['codex', 'gemini'], 'auto'), ['codex', 'gemini', 'auto']), '에이전트: 알아서는 다른 것과 함께(지난 프로젝트 기록 codex + auto)');
ok(eq(T.multiToggle(dim('other_agents'), ['codex', 'auto'], 'none'), ['none']), '에이전트: Claude Code만은 혼자');
ok(eq(T.multiToggle(dim('other_agents'), ['codex'], 'gemini'), ['codex', 'gemini']), '에이전트: 코덱스 + 제미나이 함께');
ok(eq(T.multiToggle(dim('length'), ['t_50', 'doc_5'], 'doc_20'), ['t_50', 'doc_20']), '길이: 문서 묶음 하나만, 발표는 그대로');
ctx.state.dimensions.file_format = ['html'];
ok(eq(T.multiToggle(dim('orientation'), ['landscape'], 'portrait'), ['portrait']), '방향: 형식 하나면 하나만');
ok(eq(T.multiToggle(dim('format'), ['w169'], 'w43'), ['w43']), '크기: 형식 하나면 하나만');
ctx.state.dimensions.file_format = ['html', 'hwpx'];
ok(eq(T.multiToggle(dim('orientation'), ['landscape'], 'portrait'), ['landscape', 'portrait']), '방향: 형식 둘이면 함께');
ok(eq(T.multiToggle(dim('format'), ['w169', 'a4p'], 'w43'), ['a4p', 'w43']), '크기: 형식 둘이면 형식마다 하나 — HTML 16:9 → 4:3 으로 바뀌고 한글 A4 는 그대로');
ok(eq(T.multiToggle(dim('format'), ['w169'], 'a4p'), ['w169', 'a4p']), '크기: HTML 16:9 + 한글 A4 세로 함께');
ok(eq(T.multiToggle(dim('format'), ['a4p'], 'a3'), ['a3']), '크기: 한글에 A4 와 A3 는 하나(둘 다 한글에 맞음)');
ctx.state.dimensions.file_format = ['pptx', 'audio'];
ok(eq(T.multiToggle(dim('orientation'), ['landscape'], 'portrait'), ['portrait']), '방향: PPT + 음성은 화면 형식 하나 → 하나만(R01 #6)');
ok(eq(T.multiToggle(dim('format'), ['w169'], 'w43'), ['w43']), '크기: PPT + 음성 → 하나만(R01 #6)');
ok(eq(T.multiToggle(pq('delivery'), 'repo', 'sendfile'), ['repo', 'sendfile']), '전달: 옛 답(문자열) 이어 씀(R01 #1)');
ok(eq(T.multiToggle(pq('delivery'), 'repo', 'repo'), []), '전달: 옛 답(문자열) 다시 누르면 뺌');
ctx.state.dimensions.file_format = ['html', 'hwpx'];
ok(T.lockClashes(dim('orientation'), ['landscape', 'portrait']).length === 0, '충돌 없음(형식 둘)');
ctx.state.dimensions.file_format = ['html'];
ok(T.lockClashes(dim('orientation'), ['landscape', 'portrait']).length === 1, '형식을 하나로 줄이면 충돌 표시');
ok(eq(T.multiToggle(dim('file_format'), ['html'], 'hwpx'), ['html', 'hwpx']), '파일 형식: 진짜 여러 개');
ok(eq(T.multiToggle(asp('P4.4.edu_devices'), ['quiz', 'summary'], 'none'), ['none']), '교육 장치: 없음 혼자');
ok(eq(T.multiToggle(pq('delivery'), ['repo', 'sendfile'], 'all'), ['all']), '전달: 모두는 혼자');
ok(eq(T.multiToggle(pq('delivery'), ['repo'], 'artifact'), ['repo', 'artifact']), '전달: 레포 + 게시 함께');
ok(T.multiToggle(dim('audience_needs'), ['access'], 'access').length === 0, '다시 누르면 뺌');
ok(toasts.length > 0 && toasts[0].includes('뺐습니다'), '뺀 것을 알림: ' + toasts[0]);
console.log('힌트 예: ' + T.lockHint(dim('length')));
console.log('힌트 예: ' + T.lockHint(dim('sources')));
console.log('힌트 예: ' + T.lockHint(dim('orientation')));
// 결과물마다 하나 — 고른 값 전체를 형식에 짝지음(교차 검토 R02 클로드 1)
ctx.state.dimensions.file_format = ['html', 'pptx'];
ok(eq(T.multiToggle(dim('format'), ['w169'], 'w43'), ['w169', 'w43']), '크기: HTML + PPT 에 16:9 · 4:3 은 함께(형식마다 하나로 짝지음)');
ok(T.lockClashes(dim('format'), ['v916', 'a4p', 'w169']).length === 1, '크기: HTML + PPT 에 9:16 · A4 세로 · 16:9 셋은 충돌(둘에 셋)');
ok(eq(T.multiToggle(dim('format'), ['w169', 'w43'], 'v916'), ['w43', 'v916']), '크기: 셋째 값을 넣으면 같은 형식에 맞는 옛 값부터 뺌');
ctx.state.dimensions.file_format = ['docx', 'hwpx'];
ok(eq(T.multiToggle(dim('format'), ['a4p'], 'a4l'), ['a4p', 'a4l']), '크기: 워드 + 한글에 A4 세로 · 가로는 함께');
const asg = T.lockAssign(dim('format'), ['a4p', 'a4l']);
ok(asg && asg.a4p !== asg.a4l, '짝지음: A4 세로 · 가로가 서로 다른 형식에 ' + JSON.stringify(asg));
// 질문끼리 어긋남 — 말투 개조식 ↔ 글 양식 대화형
ctx.state.aspects = {'P1.1.formality': {choice: 'new', value: 'outline'}, 'P1.2.form': {choice: 'new', value: 'dialogue'}};
ok(T.crossClashes().length === 1, '교차: 말투 개조식 + 글 양식 대화형은 어긋남');
ctx.state.aspects['P1.2.form'] = {choice: 'new', value: 'outline'};
ok(T.crossClashes().length === 0, '교차: 말투 개조식 + 글 양식 개조식은 맞음');
ctx.state.aspects['P1.1.formality'] = {choice: 'skip'};
ok(T.crossClashes().length === 0, '교차: 「제외」한 질문은 보지 않음');
ctx.state.aspects = {'P1.1.formality': {choice: 'new', value: 'outline'}, 'P1.2.form': {choice: 'new', value: 'dialogue'}}; ctx.hidden.add('P1.2.form');
ok(T.crossClashes().length === 0, '교차: 지금 조건에 숨은 질문의 답은 보지 않음(제출에서 빠지는 답, R31 코덱스 4)'); ctx.hidden.clear();
if (!fail) console.log('자체 시험 통과'); process.exit(fail ? 1 : 0);
