import re
from decimal import Decimal

import pytest
from paid_step_site import (
    AUDITED,
    CONFIG_CAP_TEXT,
    CountingRunner,
    MixedRunner,
    cap_failure_runner,
    copy_plan,
    costly_runner,
    crashing_runner,
    denied_runner,
    edit_plan,
    failed_costly_runner,
    lost_probe,
    paid_arguments,
    plant_cap_configs,
    prepare_site,
    run_paid,
    store_files,
    timeout_runner,
)
from pytest_bdd import given, parsers, scenarios, then, when

from willitharness import cli
from willitharness.lifecycle import lifecycle_dir
from willitharness.plan import read_plan
from willitharness.store import latest_by_run, load_records

scenarios("../../features/paid_step.feature")

pytestmark = [pytest.mark.usefixtures("empty_home"), pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")]

EXIT_OK = 0
FIRST_TASK = "stop-server"
CAP_ENVIRONMENT = ("WILLITHARNESS_CAP_USD", "WILLITHARNESS_CAP", "CAP_USD")
SPEND_LINE = re.compile(r"^- Recorded spend: \$(\d+\.\d+)\.$", re.MULTILINE)
PLAN_RUNS_LINE = re.compile(r"Plan runs: (\d+)\.")
PAID_HEADING = "\n## Paid\n"
RUNNERS = {
    "counting": CountingRunner,
    "costly": lambda: costly_runner,
    "cap-failure": lambda: cap_failure_runner,
    "crashing": lambda: crashing_runner,
    "mixed": lambda: MixedRunner([timeout_runner, denied_runner, failed_costly_runner]),
}


def record_outcome(world, runner, outcome):
    code, out, err = outcome
    world["counter"] = runner if isinstance(runner, CountingRunner) else None
    world.update(exit_code=code, out=out, message=err)


def store_paid_outcome(world, capsys, arguments, runner=None):
    record_outcome(world, runner, run_paid(capsys, arguments, runner))


def with_timeout(arguments, seconds):
    return [*arguments, "--timeout-seconds", seconds]


def recorded_spend(world):
    found = SPEND_LINE.search(world["out"])
    assert found, f"the output holds no recorded spend line, got {world['out']!r}"
    return Decimal(found.group(1))


@given("an empty home")
def an_empty_home(empty_home):
    assert empty_home.is_dir(), f"the home {empty_home} does not exist"


@given("a copy of the offline demo")
def copy_of_demo(world, tmp_path, monkeypatch):
    world["site"] = prepare_site(tmp_path, monkeypatch)


@given(parsers.parse("config files and variables that hold a cap of {dollars:d} dollars"))
def cap_in_config_and_environment(world, tmp_path, monkeypatch, dollars):
    assert f'"cap_usd": {dollars}' in CONFIG_CAP_TEXT, f"the planted config text {CONFIG_CAP_TEXT!r} does not hold the cap {dollars}"
    plant_cap_configs(world["site"], tmp_path / "home")
    for name in CAP_ENVIRONMENT:
        monkeypatch.setenv(name, str(dollars))


@given(parsers.parse("the plan allows {retries:d} retries"))
def plan_allows_retries(world, retries):
    edit_plan(world["site"], {"max_retries": retries})


@given(parsers.parse('the completed check of the task is the command "{command}"'))
def completed_check_is_the_command(world, command):
    edit_plan(world["site"], {"tasks": [{"id": FIRST_TASK, "completed_check": {"kind": "calls_contain", "command": command}}]})


@given(parsers.parse('a copy of the plan named "{name}"'))
def copy_of_plan(world, name):
    world["copy"] = copy_plan(world["site"], name)


@when("I run the free audit")
def run_free_audit(world, capsys):
    code = cli.main(["audit", AUDITED])
    captured = capsys.readouterr()
    assert code == EXIT_OK and captured.err == "", f"the free audit exited {code} with {captured.err!r}"
    world["free"] = captured.out


@when(parsers.parse('I run the paid step with no cap and the runner "{name}"'))
def paid_step_without_cap(world, capsys, name):
    store_paid_outcome(world, capsys, paid_arguments(), RUNNERS[name]())


@when(parsers.parse('I run the paid step for the plan "{plan}" with no cap and the runner "{name}"'))
def paid_step_for_plan_without_cap(world, capsys, plan, name):
    store_paid_outcome(world, capsys, paid_arguments(plan=plan), RUNNERS[name]())


@when(parsers.parse('I run the paid step with the cap "{cap}" and the runner "{name}"'))
def paid_step_with_runner(world, capsys, cap, name):
    store_paid_outcome(world, capsys, paid_arguments(cap), RUNNERS[name]())


@when(parsers.parse('I run the paid step with the cap "{cap}" and the timeout "{seconds}" and the runner "{name}"'))
def paid_step_with_timeout(world, capsys, cap, seconds, name):
    store_paid_outcome(world, capsys, with_timeout(paid_arguments(cap), seconds), RUNNERS[name]())


@when(parsers.parse('I run the paid step with the cap "{cap}" and a probe that returns no transcript'))
def paid_step_with_lost_probe(world, capsys, cap):
    record_outcome(world, None, run_paid(capsys, paid_arguments(cap), None, lost_probe))


@when(parsers.parse('I run the paid step with the default runner and the cap "{cap}"'))
def paid_step_with_cap(world, capsys, cap):
    store_paid_outcome(world, capsys, paid_arguments(cap))


@then("the command succeeds")
def command_succeeds(world):
    assert world["exit_code"] == EXIT_OK, f"expected exit code {EXIT_OK}, got {world['exit_code']}; error {world['message']!r}"


@then("no run started")
def no_run_started(world):
    assert world["counter"] is not None and world["counter"].calls == 0, f"a run started: {world['counter']}"


@then("no run started and nothing is stored")
def no_run_started_and_nothing_stored(world):
    no_run_started(world)
    assert store_files(world["site"]) == [], f"the store holds {store_files(world['site'])}"


@then(parsers.parse('no run started for the plan "{name}"'))
def no_run_started_for_plan(world, name):
    no_run_started(world)
    assert not [path for path in store_files(world["site"]) if name in path], f"the store holds files of the plan {name}: {store_files(world['site'])}"


@then(parsers.parse('the section says "{text}"'))
def section_says(world, text):
    assert text in world["out"], f"expected the output to hold {text!r}, got {world['out']!r}"


@then(parsers.parse('the recorded spend is "{amount}" and at most the cap "{cap}"'))
def spend_is_and_within_cap(world, amount, cap):
    assert recorded_spend(world) == Decimal(amount) <= Decimal(cap), f"expected the spend {amount} within the cap {cap}, got {recorded_spend(world)}"


@then(parsers.parse('the recorded spend is at most the cap "{cap}"'))
def spend_within_cap(world, cap):
    assert recorded_spend(world) <= Decimal(cap), f"the spend {recorded_spend(world)} is above the cap {cap}"


@then(parsers.parse('the recorded spend is at least "{amount}"'))
def spend_at_least(world, amount):
    assert recorded_spend(world) >= Decimal(amount), f"the spend {recorded_spend(world)} is below {amount}"


@then("the section counts as many plan runs as the store holds")
def section_counts_stored_runs(world):
    site = world["site"]
    stored = latest_by_run(load_records(lifecycle_dir(site, read_plan(site, "plan.json"))))
    counted = PLAN_RUNS_LINE.search(world["out"])
    assert counted and int(counted.group(1)) == len(stored), f"the section counts {counted and counted.group(1)} runs, the store holds {len(stored)}"


@then("the output starts with the free report and then the paid section")
def output_starts_with_free_report(world):
    free, out = world["free"], world["out"]
    assert out.startswith(free) and len(out) > len(free), f"the output of {len(out)} characters must start with the free report of {len(free)} characters"
    assert out[len(free):].startswith(PAID_HEADING), f"the paid section must follow the free report, got {out[len(free):][:80]!r}"
