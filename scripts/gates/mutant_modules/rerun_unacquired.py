SOURCE = 'scripts/gates/rerun_unacquired.py'

TESTS = (
    'tests/gates/test_rerun_unacquired.py',
)

MUTANTS = (
    ('attempt-limit-off-by-one', SOURCE, 'if facts.attempt >= MAX_ATTEMPTS:', 'if facts.attempt > MAX_ATTEMPTS:'),
    ('attempt-limit-raised', SOURCE, 'MAX_ATTEMPTS = 3', 'MAX_ATTEMPTS = 99'),
    ('newer-run-ignored', SOURCE, 'elif facts.run_id != facts.latest_run_id:', 'elif False:'),
    ('failed-job-ignored', SOURCE, 'elif any(item["conclusion"] == FAILED for item in jobs):', 'elif False:'),
    ('no-cancelled-job-reruns', SOURCE, 'elif not cancelled:', 'elif False:'),
    ('other-cancel-reason-reruns', SOURCE, 'elif len(unacquired) != len(cancelled):', 'elif False:'),
    ('not-acquired-text-changed', SOURCE, 'NOT_ACQUIRED_TEXT = "was not acquired by Runner"', 'NOT_ACQUIRED_TEXT = "was never seen"'),
    ('rerun-never-called', SOURCE, '    if decision.rerun:\n        run_gh(', '    if False:\n        run_gh('),
    ('rerun-all-jobs', SOURCE, 'str(run_id), "--failed"]', 'str(run_id)]'),
    ('cancelled-label-changed', SOURCE, 'CANCELLED = "cancelled"', 'CANCELLED = "canceled"'),
)
