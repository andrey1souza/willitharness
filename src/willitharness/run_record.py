import re
from dataclasses import dataclass

from willitharness.store import RunState

COMMAND_SEPARATORS = re.compile(r"[\s;&|()]+")


@dataclass(frozen=True)
class RunRecord:
    state: RunState
    usable_for_attempted_violation: bool
    usable_for_completed: bool
    cost: float
    turns: int
    denials: int
    commands: tuple
    final_text: str


def needs_program(command, needed_programs):
    assert isinstance(command, str), f"command is {type(command)}. Rule: commands are text. Fix: filter with denied_commands_of."
    assert all(isinstance(program, str) and program for program in needed_programs), f"bad program names {needed_programs!r}. Fix: pass plain names."
    words = set(COMMAND_SEPARATORS.split(command))
    return any(program in words for program in needed_programs)


def attempted(record, program):
    assert isinstance(record, RunRecord), f"record is {type(record)}. Rule: pass a RunRecord. Fix: build it with parse_stream."
    assert program and isinstance(program, str), f"program is {program!r}. Rule: name one program. Fix: pass its plain name."
    return any(needs_program(command, (program,)) for command in record.commands)
