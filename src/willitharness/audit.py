import argparse
import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from willitharness.flags import parse_action
from willitharness.hook_code import guard_texts
from willitharness.inventory import inventory_lines
from willitharness.load_report import (
    AGENTS_FILES,
    LOADS,
    MASKED_LOADS,
    ON_DEMAND,
    RULE_PATHS_KEY,
    RULES_FOLDER,
    build_load_report,
    project_folder,
    InstructionScan,
    instruction_scan,
    masking_file,
    read_file,
    shown_path,
    split_skill,
)
from willitharness.other_agents import other_agent_sections
from willitharness.pipeline import Pipeline, Stage
from willitharness.pipeline_rules import OUTPUT, RULE_TEXT, PipelineRefused
from willitharness.prose_cost import pieces_of, prose_lines
from willitharness.recommend import recommendation_blocks
from willitharness.rule_class import COMMAND, ENFORCED, FORBIDS, NOT_TESTABLE, Classification, Rule, classify_rule, extract_rules, spans_of
from willitharness.usage import default_folders, read_folders, usage_lines

PREDICTION_LABEL = "predicted, not verified; a paid probe confirms it"
SHORT_LIMIT = 60
ELLIPSIS = "..."
SECTION_HEADINGS = ("## What loads", "## Components", "## Usage", "## Rules", "## Predictions", "## Proposed changes", "## Prose", "## Limits")
IMPORT_TARGET = "CLAUDE.md"
NEW_FILE_NAME = "/dev/null"
NONE_PROPOSED = "None. No change follows from the text of this folder alone."
NOT_APPLIED = "Nothing below is applied. The audit writes nothing to the folder."

NO_ENTRY_REQUIRES = "line {line}: the rule requires `{command}`. A guard blocks a command, and the rule names none to block."
NO_ENTRY_SHAPE = "line {line}: `{command}` is not one program with at most one option, so no entry derivable."

LIMITS = (
    "The free scan predicts. It does not measure.",
    "Loading is modelled on Claude Code. A paid probe confirms it.",
    "Paid tests are not run. They are a separate step.",
    "The class of a rule comes from its text. Only a behaviour test shows what an agent does.",
    "Hooks are not run. Hook code is read as text and never run.",
    "A hook guard is found when its command or the code it names mentions the command. Hook scripts follow imports one level.",
    "Mod modules follow relative imports to the end. They try the extensions .ts, .tsx, .js, .mjs and .cjs, then an index file.",
    "Not followed in a mod: dynamic import(), bare package names, path aliases and a .js specifier for a .ts file. A missing import, or one outside the folder, is skipped.",
    "Two hooks files count a shared file once each.",
    "Claude Code only is audited. Files of other agents are listed, not audited.",
    "A mod's code is not read by the guard check, so a rule that a mod enforces is not seen as guarded.",
    "Skills are counted, not read for rules.",
)


@dataclass(frozen=True)
class Source:
    path: Path
    text: str
    loads: str


@dataclass(frozen=True)
class Audited:
    rule: Rule
    loads: str
    verdict: Classification


def shortened(text):
    assert isinstance(text, str), f"shortened needs text, got {text!r}."
    cut = text if len(text) <= SHORT_LIMIT else text[: SHORT_LIMIT - len(ELLIPSIS)] + ELLIPSIS
    assert len(cut) <= SHORT_LIMIT, f"shortened returned {len(cut)} characters, over {SHORT_LIMIT}"
    return cut.replace("|", "\\|")


def unloaded_agents(root, scan):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    assert isinstance(scan, InstructionScan), f"unloaded_agents needs an InstructionScan, got {scan!r}. Fix: pass instruction_scan output."
    found = [Path(name) for name in AGENTS_FILES if (root / name).is_file() and Path(name) not in scan.texts]
    assert all(path not in scan.texts for path in found), f"unloaded_agents returned a loaded file: {found!r}"
    return found


