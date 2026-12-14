from decimal import Decimal
from pathlib import Path

import pytest
from willitharness.pipeline import Pipeline, Stage
from willitharness.pipeline_rules import COST, LIMIT, ORDER, PLAN, RO1, RO3, RULE_TEXT, SC1, SC2, SC3, SC6, PipelineRefused
from willitharness.spend_gate import SpendLimits

RUN_CAP = Decimal(1)
LIMITS = SpendLimits(plan_runs=2, run_cap=RUN_CAP, starts_per_plan=3)
WORST_CASE = Decimal(2)
ROOMY_CAP = Decimal(5)
REPORT = "# report\n"
SECTION = "## paid\n"
FIRST_PLAN = 1
SECOND_PLAN = 2


def stage_work(value):
    return lambda: value


def reported_with(tmp_path, limits):
    pipeline = Pipeline(tmp_path, limits)
    pipeline.scan(stage_work("scanned"))
    pipeline.classify(stage_work("classified"))
    pipeline.free_report(stage_work(REPORT))
    return pipeline


def reported(tmp_path):
    return reported_with(tmp_path, LIMITS)


def opted_in_with(tmp_path, cap, limits):
    pipeline = reported_with(tmp_path, limits)
    pipeline.plan(FIRST_PLAN)
    pipeline.gate.opt_in(FIRST_PLAN, cap)
    return pipeline


def opted_in(tmp_path):
    return opted_in_with(tmp_path, ROOMY_CAP, LIMITS)


def finished_run(tmp_path):
    pipeline = opted_in(tmp_path)
    pipeline.gate.start_run(FIRST_PLAN)
    pipeline.gate.end_run(RUN_CAP)
    return pipeline


def refusal_raised(call):
    with pytest.raises(PipelineRefused) as caught:
        call()
    return caught.value


def test_the_free_stages_run_in_order_and_hand_back_the_report(tmp_path):
    pipeline = Pipeline(tmp_path)
    assert pipeline.stage is Stage.START, f"a new pipeline starts at Start, got {pipeline.stage}"
    assert pipeline.scan(stage_work("scanned")) == "scanned", "scan must hand back the work result"
    assert pipeline.classify(stage_work("classified")) == "classified", "classify must hand back the work result"
    assert pipeline.free_report(stage_work(REPORT)) == REPORT, "free_report must hand back the report"
    assert (pipeline.stage, pipeline.report) == (Stage.FREE_REPORTED, REPORT), f"got {pipeline.stage} and {pipeline.report!r}"


@pytest.mark.parametrize("stage_call", ["classify", "free_report"])
def test_a_stage_run_before_its_turn_is_refused_with_rule_and_fix(tmp_path, stage_call):
    pipeline = Pipeline(tmp_path)
    calls = {"classify": pipeline.classify, "free_report": pipeline.free_report}
    refused = refusal_raised(lambda: calls[stage_call](stage_work(REPORT)))
    assert refused.rule == ORDER, f"{stage_call} at Start must give rule {ORDER}, got {refused.rule}: {refused}. Fix: refuse a stage out of order."
    assert "Rule:" in str(refused) and "Fix:" in str(refused), f"the refusal must hold a rule and a fix, got {refused}"
    assert pipeline.stage is Stage.START, f"a refused stage must not move the pipeline, got {pipeline.stage}"


def test_a_stage_run_twice_is_refused_and_keeps_the_first_report(tmp_path):
    pipeline = reported(tmp_path)
    for repeat in (pipeline.scan, pipeline.classify, pipeline.free_report):
        assert refusal_raised(lambda: repeat(stage_work("again"))).rule == ORDER, "a stage runs once"
    assert pipeline.report == REPORT, f"the report must stay the first one, got {pipeline.report!r}"


