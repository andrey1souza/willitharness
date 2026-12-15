import argparse
import contextlib
import io
import math
import sys
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from pathlib import Path

from willitharness.audit import run_free_stages
from willitharness.agent import Agent, AgentUnavailable
from willitharness.completed_probe import check_completed_checks
from willitharness.exit_codes import EXIT_AGENT_MISSING, EXIT_BUDGET_STOPPED, EXIT_CODES, EXIT_DOMAIN_FAILURE, EXIT_OK, EXIT_USAGE
from willitharness.lifecycle import PRE_RUN_ORDER, LifecycleRefused, PlanState, RunSetup, execute_plan, lifecycle_dir, read_reach, read_state
from willitharness.load_report import LoadRefused, project_folder
from willitharness.paid_spend import GatedProbe, GatedRun, Spender
from willitharness.paths import PathOutsideRoot
from willitharness.pipeline import Pipeline
from willitharness.pipeline_rules import RULE_TEXT, SC1, PipelineRefused
from willitharness.plan import MIN_PROBE_RUNS, PlanError
from willitharness.plan_site import plan_site_from, site_tasks
from willitharness.resume import read_resume, write_resume
from willitharness.rule_required import missing_rule
from willitharness.spend_gate import NO_PLAN, SpendGate, SpendLimits
from willitharness.store import RunState, latest_by_run, load_records
from willitharness.task_match import task_mismatch
from willitharness.world import WorldError, store_validation, validate_world

PAID_COMMAND = "paid-step"
PAID_SUMMARY_SENTENCE = "Runs one plan of arms on the agent you choose, after the free report."
CAP_SENTENCE = "It starts only when the same command holds `--cap-usd N`. There is no default cap, and a config file sets none."
WORST_CASE_SENTENCE = "It refuses before any run when N is below the worst case: arms x reps x tasks x run cap, plus probe runs."
REPORT_SENTENCE = "It prints the free report unchanged, then adds a Paid section."
STATE_SENTENCE = "It writes run state to the folder where you run it, and refuses a folder inside DIR."
DOC_SENTENCES = (PAID_SUMMARY_SENTENCE, CAP_SENTENCE, WORST_CASE_SENTENCE, REPORT_SENTENCE, STATE_SENTENCE)
PLAN_ID = 1
CENT = Decimal("0.01")
CENT_EXPONENT = CENT.as_tuple().exponent
PROBE_RUNS = MIN_PROBE_RUNS
PAID_HEADING = "\n## Paid\n"
OPT_IN_CLOSED = "closed. It does not carry to another step."
OPT_IN_OPEN = "still open. Rule: SC6, an opt-in covers one step. Fix: report this as a defect."
DEFAULT_RUN_TIMEOUT_SECONDS = 600.0
SEED_OPTION = "--seed"
NO_CAP = f"no --cap-usd in the command. Rule: {RULE_TEXT[SC1]}; there is no default cap and a config file sets none. Fix: add --cap-usd N, the most you accept to spend, to the command."
BAD_CAP = "the cap {cap!r} is not a number. Rule: " + RULE_TEXT[SC1] + ". Fix: give --cap-usd a number such as 1.50."
BAD_TIMEOUT = "the timeout {seconds!r} is not a finite number of seconds above 0. Rule: every run has a wall-clock limit above 0 and below infinity. Fix: give --timeout-seconds a number such as 600."
RUNNER_CRASHED = "{count} runs ended because the runner raised an error, first: {first}. Rule: a run that crashes is unusable and costs its run cap. Fix: read the error, then run the paid step again with a new plan."
FAKE_NEEDS_SEED = f"the fake agent needs {SEED_OPTION}. Rule: a fake run is reproducible from its seed. Fix: add {SEED_OPTION} N to the command."
PLAN_STARTED = "plan {name} is {state}. Rule: a paid step runs a plan that has not run yet. Fix: build a new plan, or read the records of this one."
PROBE_FAILED = "the probe of arm {arm} ended with exit {code}. Rule: every arm needs a reachability result before its runs. Fix: read the probe message above, then run the paid step again."
SPEND_ERRORS = (LoadRefused, PipelineRefused, PlanError, WorldError, PathOutsideRoot, LifecycleRefused)
END_CODES = {PlanState.COMPLETE: EXIT_OK, PlanState.BUDGET_STOPPED: EXIT_BUDGET_STOPPED}


@dataclass(frozen=True)
class PaidRunners:
    probe: dict
    run: dict
    setup: dict
    probe_command: object
    agent: Agent


