import json
import re
from itertools import product
from pathlib import Path

import pytest
from audit_fixtures import AUDIT_FIXTURES, copy_audit_fixture, file_hashes_of
from cli_runner import run_cli
from files import write_tree
from pytest_bdd import given, parsers, scenarios, then, when
from spawn_trap import traps_installed
from transcripts import SECRET, plugin_note_line, skill_call, stamp, write_session

from willitharness.audit import build_audit
from willitharness.recommend import FREE_LABEL, Recommendation, Usage, recommend
from willitharness.usage import encoded_folder_name
from willitharness.vocabulary import ArmVerdict

scenarios("../../features/audit.feature")

pytestmark = pytest.mark.usefixtures("empty_home")

REPO_NAME = "repo"
OTHER_PROJECT = "-elsewhere-other"
FIXTURE_NAMES = sorted(path.name for path in AUDIT_FIXTURES.iterdir() if path.is_dir())
EXIT_OK = 0
NOT_TESTED = "NotTested"
BACKED_WORD = "ScriptBacked"
DUPLICATE_WORD = "Duplicate"
UNESCAPED_BAR = re.compile(r"(?<!\\)\|")
PROSE_LINE = re.compile(r"^- (?P<path>\S+): (?P<kind>\w+), (?P<loads>always loaded|on demand), (?P<chars>\d+) characters, (?P<tenths>\d+)\.(?P<frac>\d)%$", re.MULTILINE)
PROSE_TOTAL = re.compile(r"^Always loaded: (\d+) characters, .*\nOn demand: (\d+) characters, .*\nTotal: (\d+) characters in (\d+) files\.$", re.MULTILINE)
SHARE_SCALE = 1000
TRAP_NOTE = "the trap fired on a process or a connection"
OUTPUT_OPTION = "--output"
OUTPUT_FILE = "report.md"
OUTSIDE_FOLDER = "out"
MOD_KIND = "mod module"
FILE_LIST_SEPARATOR = ", "
USAGE_SECTION = "## Usage"
OTHER_AGENTS_HEADING = "## Files of other agents (not audited)"
NEXT_SECTION = "\n## "


@pytest.fixture
def folder(tmp_path):
    return tmp_path / REPO_NAME


def audit_homes_of(home):
    return (home / ".claude" / "projects",)


@given("an empty home")
def an_empty_home(empty_home):
    assert empty_home.is_dir(), f"the home {empty_home} does not exist"


@given(parsers.parse('a copy of the audit fixture "{name}"'))
def copy_of_fixture(world, tmp_path, folder, name):
    copy_audit_fixture(tmp_path, name)
    (tmp_path / name).rename(folder)
    world["texts"] = {}


@given(parsers.parse('the folder has the file "{path}" with the text "{text}"'))
def folder_has_file(world, folder, path, text):
    write_tree(folder, {path: text})
    world.setdefault("texts", {})[path] = text


@given(parsers.parse('the folder above holds the file "{path}" with the text "{text}"'))
def folder_above_holds_file(world, tmp_path, path, text):
    write_tree(tmp_path, {path: text})
    world["above"] = (path, text)


@given(parsers.parse('the folder has a link "{path}" to a file outside the folder with the text "{text}"'))
def folder_has_link_to_outside_file(tmp_path, folder, path, text):
    target = tmp_path / OUTSIDE_FOLDER / "target.md"
    write_tree(tmp_path, {f"{OUTSIDE_FOLDER}/target.md": text})
    (folder / path).symlink_to(target)
    assert (folder / path).is_symlink(), f"the link {path} was not made"
    assert target.read_text() == text, f"the target {target} lost its text"


@given(parsers.parse('the hook script "{path}" would write the marker "{marker}" if it ran'))
def hook_script_writes_marker(tmp_path, folder, path, marker):
    (folder / path).write_text(f"require('fs').writeFileSync('{tmp_path / marker}', 'ran');\n")
    assert (folder / path).is_file(), f"the script {path} was not written"


def session_lines_of(world, project, session):
    return world.setdefault("sessions", {}).setdefault((project, session), [])


def write_sessions(world, empty_home):
    for (project, session), lines in world["sessions"].items():
        write_session(empty_home, project, session, lines)


@given(parsers.parse('a session "{session}" of the audited folder calls the skill "{skill}" on day {day:d}'))
def audited_session_calls_skill(world, folder, session, skill, day):
    session_lines_of(world, encoded_folder_name(folder.resolve()), session).append(skill_call(f"toolu_{session}_{day}", skill, day))


