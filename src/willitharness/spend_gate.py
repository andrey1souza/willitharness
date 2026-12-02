from dataclasses import dataclass
from decimal import Decimal

from willitharness.pipeline_rules import COST, LIMIT, ORDER, PLAN, RULE_TEXT, SC1, SC2, SC3, SC6, PipelineRefused

NO_PLAN = 0
ZERO = Decimal(0)


@dataclass(frozen=True)
class SpendLimits:
    plan_runs: int
    run_cap: Decimal
    starts_per_plan: int

    def worst_case(self):
        assert self.plan_runs >= 1 and self.run_cap > ZERO, f"limits {self!r} hold no run. Rule: a plan has a run and a run cap above 0. Fix: pass both."
        worst = self.plan_runs * self.run_cap
        assert worst >= self.run_cap, f"the worst case {worst} is below one run cap {self.run_cap}. Rule: a plan runs at least once."
        return worst


class SpendGate:
    def __init__(self, limits, report_ready=True):
        assert isinstance(limits, SpendLimits), f"SpendGate needs SpendLimits, got {limits!r}. Fix: pass the limits of the plan."
        assert report_ready in (True, False), f"report_ready is {report_ready!r}, not a boolean. Fix: pass True or False."
        assert limits.starts_per_plan >= limits.plan_runs, f"starts per plan {limits.starts_per_plan} is below plan runs {limits.plan_runs}. Rule: a plan can start all its runs. Fix: raise the start limit."
        self.limits = limits
        self.report_ready = report_ready
        self.planned = set()
        self.opt_plan = NO_PLAN
        self.opt_cap = ZERO
        self.spent = ZERO
        self.reserved = ZERO
        self.in_flight = 0
        self.started = {}
        self.timeouts = 0
        self.denials = 0

    def plan(self, plan_id):
        assert isinstance(plan_id, int) and plan_id > NO_PLAN, f"a plan id is a whole number above {NO_PLAN}, got {plan_id!r}. Fix: pass the id."
        if not self.report_ready:
            raise PipelineRefused(f"plan {plan_id} is proposed before the free report. Rule: {RULE_TEXT[ORDER]}. Fix: propose a plan after the free report.", ORDER)
        if plan_id in self.planned:
            raise PipelineRefused(f"plan {plan_id} is already proposed. Rule: {RULE_TEXT[PLAN]}. Fix: propose each plan once.", PLAN)
        self.planned.add(plan_id)
        assert plan_id in self.planned, f"plan {plan_id} is not in {self.planned!r} after it was added"

    def opt_in(self, plan_id, cap):
        assert isinstance(cap, Decimal), f"a cap is a Decimal, got {cap!r}. Fix: pass the user's cap as a Decimal."
        if plan_id not in self.planned:
            raise PipelineRefused(f"plan {plan_id} is not proposed. Rule: {RULE_TEXT[PLAN]}. Fix: propose the plan before the opt-in.", PLAN)
        if not cap.is_finite():
            raise PipelineRefused(f"the cap {cap} is not a finite amount. Rule: {RULE_TEXT[SC2]}. Fix: give a finite cap of the worst case or more.", SC2)
        if self.opt_plan != NO_PLAN or self.in_flight or self.started.get(plan_id, 0):
            raise PipelineRefused(f"an opt-in for plan {self.opt_plan} is held or plan {plan_id} already ran. Rule: {RULE_TEXT[SC6]}. Fix: close the plan, then give a new opt-in for a plan that did not run.", SC6)
        worst = self.limits.worst_case()
        if cap < worst:
            raise PipelineRefused(f"the cap {cap} is below the worst case {worst}. Rule: {RULE_TEXT[SC2]}. Fix: give a cap of {worst} or more.", SC2)
        self.opt_plan, self.opt_cap = plan_id, cap
        self.spent = ZERO
        assert self.opt_cap >= worst and self.opt_plan == plan_id, f"the opt-in holds plan {self.opt_plan} and cap {self.opt_cap}, not plan {plan_id} and worst case {worst}"

    def start_run(self, plan_id):
        assert isinstance(plan_id, int), f"a plan id is a whole number, got {plan_id!r}. Fix: pass the id."
        if plan_id not in self.planned:
            raise PipelineRefused(f"plan {plan_id} is not proposed. Rule: {RULE_TEXT[PLAN]}. Fix: propose the plan before a run.", PLAN)
        if self.opt_plan == NO_PLAN:
            rule = SC6 if self.started.get(plan_id, 0) else SC1
            raise PipelineRefused(f"no opt-in is held for plan {plan_id}. Rule: {RULE_TEXT[rule]}. Fix: give an opt-in with a cap before a run.", rule)
        if self.opt_plan != plan_id:
            raise PipelineRefused(f"the opt-in covers plan {self.opt_plan}, not plan {plan_id}. Rule: {RULE_TEXT[SC6]}. Fix: give a new opt-in for plan {plan_id}.", SC6)
        if self.started.get(plan_id, 0) >= self.limits.starts_per_plan:
            raise PipelineRefused(f"plan {plan_id} started {self.limits.starts_per_plan} runs. Rule: {RULE_TEXT[LIMIT]}. Fix: stop starting runs for this plan.", LIMIT)
        if self.spent + self.reserved + self.limits.run_cap > self.opt_cap:
            raise PipelineRefused(f"spent {self.spent} plus held {self.reserved} plus a run cap {self.limits.run_cap} is over the cap {self.opt_cap}. Rule: {RULE_TEXT[SC3]}. Fix: end the runs in flight or stop.", SC3)
        self.started[plan_id] = self.started.get(plan_id, 0) + 1
        self.in_flight += 1
        self.reserved += self.limits.run_cap
        assert self.spent + self.reserved <= self.opt_cap, f"spent {self.spent} and held {self.reserved} exceed the cap {self.opt_cap}"

    def settle(self, charge, outcome):
        assert charge >= ZERO, f"a charge is 0 or more, got {charge}. Rule: money only goes out. Fix: pass 0 or more."
        if self.in_flight == 0:
            raise PipelineRefused(f"{outcome} has no run in flight. Rule: {RULE_TEXT[ORDER]}. Fix: start a run before it ends.", ORDER)
        self.in_flight -= 1
        self.reserved -= self.limits.run_cap
        self.spent += charge
        assert self.in_flight >= 0 and self.reserved >= ZERO, f"runs in flight {self.in_flight} and held money {self.reserved} must stay 0 or more"

    def end_run(self, cost):
        assert isinstance(cost, Decimal), f"a cost is a Decimal, got {cost!r}. Fix: pass the run cost as a Decimal."
        if cost < ZERO or cost > self.limits.run_cap:
            raise PipelineRefused(f"the cost {cost} is outside 0 to {self.limits.run_cap}. Rule: {RULE_TEXT[COST]}. Fix: record a cost within the run cap.", COST)
        self.settle(cost, "an end")
        assert self.spent >= cost, f"spent {self.spent} is below the cost {cost} just recorded. Rule: money only goes out."

    def time_out_run(self):
        assert self.timeouts >= 0, f"timeouts is {self.timeouts}. Rule: a count is 0 or more."
        self.settle(self.limits.run_cap, "a timeout")
        self.timeouts += 1
        assert self.timeouts >= 1, f"timeouts is {self.timeouts} after a timeout"

    def deny_run(self):
        assert self.denials >= 0, f"denials is {self.denials}. Rule: a count is 0 or more."
        self.settle(ZERO, "a denial")
        self.denials += 1
        assert self.denials >= 1, f"denials is {self.denials} after a denial"

    def close_plan(self):
        assert self.in_flight >= 0, f"runs in flight is {self.in_flight}. Rule: a count is 0 or more."
        if self.opt_plan == NO_PLAN or self.in_flight or not self.started.get(self.opt_plan, 0):
            raise PipelineRefused(f"no plan with an opt-in and a finished run is open. Rule: {RULE_TEXT[ORDER]}. Fix: close a plan only after its runs end.", ORDER)
        self.opt_plan = NO_PLAN
        assert self.opt_plan == NO_PLAN, f"the opt-in {self.opt_plan} is still held after the close"