@dataclass(frozen=True)
class PaidRequest:
    directory: str
    plan: str
    cap: Decimal
    agent: str
    seed: int | None
    target_token: str
    control_token: str
    timeout_seconds: float
    model: str


@dataclass(frozen=True)
class Shape:
    arms: int
    reps: int
    tasks: int
    retries: int

    def plan_runs(self):
        assert min(self.arms, self.reps, self.tasks) >= 1, f"the shape {self!r} holds no run. Rule: a plan has an arm, a rep and a task. Fix: correct the plan."
        runs = self.arms * self.reps * self.tasks
        assert runs >= self.arms, f"{runs} plan runs are fewer than {self.arms} arms. Rule: every arm runs at least once."
        return runs

    def probe_runs(self):
        assert self.arms >= 1, f"the shape {self!r} holds no arm. Rule: a plan has an arm. Fix: correct the plan."
        runs = self.arms * PROBE_RUNS
        assert runs >= PROBE_RUNS, f"{runs} probe runs are fewer than {PROBE_RUNS}. Rule: every arm is probed {PROBE_RUNS} times."
        return runs


@dataclass(frozen=True)
class Session:
    request: PaidRequest
    runners: PaidRunners
    folder: Path
    site: object
    plan: object
    tasks: tuple
    pipeline: Pipeline
    spender: Spender
    gate: SpendGate
    shape: Shape


def parse_paid_arguments(argv, choices, default_model):
    assert isinstance(argv, list) and all(isinstance(item, str) for item in argv), f"parse_paid_arguments needs a list of text, got {argv!r}. Fix: pass the arguments after {PAID_COMMAND}."
    assert choices, "parse_paid_arguments needs the agent names. Fix: pass the names the runners serve."
    assert default_model, "parse_paid_arguments needs a default model. Fix: pass the default model of the agent."
    parser = argparse.ArgumentParser(prog=f"willitharness {PAID_COMMAND}", description=" ".join(DOC_SENTENCES))
    parser.add_argument("directory")
    parser.add_argument("--plan", required=True)
    parser.add_argument("--cap-usd")
    parser.add_argument("--agent", choices=choices, required=True)
    parser.add_argument(SEED_OPTION, type=int)
    parser.add_argument("--target-token", required=True)
    parser.add_argument("--control-token", required=True)
    parser.add_argument("--timeout-seconds", type=float, default=DEFAULT_RUN_TIMEOUT_SECONDS)
    parser.add_argument("--model", default=default_model)
    arguments = parser.parse_args(argv)
    assert arguments.directory and arguments.plan, f"parse_paid_arguments got no folder or plan from {argv!r}. Fix: name both."
    return arguments


def is_number(text):
    assert isinstance(text, str), f"is_number needs text, got {text!r}. Fix: pass the text of the option."
    try:
        parsed = Decimal(text)
    except InvalidOperation:
        return False
    assert isinstance(parsed, Decimal), f"Decimal({text!r}) gave {parsed!r}. Rule: a number parses to a Decimal."
    return True


def usage_problem(arguments):
    assert hasattr(arguments, "cap_usd") and hasattr(arguments, "agent") and hasattr(arguments, "timeout_seconds"), f"usage_problem needs parsed arguments, got {arguments!r}. Fix: parse them with parse_paid_arguments."
    problem = None
    if arguments.cap_usd is None:
        problem = NO_CAP
    elif not is_number(arguments.cap_usd):
        problem = BAD_CAP.format(cap=arguments.cap_usd)
    elif not (math.isfinite(arguments.timeout_seconds) and arguments.timeout_seconds > 0):
        problem = BAD_TIMEOUT.format(seconds=arguments.timeout_seconds)
    elif arguments.agent == "fake" and arguments.seed is None:
        problem = FAKE_NEEDS_SEED
    assert problem is None or "Rule:" in problem and "Fix:" in problem, f"the usage problem {problem!r} lacks a rule or a fix. Rule: every refusal states both."
    return problem


def request_of(arguments):
    assert arguments.cap_usd is not None, f"request_of needs a cap, got {arguments!r}. Rule: {RULE_TEXT[SC1]}. Fix: check usage_problem first."
    request = PaidRequest(arguments.directory, arguments.plan, Decimal(arguments.cap_usd), arguments.agent, arguments.seed, arguments.target_token, arguments.control_token, arguments.timeout_seconds, arguments.model)
    assert request.cap == Decimal(arguments.cap_usd), f"the request holds cap {request.cap}, not {arguments.cap_usd}. Rule: the cap is the one the user gave."
    return request