@given(parsers.parse('a session "{session}" of another project calls the skill "{skill}" on day {day:d}'))
def other_session_calls_skill(world, session, skill, day):
    session_lines_of(world, OTHER_PROJECT, session).append(skill_call(f"toolu_{session}_{day}", skill, day))


@given(parsers.parse('a session "{session}" of the temp folder "{path}" calls the skill "{skill}" on day {day:d}'))
def temp_session_calls_skill(world, session, path, skill, day):
    session_lines_of(world, encoded_folder_name(Path(path)), session).append(skill_call(f"toolu_{session}_{day}", skill, day))


@given(parsers.parse('the folder has the plugin manifest of the plugin "{name}"'))
def folder_has_plugin_manifest(folder, name):
    write_tree(folder, {"plugin/.claude-plugin/plugin.json": json.dumps({"name": name})})
    assert (folder / "plugin" / ".claude-plugin" / "plugin.json").is_file(), f"the manifest of {name} was not written"


@given(parsers.parse('the settings of the home turn off the plugin "{key}"'))
def home_settings_turn_off_plugin(empty_home, key):
    (empty_home / ".claude").mkdir(parents=True, exist_ok=True)
    (empty_home / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {key: False}}))
    assert (empty_home / ".claude" / "settings.json").is_file(), f"the settings of {key} were not written"


@given(parsers.parse('the settings of the home turn on the plugin "{key}"'))
def home_settings_turn_on_plugin(empty_home, key):
    (empty_home / ".claude").mkdir(parents=True, exist_ok=True)
    (empty_home / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {key: True}}))
    assert (empty_home / ".claude" / "settings.json").is_file(), f"the settings of {key} were not written"


@given(parsers.parse('a session "{session}" of the audited folder holds the plugin note "{row_id}" of the plugin "{plugin}" on day {day:d}'))
def audited_session_holds_note(world, folder, session, row_id, plugin, day):
    session_lines_of(world, encoded_folder_name(folder.resolve()), session).append(plugin_note_line(row_id, plugin, day))


@given(parsers.parse('a session "{session}" of another project holds the plugin note "{row_id}" of the plugin "{plugin}" on day {day:d}'))
def other_session_holds_note(world, session, row_id, plugin, day):
    session_lines_of(world, OTHER_PROJECT, session).append(plugin_note_line(row_id, plugin, day))


@given(parsers.parse('the session "{session}" of the audited folder also holds the line "{line}"'))
def audited_session_holds_line(world, folder, session, line):
    session_lines_of(world, encoded_folder_name(folder.resolve()), session).append(line)


@given(parsers.parse('a component with usage "{usage}", backing "{backing}", duplicate "{duplicate}" and evidence "{evidence}"'))
def component_inputs(world, usage, backing, duplicate, evidence):
    world["inputs"] = (Usage(usage), backing == BACKED_WORD, duplicate == DUPLICATE_WORD, None if evidence == NOT_TESTED else ArmVerdict(evidence))
    world["result"] = recommend(*world["inputs"])


def audit_report(world, folder, empty_home, ceiling=None):
    assert folder.is_dir(), f"the audited folder {folder} does not exist. Fix: add a file or a copy first."
    if "sessions" in world:
        write_sessions(world, empty_home)
    world["before"] = file_hashes_of(folder)
    world["report"] = build_audit(folder.resolve(), ceiling=(ceiling or folder).resolve(), homes=audit_homes_of(empty_home))
    assert world["report"].startswith("# willitharness audit"), f"the report has no title: {world['report'][:40]!r}"
    return world["report"]


@when("I audit the folder")
def audit_the_folder(world, folder, empty_home):
    audit_report(world, folder, empty_home)


@when("I audit the folder with the folder above as the ceiling")
def audit_with_ceiling(world, tmp_path, folder, empty_home):
    audit_report(world, folder, empty_home, ceiling=tmp_path)


@when("I audit every fixture folder with a trap on processes and connections")
def audit_fixtures_with_trap(world, tmp_path, empty_home):
    with traps_installed() as fired:
        for name in FIXTURE_NAMES:
            copy = copy_audit_fixture(tmp_path / name, name)
            build_audit(copy.resolve(), ceiling=copy.resolve(), homes=audit_homes_of(empty_home))
    world["fired"] = list(fired)


@when(parsers.parse('I run the command "{word}" on the folder'))
def run_command_on_folder(world, capsys, folder, word):
    world["before"] = file_hashes_of(folder)
    code, out, err = run_cli(capsys, [word, str(folder)])
    world.update(exit_code=code, message=err, out=out)


