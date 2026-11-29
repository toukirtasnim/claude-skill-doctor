"""Tests for skill_doctor.doctor — stdlib unittest only."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from skill_doctor.doctor import (
    BUDGET_CHARS,
    diagnose,
    estimate_tokens,
    parse_frontmatter,
    render_text,
    report_to_dict,
)


def write_skill(base: Path, folder: str, name: str | None, description: str | None):
    folder_path = base / folder
    folder_path.mkdir(parents=True, exist_ok=True)
    lines = ["---"]
    if name is not None:
        lines.append(f"name: {name}")
    if description is not None:
        lines.append(f"description: {description}")
    lines.append("---")
    lines.append("")
    lines.append("# Demo skill")
    (folder_path / "SKILL.md").write_text("\n".join(lines), encoding="utf-8")
    return folder_path


class TestParseFrontmatter(unittest.TestCase):
    def test_parses_name_and_description(self):
        fields, error = parse_frontmatter(
            "---\nname: my-skill\ndescription: Use when you need help.\n---\n\n# Body\n"
        )
        self.assertIsNone(error)
        self.assertEqual(fields["name"], "my-skill")
        self.assertEqual(fields["description"], "Use when you need help.")

    def test_unquotes_values(self):
        fields, error = parse_frontmatter(
            '---\nname: "my-skill"\ndescription: \'Use when you need help.\'\n---\n'
        )
        self.assertIsNone(error)
        self.assertEqual(fields["name"], "my-skill")

    def test_missing_frontmatter(self):
        _, error = parse_frontmatter("# No frontmatter\n")
        self.assertIsNotNone(error)
        self.assertIn("no frontmatter", error)

    def test_unclosed_frontmatter(self):
        _, error = parse_frontmatter("---\nname: x\n")
        self.assertIsNotNone(error)
        self.assertIn("not closed", error)

    def test_bad_line(self):
        _, error = parse_frontmatter("---\nnot-a-pair\n---\n")
        self.assertIsNotNone(error)


class TestDiagnose(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_good_skill_passes(self):
        write_skill(
            self.base,
            "good",
            "good",
            "Use when you need to review Python code for bugs. Trigger: \"review this code\".",
        )
        report = diagnose(self.base)
        self.assertEqual(len(report.skills), 1)
        self.assertEqual(report.skills[0].status, "PASS")
        self.assertEqual(report.counts, {"PASS": 1, "WARN": 0, "FAIL": 0})

    def test_missing_description_fails(self):
        write_skill(self.base, "nodesc", "nodesc", None)
        report = diagnose(self.base)
        self.assertEqual(report.skills[0].status, "FAIL")
        self.assertTrue(any("missing description" in i.message for i in report.skills[0].issues))

    def test_vague_description_warns(self):
        write_skill(self.base, "vague", "vague", "Helps with various coding things etc.")
        report = diagnose(self.base)
        self.assertEqual(report.skills[0].status, "WARN")
        self.assertTrue(any("vague" in i.message for i in report.skills[0].issues))

    def test_name_too_long_fails(self):
        write_skill(self.base, "longname", "x" * 65, "Use when you need help with code.")
        report = diagnose(self.base)
        self.assertEqual(report.skills[0].status, "FAIL")
        self.assertTrue(any("65 characters" in i.message for i in report.skills[0].issues))

    def test_missing_skill_file_fails(self):
        (self.base / "empty-folder").mkdir()
        report = diagnose(self.base)
        self.assertEqual(report.skills[0].status, "FAIL")
        self.assertTrue(any("missing SKILL.md" in i.message for i in report.skills[0].issues))

    def test_missing_frontmatter_fails(self):
        folder = self.base / "nofm"
        folder.mkdir()
        (folder / "SKILL.md").write_text("# No frontmatter\n", encoding="utf-8")
        report = diagnose(self.base)
        self.assertEqual(report.skills[0].status, "FAIL")

    def test_duplicate_descriptions_fail(self):
        desc = "Use when you need to check code for errors and fix bugs in your project."
        write_skill(self.base, "a", "a-skill", desc)
        write_skill(self.base, "b", "b-skill", desc)
        report = diagnose(self.base)
        self.assertEqual([s.status for s in report.skills], ["FAIL", "FAIL"])
        self.assertTrue(
            any("duplicate description" in i.message for s in report.skills for i in s.issues)
        )

    def test_duplicate_names_fail(self):
        write_skill(self.base, "a", "same-name", "Use when you need to review code.")
        write_skill(self.base, "b", "same-name", "Use when you need to test code.")
        report = diagnose(self.base)
        self.assertTrue(all(s.status == "FAIL" for s in report.skills))

    def test_over_budget(self):
        write_skill(self.base, "big", "big", "Use when you need help. " + "x" * (BUDGET_CHARS + 100))
        report = diagnose(self.base)
        self.assertTrue(report.over_budget)
        self.assertGreater(report.total_description_chars, BUDGET_CHARS)

    def test_estimate_tokens(self):
        self.assertEqual(estimate_tokens(4000), 1000)
        self.assertEqual(estimate_tokens(15000), 3750)

    def test_single_skill_folder(self):
        # skills_dir itself is a skill (contains SKILL.md directly).
        write_skill(self.base, ".", "solo", "Use when you need to review code.")
        # write_skill created base/. which is base itself; check diagnose handles it
        report = diagnose(self.base)
        self.assertEqual(len(report.skills), 1)
        self.assertEqual(report.skills[0].status, "PASS")

    def test_render_and_json_agree(self):
        write_skill(self.base, "good", "good", "Use when you need to review code.")
        report = diagnose(self.base)
        text = render_text(report, self.base)
        self.assertIn("1 skill(s) checked", text)
        self.assertIn("Result: PASS", text)
        data = report_to_dict(report, self.base)
        self.assertEqual(data["summary"]["pass"], 1)
        self.assertEqual(data["skills"][0]["status"], "PASS")
        # JSON must be serialisable
        json.dumps(data)


if __name__ == "__main__":
    unittest.main()
