"""The PGMAC_ELEVATOR_PITCH setting: optional (default), required and off.

JSON cases can't set environment variables, so the modes are tested here by
running the guard directly with each value."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parent.parent / "guard.py"
CREATE = "gh pr " + "create"


def run(command, setting=None):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp")}
    if setting is not None:
        env["PGMAC_ELEVATOR_PITCH"] = setting
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": os.getcwd()}
    proc = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload), capture_output=True, text=True, env=env)
    out = json.loads(proc.stdout)["hookSpecificOutput"] if proc.stdout.strip() else None
    return proc.returncode, out


MISSING = f"{CREATE} --title x --body 'Summary only.'"
PRESENT = f"{CREATE} --title x --body '> **Elevator pitch** People can now do Y.'"


class Modes(unittest.TestCase):
    def assert_nudge(self, out):
        self.assertIsNotNone(out)
        self.assertNotIn("permissionDecision", out)
        self.assertIn("being opened without", out["additionalContext"])

    def test_default_is_optional(self):
        code, out = run(MISSING)
        self.assertEqual(code, 0)
        self.assert_nudge(out)

    def test_optional_nudges_without_blocking(self):
        self.assert_nudge(run(MISSING, "optional")[1])

    def test_required_blocks(self):
        code, out = run(MISSING, "Required")
        self.assertEqual(code, 0)
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("Elevator pitch", out["permissionDecisionReason"])
        self.assertIn("PGMAC_ELEVATOR_PITCH=optional", out["permissionDecisionReason"])

    def test_off_does_nothing(self):
        self.assertEqual(run(MISSING, "off"), (0, None))

    def test_unknown_value_falls_back_to_optional(self):
        self.assert_nudge(run(MISSING, "loud")[1])

    def test_pitch_present_is_silent_in_every_mode(self):
        for setting in (None, "optional", "required", "off"):
            self.assertEqual(run(PRESENT, setting), (0, None), setting)


if __name__ == "__main__":
    unittest.main()
