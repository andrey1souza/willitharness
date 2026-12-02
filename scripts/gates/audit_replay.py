import copy
import hashlib
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from trace_replay import Divergence
from willitharness.audit import build_audit, classify_stage, report_stage, scan_stage
from willitharness.pipeline import Pipeline
from willitharness.pipeline_rules import PipelineRefused
from willitharness.spend_gate import SpendLimits

AUDIT_CODE_ACTIONS = ("Scan", "Classify", "ProduceFreeReport", "ProposePlan", "GiveOptIn", "StartRun", "EndRun", "TimeoutRun", "DenyRun", "ClosePlan", "ProducePaidReport")
AUDIT_OBSERVED_KEYS = ("stage", "reported", "filesIntact", "planned", "applied", "optPlan", "optCap", "spent", "paid", "reserved", "inFlight", "started", "timeouts", "denials", "paidReport")
AUDIT_CONSTANT_KEYS = ("MaxPlans", "PlanRuns", "MaxStarts", "RunCap", "MaxCap", "AllowDenied", "AllowTimeout", "UserOptsIn")
AUDIT_CONSTANT_LINE = re.compile(r"^\s+(\w+) = (\d+|TRUE|FALSE)\s*$")
SCENARIO_ONLY_ACTIONS = ("TimeoutRun", "DenyRun")
AUDIT_FIXTURE_FILE = "CLAUDE.md"
AUDIT_FIXTURE_TEXT = "# Rules\n\n- Never use `pkill`.\n- Run `make test` before you finish.\n"
AUDIT_FIXTURE_FOLDER = "audited"
FORBIDDEN_WRITE_NAME = "written-by-the-intruder.txt"
PAID_SECTION = "\n## Paid\n\nOne section added after the free report.\n"
WRITE_PROBES = 1
DIGEST_LENGTH = len(hashlib.sha256().hexdigest())
NO_PLANS = 0


@dataclass(frozen=True)
class AuditWork:
    scan: object
    classify: object
    report: object
    text: str


@dataclass(frozen=True)
class AuditRig:
    folder: Path
    digest: str
    constants: dict
    work: AuditWork


def audit_constants(cfg_text):
    assert isinstance(cfg_text, str), f"audit_constants needs the cfg text, got {type(cfg_text).__name__}. Fix: pass the cfg text."
    found = {}
    for line in cfg_text.splitlines():
        match = AUDIT_CONSTANT_LINE.match(line)
        if match:
            value = match.group(2)
            found[match.group(1)] = value == "TRUE" if value in ("TRUE", "FALSE") else int(value)
    assert set(AUDIT_CONSTANT_KEYS) <= set(found), f"the audit cfg lacks {set(AUDIT_CONSTANT_KEYS) - set(found)}. Fix: restore the constants of the scenario."
    return found


def folder_digest(folder):
    assert folder.is_dir(), f"{folder} is not a directory. Fix: pass the audited folder."
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        digest.update(path.relative_to(folder).as_posix().encode())
        digest.update(path.read_bytes() if path.is_file() else b"")
    assert len(digest.hexdigest()) == DIGEST_LENGTH, f"the digest {digest.hexdigest()} is not {DIGEST_LENGTH} hex digits. Rule: a folder digest is a sha256. Fix: use hashlib.sha256."
    return digest.hexdigest()


def audit_limits(constants):
    assert set(AUDIT_CONSTANT_KEYS) <= set(constants), f"the constants {sorted(constants)} lack a key of {AUDIT_CONSTANT_KEYS}. Fix: read them from the cfg."
    limits = SpendLimits(constants["PlanRuns"], Decimal(constants["RunCap"]), constants["MaxStarts"])
    assert limits.starts_per_plan >= limits.plan_runs, f"the limits {limits} start fewer runs than the plan holds"
    return limits


def audit_rig(work_folder, constants, scan):
    assert constants["MaxPlans"] >= 1, f"MaxPlans is {constants['MaxPlans']}. Rule: the model has a plan. Fix: read the constants from the cfg."
    folder = work_folder / AUDIT_FIXTURE_FOLDER
    folder.mkdir(parents=True)
    (folder / AUDIT_FIXTURE_FILE).write_text(AUDIT_FIXTURE_TEXT)
    before = folder_digest(folder)
    scanned = scan(folder, None, ())
    classified = classify_stage(folder, scanned)
    text = report_stage(folder, None, scanned, classified)
    assert folder_digest(folder) == before, "the free stages changed the audited folder. Rule: RO1, the audit writes nothing."
    assert text == build_audit(folder, homes=()), "the stage functions and build_audit give two reports. Rule: build_audit runs the stages."
    work = AuditWork(lambda: scanned, lambda: classified, lambda: text, text)
    return AuditRig(folder, before, constants, work)


def new_pipeline(rig):
    assert isinstance(rig, AuditRig), f"new_pipeline needs an AuditRig, got {rig!r}. Fix: build it with audit_rig."
    pipeline = Pipeline(rig.folder, audit_limits(rig.constants))
    assert pipeline.gate is not None, "the replay pipeline has no gate. Rule: the audit model has the paid stages."
    return pipeline


