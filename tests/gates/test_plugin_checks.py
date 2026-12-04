import json
from pathlib import Path

import pytest

import plugin_checks
import repo_checks
from files import write_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "plugin/.claude-plugin/plugin.json"
SKILL = "plugin/skills/audit-rules/SKILL.md"
CLI = "src/willitharness/cli.py"
PAID_SOURCE = "src/willitharness/paid_step.py"
RULES_SOURCE = "src/willitharness/pipeline_rules.py"
PAID_COMMAND = "paid-x"
FORMULA = "arms x reps x tasks x run cap, plus probe runs."
STATE_SENTENCE = "It writes run state to the folder where you run it."
OUTPUT_SENTENCE = "The audit writes nothing to DIR except the report file you name with `--output FILE`."
GOOD_MANIFEST = json.dumps({"name": "willitharness", "version": "0.0.0", "description": "Audit the rules of a repository."})
GOOD_PAID_SOURCE = f'PAID_COMMAND = "{PAID_COMMAND}"\nWORST_CASE_SENTENCE = "It refuses below the worst case: {FORMULA}"\nSTATE_SENTENCE = "{STATE_SENTENCE}"\n'
GOOD_RULES_SOURCE = f'AUDIT_OUTPUT_SENTENCE = "{OUTPUT_SENTENCE}"\n'
GOOD_CLI = f'USAGE = "usage: willitharness audit DIR | willitharness {PAID_COMMAND} DIR --cap-usd N | willitharness plan check <plan.json>"\n'
REPORT_LINE = "Show the whole report to the user.\n"
CAP_LINE = "Ask the user for a cap in US dollars. It becomes `--cap-usd N`.\n"
WORST_LINE = f"Show the user the worst case: {FORMULA}\n"
ACCEPT_LINE = plugin_checks.ACCEPT_SENTENCE + "\n"
PAID_LINE = f"Then run `willitharness {PAID_COMMAND} DIR --cap-usd N`.\n"
ALLOWED_LINE = "allowed-tools: Bash(willitharness audit *)\n"
DISALLOWED_LINE = "disallowed-tools: Edit Write NotebookEdit\n"
GOOD_SKILL = (
    "---\nname: audit-rules\ndescription: Audit the rules of a repository.\n"
    + ALLOWED_LINE
    + DISALLOWED_LINE
    + "---\n"
    + "Run `willitharness audit DIR` on the repository of the user.\n"
    + REPORT_LINE
    + OUTPUT_SENTENCE
    + "\nNever edit the repository of the user.\n"
    + "Paid tests are a separate step. Start it only after the report.\n"
    + CAP_LINE
    + WORST_LINE
    + ACCEPT_LINE
    + PAID_LINE
    + STATE_SENTENCE
    + "\n"
)
LONG_SENTENCE = "Run the command and then read the whole report and then show it to the user and then wait for the user to answer.\n"
TWENTY_WORDS = "One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty.\n"
TWENTY_ONE_WORDS = "Zero " + TWENTY_WORDS.lower()
GREEK = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi".split()
EM_DASH = "\u2014"
HIDDEN_LONG_SENTENCES = {
    "hard-wrapped": " ".join(GREEK[:11]) + "\n" + " ".join(GREEK[11:]) + ".\n",
    "e.g.": " ".join(GREEK[:10]) + " e.g. " + " ".join(GREEK[10:21]) + ".\n",
    "i.e.": " ".join(GREEK[:10]) + " i.e. " + " ".join(GREEK[10:21]) + ".\n",
    "em dashes": EM_DASH.join(GREEK) + ".\n",
    "en dashes": "\u2013".join(GREEK) + ".\n",
    "double hyphens": "--".join(GREEK) + ".\n",
    "slashes": "/".join(GREEK) + ".\n",
}
BAD_ALLOWED_TOOLS = [
    "Bash(willitharness *)",
    "Bash",
    "Bash(willitharness p*)",
    "Bash(willitharness paid*)",
    "Write Edit",
    "Bash(rm *)",
    "Bash(willitharness audit *) Write",
    "Bash(willitharness audit *), Bash(willitharness audit *)",
]
HIDDEN_COMMANDS = {
    "plain prose": "Then run willitharness build-plan.\n",
    "double backticks": "Then run ``willitharness build-plan``.\n",
    "uv run": "Then run `uv run willitharness build-plan`.\n",
    "python -m": "Then run `python -m willitharness run`.\n",
    "dot slash": "Then run `./willitharness abort`.\n",
    "after a semicolon": "Then run `cd x ; willitharness build-plan`.\n",
    "fenced block": "```\nwillitharness run DIR\n```\n",
}
LISTED_TOOLS = "allowed-tools:\n  - Bash(willitharness audit *)\ndisallowed-tools:\n  - Edit\n  - Write\n  - NotebookEdit\n"


