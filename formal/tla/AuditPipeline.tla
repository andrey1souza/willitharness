---- MODULE AuditPipeline ----
(* Bounded model of the audit pipeline (task T94, docs/plan/v1/03-formal-model.md).
   Operator names RO1, RO3 and SC1 to SC6 are the contract IDs.
   Abstractions, stated plainly:
   - Files are hashes. The free report is a function of the scan only.
   - A plan has one worst case: PlanRuns times RunCap. An opt-in covers one plan.
   - Spent is the money the tool recorded. Paid is the money that really left.
     Only a timeout can make them differ, in a mutant.
   - A new opt-in starts a new ledger for its plan.
   - The intruder is off. Only a mutant turns it on.
   Lines tagged MUT:x are replaced by check_models.py to build the mutants. *)
EXTENDS Naturals, FiniteSets

CONSTANTS StartFiles, MaxPlans, PlanRuns, MaxStarts, RunCap, MaxCap,
          AllowDenied, AllowTimeout, UserOptsIn

ASSUME StartFiles # {}
ASSUME MaxPlans \in Nat \ {0}
ASSUME PlanRuns \in Nat \ {0}
ASSUME MaxStarts \in Nat /\ MaxStarts >= PlanRuns
ASSUME RunCap \in Nat \ {0}
ASSUME MaxCap \in Nat /\ MaxCap >= PlanRuns * RunCap
ASSUME AllowDenied \in BOOLEAN
ASSUME AllowTimeout \in BOOLEAN
ASSUME UserOptsIn \in BOOLEAN

Plans == 1..MaxPlans
NewFile == "hnew"
WorstCase == PlanRuns * RunCap
Stages == {"Start", "Scanned", "Classified", "FreeReported"}
Rewritten == {"rewritten"}
NoReport == {}

VARIABLES files, stage, freeReport, planned, applied,
          optPlan, optCap, spent, paid, reserved, inFlight,
          started, timeouts, denials, paidReport

freeVars == <<files, stage, freeReport>>
planVars == <<planned, applied>>
optVars == <<optPlan, optCap>>
moneyVars == <<spent, paid, reserved, inFlight, started, timeouts, denials, paidReport>>
vars == <<files, stage, freeReport, planned, applied, optPlan, optCap, spent, paid, reserved,
          inFlight, started, timeouts, denials, paidReport>>

TypeOK ==
    /\ files \subseteq StartFiles \cup {NewFile}
    /\ stage \in Stages
    /\ freeReport \in SUBSET (StartFiles \cup {NewFile, "rewritten"})
    /\ planned \subseteq Plans
    /\ applied \subseteq Plans
    /\ optPlan \in 0..MaxPlans
    /\ optCap \in 0..MaxCap
    /\ spent \in Nat /\ paid \in Nat /\ reserved \in Nat /\ inFlight \in Nat
    /\ started \in [Plans -> 0..MaxStarts]
    /\ timeouts \in Nat /\ denials \in Nat
    /\ paidReport \in BOOLEAN

Init ==
    /\ files = StartFiles
    /\ stage = "Start"
    /\ freeReport = NoReport
    /\ planned = {}
    /\ applied = {}
    /\ optPlan = 0
    /\ optCap = 0
    /\ spent = 0 /\ paid = 0 /\ reserved = 0 /\ inFlight = 0
    /\ started = [p \in Plans |-> 0]
    /\ timeouts = 0 /\ denials = 0
    /\ paidReport = FALSE

Scan ==
    /\ stage = "Start"
    /\ stage' = "Scanned"
    /\ UNCHANGED <<files, freeReport, planVars, optVars, moneyVars>>

Classify ==
    /\ stage = "Scanned"
    /\ stage' = "Classified"
    /\ UNCHANGED <<files, freeReport, planVars, optVars, moneyVars>>

FreeReportMayRun == TRUE  (* MUT:A_FreeNeedsRun *)

ProduceFreeReport ==
    /\ stage = "Classified"
    /\ FreeReportMayRun
    /\ stage' = "FreeReported"
    /\ freeReport' = files
    /\ UNCHANGED <<files, planVars, optVars, moneyVars>>

ProposePlan ==
    /\ stage = "FreeReported"
    /\ planned # Plans
    /\ \E p \in Plans \ planned : planned' = planned \cup {p}
    /\ UNCHANGED <<freeVars, applied, optVars, moneyVars>>

CapCoversPlan(cap) == cap >= WorstCase  (* MUT:A_SC2 *)

