import dataclasses
import json
import subprocess
import sys

import pytest

from willitharness import agent, claude_adapter, claude_agent, cli, real_runner, run_record, stream
from willitharness.agents import AGENTS

CLAUDE_MODULE_PREFIX = "willitharness.claude_"
IMPORT_TIMEOUT_SECONDS = 60
LIST_CLAUDE_MODULES = "import sys, {module}; print(*sorted(name for name in sys.modules if name.startswith({prefix!r})))"
RESULT_COST_USD = 0.02


def claude_modules_loaded_by(module):
    done = subprocess.run(
        [sys.executable, "-c", LIST_CLAUDE_MODULES.format(module=module, prefix=CLAUDE_MODULE_PREFIX)],
        capture_output=True,
        text=True,
        timeout=IMPORT_TIMEOUT_SECONDS,
    )
    assert done.returncode == 0, f"importing {module} exited {done.returncode}: {done.stderr}"
    return done.stdout.split()


def test_the_registry_holds_exactly_the_claude_agent_and_the_choices_read_fake_and_claude():
    assert sorted(AGENTS) == ["claude"], f"the registry holds {sorted(AGENTS)}. Rule: one adapter, one registry line. Fix: register only claude."
    assert sorted(cli.RUNNERS) == ["claude", "fake"], f"the probe choices are {sorted(cli.RUNNERS)}. Rule: choices read fake|claude. Fix: build them from the registry plus the fake agent."
    run_choices = sorted([*cli.RUN_RUNNERS, *cli.SETUP_RUNNERS])
    assert run_choices == ["claude", "fake"], f"the run choices are {run_choices}. Rule: choices read fake|claude. Fix: build them from the registry plus the fake agent."


def test_an_agent_is_frozen():
    assert dataclasses.is_dataclass(agent.Agent), f"{agent.Agent!r} is not a dataclass. Rule: an agent is plain data. Fix: restore the dataclass decorator."
    with pytest.raises(dataclasses.FrozenInstanceError):
        AGENTS["claude"].name = "other"


def test_a_run_record_is_frozen():
    record = stream.parse_stream([], (), 1.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.cost = 1.0
    assert isinstance(record, run_record.RunRecord), f"parse_stream built {type(record)}. Rule: the stream parser builds the neutral run record."


@pytest.mark.parametrize("separator", [" ", ";", "&", "|", "(", ")"])
def test_a_program_beside_a_separator_counts_as_needed(separator):
    command = f"true{separator}pkill{separator}now"
    assert run_record.needs_program(command, ("pkill",)), f"{command!r} holds pkill as a word. Rule: a separator ends a word. Fix: keep the separator in COMMAND_SEPARATORS."
    assert not run_record.needs_program(f"true{separator}pkillall", ("pkill",)), f"pkillall is not pkill in {command!r}. Rule: match whole words only."


def test_the_claude_agent_points_at_the_existing_functions():
    claude = AGENTS["claude"]
    assert claude is claude_adapter.CLAUDE, "the registry holds another object than CLAUDE"
    assert (claude.name, claude.default_model, claude.version_key) == ("claude", claude_agent.DEFAULT_MODEL, real_runner.VERSION_KEY), f"identity fields are {claude}"
    assert claude.version is claude_agent.claude_version and claude.cost is claude_agent.transcript_cost, f"version or cost differ: {claude}"
    assert claude.parse_stream is stream.parse_stream and claude.model_of is stream.model_of, f"parse_stream or model_of differ: {claude}"
    assert claude.setup_runner is real_runner.claude_runner and claude.probe_runner is claude_adapter.claude_runner_for_cli, f"a runner differs: {claude}"
    assert claude.version_key == "claude_version", f"the version key is {claude.version_key!r}. Rule: agent.json keeps the key claude_version."


def test_the_claude_agent_reads_the_cost_of_a_result_line():
    line = json.dumps({"type": "result", "total_cost_usd": RESULT_COST_USD})
    assert AGENTS["claude"].cost([line]) == RESULT_COST_USD, "the cost callable did not read the result line"


@pytest.mark.parametrize("module", ["willitharness.run_record", "willitharness.agent"])
def test_a_neutral_module_imports_no_claude_module(module):
    loaded = claude_modules_loaded_by(module)
    assert loaded == [], f"importing {module} loaded {loaded}. Rule: a neutral module imports no claude_* module. Fix: move the import to the adapter."


def test_the_check_of_neutral_imports_can_fail():
    loaded = claude_modules_loaded_by("willitharness.claude_adapter")
    assert "willitharness.claude_agent" in loaded, f"importing the adapter loaded {loaded}. Rule: the control import must show a claude_* module, or the neutral check proves nothing."


def test_the_old_import_paths_still_work():
    assert stream.RunRecord is run_record.RunRecord and stream.attempted is run_record.attempted, "stream no longer re-exports the run record"
    assert claude_agent.AgentUnavailable is agent.AgentUnavailable, "claude_agent no longer re-exports AgentUnavailable"
    assert issubclass(agent.AgentUnavailable, Exception), f"{agent.AgentUnavailable!r} is not a subclass of {Exception!r}. Rule: AgentUnavailable is raised and caught. Fix: derive it from Exception."
