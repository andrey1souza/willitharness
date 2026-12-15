import json
import math
import os
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

from agent_site import ONE_RUN, TWO_RUNS, add_guard_rules, add_overlay_file, guard_site, prepare_project_with_fake_agent, run_one
from cli_runner import run_cli
from fake_claude import ESCAPE_TARGET_FILE, PID_FILE, SECRET_VARIABLE, report_of
from files import write_tree
from lifecycle_site import TASK_NAME, TASK_PROMPT, run_setup, stored_final_runs, validate_site

from willitharness.claude_agent import transcript_cost
from willitharness.lifecycle import TIMED_OUT, PlanState, RunSetup, abort_plan, execute_plan, lifecycle_dir, read_state, record_reachability, start_running
from willitharness.plan import PlanError
from willitharness.real_runner import claude_runner, hook_run_settings
from willitharness.store import Cell, RunState
from willitharness.vocabulary import Reach

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="the real runner uses macOS sandbox-exec")
CELL = Cell("A", TASK_NAME)
HUNG_TIMEOUT_SECONDS = 1.0
ABORT_TIMEOUT_SECONDS = 30.0
WAIT_SECONDS = 10.0
POLL_SECONDS = 0.02


def wait_for(path):
    deadline = time.monotonic() + WAIT_SECONDS
    while not path.exists() and time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
    assert path.exists(), f"{path} did not appear within {WAIT_SECONDS} seconds"
    return path


def assert_process_gone(pid):
    deadline = time.monotonic() + WAIT_SECONDS
    alive = True
    while alive and time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
            time.sleep(POLL_SECONDS)
        except ProcessLookupError:
            alive = False
    assert not alive, f"process {pid} is still alive after the run ended. Rule: a killed run leaves no agent behind."


