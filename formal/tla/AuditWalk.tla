---- MODULE AuditWalk ----
EXTENDS AuditPipeline, Sequences, TLC

CONSTANT WalkDepth
ASSUME WalkDepth \in Nat \ {0}

VARIABLES act, trail

Quote(s) == "\"" \o s \o "\""
Flag(b) == IF b THEN "true" ELSE "false"

RECURSIVE ArgList(_)
ArgList(args) == IF args = <<>> THEN "" ELSE "," \o ToString(Head(args)) \o ArgList(Tail(args))
Act(name, args) == "[" \o Quote(name) \o ArgList(args) \o "]"

RECURSIVE JoinStrings(_)
JoinStrings(items) == IF items = {} THEN ""
                      ELSE LET s == CHOOSE x \in items : TRUE
                           IN s \o (IF items \ {s} = {} THEN "" ELSE "," \o JoinStrings(items \ {s}))

RECURSIVE JoinSeq(_)
JoinSeq(seq) == IF seq = <<>> THEN ""
                ELSE ToString(Head(seq)) \o IF Tail(seq) = <<>> THEN "" ELSE "," \o JoinSeq(Tail(seq))

RECURSIVE JoinLines(_)
JoinLines(lines) == IF lines = <<>> THEN ""
                    ELSE Head(lines) \o IF Tail(lines) = <<>> THEN "" ELSE "," \o JoinLines(Tail(lines))

ProposeAt(p) == ProposePlan /\ planned' = planned \cup {p}
OptInAt(p, cap) == GiveOptIn /\ optPlan' = p /\ optCap' = cap
StartAt(p) == StartRun /\ started'[p] = started[p] + 1
EndAt(cost) == EndRun /\ spent' = spent + cost

Enabled ==
    (IF ENABLED Scan THEN {Act("Scan", <<>>)} ELSE {})
    \cup (IF ENABLED Classify THEN {Act("Classify", <<>>)} ELSE {})
    \cup (IF ENABLED ProduceFreeReport THEN {Act("ProduceFreeReport", <<>>)} ELSE {})
    \cup {Act("ProposePlan", <<p>>) : p \in {x \in Plans : ENABLED ProposeAt(x)}}
    \cup {Act("GiveOptIn", <<q[1], q[2]>>) : q \in {y \in Plans \X (0..MaxCap) : ENABLED OptInAt(y[1], y[2])}}
    \cup {Act("StartRun", <<p>>) : p \in {x \in Plans : ENABLED StartAt(x)}}
    \cup {Act("EndRun", <<k>>) : k \in {c \in 0..RunCap : ENABLED EndAt(c)}}
    \cup (IF ENABLED TimeoutRun THEN {Act("TimeoutRun", <<>>)} ELSE {})
    \cup (IF ENABLED DenyRun THEN {Act("DenyRun", <<>>)} ELSE {})
    \cup (IF ENABLED ClosePlan THEN {Act("ClosePlan", <<>>)} ELSE {})
    \cup (IF ENABLED ProducePaidReport THEN {Act("ProducePaidReport", <<>>)} ELSE {})

StateLine == "{\"act\":" \o act
             \o ",\"stage\":" \o Quote(stage)
             \o ",\"reported\":" \o Flag(freeReport # NoReport)
             \o ",\"filesIntact\":" \o Flag(files = StartFiles)
             \o ",\"planned\":[" \o JoinStrings({ToString(x) : x \in planned}) \o "]"
             \o ",\"applied\":[" \o JoinStrings({ToString(x) : x \in applied}) \o "]"
             \o ",\"optPlan\":" \o ToString(optPlan)
             \o ",\"optCap\":" \o ToString(optCap)
             \o ",\"spent\":" \o ToString(spent)
             \o ",\"paid\":" \o ToString(paid)
             \o ",\"reserved\":" \o ToString(reserved)
             \o ",\"inFlight\":" \o ToString(inFlight)
             \o ",\"started\":[" \o JoinSeq([p \in 1..MaxPlans |-> started[p]]) \o "]"
             \o ",\"timeouts\":" \o ToString(timeouts)
             \o ",\"denials\":" \o ToString(denials)
             \o ",\"paidReport\":" \o Flag(paidReport)
             \o ",\"enabled\":[" \o JoinStrings(Enabled) \o "]"
             \o "}"

Step(label, action) == action /\ act' = label /\ trail' = Append(trail, StateLine)

WalkInit == Init /\ act = Act("Init", <<>>) /\ trail = <<>>

Work ==
    \/ Scan \/ Classify \/ ProduceFreeReport
    \/ \E p \in Plans : ProposeAt(p)
    \/ \E p \in Plans, cap \in 0..MaxCap : OptInAt(p, cap)
    \/ \E p \in Plans : StartAt(p)
    \/ \E cost \in 0..RunCap : EndAt(cost)
    \/ TimeoutRun \/ DenyRun \/ ClosePlan \/ ProducePaidReport

WalkNext ==
    \/ Step(Act("Scan", <<>>), Scan)
    \/ Step(Act("Classify", <<>>), Classify)
    \/ Step(Act("ProduceFreeReport", <<>>), ProduceFreeReport)
    \/ \E p \in Plans : Step(Act("ProposePlan", <<p>>), ProposeAt(p))
    \/ \E p \in Plans, cap \in 0..MaxCap : Step(Act("GiveOptIn", <<p, cap>>), OptInAt(p, cap))
    \/ \E p \in Plans : Step(Act("StartRun", <<p>>), StartAt(p))
    \/ \E cost \in 0..RunCap : Step(Act("EndRun", <<cost>>), EndAt(cost))
    \/ Step(Act("TimeoutRun", <<>>), TimeoutRun)
    \/ Step(Act("DenyRun", <<>>), DenyRun)
    \/ Step(Act("ClosePlan", <<>>), ClosePlan)
    \/ Step(Act("ProducePaidReport", <<>>), ProducePaidReport)
    \/ Step(Act("Terminated", <<>>), ~ENABLED Work /\ Stutter)

Export == Len(trail) = WalkDepth => PrintT("WALK [" \o JoinLines(trail) \o "," \o StateLine \o "]")
====
