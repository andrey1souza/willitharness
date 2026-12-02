import subprocess
from pathlib import Path, PurePosixPath

GENERATED_PATHS = (Path("formal") / "tla" / "generated", Path("site") / "data" / "gate_status.json")
TOOL_STATE_FOLDERS = (".omc",)
MESSAGE = (
    "{name} is tool session state and must not be tracked. Rule: a tracked path has no folder named {folders}. "
    "Fix: git rm --cached it and list the folder in .gitignore."
)


def tool_state_errors_among(names):
    assert isinstance(names, list), f"names must be a list of tracked paths, got {type(names).__name__}. Fix: pass the git ls-files output split into lines."
    assert all(isinstance(name, str) for name in names), f"every tracked path must be text, got {names!r}"
    assert TOOL_STATE_FOLDERS, "TOOL_STATE_FOLDERS is empty. Rule: the check names the folders it rejects. Fix: restore the constant."
    errors = [
        MESSAGE.format(name=name, folders=", ".join(TOOL_STATE_FOLDERS))
        for name in names
        if any(part in TOOL_STATE_FOLDERS for part in PurePosixPath(name).parts[:-1])
    ]
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def generated_errors_among(names):
    assert isinstance(names, list), f"names must be a list of tracked paths, got {type(names).__name__}. Fix: pass the git ls-files output split into lines."
    assert all(isinstance(name, str) for name in names), f"every tracked path must be text, got {names!r}"
    return [
        f"{name} is generated and must not be tracked. Rule: counts are computed in the build, folders by check_models. Fix: git rm --cached it"
        for name in names
        if any(name == generated.as_posix() or name.startswith(f"{generated.as_posix()}/") for generated in GENERATED_PATHS)
    ]


def tracked_files(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    listed = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
    assert all(isinstance(name, str) for name in listed), f"git ls-files gave non-text {listed!r}"
    return listed


def tracked_generated_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = generated_errors_among(tracked_files(root))
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def tool_state_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    errors = tool_state_errors_among(tracked_files(root))
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors

CHECKS = {"no-tracked-generated": tracked_generated_errors, "no-tracked-tool-state": tool_state_errors}