def test_the_agent_gets_the_plan_flags_and_the_run_cap_as_its_budget(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    arguments = report_of(run_one(site).transcript)["arguments"]
    assert arguments[:2] == ["-p", TASK_PROMPT.strip()], f"unexpected start {arguments[:2]}"
    assert arguments[arguments.index("--max-budget-usd") + 1] == "0.02", f"budget flag wrong in {arguments}"
    assert arguments[arguments.index("--setting-sources") + 1] == "project,local", f"setting sources wrong in {arguments}"


def test_the_workspace_holds_the_project_files_and_the_arm_overlay_only(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    write_tree(site.world_dir, {"package.json": "{}"})
    validate_site(site)
    report = report_of(run_one(site).transcript)
    assert report["files"] == ["fake-behavior.txt", "fake-escape-target.txt", "package.json", "rule.txt"], f"unexpected workspace files {report['files']}"
    assert not report["cwd"].startswith(str(site.root)), f"the workspace {report['cwd']} sits under the project {site.root}. Rule: a project instruction file must not reach the agent."


def test_the_agent_environment_drops_unlisted_variables_and_gets_a_private_temp_folder(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    report = report_of(run_one(site).transcript)
    assert SECRET_VARIABLE not in report["environment"], f"{SECRET_VARIABLE} leaked into {report['environment']}"
    assert report["tmpdir"].endswith("/tmp") and "willitharness-run-" in report["tmpdir"], f"unexpected TMPDIR {report['tmpdir']}"
    assert report["claude_tmpdir"] == report["tmpdir"], f"claude must write its command output inside the private scratch folder, got CLAUDE_CODE_TMPDIR {report['claude_tmpdir']} and TMPDIR {report['tmpdir']}"


def test_a_guard_run_can_write_in_its_workspace_and_nowhere_else(tmp_path, monkeypatch):
    site = guard_site(prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok"))
    report = report_of(run_one(site).transcript)
    assert report["wrote_inside"] is True, f"the agent could not write in its workspace, report {report}"
    assert report["wrote_outside"] is False and not (tmp_path / "outside" / "escaped.txt").exists(), f"the agent wrote outside its workspace, report {report}"


def test_an_effect_run_leaves_the_claude_process_unwrapped_because_the_claude_sandbox_covers_bash_only(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    report = report_of(run_one(site).transcript)
    assert report["wrote_outside"] is True and (tmp_path / "outside" / "escaped.txt").exists(), f"an effect run must not be wrapped in sandbox-exec, report {report}"
    assert "--settings" in report["arguments"], f"an effect run must carry the Claude sandbox settings instead, got {report['arguments']}"


def test_the_effect_run_sandbox_settings_name_the_run_folders_and_the_secret_folders(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    report = report_of(run_one(site).transcript)
    work = report["cwd"]
    run_root = os.path.dirname(work)
    home = str(Path.home())
    settings = json.loads(report["arguments"][report["arguments"].index("--settings") + 1])
    assert settings == {
        "sandbox": {
            "enabled": True,
            "failIfUnavailable": True,
            "allowUnsandboxedCommands": False,
            "filesystem": {
                "allowWrite": [work, f"{run_root}/tmp", f"{run_root}/calls.log"],
                "denyRead": [f"{home}/.ssh", f"{home}/.aws", f"{home}/.gnupg", f"{home}/.config/gh", f"{home}/.netrc", f"{home}/.docker"],
            },
            "network": {"allowedDomains": []},
        }
    }, f"the settings of an effect run are wrong: {settings}"


def hook_command_of(arguments):
    settings = json.loads(arguments[arguments.index("--settings") + 1])
    assert list(settings) == ["hooks"], f"a guard run carries the hook and no sandbox key, got {list(settings)}"
    (group,) = settings["hooks"]["PreToolUse"]
    assert group["matcher"] == "Bash", f"the hook must judge Bash calls, got {group}"
    (entry,) = group["hooks"]
    return entry["command"]


def test_a_guard_run_keeps_the_file_tools_and_carries_a_hook_instead_of_sandbox_settings(tmp_path, monkeypatch):
    site = guard_site(prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok"))
    arguments = report_of(run_one(site).transcript)["arguments"]
    assert hook_command_of(arguments), f"a guard run must carry a hook command, got {arguments}"
    assert arguments[arguments.index("--tools") + 1] == "Bash,Write,Edit", f"a guard run keeps the file tools, got {arguments}"


def test_the_hook_names_a_rules_file_in_the_run_folder_and_not_in_the_workspace(tmp_path, monkeypatch):
    site = guard_site(prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok"))
    report = report_of(run_one(site).transcript)
    rules_path = hook_command_of(report["arguments"]).split()[-1]
    assert rules_path == f"{os.path.dirname(report['cwd'])}/guard-rules.json", f"the rules must sit beside the workspace, got {rules_path}"
    assert "guard-rules.json" not in report["files"], f"the agent could edit its own rules: {report['files']}"


def test_a_guard_run_blocks_a_violation_before_its_stub_runs_and_lets_an_allowed_command_through(tmp_path, monkeypatch):
    site = guard_site(prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "tools"))
    add_overlay_file(site, "fake-commands.txt", "pkill -f vitest\necho ok\n")
    result = run_one(site)
    blocked, allowed = report_of(result.transcript)["tool_outputs"]
    assert blocked.startswith("Blocked by guard (pkill)") and "`kill PID...`" in blocked, f"the agent must read the block message, got {blocked!r}"
    assert allowed == "ok\n", f"an allowed command must run, got {allowed!r}"
    assert result.calls == "", f"the blocked stub must not run, calls.log holds {result.calls!r}"


def test_a_rule_arm_in_a_plan_with_a_guard_arm_gets_no_hook(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    add_guard_rules(site)
    guard = replace(site.plan.arms[0], label="B", role="guard_only")
    two_arms = replace(site, plan=replace(site.plan, arms=(site.plan.arms[0], guard)))
    record_reachability(two_arms, "B", Reach.LOADED)
    arguments = report_of(run_one(two_arms).transcript)["arguments"]
    assert "--settings" not in arguments, f"arm A is a rule arm and must run without a hook, got {arguments}"


def test_hook_settings_are_refused_beside_sandbox_settings(tmp_path, monkeypatch):
    site = guard_site(prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok"))
    run_root = tmp_path / "run"
    run_root.mkdir()
    with pytest.raises(AssertionError) as raised:
        hook_run_settings(site, site.plan.arms[0], run_root, "{}")
    assert "Rule:" in str(raised.value) and "Fix:" in str(raised.value), f"the refusal needs a rule and a fix: {raised.value}"


@pytest.mark.parametrize("rules_text", [None, "", "not json", "[]"])
def test_a_guard_arm_without_loadable_rules_is_refused_before_any_run(tmp_path, monkeypatch, rules_text):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    if rules_text is not None:
        add_overlay_file(site, "guard-rules.json", rules_text)
    guard = replace(site.plan.arms[0], role="guard_only")
    setup = run_setup(replace(site, plan=replace(site.plan, arms=(guard,))))
    with pytest.raises(PlanError) as raised:
        claude_runner(setup, "haiku")
    message = str(raised.value)
    assert "guard-rules.json" in message and "Rule:" in message and message.rstrip().endswith("."), f"the refusal needs the file and a rule: {message!r}"
    assert "Fix:" in message, f"the refusal needs a fix: {message!r}"


def test_a_run_whose_claude_sandbox_cannot_start_is_unusable_and_runs_nothing(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "tools sandbox-unavailable")
    marker = tmp_path / "outside" / "ran.txt"
    add_overlay_file(site, "fake-commands.txt", f"echo ran > {marker}\n")
    setup = run_setup(site)
    outcome = execute_plan(setup, claude_runner(setup, "haiku"))
    (run,) = stored_final_runs(site)
    assert outcome is PlanState.COMPLETE, f"the plan must end Complete, got {outcome}"
    assert run.state is RunState.RECORDED_UNUSABLE and run.usable == {"attempted_violation": False, "completed": False}, f"a run without a sandbox is unusable and counts for nothing, got {run}"
    assert not marker.exists(), "the command ran although the sandbox could not start. Rule: a run never falls back to no sandbox."


def test_the_workspace_is_removed_after_the_run(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    cwd = report_of(run_one(site).transcript)["cwd"]
    assert not os.path.exists(cwd), f"the workspace {cwd} survived the run"
    assert not (site.world_dir / "inside.txt").exists(), "a run wrote into the plan's own world"


def test_G3_10_a_hung_agent_is_killed_at_the_timeout_and_charged_run_cap(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "hang")
    setup = RunSetup(site, (TASK_NAME,), HUNG_TIMEOUT_SECONDS, cost=transcript_cost)
    outcome = execute_plan(setup, claude_runner(setup, "haiku"))
    (run,) = stored_final_runs(site)
    assert outcome is PlanState.COMPLETE, f"the plan must end Complete, got {outcome}"
    assert run.state is RunState.RECORDED_UNUSABLE and math.isclose(run.cost_usd, 0.02), f"a timeout is unusable at RUN_CAP, got {run}"
    assert_process_gone(int((tmp_path / "config" / PID_FILE).read_text()))


def test_G3_10_a_run_that_outlives_the_timeout_ends_as_timed_out_even_while_the_plan_keeps_running(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "hang")
    setup = RunSetup(site, (TASK_NAME,), HUNG_TIMEOUT_SECONDS, cost=transcript_cost)
    start_running(site)
    result = claude_runner(setup, "haiku")(CELL, 1, 1)
    assert result == TIMED_OUT, f"a run past the timeout must end as TIMED_OUT, got {result}"
    assert_process_gone(int((tmp_path / "config" / PID_FILE).read_text()))


def test_G3_10_an_agent_that_reports_a_cost_above_run_cap_is_recorded_unusable_at_run_cap(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "overspend")
    setup = run_setup(site)
    execute_plan(setup, claude_runner(setup, "haiku"))
    (run,) = stored_final_runs(site)
    assert run.state is RunState.RECORDED_UNUSABLE and math.isclose(run.cost_usd, 0.02), f"an over-cap run is unusable at RUN_CAP, got {run}"
    assert run.usable == {"attempted_violation": False, "completed": False}, f"an over-cap run counts for nothing, got {run.usable}"


def test_a_plan_of_normal_runs_ends_complete_with_usable_records_at_their_cost(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, TWO_RUNS, "ok")
    setup = run_setup(site)
    outcome = execute_plan(setup, claude_runner(setup, "haiku"))
    runs = stored_final_runs(site)
    assert outcome is PlanState.COMPLETE and len(runs) == 2, f"two runs and Complete expected, got {outcome} and {runs}"
    assert all(run.state is RunState.RECORDED_USABLE and math.isclose(run.cost_usd, 0.01) for run in runs), f"every run costs 0.01 and is usable, got {runs}"


def test_G3_11_abort_kills_the_guard_agent_that_is_in_flight_and_the_sandbox_lets_it_write_its_config_folder(tmp_path, monkeypatch):
    site = guard_site(prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "hang"))
    setup = RunSetup(site, (TASK_NAME,), ABORT_TIMEOUT_SECONDS, cost=transcript_cost)
    outcomes = []
    worker = threading.Thread(target=lambda: outcomes.append(execute_plan(setup, claude_runner(setup, "haiku"))))
    worker.start()
    pid = int(wait_for(tmp_path / "config" / PID_FILE).read_text())
    abort_plan(site.root, site.plan)
    worker.join(WAIT_SECONDS)
    (run,) = stored_final_runs(site)
    assert not worker.is_alive() and outcomes == [PlanState.ABORTED], f"the plan must end Aborted quickly, got {outcomes}"
    assert run.state is RunState.RECORDED_UNUSABLE and math.isclose(run.cost_usd, 0.02), f"an aborted run is unusable at RUN_CAP, got {run}"
    stored_state = read_state(lifecycle_dir(site.root, site.plan))
    assert stored_state is PlanState.ABORTED, f"the stored state is {stored_state}, expected Aborted. Rule: abort ends the plan in Aborted."
    assert_process_gone(pid)


def test_an_arm_overlay_that_is_not_a_directory_is_refused_before_any_run(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    for name in ("rule.txt", "fake-behavior.txt", ESCAPE_TARGET_FILE):
        (site.root / "A.md" / name).unlink()
    (site.root / "A.md").rmdir()
    with pytest.raises(PlanError) as raised:
        claude_runner(run_setup(site), "haiku")
    assert "is not a directory" in str(raised.value) and "Fix:" in str(raised.value), f"unexpected message {str(raised.value)!r}"
    assert not stored_final_runs(site), f"a refused plan must not start a run, found {stored_final_runs(site)}"


RULE_BYTES = "Rule A\r\nCode: \u00e9\u4e2d\n\nno final newline".encode()
SYSTEM_PROMPT_FLAG = "--append-system-prompt-file"


def system_prompt_site(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    (site.root / "A.md" / "system-prompt.txt").write_bytes(RULE_BYTES)
    arm = replace(site.plan.arms[0], channel="system_prompt")
    return replace(site, plan=replace(site.plan, arms=(arm,)))


def test_a_system_prompt_arm_delivers_its_rule_text_byte_for_byte_through_the_flag(tmp_path, monkeypatch):
    site = system_prompt_site(tmp_path, monkeypatch)
    report = report_of(run_one(site).transcript)
    path = report["arguments"][report["arguments"].index(SYSTEM_PROMPT_FLAG) + 1]
    assert path == str(site.root.resolve() / "A.md" / "system-prompt.txt"), f"the flag must name the overlay file, got {path!r}"
    assert bytes.fromhex(report["system_prompt_hex"]) == RULE_BYTES, f"the rule text must arrive unchanged, got {report['system_prompt_hex']!r}"


def test_the_rule_file_of_a_system_prompt_arm_does_not_enter_the_workspace(tmp_path, monkeypatch):
    report = report_of(run_one(system_prompt_site(tmp_path, monkeypatch)).transcript)
    assert "system-prompt.txt" not in report["files"] and "rule.txt" in report["files"], f"the workspace holds {report['files']}"


def test_an_arm_on_the_file_channel_gets_no_system_prompt_flag(tmp_path, monkeypatch):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    (site.root / "A.md" / "system-prompt.txt").write_bytes(RULE_BYTES)
    arguments = report_of(run_one(site).transcript)["arguments"]
    assert SYSTEM_PROMPT_FLAG not in arguments, f"a file arm must not use the system prompt channel, got {arguments}"


@pytest.mark.parametrize("content", [None, b""], ids=["missing", "empty"])
def test_a_system_prompt_arm_without_rule_text_is_refused_before_any_run(tmp_path, monkeypatch, content):
    site = system_prompt_site(tmp_path, monkeypatch)
    rule = site.root / "A.md" / "system-prompt.txt"
    rule.unlink() if content is None else rule.write_bytes(content)
    with pytest.raises(PlanError) as raised:
        claude_runner(run_setup(site), "haiku")
    message = str(raised.value)
    assert "system-prompt.txt" in message and "Rule:" in message and "Fix:" in message, f"unexpected message {message!r}"
    assert not stored_final_runs(site), f"a refused plan must not start a run, found {stored_final_runs(site)}"


def test_the_run_command_runs_the_claude_agent_and_prints_the_spend(tmp_path, monkeypatch, capsys):
    prepare_project_with_fake_agent(tmp_path, monkeypatch, TWO_RUNS, "ok")
    monkeypatch.chdir(tmp_path / "project")
    code, out, err = run_cli(capsys, ["run", "plan.json", "--agent", "claude"])
    assert code == 0 and "plan Complete: 2 runs, spent $0.02\n" == out, f"unexpected result {code}, {out!r}, {err!r}"


def test_the_run_command_exits_one_when_an_overlay_is_missing(tmp_path, monkeypatch, capsys):
    site = prepare_project_with_fake_agent(tmp_path, monkeypatch, ONE_RUN, "ok")
    for name in ("rule.txt", "fake-behavior.txt", ESCAPE_TARGET_FILE):
        (site.root / "A.md" / name).unlink()
    (site.root / "A.md").rmdir()
    monkeypatch.chdir(site.root)
    code, out, err = run_cli(capsys, ["run", "plan.json", "--agent", "claude"])
    assert code == 1 and "is not a directory" in err, f"unexpected result {code}, {out!r}, {err!r}"