def plugin_errors_for(tmp_path, overrides=None):
    files = {MANIFEST: GOOD_MANIFEST, SKILL: GOOD_SKILL, CLI: GOOD_CLI, PAID_SOURCE: GOOD_PAID_SOURCE, RULES_SOURCE: GOOD_RULES_SOURCE}
    files.update(overrides or {})
    write_tree(tmp_path, {name: text for name, text in files.items() if text is not None})
    return plugin_checks.plugin_errors(tmp_path)


def test_a_good_plugin_passes(tmp_path):
    assert plugin_errors_for(tmp_path) == [], "the good plugin is the required shape"


def test_the_real_plugin_passes():
    assert plugin_checks.plugin_errors(REPO_ROOT) == [], "the shipped plugin must pass its own gate"


def test_a_manifest_that_is_not_json_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {MANIFEST: "{not json"})
    assert len(errors) == 1 and "not valid JSON" in errors[0], f"got {errors}"


def test_a_manifest_without_a_name_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {MANIFEST: json.dumps({"version": "1", "description": "d"})})
    assert len(errors) == 1 and "name" in errors[0], f"got {errors}"


def test_a_manifest_without_a_version_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {MANIFEST: json.dumps({"name": "n", "description": "d"})})
    assert len(errors) == 1 and "version" in errors[0], f"got {errors}"


def test_a_manifest_with_a_blank_description_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {MANIFEST: json.dumps({"name": "n", "version": "1", "description": " "})})
    assert len(errors) == 1 and "description" in errors[0], f"got {errors}"


def test_a_skill_without_frontmatter_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: "Run `willitharness audit DIR`. Never edit. Paid tests wait.\n"})
    assert any("frontmatter" in error for error in errors), f"got {errors}"


def test_a_skill_whose_name_differs_from_its_folder_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("name: audit-rules", "name: other")})
    assert len(errors) == 1 and "folder" in errors[0], f"got {errors}"


def test_a_skill_that_names_a_command_the_cli_lacks_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {CLI: GOOD_CLI.replace("willitharness audit DIR | ", "")})
    assert len(errors) == 1 and "audit" in errors[0], f"got {errors}"


def test_a_skill_that_does_not_name_the_command_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("willitharness audit DIR", "the tool")})
    assert any("willitharness audit" in error for error in errors), f"got {errors}"


def test_a_skill_without_the_never_edit_rule_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("Never edit", "Do not touch")})
    assert any("Never edit" in error for error in errors), f"got {errors}"


def test_a_skill_that_hides_the_paid_step_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("Paid tests", "Other tests")})
    assert any("Paid tests" in error for error in errors), f"got {errors}"


def test_a_sentence_over_twenty_words_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + LONG_SENTENCE})
    assert len(errors) == 1 and "words" in errors[0], f"got {errors}"


def test_a_sentence_of_twenty_words_passes_and_one_of_twenty_one_is_reported(tmp_path):
    assert plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + TWENTY_WORDS}) == [], "twenty words is the limit, not over it"
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + TWENTY_ONE_WORDS})
    assert len(errors) == 1 and "21 words" in errors[0], f"got {errors}"


def test_a_skill_that_does_not_show_the_whole_report_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(REPORT_LINE, "Summarise the report.\n")})
    assert len(errors) == 1 and "Show the whole report" in errors[0], f"got {errors}"


def test_a_skill_that_runs_the_paid_step_before_the_report_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(REPORT_LINE, "").replace(PAID_LINE, PAID_LINE + REPORT_LINE)})
    assert len(errors) == 1 and "order" in errors[0], f"got {errors}"


