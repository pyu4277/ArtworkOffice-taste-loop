// Pass the native event to the same policy implementation for both CLIs.
const crypto = require("node:crypto");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const OVERRIDE = "ARTWORKOFFICE_FOUR_TEAM_STATE_TEST_DIR";
// The switch wording is shared with four_team_state.py through four_team_switch.json (2026-11-29).
const WORDS = JSON.parse(fs.readFileSync(path.join(__dirname, "four_team_switch.json"), "utf8"));
const escape = text => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const FILL = "(?: *(?:" + WORDS.fillers.map(escape).join("|") + "))*";
const TEAM = WORDS.team + FILL;
const SWITCH = new RegExp("^(?:" + WORDS.prefix + ")? *" + TEAM + " *("
  + [...WORDS.on, ...WORDS.off].map(escape).join("|") + ") *" + WORDS.punctuation + "$", "i");
const ON_WORDS = new Set(WORDS.on.map(word => word.toLowerCase()));
const TEAM_MENTION = new RegExp(WORDS.team, "i");

function testTag(message) {
  return process.env[OVERRIDE] ? message + " (시험용 상태 폴더를 사용하는 중입니다.)" : message;
}

function notice(eventName) {
  const message = testTag("4team1set 정보를 읽지 못했습니다. 전환 결과를 확인하지 못했습니다.");
  const result = { systemMessage: message };
  if (eventName === "SessionStart" || eventName === "UserPromptSubmit") {
    result.hookSpecificOutput = { hookEventName: eventName, additionalContext: message };
  }
  process.stdout.write(JSON.stringify(result));
}

function deny(file) {
  const reason = testTag("4team1set이 켜져 있거나 상태를 읽을 수 없는데 훅이 이 도구 호출을 확인하지 못해 막았습니다. "
    + "잠시 뒤 다시 시도해 주세요. 계속 막히면 대표님이 메인 세션에 4team1set 꺼를 입력하고, "
    + `그래도 막히면 상태 파일 ${file}을 직접 지워 주세요.`);
  process.stdout.write(JSON.stringify({ hookSpecificOutput: {
    hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: reason
  } }));
}

// One meaning for a time stamp (E8): the same form as four_team_state.STAMP and only real calendar values.
const STAMP = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,6})?(?:Z|[+-](\d{2}):(\d{2}))$/;
function validStamp(text) {
  const match = STAMP.exec(text);
  if (!match) return false;
  const [year, month, day, hour, minute, second] = match.slice(1, 7).map(Number);
  const [offsetHour, offsetMinute] = [Number(match[7] || 0), Number(match[8] || 0)];
  if (year < 1 || hour > 23 || minute > 59 || second > 59 || offsetHour > 23 || offsetMinute > 59) return false;
  const date = new Date(0);
  date.setUTCFullYear(year, month - 1, day);
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
}

function validChange(change) {
  if (!change || typeof change.on !== "boolean" || typeof change.changed_at !== "string"
      || typeof change.prompt !== "string") return false;
  if (!validStamp(change.changed_at)) return false;
  const match = SWITCH.exec(change.prompt.trim());
  return Boolean(match) && ON_WORDS.has(match[1].toLowerCase()) === change.on;
}

// Same rules as four_team_state.read_state: an invalid file must never read as off.
function validState(state) {
  const history = state?.history;
  if (state?.version !== 1 || !Array.isArray(history) || !history.length || !history[0]?.on) return false;
  if (!history.every(validChange) || !validChange(state)) return false;
  if (history.some((change, index) => index > 0 && change.on === history[index - 1].on)) return false;
  const last = history.at(-1);
  return last.on === state.on && last.changed_at === state.changed_at && last.prompt === state.prompt;
}

function stateDirectory() {
  const override = process.env[OVERRIDE];
  if (!override) return path.join(fs.realpathSync.native(os.homedir()), ".artworkoffice", "four-team");
  const directory = fs.realpathSync.native(override);
  const relative = path.relative(fs.realpathSync.native(os.tmpdir()), directory);
  if (!relative || relative === ".." || relative.startsWith(".." + path.sep) || path.isAbsolute(relative)) {
    throw new Error("The state override must be inside the system temporary directory");
  }
  return directory;
}

