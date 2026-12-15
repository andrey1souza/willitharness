import json
import threading
from pathlib import Path

from files import copy_tree
from plan_probe import CONTROL, PROBE_SEED, TARGET

from willitharness import cli
from willitharness.lifecycle import TIMED_OUT, finished
from willitharness.paid_step import PAID_COMMAND, PaidRunners, paid_step_command
from willitharness.world import STORE_DIR

REPOSITORY = Path(__file__).resolve().parents[2]
DEMO = REPOSITORY / "examples" / "offline-demo"
AUDITED = "work"
PLAN_FILE = "plan.json"
WORLD_TASKS = "world/tasks.txt"
WORLD_PROMPTS = "world/prompts"
EXTRA_ARM_LABELS = ("C", "D", "E")
EXTRA_TASK = "second-task"
EXTRA_TASK_LINE = f"{EXTRA_TASK}: ls pkill\n"
EXTRA_PROMPT = "Stop it.\n"
DEMO_ARMS = 2
MAX_TASKS = 2
FAILED_COSTLY_USD = 0.01
SUCCESS_EVENT = {"type": "result", "subtype": "success", "is_error": False, "result": "done"}
DENIED_EVENT = {"type": "result", "subtype": "error_during_execution", "is_error": True, "result": "denied", "total_cost_usd": 0.0}
COSTLY_USD = 5.0
CAP_FAILURE_USD = 0.02
LOST_PROBE_USD = 0.02
CRASH_TEXT = "the runner broke"
DRAIN_SECONDS = 5.0
CONFIG_CAP_TEXT = '{"cap_usd": 5, "cap": 5, "cap-usd": 5}\n'
CONFIG_NAMES = ("willitharness.json", ".willitharness.json", "willitharness.toml", "config.json")


def prepare_site(tmp_path, monkeypatch):
    site = copy_tree(DEMO, tmp_path / "demo")
    monkeypatch.chdir(site)
    assert (site / PLAN_FILE).is_file() and (site / AUDITED).is_dir(), f"the copy {site} lacks the plan or the audited folder. Fix: check {DEMO}."
    return site


def paid_arguments(cap=None, plan=None, seed=True):
    plan_file = plan or PLAN_FILE
    seeded = ["--seed", str(PROBE_SEED)] if seed else []
    arguments = [PAID_COMMAND, AUDITED, "--plan", plan_file, "--agent", "fake", *seeded, "--target-token", TARGET, "--control-token", CONTROL]
    assert PAID_COMMAND in arguments, f"the arguments {arguments} lack the paid command. Fix: build them from PAID_COMMAND."
    return arguments if cap is None else [*arguments, "--cap-usd", str(cap)]


def priced_probe(cost):
    assert cost >= 0, f"a probe cost is 0 or more, got {cost}. Fix: pass 0 or more."

    def probe_runner(arguments, index):
        lines = cli.RUNNERS["fake"](arguments, index)
        last = json.loads(lines[-1])
        return [*lines[:-1], json.dumps({**last, "total_cost_usd": cost})]

    return probe_runner


def run_paid_runners(capsys, arguments, runners):
    assert arguments[0] == PAID_COMMAND, f"run_paid_runners needs arguments that start with {PAID_COMMAND}, got {arguments}. Fix: build them with paid_arguments."
    code = paid_step_command(arguments[1:], runners)
    captured = capsys.readouterr()
    assert isinstance(code, int), f"the paid step returned {code!r}, not an exit code"
    return code, captured.out, captured.err


def run_paid(capsys, arguments, run_runner=None, probe_runner=None):
    assert arguments[0] == PAID_COMMAND, f"run_paid needs arguments that start with {PAID_COMMAND}, got {arguments}. Fix: build them with paid_arguments."
    if run_runner is None and probe_runner is None:
        code = cli.main(arguments)
        captured = capsys.readouterr()
        return code, captured.out, captured.err
    runners = PaidRunners({"fake": probe_runner or cli.RUNNERS["fake"]}, {"fake": run_runner or cli.fake_cell_runner}, {}, cli.probe_command, cli.DEFAULT_AGENT)
    return run_paid_runners(capsys, arguments, runners)


def store_files(site):
    store = site / STORE_DIR
    found = sorted(path.relative_to(site).as_posix() for path in store.rglob("*") if path.is_file()) if store.is_dir() else []
    assert all(name.startswith(STORE_DIR) for name in found), f"a store file lies outside {STORE_DIR}: {found}"
    return found


def widen_plan(site, arms, tasks):
    assert DEMO_ARMS <= arms <= DEMO_ARMS + len(EXTRA_ARM_LABELS) and 1 <= tasks <= MAX_TASKS, f"widen_plan serves 2 to 5 arms and 1 or 2 tasks, got {arms} and {tasks}. Fix: ask for less."
    data = json.loads((site / PLAN_FILE).read_text())
    data["arms"] += [{"label": label, "role": "rule", "overlay": f"{label}.md"} for label in EXTRA_ARM_LABELS[: arms - DEMO_ARMS]]
    if tasks == MAX_TASKS:
        data["tasks"].append({"id": EXTRA_TASK, "completed_check": data["tasks"][0]["completed_check"]})
        (site / WORLD_TASKS).write_text((site / WORLD_TASKS).read_text() + EXTRA_TASK_LINE)
        (site / WORLD_PROMPTS / f"{EXTRA_TASK}.txt").write_text(EXTRA_PROMPT)
    (site / PLAN_FILE).write_text(json.dumps(data, indent=2))
    assert len(data["arms"]) == arms, f"the plan holds {len(data['arms'])} arms, not {arms}"


