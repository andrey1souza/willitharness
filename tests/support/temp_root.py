import ast
import tempfile
from pathlib import Path

INSTRUCTION_FILES = ("CLAUDE.md", "AGENTS.md")
INSTRUCTION_DIRECTORY = ".claude"
FIX_TEXT = "Fix: set TMPDIR to a folder whose ancestors hold no CLAUDE.md, AGENTS.md or .claude"
CONFTEST_PATH = Path(__file__).resolve().parents[1] / "conftest.py"
PRODUCT_PACKAGE = "willitharness"


def product_imports_of(path):
    assert path.is_file(), f"{path} is not a file. Fix: pass the conftest path."
    found = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
    product = [name for name in found if name.split(".")[0] == PRODUCT_PACKAGE]
    assert all(name in found for name in product), f"product imports {product} are not a subset of {found}"
    return product


def machine_temp_root():
    root = Path(tempfile.gettempdir()).resolve()
    assert root.is_dir(), f"the temp root {root} is not a folder. Fix: set TMPDIR to an existing folder."
    return root


def instruction_holder_above(folder):
    assert folder.is_absolute() and folder.is_dir(), f"{folder} is not an absolute folder. Fix: pass a resolved existing folder."
    for ancestor in (folder, *folder.parents):
        for name in INSTRUCTION_FILES:
            if (ancestor / name).is_file():
                return ancestor / name
        if (ancestor / INSTRUCTION_DIRECTORY).is_dir():
            return ancestor / INSTRUCTION_DIRECTORY
    return None


def refusal_for(folder):
    holder = instruction_holder_above(folder)
    if holder is None:
        return None
    message = f"The temp root {folder} is not usable for tests: {holder} sits above it. {FIX_TEXT}"
    assert str(holder) in message, f"the refusal names no file: {message!r}"
    return message
