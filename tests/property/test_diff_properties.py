import re

from hypothesis import given, settings
from hypothesis import strategies as st

from willitharness.recommend import NO_NEWLINE_MARK, diff_of

EXAMPLES = 300
SEPARATORS = ("\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", " ", " ")
PIECES = ("a", "b", "\n", *SEPARATORS)
HUNK_HEADER = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
KEPT_LINE = re.compile(r"[^\n]*\n|[^\n]+")
OLD_SIDE_MARKS = (" ", "-")
NEW_SIDE_MARKS = (" ", "+")
MARKER_START = "\\"
HEADER_LINES = 2
property_settings = settings(max_examples=EXAMPLES, deadline=None)


def side_of(body, marks):
    lines = []
    previous = None
    for line in body:
        if line.startswith(MARKER_START):
            assert previous is not None, f"a marker with no line before it: {body!r}"
            if previous in marks:
                lines[-1] = lines[-1].removesuffix("\n")
        else:
            previous = line[0]
            if previous in marks:
                lines.append(line[1:])
    return lines


def first_index_and_length(start, count):
    length = 1 if count is None else int(count)
    return (int(start) - 1 if length else int(start)), length


def applies(diff, original_lines, expected_lines):
    lines = KEPT_LINE.findall(diff)
    header, body = lines[HEADER_LINES], lines[HEADER_LINES + 1 :]
    start, length = first_index_and_length(*HUNK_HEADER.match(header).group(1, 2))
    old_side = side_of(body, OLD_SIDE_MARKS)
    new_side = side_of(body, NEW_SIDE_MARKS)
    return (
        len(old_side) == length
        and old_side == original_lines[start : start + length]
        and original_lines[:start] + new_side + original_lines[start + length :] == expected_lines
    )


@given(st.lists(st.sampled_from(PIECES), min_size=1).map("".join), st.data())
@property_settings
def test_a_deleted_line_gives_a_diff_that_applies_and_marks_only_a_missing_final_newline(text, data):
    original_lines = KEPT_LINE.findall(text)
    number = data.draw(st.integers(min_value=1, max_value=len(original_lines)))
    expected_lines = original_lines[: number - 1] + original_lines[number:]
    diff = diff_of("SKILL.md", text, {number: None})
    assert applies(diff, original_lines, expected_lines), f"the diff does not apply to {text!r}: {diff!r}"
    assert (NO_NEWLINE_MARK in diff) <= (not text.endswith("\n")), f"a marker with a final newline in {text!r}: {diff!r}"
