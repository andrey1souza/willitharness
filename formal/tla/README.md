# willitharness: TLA+ model of the run lifecycle (contract v0.7)

Status: spike. The model checks the lifecycle of section 7 of
`docs/contract.md` (v0.7). It does not check the
verdict numbers or agent behavior.

## Files

| File | What it is |
|---|---|
| `WillItHarness.tla` | The model. Operators `L1` to `L12`, `T1`, `T2`, `T2a` are the contract IDs. `V6` is the noise rule lifted to the lifecycle. |
| `Probes.tla` | 23 probes. Each says "this never happens". TLC must violate each one. |
| `nominal.cfg` `budget_tight.cfg` `unusable.cfg` `unknown_reach.cfg` `abort.cfg` `world_change.cfg` `two_tasks.cfg` `resume.cfg` `resume_big.cfg` `resume_world.cfg` `resume_abort.cfg` | One scenario each. |
| `AuditPipeline.tla` | The model of the audit pipeline. Operators `RO1`, `RO3` and `SC1` to `SC6` are the contract IDs. |
| `AuditProbes.tla` | The probes of the audit model. TLC must violate each one. |
| `AuditWalk.tla` | Extends `AuditPipeline.tla` and prints one state line per step, with the actions the model allows. The audit replay reads it. |
| `audit/` | One `.cfg` per audit scenario. |
| `check_models.py` | Runs every scenario, probe and mutant, for both models. Compares each result with what it must say. `--only audit` runs the audit model alone. |
| `generated/` | Files the runner writes: the 17 mutant specs and every probe and mutant `.cfg`. Safe to delete. Ignored by git; `repo_checks.py` fails if a file there is tracked. |
| `contract-issues.md` | Status of the earlier issues, the new gaps and the resume items. |

## What is modelled

- Plan states: Drafted, WorldValidated, ReachabilityChecked, Running, Complete,
  BudgetStopped, Aborted, Analyzed, Reported.
- Three arms: `LOO` (leave-one-out), `Rule`, and `Repeat` (the noise repeat of `LOO`). A
  plan may or may not include `Repeat`. That is what makes L8 testable.
- Per cell (arm, task): counters for attempts (started), usable runs, unusable runs, and
  recorded cost.
- Retry: an unusable run does not use up a rep. A start needs
  `usable + in flight < Reps` and `attempts < Reps + MaxRetries`. L4 caps usable runs
  at `Reps`. L9 caps attempts at `Reps + MaxRetries`.
- Run ends: `Record` ends a run as usable or unusable (harness failure, cost 0 to
  `RunCap`). `Timeout` ends a run as unusable and charges `RunCap` (A-CAP).
- Budget: a start needs `Spent + Reserved + RunCap <= budget`. `Reserved` is `RunCap`
  times the runs in flight.
- World: `WorldChanged` (a hash change) sets the world to not validated. From
  WorldValidated or ReachabilityChecked the plan goes back to Drafted. In Running it
  stays Running and no new run can start until `ValidateWorld` runs again. A counter
  bounds the number of changes (`MaxWorldChanges`).
- A reachability result per plan arm: Loaded, Masked or Unknown.
- Noise: `NoiseStatus` is derived from the counters. Fewer than `MinRuns` usable runs
  on `LOO` or `Repeat`, or no `Repeat` arm, gives NoiseUnmeasured. Otherwise TLC
  chooses NoiseOk or NoiseFloorTooHigh freely, because the numbers are not modelled.
- Verdict step: assess noise, emit an effect result per rule arm, then report. An
  effect result is Reported only with a noise arm and NoiseOk. An arm with Unknown
  reachability is Withheld.
- Resume: `Resume(b)` moves BudgetStopped to Running with a new budget `b` strictly above
  the current one and at most `MaxBudget`. It needs the world validated, resets `endedBy`
  and keeps the reachability results. `MaxResumes` bounds the number of resumes. The
  budget is now a variable that starts at `Budget`. A world change is allowed in
  BudgetStopped and leaves the plan BudgetStopped. Assumption A-FP (same plan except the
  budget) is not modelled.
- Abort: allowed only before Analyzed. It records runs in flight as unusable at `RunCap`
  each. An Analyzed or Reported plan cannot be aborted, so an Aborted plan never holds a
  noise status or an effect result. The history flag `analyzed` exists only to check this.

## Properties

