import ast
from pathlib import Path

import mutant_tables

SOURCE_PACKAGE = Path("src") / "willitharness"
MUTANT_FOLDER = "scripts/gates/mutant_modules"
MUTANT_SOURCE_INDEX = 1
NO_LOGIC_FILES = {"src/willitharness/__init__.py": "a version string and nothing else"}


def holds_only_constants(source):
    assert isinstance(source, str), f"holds_only_constants needs source text, got {type(source).__name__}. Fix: pass the file contents."
    assert source.strip(), "holds_only_constants got an empty file. Rule: an exempt file has a constant to check. Fix: remove it from NO_LOGIC_FILES."
    return all(isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) for node in ast.parse(source).body)


def unmutated_source_errors(root, modules):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert isinstance(modules, dict), f"modules must map names to (tests, mutants), got {type(modules).__name__}. Fix: pass the mutant table."
    mutated = {row[MUTANT_SOURCE_INDEX] for _, rows in modules.values() for row in rows}
    errors = []
    for path in sorted((root / SOURCE_PACKAGE).glob("*.py")):
        relative = path.relative_to(root).as_posix()
        if relative in NO_LOGIC_FILES and not holds_only_constants(path.read_text()):
            errors.append(f"{relative} is exempt as a file with {NO_LOGIC_FILES[relative]!r}, but it holds logic. Rule: only a file of constants is exempt. Fix: remove it from NO_LOGIC_FILES and add a mutant row.")
        if relative not in NO_LOGIC_FILES and relative not in mutated:
            errors.append(f"{relative} holds logic and has no mutant row. Rule: every source file has a mutant that the tests kill. Fix: add a row for it in {MUTANT_FOLDER}.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def registered_source_mutant_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert mutant_tables.MODULES, "the mutant table lists no modules. Rule: a gate with no mutants proves nothing. Fix: add them."
    return unmutated_source_errors(root, mutant_tables.MODULES)


CHECKS = {"source-files-have-mutants": registered_source_mutant_errors}
