// Validate structured execution options. Prompt text and task descriptions are opaque.
const fs = require("node:fs");
const path = require("node:path");

// One table of tool names for every ArtworkOffice hook (hook_tool_names.json next to this file).
// The built-in copy below is only used when that file cannot be read; check-dispatch-speed.cjs keeps both equal.
// The built-in list is shell_tools and command_tools of the table together (Monitor runs a command: E1).
const FALLBACK_SHELL_TOOLS = [
  "bash", "powershell", "exec_command", "shell_command", "shell", "local_shell", "exec",
  "terminal", "run_shell_command", "run_command", "execute_command", "start_process",
  "write_stdin", "interact_with_process", "send_input", "monitor"
];
const FALLBACK_AGENT_PACKAGES = ["@openai/codex", "@anthropic-ai/claude-code", "@google/gemini-cli"];
function toolTable() {
  try {
    const table = JSON.parse(fs.readFileSync(path.join(__dirname, "hook_tool_names.json"), "utf8"));
    if (Array.isArray(table.shell_tools) && Array.isArray(table.agent_packages)) {
      return { ...table, shell_tools: [...table.shell_tools, ...(table.command_tools || [])] };
    }
  } catch {
    // Fall back to the built-in copy.
  }
  return { shell_tools: FALLBACK_SHELL_TOOLS, agent_packages: FALLBACK_AGENT_PACKAGES,
    shell_input_keys: ["command", "cmd", "text", "chars", "input"] };
}
const TABLE = toolTable();
const SHELL_TOOLS = new Set(TABLE.shell_tools);
const COMMAND_KEYS = TABLE.command_input_keys || ["command", "cmd"];
const AGENT_PACKAGES = TABLE.agent_packages;
const AGENT_PROGRAMS = ["codex", "claude", "gemini", "agy"];
const INPUT_KEYS = TABLE.shell_input_keys || ["command", "cmd", "text", "chars", "input"];
const WRAPPERS = new Set(["command", "exec", "nohup", "time", "call", "builtin", "sudo", "doas", "nice", "start",
  "start-process", "saps"]);
const POSIX_SHELLS = new Set(["bash", "sh", "zsh", "dash", "ksh"]);
const WINDOWS_SHELLS = new Set(["pwsh", "powershell"]);
const ASSIGNMENT = /^[A-Za-z_][A-Za-z0-9_]*=/;
const WRAPPER_OPTION = /^(?:-|\/[A-Za-z?][A-Za-z0-9?]*(?::\S*)?$)/;
// C-B2 honest part: a script file that a computed interpreter word runs is judged by itself.
const SCRIPT_FILE = /\.(?:py|js|cjs|mjs|ps1|sh)$/i;
const INTERPRETER_VALUE_OPTIONS = ["-X", "-W"];
// K-B1: which shell reads the text. In PowerShell a backtick inside double quotes is an escape, not a command.
let SHELL_KIND = "posix";
// Exception (user decision 2026-12-09, Gwangyang report R29): the main session may reopen itself in an Orca shell
// tab by sending exactly "claude --resume <its own session id>" to a named terminal with `orca terminal send`.
// The resumed session reads the same project settings (CLAUDE_CODE_DISABLE_FAST_MODE=1, fastMode false), so it
// stays at Standard speed. Any other text, another session id or an unnamed terminal is still refused.
let SESSION_ID = "";
const SELF_RESUME = /^claude --resume ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?: --dangerously-skip-permissions)?$/i;

function programName(word) {
  return path.win32.basename(word).replace(/\.(?:exe|cmd|bat|ps1|com)$/i, "").toLowerCase();
}

