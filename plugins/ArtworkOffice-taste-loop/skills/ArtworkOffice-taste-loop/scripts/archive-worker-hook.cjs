// Keep unrelated tool calls off the Python/Orca path.
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

if (!process.env.ORCA_TERMINAL_HANDLE) process.exit(0);
const claudeWorker = process.env.CLAUDE_CODE_ENTRYPOINT === "cli" && !process.env.CODEX_THREAD_ID;
if (claudeWorker && !process.env.ORCA_AGENT_LAUNCH_TOKEN) process.exit(0);
const codexWorker = process.env.CODEX_THREAD_ID && process.env.ORCA_AGENT_LAUNCH_TOKEN;
const input = fs.readFileSync(0, "utf8");
if (!claudeWorker && !codexWorker && !input.includes("worker_done") && !input.includes("archive_worker.py")) process.exit(0);
const script = path.join(__dirname, "archive_worker.py");
const interpreters = process.platform === "win32" ? [["py", "-3"], ["python"]] : [["python3"]];
function deny(reason) {
  process.stdout.write(JSON.stringify({ hookSpecificOutput: {
    hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: reason
  } }));
}
for (const [name, ...args] of interpreters) {
  const run = spawnSync(name, [...args, "-X", "utf8", script, "hook"], {
    input, encoding: "utf8", windowsHide: true
  });
  if (run.error?.code === "ENOENT") continue;
  if (run.status !== 0) deny(run.stderr?.trim() || "ArtworkOffice could not verify this completion.");
  return;
}
deny("ArtworkOffice requires Python 3 to guard completion.");
