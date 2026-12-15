import ast
import re
from decimal import Decimal
from pathlib import Path

import pytest
from paid_step_site import (
    AUDITED,
    PLAN_FILE,
    REPOSITORY,
    CAP_FAILURE_USD,
    CRASH_TEXT,
    LOST_PROBE_USD,
    BlockedRunner,
    CountingRunner,
    MixedRunner,
    RecordingProbe,
    audited_snapshot,
    cap_failure_runner,
    copy_plan,
    costly_runner,
    crashing_runner,
    denied_runner,
    drain_threads,
    edit_plan,
    failed_costly_runner,
    files_holding,
    lost_probe,
    paid_arguments,
    plant_cap_configs,
    prepare_site,
    priced_probe,
    remove_plan_field,
    run_paid,
    run_paid_runners,
    store_files,
    timeout_runner,
    widen_plan,
)

from willitharness import cli
from willitharness.claude_agent import AgentUnavailable
from willitharness.lifecycle import lifecycle_dir
from willitharness.paid_step import PAID_COMMAND, PaidRunners
from willitharness.pipeline_rules import RO4, RULE_TEXT, SC1, SC2
from willitharness.plan import read_plan
from willitharness.store import RunState, latest_by_run, load_records

pytestmark = [pytest.mark.usefixtures("empty_home"), pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")]

SOURCE = REPOSITORY / "src" / "willitharness"
PAID_MODULES = {"willitharness.paid_step", "willitharness.paid_spend"}
PAID_NAMES = {"PAID_COMMAND", "PaidRunners", "paid_step_command"}
DYNAMIC_IMPORTS = {"import_module", "__import__"}
PAID_SECTION_START = "\n## Paid\n"
EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_USAGE = 2
EXIT_AGENT_MISSING = 3
EXIT_BUDGET_STOPPED = 4
SHORT_TIMEOUT = "0.05"
SMALL_BUDGET = 0.03
UNREADABLE_CAP = "five"
DEMO_ARMS = 2
RETRIES = 2
PROBES_PER_ARM = 3
DEMO_PROBE_RUNS = DEMO_ARMS * PROBES_PER_ARM
CAP_STOP_RETRIES = 5
BAD_TIMEOUTS = ("0", "-1", "nan", "inf")
DEMO_WORST = "0.20"
DEMO_FAKE_SPEND = "0.04"
DEMO_RUN_CAP = Decimal("0.02")
DEMO_PLAN_RUNS = 4
CENT = Decimal("0.01")
SPEND_LINE = re.compile(r"^- Recorded spend: \$(\d+\.\d+)\.$", re.MULTILINE)
CAP_LINE = re.compile(r"^- Cap: \$(\d+\.\d+)\.$", re.MULTILINE)
REFUSED_WORST = re.compile(r"below the worst case (\d+(?:\.\d+)?)\.")
CRASH_LINE = re.compile(r"^- Crashed runs: (\d+)\.$", re.MULTILINE)
COUNT_LINE = re.compile(r"^- Unusable runs: (\d+)\. Timed out: (\d+)\. Denied: (\d+)\.$", re.MULTILINE)
CAP_ENVIRONMENT = ("WILLITHARNESS_CAP_USD", "WILLITHARNESS_CAP", "CAP_USD")
SECOND_PLAN = "second"
UNIQUE_CAP = "0.37"
WORST_CASES = ((2, 2, 1, "0.02"), (3, 2, 2, "0.05"), (5, 1, 2, "0.10"))


def worst_case_of(arms, reps, tasks, run_cap):
    assert min(arms, reps, tasks) >= 1, f"a plan has at least one arm, rep and task, got {arms}, {reps}, {tasks}. Fix: pass 1 or more."
    return Decimal(run_cap) * (arms * reps * tasks + arms * PROBES_PER_ARM)


def literal_holders(literal):
    assert literal, "literal_holders needs a text to look for. Fix: pass one."
    texts = {path.name: path.read_text() for path in sorted(SOURCE.glob("*.py"))}
    holders = {name: text.count(literal) for name, text in texts.items() if literal in text}
    assert texts, f"{SOURCE} holds no module. Fix: check the source folder."
    return holders


def refused_worst_of(err):
    found = REFUSED_WORST.search(err)
    assert found, f"the refusal states no worst case, got {err!r}. Rule: SC2, a refusal prints the worst case."
    return Decimal(found.group(1))


def spend_of(out):
    found = SPEND_LINE.search(out)
    assert found, f"the output holds no recorded spend line, got {out!r}. Rule: the paid section states the recorded spend."
    return Decimal(found.group(1))


def run_records(site):
    plan = read_plan(site, PLAN_FILE)
    return list(latest_by_run(load_records(lifecycle_dir(site, plan))).values())


def free_report_of(capsys):
    code = cli.main(["audit", AUDITED])
    captured = capsys.readouterr()
    assert code == EXIT_OK and captured.err == "", f"the free audit exited {code} with {captured.err!r}. Fix: the free audit must work on the demo."
    return captured.out


def module_imports(path):
    tree = ast.parse(path.read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return {name for name in names if name.split(".")[0] == "willitharness"}


def module_path(name):
    assert name.startswith("willitharness."), f"{name} is not a module of willitharness. Fix: pass a dotted module name."
    return SOURCE / f"{name.removeprefix('willitharness.')}.py"


def dynamic_import_calls(path):
    calls = [node for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.Call)]
    names = {call.func.id for call in calls if isinstance(call.func, ast.Name)} | {call.func.attr for call in calls if isinstance(call.func, ast.Attribute)}
    return names & DYNAMIC_IMPORTS


def names_in_function(path, function):
    found = [node for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.FunctionDef) and node.name == function]
    assert len(found) == 1, f"{path} holds {len(found)} functions named {function}, not 1. Fix: name an existing function."
    return {node.id for node in ast.walk(found[0]) if isinstance(node, ast.Name)}


