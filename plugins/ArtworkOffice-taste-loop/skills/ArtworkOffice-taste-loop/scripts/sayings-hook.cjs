#!/usr/bin/env node
'use strict';
// 말씀 분류(1.16.0) — 사용자 말씀이 들어올 때(UserPromptSubmit) 「네 칸으로 나눠 보여 드린다」 를 AI 에게 알린다.
// 말씀 분류를 쓰는 작업폴더가 없으면 아무 말도 하지 않는다. 읽기만 하고, 어떤 오류에도 작업을 막지 않는다.
const fs = require('node:fs');
const path = require('node:path');

const DAYS = 14; // 이만큼 손대지 않은 작업폴더는 끝난 것으로 보고 말하지 않는다
const BINS = { put: '결과물에', keep: '지키기', own: '우리끼리', side: '따로' };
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
    return (JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')).pieces || []).filter((p) => p.board).map((p) => `${p.n} ${BINS[p.bin]}`).join(', ');
  } catch { return ''; } // 깨진 기록은 sayings.py 가 알린다
}

function notice(event) {
  const said = String(event.prompt || '');
  if (!said.trim() || NOT_PERSON.test(said)) return '';
  const live = books(path.resolve(event.cwd || process.cwd()), 2).filter((file) => Date.now() - fs.statSync(file).mtimeMs <= DAYS * 864e5);
  if (!live.length) return '';
  const name = (file) => path.basename(path.dirname(path.dirname(path.dirname(file))));
  const lines = [`[말씀 분류] 사용자 말씀을 네 칸(${Object.values(BINS).join(' · ')})으로 나누는 작업폴더: ${live.map(name).join(' · ')}. 이번 말씀이 그 작업에 관한 것이면, `
    + 'sayings.py add 로 나누고(듣는 중이면 listen 뒤 · 요청 기록이 따로 있으면 workpacks.py sync 뒤 · 둘 다 아니면 --said-file 로 원문까지 한 번에), 나온 목록을 답의 맨 앞에 그대로 보여 드립니다(스킬 3.0 의 0-0). '
    + '「34 우리끼리」처럼 칸을 고치신 말씀이면 sayings.py fix 로 바로 옮깁니다. 「우리끼리」 의 까닭 · 속사정은 결과물에 적지 않습니다.'];
  for (const file of live) {
    const list = moved(file);
    if (list) lines.push(`${name(file)} — 사용자가 분류판에서 옮기신 것: ${list}. 이미 만든 것에 닿으면 고치고, 「우리끼리」 로 온 것에는 낱말(words)을 적은 뒤 sayings.py seen "${list}" 로 받았다고 적습니다.`);
  }
  return lines.join('\n');
}

try {
  const text = notice(JSON.parse(fs.readFileSync(0, 'utf8')));
  if (text) console.log(JSON.stringify({ hookSpecificOutput: { hookEventName: 'UserPromptSubmit', additionalContext: text } }));
} catch { /* 알림은 작업을 막지 않는다 */ }