// A word whose value is computed when the shell runs: a variable, a backtick, $(...) or a cmd %VAR%.
const COMPUTED = /[$`]|%[^%\s]+%/;
// The command text names an agent program or package somewhere.
const AGENT_TEXT = new RegExp("(?:^|[^\\w@/.-])(?:codex|claude|gemini|agy)(?:[.](?:exe|cmd|ps1|js|mjs|cjs))?(?![\\w-])"
  + "|@openai/codex(?![\\w-])|@anthropic-ai/claude-code|@google/gemini-cli", "i");
const START_PROCESS_VALUES = ["-filepath", "-argumentlist", "-workingdirectory", "-verb", "-windowstyle",
  "-credential", "-redirectstandardinput", "-redirectstandardoutput", "-redirectstandarderror", "-environment"];
// A word that is nothing but a computed value: $name, ${name}, "$(...)", `...` or %NAME%.
const WHOLLY_COMPUTED = /^(?:\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|\$\([\s\S]*\)|`[\s\S]*`|%[^%\s]+%)$/;
// The PowerShell variable before a spaced "=" ($x = ..., $env:NAME = ...).
const PS_VARIABLE = /^\$[A-Za-z_][A-Za-z0-9_:.]*(?:\[[^\]]*\])?$/;
// Words that follow a value in an expression, never a program's arguments: $x -match 'y', $id in 1, 2.
const EXPRESSION_WORD = /^(?:[-+*/]?=|in|-(?:eq|ne|gt|ge|lt|le|like|notlike|match|notmatch|contains|notcontains|in|notin|replace|split|join|is|isnot|as|and|or|xor|band|bor|not|f|c?eq|i?eq|c?match|i?match|c?like|i?like))$/i;

// A program word built at run time that is really called: "& $c", "$c args" (POSIX), "$(...) args", "%X% args".
// Not a call: a value in an expression ($_.Name -match 'x', $id in 1, 2) and a value printed alone ($r).
function computedCall(words, called) {
  const word = words[0];
  if (!COMPUTED.test(word)) return false;
  // "$(" at the start of a command: what the substitution prints is run as the program ($(which x) args).
  // An assignment (X=$(...)) or an argument (echo $(...)) never puts the "$" first.
  if (word === "$") return true;
  if (words.length === 1) return called && WHOLLY_COMPUTED.test(word);
  return !EXPRESSION_WORD.test(words[1]);
}

// Start-Process with named parameters in any order: the program first, then its argument list.
function startProcess(words) {
  let program = null;
  let argumentList = null;
  const rest = [];
  for (let index = 1; index < words.length; index += 1) {
    // L-4: a named argument may carry its value after a colon (-FilePath:codex).
    const colon = words[index].indexOf(":");
    const inline = words[index].startsWith("-") && colon > 0 ? words[index].slice(colon + 1) : null;
    const flag = (inline === null ? words[index] : words[index].slice(0, colon)).toLowerCase();
    const matches = START_PROCESS_VALUES.filter(name => flag.length >= 3 && name.startsWith(flag));
    if (flag.startsWith("-") && matches.length === 1) {
      const value = inline || words[index + 1] || "";
      if (!inline) index += 1;
      if (matches[0] === "-filepath") program = value;
      if (matches[0] === "-argumentlist") argumentList = value.split(/[\s,]+/).filter(Boolean);
    } else if (!flag.startsWith("-")) {
      if (program === null) program = words[index];
      else rest.push(words[index]);
    }
  }
  return program === null ? [] : [program, ...(argumentList || rest)];
}

// wsl [options] [--exec|-e|--] command: the Linux command it runs.
function wslCommand(args) {
  const words = [...args];
  while (words.length) {
    const option = words[0].toLowerCase();
    if (["-e", "--exec", "--"].includes(option)) return words.slice(1);
    if (["-d", "--distribution", "-u", "--user", "--cd"].includes(option)) { words.splice(0, 2); continue; }
    if (option.startsWith("-")) { words.shift(); continue; }
    return words;
  }
  return [];
}

// Drop environment assignments and wrappers that only start the next word.
function unwrap(words) {
  words = [...words];
  while (words.length) {
    if (ASSIGNMENT.test(words[0])) { words.shift(); continue; }
    // PowerShell "$x = <command>": the right side still runs, so it is what gets checked.
    if (PS_VARIABLE.test(words[0]) && /^[-+*/]?=$/.test(words[1] || "")) { words.splice(0, 2); continue; }
    const name = programName(words[0]);
    if (name === "start-process" || name === "saps") { words = startProcess(words); continue; }
    if (name === "wsl") { words = wslCommand(words.slice(1)); continue; }
    if (name === "env") {
      words.shift();
      while (words.length) {
        if (["-u", "--unset", "-C", "--chdir"].includes(words[0])) words.splice(0, 2);
        else if (["-S", "--split-string"].includes(words[0]) && words.length > 1) {
          words = [...(words[1].match(/[^\s]+/g) || []), ...words.slice(2)];
        } else if (words[0].startsWith("-") || ASSIGNMENT.test(words[0])) words.shift();
        else break;
      }
      continue;
    }
    if (WRAPPERS.has(name)) {
      words.shift();
      // A cmd switch is /x (start /b, /wait); an absolute path (/usr/bin/codex) is the program (C10).
      while (words.length && WRAPPER_OPTION.test(words[0])) {
        const option = words.shift();
        if (["-n", "--adjustment", "-u", "--user"].includes(option) && words.length) words.shift();
      }
      continue;
    }
    break;
  }
  return words;
}

function optionValue(args, ...names) {
  for (let index = 0; index < args.length; index += 1) {
    const [flag, ...rest] = args[index].split("=");
    if (names.includes(flag) && rest.length) return rest.join("=");
    if (names.includes(args[index]) && index + 1 < args.length) return args[index + 1];
  }
  return null;
}

// The command string that a shell program runs (-c, -Command, /c), or null.
function nestedCommand(name, args) {
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index].toLowerCase();
    const rest = args.slice(index + 1);
    if (POSIX_SHELLS.has(name) && /^-[a-z]*c[a-z]*$/.test(arg)) return rest[0] || "";
    if (WINDOWS_SHELLS.has(name) && arg.length >= 2 && "-command".startsWith(arg)) return rest.join(" ");
    if (WINDOWS_SHELLS.has(name) && arg.length >= 2 && ("-encodedcommand".startsWith(arg) || arg === "-ec")) {
      return "";  // Opaque; the agent programs are still refused when named in plain text elsewhere.
    }
    if (name === "cmd" && ["/c", "/k", "/r"].includes(arg)) return rest.join(" ");
  }
  return null;
}

// Recognize direct CLI invocations, including quoted paths and PowerShell's call operator.
// Keep arguments together so a quoted prompt or task title is never treated as a command.
const NODE_VALUE_OPTIONS = ["-r", "--require", "--import", "--loader", "--experimental-loader", "-C", "--conditions",
  "--input-type", "--title", "--env-file", "--inspect-port", "--disable-warning", "--watch-path", "--redirect-warnings"];

// The first word after a computed interpreter that names a literal script file, or null (C-B2 honest part).
function scriptAfterComputed(args) {
  for (let index = 0; index < args.length; index += 1) {
    if (INTERPRETER_VALUE_OPTIONS.includes(args[index]) || NODE_VALUE_OPTIONS.includes(args[index])) {
      index += 1;
      continue;
    }
    if (args[index].startsWith("-")) continue;
    return SCRIPT_FILE.test(args[index]) && !COMPUTED.test(args[index]) ? args[index] : null;
  }
  return null;
}

function agentScript(script) {
  const parts = script.replace(/\\/g, "/").toLowerCase().split("/");
  const scoped = AGENT_PACKAGES.some(name => {
    const [scope, pack] = name.split("/");
    return parts.some((part, index) => part === scope && parts[index + 1] === pack);
  });
  return scoped || AGENT_PROGRAMS.includes(programName(script).replace(/\.(?:py|c?js|mjs|ps1|sh)$/i, ""));
}

function startsSession(words, depth = 0, whole = "", called = false, quoted = null) {
  // K-B2: a PowerShell assignment whose right side is only a quoted string is data ($provider = 'codex').
  if (quoted && words.length === 3 && quoted[2] && PS_VARIABLE.test(words[0]) && /^[-+*/]?=$/.test(words[1])) {
    return false;
  }
  words = unwrap(words);
  if (!words.length) return false;
  // A program word built at run time and really called ($c args, & $c, `...` args, $(...) args, %VAR% args):
  // refuse it when the text names an agent. A value that is only read, compared or printed is not a call.
  // A computed interpreter followed by a literal script file is judged by that script ("$PY" x/report.py).
  if (COMPUTED.test(words[0])) {
    if (!computedCall(words, called)) return false;
    const script = scriptAfterComputed(words.slice(1));
    return script !== null ? agentScript(script) : AGENT_TEXT.test(whole || words.join(" "));
  }
  const exe = programName(words[0]);
  const args = words.slice(1);
  if (["iex", "invoke-expression", "eval", "invoke-command", "icm"].includes(exe)) {
    const text = args.join(" ");
    return (depth < 4 && containsSessionStart(text, depth + 1)) || AGENT_TEXT.test(text)
      || (COMPUTED.test(text) && AGENT_TEXT.test(whole));
  }
  const help = args.length && ["--help", "-h"].includes(args.at(-1)) &&
    args.slice(0, -1).every(arg => /^[a-z][a-z-]*$/.test(arg));
  if (help) return false;
  const nested = POSIX_SHELLS.has(exe) || WINDOWS_SHELLS.has(exe) || exe === "cmd" ? nestedCommand(exe, args) : null;
  if (nested !== null && depth < 4 && containsSessionStart(nested, depth + 1)) return true;
  if (exe === "orca") {
    if (args[0] === "terminal" && args[1] === "create") {
      const command = optionValue(args, "--command");
      return command !== null && depth < 4 && containsSessionStart(command, depth + 1);
    }
    if (args[0] === "terminal" && ["send", "paste"].includes(args[1])) {
      const text = optionValue(args, "--text");
      const self = text !== null ? SELF_RESUME.exec(text.trim()) : null;
      if (self) self[1] = self[1].toLowerCase();  // 세션 id 는 대소문자를 가리지 않는다(이벤트 쪽도 소문자로 맞춤)
      if (self && SESSION_ID && self[1] === SESSION_ID && args[1] === "send" && optionValue(args, "--terminal")) {
        return false;
      }
      return text !== null && depth < 4 && containsSessionStart(text, depth + 1);
    }
    return (args[0] === "agent" && ["launch", "start"].includes(args[1])) ||
      (args[0] === "orchestration" && args[1] === "worker-start");
  }
  if (["npx", "pnpx", "bunx"].includes(exe) ||
      (["pnpm", "yarn", "bun", "npm"].includes(exe) && ["dlx", "x", "exec"].includes(args[0]))) {
    // The package itself or a pinned version of it; @openai/codex-tools is another package.
    // --package=<name>, --package <name> and -p <name> name the package too.
    const named = args.flatMap((arg, index) => arg.toLowerCase().startsWith("--package=") ? [arg.slice(10)]
      : ["--package", "-p"].includes(arg) && index + 1 < args.length ? [args[index + 1]] : [arg]);
    return named.some(arg => AGENT_PACKAGES.some(name => arg.toLowerCase() === name
      || arg.toLowerCase().startsWith(name + "@")));
  }
  if (exe === "node") {
    // An agent program only inside an agent package or under an agent program's exact name.
    // Options that take a value (-r x, --require x, --import x) come before the script.
    let script = "";
    for (let index = 0; index < args.length; index += 1) {
      if (NODE_VALUE_OPTIONS.includes(args[index])) { index += 1; continue; }
      if (["-e", "--eval", "-p", "--print"].includes(args[index])) {
        const code = args[index + 1] || "";
        return AGENT_TEXT.test(code) && /child_process|spawn|exec|fork/.test(code);
      }
      if (!args[index].startsWith("-")) { script = args[index]; break; }
    }
    // A script path that is nothing but a computed value hides what runs; one with a visible file name is read as written.
    if (WHOLLY_COMPUTED.test(script)) return AGENT_TEXT.test(whole || words.join(" "));
    const parts = script.replace(/\\/g, "/").toLowerCase().split("/");
    const scoped = AGENT_PACKAGES.some(name => {
      const [scope, pack] = name.split("/");
      return parts.some((part, index) => part === scope && parts[index + 1] === pack);
    });
    return scoped || AGENT_PROGRAMS.includes(programName(script).replace(/\.(?:c|m)?js$/i, ""));
  }
  if (!AGENT_PROGRAMS.includes(exe)) return false;
  if (args.length === 1 && ["--version", "-V", "--help", "-h", "help"].includes(args[0])) return false;
  if (exe === "codex" && args.length === 2 &&
      ((args[0] === "login" && args[1] === "status") ||
       (["features", "mcp", "plugin"].includes(args[0]) && args[1] === "list"))) return false;
  return true;
}

// R04: the ) that closes a $( opened before start. A ) inside a quoted string does not end it; the escape character
// of the shell (a backslash in POSIX shells, a backtick in PowerShell) keeps the next character as text.
function substitutionEnd(text, start) {
  const escape = SHELL_KIND === "powershell" ? "`" : "\\";
  let level = 0;
  let quote = null;
  for (let index = start; index < text.length; index += 1) {
    const char = text[index];
    if (quote === "'") {
      if (char === "'") quote = null;
    } else if (quote === '"') {
      if (char === escape) index += 1;
      else if (char === '"') quote = null;
    } else if (char === "'" || char === '"') {
      quote = char;
    } else if (char === escape) {
      index += 1;
    } else if (char === "(") {
      level += 1;
    } else if (char === ")") {
      if (level === 0) return index;
      level -= 1;
    }
  }
  return text.length;
}

