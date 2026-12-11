import difflib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from willitharness.inventory import build_inventory
from willitharness.load_report import FENCES, inside
from willitharness.prose_cost import PROSE_COMPONENT_KINDS, duplicates_of
from willitharness.rule_class import BULLET, ENFORCED, KEPT_LINE, existing_script, spans_of, text_lines
from willitharness.usage import CALL_CHANNELS, CHANNEL_SLASH, is_shipped, merged_stats
from willitharness.vocabulary import ArmVerdict

MIN_USAGE_SESSIONS = None
FREE_LABEL = "free signal, not measured"
POLICY_LABEL = "table policy"
POLICY_LINE = "The recommendation follows a fixed table. The table is a policy. It is not a measurement."
SESSIONS_LINE = "Usage has no session minimum yet, so a component with no calls is Undecided and never Remove."
TABLE_HEADER = ("| Kind | Component | Recommendation | Basis |", "|---|---|---|---|")
POINTER = "See `{script}`."
NO_NEWLINE_MARK = "\\ No newline at end of file\n"
DELETE_REASON = "line {line}: the same sentence is in {first}. Delete this copy."
POINTER_REASON = "line {line}: a script checks this rule. Point to `{script}` instead."
SHELL_INJECTION = "!`"
KEEP_EVIDENCE = frozenset({ArmVerdict.KEEP_COMPONENT, ArmVerdict.INSURANCE_KEEP})


class Usage(StrEnum):
    USED = "Used"
    UNOBSERVED = "Unobserved"
    TOO_FEW_SESSIONS = "TooFewSessions"
    NOT_OBSERVABLE = "NotObservable"


class Recommendation(StrEnum):
    KEEP = "Keep"
    REMOVE = "Remove"
    REPLACE_BY_SCRIPT = "ReplaceByScript"
    SHRINK = "Shrink"
    UNDECIDED = "Undecided"


@dataclass(frozen=True)
class Result:
    value: Recommendation
    free_signal: bool


def recommend(usage, backed, duplicate, evidence):
    assert usage in Usage, f"recommend needs a Usage, got {usage!r}. Fix: pass a Usage value."
    assert backed in (True, False) and duplicate in (True, False), f"recommend needs two flags, got {backed!r} and {duplicate!r}."
    assert evidence is None or evidence in ArmVerdict, f"recommend needs an ArmVerdict or None, got {evidence!r}. Fix: pass None when nothing is tested."
    if evidence is ArmVerdict.DELETE_CANDIDATE:
        value = Recommendation.REMOVE
    elif evidence is ArmVerdict.REPLACE_WITH_PROMPT:
        value = Recommendation.SHRINK
    elif evidence in KEEP_EVIDENCE:
        value = Recommendation.KEEP
    elif duplicate:
        value = Recommendation.SHRINK
    elif backed:
        value = Recommendation.REPLACE_BY_SCRIPT
    elif usage is Usage.UNOBSERVED:
        value = Recommendation.REMOVE
    elif usage is Usage.USED:
        value = Recommendation.KEEP
    else:
        value = Recommendation.UNDECIDED
    free_signal = value is Recommendation.KEEP and evidence not in KEEP_EVIDENCE
    result = Result(value, free_signal)
    assert value is not Recommendation.REMOVE or evidence is ArmVerdict.DELETE_CANDIDATE or usage is Usage.UNOBSERVED, f"RC7 broken: Remove for {usage}, {evidence}."
    assert evidence not in KEEP_EVIDENCE or value is Recommendation.KEEP, f"RC4 broken: a free signal beat the measurement {evidence}, got {value}."
    return result


