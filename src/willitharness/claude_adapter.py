from willitharness import claude_agent
from willitharness.agent import Agent
from willitharness.probe import PROMPT_TEMPLATE
from willitharness.real_runner import VERSION_KEY, claude_runner
from willitharness.stream import model_of, parse_stream

AGENT_NAME = "claude"


def claude_runner_for_cli(arguments, index):
    assert index >= 0, f"index is {index}. Rule: runs are counted from 0."
    assert arguments.directory.is_dir(), f"{arguments.directory} is not a directory. Rule: the agent starts in the directory under test."
    prompt = PROMPT_TEMPLATE.format(label=arguments.label)
    if arguments.skill_plan:
        return claude_agent.run_command(arguments.directory, claude_agent.skill_probe_argv(prompt, arguments.model, arguments.run_budget_usd, arguments.skills))
    return claude_agent.run_command(arguments.directory, claude_agent.probe_argv(prompt, arguments.model, arguments.run_budget_usd, arguments.system_prompt_file))


CLAUDE = Agent(
    AGENT_NAME,
    claude_agent.DEFAULT_MODEL,
    VERSION_KEY,
    claude_agent.claude_version,
    parse_stream,
    claude_agent.transcript_cost,
    model_of,
    claude_runner,
    claude_runner_for_cli,
)