// R04 item 1: here-document bodies are cut out of the command text before it is read; each body is kept under a
// placeholder word for its delimiter. The mark is new in every process, so no text can name a body.
const HEREDOC_MARK = "__ao_heredoc_" + require("node:crypto").randomBytes(4).toString("hex") + "_";
const HEREDOCS = new Map();
const HEREDOC_WORD_END = new Set([" ", "\t", "\n", "\r", ";", "&", "|", "<", ">", "(", ")"]);

function heredocDelimiter(text, index) {
  let word = "";
  let quoted = false;
  while (index < text.length && !HEREDOC_WORD_END.has(text[index])) {
    const char = text[index];
    if (char === "'" || char === '"') {
      let close = text.indexOf(char, index + 1);
      if (close < 0) close = text.length;
      word += text.slice(index + 1, close);
      quoted = true;
      index = close + 1;
    } else if (char === "\\") {
      word += text.slice(index + 1, index + 2);
      quoted = true;
      index += 2;
    } else {
      word += char;
      index += 1;
    }
  }
  return [index, word, quoted];
}

// A body is the lines after the line of its << or <<- redirect up to the delimiter line, at every level that runs
// commands (the top, $( ... ), backticks), also inside a double-quoted word that holds a substitution. Quotes,
// $(( ... )) and comments hold none; <<< is a here-string, one data word. PowerShell has no here-documents.
function cutHeredocs(text) {
  if (SHELL_KIND === "powershell") return text;
  let out = "";
  const pending = [];
  const stack = [["top", 0]];
  let index = 0;
  while (index < text.length) {
    const char = text[index];
    const kind = stack[stack.length - 1][0];
    if (kind === "squote") {
      out += char;
      if (char === "'") stack.pop();
      index += 1;
      continue;
    }
    if (char === "\\") {
      out += text.slice(index, index + 2);
      index += 2;
      continue;
    }
    const opens = text.startsWith("$((", index) ? 3 : text.startsWith("$(", index) ? 2 : 0;
    if (kind === "dquote") {
      if (opens) {
        stack.push([opens === 3 ? "arith" : "subst", 0]);
        out += text.slice(index, index + opens);
        index += opens;
        continue;
      }
      if (char === '"') stack.pop();
      else if (char === "`") stack.push(["btick", 0]);
      out += char;
      index += 1;
      continue;
    }
    if (opens) {
      stack.push([opens === 3 ? "arith" : "subst", 0]);
      out += text.slice(index, index + opens);
      index += opens;
      continue;
    }
    if (char === "'" && kind !== "arith") stack.push(["squote", 0]);
    else if (char === '"') stack.push(["dquote", 0]);
    else if (char === "`") {
      if (kind === "btick") stack.pop();
      else stack.push(["btick", 0]);
    } else if (char === "(" && (kind === "subst" || kind === "arith")) {
      stack[stack.length - 1][1] += 1;
    } else if (char === ")" && (kind === "subst" || kind === "arith")) {
      if (stack[stack.length - 1][1]) stack[stack.length - 1][1] -= 1;
      else {
        stack.pop();
        if (kind === "arith" && text.startsWith("))", index)) {
          out += ")";
          index += 1;
        }
      }
    } else if (char === "#" && kind !== "arith" && (index === 0 || " \t\n;&|(".includes(text[index - 1]))) {
      let end = text.indexOf("\n", index);
      if (end < 0) end = text.length;
      out += text.slice(index, end);
      index = end;
      continue;
    } else if (text.startsWith("<<<", index)) {
      out += "<<<";
      index += 3;
      continue;
    } else if (text.startsWith("<<", index) && kind !== "arith") {
      let start = index + 2;
      const strip = text[start] === "-";
      if (strip) start += 1;
      while (start < text.length && (text[start] === " " || text[start] === "\t")) start += 1;
      const [end, delimiter, quoted] = heredocDelimiter(text, start);
      if (delimiter && !delimiter.startsWith(HEREDOC_MARK)) {
        const word = HEREDOC_MARK + HEREDOCS.size;
        HEREDOCS.set(word, null);
        pending.push([word, delimiter, strip, quoted]);
        out += " << " + word;
        index = end;
        continue;
      }
    } else if (char === "\n" && pending.length) {
      out += char;
      index += 1;
      for (const [word, delimiter, strip, quoted] of pending) {
        const lines = [];
        while (index < text.length) {
          let end = text.indexOf("\n", index);
          if (end < 0) end = text.length;
          let line = text.slice(index, end).replace(/\r$/, "");
          if (strip) line = line.replace(/^\t+/, "");
          index = end + 1;
          if (line === delimiter) break;
          lines.push(line);
        }
        HEREDOCS.set(word, [quoted, lines.join("\n")]);
      }
      pending.length = 0;
      continue;
    }
    out += char;
    index += 1;
  }
  for (const [word, , , quoted] of pending) HEREDOCS.set(word, [quoted, ""]);
  return out;
}

