#!/usr/bin/env node
'use strict';
// 말씀 분류(1.16.0) — 사용자 말씀이 들어올 때(UserPromptSubmit) 「네 칸으로 나눠 보여 드린다」 를 AI 에게 알린다.
// 답이 끝날 때(Stop, 1.18.0)는 방금 드린 글을 글자 그대로 현황판에 잇게 한다(build_board.py --answer) — AI 가 줄이거나 나눠 쓰지 않게.
// 오르카 세션이면 현황판 전송 창구(1.22.0, board_link.py)를 이 세션 것으로 켜 둔다 — 현황판의 「전송」 이 이 세션으로 온다.
// 그 전송이 오르카 메시지로 오면 「사용자가 현황판에서 고르신 것」 이라고 알린다(창구가 남긴 기록으로).
// 말씀 분류를 쓰는 작업폴더가 없으면 아무 말도 하지 않는다. 어떤 오류에도 작업을 막지 않는다.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn, spawnSync } = require('node:child_process');

const DAYS = 14; // 이만큼 손대지 않은 작업폴더는 끝난 것으로 보고 말하지 않는다
const BINS = { put: '결과물에', keep: '지키기', own: '우리끼리', side: '따로' };
const JOBS = { base: '백그라운드', work: '프로젝트', gain: '기능보완', grow: '진화' }; // 작업 종류
const NOT_PERSON = /^\s*(?:<task-notification>|You have \d+ orchestration message|You are a worker started by Orca)/; // 프로그램이 보낸 글

function books(dir, depth) {
  const here = path.join(dir, 'materials', '말씀분류', '00_말씀분류.json');
  const own = fs.existsSync(here) ? [here] : [];
  if (!depth) return own;
  return own.concat(fs.readdirSync(dir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !/^[.]|^node_modules$/.test(d.name))
    .flatMap((d) => { try { return books(path.join(dir, d.name), depth - 1); } catch { return []; } }));
}