def shape_of(plan, tasks):
    assert tasks, "shape_of needs the tasks of the world. Fix: pass site_tasks output."
    shape = Shape(len(plan.arms), plan.reps, len(tasks), plan.max_retries)
    assert shape.plan_runs() >= 1, f"the shape {shape!r} holds no run. Rule: a plan has an arm, a rep and a task."
    return shape


def limits_of(shape, run_cap):
    assert isinstance(shape, Shape) and run_cap > 0, f"limits_of needs a Shape and a run cap above 0, got {shape!r} and {run_cap!r}. Fix: pass both."
    runs = shape.plan_runs() + shape.probe_runs()
    limits = SpendLimits(runs, run_cap, runs + shape.arms * shape.tasks * shape.retries)
    assert limits.worst_case() == run_cap * runs, f"the worst case {limits.worst_case()} is not {runs} runs of {run_cap}. Rule: SC2."
    return limits


def worst_line(shape, run_cap):
    assert isinstance(shape, Shape) and run_cap > 0, f"worst_line needs a Shape and a run cap above 0, got {shape!r} and {run_cap!r}. Fix: pass both."
    worst = limits_of(shape, run_cap).worst_case()
    line = f"Worst case {money(worst)} = {shape.arms} arms x {shape.reps} reps x {shape.tasks} tasks x {money(run_cap)} run cap + {shape.probe_runs()} probe runs x {money(run_cap)} run cap."
    assert money(worst) in line, f"the worst case line {line!r} lacks {worst}"
    return line


def check_ready(site):
    assert hasattr(site, "plan") and hasattr(site, "world_dir"), f"check_ready needs a PlanSite, got {site!r}. Fix: build one with plan_site_from."
    state = read_state(lifecycle_dir(site.root, site.plan))
    if state not in PRE_RUN_ORDER:
        raise LifecycleRefused(PLAN_STARTED.format(name=site.plan.name, state=state))
    for problem in (task_mismatch(site.world_dir, site.plan), missing_rule(site.plan)):
        if problem:
            raise LifecycleRefused(problem)
    assert state in PRE_RUN_ORDER, f"check_ready let state {state} pass. Rule: a paid step runs a plan before its first run."


def give_opt_in(pipeline, request, shape, run_cap):
    assert isinstance(pipeline, Pipeline) and isinstance(shape, Shape), f"give_opt_in needs a Pipeline and a Shape, got {pipeline!r} and {shape!r}. Fix: pass both."
    pipeline.plan(PLAN_ID)
    try:
        pipeline.spend().opt_in(PLAN_ID, request.cap)
    except PipelineRefused:
        print(worst_line(shape, run_cap), file=sys.stderr)
        raise
    assert pipeline.spend().opt_cap == request.cap, f"the opt-in holds cap {pipeline.spend().opt_cap}, not {request.cap}. Rule: SC1, the cap is the one the user gave."


def run_runner(request, runners, setup):
    assert request.agent in runners.run or request.agent in runners.setup, f"no runner serves agent {request.agent!r}. Fix: use one of {sorted([*runners.run, *runners.setup])}."
    runner = runners.run[request.agent] if request.agent in runners.run else runners.setup[request.agent](setup, request.model)
    assert callable(runner), f"the runner of agent {request.agent!r} is {runner!r}. Rule: a runner is runner(cell, rep, attempt). Fix: register a function."
    return runner


def probe_options_for(session, label):
    request, run_cap = session.request, session.spender.run_cap
    assert label in [arm.label for arm in session.plan.arms], f"{label} is not an arm of plan {session.plan.name}. Fix: pass an arm label."
    seed = [] if request.seed is None else [SEED_OPTION, str(request.seed)]
    arguments = [
        "--agent", request.agent, "--directory", str(session.folder), "--boundary", str(session.folder), "--runs", str(PROBE_RUNS),
        "--target-token", request.target_token, "--control-token", request.control_token, "--plan", request.plan, "--arm", label,
        "--run-budget-usd", str(run_cap), "--model", request.model, *seed,
    ]
    assert str(run_cap) in arguments, f"the probe arguments {arguments} lack the run cap {run_cap}. Rule: SC2, a probe run costs at most the run cap."
    return arguments