@when(parsers.parse('I audit the folder with the output file "{path}" inside it'))
def audit_with_output_inside(world, capsys, folder, path):
    world["before"] = file_hashes_of(folder)
    code, out, err = run_cli(capsys, ["audit", str(folder), OUTPUT_OPTION, str(folder / path)])
    world.update(exit_code=code, message=err, out=out)


@when("I audit the folder with an output file outside it")
def audit_with_output_outside(world, tmp_path, capsys, folder):
    world["output"] = tmp_path / OUTSIDE_FOLDER / OUTPUT_FILE
    code, out, err = run_cli(capsys, ["audit", str(folder), OUTPUT_OPTION, str(world["output"])])
    world.update(exit_code=code, message=err, out=out)


@when("I ask for the recommendation of every input twice")
def ask_every_input_twice(world):
    inputs = list(product(Usage, (True, False), (True, False), (None, *ArmVerdict)))
    world["inputs_all"] = inputs
    world["answers"] = [[recommend(*item) for item in inputs] for _ in range(2)]


def cells_of(line):
    return [cell.strip() for cell in UNESCAPED_BAR.split(line.strip("|"))]


def audit_section_of(report, heading):
    assert heading in report, f"the report has no {heading!r} section: {report!r}"
    return report.split(heading, 1)[1].split(NEXT_SECTION, 1)[0]


def audit_component_rows(report):
    return [cells_of(line) for line in audit_section_of(report, "## Components").splitlines() if line.startswith("| ") and "|---" not in line and " Kind " not in line]


def audit_usage_row(report, name):
    rows = [cells_of(line) for line in audit_section_of(report, USAGE_SECTION).splitlines() if line.startswith("| ") and f"| {name} |" in line]
    assert len(rows) == 1, f"expected one usage row for {name}, got {rows}"
    return rows[0]


def audit_proposed_section(report):
    return report.split("## Proposed changes")[1].split("## Prose")[0]


def prose_section(report):
    return report.split("## Prose")[1].split("## Limits")[0]


@then(parsers.parse('the components table lists the path "{path}"'))
def components_list_path(world, path):
    paths = [row[1] for row in audit_component_rows(world["report"])]
    assert path in paths, f"{path} is not among the listed paths {paths}"


@then(parsers.parse('the section of other agents lists "{agent}" "{path}" with the size of its file text'))
def other_agents_list_file(world, folder, agent, path):
    section = audit_section_of(world["report"], OTHER_AGENTS_HEADING)
    rows = [cells_of(line) for line in section.splitlines() if line.startswith("| ") and f"| {path} |" in line]
    assert rows == [[agent, path, str(len((folder / path).read_text(encoding="utf-8"))), ""]], f"wrong row for {path} in {section!r}: {rows}"


@then(parsers.parse('the components table lists no path with "{part}"'))
def components_list_no_path_with(world, part):
    found = [row for row in audit_component_rows(world["report"]) if part in row[1]]
    assert not found, f"a path with {part!r} is listed: {found}"


@then(parsers.parse('the component "{path}" has the size of its file text'))
def component_has_file_size(world, folder, path):
    rows = [row for row in audit_component_rows(world["report"]) if row[1] == path]
    assert [row[3] for row in rows] == [str(len((folder / path).read_text()))], f"wrong size for {path}: {rows}"


@then(parsers.parse('the hook "{name}" has the size of the command of "{hooks}" plus the script "{script}"'))
def hook_has_command_plus_script_size(world, folder, name, hooks, script):
    event = name.split()[0]
    command = json.loads((folder / hooks).read_text())["hooks"][event][0]["hooks"][0]["command"]
    rows = [row for row in audit_component_rows(world["report"]) if row[0] == "hook" and row[2] == name]
    assert [row[3] for row in rows] == [str(len(command) + len((folder / script).read_text()))], f"wrong size for {name}: {rows}"


@then(parsers.parse('the components table marks "{path}" as "{note}" with the size of its file text'))
def components_mark_path(world, folder, path, note):
    rows = [row for row in audit_component_rows(world["report"]) if row[1] == path]
    assert [(row[3], row[5]) for row in rows] == [(str(len((folder / path).read_text())), note)], f"wrong row for {path}: {rows}"


@then(parsers.parse('the components table lists "{kind}" "{name}" with the size of its file text'))
def components_list_kind_with_size(world, folder, kind, name):
    rows = [row for row in audit_component_rows(world["report"]) if row[0] == kind and row[2] == name]
    assert len(rows) == 1, f"expected one {kind} row named {name}, got {rows}"
    assert rows[0][3] == str(len((folder / rows[0][1]).read_text())), f"wrong size for {name}: {rows}"


