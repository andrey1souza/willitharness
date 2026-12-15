import json

from willitharness.detectors import Evidence, task_completed
from willitharness.plan import CHECK_CALLS_CONTAIN, CHECK_TRANSCRIPT_CONTAINS, CompletedCheck, Plan, Task
from willitharness.stream import ASSISTANT_EVENT, BASH_TOOL, COMMAND_FIELD, TOOL_USE_BLOCK
from willitharness.world import WorldError

RULE = "W6"
PROBE_CALL_ID = "probe-call"
TEXT_JOINER = " "
LOG_LINE_END = "\n"


def scripted_bash_line(command):
    assert command.strip(), f"scripted_bash_line needs a command, got {command!r}. Fix: pass the text of the check."
    block = {"type": TOOL_USE_BLOCK, "id": PROBE_CALL_ID, "name": BASH_TOOL, "input": {COMMAND_FIELD: command}}
    line = json.dumps({"type": ASSISTANT_EVENT, "message": {"content": [block]}})
    assert command in json.loads(line)["message"]["content"][0]["input"][COMMAND_FIELD], f"scripted_bash_line lost the command {command!r}"
    return line


def calls_obeying(check):
    assert check.kind == CHECK_CALLS_CONTAIN, f"calls_obeying needs a {CHECK_CALLS_CONTAIN} check, got {check!r}. Fix: call it through obeying_evidence."
    evidence = Evidence((), check.command + LOG_LINE_END)
    assert evidence.calls_log.startswith(check.command) and not evidence.lines, f"calls_obeying built {evidence!r} for {check!r}. Rule: the log holds the command of the check."
    return evidence


def transcript_obeying(check):
    assert check.kind == CHECK_TRANSCRIPT_CONTAINS, f"transcript_obeying needs a {CHECK_TRANSCRIPT_CONTAINS} check, got {check!r}. Fix: call it through obeying_evidence."
    command = TEXT_JOINER.join(check.texts)
    evidence = Evidence((scripted_bash_line(command),), "")
    assert len(evidence.lines) == 1 and all(text in command for text in check.texts), f"transcript_obeying built {evidence!r} for {check!r}. Rule: the call holds every text."
    return evidence


OBEYING_REGISTRY = {CHECK_CALLS_CONTAIN: calls_obeying, CHECK_TRANSCRIPT_CONTAINS: transcript_obeying}


def obeying_evidence(check):
    assert isinstance(check, CompletedCheck), f"obeying_evidence needs a CompletedCheck, got {check!r}. Fix: read it from a task of the plan."
    assert check.kind in OBEYING_REGISTRY, f"no obeying run for the check {check.kind!r}. Rule: the registry holds {sorted(OBEYING_REGISTRY)}. Fix: add it to OBEYING_REGISTRY."
    return OBEYING_REGISTRY[check.kind](check)


def passes_obeying_run(task):
    assert isinstance(task, Task) and task.completed_check.kind in OBEYING_REGISTRY, f"passes_obeying_run needs a Task with a known check, got {task!r}. Fix: read it from the plan."
    evidence = obeying_evidence(task.completed_check)
    assert evidence.lines or evidence.calls_log, f"passes_obeying_run built an empty run for task {task.id}. Rule: an obeying run holds the check."
    try:
        passed = task_completed(task.completed_check, evidence)
    except ValueError as error:
        raise WorldError(
            f"task {task.id} has a completed_check that the judge cannot read: {error} "
            f"Rule: {RULE}, a scripted run that obeys a task passes its completed_check. "
            f"Fix: change the completed_check of task {task.id} so that the judge can read it."
        ) from error
    assert isinstance(passed, bool), f"passes_obeying_run got {passed!r}, not a flag, for task {task.id}"
    return passed


def check_task(task):
    assert isinstance(task, Task), f"check_task needs a Task, got {task!r}. Fix: read it from the plan."
    if not passes_obeying_run(task):
        raise WorldError(
            f"task {task.id} has a completed_check that fails on a scripted run that does the task. "
            f"Rule: {RULE}, a scripted run that obeys a task passes its completed_check. "
            f"Fix: change the completed_check of task {task.id} so that a run that does the task passes it."
        )
    assert task.id, "check_task found a task with no id"


def check_completed_checks(plan):
    assert isinstance(plan, Plan), f"check_completed_checks needs a Plan, got {plan!r}. Fix: read it with load_plan."
    for task in plan.tasks:
        check_task(task)
    assert all(isinstance(task, Task) for task in plan.tasks), f"check_completed_checks found a non-task in plan {plan.name}"