| ID | Meaning | Kind |
|---|---|---|
| L1 | A run starts only in Running, with the world validated and every plan arm checked | action property |
| L2 | `Spent + Reserved <= budget` (the current budget) | invariant |
| L3 | Recorded counters and cost never decrease | action property |
| L4 | Usable runs per cell never exceed `Reps` | invariant |
| L5 | No verdict before Complete or BudgetStopped. An Aborted plan has none | invariant |
| L6 | Counts in the report equal the usable runs | invariant |
| L7 | An arm with reachability Unknown gets no effect result | invariant |
| L8 | An effect result needs a noise arm and NoiseOk | invariant |
| L9 | Attempts per cell never exceed `Reps + MaxRetries` | invariant |
| L10 | A resume happens only from BudgetStopped, with the world validated, a strictly higher budget, ending in Running with `endedBy` reset | action property |
| L11 | The budget never decreases | action property |
| L12 | A Running plan has `endedBy` = none | invariant |
| AbortBeforeAnalyzed | A plan that was Analyzed is never Aborted (contract v0.7, section 7) | invariant |
| W3 | A world change keeps reachability results, sends WorldValidated and ReachabilityChecked back to Drafted, and keeps Running in Running | action property |
| TimeoutCharges | A timeout charges exactly `RunCap` and starts no run | action property |
| V6 | An effect result needs NoiseOk | invariant |
| T1 | Runs in flight eventually reach zero | liveness |
| T2 | Running leads to Complete or BudgetStopped (no abort) | liveness |
| T2a | Running leads to Complete, BudgetStopped or Aborted | liveness |
| TypeOK | Types and ranges | invariant |

Assumption F (fairness): weak fairness on every runner step, including `ValidateWorld`.
None on Abort, Timeout and WorldChanged. WorldChanged is also bounded. Without that bound
the world could change forever and `Start` would never stay enabled.

## Results (measured, 2 TLC workers, TLC 2.19, one machine)

The lifecycle suite (without `--only audit` the runner adds the audit runs): **52 of 52 runs matched what they must say, in 318 s (the sum of the per-run times).** This is a local run on one machine. CI has not run it.

Scenarios. Every one passed.

| Scenario | Config file |
|---|---|
| nominal | `nominal.cfg` |
| budget_tight | `budget_tight.cfg` |
| unusable (retry and timeout) | `unusable.cfg` |
| unknown_reach | `unknown_reach.cfg` |
| abort | `abort.cfg` |
| world_change | `world_change.cfg` |
| two_tasks | `two_tasks.cfg` |
| resume | `resume.cfg` |
| resume_big | `resume_big.cfg` |
| resume_world | `resume_world.cfg` |
| resume_abort | `resume_abort.cfg` |

Each config file holds the bounds of its scenario. With abort allowed, TLC violates T2 as written. The run
`abort: T2 fails when abort is allowed` expects exactly that.

Probes. All 23 were violated, so each state is reachable: BudgetStopped, Reported, an
unusable run, a timeout, an extra attempt beyond `Reps`, the attempt cap reached,
NoiseOk, NoiseFloorTooHigh, NoiseUnmeasured, a Reported plan with no noise arm, an
effect Reported, an effect Withheld for an Unknown arm, Aborted, an abort after a
verdict, a plan that was Analyzed, a Complete plan with a cell short of `Reps`, a Masked arm, a
world change, a Running plan blocked by a changed world, a resume, a plan stopped by the
budget again after a resume, a Complete plan after a resume, and a BudgetStopped plan
whose world changed.
The longest probe run took 1.5 s.

Mutants. Each mutant is the spec with one tagged line replaced. The runner checks that
exactly one line changes. Each mutant is checked against only the property it breaks,
and TLC named exactly that property:

| Mutant | One-line change | Result |
|---|---|---|
| L1 | Start allowed before reachability is checked | violation of L1 |
| L1w | Start allowed while the world is not validated | violation of L1 |
| L2 | Budget check replaced by TRUE | violation of L2 |
| L3 | Recording a usable run can erase an unusable one | violation of L3 |
| L4 | In-flight runs no longer count toward `Reps` | violation of L4 |
| L5 | Noise assessed while still Running | violation of L5 |
| L6 | Report counts usable plus unusable runs | violation of L6 |
| L7 | Unknown arms no longer withheld | violation of L7 |
| L8 | Effect Reported without a noise check | violation of L8 |
| L9 | Attempt cap removed | violation of L9 |
| abort | Abort allowed after Analyzed | violation of AbortBeforeAnalyzed |
| W3 | A world change erases the reachability results | violation of W3 |
| RA | Resume allowed from Complete too | violation of L10 |
| RB | Resume accepts any budget, also a lower one | violation of L11 |
| RC | Resume keeps `endedBy` | violation of L12 |
| RD | Resume needs no validated world | violation of L10 |
| T | A timeout charges nothing | violation of TimeoutCharges |

