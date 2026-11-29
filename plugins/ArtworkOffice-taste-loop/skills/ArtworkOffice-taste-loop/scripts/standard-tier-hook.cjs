const { spawnSync } = require("node:child_process");
const path = require("node:path");
const win = process.platform === "win32";
const args = win ? ["-3.12"] : [];
const result = spawnSync(win ? "py" : "python3", [
  ...args, path.join(__dirname, "standard_tier.py")
], { stdio: "inherit", windowsHide: true });
if (result.error) console.error(result.error.message);
process.exit(result.status === 0 ? 0 : 2);
