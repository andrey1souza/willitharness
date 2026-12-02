import copy
from decimal import Decimal
from functools import partial
from pathlib import Path

import audit_replay
import pytest
import trace_fixtures
import trace_replay
from files import plant
from willitharness.pipeline import Pipeline
from willitharness.spend_gate import SpendGate

REPO_ROOT = Path(__file__).resolve().parents[2]
RECORDED = {"audit_nominal": (12, 130), "audit_denied": (14, 154), "audit_timeout": (15, 174), "audit_cap_tight": (8, 98), "audit_two_plans": (20, 330), "audit_no_optin": (1, 5)}
STRAY_FILE = "stray.txt"
CFG_TEXT = "CONSTANTS\n    StartFiles = {\"h1\"}\n    MaxPlans = 2\n    PlanRuns = 1\n    MaxStarts = 2\n    RunCap = 3\n    MaxCap = 4\n    AllowDenied = TRUE\n    AllowTimeout = FALSE\n    UserOptsIn = TRUE\n"


class WriteAllowingPipeline(Pipeline):
    def guard_write(self, path):
        return path


class ApplyingPipeline(Pipeline):
    def apply_proposal(self, plan_id):
        return None


class WritingPipeline(Pipeline):
    def classify(self, work):
        plant(self.root, STRAY_FILE, "written")
        return super().classify(work)


class CapBlindGate(SpendGate):
    def opt_in(self, plan_id, cap):
        super().opt_in(plan_id, max(cap, self.limits.worst_case()))


class OpenStartGate(SpendGate):
    def start_run(self, plan_id):
        self.started[plan_id] = self.started.get(plan_id, 0) + 1
        self.in_flight += 1


def builder(pipeline_class, gate_class):
    def build(rig):
        pipeline = pipeline_class(rig.folder, audit_replay.audit_limits(rig.constants))
        pipeline.gate = gate_class(pipeline.gate.limits, report_ready=False)
        return pipeline

    return build


def replayed(walks, header, build):
    return trace_replay.replay_walks(walks, header, partial(audit_replay.audit_walk, build=build))


def recorded_walks(name):
    return trace_fixtures.load_fixture(REPO_ROOT, name)


def first_state_where(walks, predicate):
    for number, walk in enumerate(walks):
        for index, state in enumerate(walk):
            if predicate(state):
                return number, index
    raise AssertionError("no recorded state matches. Fix: record walks that reach it.")


@pytest.mark.parametrize("name", sorted(RECORDED))
def test_every_recorded_audit_walk_replays_through_the_stage_code_without_divergence(name):
    header, walks = recorded_walks(name)
    result = replayed(walks, header, audit_replay.new_pipeline)
    assert result.divergence is None, result.divergence
    assert (result.walks, result.steps) == RECORDED[name], f"{name} replayed {result.walks} walks and {result.steps} states, expected {RECORDED[name]}. Fix: run make replay-fixtures if the model changed."
    assert result.probes > result.steps, f"{name} ran {result.probes} probes for {result.steps} states. Fix: probe every action at every state."


def test_the_recorded_audit_walks_take_every_action_the_stage_code_replays():
    every_walk = [walk for name in RECORDED for walk in recorded_walks(name)[1]]
    assert audit_replay.audit_coverage_errors(every_walk) == [], "the recorded audit walks must take every replayed action. Fix: record more or deeper walks."


def test_a_walk_that_only_starts_misses_every_audit_action():
    start_only = [[recorded_walks("audit_nominal")[1][0][0]]]
    errors = audit_replay.audit_coverage_errors(start_only)
    assert len(errors) == len(audit_replay.AUDIT_CODE_ACTIONS), f"expected one error per action, got {errors}. Fix: name each untaken action."


def test_the_audit_constants_are_read_from_the_cfg_with_booleans():
    constants = audit_replay.audit_constants(CFG_TEXT)
    assert constants["MaxCap"] == 4 and constants["AllowDenied"] is True and constants["AllowTimeout"] is False, f"got {constants}. Fix: read digits as int and TRUE or FALSE as bool."
    with pytest.raises(AssertionError) as caught:
        audit_replay.audit_constants(CFG_TEXT.replace("    RunCap = 3\n", ""))
    assert "RunCap" in str(caught.value), f"the error must name the missing constant, got {caught.value}"


def test_a_wrong_model_spend_is_reported_with_the_walk_the_step_and_both_states():
    header, walks = recorded_walks("audit_nominal")
    number, index = first_state_where(walks, lambda state: state["act"][0] == "EndRun" and state["spent"] > 0)
    tampered = copy.deepcopy(walks)
    for state in tampered[number][index:]:
        state["spent"] += 1
    divergence = replayed(tampered, header, audit_replay.new_pipeline).divergence
    assert divergence is not None, "a changed model spend must diverge from the code"
    assert (divergence.walk, divergence.step, divergence.action) == (number, index, "EndRun"), f"expected walk {number} step {index} EndRun, got {divergence}. Fix: stop at the first changed step."
    assert divergence.model["spent"] == divergence.code["spent"] + 1, f"both states must show the spend, got {divergence}"


def test_an_action_the_model_allows_but_the_code_refuses_is_a_divergence():
    header, walks = recorded_walks("audit_nominal")
    number, index = first_state_where(walks, lambda state: state["act"][0] == "ProposePlan")
    tampered = copy.deepcopy(walks)
    tampered[number][index]["enabled"].append(["StartRun", 1])
    divergence = replayed(tampered, header, audit_replay.new_pipeline).divergence
    assert divergence is not None and "refuses" in divergence.reason and "StartRun" in divergence.reason, f"the code must be blamed for refusing an allowed start, got {divergence}"


def test_an_action_the_code_allows_but_the_model_forbids_is_a_divergence():
    header, walks = recorded_walks("audit_nominal")
    number, index = first_state_where(walks, lambda state: ["StartRun", 1] in state["enabled"])
    tampered = copy.deepcopy(walks)
    tampered[number][index]["enabled"].remove(["StartRun", 1])
    divergence = replayed(tampered, header, audit_replay.new_pipeline).divergence
    assert divergence is not None and "accepts" in divergence.reason and "StartRun" in divergence.reason, f"the code must be blamed for accepting an extra start, got {divergence}"


def test_a_code_without_the_cap_rule_diverges_on_an_opt_in_below_the_worst_case():
    header, walks = recorded_walks("audit_nominal")
    divergence = replayed(walks, header, builder(Pipeline, CapBlindGate)).divergence
    assert divergence is not None and "GiveOptIn" in divergence.reason, f"a missing SC2 check must show as an accepted opt-in, got {divergence}"


def test_a_code_that_starts_without_a_check_diverges():
    header, walks = recorded_walks("audit_nominal")
    divergence = replayed(walks, header, builder(Pipeline, OpenStartGate)).divergence
    assert divergence is not None and "StartRun" in divergence.reason, f"a start with no check must diverge, got {divergence}"


def test_a_code_that_applies_a_proposal_diverges_and_names_the_rule():
    header, walks = recorded_walks("audit_nominal")
    divergence = replayed(walks, header, builder(ApplyingPipeline, SpendGate)).divergence
    assert divergence is not None and "RO3" in divergence.reason, f"an applied proposal must name RO3, got {divergence}"


def test_a_code_that_writes_inside_the_audited_folder_diverges_and_names_the_rule():
    header, walks = recorded_walks("audit_nominal")
    divergence = replayed(walks, header, builder(WriteAllowingPipeline, SpendGate)).divergence
    assert divergence is not None and "RO1" in divergence.reason, f"an allowed write must name RO1, got {divergence}"


def test_a_stage_that_changes_the_audited_folder_diverges_on_the_folder_hash():
    header, walks = recorded_walks("audit_nominal")
    divergence = replayed(walks, header, builder(WritingPipeline, SpendGate)).divergence
    assert divergence is not None, "a stage that writes into the audited folder must diverge. Fix: compare the folder hash at every step."
    assert divergence.model["filesIntact"] is True and divergence.code["filesIntact"] is False, f"both states must show the folder hash, got {divergence}"


def test_a_free_stage_that_writes_to_the_audited_folder_breaks_the_rig(tmp_path):
    def writing_scan(folder, ceiling, homes):
        plant(folder, STRAY_FILE, "written")
        return audit_replay.scan_stage(folder, ceiling, homes)

    constants = recorded_walks("audit_nominal")[0]["constants"]
    with pytest.raises(AssertionError) as caught:
        audit_replay.audit_rig(tmp_path, constants, scan=writing_scan)
    assert "RO1" in str(caught.value), f"the error must name RO1, got {caught.value}. Fix: check the folder hash after the free stages."
    assert Decimal(constants["RunCap"]) > 0, f"the constants hold RunCap {constants['RunCap']}. Rule: a run has a cap."
