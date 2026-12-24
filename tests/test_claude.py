"""Offline tests with a fixed clock and an isolated home."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "claude-code" / "statusline.sh"
NOW = 1800000000


@unittest.skipUnless(os.name == "posix" and shutil.which("jq") and shutil.which("git"),
                     "Bash tests require a POSIX system, jq and git")
class ClaudeStatusLineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        for tool in ("jq", "git"):
            (self.bin / tool).symlink_to(shutil.which(tool))
        clock = self.bin / "date"
        clock.write_text(f"#!/bin/sh\necho {NOW}\n")
        clock.chmod(0o755)
        self.env = {
            "HOME": str(self.home),
            "TMPDIR": str(self.home),
            "PATH": str(self.bin),
            "GIT_CONFIG_NOSYSTEM": "1",
            "NO_COLOR": "1",
        }

    def render(self, payload, script=SCRIPT, **options):
        result = subprocess.run(
            [str(script)], input=json.dumps(payload), encoding="utf-8",
            env={**self.env, **options}, cwd=self.home,
            capture_output=True, check=True, timeout=5,
        )
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_context_and_both_windows(self):
        payload = {
            "model": {"display_name": "Sonnet"},
            "effort": {"level": "high"},
            "context_window": {"used_percentage": 34},
            "rate_limits": {
                "five_hour": {"used_percentage": 17.2, "resets_at": NOW + 8040},
                "seven_day": {"used_percentage": 60, "resets_at": NOW + 273600},
            },
        }
        self.assertEqual(self.render(payload),
                         "Sonnet (high) | Ctx: 34% | 5h: 17% → 2h 14m | Wk: 60% → 3d 4h")

    def test_missing_and_zero_values(self):
        self.assertEqual(self.render({}), "")
        self.assertEqual(self.render({"context_window": {"used_percentage": 0}}), "Ctx: 0%")
        window = {"used_percentage": 0}
        data = {"rate_limits": {"seven_day": window}}
        self.assertEqual(self.render(data), "Wk: 0%")
        window["resets_at"] = NOW + 719
        self.assertEqual(self.render(data), "Wk: 0% → 11m")
        window["resets_at"] = NOW - 10
        self.assertEqual(self.render(data), "Wk: 0% → 0m")

    def test_effort_fallback_order(self):
        config = self.home / "example config"
        config.mkdir()
        (config / "settings.json").write_text(json.dumps({
            "effortLevel": "low", "modelSettings": {"demo": {"effortLevel": "high"}}
        }))
        self.env["CLAUDE_CONFIG_DIR"] = str(config)
        data = {"model": {"display_name": "Demo"}}
        self.assertEqual(self.render(data), "Demo (low)")
        data["model"]["id"] = "demo"
        self.assertEqual(self.render(data), "Demo (high)")
        data["effort"] = {"level": "medium"}
        self.assertEqual(self.render(data), "Demo (medium)")

    def test_display_text_is_literal(self):
        name = r"Demo\c"
        self.assertEqual(self.render({"model": {"display_name": name}}), name)
        self.assertEqual(self.render({"model": {"display_name": "Bad\x1b[0m"}}), "")
        color = self.render({"model": {"display_name": "Demo"}}, NO_COLOR="")
        self.assertEqual(color, "\x1b[1;38;2;95;215;255mDemo\x1b[0m")

    def test_readme_settings(self):
        doc = SCRIPT.with_name("README.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```json\n(.*?)\n```", doc, re.S)
        self.assertGreaterEqual(len(blocks), 2)
        for block in blocks:
            entry = json.loads(block)["statusLine"]
            self.assertEqual(entry["type"], "command")
            self.assertRegex(entry["command"], r"claude-code/(statusline\.sh|claude_statusline\.py)")

    def test_legacy_path(self):
        data = {"model": {"display_name": "Sonnet"}, "context_window": {"used_percentage": 34}}
        self.assertEqual(self.render(data, ROOT / "statusline.sh"), self.render(data))

    def test_missing_jq_uses_portable_entry(self):
        only_python = self.home / "python bin"
        only_python.mkdir()
        (only_python / "python3").symlink_to(sys.executable)
        data = {"model": {"display_name": "Demo"}, "rate_limits": {"five_hour": {"used_percentage": 0}}}
        for script in (SCRIPT, ROOT / "statusline.sh"):
            result = self.render(data, script, PATH=str(only_python))
            self.assertEqual(result, "Demo | 5h: 0%")
        self.assertEqual(self.render(data, PATH=""), "")

    def test_exported_dumb_and_ascii_options(self):
        sample = {"model": {"id": "示例"}, "rate_limits": {
            "five_hour": {"used_percentage": 2, "resets_at": NOW + 60}}}
        result = self.render(sample, TERM="dumb", NO_COLOR="")
        self.assertEqual(result, "?? | 5h: 2% -> 1m")
        self.assertEqual(result, self.render(sample, STATUSLINE_ASCII="1"))
        self.assertIn("示例", self.render(sample))

    def test_terminal_width_and_payload_variations(self):
        data = {"model": {"display_name": "很长的名字" * 10}, "effort": [],
                "context_window": {"used_percentage": 34},
                "rate_limits": {"five_hour": {"used_percentage": 17, "resets_at": NOW + 300},
                                "seven_day": {"used_percentage": 60, "resets_at": NOW + 3600}}}
        for width in [4, 9, 24, 40, 80, 120]:
            actual = self.render(data, COLUMNS=str(width), NO_COLOR="")
            plain = re.sub(r"\x1b\[[0-9;]*m", "", actual)
            self.assertLessEqual(len(plain.encode("utf-8")), width - 4)
            if width >= 24:
                for s in ["34%", "17%", "60%"]:
                    self.assertIn(s, plain)
        self.assertEqual(self.render(data, STATUSLINE_WIDTH="020", COLUMNS="8"), "C34% 5h:17% W:60%")
        self.assertEqual(self.render({"model": [], "rate_limits": "?"}), "")

    def test_git_changes_and_detached_head(self):
        repo = self.home / "test repo"
        repo.mkdir()

        def git(*args):
            return subprocess.check_output(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                 *args], cwd=repo, env=self.env, text=True,
            ).strip()

        git("init", "-q")
        git("symbolic-ref", "HEAD", "refs/heads/main")
        file = repo / "sample.txt"
        file.write_text("first\nsecond\n")
        git("add", "sample.txt")
        git("commit", "-qm", "Initial version")
        payload = {"workspace": {"current_dir": str(repo)}}
        self.assertEqual(self.render(payload), "⎇ main")
        git("checkout", "-q", "--detach")
        file.write_text("first\nthird\nfourth\n")
        head = git("rev-parse", "--short", "HEAD")
        self.assertEqual(self.render(payload), f"⎇ {head} | (+2,-1)")
        self.assertEqual(self.render(payload, STATUSLINE_GIT="0"), "")


if __name__ == "__main__":
    unittest.main()
