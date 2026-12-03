---
name: audit-rules
description: Scan a repository for the rules an agent loads and report which a behaviour test could measure. Use when the user asks to audit, scan or test the rules of a repository.
allowed-tools: Bash(willitharness audit *)
disallowed-tools: Edit Write NotebookEdit
---
Run `willitharness audit DIR` on the repository of the user.
DIR is the repository folder. Use `.` for the current folder.
If the command is not found, stop and tell the user that the audit tool is not installed.
Show the whole report to the user.
The audit writes nothing to DIR except the report file you name with `--output FILE`. It refuses a FILE inside DIR.
Never edit the repository of the user. The report proposes changes. It applies none.
Say that the scan predicts and does not measure.
Paid tests are a separate step. Start it only after the report, and only when the user asks.
Ask the user for a cap in US dollars. It becomes `--cap-usd N`.
Show the user the worst case: arms x reps x tasks x run cap, plus probe runs.
Run nothing paid until the user accepts the worst case.
Then run `willitharness paid-step DIR --plan PLAN --cap-usd N --agent AGENT --target-token T --control-token C`.
It writes run state to the folder where you run it, and refuses a folder inside DIR.
