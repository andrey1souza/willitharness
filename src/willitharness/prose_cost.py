import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from willitharness.inventory import KIND_SKILL, PROSE_FOLDERS, build_inventory
from willitharness.load_report import CODE_SPAN, FENCES, LOADS, MASKED_LOADS, RULES_FOLDER, LoadRefused, read_file, shown_path, split_skill
from willitharness.rule_class import BULLET, ENFORCED

MIN_SENTENCE_CHARACTERS = 20
SHARE_SCALE = 1000
SHARE_UNITS_PER_PERCENT = 10
KIND_INSTRUCTION = "instruction"
KIND_RULE = "rule"
PROSE_COMPONENT_KINDS = (KIND_SKILL, *(kind for kind, _ in PROSE_FOLDERS))
ALWAYS_LABEL = "always loaded"
ON_DEMAND_LABEL = "on demand"
HEADING = re.compile(r"^\s*#{1,6}\s")
SENTENCE_END = re.compile(r"(?<!e\.g\.)(?<!i\.e\.)(?<!etc\.)(?<!vs\.)(?<=[.!?])\s+")

NO_PROSE = "No prose found."
SOURCE_LINE = "- {path}: {kind}, {loads}, {characters} characters, {share}"
SPLIT_LINES = (
    "Always loaded: {always} characters, {always_share} of the total.",
    "On demand: {on_demand} characters, {on_demand_share} of the total.",
    "Total: {total} characters in {count} files.",
)
MASKED_NOTE = "Not counted: {count} masked files that Claude Code does not load."
SCRIPT_NOTE = "Hooks and git hooks are scripts, not prose, and are not counted."
USER_LEVEL_TITLE = "User-level files, not in the total above:"
DUPLICATES_TITLE = "Duplicate sentences, equal after trimming and lower-casing, in two or more files:"
NO_DUPLICATES = "No duplicate sentence found across files."
BACKED_TITLE = "Script-backed rules:"
NO_BACKED = "No rule names a script that exists."


@dataclass(frozen=True)
class Piece:
    path: str
    kind: str
    always: bool
    text: str
    characters: int


def share_of(part, whole):
    assert 0 <= part <= whole and whole > 0, f"share_of needs 0 <= part <= whole > 0, got {part!r} and {whole!r}."
    tenths = part * SHARE_SCALE // whole
    shown = f"{tenths // SHARE_UNITS_PER_PERCENT}.{tenths % SHARE_UNITS_PER_PERCENT}%"
    assert shown.endswith("%") and tenths <= SHARE_SCALE, f"share_of returned {shown!r} for {part!r} of {whole!r}. Rule: a share is at most 100%."
    return shown


def paragraphs_of(text):
    assert isinstance(text, str), f"paragraphs_of needs text, got {text!r}."
    found, buffer, fenced = [], [], False
    for line in split_skill(text)[1].splitlines():
        bullet = BULLET.match(line)
        stripped = line.strip()
        is_fence = stripped.startswith(FENCES)
        if (is_fence or not stripped or HEADING.match(line) or bullet) and buffer:
            found.append(" ".join(buffer))
            buffer = []
        if is_fence:
            fenced = not fenced
        elif fenced or HEADING.match(line) or not stripped:
            continue
        else:
            buffer.append(bullet.group(1).strip() if bullet else stripped)
    if buffer:
        found.append(" ".join(buffer))
    assert all(found), f"paragraphs_of returned an empty paragraph: {found!r}"
    return found


def prose_sentences_of(text):
    assert isinstance(text, str), f"prose_sentences_of needs text, got {text!r}."
    found = []
    for paragraph in paragraphs_of(text):
        for sentence in SENTENCE_END.split(paragraph):
            normal = " ".join(sentence.lower().split())
            if len(CODE_SPAN.sub("", normal).strip(" .!?:;")) >= MIN_SENTENCE_CHARACTERS:
                found.append(normal)
    assert all(found), f"prose_sentences_of returned an empty sentence: {found!r}"
    return found