def test_a_failing_stage_leaves_the_pipeline_at_the_stage_before(tmp_path):
    pipeline = Pipeline(tmp_path)
    def broken():
        raise RuntimeError("the scan failed")
    with pytest.raises(RuntimeError):
        pipeline.scan(broken)
    assert pipeline.stage is Stage.START, f"a failed stage must not count as done, got {pipeline.stage}"


def test_a_plan_before_the_free_report_is_refused(tmp_path):
    pipeline = Pipeline(tmp_path, LIMITS)
    pipeline.scan(stage_work("scanned"))
    refused = refusal_raised(lambda: pipeline.plan(FIRST_PLAN))
    assert refused.rule == ORDER and "Fix:" in str(refused), f"expected an order refusal with a fix, got {refused}"


def test_a_pipeline_built_without_limits_has_no_path_to_spend(tmp_path):
    pipeline = reported_with(tmp_path, None)
    for call in (lambda: pipeline.plan(FIRST_PLAN), lambda: pipeline.spend(), lambda: pipeline.paid_report(SECTION)):
        assert refusal_raised(call).rule == SC1, "a free pipeline must refuse every paid action under SC1"


def test_a_plan_proposed_twice_is_refused(tmp_path):
    pipeline = reported(tmp_path)
    pipeline.plan(FIRST_PLAN)
    assert refusal_raised(lambda: pipeline.plan(FIRST_PLAN)).rule == PLAN, "a plan is proposed once"


def test_an_opt_in_below_the_worst_case_is_refused_and_names_the_worst_case(tmp_path):
    pipeline = reported(tmp_path)
    pipeline.plan(FIRST_PLAN)
    refused = refusal_raised(lambda: pipeline.gate.opt_in(FIRST_PLAN, WORST_CASE - 1))
    assert refused.rule == SC2 and str(WORST_CASE) in str(refused), f"the refusal must name SC2 and the worst case {WORST_CASE}, got {refused}"
    pipeline.gate.opt_in(FIRST_PLAN, WORST_CASE)
    assert pipeline.gate.opt_plan == FIRST_PLAN, "a cap equal to the worst case must be accepted"


def test_an_opt_in_for_a_plan_that_is_not_proposed_is_refused(tmp_path):
    pipeline = reported(tmp_path)
    assert refusal_raised(lambda: pipeline.gate.opt_in(SECOND_PLAN, ROOMY_CAP)).rule == PLAN, "an opt-in needs a proposed plan"


def test_a_run_without_an_opt_in_is_refused_and_spends_nothing(tmp_path):
    pipeline = reported(tmp_path)
    pipeline.plan(FIRST_PLAN)
    refused = refusal_raised(lambda: pipeline.gate.start_run(FIRST_PLAN))
    assert refused.rule == SC1 and "Fix:" in str(refused), f"a start with no opt-in must give {SC1} and a fix, got {refused.rule}: {refused}. Fix: refuse before any hold."
    assert (pipeline.gate.reserved, pipeline.gate.spent, pipeline.gate.in_flight) == (0, 0, 0), "a refused start must hold no money"


def test_a_run_of_a_plan_the_opt_in_does_not_cover_is_refused(tmp_path):
    pipeline = opted_in(tmp_path)
    pipeline.plan(SECOND_PLAN)
    assert refusal_raised(lambda: pipeline.gate.start_run(SECOND_PLAN)).rule == SC6, "an opt-in covers one plan"


def test_a_run_after_the_plan_closed_needs_a_new_opt_in(tmp_path):
    pipeline = finished_run(tmp_path)
    pipeline.gate.close_plan()
    assert refusal_raised(lambda: pipeline.gate.start_run(FIRST_PLAN)).rule == SC6, "an opt-in does not carry past the close"
    assert refusal_raised(lambda: pipeline.gate.opt_in(FIRST_PLAN, ROOMY_CAP)).rule == SC6, "a plan that ran gets no second opt-in"