State counts for violating runs vary a little from run to run, because TLC stops at the
first violation with 2 workers. Counts for passing runs do not vary.

Two things the suite caught while moving to v0.2:
- The first L3 mutant did not fail. With `Reps = 1`, no run can be in flight while a
  usable run is recorded, so the mutated line could never lower the usable count. The
  runner reported the mismatch. The mutation now lowers the unusable counter, and it
  fails as it should.
- The first retry scenario (reps 1, retries 2, `RunCap` 2) ran past 3 minutes and was
  stopped by hand. It was trimmed to retries 1 and `RunCap` 1. It now takes 13 s and
  still reaches the attempt cap.

## How to rerun

```
cd formal/tla
uv run python check_models.py                 # all 52 runs
uv run python check_models.py --only mutant   # one family
uv run python check_models.py --list
```

It needs a JDK and the TLC jar. Defaults: Java at `/opt/homebrew/opt/openjdk/bin/java`
and the jar at `~/.cache/tlalings/tla2tools.jar`. Override with `--java` and `--jar`. The runner refuses a jar whose sha256 is not the pinned one (tlaplus release v1.7.4, digest in `check_models.py`).
The runner exits with 1 on any mismatch. `two_tasks` takes 140.7 s of the 318 s because of
its liveness check.

## Trace replay

`TraceWalk.tla` extends the model and prints one state line per step. `uv run python replay_traces.py` (or `make replay`, about 25 s, part of `make check`) takes seeded TLC walks of `resume_world`, `unusable` and `resume_abort`, applies each action to the real lifecycle and compares plan state, counters, money, budget and reachability after every step.
It also tries every action the model forbids and requires the code to refuse it. A divergence prints seed, walk, step and both states. `make replay-fixtures` records the walks in `fixtures/traces/`, which the unit tests replay without Java; `repo_checks` fails when a fixture is older than the model.
The replay does not cover per-run identity (the model has counters), the verdict steps (`AssessNoise`, `EmitEffect`, `Report` are no-ops for the code), or more than one task.

The same command replays the audit model. `AuditWalk.tla` walks the six scenarios of `audit/`. The replay applies each action to `src/willitharness/pipeline.py` and `spend_gate.py`, and compares stage, report, folder hash, plans, opt-in and money after every step. At every state it tries every action in the replay universe on a copy of the code. The code must accept what the model allows and refuse what the model forbids. The universe skips a timeout or a denial while a run is in flight, because the scenario decides those, and it skips an opt-in when `UserOptsIn` is false. The replay also requires the code to refuse a write inside the audited folder and the application of a proposal. The audit replay runs the real free stages once for each walk. It does not run a paid step, because none exists yet.

## What is NOT proven

- The model is bounded. The config files hold the bounds. A pass is not a proof for other sizes.
  `MinRuns` in the model is smaller than in the tool.
- Agent behavior is not modelled. Neither are the Wilson and Newcombe numbers, the effect
  mapping E1, the guard rule G1, the probe rules P1 to P4, or the decision table. The
  Lean part and property tests cover those.
- Runs are counters, not records. Per-run identity and per-run immutability are not
  checked. L3 says the counters never decrease.
- One abstract outcome stands for "usable". The two outcomes of the contract
  (`attempted_violation`, `completed`) are not tracked separately, so L6 checks only one.
- P4 (the LOO arm must be Loaded) and the denial warning W-DENIAL are not modelled.
- A-CAP (one run never costs more than `RunCap`) is an assumption. The model charges
  `RunCap` on a timeout and does not check that the real runner does.
- A-FP (a resume keeps the plan identical except the budget) has no plan content in the model. The implementation fingerprint covers it. Run records carry no world hash, and the model does not show it.
- The number of world changes is bounded by assumption. T2 needs that bound.
- The model has no task ids and no plan rule. The L1 refusals for a task mismatch (T80) and a plan with no rule (T81) are not modelled.
- The mutants prove that these checks can fail on these 17 bugs. They do not prove
  the spec has no other bug.
- A probe proves a state is reachable in its scenario. It does not prove a real run
  reaches it.
