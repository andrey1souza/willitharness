SOURCE = 'scripts/gates/mutants.py'

TESTS = (
    'tests/gates/test_mutants_parallel.py',
    'tests/gates/test_mutants_kill_report.py',
)

MUTANTS = (
    ('survivor-counted-as-killed', SOURCE, 'killed += 0 if survived else 1', 'killed += 1'),
    ('survivor-printed-as-killed', SOURCE, '("SURVIVED " if survived else "killed   ")', '"killed   "'),
    ('table-order-lost', SOURCE, 'zip(mutants, pool.map(', 'zip(reversed(mutants), pool.map('),
    ('jobs-option-ignored', SOURCE, 'make_pool(max_workers=jobs)', 'make_pool(max_workers=SINGLE_JOB)'),
    ('jobs-not-passed-to-the-runner', SOURCE, 'runner(name, arguments.tests, arguments.jobs)', 'runner(name, arguments.tests, SINGLE_JOB)'),
    ('default-jobs-not-wired', SOURCE, 'default=default_jobs(os.cpu_count())', 'default=SINGLE_JOB'),
    ('cpu-cap-becomes-floor', SOURCE, 'min(MAX_DEFAULT_JOBS, cpu_count or SINGLE_JOB)', 'max(MAX_DEFAULT_JOBS, cpu_count or SINGLE_JOB)'),
    ('unknown-cpu-count-crashes', SOURCE, 'cpu_count or SINGLE_JOB', 'cpu_count'),
    ('zero-jobs-accepted', SOURCE, 'if value < SINGLE_JOB:', 'if value < 0:'),
    ('any-negative-code-kills', SOURCE, 'if code < 0 and failed_testcase_count(report_text) > 0:', 'if code < 0:'),
    ('report-never-read', SOURCE, 'report.read_text() if report.is_file() else None', 'None'),
    ('report-error-counts-as-failure', SOURCE, 'case.find(FAILURE_TAG) is not None)', 'case.find(FAILURE_TAG) is not None or case.find("error") is not None)'),
    ('failure-outside-testcase-counts', SOURCE, 'sum(1 for case in root.iter(TESTCASE_TAG) if case.find(FAILURE_TAG) is not None)', 'sum(1 for case in root.iter(FAILURE_TAG))'),
    ('unparseable-report-crashes', SOURCE, 'except ElementTree.ParseError:', 'except KeyError:'),
    ('report-not-requested', SOURCE, '"--junitxml=" + str(source_root / REPORT_NAME)', '"--junitxml=" + os.devnull'),
    ('abnormal-kill-counted-as-survivor', SOURCE, 'return verdict != VERDICT_SURVIVED', 'return verdict == VERDICT_KILLED'),
    ('abnormal-kill-not-logged', SOURCE, 'print(f"mutant {name} killed through exit code {code}", flush=True)', 'pass'),
    ('passed-run-with-failure-report-is-broken', SOURCE, 'if code in (PYTEST_PASSED, PYTEST_NO_TESTS):', 'if code == PYTEST_NO_TESTS:'),
    ('failed-exit-needs-a-report', SOURCE, 'if code == PYTEST_TESTS_FAILED:\n        return VERDICT_KILLED', 'if code == PYTEST_TESTS_FAILED and report_text is not None:\n        return VERDICT_KILLED'),
    ('baseline-checks-only-exit-one', SOURCE, 'if baseline_verdict != VERDICT_SURVIVED:', 'if baseline_result.returncode == PYTEST_TESTS_FAILED:'),
    ('baseline-accepts-every-verdict', SOURCE, 'if baseline_verdict != VERDICT_SURVIVED:', 'if False:'),
)