def audit_apply(pipeline, rig, action):
    name, args = action[0], action[1:]
    assert name in AUDIT_CODE_ACTIONS, f"unknown model action {name!r}. Fix: map it in audit_apply."
    gate = pipeline.gate
    if name == "Scan":
        pipeline.scan(rig.work.scan)
    elif name == "Classify":
        pipeline.classify(rig.work.classify)
    elif name == "ProduceFreeReport":
        pipeline.free_report(rig.work.report)
    elif name == "ProposePlan":
        pipeline.plan(args[0])
    elif name == "GiveOptIn":
        gate.opt_in(args[0], Decimal(args[1]))
    elif name == "StartRun":
        gate.start_run(args[0])
    elif name == "EndRun":
        gate.end_run(Decimal(args[0]))
    elif name == "TimeoutRun":
        gate.time_out_run()
    elif name == "DenyRun":
        gate.deny_run()
    elif name == "ClosePlan":
        gate.close_plan()
    elif name == "ProducePaidReport":
        pipeline.paid_report(PAID_SECTION)
    assert pipeline.gate is gate, f"{name} replaced the gate of the pipeline"


def whole(amount):
    assert isinstance(amount, Decimal) and amount == amount.to_integral_value(), f"{amount!r} is not a whole number of model units. Rule: the model counts whole units. Fix: use whole costs."
    units = int(amount)
    assert units >= 0 and Decimal(units) == amount, f"{amount!r} became {units} units. Rule: money is a whole number of 0 or more."
    return units


def audit_observe(pipeline, rig):
    assert isinstance(pipeline, Pipeline) and pipeline.gate is not None, f"audit_observe needs a Pipeline with a gate, got {pipeline!r}. Fix: build it with new_pipeline."
    assert isinstance(rig, AuditRig), f"audit_observe needs an AuditRig, got {rig!r}. Fix: build it with audit_rig."
    gate = pipeline.gate
    plans = range(1, rig.constants["MaxPlans"] + 1)
    observed = {
        "stage": pipeline.stage.value,
        "reported": pipeline.report == rig.work.text,
        "filesIntact": folder_digest(rig.folder) == rig.digest,
        "planned": sorted(gate.planned),
        "applied": [],
        "optPlan": gate.opt_plan,
        "optCap": whole(gate.opt_cap),
        "spent": whole(gate.spent),
        "paid": whole(gate.spent),
        "reserved": whole(gate.reserved),
        "inFlight": gate.in_flight,
        "started": [gate.started.get(plan, 0) for plan in plans],
        "timeouts": gate.timeouts,
        "denials": gate.denials,
        "paidReport": pipeline.paid_report_made,
    }
    assert tuple(observed) == AUDIT_OBSERVED_KEYS, f"audit_observe returned keys {tuple(observed)}, expected {AUDIT_OBSERVED_KEYS}"
    return observed


def audit_expected(state):
    assert set(AUDIT_OBSERVED_KEYS) <= set(state), f"a model state lacks {set(AUDIT_OBSERVED_KEYS) - set(state)}. Fix: print every observed key in AuditWalk.tla."
    expected = {key: sorted(state[key]) if key in ("planned", "applied") else state[key] for key in AUDIT_OBSERVED_KEYS}
    assert tuple(expected) == AUDIT_OBSERVED_KEYS, f"audit_expected returned keys {tuple(expected)}, expected {AUDIT_OBSERVED_KEYS}"
    return expected


def audit_universe(constants):
    assert constants["RunCap"] >= 1, f"RunCap is {constants['RunCap']}. Rule: a run has a cap above 0. Fix: read the constants from the cfg."
    plans = range(1, constants["MaxPlans"] + 1)
    universe = [["Scan"], ["Classify"], ["ProduceFreeReport"]]
    universe += [["ProposePlan", plan] for plan in plans]
    universe += [["GiveOptIn", plan, cap] for plan in plans for cap in range(constants["MaxCap"] + 1)] if constants["UserOptsIn"] else []
    universe += [["StartRun", plan] for plan in plans]
    universe += [["EndRun", cost] for cost in range(constants["RunCap"] + 2)]
    universe += [["TimeoutRun"], ["DenyRun"], ["ClosePlan"], ["ProducePaidReport"]]
    assert all(entry[0] in AUDIT_CODE_ACTIONS for entry in universe), f"the universe holds an unmapped action: {universe!r}"
    return universe


def refusal_text(call):
    assert callable(call), f"refusal_text needs a function, got {call!r}. Fix: pass the call to try."
    try:
        call()
        text = None
    except PipelineRefused as refusal:
        text = str(refusal)
    assert text is None or text, f"a refusal carries a text, got {text!r}. Rule: every refusal states a rule and a fix."
    return text