def component_usage(item, reading):
    assert item.kind in PROSE_COMPONENT_KINDS, f"component_usage got the kind {item.kind!r}, which is not a prose component."
    if reading.plugin_disabled and is_shipped(item):
        return Usage.NOT_OBSERVABLE
    merged = merged_stats(item, reading)
    if sum(merged[channel].count for channel in (*CALL_CHANNELS, CHANNEL_SLASH)):
        return Usage.USED
    sessions = len(reading.windows[not is_shipped(item)].sessions)
    enough = MIN_USAGE_SESSIONS is not None and sessions >= MIN_USAGE_SESSIONS
    state = Usage.UNOBSERVED if enough else Usage.TOO_FEW_SESSIONS
    assert state in (Usage.UNOBSERVED, Usage.TOO_FEW_SESSIONS), f"component_usage gave {state!r} to a component with no calls."
    return state


def line_key(line):
    assert isinstance(line, str), f"line_key needs a line, got {line!r}."
    bullet = BULLET.match(line)
    key = " ".join((bullet.group(1) if bullet else line).lower().split())
    assert key == key.strip(), f"line_key returned {key!r}, which has outer spaces."
    return key


def duplicate_lines(pieces):
    assert isinstance(pieces, list), f"duplicate_lines needs a list of pieces, got {pieces!r}."
    texts = {piece.path: piece.text for piece in pieces}
    always = {piece.path: piece.always for piece in pieces}
    found = {}
    for sentence, paths in duplicates_of(pieces).items():
        keeper = min(paths, key=lambda path: (not always[path], path))
        for path in (other for other in paths if other != keeper):
            fenced = False
            for number, line in enumerate(text_lines(texts[path]), start=1):
                if line.strip().startswith(FENCES):
                    fenced = not fenced
                elif not fenced and line_key(line) == sentence:
                    found[(path, number)] = keeper
    assert all(path in texts for path, _ in found), f"duplicate_lines found a line in an unknown file: {found!r}"
    return found


def deletable_lines(pieces, duplicated):
    assert isinstance(pieces, list), f"deletable_lines needs a list of pieces, got {pieces!r}."
    assert isinstance(duplicated, dict), f"deletable_lines needs the dict of duplicate lines, got {duplicated!r}."
    always = {piece.path: piece.always for piece in pieces}
    lines = {piece.path: text_lines(piece.text) for piece in pieces}
    found = {
        (path, number): keeper
        for (path, number), keeper in duplicated.items()
        if always[path] and SHELL_INJECTION not in lines[path][number - 1]
    }
    assert all(always[path] for path, _ in found), f"deletable_lines kept a line of a file that loads on demand: {found!r}"
    return found


def component_rows(root, audited, pieces, reading):
    assert isinstance(root, Path) and root.is_dir(), f"component_rows needs the project folder, got {root!r}."
    changes, _ = proposed_edits(root, audited, pieces)
    deleted = {path for path, lines in changes.items() if None in lines.values()}
    pointed = {path for path, lines in changes.items() if any(replacement is not None for replacement in lines.values())}
    rows = [
        (item, recommend(component_usage(item, reading), item.path in pointed, item.path in deleted, None))
        for item in build_inventory(root)
        if item.kind in PROSE_COMPONENT_KINDS and item.characters is not None
    ]
    assert all(isinstance(result, Result) for _, result in rows), f"component_rows built a bad row: {rows!r}"
    return rows


def table_lines(rows):
    assert isinstance(rows, list), f"table_lines needs a list, got {rows!r}."
    body = [f"| {item.kind} | {item.path} | {result.value} | {FREE_LABEL if result.free_signal else POLICY_LABEL} |" for item, result in rows]
    lines = [POLICY_LINE, SESSIONS_LINE, "", *TABLE_HEADER, *body]
    assert len(lines) == len(rows) + 5, f"table_lines lost a row of {rows!r}"
    return lines


