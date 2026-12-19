"""Guards on the repository itself: rules that used to live only as prose in CLAUDE.md."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "ruff_after_edit.py"
SETTINGS = ROOT / ".claude" / "settings.json"

# A comment that switches off a check hides a problem instead of fixing it.
# The patterns are regular expressions, so this file does not match itself.
SUPPRESSIONS = [re.compile(r"#\s*noqa"), re.compile(r"#\s*type:\s*ignore")]


def python_files():
    for folder in ("src", "tests", ".claude/hooks"):
        yield from sorted((ROOT / folder).rglob("*.py"))


def test_no_check_is_silenced_by_a_comment():
    hits = [
        f"{path.relative_to(ROOT)}:{number}: {line.strip()}"
        for path in python_files()
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if any(pattern.search(line) for pattern in SUPPRESSIONS)
    ]
    assert hits == [], "fix the cause instead of silencing the check:\n" + "\n".join(hits)


def test_agents_cannot_edit_data_and_edits_are_linted():
    settings = json.loads(SETTINGS.read_text())
    assert "Edit(/data/**)" in settings["permissions"]["deny"]
    commands = [
        hook["command"]
        for entry in settings["hooks"]["PostToolUse"]
        if entry["matcher"] == "Edit|Write"
        for hook in entry["hooks"]
    ]
    assert any(HOOK.name in command for command in commands)


def run_hook(file_path):
    # Put the interpreter's own folder first on PATH: that is where pip installed ruff.
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)}
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    if shutil.which("ruff", path=env["PATH"]) is None and not (ROOT / ".venv/bin/ruff").exists():
        pytest.skip("ruff is not installed")
    event = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(file_path)}})
    return subprocess.run(
        [sys.executable, str(HOOK)], input=event, capture_output=True, text=True, env=env
    )


def test_hook_fixes_what_ruff_can_fix(tmp_path):
    path = tmp_path / "unsorted.py"
    path.write_text("import sys\nimport os\nprint(os.sep, sys.argv)\n")
    result = run_hook(path)
    assert result.returncode == 0, result.stderr
    assert path.read_text() == "import os\nimport sys\n\nprint(os.sep, sys.argv)\n"


def test_hook_reports_what_ruff_cannot_fix(tmp_path):
    path = tmp_path / "undefined.py"
    path.write_text("print(undefined_name)\n")
    result = run_hook(path)
    assert result.returncode == 2
    assert "F821" in result.stderr


def test_hook_ignores_files_that_are_not_python(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("import sys\nimport os\n")
    result = run_hook(path)
    assert result.returncode == 0
    assert path.read_text() == "import sys\nimport os\n"