def import_closure(first):
    seen, pending = set(), [first]
    while pending:
        name = pending.pop()
        path = module_path(name)
        if name in seen or not path.is_file():
            continue
        seen.add(name)
        pending.extend(module_imports(path))
    return seen


def test_SC1_the_paid_step_is_its_own_command_and_the_free_audit_has_no_cap_option(tmp_path, monkeypatch, capsys):
    prepare_site(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as refused:
        cli.main(["audit", AUDITED, "--cap-usd", "1"])
    assert refused.value.code == EXIT_USAGE, f"the free audit must refuse --cap-usd with exit {EXIT_USAGE}, got {refused.value.code}"
    assert capsys.readouterr().out == "", "the refused free audit printed a report"
    code, _, err = run_paid(capsys, paid_arguments())
    assert code == EXIT_USAGE and "--cap-usd" in err, f"{PAID_COMMAND} without a cap must exit {EXIT_USAGE} and name --cap-usd, got {code} {err!r}"
    assert PAID_COMMAND != "audit", f"the paid step is named {PAID_COMMAND}. Rule: SC1, it is its own command."


def test_SC1_the_command_name_lives_in_one_named_constant():
    literal = f'"{PAID_COMMAND}"'
    holders = literal_holders(literal)
    assert holders == {"paid_step.py": 1}, f"the name {literal} must appear once in src, in paid_step.py, got {holders}. Rule: a rename is one line. Fix: use PAID_COMMAND."


def test_SC1_the_free_audit_has_no_path_to_the_paid_module():
    reachable = import_closure("willitharness.audit")
    assert "willitharness.audit" in reachable and not reachable & PAID_MODULES, f"the import closure of the free audit holds the paid module: {sorted(reachable)}. Rule: SC1. Fix: remove the import."
    dynamic = [name for name in sorted(reachable) if dynamic_import_calls(module_path(name))]
    assert dynamic == [], f"modules of the free audit import by name at run time: {dynamic}. Rule: SC1, the closure check cannot see such an import. Fix: use a plain import."
    used = names_in_function(SOURCE / "cli.py", "audit_command")
    assert "audit_and_save" in used and not used & PAID_NAMES, f"audit_command uses the paid names {sorted(used & PAID_NAMES)} or lost audit_and_save, got {sorted(used)}. Rule: SC1."


def test_SC1_no_cap_usd_exits_2_before_any_run(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    runner = CountingRunner()
    code, out, err = run_paid(capsys, paid_arguments(), runner)
    assert code == EXIT_USAGE and out == "", f"a paid step with no cap must exit {EXIT_USAGE} and print no report, got {code} {out!r}"
    assert "--cap-usd" in err and RULE_TEXT[SC1] in err and "Rule:" in err and "Fix:" in err, f"the refusal must name --cap-usd, the rule and a fix, got {err!r}"
    assert runner.calls == 0 and store_files(site) == [], f"a run or a store file exists after the refusal: {runner.calls} runs, {store_files(site)}"


def test_SC1_a_config_file_cap_is_ignored_and_there_is_no_default_cap(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    plant_cap_configs(site, tmp_path / "home")
    for name in CAP_ENVIRONMENT:
        monkeypatch.setenv(name, "5")
    runner = CountingRunner()
    code, out, err = run_paid(capsys, paid_arguments(), runner)
    assert code == EXIT_USAGE and out == "" and "--cap-usd" in err, f"a cap in a config file or the environment must not count, got {code} {out!r} {err!r}"
    assert runner.calls == 0 and store_files(site) == [], f"a run started on a config file cap: {runner.calls} runs, {store_files(site)}"


def test_SC2_a_cap_below_the_worst_case_refuses_and_prints_the_worst_case(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    runner = CountingRunner()
    code, out, err = run_paid(capsys, paid_arguments(Decimal(DEMO_WORST) - CENT), runner)
    assert code == EXIT_REFUSED and out == "", f"a cap below the worst case must refuse with exit {EXIT_REFUSED} and no report, got {code} {out!r}"
    assert f"{SC2}: " in err and refused_worst_of(err) == Decimal(DEMO_WORST) and "Fix:" in err, f"the refusal must name {SC2} and the worst case {DEMO_WORST}, got {err!r}"
    assert runner.calls == 0 and store_files(site) == [], f"a run or a store file exists after the refusal: {runner.calls} runs, {store_files(site)}"


@pytest.mark.parametrize(("arms", "reps", "tasks", "run_cap"), WORST_CASES)
def test_SC2_the_worst_case_is_arms_times_reps_times_tasks_times_run_cap_plus_probes(tmp_path, monkeypatch, capsys, arms, reps, tasks, run_cap):
    site = prepare_site(tmp_path, monkeypatch)
    widen_plan(site, arms, tasks)
    edit_plan(site, {"reps": reps, "run_cap_usd": float(run_cap), "budget_usd": 100.0})
    worst = worst_case_of(arms, reps, tasks, run_cap)
    code, out, err = run_paid(capsys, paid_arguments(worst - CENT))
    assert code == EXIT_REFUSED and refused_worst_of(err) == worst and out == "", f"a cap of {worst - CENT} must refuse and print worst case {worst}, got {code} {err!r}"
    formula = f"Worst case ${worst} = {arms} arms x {reps} reps x {tasks} tasks x ${run_cap} run cap + {arms * PROBES_PER_ARM} probe runs x ${run_cap} run cap."
    assert formula in err, f"the refusal must print the formula {formula!r}, got {err!r}"
    code, out, err = run_paid(capsys, paid_arguments(worst))
    assert code == EXIT_OK and err == "", f"a cap equal to the worst case {worst} must pass, got {code} {err!r}"
    assert spend_of(out) <= worst, f"the recorded spend {spend_of(out)} is above the worst case {worst}"


def test_SC3_the_recorded_spend_is_at_most_the_cap(tmp_path, monkeypatch, capsys):
    prepare_site(tmp_path, monkeypatch)
    cap = Decimal(DEMO_WORST)
    code, out, err = run_paid(capsys, paid_arguments(cap), costly_runner)
    assert code == EXIT_OK and err == "", f"a run that reports a huge cost must still finish, got {code} {err!r}"
    assert CAP_LINE.search(out).group(1) == DEMO_WORST, f"the section must state the cap {DEMO_WORST}, got {out!r}"
    assert spend_of(out) == DEMO_RUN_CAP * DEMO_PLAN_RUNS <= cap, f"each run must record at most its run cap {DEMO_RUN_CAP}, so {DEMO_PLAN_RUNS} runs cost {DEMO_RUN_CAP * DEMO_PLAN_RUNS}, got {spend_of(out)}. Rule: SC3."


def test_SC3_a_run_that_reports_less_costs_what_it_reports(tmp_path, monkeypatch, capsys):
    prepare_site(tmp_path, monkeypatch)
    code, out, _ = run_paid(capsys, paid_arguments(DEMO_WORST))
    assert code == EXIT_OK and spend_of(out) == Decimal(DEMO_FAKE_SPEND), f"four fake runs of 0.01 must record {DEMO_FAKE_SPEND}, got {code} {spend_of(out)}"


def test_SC3_a_start_the_cap_cannot_hold_runs_nothing_and_the_spend_stays_within_the_cap(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    edit_plan(site, {"max_retries": RETRIES})
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), timeout_runner, priced_probe(float(DEMO_RUN_CAP)))
    assert "Traceback" not in err and code == EXIT_BUDGET_STOPPED, f"a plan the cap stops must exit {EXIT_BUDGET_STOPPED}, got {code} {err!r}"
    assert spend_of(out) == Decimal(DEMO_WORST), f"six probes and {DEMO_PLAN_RUNS} timed out runs fill the cap {DEMO_WORST}, got {spend_of(out)}. Rule: SC3."
    records = run_records(site)
    assert len(records) == DEMO_PLAN_RUNS and all(record.cost_usd > 0 for record in records), f"only {DEMO_PLAN_RUNS} runs fit in the cap and a start the cap cannot hold must not be stored as a run, got {records}"


def test_SC3_a_cap_that_stops_the_plan_counts_only_the_runs_that_ran(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    edit_plan(site, {"max_retries": CAP_STOP_RETRIES})
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), cap_failure_runner)
    records = run_records(site)
    assert code == EXIT_BUDGET_STOPPED and "Plan state: BudgetStopped." in out, f"a cap that stops the plan must exit {EXIT_BUDGET_STOPPED} with state BudgetStopped, got {code} {err!r}"
    assert spend_of(out) <= Decimal(DEMO_WORST) and all(record.cost_usd > 0 for record in records), f"every stored run ran and cost money, got {spend_of(out)} and {records}. Rule: SC3."
    assert f"Plan runs: {len(records)}." in out and COUNT_LINE.search(out).group(1) == str(len(records)), f"the section must count the {len(records)} runs that ran, got {out!r}"
    assert len(records) * CAP_FAILURE_USD <= float(Decimal(DEMO_WORST)), f"the stored runs {len(records)} cost more than the cap. Rule: SC3."


def test_SC5_a_probe_that_returns_no_transcript_is_a_timeout_and_costs_the_run_cap(tmp_path, monkeypatch, capsys):
    prepare_site(tmp_path, monkeypatch)
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), None, lost_probe)
    real = Decimal(str(LOST_PROBE_USD)) * DEMO_PROBE_RUNS + Decimal(DEMO_FAKE_SPEND)
    assert code == EXIT_OK and err == "", f"a lost probe must not stop the step, got {code} {err!r}"
    assert COUNT_LINE.search(out).group(2, 3) == (str(DEMO_PROBE_RUNS), "0"), f"every lost probe is a timeout and none is a denial, got {out!r}"
    assert spend_of(out) >= real, f"the recorded spend {spend_of(out)} is below the real spend {real}. Rule: SC3."