def pointer_edits(root, audited, pieces, duplicated):
    assert isinstance(root, Path) and root.is_dir(), f"pointer_edits needs the project folder, got {root!r}."
    lines = {piece.path: text_lines(piece.text) for piece in pieces}
    found = {}
    for item in audited:
        rule = item.rule
        place = (rule.source, rule.line)
        verdict = item.verdict
        if verdict.label != ENFORCED or rule.source not in lines:
            continue
        if recommend(Usage.NOT_OBSERVABLE, True, place in duplicated, None).value is not Recommendation.REPLACE_BY_SCRIPT:
            continue
        line = lines[rule.source][rule.line - 1]
        bullet = BULLET.match(line)
        if not bullet or bullet.group(1).strip() != rule.text:
            continue
        script = next(found_script for _, span in spans_of(rule.text) if (found_script := existing_script(root, span)))
        found[place] = (line[: bullet.start(1)] + POINTER.format(script=script), POINTER_REASON.format(line=rule.line, script=script))
    assert all(replacement for replacement, _ in found.values()), f"pointer_edits built an empty line: {found!r}"
    return found


def diff_of(path, text, changes):
    assert changes, f"diff_of needs a change for {path}. Fix: skip files with no change."
    old = KEPT_LINE.findall(text)
    new = []
    for number, line in enumerate(old, start=1):
        if number not in changes:
            new.append(line)
        elif changes[number] is not None:
            new.append(changes[number] + line[len(line.rstrip("\r\n")) :])
    diff = "".join(line if line.endswith("\n") else line + "\n" + NO_NEWLINE_MARK for line in difflib.unified_diff(old, new, path, path))
    assert diff.startswith("--- "), f"diff_of built {diff!r}. Rule: a unified diff starts with the old file name."
    return diff


def raw_text(root, path):
    assert isinstance(root, Path) and root.is_dir(), f"raw_text needs the project folder, got {root!r}."
    with inside(root, path).open(encoding="utf-8", newline="") as handle:
        text = handle.read()
    assert isinstance(text, str), f"raw_text returned {text!r} for {path}."
    return text


def proposed_edits(root, audited, pieces):
    assert isinstance(root, Path) and root.is_dir(), f"proposed_edits needs the project folder, got {root!r}."
    duplicated = duplicate_lines(pieces)
    pointers = pointer_edits(root, audited, pieces, duplicated)
    changes, reasons = {}, {}
    for (path, number), first in deletable_lines(pieces, duplicated).items():
        changes.setdefault(path, {})[number] = None
        reasons.setdefault(path, []).append((number, DELETE_REASON.format(line=number, first=first)))
    for (path, number), (replacement, reason) in pointers.items():
        if number not in changes.get(path, {}):
            changes.setdefault(path, {})[number] = replacement
            reasons.setdefault(path, []).append((number, reason))
    assert changes.keys() == reasons.keys(), f"proposed_edits gave changes and reasons for different files: {changes!r} and {reasons!r}."
    return changes, reasons


def edit_blocks(root, audited, pieces):
    assert isinstance(root, Path) and root.is_dir(), f"edit_blocks needs the project folder, got {root!r}."
    changes, reasons = proposed_edits(root, audited, pieces)
    texts = {path: raw_text(root, path) for path in changes}
    blocks = [
        [f"### Edit {path}", "", *[f"- {reason}" for _, reason in sorted(reasons[path])], "", "```diff", diff_of(path, texts[path], changes[path]).rstrip("\n"), "```"]
        for path in sorted(changes)
    ]
    assert len(blocks) == len(changes), f"edit_blocks lost a file of {changes!r}"
    return blocks


def recommendation_blocks(root, audited, pieces, reading):
    assert isinstance(root, Path) and root.is_dir(), f"recommendation_blocks needs the project folder, got {root!r}."
    rows = component_rows(root, audited, pieces, reading)
    blocks = [["### Recommendations", "", *table_lines(rows)]] if rows else []
    blocks += edit_blocks(root, audited, pieces)
    assert all(block[0].startswith("### ") for block in blocks), f"recommendation_blocks built a block with no heading: {blocks!r}"
    return blocks
