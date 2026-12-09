import ast
import re
from pathlib import Path

import trace_check

CONTRACT_FILE = Path("docs") / "contract.md"
BACKLOG_FILE = Path("docs") / "plan" / "07-task-backlog.md"
MILESTONES_FILE = Path("docs") / "plan" / "03-milestones-and-checkpoints.md"
ISSUES_FILE = Path("docs") / "plan" / "contract-issues.md"
CLI_FILE = Path("src") / "willitharness" / "cli.py"
MAKEFILE = Path("Makefile")
FEATURES_DIRECTORY = Path("features")
MUTANT_DIRECTORY = Path("scripts") / "gates" / "mutant_modules"
PACKAGE_DIRECTORY = Path("src") / "willitharness"
README_FILE = Path("README.md")
RUNTIME_PATHS = (".willitharness",)
RUNTIME_PATH_SOURCE = Path("src") / "willitharness" / "world.py"
DOCS_DIRECTORY = Path("docs")
FORMAL_DIRECTORY = Path("formal")
PLAN_DIRECTORY = DOCS_DIRECTORY / "plan"
HISTORICAL_DIRECTORY = DOCS_DIRECTORY / "research"
HISTORICAL_FILES = (DOCS_DIRECTORY / "contract-v0.1.md",)
HISTORICAL_REASON = "these files record the past (spike findings, the frozen v0.1 contract) and are not edited to match today"
SOURCE_FILES = (CONTRACT_FILE,)
PLANNED_MARKER = re.compile(r"not built \((T\d+)\)")
MALFORMED_MARKER = re.compile(r"not built(?! \(T\d+\))")
PLANNED_HEADING = re.compile(r"^#{2,3} ")
TASK_HEADING_ID = re.compile(r"^### (T\d+)\.", re.MULTILINE)
UNBUILT_HEADING_ID = re.compile(r"^### (T\d+)\..*not built \(\1\)", re.MULTILINE)
SOURCE_REASON = "the contract is the source of the facts, so it cannot be checked against them"
WORLD_PREFIX = "W"
TASK_HEADING = re.compile(r"^### T\d+\.", re.MULTILINE)
MILESTONE_HEADING = re.compile(r"^## M\d+\.", re.MULTILINE)
GATE_ROW = re.compile(r"^\| (G\d+\.\d+)( \(@live\))? \|", re.MULTILINE)
SCENARIO_LINE = re.compile(r"^\s*Scenario(?: Outline)?:", re.MULTILINE)
CONTRACT_VERSION = re.compile(r"^# .*\(v(\d+\.\d+)\)")
ISSUE_NUMBER = re.compile(r"CI-(\d+)")
ISSUE_TABLE_ROW = re.compile(r"^\| CI-(\d+) \|", re.MULTILINE)
MAKE_TARGET = re.compile(r"^([\w-]+):", re.MULTILINE)
CHECK_RECIPE = re.compile(r"^check:(.*)$", re.MULTILINE)
CHECK_TARGET = "check"
CHECK_PHRASES = {
    "test": "tests",
    "zanity": "zanity",
    "mutants": "mutation module",
    "trace": "trace gate",
    "repo": "repo checks",
    "simulate": "simulation",
    "replay": "trace replay",
}
CHECK_CLAIM = re.compile(r"`make check` runs the ([^.]*)\.")
ID_LIST = re.compile(r"Contract IDs covered \| (\d+) \(([^)]+)\)")
SIMPLE_STATEMENTS = (
    ("contract-version", re.compile(r"Contract: v(\d+\.\d+)"), "contract_version"),
    ("contract-version", re.compile(r"\(contract v(\d+\.\d+)\)"), "contract_version"),
    ("contract-version", re.compile(r"updated to v(\d+\.\d+)"), "contract_version"),
    ("contract-version", re.compile(r"Source of truth: `[^`]*contract\.md` \(v(\d+\.\d+)\)"), "contract_version"),
    ("id-count", re.compile(r"(\d+) (?:contract )?IDs\b"), "id_count"),
    ("task-count", re.compile(r"Backlog tasks \| (\d+)"), "task_count"),
    ("task-last", re.compile(r"\(T01 to T(\d+)\)"), "task_count"),
    ("feature-files", re.compile(r"Feature files \| (\d+)"), "feature_count"),
    ("scenarios", re.compile(r"Scenarios \| (\d+)"), "scenario_count"),
    ("milestones", re.compile(r"Milestones \| (\d+)"), "milestone_count"),
    ("gates", re.compile(r"Gates \| (\d+)"), "gate_count"),
    ("live-gates", re.compile(r"of which (\d+) are live"), "live_gate_count"),
    ("mutant-modules", re.compile(r"(\d+) (?:mutant|mutation) modules"), "mutant_module_count"),
    ("world-rules", re.compile(rf"{WORLD_PREFIX}1 to {WORLD_PREFIX}(\d+)"), "world_rule_count"),
    ("issue-last", re.compile(r"CI-01 to CI-(\d+), all resolved"), "issue_count"),
)
OPEN_ISSUE_STATEMENTS = (
    re.compile(r"CI-(\d+) \(open\)"),
    re.compile(r"open CI-(\d+)"),
    re.compile(r"open \(CI-(\d+)"),
)
NOT_YET_PHRASES = (
    re.compile(r"No code exists yet"),
    re.compile(r"No code is written"),
    re.compile(r"\(not created\)"),
    re.compile(r"Every gate here is a promise"),
    re.compile(r"\(future repo\)"),
)
COMMAND_STATEMENT = re.compile(r"`willitharness ([a-z][^`]*)`")
COMMAND_WORDS = re.compile(r"^[a-z][a-z-]*(?: check)?")
README_COMMANDS_HEADING = "## What works today"
HEADING_START = "## "
FLAG = re.compile(r"--[a-z][a-z-]*")
MAKE_STATEMENT = re.compile(r"(?:`|^)make ([a-z][\w-]*)", re.MULTILINE)
COMMAND_PATH = re.compile(r"\b(?:pytest|python3?|bash|sh) (?:-[\w]+ )*((?:tests|scripts|src|fixtures|formal|features)/[\w/.*-]+)")
MODULE_COMMAND = re.compile(r"python3? -m (willitharness(?:\.\w+)*)")
FILE_REFERENCE = re.compile(r"`([\w.][\w.-]*(?:/[\w.*-]+)+\.(?:md|py|sh|json|feature|toml|yml|lean|tla))(?=[ `])")
PATH_SPAN = re.compile(r"`([^`\s]+)`")
NOT_A_PATH = re.compile(r"[<*$={}|:]|--|^/")
KNOWN_FILE_SUFFIX = re.compile(r"\.(?:md|py|sh|json|feature|toml|yml|lean|tla)$")
RUNTIME_REFERENCE = re.compile(r"`(?:rm -r )?(" + "|".join(re.escape(path) for path in RUNTIME_PATHS) + r")(?:/[\w<>.-]+)*/?`")
USAGE_SEPARATOR = " | "
USAGE_PREFIX = "usage: "
PROGRAM = "willitharness "
PLACEHOLDER_STARTS = ("<", "-", "[")


