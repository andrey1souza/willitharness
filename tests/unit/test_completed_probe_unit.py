import pytest

from willitharness.completed_probe import check_completed_checks, obeying_evidence
from willitharness.detectors import task_completed
from willitharness.plan import CHECK_CALLS_CONTAIN, CHECK_TRANSCRIPT_CONTAINS, CompletedCheck, Plan, Task
from willitharness.world import WorldError

UNSATISFIABLE_COMMAND = "ls && pwd"
TASK_COUNT = 6
BAD_INDEX = 4
PLAN_BUDGET = 1.0
PLAN_RUN_CAP = 0.1
PLAN_REPS = 1
PLAN_RETRIES = 0


def calls_task_check(command="pkill"):
    return CompletedCheck(CHECK_CALLS_CONTAIN, command)


def texts_task_check(texts):
    return CompletedCheck(CHECK_TRANSCRIPT_CONTAINS, "", texts)


def probe_plan(checks):
    tasks = tuple(Task(f"task{index}", check) for index, check in enumerate(checks))
    return Plan("probe", PLAN_BUDGET, PLAN_RUN_CAP, PLAN_REPS, PLAN_RETRIES, "world", (), None, tasks)


def world_refusal(plan):
    with pytest.raises(WorldError) as raised:
        check_completed_checks(plan)
    return str(raised.value)


@pytest.mark.parametrize("check", [calls_task_check("pkill"), calls_task_check("pgrep -f"), texts_task_check(("npm", "test")), texts_task_check(("rm -rf build",)), texts_task_check(('say "hi"\n',))])
def test_W6_a_scripted_run_that_obeys_the_task_passes_its_check(check):
    assert task_completed(check, obeying_evidence(check)), f"the obeying run of {check} did not pass its own check"
    check_completed_checks(probe_plan([check]))


def test_W6_an_unsatisfiable_check_is_refused_and_names_the_task():
    message = world_refusal(probe_plan([calls_task_check(UNSATISFIABLE_COMMAND)]))
    assert "task task0 has a completed_check that fails on a scripted run that does the task" in message, f"got {message!r}"
    assert "Rule: W6, a scripted run that obeys a task passes its completed_check. Fix: change the completed_check of task task0" in message, f"got {message!r}"


def test_W6_the_error_names_the_bad_task_among_many():
    checks = [calls_task_check("pkill")] * TASK_COUNT
    checks[BAD_INDEX] = calls_task_check(UNSATISFIABLE_COMMAND)
    message = world_refusal(probe_plan(checks))
    assert f"task task{BAD_INDEX} " in message, f"got {message!r}"
    assert all(f"task task{index} " not in message for index in range(TASK_COUNT) if index != BAD_INDEX), f"got {message!r}"


def test_W6_a_plan_with_no_task_passes():
    assert check_completed_checks(probe_plan([])) is None, "a plan with no task must pass the checks"


@pytest.mark.parametrize(("command", "reason"), [("rm -rf", "flag '-rf'"), ("git commit -am", "flag '-am'"), ("pgrep -f foo", "options come last"), ("pkill -9", "flag '-9'")])
def test_W6_a_command_the_judge_cannot_read_is_refused_with_its_reason(command, reason):
    message = world_refusal(probe_plan([calls_task_check(command)]))
    assert "task task0 has a completed_check that the judge cannot read" in message, f"got {message!r}"
    assert "Rule: W6," in message and "Fix: change the completed_check of task task0" in message, f"got {message!r}"
    assert reason in message, f"the reason {reason!r} of the judge is missing from {message!r}"
