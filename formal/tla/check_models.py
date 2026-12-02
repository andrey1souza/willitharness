#!/usr/bin/env python3
"""Run TLC on every willitharness model and check what each one must say.

Scenarios must pass. Probes must be violated, which proves their state is reachable.
Mutants must be violated on exactly the invariant they break, which proves the
invariant can fail. Exit code 1 on any mismatch.
"""
import argparse
import hashlib
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from willitharness.paths import PathOutsideRoot, inside

HERE = Path(__file__).resolve().parent
GENERATED = HERE / "generated"
SPEC_MODULE = "WillItHarness"
PROBES_MODULE = "Probes"
AUDIT_MODULE = "AuditPipeline"
AUDIT_PROBES_MODULE = "AuditProbes"
AUDIT_FOLDER = "audit"
DEFAULT_JAR = Path.home() / ".cache/tlalings/tla2tools.jar"
TLA_JAR_SHA256 = "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"
DEFAULT_JAVA = "/opt/homebrew/opt/openjdk/bin/java"
TLC_HEAP = "-Xmx1g"
TLC_WORKERS = "2"
TLC_TIMEOUT_SECONDS = 240
TAIL_LINES = 8
TEMPORAL = "TEMPORAL"
PASS = "pass"
VIOLATION = "violation"

SCENARIOS = ("nominal", "budget_tight", "unusable", "unknown_reach", "abort", "world_change", "two_tasks",
             "resume", "resume_big", "resume_world", "resume_abort")

PROBES = (
    ("NeverBudgetStopped", "budget_tight"),
    ("NeverReported", "nominal"),
    ("NeverUnusableRun", "unusable"),
    ("NeverTimeout", "unusable"),
    ("NeverExtraAttempt", "unusable"),
    ("NeverAttemptCapReached", "unusable"),
    ("NeverNoiseOk", "nominal"),
    ("NeverNoiseTooHigh", "nominal"),
    ("NeverNoiseUnmeasured", "budget_tight"),
    ("NeverNoPairReported", "nominal"),
    ("NeverEffectReported", "nominal"),
    ("NeverWithheldForUnknown", "unknown_reach"),
    ("NeverAborted", "abort"),
    ("NeverAbortAfterVerdict", "abort"),
    ("NeverAnalyzed", "nominal"),
    ("NeverCompleteWithShortCell", "unusable"),
    ("NeverReachMasked", "nominal"),
    ("NeverWorldChanged", "world_change"),
    ("NeverStartBlockedByWorld", "world_change"),
    ("NeverResumed", "resume"),
    ("NeverStoppedAgain", "resume_big"),
    ("NeverCompleteAfterResume", "resume"),
    ("NeverStoppedWorldChanged", "resume_world"),
)

MUTANTS = (
    ("L1", "nominal", "property",
     '    /\\ planState \\in {"WorldValidated", "ReachabilityChecked", "Running"}', "L1"),
    ("L1w", "world_change", "property", "    /\\ TRUE", "L1"),
    ("L2", "budget_tight", "invariant", "BudgetAllows == TRUE", "L2"),
    ("L3", "unusable", "property",
     '    /\\ unusable\' = [unusable EXCEPT ![c] = IF o = "unusable" THEN @ + 1 ELSE IF @ > 0 THEN @ - 1 ELSE @]', "L3"),
    ("L4", "nominal", "invariant", "               /\\ usable[c] < Reps", "L4"),
    ("L5", "nominal", "invariant", '    /\\ planState \\in {"Running", "Analyzed"}', "L5"),
    ("L6", "unusable", "invariant",
     "    /\\ reportedN' = [a \\in Arms |-> UsableCount(a) + UnusableCount(a)]", "L6"),
    ("L7", "unknown_reach", "invariant", '    IF FALSE THEN "Withheld"', "L7"),
    ("L8", "nominal", "invariant", '    ELSE IF TRUE THEN "Reported"', "L8"),
    ("L9", "unusable", "invariant", "               /\\ TRUE", "L9"),
    ("abort", "abort", "invariant", '    /\\ planState \\notin {"Reported", "Aborted"}', "AbortBeforeAnalyzed"),
    ("W3", "world_change", "property",
     '    /\\ reach\' = [a \\in Arms |-> "none"]\n    /\\ UNCHANGED <<planArms, endedBy, runVars, verdictVars, timeouts, budget, resumes>>', "W3"),
    ("RA", "resume_big", "property",
     '    /\\ planState \\in {"BudgetStopped", "Complete"}', "L10"),
    ("RB", "resume", "property", "    /\\ b \\in 0..MaxBudget", "L11"),
    ("RC", "resume", "invariant", "    /\\ endedBy' = endedBy", "L12"),
    ("RD", "resume_world", "property", "    /\\ TRUE", "L10"),
    ("T", "unusable", "property", "    /\\ cost' = [cost EXCEPT ![c] = @]", "TimeoutCharges"),
)