def matches_with_lines(text, pattern):
    assert isinstance(text, str), f"matches_with_lines needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert hasattr(pattern, "finditer"), f"matches_with_lines needs a compiled pattern, got {pattern!r}. Fix: compile it."
    return [(text.count("\n", 0, found.start()) + 1, found) for found in pattern.finditer(text)]


def usage_text(cli_source):
    assert "USAGE" in cli_source, f"{CLI_FILE} has no USAGE. Rule: the CLI usage text is the source of the documented commands. Fix: restore the USAGE constant."
    for node in ast.parse(cli_source).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "USAGE" for target in node.targets):
            usage = ast.literal_eval(node.value)
            assert isinstance(usage, str), f"USAGE in {CLI_FILE} must be a string literal, got {usage!r}. Fix: restore the literal."
            return usage
    raise AssertionError(f"{CLI_FILE} assigns no USAGE constant. Rule: the CLI usage text is a literal string. Fix: restore it.")


def command_name(words):
    assert isinstance(words, str), f"command_name needs text, got {type(words).__name__}. Fix: pass the text after the program name."
    matched = COMMAND_WORDS.match(words)
    name = matched.group(0) if matched else ""
    assert words.startswith(name), f"command name {name!r} must open {words!r}. Fix: correct COMMAND_WORDS."
    return name


