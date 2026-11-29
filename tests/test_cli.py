"""CLI tests for skill_doctor — exit codes, --json, --help, missing folder."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "skill_doctor", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )


class TestCli(unittest.TestCase):
    def test_help_exits_zero(self):
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("skill", result.stdout.lower())

    def test_missing_folder_exits_two(self):
        result = run_cli("/definitely/not/a/real/folder-xyz")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr)

    def test_empty_folder_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli(tmp)
            self.assertEqual(result.returncode, 2)
            self.assertIn("No skills found", result.stderr)

    def test_examples_exit_one_and_show_fail(self):
        result = run_cli("examples/broken-skills")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL", result.stdout)
        self.assertIn("OVER BUDGET", result.stdout)
        self.assertIn("copy-helper-a", result.stdout)

    def test_json_output(self):
        result = run_cli("examples/broken-skills", "--json")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertEqual(data["summary"]["checked"], 6)
        self.assertGreater(data["summary"]["fail"], 0)
        self.assertTrue(data["summary"]["over_budget"])
        self.assertIn("token_estimate_note", data["summary"])

    def test_good_folder_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "good"
            folder.mkdir()
            (folder / "SKILL.md").write_text(
                "---\nname: good\n"
                "description: Use when you need to review Python code for bugs. "
                "Trigger: \"review this code\".\n---\n\n# Good\n",
                encoding="utf-8",
            )
            result = run_cli(str(Path(tmp)))
            self.assertEqual(result.returncode, 0)
            self.assertIn("Result: PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
