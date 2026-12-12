# Contributing

Issues and pull requests welcome. Please:

- Run `python3 -m unittest discover -s tests` before opening a PR; all tests must pass, including from a copy with executable bits stripped (run wrappers via `python3`, never rely on `chmod +x`).
- Run `sh examples/demo.sh` and check the exit codes it prints match the README.
- Keep the checker standard-library only and offline; never edit the user's skills.
- Examples must stay fictional — no real people, projects, or employer data.
- If you change output wording, update the README example output to match exactly.