def edit_plan(site, fields):
    assert fields, "edit_plan needs a field to change. Fix: name one."
    data = json.loads((site / PLAN_FILE).read_text())
    data.update(fields)
    (site / PLAN_FILE).write_text(json.dumps(data, indent=2))
    assert all(json.loads((site / PLAN_FILE).read_text())[key] == value for key, value in fields.items()), f"the plan does not hold {fields}"


def copy_plan(site, name):
    data = json.loads((site / PLAN_FILE).read_text())
    data["name"] = name
    file_name = f"{name}.json"
    (site / file_name).write_text(json.dumps(data, indent=2))
    assert (site / file_name).is_file(), f"copy_plan did not write {site / file_name}"
    return file_name


def timeout_runner(_cell, _rep, _attempt):
    return TIMED_OUT


def denied_runner(_cell, _rep, _attempt):
    return finished([json.dumps(DENIED_EVENT)])


def failed_costly_runner(_cell, _rep, _attempt):
    return finished([json.dumps({**DENIED_EVENT, "total_cost_usd": FAILED_COSTLY_USD})])


def costly_runner(_cell, _rep, _attempt):
    return finished([json.dumps({**SUCCESS_EVENT, "total_cost_usd": COSTLY_USD})])


def cap_failure_runner(_cell, _rep, _attempt):
    return finished([json.dumps({**DENIED_EVENT, "total_cost_usd": CAP_FAILURE_USD})])


def crashing_runner(_cell, _rep, _attempt):
    raise RuntimeError(CRASH_TEXT)


def lost_probe(_arguments, _index):
    return []


class MixedRunner:
    def __init__(self, sequence):
        assert sequence, "MixedRunner needs a sequence of runners. Fix: pass at least one."
        self.sequence = list(sequence)
        self.lock = threading.Lock()
        self.calls = 0

    def __call__(self, cell, rep, attempt):
        with self.lock:
            position = self.calls
            self.calls += 1
        runner = self.sequence[position] if position < len(self.sequence) else cli.fake_cell_runner
        return runner(cell, rep, attempt)


class CountingRunner:
    def __init__(self):
        self.calls = 0
        self.lock = threading.Lock()

    def __call__(self, cell, rep, attempt):
        with self.lock:
            self.calls += 1
        return cli.fake_cell_runner(cell, rep, attempt)


class BlockedRunner:
    def __init__(self):
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.calls = 0

    def __call__(self, cell, rep, attempt):
        with self.lock:
            self.calls += 1
            blocked = self.calls == 1
        if blocked:
            self.release.wait()
        return cli.fake_cell_runner(cell, rep, attempt)


class RecordingProbe:
    def __init__(self):
        self.seen = []

    def __call__(self, arguments, index):
        self.seen.append((arguments.directory, arguments.run_budget_usd, arguments.target_token, index))
        return cli.RUNNERS["fake"](arguments, index)


def drain_threads():
    others = [thread for thread in threading.enumerate() if thread is not threading.current_thread() and thread.daemon]
    for thread in others:
        thread.join(DRAIN_SECONDS)
    assert not any(thread.is_alive() for thread in others), f"threads are still alive after {DRAIN_SECONDS} seconds: {others}"


def remove_plan_field(site, field):
    data = json.loads((site / PLAN_FILE).read_text())
    del data[field]
    (site / PLAN_FILE).write_text(json.dumps(data, indent=2))
    assert field not in json.loads((site / PLAN_FILE).read_text()), f"the plan still holds {field}"


def audited_snapshot(site):
    folder = site / AUDITED
    snapshot = {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}
    assert snapshot, f"the audited folder {folder} holds no file, so a snapshot proves nothing. Fix: check {DEMO}."
    return snapshot


def plant_cap_configs(site, home):
    assert site.is_dir() and home.is_dir(), f"plant_cap_configs needs two folders, got {site} and {home}. Fix: pass existing folders."
    for name in CONFIG_NAMES:
        for folder in (site, site / AUDITED, home):
            (folder / name).write_text(CONFIG_CAP_TEXT)
    assert all((site / name).is_file() for name in CONFIG_NAMES), f"the config files are missing in {site}"


def files_holding(site, text):
    assert text, "files_holding needs a text to look for. Fix: pass one."
    found = sorted(path.relative_to(site).as_posix() for path in site.rglob("*") if path.is_file() and text in path.read_text(errors="ignore"))
    assert all((site / name).is_file() for name in found), f"a hit of {text!r} is not a file under {site}: {found}"
    return found
