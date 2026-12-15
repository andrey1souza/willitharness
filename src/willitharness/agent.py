from collections.abc import Callable
from dataclasses import dataclass


class AgentUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Agent:
    name: str
    default_model: str
    version_key: str
    version: Callable
    parse_stream: Callable
    cost: Callable
    model_of: Callable
    setup_runner: Callable
    probe_runner: Callable