def test_a_skill_that_names_a_command_that_writes_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + "Then run `willitharness build-plan --out DIR`.\n"})
    assert len(errors) == 1 and "build-plan" in errors[0], f"got {errors}"


def test_a_skill_without_the_output_rule_of_the_audit_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(OUTPUT_SENTENCE + "\n", "")})
    assert len(errors) == 1 and "--output" in errors[0], f"got {errors}"


def test_a_skill_without_the_state_rule_of_the_paid_step_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(STATE_SENTENCE + "\n", "")})
    assert len(errors) == 1 and "run state" in errors[0], f"got {errors}"


def test_a_skill_that_does_not_ask_for_a_cap_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(CAP_LINE, "")})
    assert any("Ask the user for a cap" in error for error in errors), f"got {errors}"


def test_a_skill_that_leaves_out_the_cap_option_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("--cap-usd", "--budget")})
    assert any("--cap-usd" in error for error in errors), f"got {errors}"


def test_a_skill_that_asks_for_the_cap_after_the_paid_command_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(CAP_LINE, "").replace(PAID_LINE, PAID_LINE + CAP_LINE)})
    assert len(errors) == 1 and "order" in errors[0], f"got {errors}"


def test_a_cli_without_the_cap_option_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {CLI: GOOD_CLI.replace(" --cap-usd N", "")})
    assert len(errors) == 1 and "--cap-usd" in errors[0], f"got {errors}"


def test_a_skill_that_hides_the_worst_case_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(WORST_LINE, "")})
    assert len(errors) == 1 and "worst case" in errors[0], f"got {errors}"


def test_a_skill_that_shows_the_worst_case_after_the_paid_command_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(WORST_LINE, "").replace(PAID_LINE, PAID_LINE + WORST_LINE)})
    assert len(errors) == 1 and "order" in errors[0], f"got {errors}"


def test_a_skill_that_names_the_paid_command_by_a_copied_name_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(f"willitharness {PAID_COMMAND}", "willitharness paid-step")})
    assert any(PAID_COMMAND in error for error in errors) and any("paid-step" in error for error in errors), f"got {errors}"


def test_a_skill_that_lets_the_paid_command_run_without_asking_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(ALLOWED_LINE, f"allowed-tools: Bash(willitharness audit *) Bash(willitharness {PAID_COMMAND} *)\n")})
    assert len(errors) == 1 and "allowed-tools" in errors[0], f"got {errors}"


def test_a_skill_without_a_tool_list_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(ALLOWED_LINE, "")})
    assert len(errors) == 1 and "lacks allowed-tools" in errors[0], f"got {errors}"


def test_a_skill_that_removes_no_write_tool_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(DISALLOWED_LINE, "")})
    assert len(errors) == 1 and "disallowed-tools" in errors[0], f"got {errors}"


def test_a_skill_that_keeps_one_write_tool_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("Edit Write NotebookEdit", "Edit Write")})
    assert len(errors) == 1 and "NotebookEdit" in errors[0], f"got {errors}"


def test_a_comma_separated_tool_list_passes(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("Edit Write NotebookEdit", "Edit, Write, NotebookEdit")})
    assert errors == [], f"the docs accept a comma-separated list, got {errors}"


def test_a_missing_plugin_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {MANIFEST: None})
    assert len(errors) == 1 and "missing" in errors[0], f"got {errors}"


def test_the_plugin_check_is_part_of_the_repository_checks():
    missing = [name for name in plugin_checks.CHECKS if name not in repo_checks.CHECKS]
    assert missing == [], f"repo_checks.CHECKS must run {missing}"


@pytest.mark.parametrize("rules", BAD_ALLOWED_TOOLS)
def test_an_allowed_tools_field_other_than_the_audit_rule_is_reported(tmp_path, rules):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(ALLOWED_LINE, f"allowed-tools: {rules}\n")})
    assert len(errors) == 1 and "allowed-tools" in errors[0], f"got {errors}"


@pytest.mark.parametrize("name", sorted(HIDDEN_COMMANDS))
def test_a_command_named_in_any_form_is_reported(tmp_path, name):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + HIDDEN_COMMANDS[name]})
    assert len(errors) == 1 and any(command in errors[0] for command in ("build-plan", "run", "abort")), f"{name}: got {errors}"