// The commands that run inside the body of an unquoted here-document: quotes are plain characters there and a
// backslash keeps the next character as text.
function bodySubstitutions(body) {
  const found = [];
  for (let index = 0; index < body.length; index += 1) {
    if (body[index] === "\\") { index += 1; continue; }
    if (body.startsWith("$(", index)) {
      const end = substitutionEnd(body, index + 2);
      found.push(body.slice(index + 2, end));
      index = end;
    } else if (body[index] === "`") {
      const end = body.indexOf("`", index + 1);
      if (end > index) {
        found.push(body.slice(index + 1, end));
        index = end;
      }
    }
  }
  return found;
}

// R04 item 1: a body is data, unless the shell that receives it runs it as its script (bash <<'EOF'), node reads it
// as code that starts a process naming an agent, or an unquoted body holds a substitution that starts one.
function heredocStartsSession(receiver, quoted, body, depth) {
  if (depth >= 4) return false;
  const words = unwrap(receiver);
  const exe = words.length ? programName(words[0]) : "";
  const args = words.slice(1);
  if (POSIX_SHELLS.has(exe) && !args.some(arg => /^-[a-z]*c[a-z]*$/.test(arg))
      && !args.some(arg => !arg.startsWith("-"))) {
    return containsSessionStart(body, depth + 1);
  }
  if (exe === "node" && !args.some(arg => !arg.startsWith("-"))
      && AGENT_TEXT.test(body) && /child_process|spawn|exec|fork/.test(body)) return true;
  return !quoted && bodySubstitutions(body).some(inner => containsSessionStart(inner, depth + 1));
}