def usage_commands(usage):
    assert usage.startswith(USAGE_PREFIX), f"the usage text starts with {USAGE_PREFIX!r}, got {usage[:20]!r}. Fix: restore the prefix."
    segments = usage[len(USAGE_PREFIX):].split(USAGE_SEPARATOR)
    commands = {}
    for segment in segments:
        assert segment.startswith(PROGRAM), f"usage segment {segment[:30]!r} does not start with {PROGRAM!r}. Fix: restore the usage format."
        body = segment[len(PROGRAM):]
        commands[command_name(body)] = set(FLAG.findall(body))
    return commands


def contract_facts(contract_text):
    assert isinstance(contract_text, str), f"contract_facts needs text, got {type(contract_text).__name__}. Fix: pass the contract."
    version = CONTRACT_VERSION.match(contract_text.splitlines()[0])
    assert version, f"the first line of {CONTRACT_FILE} has no (vN.N) version. Rule: the title carries the version. Fix: restore it."
    identifiers = set(trace_check.required_places(contract_text))
    world_numbers = [int(name[len(WORLD_PREFIX):]) for name in identifiers if re.fullmatch(rf"{WORLD_PREFIX}\d+", name)]
    return {
        "contract_version": version.group(1),
        "id_count": len(identifiers),
        "ids": identifiers,
        "world_rule_count": max(world_numbers),
        "resolved_issues": {int(number) for number in ISSUE_NUMBER.findall(contract_text)},
    }