def pieces_of(root, sources):
    assert isinstance(root, Path) and root.is_dir(), f"pieces_of needs the project folder, got {root!r}."
    found = [
        Piece(source.path.as_posix(), KIND_RULE if source.path.is_relative_to(RULES_FOLDER) else KIND_INSTRUCTION, source.loads == LOADS, source.text, len(source.text))
        for source in sources
        if source.loads != MASKED_LOADS
    ]
    for component in build_inventory(root):
        if component.kind in PROSE_COMPONENT_KINDS and component.characters is not None:
            try:
                text = read_file(root, Path(component.path))
                found.append(Piece(component.path, component.kind, False, text, len(text)))
            except LoadRefused:
                continue
    assert all(piece.text is not None for piece in found), f"pieces_of returned a piece with no text: {found!r}"
    return found


def duplicates_of(pieces):
    assert isinstance(pieces, list), f"duplicates_of needs a list, got {pieces!r}."
    homes = defaultdict(set)
    for piece in pieces:
        for sentence in prose_sentences_of(piece.text):
            homes[sentence].add(piece.path)
    found = {sentence: sorted(paths) for sentence, paths in homes.items() if len(paths) > 1}
    assert all(len(paths) > 1 for paths in found.values()), f"a duplicate sits in one file only: {found!r}"
    return found


def source_rows(pieces, total):
    assert total == sum(piece.characters for piece in pieces) > 0, f"source_rows needs the total of the pieces, got {total!r}."
    rows = [
        SOURCE_LINE.format(path=piece.path, kind=piece.kind, loads=ALWAYS_LABEL if piece.always else ON_DEMAND_LABEL, characters=piece.characters, share=share_of(piece.characters, total))
        for piece in pieces
    ]
    always = sum(piece.characters for piece in pieces if piece.always)
    split = [line.format(always=always, always_share=share_of(always, total), on_demand=total - always, on_demand_share=share_of(total - always, total), total=total, count=len(pieces)) for line in SPLIT_LINES]
    assert len(rows) == len(pieces), f"source_rows lost a piece of {pieces!r}"
    return [*rows, "", *split]


def user_level_lines(root, above):
    assert isinstance(above, dict), f"user_level_lines needs the dict of files above the project, got {above!r}."
    lines = ["", USER_LEVEL_TITLE, *[f"- {shown_path(root, path)}: {len(text)} characters" for path, text in sorted(above.items())]] if above else []
    assert len(lines) == (len(above) + 2 if above else 0), f"user_level_lines lost a file of {above!r}"
    return lines


def prose_lines(root, sources, audited, above):
    assert isinstance(root, Path) and root.is_dir(), f"prose_lines needs the project folder, got {root!r}."
    assert isinstance(above, dict), f"prose_lines needs the dict of files above the project, got {above!r}."
    pieces = pieces_of(root, sources)
    masked = sum(source.loads == MASKED_LOADS for source in sources)
    total = sum(piece.characters for piece in pieces)
    lines = source_rows(pieces, total) if total else [NO_PROSE]
    lines += [MASKED_NOTE.format(count=masked)] if masked else []
    lines += [SCRIPT_NOTE]
    lines += user_level_lines(root, above)
    duplicates = duplicates_of(pieces)
    lines += ["", DUPLICATES_TITLE if duplicates else NO_DUPLICATES, *[f'- "{sentence}" is in: {", ".join(paths)}' for sentence, paths in sorted(duplicates.items())]]
    backed = [item for item in audited if item.verdict.label == ENFORCED]
    lines += ["", BACKED_TITLE if backed else NO_BACKED, *[f"- {item.rule.source}:{item.rule.line}: {item.rule.text}" for item in backed]]
    assert total == 0 or any(line.startswith("Total: ") for line in lines), f"prose_lines lost the total: {lines!r}"
    return lines
