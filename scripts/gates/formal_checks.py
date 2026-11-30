import json
import re
from fnmatch import fnmatch
from pathlib import Path

CONTRACT_FILE = Path("docs") / "contract.md"
CONTRACT_TITLE = re.compile(r"^# willitharness: domain contract \((v\d+\.\d+)\)", re.MULTILINE)
VERSION_MENTION = re.compile(r"(?:contract(?:\.md`)?\s+\(?|CONTRACT_VERSION = \")(v\d+\.\d+)")
VERSIONED_FILES = (
    Path("formal") / "tla" / "README.md",
    Path("formal") / "lean" / "README.md",
    Path("formal") / "lean" / "check_lean.py",
)

LEAN_DIRECTORY = Path("formal") / "lean"
TLA_DIRECTORY = Path("formal") / "tla"
README_FILES = (TLA_DIRECTORY / "README.md", LEAN_DIRECTORY / "README.md")
PROVEN_DIRECTORY = LEAN_DIRECTORY / "Willitharness"
WRONG_FILE = LEAN_DIRECTORY / "WrongVariants.lean"
PROBES_FILE = TLA_DIRECTORY / "Probes.tla"
SPEC_FILE = TLA_DIRECTORY / "WillItHarness.tla"
NEGATIVE_OUTPUT_FILE = Path("formal") / "negative-control-output.txt"
IGNORE_FILE = Path(".gitignore")
THEOREM_LINE = re.compile(r"^theorem ", re.MULTILINE)
PROBE_LINE = re.compile(r"^Never\w+ ==", re.MULTILINE)
MUTANT_TAG = re.compile(r"\(\* MUT:(\w+) \*\)")
MISMATCH_MARK = "[MISMATCH]"
ABORT_T2_RUNS = 1
THEOREM_COUNT = re.compile(r"\b(\d+) (?:wrong )?theorems?\b")
REPORTED_COUNT = re.compile(r"\b(\d+) of (\d+) reported")
MISMATCH_COUNT = re.compile(r"\b(\d+) rows MISMATCH")
PROBE_COUNT = re.compile(r"\b(\d+) probes|All (\d+) were violated")
MUTANT_COUNT = re.compile(r"\b(\d+) (?:mutant specs|bugs)")
RUN_COUNT = re.compile(r"\b(\d+) of (\d+) runs|\b[Aa]ll (\d+) runs")
TABLE_PAIR = re.compile(r"`(\w+_table\.json)` \((\d+)(?: rows)?\)")
TABLE_NAME = re.compile(r"\b(\w+_table\.json)\b")
ROW_COUNT = re.compile(r"\b(\d+) rows\b(?! MISMATCH)")
MUTANT_HEADER = "| Mutant |"
PATH_TOKEN = re.compile(r"`([^`]+)`")
FILE_SUFFIXES = (".lean", ".json", ".py", ".tla", ".cfg", ".md", ".txt")
FORMAL_PREFIX = "formal/"
FORMAL_PATH = re.compile(r"`(formal/[^`]+)`")
GENERATED_WORDS = ("generated", "ignored by git")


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


def theorem_count(text):
    assert isinstance(text, str), f"theorem_count needs text, got {type(text).__name__}. Fix: pass the file contents."
    assert text.strip(), "theorem_count got empty text. Rule: a proof file has content. Fix: restore the file."
    return len(THEOREM_LINE.findall(text))


