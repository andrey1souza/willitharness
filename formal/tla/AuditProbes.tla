---- MODULE AuditProbes ----
(* Each probe says that something never happens. TLC must violate it in the scenario
   named in check_models.py. The trace shows that the case is reachable, so an invariant
   of AuditPipeline cannot hold only because the state it guards is unreachable. *)
EXTENDS AuditPipeline

NeverFreeReported == freeReport = NoReport
NeverRunStarts == \A p \in Plans : started[p] = 0
NeverPaidReport == ~paidReport
NeverRunTimesOut == timeouts = 0
NeverRunDenied == denials = 0
NeverCapReachedExactly == ~(optCap > 0 /\ spent + reserved = optCap)
NeverTwoPlans == Cardinality(planned) < 2
====