// Same as four_team_state.project_root and state_path.
function stateFile(start) {
  const folder = fs.realpathSync.native(start);
  const ancestors = [];
  for (let current = folder; ; current = path.dirname(current)) {
    ancestors.push(current);
    if (path.dirname(current) === current) break;
  }
  const isFile = name => { try { return fs.statSync(name).isFile(); } catch { return false; } };
  const project = ancestors.find(item => fs.existsSync(path.join(item, ".git")))
    || ancestors.find(item => isFile(path.join(item, "AGENTS.md")) || isFile(path.join(item, "CLAUDE.md")))
    || folder;
  const key = process.platform === "win32" ? project.replace(/\//g, "\\").toLowerCase() : project;
  return path.join(stateDirectory(), crypto.createHash("sha256").update(key, "utf8").digest("hex") + ".json");
}

// true: on, or present but unreadable or invalid. false: off or never switched on. null: cannot locate.
function onOrInvalid(event) {
  let file;
  try {
    const start = event.hook_event_name === "PreToolUse"
      ? (process.argv[2] === "claude" && process.env.CLAUDE_PROJECT_DIR) || process.cwd()
      : event.cwd;
    file = stateFile(start);
  } catch {
    return { file: null, closed: null };
  }
  let bytes;
  try {
    bytes = fs.readFileSync(file);
  } catch (error) {
    return { file, closed: error.code !== "ENOENT" };
  }
  try {
    const state = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    return { file, closed: !validState(state) || state.on === true };
  } catch {
    return { file, closed: true };
  }
}

// Same as four_team_hook._default_states_closed: a default state file that is on or cannot be read.
function defaultOnOrInvalid() {
  let directory, entries;
  try {
    directory = path.join(fs.realpathSync.native(os.homedir()), ".artworkoffice", "four-team");
    entries = fs.readdirSync(directory);
  } catch (error) {
    return error.code !== "ENOENT";
  }
  for (const name of entries) {
    if (!/^[0-9a-f]{64}\.json$/.test(name)) continue;
    try {
      const state = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(fs.readFileSync(path.join(directory, name))));
      if (!validState(state) || state.on !== false) return true;
    } catch {
      return true;
    }
  }
  return false;
}

function allSwitchesOff(directory) {
  const entries = fs.readdirSync(directory, { withFileTypes: true });
  for (const entry of entries) {
    // 1.12.0: one role registry per four-team set (<key>.roles.<16 hex>.json) means a set is registered.
    if (!entry.isFile() || /^[0-9a-f]{64}[.]roles(?:[.][0-9a-f]{16})?[.]json$/.test(entry.name)) return false;
    // 1.12.0: the one-time token of a message that named the team (four_team_state.ask_path) is no switch.
    if (/^[0-9a-f]{64}(?:\.roles(?:\.[0-9a-f]{16})?)?\.lock$|^[0-9a-f]{64}\.orca-[0-9a-f]{64}\.json$|^[0-9a-f]{64}\.ask\.json$/
      .test(entry.name)) continue;
    if (/^[0-9a-f]{64}\.json\.corrupt-\d{8}T\d{12}Z(?:-\d+)?$/.test(entry.name)) continue;
    if (!/^[0-9a-f]{64}\.json$/.test(entry.name)) return false;
    // K-B7: the same decoding as the other readers here and as four_team_state.read_state (one BOM is dropped).
    const state = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(
      fs.readFileSync(path.join(directory, entry.name))));
    if (!validState(state) || state.on !== false) return false;
  }
  return true;
}

function skipPython(event) {
  if (event.hook_event_name !== "PreToolUse") return false;
  const normalize = value => value.replace(/\\/g, "/").toLowerCase();
  const input = normalize(JSON.stringify(event));
  if (/\.artworkoffice/.test(input) || TEAM_MENTION.test(input)) return false;
  const home = fs.realpathSync(os.homedir());
  const privateDir = path.join(home, ".artworkoffice", "four-team");
  const override = process.env[OVERRIDE];
  let directory = privateDir;
  if (override) {
    directory = fs.realpathSync(override);
    const relative = path.relative(fs.realpathSync(os.tmpdir()), directory);
    if (!relative || relative === ".." || relative.startsWith(".." + path.sep) || path.isAbsolute(relative)) {
      return false;
    }
    if (input.includes(normalize(directory)) || input.includes(normalize(path.basename(directory)))) return false;
  }
  try {
    if (fs.realpathSync(directory) !== directory) return false;
    return allSwitchesOff(directory);
  } catch (error) {
    if (error.code === "ENOENT" && !override) return true;
    return false;
  }
}

function runPython(input) {
  const script = path.join(__dirname, "four_team_hook.py");
  const interpreters = process.platform === "win32" ? [["py", "-3"], ["python"]] : [["python3"]];
  for (const [name, ...args] of interpreters) {
    const result = spawnSync(name, [...args, "-B", "-X", "utf8", script, process.argv[2] || ""], {
      input, encoding: "utf8", windowsHide: true, timeout: 25000
    });
    if (result.error?.code === "ENOENT") continue;
    if (result.status !== 0 || result.error) return null;
    try {
      const answer = JSON.parse(result.stdout);
      return answer && typeof answer === "object" && !Array.isArray(answer) ? result.stdout : null;
    } catch {
      return null;
    }
  }
  return null;
}

let event;
try {
  const input = fs.readFileSync(0, "utf8").replace(/^\uFEFF/, "");
  event = JSON.parse(input);
  let skip = false;
  try {
    skip = skipPython(event);
  } catch {
    // Use Python when the state location cannot be verified.
  }
  if (skip) {
    process.stdout.write("{}");
    return;
  }
  const answer = runPython(input);
  if (answer !== null) {
    process.stdout.write(answer);
    return;
  }
} catch {
  // Fall through: a prompt or start event keeps its notice, a tool call is decided below.
}
if (event?.hook_event_name === "PreToolUse") {
  let decision = { file: null, closed: null };
  try {
    decision = onOrInvalid(event);
  } catch {
    decision = { file: null, closed: null };
  }
  if (decision.closed === null) decision.closed = defaultOnOrInvalid();  // E7: the state cannot be located.
  if (decision.closed) {
    deny(decision.file || "~/.artworkoffice/four-team/<해시>.json");
    return;
  }
}
notice(event?.hook_event_name);
