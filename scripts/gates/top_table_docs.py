from pathlib import Path

import workflow_checks

README_FILE = Path("README.md")
TOP_HEADING = "## What it does"
COMMANDS_HEADING = "## What works today"
TOP_COLUMNS = ("What it does", "Command")
HEADER_ROWS = 2
MAX_TOP_ROWS = 4
TABLE_BAR = "|"
SENTENCE_END = "."


def table_cell_rows(section):
    assert isinstance(section, str), f"table_cell_rows needs the section text, got {type(section).__name__}. Fix: pass section_under output."
    lines = [line for line in section.splitlines() if line.startswith(TABLE_BAR)]
    rows = [tuple(cell.strip() for cell in line.strip(TABLE_BAR).split(TABLE_BAR)) for line in lines]
    assert all(isinstance(row, tuple) for row in rows), f"every row is a tuple of cells, got {rows!r}"
    return rows


def what_it_does_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    text = (root / README_FILE).read_text()
    top, commands = workflow_checks.section_under(text, TOP_HEADING), workflow_checks.section_under(text, COMMANDS_HEADING)
    if top is None or commands is None:
        return [f"{README_FILE} lacks the section {TOP_HEADING!r} or {COMMANDS_HEADING!r}. Rule: the top table is tied to the command table. Fix: restore both."]
    rows = table_cell_rows(top)
    if not rows or rows[0] != TOP_COLUMNS:
        return [f"{README_FILE} section {TOP_HEADING!r} has the head {rows[0] if rows else None!r}, not {TOP_COLUMNS!r}. Rule: the table has two columns. Fix: restore the head."]
    body = rows[HEADER_ROWS:]
    errors = [f"{README_FILE} section {TOP_HEADING!r} has {len(body)} rows, not 1 to {MAX_TOP_ROWS}. Rule: the top table stays short. Fix: keep at most {MAX_TOP_ROWS} rows."] if not 1 <= len(body) <= MAX_TOP_ROWS else []
    documented = {row[0]: row[1] for row in table_cell_rows(commands)[HEADER_ROWS:] if len(row) > 1}
    for row in body:
        if len(row) != len(TOP_COLUMNS):
            errors.append(f"{README_FILE} top table row {row!r} does not have {len(TOP_COLUMNS)} cells. Rule: each row holds a sentence and a command. Fix: restore the row.")
        elif row[1] not in documented:
            errors.append(f"{README_FILE} top table names {row[1]}, which has no row in {COMMANDS_HEADING!r}. Rule: each row names a documented command. Fix: copy the command cell or delete the row.")
        elif not row[0].rstrip(SENTENCE_END) or row[0].rstrip(SENTENCE_END) not in documented[row[1]]:
            errors.append(f"{README_FILE} top table says {row[0]!r} for {row[1]}, which the row in {COMMANDS_HEADING!r} does not say. Rule: the top table reuses the words of the command table. Fix: copy the words or delete the row.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


CHECKS = {"readme-what-it-does": what_it_does_errors}