// K-B1: commands that the shell runs inside a double-quoted word: $( ... ) in POSIX shells and PowerShell,
// and backticks in POSIX shells. Text inside single quotes stays data. An escaped dollar ("`$(" in PowerShell,
// "\$(" in POSIX shells) is text that is shown, not run (R04).
function quotedSubstitutions(text) {
  const found = [];
  const escape = SHELL_KIND === "powershell" ? "`" : "\\";
  for (let index = 0; index < text.length; index += 1) {
    if (text[index] === escape) {
      index += 1;
    } else if (text.startsWith("$(", index)) {
      const end = substitutionEnd(text, index + 2);
      found.push(text.slice(index + 2, end));
      index = end;
    } else if (SHELL_KIND === "posix" && text[index] === "`") {
      const end = text.indexOf("`", index + 1);
      if (end > index) {
        found.push(text.slice(index + 1, end));
        index = end;
      }
    }
  }
  return found;
}

// The segment's words without its here-document redirects, and the bodies those redirects give it (R04 item 1).
function takeHeredocs(words, quotedWords) {
  const kept = [];
  const keptQuoted = [];
  const bodies = [];
  for (let index = 0; index < words.length; index += 1) {
    if (words[index] === "<<" && HEREDOCS.get(words[index + 1])) {
      bodies.push(HEREDOCS.get(words[index + 1]));
      index += 1;
      continue;
    }
    kept.push(words[index]);
    keptQuoted.push(quotedWords[index]);
  }
  return [kept, keptQuoted, bodies];
}

