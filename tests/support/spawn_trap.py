import os
import socket
import subprocess
from contextlib import contextmanager

ORIGINAL_POPEN = subprocess.Popen
POPEN = "subprocess.Popen"
SYSTEM = "os.system"
FORK = "os.fork"
POSIX_SPAWN = "os.posix_spawn"
EXECV = "os.execv"
EXECVP = "os.execvp"
GETADDRINFO = "socket.getaddrinfo"
CREATE_CONNECTION = "socket.create_connection"
CONNECT = "socket.socket.connect"
CONNECT_EX = "socket.socket.connect_ex"
TRAP_PROGRAM = "true"
TRAP_HOST = "example.invalid"
TRAP_PORT = 9


class TrapFired(Exception):
    pass


def tripwire(label, fired):
    assert label and isinstance(fired, list), f"tripwire needs a label and a list, got {label!r} and {fired!r}. Fix: pass both."

    def tripped(*_arguments, **_keywords):
        fired.append(label)
        raise TrapFired(label)

    assert callable(tripped), f"tripwire built {tripped!r}, not a function"
    return tripped


def swap_calls(pick):
    assert callable(pick), f"swap_calls needs a function from a call name to its replacement, got {pick!r}. Fix: pass one."
    previous = {
        POPEN: subprocess.Popen,
        SYSTEM: os.system,
        FORK: os.fork,
        POSIX_SPAWN: os.posix_spawn,
        EXECV: os.execv,
        EXECVP: os.execvp,
        GETADDRINFO: socket.getaddrinfo,
        CREATE_CONNECTION: socket.create_connection,
        CONNECT: socket.socket.connect,
        CONNECT_EX: socket.socket.connect_ex,
    }
    subprocess.Popen = pick(POPEN)
    os.system = pick(SYSTEM)
    os.fork = pick(FORK)
    os.posix_spawn = pick(POSIX_SPAWN)
    os.execv = pick(EXECV)
    os.execvp = pick(EXECVP)
    socket.getaddrinfo = pick(GETADDRINFO)
    socket.create_connection = pick(CREATE_CONNECTION)
    socket.socket.connect = pick(CONNECT)
    socket.socket.connect_ex = pick(CONNECT_EX)
    assert all(callable(call) for call in previous.values()), f"swap_calls saved a value that is no call: {previous!r}"
    return previous


@contextmanager
def traps_installed():
    fired = []
    previous = swap_calls(lambda label: tripwire(label, fired))
    try:
        yield fired
    finally:
        swap_calls(previous.__getitem__)
    assert subprocess.Popen is ORIGINAL_POPEN, f"the Popen trap was not removed: {subprocess.Popen!r}"


def spawn_one_process():
    return subprocess.run([TRAP_PROGRAM], check=False)


def open_one_connection():
    return socket.create_connection((TRAP_HOST, TRAP_PORT))