def test_a_run_over_the_cap_is_refused_before_it_holds_money(tmp_path):
    pipeline = opted_in_with(tmp_path, WORST_CASE, LIMITS)
    pipeline.gate.start_run(FIRST_PLAN)
    pipeline.gate.start_run(FIRST_PLAN)
    refused = refusal_raised(lambda: pipeline.gate.start_run(FIRST_PLAN))
    assert refused.rule == SC3, f"a start over the cap must give {SC3}, got {refused.rule}: {refused}. Fix: check spent plus held plus the run cap."
    assert pipeline.gate.reserved == WORST_CASE, f"the refused start must not hold money, got {pipeline.gate.reserved}"


def test_a_plan_over_its_start_limit_is_refused(tmp_path):
    limits = SpendLimits(plan_runs=1, run_cap=RUN_CAP, starts_per_plan=1)
    pipeline = opted_in_with(tmp_path, ROOMY_CAP, limits)
    pipeline.gate.start_run(FIRST_PLAN)
    pipeline.gate.end_run(Decimal(0))
    assert refusal_raised(lambda: pipeline.gate.start_run(FIRST_PLAN)).rule == LIMIT, "a plan starts at most its limit"


def test_a_cost_above_the_run_cap_is_refused_and_the_run_stays_in_flight(tmp_path):
    pipeline = opted_in(tmp_path)
    pipeline.gate.start_run(FIRST_PLAN)
    assert refusal_raised(lambda: pipeline.gate.end_run(RUN_CAP + 1)).rule == COST, "a run costs at most the run cap"
    assert pipeline.gate.in_flight == 1 and pipeline.gate.spent == 0, f"a refused end must change nothing, got {pipeline.gate.in_flight} and {pipeline.gate.spent}"


@pytest.mark.parametrize("settle", ["end", "timeout", "deny", "close"])
def test_an_ending_with_no_run_in_flight_is_refused(tmp_path, settle):
    pipeline = opted_in(tmp_path)
    calls = {"end": lambda: pipeline.gate.end_run(Decimal(0)), "timeout": pipeline.gate.time_out_run, "deny": pipeline.gate.deny_run, "close": pipeline.gate.close_plan}
    assert refusal_raised(calls[settle]).rule == ORDER, f"{settle} with no run to settle must be refused"


def test_a_timeout_charges_the_run_cap_and_a_denial_charges_nothing(tmp_path):
    pipeline = opted_in(tmp_path)
    pipeline.gate.start_run(FIRST_PLAN)
    pipeline.gate.time_out_run()
    pipeline.gate.start_run(FIRST_PLAN)
    pipeline.gate.deny_run()
    gate = pipeline.gate
    assert (gate.spent, gate.timeouts, gate.denials, gate.in_flight, gate.reserved) == (RUN_CAP, 1, 1, 0, 0), f"got {vars(gate)}"
    assert pipeline.report == REPORT, "a denied or timed-out run must leave the free report"


def test_the_paid_report_adds_a_section_and_keeps_the_free_report(tmp_path):
    pipeline = finished_run(tmp_path)
    combined = pipeline.paid_report(SECTION)
    assert combined == REPORT + SECTION, f"the paid report must add the section after the free report, got {combined!r}"
    assert pipeline.report == REPORT, f"the free report must not change, got {pipeline.report!r}"
    assert refusal_raised(lambda: pipeline.paid_report(SECTION)).rule == ORDER, "the paid report is made once"


def test_a_paid_report_with_no_finished_run_is_refused(tmp_path):
    pipeline = opted_in(tmp_path)
    assert refusal_raised(lambda: pipeline.paid_report(SECTION)).rule == ORDER, "no run started, so no paid report"
    pipeline.gate.start_run(FIRST_PLAN)
    assert refusal_raised(lambda: pipeline.paid_report(SECTION)).rule == ORDER, "a run in flight blocks the paid report"


