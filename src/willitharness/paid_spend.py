import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal

from willitharness.agent import AgentUnavailable
from willitharness.lifecycle import TIMED_OUT
from willitharness.spend_gate import ZERO, SpendGate
from willitharness.stream import RESULT_EVENT, SUCCESS_SUBTYPE, load_event


RUNNER_ERRORS = (RuntimeError, OSError, ValueError, LookupError, AssertionError, AgentUnavailable)


def ended_clean(lines):
    assert isinstance(lines, list), f"ended_clean needs the transcript lines as a list, got {type(lines).__name__}. Fix: pass a list."
    results = [event for event in map(load_event, lines) if event.get("type") == RESULT_EVENT]
    clean = bool(results) and results[-1].get("subtype") == SUCCESS_SUBTYPE and results[-1].get("is_error") is False
    assert clean in (True, False), f"ended_clean computed {clean!r}. Rule: a run ended clean or it did not."
    return clean


@dataclass
class Spender:
    gate: SpendGate
    plan_id: int
    run_cap: Decimal
    cost: Callable
    lock: threading.Lock = field(default_factory=threading.Lock)
    probe_runs: int = 0
    swept: bool = False
    crashes: list = field(default_factory=list)

    def begin(self):
        assert self.run_cap > ZERO, f"the run cap is {self.run_cap}. Rule: a run has a run cap above 0. Fix: set run_cap_usd in the plan."
        with self.lock:
            self.gate.start_run(self.plan_id)
        assert self.gate.in_flight >= 1, f"no run is in flight after a start, got {self.gate.in_flight}. Rule: SC3, a start holds money."

    def charge_of(self, lines):
        assert isinstance(lines, list), f"charge_of needs the transcript lines as a list, got {type(lines).__name__}. Fix: pass a list."
        charge = min(Decimal(str(self.cost(lines))), self.run_cap)
        assert ZERO <= charge <= self.run_cap, f"the charge {charge} lies outside 0 to {self.run_cap}. Rule: SC3, a run costs at most its run cap."
        return charge

    def end_lines(self, lines):
        assert isinstance(lines, list), f"end_lines needs the transcript lines as a list, got {type(lines).__name__}. Fix: pass a list."
        charge = self.charge_of(lines)
        with self.lock:
            if self.swept:
                return
            if ended_clean(lines) or charge > ZERO:
                self.gate.end_run(charge)
            else:
                self.gate.deny_run()
        assert self.gate.spent >= charge, f"the gate holds spend {self.gate.spent}, below the charge {charge}. Rule: SC3, money only goes out."

    def end_probe(self, lines):
        assert isinstance(lines, list), f"end_probe needs the transcript lines as a list, got {type(lines).__name__}. Fix: pass a list."
        if lines:
            self.end_lines(lines)
            return
        with self.lock:
            if not self.swept:
                self.gate.time_out_run()
        assert self.gate.timeouts >= 0, f"timeouts is {self.gate.timeouts}. Rule: a count is 0 or more."

    def crash(self, error):
        assert isinstance(error, Exception), f"crash needs the exception of the runner, got {error!r}. Fix: pass the exception."
        with self.lock:
            if not self.swept:
                self.gate.end_run(self.run_cap)
                self.crashes.append(f"{type(error).__name__}: {error}")
        assert self.gate.spent >= ZERO, f"the gate holds spend {self.gate.spent}. Rule: money only goes out."

    def end_result(self, result):
        assert hasattr(result, "timed_out") and hasattr(result, "transcript"), f"end_result needs a RunResult, got {result!r}. Fix: the runner returns RunResult."
        if result.timed_out:
            with self.lock:
                if not self.swept:
                    self.gate.time_out_run()
        else:
            self.end_lines(list(result.transcript))
        assert self.gate.timeouts >= 0, f"timeouts is {self.gate.timeouts}. Rule: a count is 0 or more."

    def sweep(self):
        assert self.gate.in_flight >= 0, f"runs in flight is {self.gate.in_flight}. Rule: a count is 0 or more."
        with self.lock:
            self.swept = True
            while self.gate.in_flight:
                self.gate.time_out_run()
        assert self.swept and self.gate.in_flight == 0, f"{self.gate.in_flight} runs are still in flight after the sweep. Rule: SC3, a run that never reported costs its run cap."


@dataclass(frozen=True)
class GatedProbe:
    spender: Spender
    inner: object

    def __call__(self, arguments, index):
        assert index >= 0 and isinstance(self.spender, Spender), f"index is {index} and the spender is {self.spender!r}. Rule: runs are counted from 0 and spend through a Spender."
        self.spender.begin()
        self.spender.probe_runs += 1
        lines = self.inner(arguments, index)
        self.spender.end_probe(list(lines))
        assert not isinstance(lines, (str, bytes)), f"the probe runner returned {type(lines).__name__}. Rule: a transcript is one line per item. Fix: return a list of lines."
        return lines


@dataclass(frozen=True)
class GatedRun:
    spender: Spender
    inner: object

    def __call__(self, cell, rep, attempt):
        assert rep >= 1 and attempt >= 1 and isinstance(self.spender, Spender), f"rep {rep} and attempt {attempt} start at 1 and the spender is {self.spender!r}. Rule: run ids count from 1 and spend through a Spender."
        self.spender.begin()
        try:
            result = self.inner(cell, rep, attempt)
        except RUNNER_ERRORS as error:
            self.spender.crash(error)
            return TIMED_OUT
        self.spender.end_result(result)
        assert result.timed_out in (True, False), f"the runner returned {result!r}. Rule: a result says if it timed out."
        return result
