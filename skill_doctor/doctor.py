"""Claude Skill Doctor — diagnose why a Claude Code skill doesn't trigger.

Stdlib only. No network, no API key, no file writes outside the report.

The budget figure is an estimate, not a tokenizer measurement:
Claude Code reads skill descriptions first, and descriptions that do
not fit in the description budget are dropped silently. Published
troubleshooting guides put that budget at roughly 15,000 characters
(about 4,000 tokens). We use characters/4 as the token estimate and
label it as an estimate everywhere it appears.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "1.0.0"

BUDGET_CHARS = 15_000
# Warn at 80% of budget, so the user can trim before skills go silent.
WARN_CHARS = 12_000
MAX_NAME_CHARS = 64
MAX_DESCRIPTION_CHARS = 800
VAGUE_DESCRIPTION_CHARS = 50

VAGUE_PHRASES = (
    "helps with",
    "helps you with",
    "assists with",
    "various",
    "etc",
    "stuff",
    "things",
    "general",
    "miscellaneous",
    "a bunch of",
)

TRIGGER_MARKERS = (
    "when ",
    "use when",
    "use this",
    "use it when",
    "whenever ",
    "trigger:",
    "if you ",
)

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_WORD_RE = re.compile(r"[a-z0-9]+")


def estimate_tokens(chars: int) -> int:
    """Rough token estimate: 1 token per 4 characters. Estimate only."""
    return chars // 4


@dataclass
class Issue:
    """One problem found in a skill, with the exact fix."""

    level: str  # "FAIL" or "WARN"
    message: str
    fix: str


@dataclass
class SkillResult:
    """Diagnosis for one skill folder."""

    folder: str
    name: str | None = None
    description: str | None = None
    description_chars: int = 0
    issues: list[Issue] = field(default_factory=list)

    @property
    def status(self) -> str:
        if any(i.level == "FAIL" for i in self.issues):
            return "FAIL"
        if self.issues:
            return "WARN"
        return "PASS"


def parse_frontmatter(text: str) -> tuple[dict[str, str], str | None]:
    """Parse the YAML-lite frontmatter at the top of a SKILL.md file.

    Only simple ``key: value`` lines are supported. That is deliberate:
    this tool has no PyYAML dependency. Quoted values are unquoted.
    Returns (fields, error). ``error`` is None on success.
    """
    if not text.startswith("---"):
        return {}, "no frontmatter: file does not start with ---"
    lines = text.splitlines()
    # lines[0] is "---"; find the closing "---".
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, "frontmatter is not closed: missing closing ---"
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return {}, f"frontmatter line is not 'key: value': {line.strip()!r}"
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        fields[key] = value
    return fields, None


def _words(text: str) -> set[str]:
    return set(_WORD_RE.findall(text.lower()))


def _is_vague(description: str) -> bool:
    lowered = description.lower()
    has_trigger = any(m in lowered for m in TRIGGER_MARKERS)
    if has_trigger:
        return False
    if len(description.strip()) < VAGUE_DESCRIPTION_CHARS:
        return True
    return any(p in lowered for p in VAGUE_PHRASES)


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def discover_skills(skills_dir: Path) -> list[SkillResult]:
    """Find every skill under ``skills_dir`` and diagnose it.

    A skill is a folder containing SKILL.md. A folder without SKILL.md
    is reported as FAIL (missing file). If ``skills_dir`` itself is a
    skill folder (it contains SKILL.md directly), it is the one skill.
    """
    results: list[SkillResult] = []

    def diagnose(folder: Path, skill_file: Path | None) -> SkillResult:
        result = SkillResult(folder=folder.name)
        if skill_file is None or not skill_file.exists():
            result.issues.append(
                Issue(
                    "FAIL",
                    "missing SKILL.md in this folder",
                    "Add a SKILL.md file in this folder, starting with "
                    "frontmatter: ---\nname: <skill-name>\n"
                    "description: Use when ...\n---",
                )
            )
            return result
        try:
            text = skill_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            result.issues.append(
                Issue(
                    "FAIL",
                    "SKILL.md is not readable UTF-8 text",
                    "Save SKILL.md as UTF-8 text.",
                )
            )
            return result
        fields, error = parse_frontmatter(text)
        if error is not None:
            result.issues.append(
                Issue(
                    "FAIL",
                    error,
                    "Add frontmatter at the top of SKILL.md:\n"
                    "---\nname: <skill-name>\n"
                    "description: Use when ...\n---",
                )
            )
            return result
        name = fields.get("name") or None
        description = fields.get("description") or None
        result.name = name
        result.description = description
        if name is not None:
            result.description_chars = len(description) if description else 0
        if not name:
            result.issues.append(
                Issue(
                    "FAIL",
                    "missing name in frontmatter",
                    "Add 'name: <skill-name>' to the frontmatter. "
                    "Use lowercase letters, numbers and hyphens only.",
                )
            )
        else:
            if len(name) > MAX_NAME_CHARS:
                result.issues.append(
                    Issue(
                        "FAIL",
                        f"name is {len(name)} characters (limit {MAX_NAME_CHARS})",
                        "Shorten the name to 64 characters or less, "
                        "lowercase letters, numbers and hyphens only.",
                    )
                )
            elif not _NAME_RE.match(name):
                result.issues.append(
                    Issue(
                        "WARN",
                        f"name {name!r} is not lowercase letters, numbers and hyphens",
                        "Rename it to lowercase letters, numbers and "
                        "hyphens only, e.g. 'code-reviewer'.",
                    )
                )
        if not description:
            result.issues.append(
                Issue(
                    "FAIL",
                    "missing description in frontmatter",
                    "Add a description that starts with 'Use when ...' "
                    "and names one trigger phrase, e.g. "
                    "'Use when you need to review Python code for bugs. "
                    "Trigger: \"review this code\".'",
                )
            )
        else:
            result.description_chars = len(description)
            if len(description) > MAX_DESCRIPTION_CHARS:
                result.issues.append(
                    Issue(
                        "WARN",
                        f"description is {len(description)} characters "
                        f"(over {MAX_DESCRIPTION_CHARS}) — it eats the token budget",
                        "Trim the description to under 200 characters. "
                        "Move the detail into the body of SKILL.md.",
                    )
                )
            if _is_vague(description):
                result.issues.append(
                    Issue(
                        "WARN",
                        "description is vague: no trigger phrase and "
                        "generic words, so Claude cannot tell when to use it",
                        "Rewrite the description to start with "
                        "'Use when ...' and add a concrete trigger, e.g. "
                        "'Use when you need to review Python code for bugs. "
                        "Trigger: \"review this code\".' "
                        "Keep it under 200 characters.",
                    )
                )
        return result

    if (skills_dir / "SKILL.md").exists():
        results.append(diagnose(skills_dir, skills_dir / "SKILL.md"))
        return results

    folders = sorted(
        [p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")],
        key=lambda p: p.name,
    )
    for folder in folders:
        results.append(diagnose(folder, folder / "SKILL.md"))

    # Duplicate names.
    seen_names: dict[str, SkillResult] = {}
    for result in results:
        if not result.name:
            continue
        key = result.name.lower()
        if key in seen_names:
            for dup in (seen_names[key], result):
                dup.issues.append(
                    Issue(
                        "FAIL",
                        f"duplicate skill name {result.name!r}",
                        "Give each skill a different name. If two skills "
                        "do the same job, delete one.",
                    )
                )
        else:
            seen_names[key] = result

    # Duplicate / near-duplicate descriptions (word overlap >= 0.7).
    for i, a in enumerate(results):
        if not a.description:
            continue
        for b in results[i + 1 :]:
            if not b.description:
                continue
            if a.description.strip().lower() == b.description.strip().lower():
                similarity = 1.0
            else:
                similarity = _jaccard(_words(a.description), _words(b.description))
            if similarity >= 0.7:
                for dup in (a, b):
                    if not any("duplicate description" in x.message for x in dup.issues):
                        other = b.folder if dup is a else a.folder
                        dup.issues.append(
                            Issue(
                                "FAIL",
                                f"duplicate description (similarity {similarity:.2f}) "
                                f"with '{other}'",
                                "Make the two descriptions different: each "
                                "should name a different trigger. If they do "
                                "the same job, delete one.",
                            )
                        )
    return results


@dataclass
class Report:
    skills: list[SkillResult]
    total_description_chars: int
    estimated_tokens: int
    budget_chars: int = BUDGET_CHARS
    over_budget: bool = False

    @property
    def counts(self) -> dict[str, int]:
        counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
        for skill in self.skills:
            counts[skill.status] += 1
        return counts


def diagnose(skills_dir: Path) -> Report:
    """Run the full diagnosis on a skills directory."""
    skills = discover_skills(skills_dir)
    total = sum(s.description_chars for s in skills)
    return Report(
        skills=skills,
        total_description_chars=total,
        estimated_tokens=estimate_tokens(total),
        over_budget=total > BUDGET_CHARS,
    )


def render_text(report: Report, skills_dir: Path) -> str:
    """Render the 1-page terminal report."""
    counts = report.counts
    lines: list[str] = []
    lines.append("Claude Skill Doctor")
    lines.append(f"Skills folder: {skills_dir}")
    lines.append("")
    lines.append(
        f"{len(report.skills)} skill(s) checked: "
        f"{counts['PASS']} PASS, {counts['WARN']} WARN, {counts['FAIL']} FAIL"
    )
    lines.append(
        f"Description budget: {report.total_description_chars:,} / "
        f"{report.budget_chars:,} characters "
        f"(~{report.estimated_tokens:,} tokens, estimate: chars / 4)"
    )
    if report.over_budget:
        over = report.total_description_chars - report.budget_chars
        lines.append(
            f"OVER BUDGET by {over:,} characters (~{estimate_tokens(over):,} tokens). "
            "Descriptions past the budget may be dropped silently, "
            "so those skills may never trigger."
        )
        biggest = sorted(
            report.skills, key=lambda s: s.description_chars, reverse=True
        )[:3]
        lines.append("Biggest descriptions (trim these first):")
        for skill in biggest:
            if skill.description_chars:
                lines.append(
                    f"  - {skill.folder}: {skill.description_chars:,} characters"
                )
    elif report.total_description_chars >= WARN_CHARS:
        lines.append(
            f"Close to the budget ({WARN_CHARS:,} characters is 80%). "
            "Trim long descriptions before adding more skills."
        )
    else:
        lines.append("Budget: OK.")
    lines.append("")
    for skill in report.skills:
        name = skill.name or "(no name)"
        lines.append(f"[{skill.status}] {skill.folder} — {name}")
        if skill.description:
            preview = skill.description.strip().replace("\n", " ")
            if len(preview) > 120:
                preview = preview[:117] + "..."
            lines.append(f"  Description: {preview}")
        for issue in skill.issues:
            lines.append(f"  {issue.level}: {issue.message}")
            for fix_line in issue.fix.splitlines():
                lines.append(f"    Fix: {fix_line}")
        lines.append("")
    if counts["FAIL"]:
        lines.append(
            "Result: FAIL — fix the FAIL items above, then run the doctor again."
        )
    elif counts["WARN"]:
        lines.append("Result: WARN — usable, but fix the WARN items so skills trigger reliably.")
    else:
        lines.append("Result: PASS — no problems found.")
    return "\n".join(lines).rstrip() + "\n"


def report_to_dict(report: Report, skills_dir: Path) -> dict:
    """JSON form of the report (same data, same exit code)."""
    return {
        "skills_dir": str(skills_dir),
        "summary": {
            "checked": len(report.skills),
            "pass": report.counts["PASS"],
            "warn": report.counts["WARN"],
            "fail": report.counts["FAIL"],
            "total_description_chars": report.total_description_chars,
            "estimated_tokens": report.estimated_tokens,
            "budget_chars": report.budget_chars,
            "over_budget": report.over_budget,
            "token_estimate_note": "chars / 4, estimate only, not a tokenizer",
        },
        "skills": [
            {
                "folder": s.folder,
                "name": s.name,
                "description": s.description,
                "description_chars": s.description_chars,
                "status": s.status,
                "issues": [
                    {"level": i.level, "message": i.message, "fix": i.fix}
                    for i in s.issues
                ],
            }
            for s in report.skills
        ],
    }


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(
        prog="skill-doctor",
        description=(
            "Find out why your Claude Code skill doesn't trigger. "
            "Checks description, token budget, duplicates and frontmatter, offline."
        ),
    )
    parser.add_argument(
        "skills_dir",
        nargs="?",
        default=str(Path.home() / ".claude" / "skills"),
        help="folder containing your skills (default: ~/.claude/skills)",
    )
    parser.add_argument(
        "--json", action="store_true", help="print the report as JSON instead of text"
    )
    parser.add_argument(
        "--version", action="version", version=f"skill-doctor {__version__}"
    )
    args = parser.parse_args(argv)

    skills_dir = Path(args.skills_dir).expanduser()
    if not skills_dir.exists():
        print(f"Error: folder not found: {skills_dir}", file=sys.stderr)
        print("Pass the folder that contains your skills, e.g.:", file=sys.stderr)
        print("  python3 -m skill_doctor ~/.claude/skills", file=sys.stderr)
        return 2
    if not skills_dir.is_dir():
        print(f"Error: not a folder: {skills_dir}", file=sys.stderr)
        return 2

    report = diagnose(skills_dir)
    if not report.skills:
        # Never report PASS when nothing was checked — that is a false
        # all-clear for a user who typed the wrong path or an empty folder.
        print(
            f"No skills found in {skills_dir} — check the folder path "
            "(each skill needs its own folder with a SKILL.md).",
            file=sys.stderr,
        )
        return 2
    if args.json:
        print(json.dumps(report_to_dict(report, skills_dir), indent=2))
    else:
        print(render_text(report, skills_dir), end="")
    return 1 if report.counts["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
