import re
from pathlib import Path

CONTRACT_FILE = Path("docs") / "contract.md"
CONTRACT_TITLE = re.compile(r"^# willitharness: domain contract \((v\d+\.\d+)\)", re.MULTILINE)
VERSION_MENTION = re.compile(r"(?:contract(?:\.md`)?\s+\(?|CONTRACT_VERSION = \")(v\d+\.\d+)")
VERSIONED_FILES = (
    Path("formal") / "tla" / "README.md",
    Path("formal") / "lean" / "README.md",
    Path("formal") / "lean" / "check_lean.py",
)


def contract_version(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    found = CONTRACT_TITLE.search((root / CONTRACT_FILE).read_text())
    assert found, f"{CONTRACT_FILE} has no title with a version. Rule: the title is the source of the contract version. Fix: restore '# willitharness: domain contract (vX.Y)'."
    return found.group(1)


def header_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert VERSIONED_FILES, "no formal file is named. Rule: the check names the files that state a version. Fix: restore VERSIONED_FILES."
    version = contract_version(root)
    errors = []
    for path in VERSIONED_FILES:
        text = (root / path).read_text()
        for number, line in enumerate(text.splitlines(), start=1):
            errors += [
                f"{path}:{number} names contract {found}, but {CONTRACT_FILE} is {version}. Rule: a formal doc names the current contract version. Fix: check the model against the contract, then name {version}."
                for found in VERSION_MENTION.findall(line)
                if found != version
            ]
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


CHECKS = {
    "formal-headers": header_errors,
}