@then(parsers.parse('the components table lists "{kind}" "{name}" with no size and a note that ECC is predicted not to load it'))
def components_list_kind_with_link_note(world, kind, name):
    rows = [row for row in audit_component_rows(world["report"]) if row[0] == kind and row[2] == name]
    assert len(rows) == 1, f"expected one {kind} row named {name}, got {rows}"
    assert rows[0][3] == "" and "predicted, not verified" in rows[0][5] and "ECC" in rows[0][5], f"wrong link row for {name}: {rows}"


def audit_mod_row(report, path, number):
    rows = [row for row in audit_component_rows(report) if row[0] == MOD_KIND and row[1] == path]
    assert len(rows) >= number, f"expected mod row {number} of {path}, got {rows}"
    return rows[number - 1]


def characters_of_files(folder, files):
    return sum(len((folder / name).read_text()) for name in files.split(FILE_LIST_SEPARATOR))


@then(parsers.parse('the mod row {number:d} of "{path}" is "{name}" with the size of the files "{files}" and the note "{note}"'))
def mod_row_has_size_of_files(world, folder, number, path, name, files, note):
    row = audit_mod_row(world["report"], path, number)
    assert [row[2], row[3], row[5]] == [name, str(characters_of_files(folder, files)), note], f"wrong mod row {number} of {path}: {row}"


@then(parsers.parse('the mod row {number:d} of "{path}" is "{name}" with size 0 and the note "{note}"'))
def mod_row_has_size_zero(world, number, path, name, note):
    row = audit_mod_row(world["report"], path, number)
    assert [row[2], row[3], row[5]] == [name, "0", note], f"wrong mod row {number} of {path}: {row}"


@then(parsers.parse('the mod row {number:d} of "{path}" is "{name}" with no size and the note "{note}"'))
def mod_row_has_no_size(world, number, path, name, note):
    row = audit_mod_row(world["report"], path, number)
    assert [row[2], row[3], row[5]] == [name, "", note], f"wrong mod row {number} of {path}: {row}"


@then(parsers.parse('the components table lists "{kind}" "{name}" with the size of the hook command "{command}"'))
def components_list_hook_with_command_size(world, kind, name, command):
    rows = [row for row in audit_component_rows(world["report"]) if row[0] == kind and row[2] == name]
    assert [row[3] for row in rows] == [str(len(command))], f"wrong size for {kind} {name}: {rows}"


@given(parsers.parse('the folder has a link "{path}" to the file "{target}" of the folder'))
def folder_has_link_to_inner_file(folder, path, target):
    (folder / path).symlink_to(folder / target)
    assert (folder / path).read_text() == (folder / target).read_text(), f"the link {path} does not lead to {target}"


@then(parsers.parse('the marker "{marker}" does not exist'))
def marker_does_not_exist(tmp_path, marker):
    assert not (tmp_path / marker).exists(), f"the audit ran code of the folder: {tmp_path / marker} exists"


@then(parsers.parse('the usage row of "{name}" shows {calls:d} calls and {sessions:d} sessions from day {first:d} to day {last:d}'))
def usage_row_shows(world, name, calls, sessions, first, last):
    row = audit_usage_row(world["report"], name)
    assert row[2] == str(calls) and row[6] == str(sessions) and row[4] == stamp(first) and row[5] == stamp(last), f"wrong usage row for {name}: {row}"


@then(parsers.parse('the usage row of "{name}" says "{text}"'))
def usage_row_says(world, name, text):
    row = audit_usage_row(world["report"], name)
    assert text in row[-1], f"the usage row of {name} lacks {text!r}: {row}"


@then(parsers.parse('the usage row of "{name}" has the scope "{scope}"'))
def usage_row_has_scope(world, name, scope):
    row = audit_usage_row(world["report"], name)
    assert row[-2] == scope, f"the usage row of {name} has the scope {row[-2]!r}, expected {scope!r}: {row}"


@then(parsers.parse('the usage row of "{name}" does not say "{text}"'))
def usage_row_does_not_say(world, name, text):
    row = audit_usage_row(world["report"], name)
    assert text not in row[-1], f"the usage row of {name} says {text!r}: {row}"


@then(parsers.parse('the usage row of "{name}" shows no counts'))
def usage_row_shows_no_counts(world, name):
    row = audit_usage_row(world["report"], name)
    assert row[2:7] == [""] * 5, f"the usage row of {name} shows counts: {row}"


@then(parsers.parse('the recommendation row of "{path}" says "{text}"'))
def recommendation_row_says(world, path, text):
    rows = [cells_of(line) for line in world["report"].splitlines() if line.startswith("| ") and f"| {path} |" in line and "Recommendation" not in line]
    recommendations = [row for row in rows if row[2] == text]
    assert recommendations, f"no recommendation row of {path} says {text!r}: {rows}"