function segmentStartsSession(words, depth, command, called, quotedWords) {
  const [kept, keptQuoted, bodies] = takeHeredocs(words, quotedWords);
  if (startsSession(kept, depth, command, called, keptQuoted)) return true;
  return bodies.some(([quoted, body]) => heredocStartsSession(kept, quoted, body, depth));
}

// R04 item 2: where each outermost $( ... ) starts and ends, outside single quotes, with the shell's escape respected.
function substitutionSpans(text) {
  const spans = [];
  const escape = SHELL_KIND === "powershell" ? "`" : "\\";
  let quote = null;
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (quote === "'") {
      if (char === "'") quote = null;
    } else if (char === escape) {
      index += 1;
    } else if (text.startsWith("$(", index)) {
      const end = substitutionEnd(text, index + 2);
      spans.push([index, end]);
      index = end;
    } else if (char === '"') {
      quote = quote === '"' ? null : '"';
    } else if (char === "'" && quote === null) {
      quote = "'";
    }
  }
  return spans;
}

const SHELL_KEYWORDS = new Set(["if", "then", "else", "elif", "do", "while", "until", "!", "time"]);
// Known limit (cross review 261210 R02-6 / R03-3, R03-4): a word inside a shell comment ("echo ok # ; claude") is still read as a command.
// Telling a comment from ${#x}, ""#tag and the like needs a full shell parser; refusing such a line is the safe side.
// Known limits found in cross review 261210 R04 (written forms that dodge the parser, recorded under the 2026-11-29
// "mistake-prevention level" decision, not chased here): a multi-line quote that opens inside a comment, a backtick
// substitution outside quotes (echo `claude -p hi`), a redirection before the program (>/dev/null claude), bash -s with a
// positional argument reading a here-document, and node --eval=<code> / --print=<code>. The user decides whether to close them.