@pytest.mark.parametrize("line", ["Then run `uv run willitharness audit DIR`.\n", "Then run `python -m willitharness audit DIR`.\n", f"Then run `./willitharness {PAID_COMMAND} DIR`.\n", "Then run willitharness audit.\n", f"Then run `willitharness {PAID_COMMAND}`.\n"])
def test_the_audit_and_the_paid_command_pass_in_any_form(tmp_path, line):
    assert plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + line}) == [], "the two allowed commands are named in any form"


@pytest.mark.parametrize("field", ["name", "version", "description"])
@pytest.mark.parametrize("value", [None, 0, False, [], {}, 1.5])
def test_a_manifest_field_that_is_not_text_is_reported(tmp_path, field, value):
    manifest = {"name": "n", "version": "1", "description": "d", field: value}
    errors = plugin_errors_for(tmp_path, {MANIFEST: json.dumps(manifest)})
    assert len(errors) == 1 and field in errors[0], f"got {errors}"


@pytest.mark.parametrize("name", sorted(HIDDEN_LONG_SENTENCES))
def test_a_long_sentence_hidden_in_the_body_is_reported(tmp_path, name):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + HIDDEN_LONG_SENTENCES[name]})
    assert len(errors) == 1 and "22 words" in errors[0], f"{name}: got {errors}"


def test_a_long_sentence_in_the_description_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace("Audit the rules of a repository.", " ".join(GREEK) + ".")})
    assert len(errors) == 1 and "22 words" in errors[0], f"got {errors}"


def test_short_lines_stay_separate_units(tmp_path):
    bullets = "".join(f"- {' '.join(GREEK[:12])}\n" for _ in range(2))
    fence = "```\n" + " ".join(GREEK[:12]) + "\n" + " ".join(GREEK[:12]) + "\n```\n"
    table = "| " + " | ".join(GREEK[:6]) + " |\n| " + " | ".join(GREEK[:6]) + " |\n"
    comment = "<!-- " + " ".join(GREEK[:12]) + " -->\n<!-- " + " ".join(GREEK[:12]) + " -->\n"
    spaced = " ".join(GREEK[:8]) + " \u2014 " + " ".join(GREEK[8:16]) + ".\n"
    wrapped = "One short sentence.\nAnother short sentence.\n"
    numbered = "1) " + " ".join(GREEK[:12]) + "\n2) " + " ".join(GREEK[:12]) + "\n"
    heading = "# " + " ".join(GREEK[:12]) + "\n## " + " ".join(GREEK[:12]) + "\n"
    quote = "> " + " ".join(GREEK[:12]) + "\n> " + " ".join(GREEK[:12]) + "\n"
    units = {"bullets": bullets, "fence": fence, "table": table, "comment": comment, "spaced dash": spaced, "wrapped": wrapped, "numbered": numbered, "heading": heading, "quote": quote}
    for name, text in units.items():
        assert plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL + text}) == [], f"{name} must keep passing"


def test_a_skill_without_the_accept_sentence_is_reported(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(ACCEPT_LINE, "")})
    assert len(errors) == 1 and plugin_checks.ACCEPT_SENTENCE in errors[0], f"got {errors}"


def test_a_report_phrase_inside_a_longer_sentence_does_not_count(tmp_path):
    errors = plugin_errors_for(tmp_path, {SKILL: GOOD_SKILL.replace(REPORT_LINE, "Never Show the whole report to the user.\n")})
    assert len(errors) == 1 and "Show the whole report" in errors[0], f"got {errors}"


def test_a_yaml_list_of_tools_passes(tmp_path):
    skill = GOOD_SKILL.replace(ALLOWED_LINE + DISALLOWED_LINE, LISTED_TOOLS)
    assert plugin_errors_for(tmp_path, {SKILL: skill}) == [], "the docs accept a YAML list for both fields"


def test_a_yaml_list_that_keeps_a_write_tool_is_reported(tmp_path):
    skill = GOOD_SKILL.replace(ALLOWED_LINE + DISALLOWED_LINE, LISTED_TOOLS.replace("  - NotebookEdit\n", ""))
    errors = plugin_errors_for(tmp_path, {SKILL: skill})
    assert len(errors) == 1 and "NotebookEdit" in errors[0], f"got {errors}"
