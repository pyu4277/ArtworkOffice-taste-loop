#!/usr/bin/env node
'use strict';
// 말씀 분류(1.16.0) — 사용자 말씀이 들어올 때(UserPromptSubmit) 「네 칸으로 나눠 보여 드린다」 를 AI 에게 알린다.
// 말씀 분류를 쓰는 작업폴더가 없으면 아무 말도 하지 않는다. 읽기만 하고, 어떤 오류에도 작업을 막지 않는다.
const fs = require('node:fs');
const path = require('node:path');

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

function notice(event) {
  const said = String(event.prompt || '');
  if (!said.trim() || NOT_PERSON.test(said)) return '';
  const live = books(path.resolve(event.cwd || process.cwd()), 2).filter((file) => Date.now() - fs.statSync(file).mtimeMs <= DAYS * 864e5);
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
    lines.push(`[현황판 흐름] 이번 말씀이 이 작업에 관한 것이면 지금 원문 그대로, 답을 마치기 전에 드린 안내를 잇습니다: python -X utf8 "${at.tool}" --add "${at.board}" <글파일> — 「# 말씀 < 앞 카드」 · 「# 되물음」 · 「# 준비」 · 「# 안내」 · 「# 끝」. 부탁 · 물음 · 답이 여럿이면 하나로 뭉치지 말고 그 수만큼 「# 안내 < 같은 말씀」 으로 갈래를 따로 잇습니다(수에 끝이 없음). 다음 글은 실제로 이어받은 글에만 잇고, 이어지지 않는 답은 「# 끝」 으로 닫습니다. 확인을 기다리는 일은 「끝」 으로 닫지 않습니다.`);
  }
  for (const file of live) {
    const list = moved(file);
    if (list) lines.push(`${name(file)} — 사용자가 현황판에서 옮기신 것: ${list}. 이미 만든 것에 닿으면 고치고, 「우리끼리」 로 온 것에는 낱말(words)을 적은 뒤 sayings.py seen "${list}" 로 받았다고 적습니다.`);
  }
  return lines.join('\n');
}

try {
  const text = notice(JSON.parse(fs.readFileSync(0, 'utf8')));
  if (text) console.log(JSON.stringify({ hookSpecificOutput: { hookEventName: 'UserPromptSubmit', additionalContext: text } }));
} catch { /* 알림은 작업을 막지 않는다 */ }