def formal_facts(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    proven = sorted((root / PROVEN_DIRECTORY).glob("*.lean"))
    assert proven, f"{PROVEN_DIRECTORY} holds no Lean file. Rule: the theorem count comes from there. Fix: restore the proofs."
    mutants = set(MUTANT_TAG.findall((root / SPEC_FILE).read_text()))
    probes = len(PROBE_LINE.findall((root / PROBES_FILE).read_text()))
    scenarios = len(list((root / TLA_DIRECTORY).glob("*.cfg")))
    tables = {path.name: len(json.loads(path.read_text())) for path in (root / LEAN_DIRECTORY).glob("*_table.json")}
    return {
        "theorems": sum(theorem_count(path.read_text()) for path in proven),
        "wrong theorems": theorem_count((root / WRONG_FILE).read_text()),
        "probes": probes,
        "mutants": len(mutants),
        "mutant ids": mutants,
        "runs": scenarios + ABORT_T2_RUNS + probes + len(mutants),
        "mismatch rows": (root / NEGATIVE_OUTPUT_FILE).read_text().count(MISMATCH_MARK),
        "tables": tables,
    }


def stated_numbers(line):
    assert isinstance(line, str), f"stated_numbers needs a line of text, got {type(line).__name__}. Fix: pass one README line."
    lowered = line.lower()
    theorems = "wrong theorems" if "wrong" in lowered else "theorems"
    pairs = [(found, theorems) for found in THEOREM_COUNT.findall(line)]
    pairs += [(number, "theorems") for found in REPORTED_COUNT.findall(line) for number in found]
    pairs += [(found, "mismatch rows") for found in MISMATCH_COUNT.findall(line)]
    pairs += [(number, "probes") for found in PROBE_COUNT.findall(line) for number in found if number]
    pairs += [(found, "mutants") for found in MUTANT_COUNT.findall(line)]
    pairs += [(number, "runs") for found in RUN_COUNT.findall(line) for number in found if number]
    assert all(number.isdigit() for number, _ in pairs), f"a stated count must be digits, got {pairs!r}. Fix: correct the pattern."
    return pairs


def count_errors(path, text, facts):
    assert isinstance(text, str) and "tables" in facts, f"count_errors needs text and formal_facts output, got {type(text).__name__} and {sorted(facts)}. Fix: pass both."
    assert isinstance(path, Path), f"path must be a Path, got {path!r}. Fix: pass a Path from README_FILES."
    errors = []
    for number, line in enumerate(text.splitlines(), start=1):
        for stated, key in stated_numbers(line):
            if int(stated) != facts[key]:
                errors.append(f"{path}:{number} says {stated} {key}, but the files hold {facts[key]}. Rule: a stated count equals its source. Fix: correct the number or delete it.")
        for name, stated in TABLE_PAIR.findall(line):
            if name in facts["tables"] and int(stated) != facts["tables"][name]:
                errors.append(f"{path}:{number} says {name} has {stated} rows, but the file holds {facts['tables'][name]}. Rule: a stated row count equals its JSON file. Fix: correct the number or delete it.")
    return errors


def table_row_errors(path, text, facts):
    assert isinstance(text, str) and "tables" in facts, f"table_row_errors needs text and formal_facts output, got {type(text).__name__} and {sorted(facts)}. Fix: pass both."
    assert isinstance(path, Path), f"path must be a Path, got {path!r}. Fix: pass a Path from README_FILES."
    units = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("  ") and units:
            units[-1][1] += "\n" + line
        else:
            units.append([number, line])
    errors = []
    for number, unit in units:
        names = set(TABLE_NAME.findall(unit))
        if len(names) == 1 and next(iter(names)) in facts["tables"]:
            name = next(iter(names))
            errors += [
                f"{path}:{number} says {stated} rows for {name}, but the file holds {facts['tables'][name]}. Rule: a stated row count equals its JSON file. Fix: correct the number or delete it."
                for stated in ROW_COUNT.findall(unit)
                if int(stated) != facts["tables"][name]
            ]
    return errors


def mutant_table_ids(text):
    assert isinstance(text, str), f"mutant_table_ids needs text, got {type(text).__name__}. Fix: pass the README text."
    lines = text.splitlines()
    if MUTANT_HEADER not in " ".join(line[:len(MUTANT_HEADER)] for line in lines):
        return None
    start = next(number for number, line in enumerate(lines) if line.startswith(MUTANT_HEADER))
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        rows.append(line.split("|")[1].strip())
    assert all(rows), f"a mutant row has an empty id in {rows!r}. Fix: name each mutant."
    return start + 1, set(rows)


def mutant_id_errors(path, text, facts):
    assert isinstance(text, str) and "mutant ids" in facts, f"mutant_id_errors needs text and formal_facts output, got {type(text).__name__} and {sorted(facts)}. Fix: pass both."
    assert isinstance(path, Path), f"path must be a Path, got {path!r}. Fix: pass a Path from README_FILES."
    table = mutant_table_ids(text)
    if table is None or table[1] == facts["mutant ids"]:
        return []
    return [f"{path}:{table[0]} lists mutants {sorted(table[1])}, but the spec tags {sorted(facts['mutant ids'])}. Rule: the mutant table equals the MUT tags. Fix: correct the table."]


def ignored_by_git(root, relative):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert isinstance(relative, Path), f"relative must be a Path, got {relative!r}. Fix: pass a Path from named_paths."
    patterns = [line for line in (root / IGNORE_FILE).read_text().splitlines() if line and not line.startswith("#")]
    shown = (relative.as_posix(), relative.as_posix() + "/")
    return any(fnmatch(name, pattern) or name.startswith(pattern) for name in shown for pattern in patterns)


def named_paths(path, line):
    assert isinstance(path, Path), f"path must be a Path, got {path!r}. Fix: pass a Path from README_FILES."
    assert isinstance(line, str), f"named_paths needs a line of text, got {type(line).__name__}. Fix: pass one README line."
    folder = path.parent
    cells = line.split("|")
    first = PATH_TOKEN.findall(cells[1]) if line.startswith("|") and len(cells) > 2 else []
    local = [folder / token for token in first if not token.startswith(FORMAL_PREFIX) and (token.endswith(FILE_SUFFIXES) or token.endswith("/"))]
    return local + [Path(token) for token in FORMAL_PATH.findall(line)]


def file_errors(root, path, text):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert isinstance(path, Path) and isinstance(text, str), f"file_errors needs a Path and text, got {path!r} and {type(text).__name__}. Fix: pass both."
    errors = []
    for number, line in enumerate(text.splitlines(), start=1):
        generated = all(word in line.lower() for word in GENERATED_WORDS)
        for named in named_paths(path, line):
            if (root / named).exists() or (generated and ignored_by_git(root, named)):
                continue
            errors.append(f"{path}:{number} names {named.as_posix()}, which does not exist. Rule: a listed file exists, or its row says it is generated and ignored by git, and .gitignore ignores it. Fix: delete the claim.")
    return errors


def number_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    assert README_FILES, "no README is named. Rule: the check names the formal READMEs. Fix: restore README_FILES."
    facts = formal_facts(root)
    errors = []
    for path in README_FILES:
        text = (root / path).read_text()
        errors += count_errors(path, text, facts) + table_row_errors(path, text, facts)
        errors += mutant_id_errors(path, text, facts) + file_errors(root, path, text)
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


CHECKS = {
    "formal-headers": header_errors,
    "formal-numbers": number_errors,
}