function moved(file) {
  try {
    return (JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')).pieces || []).flatMap((p) => (p.board === true ? ['bin'] : p.board || []).map((side) => `${p.n} ${side === 'job' ? JOBS[p.job] : BINS[p.bin]}`)).join(', ');
  } catch { return ''; } // 깨진 기록은 sayings.py 가 알린다
}

// 이 작업폴더의 현황판 데이터와 도구(그 레포의 것, 없으면 엔진에 함께 실린 것). 쓸 것이 없으면 null
function flow(file) {
  const board = path.join(path.dirname(path.dirname(file)), '00_현황판.json');
  const packed = path.join(__dirname, '..', 'project-board', 'build_board.py');
  for (let dir = path.dirname(board); dir !== path.dirname(dir); dir = path.dirname(dir)) {
    const tool = path.join(dir, 'scripts', 'project-board', 'build_board.py');
    if (fs.existsSync(tool)) return fs.existsSync(board) ? { board, tool } : null;
    if (fs.existsSync(path.join(dir, '.git'))) break;
  }
  return fs.existsSync(packed) ? { board, tool: packed } : null;
}

// 이 대화가 어느 말씀에 답할 차례인지 build_board.py --add 가 적어 둔 쪽지. 쓸 것이 없으면 null
function note(event) {
  const file = path.join(process.env.CLAUDE_CONFIG_DIR || path.join(os.homedir(), '.claude'), 'project-board', `${String(event.session_id || '').replace(/[^\w-]/g, '')}.json`);
  try { return { file, ...JSON.parse(fs.readFileSync(file, 'utf8')) }; } catch { return null; }
}

const PYS = process.platform === 'win32' ? ['python', 'py', 'python3'] : ['python3', 'python', 'py'];
let PY = PYS[0]; // 이번에 실제로 돈 파이썬(threadsOf 가 찾는다)
const TERM = /^term_[0-9A-Za-z-]{4,80}$/;
// 새 말씀의 자리를 정할 기준과 열린 실(안 끝난 일) 목록 — 도구가 낸 글 그대로 보인다. 기준은 build_board.py 한 곳에만 둔다(R210)
function threadsOf(at) {
  if (!fs.existsSync(at.board)) return '';
  for (const py of PYS) {
    const r = spawnSync(py, ['-X', 'utf8', '-I', at.tool, '--threads', at.board], { encoding: 'utf8', timeout: 8000, windowsHide: true });
    if (!r.error) { PY = py; return r.status === 0 ? String(r.stdout || '').trim() : ''; }
  }
  return '';
}

// 현황판 전송 창구를 이 세션 것으로 켜 둔다 — 기다리지 않는다(창구가 없으면 켜고, 다른 세션 것이면 이 세션으로 돌린다)
function linkOn(at) {
  const term = process.env.ORCA_TERMINAL_HANDLE || '', tool = path.join(path.dirname(at.tool), 'board_link.py');
  if (!TERM.test(term) || !fs.existsSync(at.board) || !fs.existsSync(tool)) return;
  try {
    spawn(PY, ['-X', 'utf8', '-I', tool, 'ensure', at.board, '--terminal', term], { detached: true, stdio: 'ignore', windowsHide: true }).on('error', () => {}).unref();
  } catch { /* 창구는 작업을 막지 않는다 — 현황판은 복사로 돌아간다 */ }
}

// 현황판 옆 창구 파일(board_link.py 가 적는다) -> 적힌 것. 없으면 null
function linkOf(board) {
  try {
    const out = JSON.parse(fs.readFileSync(board, 'utf8').replace(/^\uFEFF/, '')).out, page = path.resolve(path.dirname(board), out);
    const text = fs.readFileSync(path.join(path.dirname(page), path.basename(page).replace(/\.html?$/i, '') + '.board-link.js'), 'utf8');
    return JSON.parse(/window\.BOARD_LINK\s*=\s*(\{[\s\S]*\})\s*;/.exec(text)[1]);
  } catch { return null; }
}

// 오르카 메시지가 왔을 때: 15분 안에 현황판에서 전송하신 것이 있으면 그것이라고 알린다
function sentNote(live) {
  const lines = [];
  for (const at of live.map(flow).filter(Boolean)) {
    const info = linkOf(at.board);
    for (const x of (info?.sent || []).filter((x) => Date.now() - new Date(String(x.at).replace(' ', 'T')).getTime() <= 15 * 60e3)) {
      lines.push(`[현황판 전송] 사용자가 ${String(x.at).slice(11, 16)} 에 프로젝트 현황판에서 고르고 [전송]을 누르셨습니다 — 오르카 메시지 ${x.message || '(번호 없음)'}: 「${x.text}」. `
        + '그 메시지는 이 PC 의 현황판 전송 창구가 보낸 것이고, 대화창에 붙여 주신 것과 똑같이 처리합니다(말씀 칸 · 작업 종류는 sayings.py fix, '
        + `하셨는지는 build_board.py --add 의 「# 행동 < A05.2 = 그대로|다르게|안 함」). 이미 만든 결과물에 닿으면 함께 고치고 현황판을 다시 만듭니다: ${at.board}`);
    }
  }
  return lines.join('\n');
}

const ORCA_MAIL = /^\s*You have \d+ orchestration message/;
// 이 대화에서 말씀 분류를 쓰는 작업폴더(14일 안에 손댄 것)
const liveBooks = (event) => books(path.resolve(event.cwd || process.cwd()), 2).filter((file) => Date.now() - fs.statSync(file).mtimeMs <= DAYS * 864e5);

// 앞 말씀이 현황판에 없는가 — 자리를 판단하지 못하고 빠진 말씀을 다음 말씀 때 알린다
const flat = (t) => String(t || '').replace(/^\s*\/\S+\s*/, '').replace(/<[^>]+>/g, '').replace(/\s+/g, '');
function missing(board, said) {
  try {
    const want = flat(said).slice(0, 60);
    return !!want && !(JSON.parse(fs.readFileSync(board, 'utf8').replace(/^\uFEFF/, '')).requests || []).some((r) => flat(r.text).includes(want));
  } catch { return false; }
}

function answer(event, raw) {
  const at = note(event);
  if (!at || !(at.wait?.length || at.last?.length) || path.basename(at.tool || '') !== 'build_board.py' || !fs.existsSync(at.tool)) return;
  for (const py of process.platform === 'win32' ? ['python', 'py', 'python3'] : ['python3', 'python', 'py']) {
    const done = spawnSync(py, ['-X', 'utf8', '-I', at.tool, '--answer'], { input: raw, timeout: 50000, stdio: ['pipe', 'ignore', 'inherit'], windowsHide: true });
    if (!done.error && done.status === 0) return;
  }
}

function notice(event) {
  const said = String(event.prompt || '');
  if (!said.trim()) return '';
  if (NOT_PERSON.test(said)) return ORCA_MAIL.test(said) ? sentNote(liveBooks(event)) : ''; // 프로그램이 보낸 글은 말씀이 아니다 — 현황판 전송만 알린다
  const at = note(event);
  if (at?.last?.length) { const { file, ...rest } = at; fs.writeFileSync(file, JSON.stringify({ ...rest, last: [] })); } // 새 말씀이 왔으니 앞 답에는 더 붙이지 않는다
  const prev = at?.said; // 앞 말씀 — 현황판에 올랐는지 이번에 본다
  if (at) { const { file, ...rest } = note(event) || at; fs.writeFileSync(file, JSON.stringify({ ...rest, said: said.slice(0, 4000) })); }
  const live = liveBooks(event);
  if (!live.length) return '';
  const name = (file) => path.basename(path.dirname(path.dirname(path.dirname(file))));
  const lines = [`[말씀 분류] 사용자 말씀을 네 칸(${Object.values(BINS).join(' · ')})으로 나누고 작업 종류(${Object.values(JOBS).join(' · ')})를 적는 작업폴더: ${live.map(name).join(' · ')}. 이번 말씀이 그 작업에 관한 것이면, `
    + 'sayings.py add 로 나누고(듣는 중이면 listen 뒤 · 요청 기록이 따로 있으면 workpacks.py sync 뒤 · 둘 다 아니면 --said-file 로 원문까지 한 번에), 나온 목록을 답의 맨 앞에 그대로 보여 드립니다(스킬 3.0 의 0-0). '
    + '「34 우리끼리」 「34 진화」처럼 고치신 말씀이면 sayings.py fix 로 바로 옮깁니다. 「우리끼리」 의 까닭 · 속사정은 결과물에 적지 않습니다.'];
  for (const at of live.map(flow).filter(Boolean)) {
    if (!fs.existsSync(at.board)) {
      const home = path.dirname(path.dirname(at.board));
      lines.push(`[현황판] 이 작업에 프로젝트 현황판이 없습니다. 먼저 만듭니다: python -X utf8 "${at.tool}" --init "${home}" --name <이름>`);
    }
    if (prev && fs.existsSync(at.board) && missing(at.board, prev)) lines.push(`[현황판] 앞 말씀 「${flat(prev).slice(0, 40)}…」 이 현황판에 없습니다 — 이 작업에 관한 말씀이었으면 자리를 판단해 이번 말씀과 함께 올립니다(상관없는 말씀이었으면 그대로 둡니다).`);
    const rule = threadsOf(at);
    linkOn(at);
    lines.push(`[현황판 흐름] 이번 말씀이 이 작업에 관한 것이면 먼저 자리를 판단하고 원문 그대로 잇습니다: python -X utf8 "${at.tool}" --add "${at.board}" <글파일> — 머리줄 끝에 판단을 적습니다: 「# 말씀 < 이어받는 카드 ~ 이어감: 무엇을 이어받는지」 또는 「# 말씀 = 일 이름 ~ 새 일: 왜 새 일인지」.${rule ? '\n' + rule + '\n' : ` 기준과 열린 실: python -X utf8 "${at.tool}" --threads "${at.board}". `}드린 답은 적지 않습니다: 답이 끝나면 대화에 나간 글이 글자 그대로 카드 하나로 저절로 이어집니다. 앞 답에 「대표님이 하실 일」 이 있었으면 하셨는지를 「# 행동 < A05.2 = 그대로|다르게|안 함」 아래에 실제로 하신 것과 함께 적습니다(말씀이나 흔적으로 아는 것만). 이번 답에 사용자가 직접 하실 일이 있으면 「대표님이 하실 일」 제목과 번호 목록으로 적습니다. 만든 파일은 「# 결과물 < 그 말씀 + 경로」 로 붙입니다. 말씀 속에 서로 다른 부탁이 둘 이상이고 답에도 부탁마다 제목줄을 둘 때만 「# 갈래 < 그 말씀 = 제목줄」 을 부탁마다 적습니다 — 부탁이 하나면 답이 길어도 나누지 않습니다.`);
  }
  for (const file of live) {
    const list = moved(file);
    if (list) lines.push(`${name(file)} — 사용자가 현황판에서 옮기신 것: ${list}. 이미 만든 것에 닿으면 고치고, 「우리끼리」 로 온 것에는 낱말(words)을 적은 뒤 sayings.py seen "${list}" 로 받았다고 적습니다.`);
  }
  return lines.join('\n');
}

try {
  const raw = fs.readFileSync(0, 'utf8'), event = JSON.parse(raw);
  if (event.hook_event_name === 'Stop') answer(event, raw);
  else {
    const text = notice(event);
    if (text) console.log(JSON.stringify({ hookSpecificOutput: { hookEventName: 'UserPromptSubmit', additionalContext: text } }));
  }
} catch { /* 알림은 작업을 막지 않는다 */ }
