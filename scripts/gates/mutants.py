import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from mutant_tables import ANY_PLATFORM, MODULES, PLATFORMS

REPO_ROOT = Path(__file__).resolve().parents[2]
EXIT_ALL_KILLED = 0
EXIT_SURVIVED = 1
EXIT_BASELINE_BROKEN = 2
ALL_MODULES = "all"
PYTEST_PASSED = 0
PYTEST_TESTS_FAILED = 1
PYTEST_NO_TESTS = 5
REPORT_NAME = "pytest-report.xml"
TESTCASE_TAG = "testcase"
FAILURE_TAG = "failure"
VERDICT_KILLED = "killed"
VERDICT_SURVIVED = "survived"
VERDICT_KILLED_AFTER_ABNORMAL_EXIT = "killed after abnormal exit"
VERDICT_BROKEN = "broken"
COPIED_DIRECTORIES = ("src", "scripts", "fixtures")
IMPORT_PATHS = ("src", "scripts", "scripts/gates", "scripts/site")
GOLDEN_RELATIVE = Path("formal") / "lean"
SUPPORT_DIRECTORY = Path("tests") / "support"
MAX_DEFAULT_JOBS = 8
SINGLE_JOB = 1
OUTPUT_TAIL_LINES = 40


def mutated_text(text, old, new):
    assert old, "mutated_text got an empty target. Rule: an empty target matches everywhere. Fix: name the text to replace."
    assert text.count(old) == 1, (
        "target %r occurs %d times, not once. Rule: a mutant changes one place. "
        "Fix: lengthen the target until it is unique." % (old, text.count(old))
    )
    return text.replace(old, new)


def copy_sources(destination):
    assert not any(destination.iterdir()), f"{destination} is not empty. Rule: each mutant gets a clean copy. Fix: pass a new directory."
    for name in COPIED_DIRECTORIES:
        shutil.copytree(REPO_ROOT / name, destination / name, ignore=shutil.ignore_patterns("__pycache__"))
    golden = destination / GOLDEN_RELATIVE
    golden.mkdir(parents=True)
    for table in (REPO_ROOT / GOLDEN_RELATIVE).glob("*.json"):
        shutil.copy2(table, golden / table.name)
    assert (destination / "src" / "willitharness").is_dir(), f"the copy in {destination} has no willitharness package"
    assert any(golden.iterdir()), f"the copy in {destination} has no golden tables. Rule: conformance tests read them. Fix: check {REPO_ROOT / GOLDEN_RELATIVE}."


def run_tests(source_root, tests):
    assert tests, "run_tests got no test paths. Rule: a run needs tests. Fix: name at least one path."
    assert source_root.is_dir(), f"{source_root} is not a directory. Fix: pass the copied source root."
    paths = os.pathsep.join([*(str(source_root / name) for name in IMPORT_PATHS), str(REPO_ROOT / SUPPORT_DIRECTORY)])
    command = [
        sys.executable, "-m", "pytest", *tests, "-x", "-q", "-p", "no:cacheprovider",
        "-o", "pythonpath=" + paths.replace(os.pathsep, " "), "--junitxml=" + str(source_root / REPORT_NAME),
    ]
    return subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True)


def output_tail(result):
    assert isinstance(result, subprocess.CompletedProcess), f"output_tail needs a finished process, got {result!r}. Fix: pass the result of run_tests."
    lines = (result.stdout + result.stderr).splitlines()
    tail = "\n".join(lines[-OUTPUT_TAIL_LINES:])
    assert len(tail.splitlines()) <= OUTPUT_TAIL_LINES, f"output_tail returned more than {OUTPUT_TAIL_LINES} lines: {tail!r}"
    return tail


def failed_testcase_count(report_text):
    assert report_text is None or isinstance(report_text, str), f"failed_testcase_count needs the report text or None, got {report_text!r}. Fix: pass the file text."
    if report_text is None:
        return 0
    try:
        root = ElementTree.fromstring(report_text)
    except ElementTree.ParseError:
        return 0
    count = sum(1 for case in root.iter(TESTCASE_TAG) if case.find(FAILURE_TAG) is not None)
    assert count >= 0, f"failed_testcase_count returned {count}. Rule: a count is not negative. Fix: count each failed test case once."
    return count


