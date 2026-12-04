# 07. Task backlog for v1

Tasks in dependency order. The format follows `../07-task-backlog.md`: a BDD story with Given and Then lines, the IDs it covers, a gate and its dependencies.
Sizes: S under half a day, M about a day, L two or three days. A task is done when its gate passes with its bad input rejected.
Numbering: the audit story T84 is the base of v1. A task that lands is deleted from this file.
A path marked "(new)" does not exist yet. A task that adds IDs adds them to the contract (see `02-contract-v0.8.md`).
No task pushes to a remote. A paid run is never part of `make check`.

## Part E. Free end to end, paid step, plugin (goal VG3)

## Part F. Experiments (goals VG1 to VG3)

### T101. Run the free experiments on the four repos (M)
As an owner, I want EX1 to EX6 run and stored, so that the thresholds of v1 come from data.
- Given EX1 to EX6 of `05-experiments.md`, then each result is a stored file with its command and its date.
- Given EX2, then MIN_USAGE_SESSIONS gets a value and US2 uses it.
- Given EX3, then the Shrink threshold gets a value, or the task states that there is none.
- Given EX4, then the three mask results are stored as fixtures.
- Given a failed pass criterion, then the plan changes as `05-experiments.md` says.
- IDs: none. Gate: the stored files and a test that reads them (new). Deps: none.

### T102. Paid experiments PX1 to PX4, last (S each)
As an owner, I want each paid run approved one at a time, so that no spend surprises me.
- Given PX1 to PX4, then each is listed with its command and its worst case before it runs.
- Given an approval, then the run stays at or below its worst case.
- Given a finished run, then the result is stored with its cost.
- Given a change that follows from a result in gated-delivery, then it stays local. Nothing is pushed.
- IDs: none. Gate: the live gate of each run, defined with its approval. Deps: T101, T99.