def test_a_write_inside_the_audited_folder_is_refused_and_one_outside_is_allowed(tmp_path):
    audited = tmp_path / "audited"
    audited.mkdir()
    pipeline = Pipeline(audited)
    for inside in (audited / "note.md", audited / "sub" / ".." / "note.md", audited):
        refused = refusal_raised(lambda: pipeline.guard_write(inside))
        assert refused.rule == RO1 and "Fix:" in str(refused), f"{inside} must be refused under RO1 with a fix, got {refused}"
    outside = tmp_path / "out" / "state.json"
    assert pipeline.guard_write(outside) == outside.resolve(), "a path outside the audited folder must be allowed"


def test_a_write_to_the_audited_folder_under_another_letter_case_follows_the_file_system(tmp_path):
    audited = tmp_path / "audited"
    audited.mkdir()
    pipeline = Pipeline(audited)
    variant = tmp_path / "AUDITED"
    same_folder = variant.exists()
    for path in (variant / "note.md", Path("..") / "AUDITED" / "note.md"):
        if same_folder:
            assert refusal_raised(lambda: pipeline.guard_write(path)).rule == RO1, f"{path} is the audited folder under another case and must be refused under RO1"
        else:
            assert pipeline.guard_write(path), f"{path} is another folder on a case-sensitive file system and must be allowed"


def test_a_plan_proposed_straight_on_the_gate_before_the_free_report_is_refused(tmp_path):
    pipeline = Pipeline(tmp_path, LIMITS)
    for call in (lambda: pipeline.spend().plan(FIRST_PLAN), lambda: pipeline.gate.plan(FIRST_PLAN)):
        assert refusal_raised(call).rule == ORDER, "the gate must refuse a plan before the free report"
    assert pipeline.gate.planned == set(), "a refused plan must not be kept"


@pytest.mark.parametrize("cap", [Decimal("Infinity"), Decimal("NaN")])
def test_an_opt_in_with_a_cap_that_is_not_finite_is_refused(tmp_path, cap):
    pipeline = reported(tmp_path)
    pipeline.plan(FIRST_PLAN)
    assert refusal_raised(lambda: pipeline.gate.opt_in(FIRST_PLAN, cap)).rule == SC2, f"the cap {cap} must be refused under SC2"
    assert pipeline.gate.opt_plan == 0, "a refused opt-in must not be kept"


def test_applying_a_proposal_is_always_refused(tmp_path):
    pipeline = reported(tmp_path)
    refused = refusal_raised(lambda: pipeline.apply_proposal(FIRST_PLAN))
    assert refused.rule == RO3 and "Fix:" in str(refused), f"an applied proposal must give {RO3} and a fix, got {refused.rule}: {refused}. Fix: never apply a proposal."


def test_every_rule_has_a_text_and_a_refusal_names_it():
    for rule in RULE_TEXT:
        text = str(PipelineRefused(f"a detail. Rule: {RULE_TEXT[rule]}. Fix: a fix.", rule))
        assert text.startswith(f"{rule}: ") and RULE_TEXT[rule] in text and text.endswith("Fix: a fix."), f"the refusal of {rule} is {text!r}. Fix: lead with the rule id."
    with pytest.raises(AssertionError) as unknown:
        PipelineRefused("a detail. Rule: none. Fix: a fix.", "NOT-A-RULE")
    with pytest.raises(AssertionError) as unfixed:
        PipelineRefused("a detail", ORDER)
    assert "NOT-A-RULE" in str(unknown.value) and "lacks a rule or a fix" in str(unfixed.value), f"got {unknown.value} and {unfixed.value}. Fix: name the bad input."


@pytest.mark.parametrize("message", ["detail. Rule: text.", "detail. Fix: step."])
def test_a_refusal_that_lacks_its_rule_or_its_fix_is_itself_refused(message):
    with pytest.raises(AssertionError) as raised:
        PipelineRefused(message, ORDER)
    assert "lacks a rule or a fix" in str(raised.value), f"unexpected message {str(raised.value)!r}"