AUDIT_SCENARIOS = ("nominal", "denied", "timeout", "cap_tight", "two_plans", "no_optin")

AUDIT_PROBES = (
    ("NeverFreeReported", "nominal"),
    ("NeverRunStarts", "nominal"),
    ("NeverPaidReport", "nominal"),
    ("NeverRunTimesOut", "timeout"),
    ("NeverRunDenied", "denied"),
    ("NeverCapReachedExactly", "cap_tight"),
    ("NeverTwoPlans", "two_plans"),
)

AUDIT_MUTANTS = (
    ("A_RO1", "nominal", "invariant", "IntruderWrites == TRUE", "NoWrite"),
    ("A_RO3", "nominal", "invariant", "IntruderApplies == TRUE", "NeverApplied"),
    ("A_SC1", "nominal", "invariant", "MayStart(p) == p \\in planned", "NoSpendWithoutOptIn"),
    ("A_SC2", "nominal", "invariant", "CapCoversPlan(cap) == TRUE", "CapCoversWorstCase"),
    ("A_SC3", "cap_tight", "invariant", "Affordable == spent + RunCap <= optCap", "SpendWithinCap"),
    ("A_SC4", "nominal", "property", "    /\\ freeReport' = Rewritten", "SC4"),
    ("A_FreeNeedsRun", "nominal", "invariant", "FreeReportMayRun == paid > 0", "FreeNeverNeedsPaid"),
    ("A_T", "timeout", "invariant", "    /\\ spent' = spent", "SpendWithinCap"),
    ("A_SC6", "two_plans", "property", "OptInHeld(p) == optCap > 0", "SC6"),
    ("A_SC5", "denied", "invariant", "    /\\ freeReport' = Rewritten", "DeniedStillReports"),
)
KINDS = ("invariant", "property")
EXPECTED_VERDICTS = (PASS, VIOLATION, "error", "timeout")


@dataclass(frozen=True)
class Run:
    name: str
    module: str
    module_text: str
    cfg_text: str
    expected: str
    expected_property: str = ""


@dataclass(frozen=True)
class Result:
    verdict: str
    property_name: str
    generated: int
    distinct: int
    seconds: float
    tail: str


def read_text(name, folder=""):
    assert name and "/" not in name, f"read_text needs a plain file name in {HERE}, got {name!r}. Fix: pass the name only."
    assert folder in ("", AUDIT_FOLDER), f"folder {folder!r} is not a model folder. Fix: use '' or {AUDIT_FOLDER!r}."
    text = (HERE / folder / name).read_text()
    assert text.strip(), f"{name} is empty. Rule: every model file has content. Fix: restore the file."
    return text


def constants_block(cfg_text):
    assert "CONSTANTS" in cfg_text, f"the cfg has no CONSTANTS block: {cfg_text[:60]!r}. Fix: restore the scenario cfg."
    assert cfg_text.strip(), "the cfg is empty. Fix: restore the scenario cfg."
    kept = []
    for line in cfg_text.splitlines():
        if line.startswith(("INVARIANT", "PROPERT")):
            break
        kept.append(line)
    block = "\n".join(kept) + "\n"
    assert "INVARIANT" not in block and "PROPERT" not in block, f"the constants block kept a checked name: {block!r}"
    return block


def cfg_checking(scenario, kind, name, folder=""):
    assert kind in KINDS, f"kind {kind!r} is not one of {KINDS}. Fix: use invariant or property."
    assert name, f"cfg_checking needs the name of what to check in {scenario}. Fix: pass the name."
    keyword = "INVARIANT" if kind == "invariant" else "PROPERTY"
    text = constants_block(read_text(f"{scenario}.cfg", folder)) + f"{keyword}\n    {name}\n"
    assert text.rstrip().endswith(name), f"the cfg for {scenario} does not end with {name}: {text[-60:]!r}"
    return text


def mutate(source, mutant_id, new_line, spec_module):
    marker = f"(* MUT:{mutant_id} *)"
    lines = source.splitlines(keepends=True)
    hits = [index for index, line in enumerate(lines) if marker in line]
    assert len(hits) == 1, f"marker {marker} appears on {len(hits)} lines"
    lines[hits[0]] = new_line + "\n"
    mutated = "".join(lines)
    header = f"---- MODULE {spec_module} ----"
    assert mutated.count(header) == 1, "module header not found exactly once"
    mutated = mutated.replace(header, f"---- MODULE Mutant_{mutant_id} ----")
    assert mutated != source, f"mutant {mutant_id} changed nothing"
    return mutated