def probe_one_arm(session, label):
    runners = session.runners
    assert runners.probe, "the paid step has no probe runner. Fix: pass the probe runners."
    gated = {name: GatedProbe(session.spender, inner) for name, inner in runners.probe.items()}
    with contextlib.redirect_stdout(io.StringIO()):
        code = runners.probe_command(probe_options_for(session, label), gated)
    assert code in (EXIT_OK, EXIT_USAGE, EXIT_DOMAIN_FAILURE), f"the probe returned {code!r}, not an exit code. Fix: probe_command returns an exit code."
    return code


def capped_setup(session, setup):
    gate, plan = session.gate, session.plan
    assert gate.in_flight == 0, f"{gate.in_flight} probe runs are in flight. Rule: the plan budget is set after the probes end."
    left = gate.opt_cap - gate.spent
    budget = min(Decimal(str(plan.budget_usd)), left)
    assert budget >= session.spender.run_cap, f"the budget {budget} is below one run cap {session.spender.run_cap}. Rule: SC2, the cap holds the worst case."
    capped_plan = replace(plan, budget_usd=float(budget))
    capped = replace(setup, site=replace(setup.site, plan=capped_plan))
    assert capped_plan.budget_usd <= float(left), f"the plan budget {capped_plan.budget_usd} is above the cap left {left}. Rule: SC3."
    return capped


def restore_budget(session):
    assert isinstance(session, Session), f"restore_budget needs a Session, got {session!r}. Fix: build one in paid_step."
    folder = lifecycle_dir(session.site.root, session.plan)
    stored = read_resume(folder)
    if stored is not None:
        write_resume(folder, replace(stored, budget_usd=session.plan.budget_usd))
    kept = read_resume(folder)
    assert kept is None or kept.budget_usd == session.plan.budget_usd, f"the stored budget is not the plan budget {session.plan.budget_usd}. Rule: SC1, the cap is stored nowhere. Fix: restore the budget of the plan file."


def spend_runs(session):
    assert session.gate.opt_plan == PLAN_ID, f"no opt-in is held for plan {PLAN_ID}. Rule: SC1, a run starts only under an opt-in. Fix: give the opt-in first."
    request, site, runners = session.request, session.site, session.runners
    model = request.model if request.agent in runners.setup else request.agent
    setup = RunSetup(site, session.tasks, request.timeout_seconds, model, cost=runners.agent.cost)
    inner = run_runner(request, runners, setup)
    for arm in session.plan.arms:
        code = probe_one_arm(session, arm.label)
        if code != EXIT_OK:
            print(PROBE_FAILED.format(arm=arm.label, code=code), file=sys.stderr)
            return code
    try:
        state = execute_plan(capped_setup(session, setup), GatedRun(session.spender, inner))
    finally:
        restore_budget(session)
    assert state in PlanState, f"execute_plan ended in {state!r}, not a plan state. Rule: a plan always ends in a state."
    crashes = session.spender.crashes
    if crashes:
        print(RUNNER_CRASHED.format(count=len(crashes), first=crashes[0]), file=sys.stderr)
        return EXIT_DOMAIN_FAILURE
    return END_CODES.get(state, EXIT_DOMAIN_FAILURE)


def guarded_spend(session):
    assert isinstance(session, Session), f"guarded_spend needs a Session, got {session!r}. Fix: build one in paid_step."
    try:
        code = spend_runs(session)
    except AgentUnavailable as error:
        print(error, file=sys.stderr)
        return EXIT_AGENT_MISSING
    except SPEND_ERRORS as error:
        print(error, file=sys.stderr)
        return EXIT_DOMAIN_FAILURE
    assert code in (EXIT_OK, EXIT_DOMAIN_FAILURE, EXIT_USAGE, EXIT_BUDGET_STOPPED), f"the spend phase returned {code!r}, not an exit code"
    return code


def money(amount):
    assert isinstance(amount, Decimal) and amount.is_finite(), f"money needs a finite Decimal, got {amount!r}. Fix: pass the amount as a Decimal."
    shown = amount.quantize(CENT) if amount.as_tuple().exponent > CENT_EXPONENT else amount
    text = f"${format(shown, 'f')}"
    assert text.startswith("$") and "." in text, f"money built {text!r}. Rule: an amount shows as dollars with cents."
    return text