def count_facts(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    backlog = (root / BACKLOG_FILE).read_text()
    gates = GATE_ROW.findall((root / MILESTONES_FILE).read_text())
    features = sorted((root / FEATURES_DIRECTORY).glob("*.feature"))
    issue_rows = ISSUE_TABLE_ROW.findall((root / ISSUES_FILE).read_text())
    counts = {
        "task_count": len(TASK_HEADING.findall(backlog)),
        "milestone_count": len(MILESTONE_HEADING.findall(backlog)),
        "gate_count": len(gates),
        "live_gate_count": sum(1 for _, live in gates if live),
        "feature_count": len(features),
        "scenario_count": sum(len(SCENARIO_LINE.findall(path.read_text())) for path in features),
        "mutant_module_count": len(list((root / MUTANT_DIRECTORY).glob("*.py"))),
        "issue_count": max(int(number) for number in issue_rows),
    }
    assert counts["task_count"] > 0, f"{BACKLOG_FILE} holds no task headings. Rule: the task count comes from the '### Tn.' headings. Fix: restore them."
    return counts


def tool_facts(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    makefile = (root / MAKEFILE).read_text()
    recipe = CHECK_RECIPE.search(makefile)
    assert recipe, f"{MAKEFILE} has no {CHECK_TARGET} target. Rule: make check is the entry gate. Fix: restore it."
    return {
        "make_targets": set(MAKE_TARGET.findall(makefile)),
        "check_dependencies": recipe.group(1).split(),
        "commands": usage_commands(usage_text((root / CLI_FILE).read_text())),
        "has_code": any((root / PACKAGE_DIRECTORY).glob("*.py")),
        "task_ids": set(TASK_HEADING_ID.findall((root / BACKLOG_FILE).read_text())),
        "unbuilt_task_ids": set(UNBUILT_HEADING_ID.findall((root / BACKLOG_FILE).read_text())),
    }


def read_facts(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    facts = {**contract_facts((root / CONTRACT_FILE).read_text()), **count_facts(root), **tool_facts(root)}
    assert facts["id_count"] > 0, f"{CONTRACT_FILE} lists no contract IDs. Rule: the ID count comes from the traceability table. Fix: restore the table."
    return facts


def checked_documents(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert HISTORICAL_REASON and SOURCE_REASON, "the exemptions must say why. Fix: restore the reasons."
    paths = [README_FILE, *sorted(path.relative_to(root) for folder in (DOCS_DIRECTORY, FORMAL_DIRECTORY) for path in (root / folder).rglob("*.md"))]
    skipped = (*HISTORICAL_FILES, *SOURCE_FILES)
    return [
        path for path in paths
        if path not in skipped and HISTORICAL_DIRECTORY not in path.parents
    ]


def simple_errors(path, text, facts):
    assert isinstance(text, str), f"simple_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "contract_version" in facts, f"facts lack the contract version, got {sorted(facts)}. Fix: pass read_facts output."
    errors = []
    for name, pattern, key in SIMPLE_STATEMENTS:
        stated = str(facts[key])
        for line, found in matches_with_lines(text, pattern):
            if found.group(1) != stated:
                errors.append(f"{path}:{line} says {found.group(0)!r} but the source says {key} = {facts[key]}. Rule: a stated {name} equals its source. Fix: correct the number or delete the statement.")
    return errors


def id_list_errors(path, text, facts):
    assert isinstance(text, str), f"id_list_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "ids" in facts, f"facts lack the contract IDs, got {sorted(facts)}. Fix: pass read_facts output."
    errors = []
    for line, found in matches_with_lines(text, ID_LIST):
        listed = set(trace_check.expand_group(found.group(2)))
        if listed != facts["ids"]:
            gap = sorted(facts["ids"] ^ listed)
            errors.append(f"{path}:{line} lists IDs that differ from the contract by {gap}. Rule: a list of all contract IDs equals the contract. Fix: regenerate the list.")
    return errors


def open_issue_errors(path, text, facts):
    assert isinstance(text, str), f"open_issue_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "resolved_issues" in facts, f"facts lack the resolved issues, got {sorted(facts)}. Fix: pass read_facts output."
    errors = []
    for pattern in OPEN_ISSUE_STATEMENTS:
        for line, found in matches_with_lines(text, pattern):
            if int(found.group(1)) in facts["resolved_issues"]:
                errors.append(f"{path}:{line} calls CI-{found.group(1)} open, but the contract resolves it. Rule: an issue the contract resolves is not open. Fix: say it is resolved.")
    return errors


def not_yet_errors(path, text, facts):
    assert isinstance(text, str), f"not_yet_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "has_code" in facts, f"facts lack has_code, got {sorted(facts)}. Fix: pass read_facts output."
    if not facts["has_code"]:
        return []
    return [
        f"{path}:{line} says {found.group(0)!r} but {PACKAGE_DIRECTORY} holds code. Rule: no document says the code is missing while it exists. Fix: delete the statement."
        for pattern in NOT_YET_PHRASES
        for line, found in matches_with_lines(text, pattern)
    ]


def command_errors(path, text, facts):
    assert isinstance(text, str), f"command_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "commands" in facts, f"facts lack the commands, got {sorted(facts)}. Fix: pass read_facts output."
    errors = []
    for line, found in matches_with_lines(text, COMMAND_STATEMENT):
        statement = found.group(1)
        name = command_name(statement)
        known = facts["commands"].get(name)
        if known is None:
            errors.append(f"{path}:{line} documents `willitharness {name}`, which USAGE in {CLI_FILE} does not list. Rule: a documented command exists. Fix: delete the statement or build the command.")
            continue
        unknown = sorted(set(FLAG.findall(statement)) - known)
        if unknown:
            errors.append(f"{path}:{line} documents flags {unknown} for `willitharness {name}`, which USAGE does not list. Rule: a documented flag exists. Fix: correct the flags.")
    return errors


def readme_table_commands(text):
    assert isinstance(text, str), f"readme_table_commands needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert README_COMMANDS_HEADING in text, f"{README_FILE} has no {README_COMMANDS_HEADING!r} section. Rule: the README lists every command there. Fix: restore the section."
    section = text.split(README_COMMANDS_HEADING, 1)[1].split("\n" + HEADING_START, 1)[0]
    return {command_name(found.group(1)) for found in COMMAND_STATEMENT.finditer(section)}


def readme_command_errors(path, text, facts):
    assert isinstance(text, str), f"readme_command_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "commands" in facts, f"facts lack the commands, got {sorted(facts)}. Fix: pass read_facts output."
    listed = readme_table_commands(text)
    return [
        f"{path} has no row for `willitharness {name}`, which USAGE in {CLI_FILE} lists. Rule: the table {README_COMMANDS_HEADING!r} holds every command. Fix: add the row."
        for name in sorted(set(facts["commands"]) - listed)
    ]


def make_errors(path, text, facts):
    assert isinstance(text, str), f"make_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "make_targets" in facts, f"facts lack the make targets, got {sorted(facts)}. Fix: pass read_facts output."
    named = [(line, found.group(1)) for line, found in matches_with_lines(text, MAKE_STATEMENT)]
    errors = [
        f"{path}:{line} names `make {target}`, which the {MAKEFILE} does not define. Rule: a documented target exists. Fix: correct the name."
        for line, target in named
        if target not in facts["make_targets"]
    ]
    unnamed = [target for target in facts["check_dependencies"] if target not in CHECK_PHRASES]
    assert not unnamed, f"{MAKEFILE} adds {unnamed} to {CHECK_TARGET} but CHECK_PHRASES has no phrase for them. Rule: every dependency has a documented phrase. Fix: add the phrase."
    for line, found in matches_with_lines(text, CHECK_CLAIM):
        missing = [target for target in facts["check_dependencies"] if CHECK_PHRASES[target] not in found.group(1)]
        if missing:
            errors.append(f"{path}:{line} says what `make {CHECK_TARGET}` runs but leaves out {missing}. Rule: the sentence names every dependency of the target. Fix: name them or delete the sentence.")
    return errors


def reference_errors(path, text, root):
    assert isinstance(text, str), f"reference_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = []
    found_references = [(line, found.group(1)) for pattern in (FILE_REFERENCE, COMMAND_PATH) for line, found in matches_with_lines(text, pattern)]
    for line, reference in found_references:
        beside = (root / path).parent / reference
        if "*" not in reference and not beside.exists() and not (root / reference).exists():
            errors.append(f"{path}:{line} points at {reference}, which does not exist. Rule: a referenced file exists. Fix: correct the path, or mark the row 'not built (Tnn)'.")
    for line, found in matches_with_lines(text, MODULE_COMMAND):
        module = found.group(1)
        module_file = root / PACKAGE_DIRECTORY.parent / Path(*module.split(".")).with_suffix(".py")
        package_main = root / PACKAGE_DIRECTORY.parent / Path(*module.split(".")) / "__main__.py"
        if not module_file.is_file() and not package_main.is_file():
            errors.append(f"{path}:{line} runs module {module}, which does not exist. Rule: a documented module exists. Fix: correct the name, or mark the row 'not built (Tnn)'.")
    return errors


def unsuffixed_path_claims(text):
    assert isinstance(text, str), f"unsuffixed_path_claims needs text, got {type(text).__name__}. Fix: pass the file contents."
    spans = [(line, found.group(1)) for line, found in matches_with_lines(text, PATH_SPAN)]
    claims = [
        (line, token)
        for line, token in spans
        if "/" in token and not NOT_A_PATH.search(token) and not KNOWN_FILE_SUFFIX.search(token)
    ]
    assert all("/" in token for _, token in claims), f"every claim holds a slash, got {claims}"
    return claims


def readme_path_errors(path, text, root):
    assert isinstance(text, str), f"readme_path_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = []
    for line, token in unsuffixed_path_claims(text):
        if token.split("/")[0] in RUNTIME_PATHS:
            continue
        names_a_repo_path = token.endswith("/") or (root / token.split("/")[0]).exists()
        if names_a_repo_path and not (root / token.rstrip("/")).exists():
            errors.append(f"{path}:{line} points at {token}, which does not exist. Rule: a directory or script the README names exists. Fix: correct the path or delete the claim.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def runtime_errors(path, text, root):
    assert isinstance(text, str), f"runtime_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    source_file = root / RUNTIME_PATH_SOURCE
    source = source_file.read_text() if source_file.is_file() else ""
    errors = []
    for line, found in matches_with_lines(text, RUNTIME_REFERENCE):
        folder = found.group(1)
        if f'"{folder}"' not in source:
            errors.append(f"{path}:{line} names the runtime folder {folder}, which {RUNTIME_PATH_SOURCE} does not define. Rule: a documented runtime path is the folder the code writes. Fix: correct the name.")
    return errors


def planned_lines(text):
    assert isinstance(text, str), f"planned_lines needs text, got {type(text).__name__}. Fix: pass the file contents."
    planned = {}
    section = None
    for number, line in enumerate(text.splitlines(), start=1):
        marker = PLANNED_MARKER.search(line)
        if PLANNED_HEADING.match(line):
            section = marker.group(1) if marker else None
        if marker or section:
            planned[number] = marker.group(1) if marker else section
    assert all(task.startswith("T") for task in planned.values()), f"planned task ids start with T, got {planned}"
    return planned


def planned_errors(path, text, facts):
    assert isinstance(text, str), f"planned_errors needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert "task_ids" in facts, f"facts lack the task ids, got {sorted(facts)}. Fix: pass read_facts output."
    malformed = [f"{path}:{line} says 'not built' without a task id. Rule: a planned row reads 'not built (Tnn)'. Fix: name the task." for line, _ in matches_with_lines(text, MALFORMED_MARKER)]
    unknown = [f"{path}:{line} marks a row not built for {task}, which the backlog does not hold. Rule: the marker names a real task. Fix: correct the id." for line, task in sorted(planned_lines(text).items()) if task not in facts["task_ids"] and PLANNED_MARKER.search(text.splitlines()[line - 1])]
    lines = text.splitlines()
    stale = [
        f"{path}:{line} marks a row not built for {task}, but the backlog entry of {task} has no 'not built ({task})' marker. Rule: a row stays marked only while its task is unbuilt. Fix: remove the marker, or mark the task in the backlog."
        for line, task in sorted(planned_lines(text).items())
        if PLANNED_MARKER.search(lines[line - 1]) and task in facts["task_ids"] and task not in facts["unbuilt_task_ids"]
    ]
    return malformed + unknown + stale


def text_without_planned(text):
    assert isinstance(text, str), f"text_without_planned needs text, got {type(text).__name__}. Fix: pass the file contents."
    planned = planned_lines(text)
    kept = ["" if number in planned else line for number, line in enumerate(text.splitlines(), start=1)]
    assert len(kept) == len(text.splitlines()), f"line numbers must survive, got {len(kept)} lines for {len(text.splitlines())}"
    return "\n".join(kept)


def docs_freshness_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    facts = read_facts(root)
    errors = []
    for path in checked_documents(root):
        text = (root / path).read_text()
        errors += simple_errors(path, text, facts)
        errors += id_list_errors(path, text, facts)
        errors += open_issue_errors(path, text, facts)
        errors += not_yet_errors(path, text, facts)
        shown = text_without_planned(text)
        errors += command_errors(path, shown, facts)
        errors += make_errors(path, shown, facts)
        errors += reference_errors(path, shown, root)
        if path == README_FILE:
            errors += readme_path_errors(path, shown, root)
            errors += readme_command_errors(path, text, facts)
        errors += runtime_errors(path, shown, root)
        errors += planned_errors(path, text, facts)
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors
