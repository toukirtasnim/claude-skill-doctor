#!/bin/sh
# One-command demo: broken demo skills are caught, a good skill passes.
set -u
cd "$(dirname "$0")/.." || exit 2
echo "== Broken demo skills (expect FAIL, exit 1) =="
python3 -m skill_doctor examples/broken-skills
echo "exit code: $?"
echo
echo "== One good skill (expect PASS, exit 0) =="
python3 -m skill_doctor examples/broken-skills/good-helper
echo "exit code: $?"
