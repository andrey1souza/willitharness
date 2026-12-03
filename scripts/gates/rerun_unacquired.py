import json
import os
import subprocess
import sys
from collections import namedtuple

NOT_ACQUIRED_TEXT = "was not acquired by Runner"
MAX_ATTEMPTS = 3
CANCELLED = "cancelled"
FAILED = "failure"
EXIT_DONE = 0
NO_RUN = 0
WORKFLOW_NAME = "ci"
Decision = namedtuple("Decision", ["rerun", "reason"])
RunFacts = namedtuple("RunFacts", ["attempt", "run_id", "latest_run_id"])
REASON_ATTEMPTS = "the run is on attempt {attempt}, the limit is {limit}"
REASON_NEWER = "run {latest} is newer than run {run}"
REASON_FAILED = "a job failed, a person must read it"
REASON_NO_CANCEL = "no job was cancelled"
REASON_OTHER = "a job was cancelled for another reason"
REASON_RERUN = "{count} job(s) never got a runner"


def rerun_decision(jobs, notes, facts):
    assert isinstance(jobs, list) and isinstance(notes, dict), f"rerun_decision needs a job list and a notes dict, got {jobs!r} and {notes!r}. Fix: pass both."
    assert isinstance(facts, RunFacts) and isinstance(facts.attempt, int), f"rerun_decision needs RunFacts with a whole attempt number, got {facts!r}. Fix: pass RunFacts."
    cancelled = [item for item in jobs if item["conclusion"] == CANCELLED]
    unacquired = [item for item in cancelled if any(NOT_ACQUIRED_TEXT in note for note in notes.get(item["id"], []))]
    if facts.attempt >= MAX_ATTEMPTS:
        decision = Decision(False, REASON_ATTEMPTS.format(attempt=facts.attempt, limit=MAX_ATTEMPTS))
    elif facts.run_id != facts.latest_run_id:
        decision = Decision(False, REASON_NEWER.format(latest=facts.latest_run_id, run=facts.run_id))
    elif any(item["conclusion"] == FAILED for item in jobs):
        decision = Decision(False, REASON_FAILED)
    elif not cancelled:
        decision = Decision(False, REASON_NO_CANCEL)
    elif len(unacquired) != len(cancelled):
        decision = Decision(False, REASON_OTHER)
    else:
        decision = Decision(True, REASON_RERUN.format(count=len(unacquired)))
    assert isinstance(decision.rerun, bool) and decision.reason, f"rerun_decision built {decision!r}. Rule: every decision has a reason."
    return decision


def gh_output(arguments):
    assert arguments and all(isinstance(item, str) for item in arguments), f"gh_output needs text arguments, got {arguments!r}. Fix: pass a list of str."
    result = subprocess.run(["gh", *arguments], capture_output=True, text=True, check=True)
    assert isinstance(result.stdout, str), f"gh gave {result.stdout!r}"
    return result.stdout


def jobs_of(repository, run_id, run_gh):
    assert repository and run_id, f"jobs_of needs a repository and a run id, got {repository!r} and {run_id!r}. Fix: pass both."
    query = "{id: .id, name: .name, conclusion: .conclusion}"
    text = run_gh(["api", f"repos/{repository}/actions/runs/{run_id}/jobs", "--paginate", "--jq", f".jobs[] | {query}"])
    jobs = [json.loads(line) for line in text.splitlines() if line.strip()]
    assert all({"id", "name", "conclusion"} <= set(item) for item in jobs), f"a job lacks a field: {jobs!r}"
    return jobs


def notes_of(repository, jobs, run_gh):
    assert repository, f"notes_of needs a repository, got {repository!r}. Fix: pass owner/name."
    notes = {}
    for item in jobs:
        if item["conclusion"] == CANCELLED:
            text = run_gh(["api", f"repos/{repository}/check-runs/{item['id']}/annotations", "--jq", ".[].message"])
            notes[item["id"]] = text.splitlines()
    assert all(isinstance(lines, list) for lines in notes.values()), f"notes_of built {notes!r}"
    return notes


def latest_run_of(branch, run_gh):
    assert branch, f"latest_run_of needs a branch, got {branch!r}. Fix: pass the head branch."
    text = run_gh(["run", "list", "--workflow", WORKFLOW_NAME, "--branch", branch, "--limit", "1", "--json", "databaseId", "--jq", ".[0].databaseId"])
    latest = int(text) if text.strip() else NO_RUN
    assert latest >= NO_RUN, f"latest_run_of found run {latest}. Rule: a run id is not negative."
    return latest


def main(environ, run_gh):
    assert all(name in environ for name in ("RUN_ID", "REPOSITORY", "BRANCH", "ATTEMPT")), f"environ lacks a variable: {sorted(environ)!r}. Fix: set RUN_ID, REPOSITORY, BRANCH and ATTEMPT."
    assert callable(run_gh), f"main needs a gh function, got {run_gh!r}. Fix: pass gh_output."
    run_id = int(environ["RUN_ID"])
    repository = environ["REPOSITORY"]
    jobs = jobs_of(repository, run_id, run_gh)
    facts = RunFacts(int(environ["ATTEMPT"]), run_id, latest_run_of(environ["BRANCH"], run_gh))
    decision = rerun_decision(jobs, notes_of(repository, jobs, run_gh), facts)
    print(f"rerun-unacquired: run {run_id}: {'rerun' if decision.rerun else 'no rerun'}: {decision.reason}")
    if decision.rerun:
        run_gh(["run", "rerun", str(run_id), "--failed"])
    return EXIT_DONE


if __name__ == "__main__":
    sys.exit(main(os.environ, gh_output))
