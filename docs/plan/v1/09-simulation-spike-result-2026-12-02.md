# 09. Simulation spike result, 2026-12-02

Task T97 ran the spike of `04-simulation-spike.md`. The result is no-go. The simulator code is deleted.
This note is a record of one dated run. It is not a living claim about the code. Numbers are written in words for that reason.

## Decision
No-go. The gates caught four of the five planted defects. The simulator caught all five. It caught one that the gates missed.
The no-go criteria of `04-simulation-spike.md` that hold:
- The simulator finds fewer than three defects that the gates miss. It found one.
- The existing gates find three or more of the five defects. They found four.

The row of the decision table that applies: the gates miss one defect. Add one failing-first test for the missed class, and delete the simulator. Both are done.

## What ran
- The simulator was one script of four hundred thirty-four lines, over the limit of four hundred.
- It drove the real stage code, the `Pipeline` and the `SpendGate`. Each seed planted a world in a temporary folder, ran the free audit, then ran a paid phase of ten to thirty seeded moves.
- A paid phase mixes legal moves with a share of illegal probes. The runner outcomes are draws: end, timeout, denied, cost over the run cap.
- Seven faults were drawn: a symlink out of the folder, a non-JSON transcript line, an unreadable transcript file, a missing transcript folder, a timeout, a denied run and a cost over the run cap.
- Oracles: RO1, RO2, SC1 to SC6 and the order rules of the model. The cap oracle uses the money the fake runner really spent, not the gate ledger.
- No port was added to the pipeline code. The file system was a real temporary folder. The audit code reads no clock. The paid runner of T99 does not exist, so the script played the runner.

## Baseline
| Item | Result |
|---|---|
| Unplanted code, one thousand seeds | Zero failing seeds |
| Determinism, same seed twice, one hundred seeds | The trace hash was equal in all one hundred |
| One thousand seeds | Between about seven and twenty-four seconds over several runs on a machine under load |
| Full pytest run | About four hundred seventy-two seconds, one run |
| TLC replay | About fifty seconds |
| Trace gate and repo checks | Under two seconds each |

## The five planted defects
Each defect was applied to the working tree in place and removed after. The gates ran on each: pytest, the trace gate, the repo checks and the TLC replay.
The pytest run stopped at its first failure. The mutation module run was not done. Inferred: its baseline is the pytest run of the module test lists, which the full pytest run covers.

| Defect | Caught by the gates | Simulator, one thousand seeds | Fewest fault events in a failing seed |
|---|---|---|---|
| P1. A timeout is charged zero | Yes. The TLC replay diverged in the audit_timeout walk. The repo mutant table check and a mutation gate test also failed | Seven failing seeds, first seed zero. Rule SC3 | One timeout. Other runs in flight make the cap break |
| P2. A denied run raises | Yes. The TLC replay crashed in the audit_denied walk. A message check also failed | Three hundred fourteen failing seeds, first seed three. Rules SC5, SC3, SC6 and ORDER | One denial |
| P3. The free report reads a cached paid result | Yes. The TLC replay failed an assert in its rig. The pytest run stopped at a mutation gate test, cause not examined | Eight hundred thirty failing seeds, first seed four. Rule SC4 | Zero faults. The defect needs two audits in one process |
| P4. A missing transcript folder is created inside the audited folder | No. The full pytest run passed, and so did the replay, the trace gate and the repo checks | Two hundred forty-nine failing seeds, first seed zero. Rule RO1 | One missing folder |
| P5. A symlink is followed and its text enters the report | Yes. One audit test failed: the hook script outside the repo is never read. The replay, the trace gate and the repo checks passed | One hundred sixty-seven failing seeds, first seed one. Rule RO2 | One symlink |

The fewest-fault column comes from runs where only the one fault kind was enabled. P3 ran with no fault enabled.

## Go criteria
| Criterion | Result |
|---|---|
| Planted defects that the gates all miss and that need two or more faults | None. The defect the gates missed needs one fault |
| Determinism | Met |
| One thousand seeds in the time limit | Met |
| Script length | Not met. Four hundred thirty-four lines |
| Four ports, none added | Met |

## What the spike found
The gates have a hole that the simulator found. `file_hashes_of` in `tests/support/audit_fixtures.py` listed files only. An empty folder made by the audit was not seen.
The helper now lists each folder as well. With P4 applied, two audit tests fail. Without P4, they pass.
A one-fault test found this. The simulator was not needed for the fix.

## Limits
- I wrote the five defects. They may fit the simulator. Five is a small sample.
- The pytest run stopped at the first failure for P1 to P3 and P5. The count of tests that catch each defect is not known.
- Faults not simulated: a malformed transcript from the runner, a very large transcript file, a write from another process, a hooks file in another layout. The code or the port for them does not exist.
- The result may change when the paid runner of T99 exists. The spike did not test a real runner loop.
- The `claude` CLI was not run. No paid run was made.
