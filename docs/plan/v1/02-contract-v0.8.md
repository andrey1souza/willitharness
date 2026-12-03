# 02. Contract: how IDs wait for their code

This file holds the rule for an ID that has no code yet. The contract is at v0.8 (`../../contract.md`).
It holds the IDs of the free audit and of the paid step. No ID waits here now.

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

## Open assumptions
- MIN_USAGE_SESSIONS has no value. Experiment EX2 in `05-experiments.md` sets it from data. Until then US2 prints "unobserved" only.
- The size threshold for a Shrink of a used component has no value. Experiment EX3 sets it. Until then size ranks the report and does not enter the table.
- The cap rule SC2 uses the same formula as `scripts/gates/three_arm_live.sh`. Verified: that script prints "arms x reps x tasks x cap" and refuses a cap below the total.
