# 02. Contract: IDs that wait for their code

This file holds the IDs that are not in the contract yet. The contract is at v0.8 (`../../contract.md`).
The IDs of the free audit are in the contract. The IDs of the paid step stay here until task T99 builds the paid command.

## The choice: keep a proposal here until its code exists
Option A is a section marked "Proposed" in `../../contract.md`. Option B keeps the proposal in this folder.
Each implementing task then adds its IDs to the contract. This plan chooses option B.

Verified reasons, from `scripts/gates/trace_check.py` and `scripts/gates/docs_freshness.py`:
1. `trace_check.py` reads only the traceability table of the contract. An ID outside the table has no gate. It is an unchecked claim.
2. An ID inside the table needs a BDD tag, a test, and a Lean or TLA+ item. Missing items fail the gate.
3. The file `scripts/gates/trace_pending.json` can waive a missing item. A waiver for every new ID is a standing exception. It weakens the gate.
4. Option B keeps every gate green: this folder holds no table row that the trace gate reads.

The cost of option B: a definition sits here until its task lands. The plan gate (`scripts/gates/plan_checks.py`) fails when an ID is in both places with different text.
The implementing task moves its IDs from this file to the contract and deletes them here.

## Terms
| Term | Meaning |
|---|---|
| Paid step | A run of the real agent that the user opts in to, with a cap |

## Proposed IDs
| ID | Statement |
|---|---|
| SC1 | A paid step starts only with a cap that the user gave in the same command. There is no default cap and no cap in a config file |
| SC2 | The cap must be at least the worst case: arms x reps x tasks x run cap, plus probes. Otherwise the step refuses before any spend |
| SC3 | The recorded spend of all paid steps of one audit is at most the cap |
| SC4 | The free report is the same with or without a paid step. A paid result adds a section and changes no earlier line |
| SC5 | A run that is denied or times out is recorded as unusable. The audit still prints its report |
| SC6 | An opt-in covers one paid step. It does not carry to the next step or the next session |

Verified: the code of the paid command does not exist. `src/willitharness/cli.py` has no paid command. The spend gate (`src/willitharness/spend_gate.py`) and the TLA+ model hold the rules as a library only.

## Where each ID must appear when it enters the contract
| ID group | Where it must appear |
|---|---|
| SC1 to SC6 | BDD features, tests, TLA+ invariants |

## Open assumptions
- MIN_USAGE_SESSIONS has no value. Experiment EX2 in `05-experiments.md` sets it from data. Until then US2 prints "unobserved" only.
- The size threshold for a Shrink of a used component has no value. Experiment EX3 sets it. Until then size ranks the report and does not enter the table.
- The cap rule SC2 uses the same formula as `scripts/gates/three_arm_live.sh`. Verified: that script prints "arms x reps x tasks x cap" and refuses a cap below the total.