@pytest.mark.parametrize("seconds", BAD_TIMEOUTS)
def test_SC2_a_timeout_of_zero_or_less_or_not_finite_exits_2_before_any_run(tmp_path, monkeypatch, capsys, seconds):
    site = prepare_site(tmp_path, monkeypatch)
    runner, probe = CountingRunner(), RecordingProbe()
    code, out, err = run_paid(capsys, [*paid_arguments(DEMO_WORST), "--timeout-seconds", seconds], runner, probe)
    assert code == EXIT_USAGE and out == "" and "Rule:" in err and "Fix:" in err, f"a timeout of {seconds} must exit {EXIT_USAGE} with a rule and a fix and no report, got {code} {out!r} {err!r}"
    assert runner.calls == 0 and probe.seen == [] and store_files(site) == [], f"a refused timeout ran {runner.calls} runs and {len(probe.seen)} probes"


def test_SC2_a_timeout_that_is_not_a_number_exits_2_before_any_run(tmp_path, monkeypatch, capsys):
    prepare_site(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as stopped:
        run_paid(capsys, [*paid_arguments(DEMO_WORST), "--timeout-seconds", "soon"])
    assert stopped.value.code == EXIT_USAGE, f"a timeout that is not a number must exit {EXIT_USAGE}, got {stopped.value.code}"


def test_SC5_a_runner_that_raises_is_unusable_costs_the_run_cap_and_exits_1(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), crashing_runner)
    assert code == EXIT_REFUSED and "Rule:" in err and "Fix:" in err and CRASH_TEXT in err, f"a runner that raises must exit {EXIT_REFUSED} with a rule, a fix and the error, got {code} {err!r}"
    assert PAID_SECTION_START in out and CRASH_LINE.search(out).group(1) == str(DEMO_PLAN_RUNS), f"the report must print and count {DEMO_PLAN_RUNS} crashed runs, got {out!r}"
    assert COUNT_LINE.search(out).group(1, 2, 3) == (str(DEMO_PLAN_RUNS), "0", "0"), f"a crash is unusable and neither a timeout nor a denial, got {out!r}"
    assert spend_of(out) == DEMO_RUN_CAP * DEMO_PLAN_RUNS, f"a crashed run costs its run cap, got {spend_of(out)}. Rule: SC3."
    assert len([record for record in run_records(site) if record.state is RunState.RECORDED_UNUSABLE]) == DEMO_PLAN_RUNS, f"every crashed run must be recorded unusable, got {run_records(site)}"


