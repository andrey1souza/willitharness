RO1 = "RO1"
RO3 = "RO3"
SC1 = "SC1"
SC2 = "SC2"
SC3 = "SC3"
SC6 = "SC6"
ORDER = "ORDER"
PLAN = "PLAN"
LIMIT = "LIMIT"
COST = "COST"

RULE_TEXT = {
    RO1: "the audit writes nothing to the audited folder",
    RO3: "the tool offers no command that applies a proposal",
    SC1: "a paid run starts only under an opt-in that holds a cap",
    SC2: "an opt-in cap is at least the worst case of its plan",
    SC3: "recorded spend plus money held for runs in flight stays within the cap",
    SC6: "an opt-in covers one plan and does not carry to the next",
    ORDER: "each stage runs once and in order, and a run ends only if one is in flight",
    PLAN: "a plan is proposed once and a run belongs to a proposed plan",
    LIMIT: "a plan starts at most its limit of runs",
    COST: "a run costs at most the run cap",
}


class PipelineRefused(Exception):
    def __init__(self, message, rule):
        assert rule in RULE_TEXT, f"{rule!r} is not a pipeline rule of {sorted(RULE_TEXT)}. Rule: a refusal names a rule of RULE_TEXT. Fix: pass one."
        assert "Rule:" in message and "Fix:" in message, f"the refusal {message!r} lacks a rule or a fix. Rule: every refusal states both. Fix: write 'detail. Rule: text. Fix: step.'"
        super().__init__(f"{rule}: {message}")
        self.rule = rule
