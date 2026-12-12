# Claude Code Skill Not Working? Find Out Why Your Claude Code Skill Doesn't Trigger

**Claude Skill Doctor finds out why your Claude Code skill doesn't trigger, and fixes it in 5 minutes. Checks description, token budget, duplicates, and frontmatter, offline.**

If your Claude Code skill never fires, the problem is almost always in the skill itself — a missing or vague description, a description that eats the token budget, or a duplicate. This tool reads your skills folder, checks each `SKILL.md`, and tells you exactly what to fix, skill by skill.

No install. No API key. No network. Python 3.9+ and the standard library only. For anyone whose Claude Code skill is installed but never triggers.

[![tests](https://github.com/toukirtasnim/claude-skill-doctor/actions/workflows/test.yml/badge.svg)](https://github.com/toukirtasnim/claude-skill-doctor/actions/workflows/test.yml)

![Claude Skill Doctor example: 6 skills checked, 1 PASS, 2 WARN, 3 FAIL, description budget 19,368 of 15,000 characters](assets/claude-skill-doctor.svg)

**Before:** a skill silently never fires — `6 skill(s) checked: 1 PASS, 2 WARN, 3 FAIL`, budget `19,368 / 15,000` characters.
**After:** every FAIL and WARN names the exact fix, and a clean skill reports `Result: PASS — no problems found.` (exit 0).

## Quickstart — value in 5 minutes

```bash
git clone https://github.com/toukirtasnim/claude-skill-doctor.git
cd claude-skill-doctor
sh examples/demo.sh
```

That one command proves the whole tool — broken demo skills caught (exit 1), then one good skill passing (exit 0). Real output:

```text
== Broken demo skills (expect FAIL, exit 1) ==
6 skill(s) checked: 1 PASS, 2 WARN, 3 FAIL
OVER BUDGET by 4,368 characters (~1,092 tokens). Descriptions past the budget may be dropped silently, so those skills may never trigger.
Result: FAIL — fix the FAIL items above, then run the doctor again.
exit code: 1

== One good skill (expect PASS, exit 0) ==
1 skill(s) checked: 1 PASS, 0 WARN, 0 FAIL
Result: PASS — no problems found.
exit code: 0
```

No real skills needed for the demo — it always works, even if you have no Claude skills installed yet. The same check directly: `python3 -m skill_doctor examples/broken-skills` (needs Python 3.9 or newer: `python3 --version`).

That checks 6 demo skills and finds the problems in seconds. Then run it on your own skills:

```bash
python3 -m skill_doctor ~/.claude/skills
```

## What you get

- **PASS / WARN / FAIL for every skill**, with the exact fix for each one
- **Token budget check**: total description characters vs the 15,000-character budget, with an estimated token count (characters / 4, estimate only) and the biggest descriptions to trim first
- **Duplicate check**: duplicate names and duplicate / near-duplicate descriptions (word overlap 0.70 or more)
- **Vague description check**: descriptions with no trigger phrase and generic words like "helps with various things etc."
- **Frontmatter check**: missing file, missing frontmatter, missing name, name over 64 characters
- **JSON output** with `--json` for scripts and CI

## Example output (real output)

Run this:

```bash
python3 -m skill_doctor examples/broken-skills
```

You get this (exit code 1, because 3 skills FAIL):

```text
Claude Skill Doctor
Skills folder: examples/broken-skills

6 skill(s) checked: 1 PASS, 2 WARN, 3 FAIL
Description budget: 19,368 / 15,000 characters (~4,842 tokens, estimate: chars / 4)
OVER BUDGET by 4,368 characters (~1,092 tokens). Descriptions past the budget may be dropped silently, so those skills may never trigger.
Biggest descriptions (trim these first):
  - bloated-helper: 19,109 characters
  - good-helper: 78 characters
  - copy-helper-a: 72 characters

[WARN] bloated-helper — bloated-helper
  Description: Use when you need a very long description that repeats itself and wastes the token budget. Use when you need a very l...
  WARN: description is 19109 characters (over 800) — it eats the token budget
    Fix: Trim the description to under 200 characters. Move the detail into the body of SKILL.md.

[FAIL] copy-helper-a — copy-helper-a
  Description: Use when you need to check code for errors and fix bugs in your project.
  FAIL: duplicate description (similarity 1.00) with 'copy-helper-b'
    Fix: Make the two descriptions different: each should name a different trigger. If they do the same job, delete one.

[FAIL] copy-helper-b — copy-helper-b
  Description: Use when you need to check code for errors and fix bugs in your project.
  FAIL: duplicate description (similarity 1.00) with 'copy-helper-a'
    Fix: Make the two descriptions different: each should name a different trigger. If they do the same job, delete one.

[PASS] good-helper — good-helper
  Description: Use when you need to review Python code for bugs. Trigger: "review this code".

[FAIL] no-description — no-description
  FAIL: missing description in frontmatter
    Fix: Add a description that starts with 'Use when ...' and names one trigger phrase, e.g. 'Use when you need to review Python code for bugs. Trigger: "review this code".'

[WARN] vague-helper — vague-helper
  Description: Helps with various coding things etc.
  WARN: description is vague: no trigger phrase and generic words, so Claude cannot tell when to use it
    Fix: Rewrite the description to start with 'Use when ...' and add a concrete trigger, e.g. 'Use when you need to review Python code for bugs. Trigger: "review this code".' Keep it under 200 characters.

Result: FAIL — fix the FAIL items above, then run the doctor again.
```

## Usage

```bash
python3 -m skill_doctor [skills-dir] [--json] [--help]
```

- `skills-dir` defaults to `~/.claude/skills` — the folder that contains one folder per skill, each with a `SKILL.md`.
- A single skill folder works too: `python3 -m skill_doctor ./my-skill`
- `--json` prints the same report as JSON.
- `--help` shows the options. `--version` shows the version.

| Exit code | Meaning |
|---|---|
| `0` | No FAIL (PASS or WARN only) |
| `1` | At least one FAIL |
| `2` | Error — folder not found, not a folder, or no skills found in the folder |

`--json` prints the same report (same verdicts, same exit code) as JSON for scripts and CI.

Note: commands below use `python3`, which is what a fresh Linux or macOS machine ships with. On Windows, `python` usually works instead — use whichever one runs Python on your machine.

## How it works

1. Finds every folder under your skills folder that should contain a `SKILL.md`.
2. Reads the frontmatter at the top of each `SKILL.md` — the `name:` and `description:` lines. It uses a small built-in parser for simple `key: value` lines, so there is no PyYAML dependency.
3. Scores each skill: name present and 64 characters or less, description present, description not vague, description not over 800 characters, no duplicate name, no duplicate description.
4. Adds up all description characters and compares them with the 15,000-character budget. Skills past that budget may be dropped silently, so the report lists the biggest descriptions first.

A good description starts with "Use when …" and names one trigger phrase:

```yaml
---
name: code-reviewer
description: Use when you need to review Python code for bugs. Trigger: "review this code".
---
```

## FAQ

**How do I fix a Claude Code skill that doesn't trigger?**
Run this on your skills folder, fix the FAIL items first (missing/vague description, duplicates), then the WARN items, and re-run until it reports PASS.

**My skill is installed but Claude never uses it. Is this the tool?**
Yes — that is exactly what it is for. Run it on your skills folder and fix the FAIL items first, then the WARN items.

**My skill worked yesterday and stopped working. What changed?**
Usually a new skill was added. Its description pushed the total over the 15,000-character budget, and a description past the budget can be dropped silently. The report shows the total and the biggest descriptions.

**Does it fix my skills for me?**
No. It tells you the exact fix for each skill, and you edit the `SKILL.md` yourself. That keeps you in control of the wording.

**Does it need an API key or the internet?**
No. It only reads local files. It never uploads anything.

**Does it replace `claude plugin validate`?**
No. That tool checks that frontmatter parses. This tool checks the things it does not: trigger wording, token budget, duplicate descriptions, and name conflicts. Use both.

**Why is the token count an estimate?**
It is characters / 4, not a tokenizer. It is close enough to tell you when you are over budget, and it is labelled as an estimate everywhere it appears. Do not use it for billing.

**Can I use it in CI?**
Yes. Run it with `--json`, and fail the build when the exit code is 1.

## What it does NOT do

- It does not talk to Claude, Claude Code, or any API, and it cannot guarantee a skill will trigger — triggering also depends on the model and the conversation.
- It does not edit, move, or delete your skills.
- It does not read your prompts, conversations, or API usage.
- It does not measure exact tokens — the count is an estimate (characters / 4).
- It only parses simple `key: value` frontmatter. Complex YAML (nested lists, multi-line values) is not supported — keep `name:` and `description:` on one line each.

## Troubleshooting

| Message | Cause | Fix |
|---|---|---|
| `Error: folder not found: …` (exit 2) | Wrong path | Pass the folder that contains your skills, e.g. `python3 -m skill_doctor ~/.claude/skills` |
| `Error: not a folder: …` (exit 2) | You passed a file | Pass the skills folder (or one skill's folder), not a `SKILL.md` file |
| `No skills found in …` (exit 2) | Empty folder, or no `SKILL.md` inside | Each skill needs its own folder with a `SKILL.md`; check you pointed at the parent folder |
| `No module named skill_doctor` | Run from outside the cloned folder | `cd claude-skill-doctor` first — the `python3 -m` path works from the repo root, no install or `chmod` needed |
| A good description flagged vague (WARN) | It uses none of "use when" / "whenever" / "trigger:" | Judge for yourself, or add a trigger phrase — see Limits below |

## Limits

- Token budget: 15,000 characters, from published Claude Code troubleshooting guides. The budget is not published by Anthropic as an official number, so it is treated as a guide, not a guarantee.
- Duplicate detection uses word overlap (0.70 or more). Two skills that do similar work with different wording may not be flagged.
- Vague detection looks for trigger phrases ("use when", "whenever", "trigger:") and generic words. A well-written description that uses none of those phrases may be flagged as vague — read the fix and judge for yourself.

## More from this series

Free Claude Code diagnosers by the same author, same rules — worked example, offline, no sign-up:

- [claude-skill-fake-check](https://github.com/toukirtasnim/claude-skill-fake-check) — check if a skill is fake (binaries, install hooks, provenance) before you install it
- [claude-skill-budget-fit](https://github.com/toukirtasnim/claude-skill-budget-fit) — too many skills? Fit them all in the listing budget, with the fix generated
- [claude-unknown-skill](https://github.com/toukirtasnim/claude-unknown-skill) — Claude Code says `Unknown skill: <name>`? Find the one cause out of seven, and the fix
- [claude-prompt-too-long](https://github.com/toukirtasnim/claude-prompt-too-long) — "Prompt is too long"? Paste the exact error, get the cause and first command to run

## Tests

```bash
python3 -m unittest discover -s tests -v
```

23 tests, standard library only. They cover frontmatter parsing, budget, duplicates, vague descriptions, missing files, empty folders, and the CLI exit codes. Found a bug or want a check added? Open an issue — templates are in `.github/ISSUE_TEMPLATE/`.

## License

MIT. See [LICENSE](LICENSE). Built by [Toukir Tasnim Chowdhury](https://github.com/toukirtasnim) — one useful repo a day.
