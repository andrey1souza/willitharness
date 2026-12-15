import ast
from collections import deque
from pathlib import Path

PACKAGE = "willitharness"
PACKAGE_PREFIX = f"{PACKAGE}."
PACKAGE_LEVEL = 1
SOURCE_FOLDER = Path("src") / PACKAGE
LIST_NAMES = ("neutral", "adapter", "wiring", "debt")
CHAIN_SEPARATOR = " -> "
LIST_PURPOSE = {
    "neutral": "a module that never reaches Claude-only code",
    "adapter": "a Claude-only module",
    "wiring": "a module that joins neutral code and an adapter on purpose",
    "debt": "a module that reaches Claude-only code today and should not",
}

MODULE_LISTS = {
    "neutral": (
        "__init__",
        "agent",
        "analysis",
        "analyzed",
        "arms",
        "artifacts",
        "audit",
        "budget",
        "bypass",
        "completed_probe",
        "component_arms",
        "conformance",
        "counts",
        "decide_plan",
        "decision",
        "detectors",
        "effect",
        "exit_codes",
        "fakeagent",
        "flags",
        "guard",
        "guard_hook",
        "guard_result",
        "hook_code",
        "intervals",
        "inventory",
        "isolation",
        "lifecycle",
        "load_report",
        "noise",
        "other_agents",
        "outcomes",
        "paid_spend",
        "paid_step",
        "paths",
        "pipeline",
        "pipeline_rules",
        "placebo",
        "plan",
        "plan_builder",
        "plan_site",
        "plugin_state",
        "probe",
        "prose_cost",
        "recommend",
        "resume",
        "rule_class",
        "rule_required",
        "run_record",
        "side_effects",
        "spend_gate",
        "store",
        "stream",
        "stubs",
        "task_match",
        "three_arm",
        "three_arm_report",
        "usage",
        "verdict",
        "vocabulary",
        "warning_rules",
        "world",
        "world_facts",
    ),
    "adapter": (
        "claude_adapter",
        "claude_agent",
        "claude_sandbox",
        "real_runner",
    ),
    "wiring": (
        "__main__",
        "agents",
        "cli",
    ),
    "debt": (
        "agent_line",
        "report",
    ),
}


class UnreadableModule(Exception):
    pass


class AboveThePackage(Exception):
    pass


def relative_names(node):
    assert isinstance(node, ast.ImportFrom) and node.level, f"relative_names needs a relative import, got {ast.dump(node)}. Fix: pass a relative ImportFrom node."
    if node.level > PACKAGE_LEVEL:
        raise AboveThePackage(node.lineno)
    if node.module is None:
        named = {alias.name for alias in node.names}
    else:
        named = {node.module.split(".")[0]}
    assert all(isinstance(name, str) for name in named), f"the names of {node!r} must be text, got {named!r}"
    return named


def absolute_names(node):
    assert isinstance(node, ast.AST), f"absolute_names needs a syntax node, got {type(node).__name__}. Fix: pass a node of ast.walk."
    named = set()
    if isinstance(node, ast.ImportFrom):
        if node.module == PACKAGE:
            named = {alias.name for alias in node.names}
        elif node.module and node.module.startswith(PACKAGE_PREFIX):
            named = {node.module.split(".")[1]}
    elif isinstance(node, ast.Import):
        named = {alias.name.split(".")[1] for alias in node.names if alias.name.startswith(PACKAGE_PREFIX)}
    assert all(isinstance(name, str) for name in named), f"the names of {node!r} must be text, got {named!r}"
    return named


def modules_named_by(node):
    assert isinstance(node, ast.AST), f"modules_named_by needs a syntax node, got {type(node).__name__}. Fix: pass a node of ast.walk."
    named = relative_names(node) if isinstance(node, ast.ImportFrom) and node.level else absolute_names(node)
    assert isinstance(named, set), f"the names of {node!r} must be a set, got {type(named).__name__}"
    return named


def parsed_module(source_folder, name):
    assert source_folder.is_dir(), f"{source_folder} is not a folder. Fix: pass the package folder."
    assert (source_folder / f"{name}.py").is_file(), f"{name}.py is not in {source_folder}. Fix: pass a module of the package."
    location = f"{SOURCE_FOLDER.as_posix()}/{name}.py"
    try:
        tree = ast.parse((source_folder / f"{name}.py").read_text())
        assert isinstance(tree, ast.Module), f"{location} did not parse to a module"
        return tree
    except SyntaxError as error:
        raise UnreadableModule(f"{location} cannot be parsed: {error.msg} at line {error.lineno}. Rule: every module under {SOURCE_FOLDER.as_posix()} is valid Python. Fix: correct the syntax.") from error