def test_SC5_a_denied_or_timed_out_run_is_recorded_unusable_and_the_report_still_prints(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    free = free_report_of(capsys)
    runner = MixedRunner([timeout_runner, denied_runner, failed_costly_runner])
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), runner)
    assert code == EXIT_OK and err == "", f"a plan with unusable runs still ends Complete with exit {EXIT_OK}, got {code} {err!r}"
    assert out.startswith(free) and PAID_SECTION_START in out, f"the report must print with the paid section after a denied and a timed out run, got {out!r}"
    assert COUNT_LINE.search(out).groups() == ("3", "1", "1"), f"the section must count 3 unusable runs, 1 timed out and 1 denied, got {out!r}"
    unusable = [record for record in run_records(site) if record.state is RunState.RECORDED_UNUSABLE]
    assert len(unusable) == 3 and all(not any(record.usable.values()) for record in unusable), f"three runs must be recorded unusable, got {run_records(site)}"
    assert spend_of(out) == DEMO_RUN_CAP + Decimal("0.02"), f"a timeout costs the run cap, a denial costs 0, a failed run costs what it reports and one fake run costs 0.01, got {spend_of(out)}"


def test_SC6_a_second_plan_in_the_same_audit_needs_its_own_opt_in(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    second = copy_plan(site, SECOND_PLAN)
    code, out, _ = run_paid(capsys, paid_arguments(UNIQUE_CAP))
    assert code == EXIT_OK and CAP_LINE.search(out).group(1) == UNIQUE_CAP, f"the first paid step must run under its own cap, got {code} {out!r}"
    runner = CountingRunner()
    code, out, err = run_paid(capsys, paid_arguments(plan=second), runner)
    assert code == EXIT_USAGE and out == "" and "--cap-usd" in err, f"the second plan must need its own cap, got {code} {out!r} {err!r}"
    assert runner.calls == 0 and not [name for name in store_files(site) if SECOND_PLAN in name], f"the second plan ran without an opt-in: {runner.calls} runs"
    code, out, _ = run_paid(capsys, paid_arguments(DEMO_WORST, plan=second), runner)
    assert code == EXIT_OK and CAP_LINE.search(out).group(1) == DEMO_WORST, f"the second plan must run under the cap it was given, got {code} {out!r}"
    stored = files_holding(site, UNIQUE_CAP)
    assert stored == [], f"the cap {UNIQUE_CAP} of the first opt-in was stored in {stored}. Rule: SC6, an opt-in does not carry on."


def test_SC6_the_same_plan_cannot_spend_twice_on_one_opt_in(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    assert run_paid(capsys, paid_arguments(DEMO_WORST))[0] == EXIT_OK, "the first paid step must pass"
    before = store_files(site)
    runner = CountingRunner()
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), runner)
    assert code == EXIT_REFUSED and out == "" and "Fix:" in err, f"a second step on a finished plan must refuse, got {code} {out!r} {err!r}"
    assert runner.calls == 0 and store_files(site) == before, f"the refused step changed the store or ran: {runner.calls} runs"


