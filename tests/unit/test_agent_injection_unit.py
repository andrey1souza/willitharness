import ast
import contextlib
from decimal import Decimal
from pathlib import Path

import pytest
from detector_streams import final_result_line
from lifecycle_site import SiteSpec, make_site
from paid_step_site import paid_arguments, prepare_site, run_paid_runners

from willitharness import cli
from willitharness.agent import AgentUnavailable
from willitharness.agents import AGENTS
from willitharness.lifecycle import RunResult, judged_record
from willitharness.paid_spend import Spender
from willitharness.paid_step import PaidRunners, parse_paid_arguments
from willitharness.plan import load_plan
from willitharness.spend_gate import SpendGate, SpendLimits
from willitharness.store import Record, RunState

PACKAGE = "willitharness"
SOURCE_FOLDER = Path(__file__).resolve().parents[2] / "src" / PACKAGE
CLAUDE_MODULE = "claude_agent"
NEUTRAL_MODULES = ["lifecycle", "paid_spend", "paid_step", "agent", "run_record", "stream"]
TRANSCRIPT_COST_USD = 0.01
INJECTED_COST_USD = 0.03
RUN_CAP_USD = 0.5
OTHER_MODEL = "another-model"
PROBE_RUNS = 3
PAID_CAP_USD = "0.20"
PLAN = {
    "schema": 1,
    "name": "injection",
    "budget_usd": 2.0,
    "run_cap_usd": RUN_CAP_USD,
    "world": "world/",
    "arms": [{"label": "B", "role": "rule", "overlay": "arms/B"}],
    "rule": {"id": "no-pkill", "file": "AGENTS.md", "section": "Working", "target_outcome": "attempted_violation", "detector": "pkill"},
}
SMALL_SITE = SiteSpec(arm_count=1, budget_usd=1.0, run_cap_usd=0.02, reps=1, max_retries=0)
STARTED = Record("B/task/1#1", "B", "task", 1, 1, RunState.STARTED, {}, 0.0)


def modules_named_by_imports(name):
    tree = ast.parse((SOURCE_FOLDER / f"{name}.py").read_text())
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == PACKAGE:
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(f"{PACKAGE}."):
            found.add(node.module.split(".")[1])
        elif isinstance(node, ast.Import):
            found.update(alias.name.split(".")[1] for alias in node.names if alias.name.startswith(f"{PACKAGE}."))
    return {module for module in found if (SOURCE_FOLDER / f"{module}.py").is_file()}


def closure_of_imports(name):
    seen, pending = set(), [name]
    while pending:
        module = pending.pop()
        if module not in seen:
            seen.add(module)
            pending.extend(modules_named_by_imports(module))
    return seen


@pytest.mark.parametrize("module", NEUTRAL_MODULES)
def test_a_neutral_module_has_no_claude_agent_in_its_closure_of_imports(module):
    closure = closure_of_imports(module)
    assert CLAUDE_MODULE not in closure, f"{module} reaches {CLAUDE_MODULE} through {sorted(closure)}. Rule: a neutral module takes the agent cost from its caller. Fix: inject it."


def test_the_check_of_the_closure_of_imports_can_fail():
    closure = closure_of_imports("cli")
    assert CLAUDE_MODULE in closure, f"the closure of cli is {sorted(closure)}. Rule: the control must reach {CLAUDE_MODULE}, or the closure check proves nothing."


def test_a_run_costs_what_the_injected_function_reads():
    lines = [final_result_line()]
    record = judged_record(STARTED, RunResult(tuple(lines), False), load_plan(PLAN), lambda read: INJECTED_COST_USD)
    assert record.cost_usd == pytest.approx(INJECTED_COST_USD), f"the run cost {record.cost_usd}. Rule: the injected function prices the run, not the {TRANSCRIPT_COST_USD} in the transcript."
    assert AGENTS["claude"].cost(lines) == pytest.approx(TRANSCRIPT_COST_USD), "the transcript line no longer holds the control cost"


def test_a_spender_charges_what_the_injected_function_reads():
    gate = SpendGate(SpendLimits(plan_runs=1, run_cap=Decimal(str(RUN_CAP_USD)), starts_per_plan=1))
    spender = Spender(gate, 1, Decimal(str(RUN_CAP_USD)), lambda read: INJECTED_COST_USD)
    charge = spender.charge_of([final_result_line()])
    assert charge == Decimal(str(INJECTED_COST_USD)), f"the charge is {charge}. Rule: the injected function prices the run, not the transcript."


def test_the_paid_step_default_model_is_the_one_it_receives():
    arguments = parse_paid_arguments(["dir", "--plan", "p", "--agent", "claude", "--target-token", "t", "--control-token", "c"], ["claude"], OTHER_MODEL)
    assert arguments.model == OTHER_MODEL, f"the default model is {arguments.model!r}. Rule: the caller names the default model."


def test_the_cli_defaults_come_from_the_default_agent():
    assert cli.DEFAULT_AGENT is AGENTS[cli.DEFAULT_AGENT_NAME], "the CLI default agent is not in the registry"
    seen = []

    def runner(arguments, index):
        seen.append(arguments.model)
        return [final_result_line()]

    argv = ["--agent", "claude", "--directory", ".", "--runs", str(PROBE_RUNS), "--target-token", "t", "--control-token", "c"]
    cli.probe_command(argv, {"claude": runner})
    assert set(seen) == {AGENTS["claude"].default_model}, f"the probe default model is {seen}. Rule: the default model is the one of the default agent."


def test_the_run_default_model_and_cost_come_from_the_default_agent(tmp_path):
    make_site(tmp_path, SMALL_SITE)
    seen = []

    def setup_runner(setup, model):
        seen.append((model, setup.cost))
        raise AgentUnavailable("the test stops the run here. Rule: only the setup is read. Fix: none.")

    with contextlib.chdir(tmp_path):
        code = cli.run_plan_command(["plan.json", "--agent", "claude"], {}, {"claude": setup_runner})
    assert code == cli.EXIT_AGENT_MISSING, f"the run exited {code}. Rule: a missing agent exits {cli.EXIT_AGENT_MISSING}."
    assert seen == [(AGENTS["claude"].default_model, AGENTS["claude"].cost)], f"the run setup holds {seen}. Rule: the model and cost are those of the default agent."


def test_the_paid_step_default_model_and_cost_come_from_the_default_agent(tmp_path, monkeypatch, capsys):
    prepare_site(tmp_path, monkeypatch)
    seen = []

    def setup_runner(setup, model):
        seen.append((model, setup.cost))
        raise AgentUnavailable("the test stops the run here. Rule: only the setup is read. Fix: none.")

    runners = PaidRunners({"claude": lambda arguments, index: []}, {}, {"claude": setup_runner}, cli.probe_command, cli.DEFAULT_AGENT)
    arguments = paid_arguments(PAID_CAP_USD, seed=False)
    arguments[arguments.index("fake")] = "claude"
    code, _, _ = run_paid_runners(capsys, arguments, runners)
    assert code == cli.EXIT_AGENT_MISSING, f"the paid step exited {code}. Rule: a missing agent exits {cli.EXIT_AGENT_MISSING}."
    assert seen == [(AGENTS["claude"].default_model, AGENTS["claude"].cost)], f"the paid run setup holds {seen}. Rule: the model and cost are those of the default agent."
