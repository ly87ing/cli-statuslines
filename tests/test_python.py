"""Run both standalone Python scripts with synthetic input and no network access."""

import json
import os
from pathlib import Path
import re
import runpy
import shlex
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from unittest.mock import patch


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


class PythonStatusLineTests(unittest.TestCase):
    def render(self, payload, script=SCRIPT, raw=False, **options):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-X", "utf8", "-c",
                 GUARDED_RENDER, str(script)],
                input=json.dumps(payload), capture_output=True, encoding="utf-8",
                cwd=home, env={"HOME": home, "PATH": "", **options}, timeout=5,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual(list(Path(home).iterdir()), [])
        return result.stdout.rstrip() if raw else re.sub(r"\x1b\[[0-9;]*m", "", result.stdout).rstrip()

    def test_readme_settings(self):
        blocks = re.findall(r"```json\n(.*?)\n```", README, re.S)
        self.assertTrue(blocks)
        for block in blocks:
            entry = json.loads(block)["statusLine"]
            self.assertTrue(entry["enabled"])
            self.assertEqual(entry["type"], "command")
            self.assertIn("antigravity-cli/statusline.py", entry["command"])

    def test_claude_python_entry_is_also_stdin_only(self):
        payload = {"model": {"id": "Demo"}, "effort": {"level": "high"},
                   "context_window": {"used_percentage": 0},
                   "workspace": {"current_dir": "/example"},
                   "rate_limits": {"seven_day": {"used_percentage": 100, "resets_at": 0}}}
        portable = ROOT / "claude-code" / "claude_statusline.py"
        self.assertEqual(self.render(payload, portable), "Demo (high) | Ctx: 0% | Wk: 100% → 0m")
        self.assertEqual(self.render(payload, portable, COLUMNS="24"), "Demo C0% W:100%(0m)")
        self.assertEqual(self.render(payload, portable, COLUMNS="20"), "C0% W:100%(0m)")

    def test_windows_folder_utf8_and_color_modes(self):
        data = {"workspace": {"current_dir": "C:\\My Projects\\项目\\"},
                "model": {"display_name": "示例\x1b[31m\nX"}, "terminal_width": 120,
                "context_window": {"used_percentage": 80},
                "quota": {"weekly": {"remaining_fraction": 0.5, "reset_in_seconds": 120}}}
        output = self.render(data, raw=True, NO_COLOR="1")
        self.assertIn("项目", output)
        self.assertNotIn("My Projects", output)
        self.assertNotIn("\x1b", output)
        self.assertEqual(len(output.splitlines()), 2)
        self.assertIn("\x1b[", self.render(data, raw=True, STATUSLINE_ASCII="1"))
        dumb = self.render(data, raw=True, TERM="dumb")
        self.assertTrue(dumb.isascii())
        self.assertNotIn("\x1b", dumb)
        self.assertIn("Weekly 50% (2m)", dumb)

    def test_missing_fields_and_reset_time(self):
        self.assertEqual(self.render(["unexpected"]), "")
        data = {"terminal_width": "bad", "task_count": [], "cost": {"total_usd": "NaN"},
                "agent_state": 1, "model": [], "workspace": 42, "subagents": [None],
                "context_window": {"used_percentage": "35.2"},
                "quota": {"weekly": {"remaining_fraction": "0.25",
                                     "reset_time": "2000-01-01T00:00:00Z"}}}
        self.assertEqual(self.render(data, COLUMNS="60"), "● READY │ CTX 35%\nQuota Weekly 25% (now)")
        data["terminal_width"] = 120
        self.assertIn("CTX 35%", self.render(data, STATUSLINE_WIDTH="40"))
        data["quota"]["weekly"] = {"remaining_fraction": "invalid"}
        self.assertIn("Weekly --", self.render(data))

    def test_column_limits(self):
        data = {"model": {"id": "示例模型🔧" * 3}, "context_window": {"used_percentage": 90},
                "workspace": {"current_dir": "/test/" + "長" * 25},
                "agent_state": "working", "task_count": 4, "cost": {"total_usd": 123},
                "rate_limits": {"five_hour": {"used_percentage": 17},
                                "seven_day": {"used_percentage": 67}},
                "quota": {"weekly": {"remaining_fraction": 0.72},
                          "5h": {"remaining_fraction": 0.84},
                          "credits": {"remaining_amount": 500},
                          "extra-window": {"remaining_fraction": 0.2}}}
        def cells(line):
            text = re.sub(r"\x1b\[[0-9;]*m", "", line)
            return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)

        with patch.dict(os.environ, {"TERM": "xterm", "NO_COLOR": ""}, clear=True):
            agy = runpy.run_path(str(SCRIPT))
            claude = runpy.run_path(str(ROOT / "claude-code" / "claude_statusline.py"))
            for limit in range(1, 161):
                os.environ["COLUMNS"] = str(limit + 4)
                lines = (agy["render_main_line"](data, limit),
                         agy["render_quota_line"](data["quota"], limit),
                         claude["render"](data))
                for line in lines:
                    self.assertLessEqual(cells(line), limit, line)
                if limit >= 24:
                    self.assertIn("90%", lines[0].replace(".0%", "%"))
                    self.assertIn("84%", lines[1])
                    self.assertIn("67%", lines[2])

    def test_legacy_path(self):
        data = {"agent_state": "working", "context_window": {"used_percentage": 35}}
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.check_output(
                [sys.executable, "-I", "-B", "-S", str(ROOT / "statusline.py")],
                input=json.dumps(data), encoding="utf-8", cwd=home,
                env={"HOME": home, "PATH": "", "NO_COLOR": "1"}, timeout=5,
            )
        self.assertEqual(result.rstrip(), self.render(data))

    def test_wide_and_narrow_previews(self):
        data = json.loads(README.split("<<'JSON'\n", 1)[1].split("\nJSON", 1)[0])
        previews = re.findall(r"```text\n(.*?)\n```", README, re.S)
        self.assertEqual(self.render(data), previews[0])
        self.assertEqual(self.render({**data, "terminal_width": 70}), previews[1])
        self.assertEqual(self.render({**data, "terminal_width": 40}), previews[2])

    def test_windows_examples_and_standalone_downloads(self):
        for directory in ("claude-code", "antigravity-cli"):
            readme = (ROOT / directory / "README.md").read_text(encoding="utf-8")
            section = readme.split("### Windows\n")[1].split("\n## ")[0]
            command = json.loads(section.split("```json\n")[1].split("```")[0])["statusLine"]["command"]
            args = shlex.split(command)
            self.assertEqual(args[:-1], ["py", "-3", "-I", "-B", "-S"])
            source = ROOT / Path(args[-1]).relative_to("C:/Tools/cli-statuslines")
            self.assertEqual(source.parent.name, directory)
            with tempfile.TemporaryDirectory(prefix="CLI 测试 ") as temp:
                standalone = Path(temp) / source.name
                standalone.write_bytes(source.read_bytes())
                payload = {"model": {"display_name": "Demo"}}
                self.assertIn("Demo", self.render(payload, standalone))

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