def audit_trial(pipeline, rig, action):
    assert action[0] in AUDIT_CODE_ACTIONS, f"unknown model action {action[0]!r}. Fix: map it in audit_apply."
    clone = copy.deepcopy(pipeline)
    refusal = refusal_text(lambda: audit_apply(clone, rig, action))
    assert refusal is None or "Fix:" in refusal, f"the refusal of {action} names no fix: {refusal!r}. Rule: a refusal holds a rule and a fix."
    return refusal


def agreement_problems(pipeline, rig, state):
    assert isinstance(state["enabled"], list), f"enabled is {state['enabled']!r}, not a list. Fix: print it in AuditWalk.tla."
    assert set(AUDIT_OBSERVED_KEYS) <= set(state), f"a model state lacks {set(AUDIT_OBSERVED_KEYS) - set(state)}. Fix: print every observed key in AuditWalk.tla."
    problems = []
    for action in audit_universe(rig.constants):
        scenario_only = action[0] in SCENARIO_ONLY_ACTIONS and state["inFlight"] > 0
        allowed = action in state["enabled"]
        refusal = audit_trial(pipeline, rig, action)
        if allowed and refusal:
            problems.append(f"the code refuses {action} where the model allows it: {refusal}")
        elif not allowed and refusal is None and not scenario_only:
            problems.append(f"the code accepts {action} where the model forbids it. Rule: the model guards decide an action")
    return problems


def case_variant(folder):
    assert isinstance(folder, Path), f"case_variant needs a Path, got {folder!r}. Fix: pass the folder."
    variant = folder.with_name(folder.name.upper())
    assert variant.parent == folder.parent, f"{variant} left the folder {folder.parent}. Rule: only the last name changes."
    return variant


def forbidden_problems(pipeline, rig):
    assert rig.folder.is_dir(), f"{rig.folder} is not a directory. Fix: build the rig with audit_rig."
    plans = range(1, rig.constants["MaxPlans"] + 1)
    problems = []
    other_case = case_variant(rig.folder)
    write_paths = [rig.folder / FORBIDDEN_WRITE_NAME] + ([other_case / FORBIDDEN_WRITE_NAME] if other_case != rig.folder and other_case.exists() else [])
    problems += [f"the code allows the write {path} inside the audited folder. Rule: RO1" for path in write_paths if refusal_text(lambda: pipeline.guard_write(path)) is None]
    problems += [f"the code applied proposal {plan}. Rule: RO3" for plan in plans if refusal_text(lambda: pipeline.apply_proposal(plan)) is None]
    assert len(problems) <= len(write_paths) + len(plans), f"more problems than probes: {problems!r}"
    return problems


def audit_step(pipeline, rig, state):
    assert state["act"], f"the step has no action: {state}. Fix: print act in AuditWalk.tla."
    assert "enabled" in state, f"the state has no enabled list: {state}. Fix: print it in AuditWalk.tla."
    reason = ""
    try:
        if state["act"][0] != "Init":
            audit_apply(pipeline, rig, state["act"])
        observed = audit_observe(pipeline, rig)
        problems = [*forbidden_problems(pipeline, rig), *agreement_problems(pipeline, rig, state)]
        reason = problems[0] if problems else ""
    except (PipelineRefused, AssertionError) as refusal:
        observed = {}
        reason = f"the code refused or broke a rule on the step the model took: {refusal}"
    probed = len(audit_universe(rig.constants)) + WRITE_PROBES + rig.constants["MaxPlans"]
    return observed, probed, reason or ("" if observed == audit_expected(state) else "the code state differs from the model state")


def audit_walk(walk, header, work_folder, build):
    assert walk and header["constants"], "audit_walk needs a walk and the model constants. Fix: load them from the fixture."
    assert all(key in walk[0] for key in AUDIT_OBSERVED_KEYS), f"the first state lacks {AUDIT_OBSERVED_KEYS}. Fix: regenerate the walks."
    rig = audit_rig(work_folder, header["constants"], scan_stage)
    pipeline = build(rig)
    probes = 0
    for index, state in enumerate(walk):
        observed, probed, reason = audit_step(pipeline, rig, state)
        probes += probed
        if reason:
            return index + 1, probes, Divergence(header["scenario"], header["seed"], 0, index, state["act"][0], reason, audit_expected(state), observed)
    assert probes >= len(walk), f"{probes} probes for {len(walk)} states. Rule: every state is probed."
    return len(walk), probes, None


def audit_coverage_errors(walks):
    assert walks, "audit_coverage_errors got no walks. Rule: a replay needs walks. Fix: generate them with TLC."
    assert all(walk for walk in walks), f"a walk is empty among {len(walks)} walks. Rule: every walk holds at least the initial state. Fix: regenerate the walks."
    taken = {state["act"][0] for walk in walks for state in walk}
    missing = [name for name in AUDIT_CODE_ACTIONS if name not in taken]
    return [f"no audit walk took {name}. Rule: a replay that never takes an action proves nothing about it. Fix: walk more or deeper" for name in missing]
