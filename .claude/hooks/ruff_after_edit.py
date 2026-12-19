"""Claude Code PostToolUse hook: fix, format and lint every Python file Claude edits.

Claude Code passes the tool call as JSON on stdin. For a `.py` file this hook runs
`ruff check --fix` (safe fixes only), then `ruff format`, with the repository's ruff.toml.

Exit codes follow the Claude Code hook protocol:
- 0: the file is clean, or it is not a Python file;
- 2: problems remain that ruff cannot fix; stderr is sent back to Claude so it fixes them now;
- 1: ruff is missing; stderr is shown to the owner and the edit is not reported to Claude.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_ruff(project: Path) -> str | None:
    # The owner's virtual environment first, so the hook uses the version pinned in requirements.txt.
    local = project / ".venv" / "bin" / "ruff"
    if local.exists():
        return str(local)
    return shutil.which("ruff")


def main() -> int:
    event = json.load(sys.stdin)
    path = event.get("tool_input", {}).get("file_path", "")
    if not path.endswith(".py"):
        return 0
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR", ".")).resolve()
    ruff = find_ruff(project)
    if ruff is None:
        print("ruff not found (.venv/bin/ruff or PATH): lint hook skipped", file=sys.stderr)
        return 1
    config = ["--config", str(project / "ruff.toml")]
    # Fix first, then format: a fix such as import sorting can leave code the formatter tidies.
    fixed = subprocess.run(
        [ruff, "check", *config, "--fix", "--quiet", path], capture_output=True, text=True
    )
    subprocess.run([ruff, "format", *config, "--quiet", path], capture_output=True, text=True)
    if fixed.returncode != 0:
        print(
            f"ruff found problems it cannot fix in {path}. Fix the cause; do not silence the rule.\n"
            f"{fixed.stdout}{fixed.stderr}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