def modules_imported_by(source_folder, name):
    assert source_folder.is_dir(), f"{source_folder} is not a folder. Fix: pass the package folder."
    tree = parsed_module(source_folder, name)
    found = set()
    try:
        for node in ast.walk(tree):
            found |= modules_named_by(node)
    except AboveThePackage as error:
        raise UnreadableModule(f"{SOURCE_FOLDER.as_posix()}/{name}.py has a relative import at line {error.args[0]} that climbs above the package {PACKAGE}. Rule: a module imports only from inside {PACKAGE}. Fix: import a module of {PACKAGE}.") from error
    imported = {module for module in found if (source_folder / f"{module}.py").is_file()}
    assert all((source_folder / f"{module}.py").is_file() for module in imported), f"{name} names a module with no file in {imported}"
    return imported


def unreadable_module_errors(source_folder, files):
    assert source_folder.is_dir(), f"{source_folder} is not a folder. Fix: pass the package folder."
    errors = []
    for name in sorted(files):
        try:
            modules_imported_by(source_folder, name)
        except UnreadableModule as error:
            errors.append(str(error))
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def import_paths(source_folder, name):
    assert (source_folder / f"{name}.py").is_file(), f"{name}.py is not in {source_folder}. Fix: pass a module of the package."
    paths = {name: [name]}
    pending = deque([name])
    while pending:
        module = pending.popleft()
        for imported in sorted(modules_imported_by(source_folder, module)):
            if imported not in paths:
                paths[imported] = [*paths[module], imported]
                pending.append(imported)
    assert paths[name] == [name], f"the path to {name} is {paths[name]}"
    return paths


def closure_of_imports(source_folder, name):
    assert source_folder.is_dir(), f"{source_folder} is not a folder. Fix: pass the package folder."
    closure = set(import_paths(source_folder, name))
    assert name in closure, f"the closure of {name} lost {name}: {sorted(closure)}"
    return closure


def claude_reach(source_folder, name, adapters):
    assert isinstance(adapters, (set, frozenset)), f"adapters must be a set of module names, got {type(adapters).__name__}. Fix: pass a set."
    paths = import_paths(source_folder, name)
    reached = sorted((module for module in paths if module in adapters), key=lambda module: (len(paths[module]), module))
    chain = paths[reached[0]] if reached else None
    assert chain is None or chain[0] == name, f"the chain {chain} does not start at {name}"
    return chain


def list_coverage_errors(files, lists):
    assert set(lists) == set(LIST_NAMES), f"lists must name {LIST_NAMES}, got {sorted(lists)}. Fix: pass MODULE_LISTS."
    errors = []
    for name in sorted(files):
        homes = [list_name for list_name in LIST_NAMES if name in lists[list_name]]
        if not homes:
            choices = ", ".join(f"{list_name} for {LIST_PURPOSE[list_name]}" for list_name in LIST_NAMES)
            errors.append(f"{name} is in no module list. Rule: every module under {SOURCE_FOLDER.as_posix()} is in exactly one list. Fix: add it to one list in MODULE_LISTS in scripts/gates/neutral_core.py: {choices}.")
        elif len(homes) > 1:
            errors.append(f"{name} is in the lists {homes}. Rule: every module is in exactly one list. Fix: keep one.")
    for list_name in LIST_NAMES:
        errors.extend(f"{name} is in the {list_name} list but has no file. Rule: a list names only modules that exist. Fix: remove it from MODULE_LISTS in scripts/gates/neutral_core.py." for name in lists[list_name] if name not in files)
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def reach_errors(source_folder, lists):
    assert set(lists) == set(LIST_NAMES), f"lists must name {LIST_NAMES}, got {sorted(lists)}. Fix: pass MODULE_LISTS."
    errors = []
    adapters = set(lists["adapter"])
    for name in lists["neutral"]:
        chain = claude_reach(source_folder, name, adapters)
        if chain:
            errors.append(f"{name} is listed as neutral and reaches {chain[-1]} through {CHAIN_SEPARATOR.join(chain)}. Rule: neutral modules never import Claude-only code. Fix: pass the Claude part in as an argument, or move the module to wiring or debt with a reason.")
    for name in lists["debt"]:
        if not claude_reach(source_folder, name, adapters):
            errors.append(f"{name} is listed as debt and reaches no Claude-only module. Rule: the debt list holds only modules that still reach Claude-only code. Fix: move {name} to the neutral list.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def neutral_core_errors(root, lists):
    source_folder = root / SOURCE_FOLDER
    assert source_folder.is_dir(), f"{source_folder} is not a folder. Fix: pass the repository root."
    assert set(lists) == set(LIST_NAMES), f"lists must name {LIST_NAMES}, got {sorted(lists)}. Fix: pass MODULE_LISTS."
    files = {path.stem for path in source_folder.glob("*.py")}
    coverage = list_coverage_errors(files, lists)
    if coverage:
        return coverage
    unreadable = unreadable_module_errors(source_folder, files)
    if unreadable:
        return unreadable
    errors = reach_errors(source_folder, lists)
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


def registered_neutral_core_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert MODULE_LISTS["neutral"], "the neutral list is empty. Rule: a gate with no neutral modules proves nothing. Fix: list them."
    return neutral_core_errors(root, MODULE_LISTS)


CHECKS = {"neutral-core-has-no-claude-imports": registered_neutral_core_errors}
