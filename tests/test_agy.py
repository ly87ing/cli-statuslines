"""Check the Antigravity display with synthetic input in isolated processes."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "antigravity-cli" / "statusline.py"
README = SCRIPT.with_name("README.md").read_text(encoding="utf-8")

# Scope the audit hook to one child. Loading the script and stdlib needs file access.
GUARDED_RENDER = """
import runpy
import sys

rendering = False
violations = []

def check(event, args):
    if (event.startswith(("socket.", "http.client.", "urllib.", "subprocess.",
                          "os.system", "os.spawn", "os.exec", "os.fork", "os.posix_spawn"))
            or (rendering and event in {"open", "os.listdir", "os.scandir"})):
        violations.append(event)
        raise PermissionError(event)

sys.addaudithook(check)
module = runpy.run_path(sys.argv[1], run_name="statusline")
rendering = True
module["main"]()
if violations:
    raise AssertionError(violations)
"""


class AgyStatusLineTests(unittest.TestCase):
    def render(self, payload):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-X", "utf8", "-c",
                 GUARDED_RENDER, str(SCRIPT)],
                input=json.dumps(payload), capture_output=True, encoding="utf-8",
                cwd=home, env={"HOME": home, "PATH": ""}, timeout=5,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual(list(Path(home).iterdir()), [])
        return re.sub(r"\x1b\[[0-9;]*m", "", result.stdout).rstrip()

    def test_readme_settings(self):
        entry = json.loads(README.split("```json\n")[1].split("```")[0])["statusLine"]
        self.assertTrue(entry["enabled"])
        self.assertEqual(entry["type"], "command")
        self.assertIn(str(SCRIPT.relative_to(ROOT)), entry["command"])

    def test_legacy_path(self):
        self.assertTrue((ROOT / "statusline.py").samefile(SCRIPT))

    def test_wide_and_narrow_previews(self):
        data = json.loads(README.split("<<'JSON'\n", 1)[1].split("\nJSON", 1)[0])
        previews = re.findall(r"```text\n(.*?)\n```", README, re.S)
        self.assertEqual(self.render(data), previews[0])
        self.assertEqual(self.render({**data, "terminal_width": 70}), previews[1])

    def test_missing_quota_is_only_a_hint(self):
        self.assertEqual(self.render({}), "● READY\nQuota: syncing... (run /usage to refresh)")

    def test_zero_and_disabled_buckets(self):
        quota = {
            "gemini-weekly": {"remaining_fraction": 0, "reset_in_seconds": 0},
            "credits": {"remaining_amount": 0},
            "other": {"disabled": True, "remaining_amount": 999},
        }
        self.assertEqual(self.render({"quota": quota}),
                         "● READY\nQuota Weekly 0% ↻now │ Credits 0")

    def test_quota_is_remaining_and_context_is_used(self):
        result = self.render({
            "context_window": {"used_percentage": 80},
            "terminal_width": 80,
            "quota": {"gemini-5h": {"remaining_fraction": 0.2, "reset_in_seconds": 80}},
        })
        self.assertEqual(result, "● READY │ CTX 80%\nQuota 5h 20% (1m)")


if __name__ == "__main__":
    unittest.main()
