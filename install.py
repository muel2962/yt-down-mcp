#!/usr/bin/env python3
"""Install the YouTube MCP server for OpenCode.

Creates a virtual environment, installs dependencies, and prints the
OpenCode MCP configuration snippet to add.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PIP = VENV / ("Scripts/pip.exe" if os.name == "nt" else "bin/pip")
SERVER = ROOT / "src" / "server.py"


def run(cmd, **kw):
    print(">", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True, **kw)


def main():
    if not VENV.exists():
        print("Creating virtual environment...")
        run([sys.executable, "-m", "venv", str(VENV)])
    print("Installing dependencies...")
    run([str(PIP), "install", "-r", str(ROOT / "requirements.txt")])

    # ffmpeg check
    import shutil
    if not shutil.which("ffmpeg"):
        print("\nWARNING: ffmpeg not found on PATH.")
        print("Install ffmpeg (e.g. winget install Gyan.FFmpeg) before using frame/audio tools.")

    cfg = {
        "mcp": {
            "servers": {
                "youtube": {
                    "type": "local",
                    "command": [str(PYTHON), str(SERVER)],
                }
            }
        }
    }
    print("\n=== Add this to your .opencode/opencode.json (or global config) ===")
    print(json.dumps(cfg, indent=2))
    print("\nInstall complete. Restart OpenCode or run: opencode service restart")


if __name__ == "__main__":
    main()