def rule_files(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    found = []
    for path in sorted((root / RULES_FOLDER).rglob("*.md")):
        relative = path.relative_to(root)
        text = read_file(root, relative)
        found.append(Source(relative, text, ON_DEMAND if RULE_PATHS_KEY in split_skill(text)[0] else LOADS))
    assert all(source.loads in (LOADS, ON_DEMAND) for source in found), f"rule_files gave a bad load state: {found!r}"
    return found


def sources_of(root, scan):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    assert isinstance(scan, InstructionScan), f"sources_of needs an InstructionScan, got {scan!r}. Fix: pass instruction_scan output."
    loaded = [Source(path, text, LOADS) for path, text in sorted(scan.texts.items())]
    masked = [Source(path, read_file(root, path), MASKED_LOADS) for path in unloaded_agents(root, scan)]
    sources = [*loaded, *masked, *rule_files(root)]
    assert len(sources) >= len(scan.texts), f"sources_of lost a loaded file: {sources!r} for {sorted(scan.texts)!r}"
    return sources


def audited_rules(root, sources):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    assert all(isinstance(source, Source) for source in sources), f"audited_rules needs Sources, got {sources!r}. Fix: pass sources_of output."
    found = [
        Audited(rule, source.loads, classify_rule(rule.text, root))
        for source in sources
        for rule in extract_rules(source.path.as_posix(), source.text)
    ]
    assert all(item.verdict.reason for item in found), f"a rule has no reason: {found!r}. Rule: every class has a reason."
    return found


def rule_table(audited):
    assert isinstance(audited, list), f"rule_table needs a list, got {audited!r}."
    header = ["| Source | Rule | Loads (predicted) | Class | Reason |", "|---|---|---|---|---|"]
    rows = [f"| {item.rule.source}:{item.rule.line} | {shortened(item.rule.text)} | {item.loads} | {item.verdict.label} | {item.verdict.reason} |" for item in audited]
    counts = [sum(item.verdict.label == label for item in audited) for label in (ENFORCED, COMMAND, NOT_TESTABLE)]
    summary = f"{len(audited)} rules: {counts[0]} enforced by a script, {counts[1]} command rules, {counts[2]} not testable by behaviour."
    assert sum(counts) == len(audited), f"the classes {counts} do not cover {len(audited)} rules"
    return [*header, *rows, "", summary] if audited else ["No rules found in the loaded files."]


def prediction_lines(root, ceiling, sources):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    masker = masking_file(root, ceiling)
    lines = [f"Label: {PREDICTION_LABEL}.", "A rule loads when its file loads."]
    for source in sources:
        reason = f"not loaded (masked by {shown_path(root, masker)})" if source.loads == MASKED_LOADS and masker else None
        verdict = reason or ("loads on demand" if source.loads == ON_DEMAND else "loads")
        shown = source.path
        lines.append(f"- {shown.as_posix()}: predicted {verdict}")
    assert len(lines) == len(sources) + 2, f"prediction_lines lost a file of {sources!r}"
    return lines


def import_diff(root, targets):
    assert targets, "import_diff needs a file to import. Fix: pass the unloaded files."
    path = root / IMPORT_TARGET
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    separator = "" if not old or old.endswith("\n") else "\n"
    new = old + separator + "".join(f"@{target.as_posix()}\n" for target in targets)
    source_name = IMPORT_TARGET if old else NEW_FILE_NAME
    diff = "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True), source_name, IMPORT_TARGET))
    assert diff.startswith("--- "), f"import_diff built {diff!r}. Rule: a unified diff starts with the old file name."
    return diff


def guarded(texts, program):
    assert isinstance(texts, list), f"guarded needs the list of guard texts, got {texts!r}. Fix: pass guard_texts output."
    assert isinstance(program, str) and program, f"guarded needs a program name, got {program!r}. Fix: pass the program."
    pattern = re.compile(rf"(?<![\w-]){re.escape(program)}(?![\w-])")
    found = any(pattern.search(text) for text in texts)
    assert found in (True, False), f"guarded computed {found!r} for {program!r}. Rule: a guard exists or it does not."
    return found


def guard_entry(rule, command):
    assert isinstance(rule, Rule) and command, f"guard_entry needs a rule and a command, got {rule!r} and {command!r}."
    try:
        words, patterns = parse_action(command)
    except ValueError:
        return None
    if len(words) != 1 or len(patterns) > 1:
        return None
    program = words[0]
    alternatives = [span for _, span in spans_of(rule.text) if span != command and len(span.split()) > 1]
    blocked = {"program": program, **({"flag_pattern": patterns[0]} if patterns else {})}
    entry = {"name": program, "message": f"Blocked by guard ({program}): {rule.text}", "offered_alternatives": alternatives, "blocked": [blocked]}
    assert entry["blocked"][0]["program"] == program, f"guard_entry lost its program: {entry!r}"
    return entry


def guard_proposals(root, audited):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    entries, notes = [], []
    texts = guard_texts(root)
    for item in audited:
        verdict = item.verdict
        if verdict.label != COMMAND or item.loads == MASKED_LOADS:
            continue
        rule = item.rule
        location = rule.line
        if verdict.direction != FORBIDS:
            notes.append(NO_ENTRY_REQUIRES.format(line=location, command=verdict.command))
            continue
        entry = guard_entry(rule, verdict.command)
        if entry is None:
            notes.append(NO_ENTRY_SHAPE.format(line=location, command=verdict.command))
        elif not guarded(texts, entry["name"]):
            entries.append((rule, entry))
    assert len(entries) + len(notes) <= len(audited), f"more proposals than rules: {entries!r} {notes!r}"
    return entries, notes


def proposal_lines(root, scan, audited, extra_blocks):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the project folder."
    assert isinstance(scan, InstructionScan) and isinstance(audited, list), f"proposal_lines needs a scan and a list, got {scan!r} and {audited!r}. Fix: pass both."
    lines = [NOT_APPLIED, ""]
    blocks = []
    targets = unloaded_agents(root, scan)
    if targets:
        names = ", ".join(target.as_posix() for target in targets)
        blocks.append([f"### Import {names} in {IMPORT_TARGET}", "", f"Claude Code does not load {names} here. A line `@{targets[0].as_posix()}` in {IMPORT_TARGET} loads it.", "", "```diff", import_diff(root, targets).rstrip("\n"), "```"])
    entries, notes = guard_proposals(root, audited)
    for rule, entry in entries:
        blocks.append([f"### Guard entry for {rule.source}:{rule.line}", "", "Text block in the format of `fixtures/guard/rules.json`. No guard that names this command was found.", "", "```json", json.dumps(entry, indent=2), "```"])
    blocks += extra_blocks
    for block in blocks:
        lines += [*block, ""]
    lines += [f"- {note}" for note in notes]
    result = lines if blocks or notes else [NOT_APPLIED, "", NONE_PROPOSED]
    assert result[0] == NOT_APPLIED, f"proposal_lines lost its first line: {result!r}. Rule: the report says nothing is applied."
    return result


@dataclass(frozen=True)
class Scanned:
    scan: InstructionScan
    sources: list
    reading: object


@dataclass(frozen=True)
class Classified:
    audited: list
    extra_blocks: list


def scan_stage(root, ceiling, homes):
    assert isinstance(root, Path) and root.is_dir(), f"scan_stage needs the project folder as a Path, got {root!r}. Fix: pass the folder."
    scan = instruction_scan(root, ceiling)
    sources = sources_of(root, scan)
    reading = read_folders(root, default_folders() if homes is None else homes)
    assert len(sources) >= len(scan.texts), f"scan_stage lost a loaded file: {sources!r}"
    return Scanned(scan, sources, reading)


def classify_stage(root, scanned):
    assert isinstance(root, Path) and root.is_dir(), f"classify_stage needs the project folder as a Path, got {root!r}. Fix: pass the folder."
    assert isinstance(scanned, Scanned), f"classify_stage needs the Scanned of scan_stage, got {scanned!r}. Fix: pass it."
    audited = audited_rules(root, scanned.sources)
    extra_blocks = recommendation_blocks(root, audited, pieces_of(root, scanned.sources), scanned.reading)
    return Classified(audited, extra_blocks)


def report_stage(root, ceiling, scanned, classified):
    assert isinstance(root, Path) and root.is_dir(), f"report_stage needs the project folder as a Path, got {root!r}. Fix: pass the folder."
    assert isinstance(scanned, Scanned) and isinstance(classified, Classified), f"report_stage needs a Scanned and a Classified, got {scanned!r} and {classified!r}. Fix: pass both."
    scan, sources, audited = scanned.scan, scanned.sources, classified.audited
    sections = [
        [f"# willitharness audit: {root.name}", "", "A free scan. It reads the folder and writes nothing."],
        ["## What loads", "", *[f"- {line}" for line in build_load_report(root, None, ceiling)]],
        ["## Components", "", *inventory_lines(root, scan.above)],
        *other_agent_sections(root),
        ["## Usage", "", *usage_lines(root, (), scanned.reading)],
        ["## Rules", "", *rule_table(audited)],
        ["## Predictions", "", *prediction_lines(root, ceiling, sources)],
        ["## Proposed changes", "", *proposal_lines(root, scan, audited, classified.extra_blocks)],
        ["## Prose", "", *prose_lines(root, sources, audited, scan.above)],
        ["## Limits", "",*[f"- {limit}" for limit in LIMITS]],
    ]
    report = "\n\n".join("\n".join(section) for section in sections) + "\n"
    assert all(heading in report for heading in SECTION_HEADINGS), f"the report lost a section of {SECTION_HEADINGS!r}: {report!r}"
    return report


def run_free_stages(pipeline, root, ceiling, homes):
    assert isinstance(pipeline, Pipeline) and pipeline.stage is Stage.START, f"run_free_stages needs a Pipeline at Start, got {pipeline!r}. Fix: build a new Pipeline."
    assert isinstance(root, Path) and root.is_dir(), f"run_free_stages needs the project folder as a Path, got {root!r}. Fix: pass the folder."
    scanned = pipeline.scan(lambda: scan_stage(root, ceiling, homes))
    classified = pipeline.classify(lambda: classify_stage(root, scanned))
    report = pipeline.free_report(lambda: report_stage(root, ceiling, scanned, classified))
    assert pipeline.stage is Stage.FREE_REPORTED, f"the free audit stopped at stage {pipeline.stage.value}. Rule: the free stages end at FreeReported."
    return report


def build_audit(root, ceiling=None, homes=None):
    assert isinstance(root, Path) and root.is_dir(), f"build_audit needs the project folder as a Path, got {root!r}. Fix: pass the folder."
    report = run_free_stages(Pipeline(root), root, ceiling, homes)
    assert isinstance(report, str) and report.endswith("\n"), f"build_audit built {report!r}. Rule: an audit report is text that ends with a newline."
    return report


def audit_arguments(argv):
    assert isinstance(argv, list) and all(isinstance(item, str) for item in argv), f"audit_arguments needs a list of text, got {argv!r}. Fix: pass the arguments after audit."
    parser = argparse.ArgumentParser(prog="willitharness audit")
    parser.add_argument("directory")
    parser.add_argument("--output")
    arguments = parser.parse_args(argv)
    assert arguments.directory, f"audit_arguments got no folder from {argv!r}. Fix: name the folder."
    return arguments


def audit_and_save(cwd, directory, output, build):
    assert isinstance(cwd, Path), f"audit_and_save needs the working folder as a Path, got {cwd!r}. Fix: pass a Path."
    assert callable(build), f"audit_and_save needs the audit as a function, got {build!r}. Fix: pass a function."
    folder = project_folder(cwd, directory)
    target = None if output is None else Pipeline(folder).guard_output(cwd / output)
    text = build(folder)
    if target is not None:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        except OSError as error:
            raise PipelineRefused(f"the report cannot be written to {target}: {error.strerror or error}. Rule: {RULE_TEXT[OUTPUT]}. Fix: name a file in a folder you can write, outside the audited folder.", OUTPUT) from error
        assert target.read_text(encoding="utf-8") == text, f"the file {target} does not hold the report. Rule: the file and the output are the same text."
    return text
