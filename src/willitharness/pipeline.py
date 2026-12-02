import os
from enum import Enum
from pathlib import Path

from willitharness.pipeline_rules import ORDER, RO1, RO3, RO4, RULE_TEXT, SC1, PipelineRefused
from willitharness.spend_gate import SpendGate

def is_same_folder(candidate, root):
    assert isinstance(candidate, Path) and isinstance(root, Path), f"is_same_folder needs two Paths, got {candidate!r} and {root!r}. Fix: pass Paths."
    try:
        same = candidate.exists() and os.path.samefile(candidate, root)
    except OSError:
        same = False
    assert same in (True, False), f"is_same_folder returned {same!r}. Rule: the answer is a boolean."
    return same


class Stage(Enum):
    START = "Start"
    SCANNED = "Scanned"
    CLASSIFIED = "Classified"
    FREE_REPORTED = "FreeReported"


class Pipeline:
    def __init__(self, root, limits=None):
        assert isinstance(root, Path) and root.is_dir(), f"a Pipeline needs the audited folder as a Path, got {root!r}. Fix: pass the folder."
        assert limits is None or limits.plan_runs >= 1, f"limits {limits!r} hold no run. Fix: pass SpendLimits or none."
        self.root = root.resolve()
        self.stage = Stage.START
        self.report = None
        self.paid_report_made = False
        self.gate = None if limits is None else SpendGate(limits, report_ready=False)

    def advance(self, source, target, work):
        assert isinstance(source, Stage) and isinstance(target, Stage), f"advance needs two stages, got {source!r} and {target!r}. Fix: pass Stage values."
        if self.stage is not source:
            raise PipelineRefused(f"stage {target.value} needs stage {source.value}, and the pipeline is at {self.stage.value}. Rule: {RULE_TEXT[ORDER]}. Fix: run Scan, Classify and FreeReport once each, in that order.", ORDER)
        result = work()
        self.stage = target
        assert self.stage is target, f"the pipeline is at {self.stage.value}, not {target.value}, after the stage ran"
        return result

    def scan(self, work):
        assert callable(work), f"scan needs the scan work as a function, got {work!r}. Fix: pass the function."
        result = self.advance(Stage.START, Stage.SCANNED, work)
        assert self.stage is Stage.SCANNED, f"the pipeline is at {self.stage.value} after Scan. Rule: Scan leads to Scanned."
        return result

    def classify(self, work):
        assert callable(work), f"classify needs the classify work as a function, got {work!r}. Fix: pass the function."
        result = self.advance(Stage.SCANNED, Stage.CLASSIFIED, work)
        assert self.stage is Stage.CLASSIFIED, f"the pipeline is at {self.stage.value} after Classify. Rule: Classify leads to Classified."
        return result

    def free_report(self, work):
        assert callable(work), f"free_report needs the report work as a function, got {work!r}. Fix: pass the function."
        text = self.advance(Stage.CLASSIFIED, Stage.FREE_REPORTED, work)
        assert isinstance(text, str) and text, f"the free report is text, got {text!r}. Rule: a free report has content. Fix: return the report text."
        self.report = text
        if self.gate is not None:
            self.gate.report_ready = True
        return text

    def spend(self):
        assert isinstance(self.stage, Stage), f"the pipeline stage is {self.stage!r}, not a Stage. Rule: the stage is always a Stage value."
        if self.gate is None:
            raise PipelineRefused(f"this pipeline has no paid step. Rule: {RULE_TEXT[SC1]}. Fix: build the pipeline for the paid step with limits and an opt-in.", SC1)
        assert isinstance(self.gate, SpendGate), f"the gate is {self.gate!r}, not a SpendGate. Fix: build the pipeline with SpendLimits."
        return self.gate

    def plan(self, plan_id):
        assert isinstance(plan_id, int), f"a plan id is a whole number, got {plan_id!r}. Fix: pass the id."
        gate = self.spend()
        gate.plan(plan_id)
        assert plan_id in gate.planned, f"plan {plan_id} is missing from the gate after it was proposed"

    def paid_report(self, section):
        gate = self.spend()
        assert isinstance(section, str) and section, f"a paid section is text, got {section!r}. Fix: pass the section text."
        if gate.in_flight or not any(gate.started.values()) or self.paid_report_made:
            raise PipelineRefused(f"no finished paid run is waiting for a report. Rule: {RULE_TEXT[ORDER]}. Fix: make the paid report once, after the runs end.", ORDER)
        combined = self.report + section
        assert combined.startswith(self.report), f"the paid report {combined!r} does not start with the free report {self.report!r}. Rule: SC4, a paid result only adds a section."
        self.paid_report_made = True
        return combined

    def refuse_inside(self, path, rule):
        assert isinstance(path, Path), f"refuse_inside needs a Path, got {path!r}. Fix: pass a Path."
        assert rule in RULE_TEXT, f"{rule!r} is not a rule of {sorted(RULE_TEXT)}. Fix: pass one."
        resolved = (self.root / path).resolve()
        if any(is_same_folder(ancestor, self.root) for ancestor in (resolved, *resolved.parents)):
            raise PipelineRefused(f"{path} is inside the audited folder {self.root}. Rule: {RULE_TEXT[rule]}. Fix: write to an output folder outside the audited folder.", rule)
        assert not resolved.is_relative_to(self.root), f"{resolved} is inside {self.root} after the guard"
        return resolved

    def guard_write(self, path):
        assert isinstance(path, Path), f"guard_write needs a Path, got {path!r}. Fix: pass a Path."
        resolved = self.refuse_inside(path, RO1)
        assert not resolved.is_relative_to(self.root), f"guard_write returned {resolved}, inside {self.root}"
        return resolved

    def guard_output(self, path):
        assert isinstance(path, Path), f"guard_output needs a Path, got {path!r}. Fix: pass a Path."
        resolved = self.refuse_inside(path, RO4)
        assert not resolved.is_relative_to(self.root), f"guard_output returned {resolved}, inside {self.root}"
        return resolved

    def apply_proposal(self, plan_id):
        assert isinstance(plan_id, int), f"a plan id is a whole number, got {plan_id!r}. Fix: pass the id."
        assert isinstance(self.stage, Stage), f"the pipeline stage is {self.stage!r}, not a Stage. Rule: the stage is always a Stage value."
        raise PipelineRefused(f"proposal {plan_id} cannot be applied. Rule: {RULE_TEXT[RO3]}. Fix: apply a proposal by hand from the report.", RO3)