def audit_runs():
    spec_text = read_text(f"{AUDIT_MODULE}.tla")
    assert f"---- MODULE {AUDIT_MODULE} ----" in spec_text, f"{AUDIT_MODULE}.tla has no module header. Fix: restore the header."
    runs = [Run(f"audit scenario {name}", AUDIT_MODULE, spec_text, read_text(f"{name}.cfg", AUDIT_FOLDER), PASS)
            for name in AUDIT_SCENARIOS]
    probes_text = read_text(f"{AUDIT_PROBES_MODULE}.tla")
    for name, scenario in AUDIT_PROBES:
        runs.append(Run(f"audit probe {name} in {scenario}", AUDIT_PROBES_MODULE, probes_text,
                        cfg_checking(scenario, "invariant", name, AUDIT_FOLDER), VIOLATION, name))
    for mutant_id, scenario, kind, new_line, broken in AUDIT_MUTANTS:
        module = f"Mutant_{mutant_id}"
        runs.append(Run(f"audit mutant {mutant_id} in {scenario}", module,
                        mutate(spec_text, mutant_id, new_line, AUDIT_MODULE),
                        cfg_checking(scenario, kind, broken, AUDIT_FOLDER), VIOLATION, broken))
    assert len(runs) == len(AUDIT_SCENARIOS) + len(AUDIT_PROBES) + len(AUDIT_MUTANTS), f"audit run count is {len(runs)}"
    return runs


def build_runs():
    spec_text = read_text(f"{SPEC_MODULE}.tla")
    runs = [Run(f"scenario {name}", SPEC_MODULE, spec_text, read_text(f"{name}.cfg"), PASS) for name in SCENARIOS]
    runs.append(Run("scenario abort: T2 fails when abort is allowed", SPEC_MODULE, spec_text,
                    cfg_checking("abort", "property", "T2"), VIOLATION, TEMPORAL))
    probes_text = read_text(f"{PROBES_MODULE}.tla")
    for name, scenario in PROBES:
        runs.append(Run(f"probe {name} in {scenario}", PROBES_MODULE, probes_text,
                        cfg_checking(scenario, "invariant", name), VIOLATION, name))
    for mutant_id, scenario, kind, new_line, broken in MUTANTS:
        module = f"Mutant_{mutant_id}"
        runs.append(Run(f"mutant {mutant_id} in {scenario}", module, mutate(spec_text, mutant_id, new_line, SPEC_MODULE),
                        cfg_checking(scenario, kind, broken), VIOLATION, broken))
    runs += audit_runs()
    names = [run.name for run in runs]
    assert len(set(names)) == len(names), f"run names must be distinct, got duplicates in {names}"
    expected = len(SCENARIOS) + 1 + len(PROBES) + len(MUTANTS) + len(AUDIT_SCENARIOS) + len(AUDIT_PROBES) + len(AUDIT_MUTANTS)
    assert len(runs) == expected, f"unexpected run count {len(runs)}, expected {expected}"
    return runs


def parse_output(output):
    assert isinstance(output, str), f"TLC output must be text, got {type(output).__name__}. Fix: decode the output."
    assert output.strip(), "TLC printed nothing. Rule: a run always prints a result. Fix: check the java path and the jar."
    counts = re.search(r"([\d,]+) states generated, ([\d,]+) distinct states found", output)
    generated, distinct = (int(group.replace(",", "")) for group in counts.groups()) if counts else (0, 0)
    assert generated >= distinct >= 0, f"TLC reported {generated} generated and {distinct} distinct states"
    if "No error has been found" in output:
        return PASS, "", generated, distinct
    named = re.search(r"(?:Invariant|Action property) (\w+) is violated", output)
    if named:
        return VIOLATION, named.group(1), generated, distinct
    if "Temporal properties were violated" in output:
        return VIOLATION, TEMPORAL, generated, distinct
    return "error", "", generated, distinct