function containsSessionStart(command, depth = 0) {
  command = cutHeredocs(command);
  // R04 item 2: each $( ... ) is read on its own first, then left out of the outer text, so that a quote or a ) inside
  // it cannot end the outer word or command early. The outer check still sees the whole text (whole).
  const whole = command;
  if (depth < 4) {
    const spans = substitutionSpans(command);
    for (const [start, end] of spans) {
      if (containsSessionStart(command.slice(start + 2, end), depth + 1)) return true;
    }
    for (const [start, end] of spans.reverse()) command = command.slice(0, start + 2) + "_" + command.slice(end);
  }
  const pattern = /"(?:`[\s\S]|\\["\\]|[^"])*"|'(?:''|[^'])*'|[\r\n;&|(){}]|[^\s"';&|(){}]+/g;
  let words = [];
  let quotedWords = [];    // K-B2: whether each word was one whole quoted string
  let called = false;      // the segment follows the call operator "&"
  let lastEnd = -1;        // where the previous word token ended, to see NAME="value" as one word
  let lastOpen = false;    // the previous word ended with "=" (an assignment waiting for its quoted value)
  let lastKeyword = "";    // the keyword skipped just before (time takes an optional -p)
  for (const match of command.matchAll(pattern)) {
    const token = match[0];
    if (/^[\r\n;&|(){}]$/.test(token)) {
      if (segmentStartsSession(words, depth, whole, called, quotedWords)) return true;
      words = [];
      quotedWords = [];
      called = token === "&";
      lastEnd = -1;
      lastOpen = false;
      lastKeyword = "";
      continue;
    }
    const quoted = /^["']/.test(token);
    const value = quoted ? token.slice(1, -1) : token;
    // cross review 261210 R02-5 / R03-5: a shell keyword or the bash `time [-p]` prefix before the command does not take the command position
    if (!quoted && !words.length && (SHELL_KEYWORDS.has(value) || (value === "-p" && lastKeyword === "time"))) { lastKeyword = value; continue; }
    lastKeyword = "";
    if (token.startsWith('"') && depth < 4
        && quotedSubstitutions(value).some(inner => containsSessionStart(inner, depth + 1))) return true;
    if (quoted && lastOpen && match.index === lastEnd && words.length) {
      words[words.length - 1] += value;   // NAME="$(command)" and $name='value' stay one assignment word
      quotedWords[quotedWords.length - 1] = false;
    } else {
      words.push(value);
      quotedWords.push(quoted);
    }
    lastEnd = match.index + token.length;
    lastOpen = !quoted && /=$/.test(token);
  }
  return segmentStartsSession(words, depth, whole, called, quotedWords);
}

