from pathlib import Path

from audit_docs import module_constant
from docs_freshness import usage_commands, usage_text

README_FILE = Path("README.md")
PAID_SOURCE = Path("src") / "willitharness" / "paid_step.py"
CLI_SOURCE = Path("src") / "willitharness" / "cli.py"
COMMAND_NAME = "PAID_COMMAND"
SENTENCE_NAMES = ("PAID_SUMMARY_SENTENCE", "CAP_SENTENCE", "WORST_CASE_SENTENCE", "REPORT_SENTENCE", "STATE_SENTENCE")
ROW_TEMPLATE = "| `willitharness {command} DIR` | {sentences} | works |"
ROW_START = "| `willitharness {command} DIR` |"


def paid_rows(readme_text, command):
    assert isinstance(readme_text, str), f"paid_rows needs the README text, got {type(readme_text).__name__}. Fix: pass the file contents."
    assert command, "paid_rows needs the command name. Fix: read PAID_COMMAND from the source."
    rows = [line for line in readme_text.splitlines() if line.startswith(ROW_START.format(command=command))]
    assert all(row.startswith("|") for row in rows), f"paid_rows built a line that is not a table row: {rows!r}"
    return rows


def paid_docs_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    source = (root / PAID_SOURCE).read_text()
    command = module_constant(source, COMMAND_NAME)
    sentences = [module_constant(source, name) for name in SENTENCE_NAMES]
    expected = ROW_TEMPLATE.format(command=command, sentences=" ".join(sentences))
    if command not in usage_commands(usage_text((root / CLI_SOURCE).read_text())):
        return [f"USAGE in {CLI_SOURCE} lists no command {command!r}. Rule: the usage text names the command that {PAID_SOURCE}:{COMMAND_NAME} sets. Fix: write the usage segment `willitharness {command} DIR ...`."]
    rows = paid_rows((root / README_FILE).read_text(), command)
    if len(rows) != 1:
        return [f"{README_FILE} holds {len(rows)} rows that start with {ROW_START.format(command=command)!r}, not 1. Rule: the README documents the paid step in one row. Fix: write the row {expected!r}."]
    if rows[0] != expected:
        return [f"{README_FILE} paid row is {rows[0]!r}, but the source gives {expected!r}. Rule: the row holds the sentences {SENTENCE_NAMES} of {PAID_SOURCE} and nothing else. Fix: copy the row or delete the claim."]
    assert rows[0] == expected, f"the paid row {rows[0]!r} differs from {expected!r} after the check"
    return []


CHECKS = {"paid-docs": paid_docs_errors}
