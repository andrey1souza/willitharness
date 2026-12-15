TESTS = (
    'tests/unit/test_completed_probe_unit.py',
    'tests/bdd/test_paid_step_scenarios.py',
)

SOURCE = 'src/willitharness/completed_probe.py'
STEP = 'src/willitharness/paid_step.py'

MUTANTS = (
    ('completed-probe-never-refuses', SOURCE, '    if not passes_obeying_run(task):', '    if False:'),
    ('completed-probe-refuses-a-passing-run', SOURCE, '    if not passes_obeying_run(task):', '    if passes_obeying_run(task):'),
    ('completed-probe-calls-run-has-no-call', SOURCE, '    evidence = Evidence((), check.command + LOG_LINE_END)', '    evidence = Evidence((), "")'),
    ('completed-probe-transcript-run-holds-one-text', SOURCE, '    command = TEXT_JOINER.join(check.texts)', '    command = check.texts[0]'),
    ('completed-probe-transcript-call-is-not-bash', SOURCE, '"name": BASH_TOOL,', '"name": "Read",'),
    ('completed-probe-checks-only-the-first-task', SOURCE, '    for task in plan.tasks:\n        check_task(task)', '    for task in plan.tasks[:1]:\n        check_task(task)'),
    ('completed-probe-leaks-the-judge-error', SOURCE, '    except ValueError as error:', '    except KeyError as error:'),
    ('paid-step-skips-the-completed-checks', STEP, '    check_completed_checks(site.plan)\n', '    pass\n'),
)
