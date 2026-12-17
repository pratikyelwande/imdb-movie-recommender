import { existsSync } from "node:fs";
import { execFileSync } from "node:child_process";

const win = process.platform === "win32";
const local = win ? ".venv/Scripts/python.exe" : ".venv/bin/python";
const python = existsSync(local) ? local : win ? "python" : "python3";
execFileSync(python, ["export_picks.py"], { stdio: "inherit" });