def test_SC4_the_free_report_is_byte_equal_and_the_paid_section_is_appended(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    free = free_report_of(capsys)
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST))
    assert code == EXIT_OK and err == "", f"the paid step must pass on the demo, got {code} {err!r}"
    assert out.startswith(free) and len(out) > len(free), f"the paid output of {len(out)} characters must start with the free report of {len(free)} characters, byte for byte"
    assert out[len(free):].startswith(PAID_SECTION_START), f"the paid section must follow the free report, got {out[len(free):][:80]!r}"
    assert free_report_of(capsys) == free and audited_snapshot(site), f"the free report of {site} changed after the paid step"


def test_RO4_the_run_state_is_written_outside_the_audited_folder(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    before = audited_snapshot(site)
    code, _, err = run_paid(capsys, paid_arguments(DEMO_WORST))
    assert code == EXIT_OK and err == "", f"the paid step must pass on the demo, got {code} {err!r}"
    assert audited_snapshot(site) == before, "the paid step changed the audited folder. Rule: RO4."
    assert store_files(site) and store_files(site / AUDITED) == [], f"the run state must lie in {site}, outside {AUDITED}, got {store_files(site)} and {store_files(site / AUDITED)}"


def test_RO4_a_run_state_folder_inside_the_audited_folder_is_refused_before_any_run(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    monkeypatch.chdir(site / AUDITED)
    runner = CountingRunner()
    arguments = [PAID_COMMAND, ".", "--plan", f"../{PLAN_FILE}", "--agent", "fake", "--seed", "3", "--target-token", "a-token", "--control-token", "b-token", "--cap-usd", DEMO_WORST]
    code, out, err = run_paid(capsys, arguments, runner)
    assert code == EXIT_REFUSED and out == "", f"a run state folder inside the audited folder must be refused, got {code} {out!r}"
    assert err.startswith(f"{RO4}: ") and RULE_TEXT[RO4] in err and "Fix:" in err, f"the refusal must name {RO4} with its rule and a fix, got {err!r}"
    assert runner.calls == 0 and store_files(site) == [] and store_files(site / AUDITED) == [], f"the refused step ran {runner.calls} runs or wrote state in {site}"


def test_SC5_a_denied_run_is_retried_inside_the_cap(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    edit_plan(site, {"max_retries": 1})
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), MixedRunner([denied_runner]))
    usable = [record for record in run_records(site) if record.state is RunState.RECORDED_USABLE]
    assert code == EXIT_OK and err == "" and len(usable) == DEMO_PLAN_RUNS, f"a denied run costs nothing, so its retry fits in the cap and {DEMO_PLAN_RUNS} runs end usable, got {code} {len(usable)} {err!r}"
    assert COUNT_LINE.search(out).groups() == ("1", "0", "1"), f"the section must count 1 unusable and 1 denied run, got {out!r}"


def test_SC5_a_run_that_hangs_past_the_timeout_costs_the_run_cap(tmp_path, monkeypatch, capsys):
    prepare_site(tmp_path, monkeypatch)
    hanging = BlockedRunner()
    arguments = [*paid_arguments(DEMO_WORST), "--timeout-seconds", SHORT_TIMEOUT]
    try:
        code, out, err = run_paid(capsys, arguments, hanging)
    finally:
        hanging.release.set()
        drain_threads()
    assert code == EXIT_OK and err == "", f"a run that hangs must not stop the report, got {code} {err!r}"
    assert COUNT_LINE.search(out).groups() == ("1", "1", "0"), f"the section must count 1 timed out run, got {out!r}"
    assert spend_of(out) == DEMO_RUN_CAP + Decimal("0.03"), f"the hung run costs its run cap and three fake runs cost 0.01 each, got {spend_of(out)}"


@pytest.mark.parametrize(("cap", "seed"), [(UNREADABLE_CAP, True), (DEMO_WORST, False)])
def test_SC1_a_cap_that_is_not_a_number_or_a_fake_run_without_a_seed_exits_2_before_any_run(tmp_path, monkeypatch, capsys, cap, seed):
    site = prepare_site(tmp_path, monkeypatch)
    runner = CountingRunner()
    code, out, err = run_paid(capsys, paid_arguments(cap, seed=seed), runner)
    assert code == EXIT_USAGE and out == "" and "Rule:" in err and "Fix:" in err, f"a bad usage with cap {cap!r} and seed {seed} must exit {EXIT_USAGE} with a rule and a fix and no report, got {code} {out!r} {err!r}"
    assert runner.calls == 0 and store_files(site) == [], f"a run or a store file exists after the refusal: {runner.calls} runs, {store_files(site)}"


def test_SC2_a_plan_the_lifecycle_would_refuse_spends_nothing(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    remove_plan_field(site, "rule")
    probe = RecordingProbe()
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST), probe_runner=probe)
    assert code == EXIT_REFUSED and out == "" and "Fix:" in err, f"a plan with no rule must be refused before any spend, got {code} {out!r} {err!r}"
    assert probe.seen == [] and store_files(site) == [], f"{len(probe.seen)} probe runs started or the store holds {store_files(site)}"