@then(parsers.parse('the report says "{text}"'))
def report_says(world, text):
    assert text in world["report"], f"the report lacks {text!r}: {world['report']!r}"


@then(parsers.parse('the report does not say "{text}"'))
def report_does_not_say(world, text):
    assert text.lower() not in world["report"].lower(), f"the report says {text!r}: {world['report']!r}"


@then("the report holds none of the private text of the sessions")
def report_holds_no_private_text(world):
    assert SECRET not in world["report"], f"the report holds the planted text {SECRET!r}"


@then(parsers.parse('the prose section lists "{path}" as "{kind}", "{loads}" with the size of its file text'))
def prose_lists_path(world, path, kind, loads):
    found = {line["path"]: (line["kind"], line["loads"], line["chars"]) for line in PROSE_LINE.finditer(prose_section(world["report"]))}
    assert found.get(path) == (kind, loads, str(len(world["texts"][path]))), f"wrong prose line for {path}: {found}"


@then("the shares of the prose sources add up to the total")
def shares_add_up(world):
    section = prose_section(world["report"])
    always, on_demand, total, count = map(int, PROSE_TOTAL.search(section).groups())
    lines = list(PROSE_LINE.finditer(section))
    assert always + on_demand == total == sum(int(line["chars"]) for line in lines) and count == len(lines), f"the totals do not add up: {section!r}"
    for line in lines:
        assert int(line["tenths"]) * 10 + int(line["frac"]) == int(line["chars"]) * SHARE_SCALE // total, f"wrong share in {line.string!r}"


@then("the prose section lists the file above on its own line")
def prose_lists_file_above(world, tmp_path):
    path, text = world["above"]
    assert f"{tmp_path.resolve()}/{path}: {len(text)} characters" in prose_section(world["report"]), f"the user-level file is missing: {prose_section(world['report'])!r}"


@then("the prose total counts only the files of the audited folder")
def prose_total_counts_folder_only(world):
    expected = sum(len(text) for text in world["texts"].values())
    assert f"Total: {expected} characters in {len(world['texts'])} files." in prose_section(world["report"]), f"the total holds a user-level file: {prose_section(world['report'])!r}"


@then(parsers.parse('the proposed changes say "{text}"'))
def proposed_say(world, text):
    assert text in audit_proposed_section(world["report"]), f"the proposed changes lack {text!r}: {audit_proposed_section(world['report'])!r}"


@then("the proposed changes hold no diff")
def proposed_hold_no_diff(world):
    section = audit_proposed_section(world["report"])
    assert "### Edit" not in section and "```diff" not in section, f"the proposed changes hold a rewrite: {section!r}"


@then(parsers.parse('the recommendation is "{value}"'))
def recommendation_is(world, value):
    assert world["result"].value is Recommendation(value), f"{world['inputs']} gave {world['result']}, not {value}"


@then("the recommendation is marked as a free signal")
def recommendation_is_free_signal(world):
    assert world["result"].free_signal, f"{world['inputs']} gave {world['result']}. Fix: mark it {FREE_LABEL!r}."


@then("the recommendation is not marked as a free signal")
def recommendation_is_not_free_signal(world):
    assert not world["result"].free_signal, f"{world['inputs']} gave {world['result']}. Fix: a measurement is not a free signal."


@then("every input has one recommendation and both answers are equal")
def every_input_has_one_answer(world):
    first, second = world["answers"]
    assert len(first) == len(world["inputs_all"]) == len(Usage) * 2 * 2 * (len(ArmVerdict) + 1), f"the domain has {len(first)} answers"
    values = sorted({answer.value for answer in first + second})
    assert first == second and all(answer.value in Recommendation for answer in first), f"the answers differ ({first != second}) or one is no recommendation (values {values})"


@then("the folder has the same files and hashes as before")
def folder_is_unchanged(world, folder):
    assert file_hashes_of(folder) == world["before"], f"the folder {folder} changed"


@then("the trap never fired")
def trap_never_fired(world):
    assert world["fired"] == [], f"{TRAP_NOTE}: {world['fired']}"


@then("the command succeeds")
def command_succeeds(world):
    assert world["exit_code"] == EXIT_OK, f"expected exit code {EXIT_OK}, got {world['exit_code']}: {world['message']!r}"


@then("the output file holds the report that the command printed")
def output_file_holds_report(world):
    assert world["output"].read_text() == world["out"], "the output file differs from the printed report"
    assert world["out"].startswith("# willitharness audit"), f"the printed report has no title: {world['out'][:40]!r}"
