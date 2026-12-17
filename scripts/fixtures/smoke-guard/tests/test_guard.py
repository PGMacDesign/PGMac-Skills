"""Unittest-style fixture test: proves the runner finds test_*.py files with no
__init__.py, runs them outside the repo with a clean environment, and puts the
hook folder on PYTHONPATH."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parent.parent / "guard.py"


def run(command):
    proc = subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps({"tool_input": {"command": command}}),
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout


class GuardTest(unittest.TestCase):
    def test_denies_marker(self):
        code, out = run("echo smoke-deny")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_allows_other_commands(self):
        self.assertEqual(run("echo hello"), (0, ""))

    def test_clean_environment(self):
        # The runner must not pass the caller's Claude Code config through.
        self.assertNotIn("CLAUDE_CONFIG_DIR", os.environ)

    def test_runs_outside_the_repo(self):
        self.assertNotEqual(Path.cwd().resolve(), GUARD.parent.parent.parent.resolve())
        self.assertIn(str(GUARD.parent), os.environ.get("PYTHONPATH", ""))


if __name__ == "__main__":
    unittest.main()