function checkOptions(options) {
  if (!options || typeof options !== "object") return;
  for (const [key, value] of Object.entries(options)) {
    const field = key.toLowerCase().replaceAll("_", "");
    if (["speed", "servicetier", "speedmode"].includes(field) &&
        !["standard", "default", "normal"].includes(value)) {
      throw new Error("Only Standard service speed is allowed.");
    }
    if (["fast", "fastmode", "ultrafastmode"].includes(field) &&
        ![false, "off", "false", 0].includes(value)) {
      throw new Error("Accelerated service is disabled.");
    }
    if (["config", "options", "features", "settings", "profile", "generationconfig"].includes(field)) {
      checkOptions(value);
    }
  }
}

function toolName(name) {
  let value = String(name || "");
  if (value.toLowerCase().startsWith("mcp__")) value = value.slice(value.lastIndexOf("__") + 2);
  return value.split(/[.:]/).pop().toLowerCase();
}

try {
  const event = JSON.parse(fs.readFileSync(0, "utf8"));
  if (process.argv[2] === "claude" && process.env.CLAUDE_CODE_DISABLE_FAST_MODE !== "1") {
    throw new Error("Set CLAUDE_CODE_DISABLE_FAST_MODE=1 before using the skill.");
  }
  checkOptions(event);
  SESSION_ID = typeof event.session_id === "string" ? event.session_id.toLowerCase() : "";
  const tool = toolName(event.tool_name);
  const input = event.tool_input || {};
  // E1: a tool whose input holds a command to run is a shell tool whatever its name (Monitor, MCP runners).
  const commandKey = COMMAND_KEYS.find(name => typeof input[name] === "string");
  if (SHELL_TOOLS.has(tool) || commandKey) {
    const key = SHELL_TOOLS.has(tool) ? INPUT_KEYS.find(name => typeof input[name] === "string") : commandKey;
    const command = key ? input[key] : "";
    SHELL_KIND = tool === "powershell" ? "powershell" : "posix";
    if (containsSessionStart(command)) {
      throw new Error("Launch delegated sessions through start_standard_worker.py.");
    }
  }
  if (/^(agent|task|spawn_agent|resume_agent|followup_task|worker_start|switch_model)$/i.test(tool)) {
    checkOptions(event.tool_input);
    throw new Error("Use the Standard-only worker launcher to verify the target provider and profile.");
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