def run_verdict(code, report_text):
    assert isinstance(code, int), f"run_verdict needs the exit code, got {code!r}. Fix: pass the returncode of run_tests."
    assert report_text is None or isinstance(report_text, str), f"run_verdict needs the report text or None, got {report_text!r}. Fix: pass the file text."
    if code == PYTEST_TESTS_FAILED:
        return VERDICT_KILLED
    if code in (PYTEST_PASSED, PYTEST_NO_TESTS):
        return VERDICT_SURVIVED
    if code < 0 and failed_testcase_count(report_text) > 0:
        return VERDICT_KILLED_AFTER_ABNORMAL_EXIT
    return VERDICT_BROKEN


def is_killed(source_root, tests, mutant):
    name, relative_path, old, new = mutant
    target = source_root / relative_path
    assert target.is_file(), f"mutant {name} names {relative_path}, which is not in the copy. Fix: correct the path in the table."
    assert old != new, f"mutant {name} replaces the text with itself. Rule: a mutant changes behaviour. Fix: correct the table."
    target.write_text(mutated_text(target.read_text(), old, new))
    result = run_tests(source_root, tests)
    code = result.returncode
    report = source_root / REPORT_NAME
    verdict = run_verdict(code, report.read_text() if report.is_file() else None)
    assert verdict != VERDICT_BROKEN, (
        f"pytest exited {code} on mutant {name}. Rule: only a failed test in the pytest report kills a mutant; any other code "
        f"means the mutant broke the import or the run. Fix: change the mutant so the code still imports. Last pytest output:\n{output_tail(result)}"
    )
    if verdict == VERDICT_KILLED_AFTER_ABNORMAL_EXIT:
        print(f"mutant {name} killed through exit code {code}", flush=True)
    return verdict != VERDICT_SURVIVED


def positive_int(text):
    assert isinstance(text, str), f"positive_int needs the command line text, got {text!r}. Rule: argparse passes text. Fix: pass a string."
    value = int(text)
    if value < SINGLE_JOB:
        raise argparse.ArgumentTypeError(f"{value} is below {SINGLE_JOB}. Rule: at least one worker runs the mutants. Fix: pass {SINGLE_JOB} or more.")
    assert isinstance(value, int) and value >= SINGLE_JOB, f"positive_int returned {value!r}. Rule: a worker count is a whole number from {SINGLE_JOB}. Fix: refuse smaller values."
    return value


def default_jobs(cpu_count):
    assert MAX_DEFAULT_JOBS >= SINGLE_JOB, f"the cap is {MAX_DEFAULT_JOBS}, below {SINGLE_JOB}. Rule: at least one worker runs. Fix: raise MAX_DEFAULT_JOBS."
    jobs = min(MAX_DEFAULT_JOBS, cpu_count or SINGLE_JOB)
    assert jobs >= SINGLE_JOB, f"default_jobs computed {jobs}. Rule: at least one worker runs the mutants. Fix: restore the minimum of {SINGLE_JOB}."
    return jobs


def mutant_survives(tests, mutant):
    assert tests, "mutant_survives got no test paths. Rule: a run needs tests. Fix: name at least one path."
    assert len(mutant) == len(("name", "path", "old", "new")), f"mutant {mutant!r} must hold name, path, old and new. Fix: correct the table row."
    with tempfile.TemporaryDirectory(prefix="mutants-") as directory:
        workspace = Path(directory)
        copy_sources(workspace)
        return not is_killed(workspace, tests, mutant)


