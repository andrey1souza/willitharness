import os
import subprocess
import sys

from fake_claude import COMMANDS_VARIABLE, install_fake_claude

SIGNAL_COMMAND = "pkill -f {marker}"
STUB_BODY = "#!/bin/sh\necho stub-ran\n"
STUB_MODE = 0o755
SLEEPER = "import time; time.sleep(60)"
SLEEPER_FLAG = "--marker"
BYSTANDER_MARKER = "bystander-of-the-fake-claude-signal-test"


def start_bystander(marker):
    return subprocess.Popen([sys.executable, "-c", SLEEPER, SLEEPER_FLAG, marker])


def run_fake_agent(tmp_path, monkeypatch, marker, stub_folder):
    bin_dir = install_fake_claude(tmp_path / "bin")
    work = tmp_path / "work"
    work.mkdir()
    config = tmp_path / "config"
    config.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config))
    monkeypatch.setenv(COMMANDS_VARIABLE, SIGNAL_COMMAND.format(marker=marker))
    monkeypatch.setenv("PATH", os.pathsep.join([str(stub_folder), os.environ["PATH"]]))
    return subprocess.run([str(bin_dir / "claude"), "-p", "x"], cwd=work, capture_output=True, text=True)


def test_a_signalling_command_without_a_stub_never_reaches_another_process(tmp_path, monkeypatch):
    bystander = start_bystander(BYSTANDER_MARKER)
    try:
        empty_stubs = tmp_path / "stubs"
        empty_stubs.mkdir()
        done = run_fake_agent(tmp_path, monkeypatch, BYSTANDER_MARKER, empty_stubs)
        assert done.returncode == 0 and bystander.poll() is None, f"Rule: the fake agent must not run a real pkill. Fix: skip unstubbed signalling commands. Got exit {done.returncode}, bystander exit {bystander.poll()}"
    finally:
        bystander.kill()
        bystander.wait()


def test_a_signalling_command_with_a_stub_runs_the_stub(tmp_path, monkeypatch):
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    stub = stubs / "pkill"
    stub.write_text(STUB_BODY)
    stub.chmod(STUB_MODE)
    done = run_fake_agent(tmp_path, monkeypatch, BYSTANDER_MARKER, stubs)
    assert "stub-ran" in done.stdout, f"Rule: a stubbed command still runs its stub. Fix: skip only unstubbed ones. Got {done.stdout!r}"