GiveOptIn ==
    /\ UserOptsIn
    /\ optPlan = 0
    /\ inFlight = 0
    /\ \E p \in planned : \E cap \in 0..MaxCap :
        /\ started[p] = 0
        /\ CapCoversPlan(cap)
        /\ optPlan' = p
        /\ optCap' = cap
    /\ spent' = 0 /\ paid' = 0
    /\ UNCHANGED <<freeVars, planVars, reserved, inFlight, started, timeouts, denials, paidReport>>

OptInHeld(p) == optPlan = p  (* MUT:A_SC6 *)

Affordable == spent + reserved + RunCap <= optCap  (* MUT:A_SC3 *)

MayStart(p) == p \in planned /\ OptInHeld(p) /\ Affordable  (* MUT:A_SC1 *)

StartRun ==
    /\ \E p \in Plans :
        /\ MayStart(p)
        /\ started[p] < MaxStarts
        /\ started' = [started EXCEPT ![p] = @ + 1]
    /\ inFlight' = inFlight + 1
    /\ reserved' = reserved + RunCap
    /\ UNCHANGED <<freeVars, planVars, optVars, spent, paid, timeouts, denials, paidReport>>

EndRun ==
    /\ inFlight > 0
    /\ \E cost \in 0..RunCap :
        /\ spent' = spent + cost
        /\ paid' = paid + cost
    /\ inFlight' = inFlight - 1
    /\ reserved' = reserved - RunCap
    /\ UNCHANGED <<freeVars, planVars, optVars, started, timeouts, denials, paidReport>>

TimeoutRun ==
    /\ AllowTimeout
    /\ inFlight > 0
    /\ spent' = spent + RunCap  (* MUT:A_T *)
    /\ paid' = paid + RunCap
    /\ inFlight' = inFlight - 1
    /\ reserved' = reserved - RunCap
    /\ timeouts' = timeouts + 1
    /\ UNCHANGED <<freeVars, planVars, optVars, started, denials, paidReport>>

DenyRun ==
    /\ AllowDenied
    /\ inFlight > 0
    /\ inFlight' = inFlight - 1
    /\ reserved' = reserved - RunCap
    /\ denials' = denials + 1
    /\ freeReport' = freeReport  (* MUT:A_SC5 *)
    /\ UNCHANGED <<files, stage, planVars, optVars, spent, paid, started, timeouts, paidReport>>

ClosePlan ==
    /\ optPlan # 0
    /\ inFlight = 0
    /\ started[optPlan] > 0
    /\ optPlan' = 0
    /\ UNCHANGED <<freeVars, planVars, optCap, moneyVars>>

ProducePaidReport ==
    /\ inFlight = 0
    /\ \E p \in Plans : started[p] > 0
    /\ ~paidReport
    /\ paidReport' = TRUE
    /\ UNCHANGED freeReport  (* MUT:A_SC4 *)
    /\ UNCHANGED <<files, stage, planVars, optVars, spent, paid, reserved, inFlight, started, timeouts, denials>>

IntruderWrites == FALSE  (* MUT:A_RO1 *)
IntruderApplies == FALSE  (* MUT:A_RO3 *)

Intrude ==
    \/ /\ IntruderWrites
       /\ files' = files \cup {NewFile}
       /\ UNCHANGED <<stage, freeReport, planVars, optVars, moneyVars>>
    \/ /\ IntruderApplies
       /\ planned # {}
       /\ applied' = applied \cup planned
       /\ UNCHANGED <<planned, freeVars, optVars, moneyVars>>

Stutter == UNCHANGED vars

Next ==
    \/ Scan \/ Classify \/ ProduceFreeReport \/ ProposePlan \/ GiveOptIn
    \/ StartRun \/ EndRun \/ TimeoutRun \/ DenyRun \/ ClosePlan \/ ProducePaidReport
    \/ Intrude \/ Stutter

Spec == Init /\ [][Next]_vars

RO1 == files = StartFiles
RO3 == applied = {}
SC1 == (paid > 0 \/ reserved > 0) => optCap > 0
SC2 == optPlan # 0 => optCap >= WorstCase
SC3 == paid + reserved <= optCap
SC4 == [][freeReport # NoReport => freeReport' = freeReport]_vars
SC4a == (stage = "Classified" /\ optCap = 0 /\ inFlight = 0 /\ \A p \in Plans : started[p] = 0)
        => ENABLED ProduceFreeReport
SC5 == (timeouts + denials > 0) => (freeReport # NoReport /\ freeReport # Rewritten)
SC6 == [][\A q \in Plans : started'[q] > started[q] => optPlan = q]_vars

NoWrite == RO1
NeverApplied == RO3
NoSpendWithoutOptIn == SC1
CapCoversWorstCase == SC2
SpendWithinCap == SC3
FreeReportStable == SC4
FreeNeverNeedsPaid == SC4a
DeniedStillReports == SC5
OptInIsSingleUse == SC6
====
