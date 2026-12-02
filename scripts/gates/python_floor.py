import ast
from pathlib import Path

FOLDERS = ("src", "scripts")
SOURCE_PATTERN = "*.py"
SINCE_313_METHODS = ("read_text", "write_text")
SINCE_313_KEYWORD = "newline"
MESSAGE = (
    "{path}:{line} calls {method} with {keyword}=. Rule: Path.{method} takes {keyword} only from Python 3.13 and the project supports 3.12. "
    "Fix: open the file with Path.open and pass {keyword} there."
)


def calls_since_313(source):
    assert isinstance(source, str), f"calls_since_313 needs source text, got {type(source).__name__}. Fix: pass the file contents."
    assert SINCE_313_METHODS and SINCE_313_KEYWORD, "the method or keyword list is empty. Rule: the check names what it scans. Fix: restore the constants."
    found = [
        (node.lineno, node.func.attr)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in SINCE_313_METHODS
        and any(keyword.arg == SINCE_313_KEYWORD for keyword in node.keywords)
    ]
    assert all(method in SINCE_313_METHODS for _, method in found), f"calls_since_313 returned a method it does not scan: {found!r}"
    return found


def floor_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert FOLDERS, "FOLDERS is empty. Rule: the check names the folders it scans. Fix: restore the constant."
    errors = [
        MESSAGE.format(path=path.relative_to(root), line=line, method=method, keyword=SINCE_313_KEYWORD)
        for folder in FOLDERS
        if (root / folder).is_dir()
        for path in sorted((root / folder).rglob(SOURCE_PATTERN))
        for line, method in calls_since_313(path.read_text())
    ]
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


CHECKS = {"python-floor": floor_errors}