def keep_generated(run):
    assert run.cfg_text.strip(), f"run {run.name} has an empty cfg. Fix: build the cfg before keeping it."
    assert run.expected in (PASS, VIOLATION), f"run {run.name} expects {run.expected!r}. Fix: use pass or violation."
    if run.expected == PASS and run.module in (SPEC_MODULE, AUDIT_MODULE):
        return
    GENERATED.mkdir(exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", run.name).strip("_")
    (GENERATED / f"{slug}.cfg").write_text(run.cfg_text)
    if run.module.startswith("Mutant_"):
        (GENERATED / f"{run.module}.tla").write_text(run.module_text)


def execute(run, jar, java):
    assert jar.is_file(), f"the TLA tools jar {jar} does not exist. Fix: pass --jar with the path of tla2tools.jar."
    assert run.module_text.strip(), f"run {run.name} has an empty module. Fix: build the module text first."
    keep_generated(run)
    with tempfile.TemporaryDirectory(prefix="willitharness-tlc-") as directory:
        work = Path(directory)
        (work / f"{SPEC_MODULE}.tla").write_text(read_text(f"{SPEC_MODULE}.tla"))
        (work / f"{AUDIT_MODULE}.tla").write_text(read_text(f"{AUDIT_MODULE}.tla"))
        (work / f"{run.module}.tla").write_text(run.module_text)
        (work / "run.cfg").write_text(run.cfg_text)
        command = [java, "-XX:+UseParallelGC", TLC_HEAP, "-cp", str(jar), "tlc2.TLC", "-workers", TLC_WORKERS,
                   "-metadir", str(work / "states"), "-config", "run.cfg", f"{run.module}.tla"]
        started = time.monotonic()
        try:
            done = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=TLC_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            return Result("timeout", "", 0, 0, time.monotonic() - started, "")
        output = done.stdout + done.stderr
    verdict, property_name, generated, distinct = parse_output(output)
    tail = "\n".join(output.strip().splitlines()[-TAIL_LINES:])
    assert verdict in EXPECTED_VERDICTS, f"unknown verdict {verdict!r} for run {run.name}"
    return Result(verdict, property_name, generated, distinct, time.monotonic() - started, tail)


def matches(run, result):
    assert run.expected in (PASS, VIOLATION), f"run {run.name} expects {run.expected!r}. Fix: use pass or violation."
    assert result.verdict in EXPECTED_VERDICTS, f"unknown verdict {result.verdict!r} for run {run.name}"
    if result.verdict != run.expected:
        return False
    return run.expected == PASS or result.property_name == run.expected_property


def describe_expected(run):
    assert run.expected in (PASS, VIOLATION), f"run {run.name} expects {run.expected!r}. Fix: use pass or violation."
    assert run.expected == PASS or run.expected_property, f"run {run.name} expects a violation but names no property."
    return run.expected if run.expected == PASS else f"violation of {run.expected_property}"


def describe_result(result):
    assert result.verdict in EXPECTED_VERDICTS, f"unknown verdict {result.verdict!r}"
    assert result.verdict != VIOLATION or result.property_name, f"a {result.verdict} result names no property: {result}"
    return result.verdict if result.verdict != VIOLATION else f"violation of {result.property_name}"


def jar_error(jar, expected):
    assert jar.is_file(), f"the TLA tools jar {jar} does not exist. Fix: pass --jar with the path of tla2tools.jar."
    assert len(expected) == len(TLA_JAR_SHA256), f"{expected!r} is not a sha256 digest. Fix: pass 64 hex digits."
    try:
        resolved = inside(jar.parent, jar.name)
    except PathOutsideRoot as error:
        return f"the TLA tools jar {jar} is a link that leaves its folder: {error}"
    actual = hashlib.sha256(resolved.read_bytes()).hexdigest()
    if actual == expected:
        return ""
    return f"the TLA tools jar {jar} has sha256 {actual}, expected {expected}. Rule: the model checker is pinned (tlaplus release v1.7.4). Fix: download tla2tools.jar from that release."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, default=DEFAULT_JAR)
    parser.add_argument("--java", default=DEFAULT_JAVA)
    parser.add_argument("--only", default="", help="run only runs whose name contains this text")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    runs = [run for run in build_runs() if args.only in run.name]
    assert runs, f"no run name contains {args.only!r}. Fix: pass --only with part of a name from --list."
    if args.list:
        print("\n".join(run.name for run in runs))
        return 0
    assert args.jar.is_file(), f"the TLA tools jar {args.jar} does not exist"
    pin_error = jar_error(args.jar, TLA_JAR_SHA256)
    if pin_error:
        print(pin_error, file=sys.stderr)
        return 1
    failures = 0
    print(f"{'run':52} {'expected':26} {'got':26} {'states':>8} {'distinct':>8} {'secs':>6}  ok")
    for run in runs:
        result = execute(run, args.jar, args.java)
        good = matches(run, result)
        failures += not good
        print(f"{run.name:52} {describe_expected(run):26} {describe_result(result):26} "
              f"{result.generated:8d} {result.distinct:8d} {result.seconds:6.1f}  {'yes' if good else 'NO'}")
        if not good and result.tail:
            print(result.tail)
    print(f"{len(runs) - failures} of {len(runs)} runs matched what they must say")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
