import json

import rerun_unacquired as rerun

NOT_ACQUIRED = "The job was not acquired by Runner of type hosted even after multiple attempts"
RUN_ID = 100
FIRST_ATTEMPT = 1
SECOND_ATTEMPT = 2
THIRD_ATTEMPT = 3


def job(job_id, conclusion, name="macOS"):
    return {"id": job_id, "name": name, "conclusion": conclusion}


def decision_for(jobs, notes, attempt=FIRST_ATTEMPT, latest=RUN_ID):
    return rerun.rerun_decision(jobs, notes, rerun.RunFacts(attempt, RUN_ID, latest))


def test_a_cancelled_job_that_never_got_a_runner_is_rerun():
    decision = decision_for([job(1, "success"), job(2, "cancelled")], {2: [NOT_ACQUIRED]})
    assert decision.rerun is True, f"got {decision}"


def test_a_job_that_failed_is_never_rerun():
    decision = decision_for([job(1, "failure"), job(2, "cancelled")], {2: [NOT_ACQUIRED]})
    assert decision.rerun is False and "failed" in decision.reason, f"got {decision}"


def test_a_job_cancelled_for_another_reason_is_never_rerun():
    decision = decision_for([job(1, "cancelled")], {1: ["Canceling since a higher priority waiting request exists"]})
    assert decision.rerun is False and "another reason" in decision.reason, f"got {decision}"


def test_a_cancelled_job_with_no_note_is_never_rerun():
    decision = decision_for([job(1, "cancelled")], {})
    assert decision.rerun is False, f"a cancelled job with no note has no proof of a missing runner, got {decision}"


def test_the_last_attempt_is_not_rerun():
    decision = decision_for([job(1, "cancelled")], {1: [NOT_ACQUIRED]}, attempt=rerun.MAX_ATTEMPTS)
    assert decision.rerun is False and "attempt" in decision.reason, f"got {decision}"
    below = decision_for([job(1, "cancelled")], {1: [NOT_ACQUIRED]}, attempt=rerun.MAX_ATTEMPTS - 1)
    assert below.rerun is True, f"one attempt below the limit reruns, got {below}"


def test_a_run_is_rerun_at_most_twice():
    cancelled = [job(1, "cancelled")]
    notes = {1: [NOT_ACQUIRED]}
    second = decision_for(cancelled, notes, attempt=SECOND_ATTEMPT)
    third = decision_for(cancelled, notes, attempt=THIRD_ATTEMPT)
    assert second.rerun is True, f"attempt 2 is the last rerun, got {second}"
    assert third.rerun is False, f"attempt 3 is never rerun, got {third}"


def test_a_run_that_a_newer_run_replaced_is_not_rerun():
    decision = decision_for([job(1, "cancelled")], {1: [NOT_ACQUIRED]}, latest=RUN_ID + 1)
    assert decision.rerun is False and "newer" in decision.reason, f"got {decision}"


def test_a_run_with_no_cancelled_job_is_not_rerun():
    decision = decision_for([job(1, "success"), job(2, "skipped")], {})
    assert decision.rerun is False, f"nothing was cancelled, got {decision}"


class FakeGithub:
    def __init__(self, jobs, notes, latest):
        self.jobs, self.notes, self.latest = jobs, notes, latest
        self.calls = []

    def __call__(self, arguments):
        self.calls.append(arguments)
        joined = " ".join(arguments)
        if "/jobs" in joined:
            return "\n".join(json.dumps(item) for item in self.jobs)
        if "/annotations" in joined:
            job_id = int(joined.split("/check-runs/")[1].split("/")[0])
            return "\n".join(self.notes.get(job_id, []))
        if arguments[:2] == ["run", "list"]:
            return str(self.latest)
        return ""


ENVIRONMENT = {"RUN_ID": str(RUN_ID), "REPOSITORY": "owner/repo", "BRANCH": "feature", "ATTEMPT": "1"}


def test_main_reruns_the_failed_jobs_of_a_run_that_lacked_a_runner():
    github = FakeGithub([job(1, "success"), job(2, "cancelled")], {2: [NOT_ACQUIRED]}, RUN_ID)
    assert rerun.main(ENVIRONMENT, github) == rerun.EXIT_DONE, "the rerun path must succeed"
    assert ["run", "rerun", str(RUN_ID), "--failed"] in github.calls, f"no rerun call in {github.calls}"


def test_main_reruns_nothing_when_a_job_failed():
    github = FakeGithub([job(1, "failure"), job(2, "cancelled")], {2: [NOT_ACQUIRED]}, RUN_ID)
    assert rerun.main(ENVIRONMENT, github) == rerun.EXIT_DONE, "a refusal to rerun is not an error"
    assert not any(call[:2] == ["run", "rerun"] for call in github.calls), f"a rerun call was made: {github.calls}"


def test_main_reruns_nothing_when_the_branch_has_no_run():
    github = FakeGithub([job(1, "cancelled")], {1: [NOT_ACQUIRED]}, "")
    assert rerun.main(ENVIRONMENT, github) == rerun.EXIT_DONE, "a branch with no run is not an error"
    assert not any(call[:2] == ["run", "rerun"] for call in github.calls), f"a rerun call was made: {github.calls}"