def run_mutants(mutants, jobs, survives, make_pool):
    assert mutants, f"run_mutants got mutants {mutants!r}. Rule: a run needs rows. Fix: pass the module's rows."
    assert jobs >= SINGLE_JOB and callable(survives) and callable(make_pool), f"run_mutants got jobs {jobs!r}, survives {survives!r}, make_pool {make_pool!r}. Fix: pass a count and two functions."
    killed = 0
    with make_pool(max_workers=jobs) as pool:
        for mutant, survived in zip(mutants, pool.map(survives, mutants)):
            print(("SURVIVED " if survived else "killed   ") + mutant[0], flush=True)
            killed += 0 if survived else 1
    assert 0 <= killed <= len(mutants), f"run_mutants counted {killed} killed among {len(mutants)}. Rule: a count stays within the rows. Fix: count each row once."
    return killed


def run_module(module, tests_override, jobs=SINGLE_JOB):
    assert module in MODULES, f"unknown module {module!r}. Fix: use one of {sorted(MODULES)}."
    assert jobs >= SINGLE_JOB, f"run_module got {jobs} jobs. Rule: at least one worker runs the mutants. Fix: pass {SINGLE_JOB} or more."
    default_tests, mutants = MODULES[module]
    tests = tests_override or list(default_tests)
    missing = [path for path in tests if not (REPO_ROOT / path).exists()]
    assert not missing, f"test paths {missing} do not exist. Rule: a gate runs real tests. Fix: pass existing paths."
    assert mutants, f"module {module} has no mutants. Rule: a gate with no mutants proves nothing. Fix: add them to the table."
    with tempfile.TemporaryDirectory(prefix="mutants-baseline-") as directory:
        baseline = Path(directory)
        copy_sources(baseline)
        baseline_result = run_tests(baseline, tests)
    baseline_verdict = run_verdict(baseline_result.returncode, None)
    if baseline_verdict != VERDICT_SURVIVED:
        print(output_tail(baseline_result))
        print(f"baseline: pytest exited {baseline_result.returncode} on unmutated code. Rule: a mutant is killed only by a test that passes without it. Fix: make the tests pass first.")
        return EXIT_BASELINE_BROKEN
    killed = run_mutants(mutants, jobs, partial(mutant_survives, tests), ThreadPoolExecutor)
    print("mutants killed: %d/%d" % (killed, len(mutants)))
    return EXIT_ALL_KILLED if killed == len(mutants) else EXIT_SURVIVED


def skipped_modules(names, platform):
    assert isinstance(names, list), f"names must be a list, got {names!r}. Fix: pass module names."
    assert all(name in PLATFORMS for name in names), f"unknown module in {names!r}. Fix: use one of {sorted(PLATFORMS)}."
    return [name for name in names if PLATFORMS[name] not in (ANY_PLATFORM, platform)]


def skipped_line(skipped):
    assert isinstance(skipped, list), f"skipped must be a list, got {skipped!r}. Fix: pass module names."
    assert all(isinstance(name, str) for name in skipped), f"every skipped name must be text, got {skipped!r}"
    return "skipped modules: " + ", ".join(skipped)


def main(argv, platform, runner):
    assert isinstance(argv, list), f"main needs a list of arguments, got {argv!r}. Fix: pass sys.argv[1:]."
    assert all(isinstance(item, str) for item in argv), f"every argument must be text, got {argv!r}"
    parser = argparse.ArgumentParser(prog="mutants")
    parser.add_argument("module", choices=[*sorted(MODULES), ALL_MODULES])
    parser.add_argument("--tests", nargs="+")
    parser.add_argument("--jobs", type=positive_int, default=default_jobs(os.cpu_count()))
    arguments = parser.parse_args(argv)
    names = sorted(MODULES) if arguments.module == ALL_MODULES else [arguments.module]
    skipped = skipped_modules(names, platform)
    codes = []
    for name in names:
        if arguments.module == ALL_MODULES:
            print(f"== {name}")
        if name in skipped:
            print(f"skipped {name}: needs {PLATFORMS[name]}")
        else:
            codes.append(runner(name, arguments.tests, arguments.jobs))
    if arguments.module == ALL_MODULES and skipped:
        print(skipped_line(skipped))
    return max(codes, default=EXIT_ALL_KILLED)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.platform, run_module))