def test_SC2_every_probe_run_gets_the_run_cap_as_its_budget_and_the_audited_folder_as_its_directory(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    probe = RecordingProbe()
    code, _, err = run_paid(capsys, paid_arguments(DEMO_WORST), probe_runner=probe)
    assert code == EXIT_OK and err == "", f"the paid step must pass on the demo, got {code} {err!r}"
    assert len(probe.seen) == DEMO_ARMS * PROBES_PER_ARM, f"each of {DEMO_ARMS} arms needs {PROBES_PER_ARM} probe runs, got {len(probe.seen)}"
    assert {seen[:2] for seen in probe.seen} == {((site / AUDITED).resolve(), float(DEMO_RUN_CAP))}, f"each probe run must start in the audited folder with the run cap as budget, got {probe.seen}"


def test_SC5_an_agent_that_cannot_start_spends_nothing_and_exits_3_after_the_free_report(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    free = free_report_of(capsys)

    def unavailable(_setup, _model):
        raise AgentUnavailable("claude is not installed. Rule: a run needs the claude CLI. Fix: install it.")

    runners = PaidRunners({"claude": CountingRunner()}, {}, {"claude": unavailable}, cli.probe_command, cli.DEFAULT_AGENT)
    arguments = paid_arguments(DEMO_WORST, seed=False)
    arguments[arguments.index("fake")] = "claude"
    code, out, err = run_paid_runners(capsys, arguments, runners)
    assert code == EXIT_AGENT_MISSING and out == free and "Fix:" in err, f"an agent that cannot start must exit {EXIT_AGENT_MISSING} after the free report, got {code} {err!r}"
    assert "## Paid" not in out and not [name for name in store_files(site) if "runs.jsonl" in name], f"no run started, so no paid section and no run record may exist, got {store_files(site)}"


def test_SC3_a_plan_budget_that_stops_the_plan_exits_4_and_the_report_still_prints(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    edit_plan(site, {"budget_usd": SMALL_BUDGET})
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST))
    assert code == EXIT_BUDGET_STOPPED and "Plan state: BudgetStopped." in out, f"a plan budget below the runs must stop the plan with exit {EXIT_BUDGET_STOPPED} and a report, got {code} {err!r} in {site}"
    assert spend_of(out) <= Decimal(SMALL_BUDGET) and spend_of(out) <= Decimal(DEMO_WORST), f"the recorded spend {spend_of(out)} is above the plan budget {SMALL_BUDGET}. Rule: SC3."


def test_the_paid_step_runs_end_to_end_with_the_fake_agent(tmp_path, monkeypatch, capsys):
    site = prepare_site(tmp_path, monkeypatch)
    code, out, err = run_paid(capsys, paid_arguments(DEMO_WORST))
    assert code == EXIT_OK and err == "", f"the paid step must pass on the demo, got {code} {err!r}"
    for line in ("- Plan: demo. Plan state: Complete.", "- Reach: A Loaded, B Loaded.", f"- Recorded spend: ${DEMO_FAKE_SPEND}.", "- Probe runs: 6. Plan runs: 4.", "- Unusable runs: 0. Timed out: 0. Denied: 0.", "- Opt-in: closed. It does not carry to another step."):
        assert line in out, f"the paid section lacks {line!r}, got {out!r}"
    assert len([record for record in run_records(site) if record.state is RunState.RECORDED_USABLE]) == DEMO_PLAN_RUNS, "four plan runs must be recorded usable"