def paid_section(session):
    assert isinstance(session, Session), f"paid_section needs a Session, got {session!r}. Fix: build one in paid_step."
    gate, plan = session.gate, session.plan
    folder = lifecycle_dir(session.site.root, plan)
    states = [record.state for record in latest_by_run(load_records(folder)).values()]
    reach = ", ".join(f"{arm} {value}" for arm, value in read_reach(folder).items())
    lines = [
        PAID_HEADING,
        f"- Plan: {plan.name}. Plan state: {read_state(folder)}.",
        f"- Cap: {money(gate.opt_cap)}.",
        f"- {worst_line(session.shape, session.spender.run_cap)}",
        f"- Recorded spend: {money(gate.spent)}.",
        f"- Probe runs: {session.spender.probe_runs}. Plan runs: {len(states)}.",
        f"- Unusable runs: {states.count(RunState.RECORDED_UNUSABLE)}. Timed out: {gate.timeouts}. Denied: {gate.denials}.",
        f"- Crashed runs: {len(session.spender.crashes)}.",
        f"- Reach: {reach}.",
        f"- Opt-in: {OPT_IN_CLOSED if gate.opt_plan == NO_PLAN else OPT_IN_OPEN}",
        f"- Run records: {folder}.",
    ]
    section = "\n".join(lines) + "\n"
    assert section.startswith(PAID_HEADING) and money(gate.spent) in section, f"the paid section {section!r} lacks its heading or the spend"
    return section


def close_and_report(session):
    assert isinstance(session, Session), f"close_and_report needs a Session, got {session!r}. Fix: build one in paid_step."
    gate = session.gate
    session.spender.sweep()
    if not any(gate.started.values()):
        return
    gate.close_plan()
    pipeline = session.pipeline
    section = pipeline.paid_report(paid_section(session))
    sys.stdout.write(section[len(pipeline.report):])
    assert gate.spent <= gate.opt_cap, f"the recorded spend {gate.spent} is above the cap {gate.opt_cap}. Rule: SC3, the recorded spend is at most the cap. Fix: read the gate records."


def validate_site_world(site):
    assert hasattr(site, "world_dir"), f"validate_site_world needs a PlanSite, got {site!r}. Fix: build one with plan_site_from."
    validated = validate_world(site.world_dir)
    check_completed_checks(site.plan)
    store_validation(site.root, site.world_dir, validated)
    assert validated, "a valid world has a hash"


def open_session(request, runners):
    assert isinstance(request, PaidRequest), f"open_session needs a PaidRequest, got {request!r}. Fix: build one with request_of."
    root = Path.cwd()
    folder = project_folder(root, request.directory)
    Pipeline(folder).guard_output(root)
    site = plan_site_from(root, request.plan)
    tasks = site_tasks(site)
    shape, run_cap = shape_of(site.plan, tasks), Decimal(str(site.plan.run_cap_usd))
    pipeline = Pipeline(folder, limits_of(shape, run_cap))
    run_free_stages(pipeline, folder, None, None)
    give_opt_in(pipeline, request, shape, run_cap)
    gate = pipeline.spend()
    session = Session(request, runners, folder, site, site.plan, tasks, pipeline, Spender(gate, PLAN_ID, run_cap, runners.agent.cost), gate, shape)
    assert session.gate.opt_cap == request.cap, f"the session holds cap {session.gate.opt_cap}, not {request.cap}. Rule: SC1, the cap is the one the user gave. Fix: give the opt-in before the session."
    return session


def paid_step(request, runners):
    assert isinstance(request, PaidRequest) and isinstance(runners, PaidRunners), f"paid_step needs a PaidRequest and PaidRunners, got {request!r} and {runners!r}. Fix: build them in paid_step_command."
    session = open_session(request, runners)
    check_ready(session.site)
    validate_site_world(session.site)
    report = session.pipeline.report
    sys.stdout.write(report)
    code = guarded_spend(session)
    close_and_report(session)
    assert code in EXIT_CODES, f"the paid step returned {code!r}, not an exit code of {EXIT_CODES}. Fix: return one of them."
    return code


def paid_step_command(argv, runners):
    assert isinstance(argv, list) and isinstance(runners, PaidRunners), f"paid_step_command needs a list and PaidRunners, got {argv!r} and {runners!r}. Fix: pass the arguments after {PAID_COMMAND} and the runners of the CLI."
    arguments = parse_paid_arguments(argv, sorted([*runners.run, *runners.setup]), runners.agent.default_model)
    problem = usage_problem(arguments)
    if problem:
        print(problem, file=sys.stderr)
        return EXIT_USAGE
    try:
        code = paid_step(request_of(arguments), runners)
    except SPEND_ERRORS as error:
        print(error, file=sys.stderr)
        code = EXIT_DOMAIN_FAILURE
    assert code in EXIT_CODES, f"the paid step returned {code!r}, not an exit code of {EXIT_CODES}. Fix: return one of them."
    return code
