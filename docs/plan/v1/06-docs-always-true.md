# 06. Docs that are always true

Goal VG4: a bad doc is worse than none. This file states the rule, the checks that exist and the gaps.

## The rule
A claim in a doc stays only if a script checks it against code or gate output. The script fails when the claim is false.
If no script can check a claim, delete the claim.
One exception exists. A line may carry the planned marker of the backlog, with the ID of an open task. Verified: `planned_errors` in `scripts/gates/docs_freshness.py` enforces it.
A dated snapshot may stay in a plan or research file only with its date and its command. It is history, not a claim about today.

## The deletion rule
1. A doc claim with no check and no open task is deleted in the next change that touches the doc.
2. A check that cannot fail does not count. Each new check ships with a seeded bad copy that makes it exit 1.
3. A task that lands deletes its own entry from the v1 backlog in the same change. The v1 plan gate (`scripts/gates/plan_checks.py`) fails when a path listed as "(new)" exists while its task entry stands.
4. A number in a doc is computed by a script or is not in the doc. Plan decisions carry the tag `[param]`. A number that a gate computes carries the tag `[check:name]`. Any other number fails the plan gate.

## What each doc claim is checked against
| Doc | Claim kind | Checked against | Gate | State today |
|---|---|---|---|---|
| `README.md` | Documented commands and flags | `USAGE` in `src/willitharness/cli.py` | `command_errors` in `docs_freshness.py` | Checked |
| `README.md` | `make` targets and the `make check` sentence | The Makefile | `make_errors` | Checked |
| `README.md` | Paths, the `.willitharness` folder, the Data terms, the isolation limits | The tree, `world.py`, `repo_checks.py` | `readme_path_errors`, `runtime_errors`, two repo checks | Checked |
| `README.md` | The offline quick start | The commands run in a copy | `tests/gates/test_readme_quick_start.py` | Checked |
| `README.md` | The before and after numbers | `fixtures/results/g4_4.json` | `tests/gates/test_readme_before_after.py` | Checked |
| `README.md` | The audit row: the report section names, the recommendation words, the usage privacy sentence and the policy sentence | `SECTION_HEADINGS` in `audit.py`, the `Recommendation` enum in `recommend.py`, `PRIVACY_RULE` in `usage.py`, `POLICY_LINE` in `recommend.py` | `audit_docs_errors` in `scripts/gates/audit_docs.py` | Checked |
| `docs/contract.md` | The contract is the source | The traceability table against features, tests, Lean, TLA+ | `scripts/gates/trace_check.py` | Checked |
| `docs/plan/*.md` | Counts, IDs, versions, planned markers | Backlog, features, contract | `docs_freshness.py`, `repo_checks.py` | Checked. No hand counts (task T79) |
| `docs/plan/v1/*.md` | Same as `docs/plan/*.md` | Same | Same, plus `scripts/gates/plan_checks.py` | Checked |
| `formal/tla/README.md` | Contract version, file list, counts | The contract, the folder, the cfg files | `scripts/gates/formal_checks.py` | Checked |
| `formal/lean/README.md` | Contract version, theorem and row counts | The contract, the Lean files, the JSON tables | `scripts/gates/formal_checks.py` | Checked |
| GitHub Pages | Every number and text on the site | `scripts/site/extract.py` reads README, contract, fixtures, gate output | `scripts/site/build.py --check` | Checked. The workflow has no `paths` filter on push |

## What stays generated
| Thing | How it is generated | Why it cannot go stale |
|---|---|---|
| The site pages | `scripts/site/build.py` reads README, contract, fixtures and gate output | `build.py --check` fails on a number it cannot trace to a source |
| The gate status file of the site | The build computes it. It is not tracked | `repo_checks.py` fails if it is tracked |
| `formal/tla/generated/` | `check_models.py` writes it | Same check |
| The v1 report numbers | The audit command computes them | No doc quotes them |

## Limits
- A script checks a claim only as well as its pattern reads the claim. Prose that no pattern reads is not checked. The deletion rule exists for that case.
- The site check proves the site matches its sources. It does not prove the sources are true.
- The plan gate reads digits only. A number written as a word is not checked.
- A landed task whose entry has no "(new)" path is not found by the plan gate. Its entry stays until a person deletes it.
