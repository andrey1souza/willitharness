TESTS = (
    'tests/gates/test_audit_paid_step.py',
)

STEP = 'src/willitharness/paid_step.py'
SPEND = 'src/willitharness/paid_spend.py'
CLI = 'src/willitharness/cli.py'

MUTANTS = (
    ('paid-step-needs-no-cap', STEP, '    if arguments.cap_usd is None:\n        problem = NO_CAP', '    if False:\n        problem = NO_CAP'),
    ('paid-step-accepts-an-unreadable-cap', STEP, '    elif not is_number(arguments.cap_usd):', '    elif False:'),
    ('paid-step-accepts-a-fake-run-without-a-seed', STEP, '    elif arguments.agent == "fake" and arguments.seed is None:', '    elif False:'),
    ('paid-step-worst-case-leaves-out-the-probes', STEP, '    runs = shape.plan_runs() + shape.probe_runs()', '    runs = shape.plan_runs()'),
    ('paid-step-worst-case-ignores-the-reps', STEP, '        runs = self.arms * self.reps * self.tasks', '        runs = self.arms * self.tasks'),
    ('paid-step-worst-case-ignores-the-tasks', STEP, '        runs = self.arms * self.reps * self.tasks', '        runs = self.arms * self.reps'),
    ('paid-step-probes-ignore-the-arms', STEP, '        runs = self.arms * PROBE_RUNS', '        runs = PROBE_RUNS'),
    ('paid-step-retries-get-no-start-slots', STEP, '    limits = SpendLimits(runs, run_cap, runs + shape.arms * shape.tasks * shape.retries)', '    limits = SpendLimits(runs, run_cap, runs)'),
    ('paid-step-runs-a-plan-that-already-ran', STEP, '    if state not in PRE_RUN_ORDER:', '    if False:'),
    ('paid-step-spends-before-the-lifecycle-refuses', STEP, '        if problem:\n            raise LifecycleRefused(problem)', '        if False:\n            raise LifecycleRefused(problem)'),
    ('paid-step-refusal-hides-the-worst-case-formula', STEP, '        print(worst_line(shape, run_cap), file=sys.stderr)', '        pass'),
    ('paid-step-allows-run-state-inside-the-audited-folder', STEP, '    Pipeline(folder).guard_output(root)', '    pass'),
    ('paid-step-skips-the-free-stages', STEP, '    run_free_stages(pipeline, folder, None, None)', '    pass'),
    ('paid-step-skips-the-world-validation', STEP, '    store_validation(site.root, site.world_dir, validated)', '    pass'),
    ('paid-step-prints-no-free-report', STEP, '    sys.stdout.write(report)\n    code = guarded_spend(session)', '    code = guarded_spend(session)'),
    ('paid-step-skips-the-probes', STEP, '        code = probe_one_arm(session, arm.label)', '        code = EXIT_OK'),
    ('paid-step-probe-budget-is-not-the-run-cap', STEP, '"--run-budget-usd", str(run_cap),', '"--run-budget-usd", "1000",'),
    ('paid-step-runs-one-probe-too-many', STEP, '"--runs", str(PROBE_RUNS),', '"--runs", str(PROBE_RUNS + 1),'),
    ('paid-step-budget-stop-exits-0', STEP, 'PlanState.BUDGET_STOPPED: EXIT_BUDGET_STOPPED}', 'PlanState.BUDGET_STOPPED: EXIT_OK}'),
    ('paid-step-missing-agent-exits-1', STEP, '        return EXIT_AGENT_MISSING', '        return EXIT_DOMAIN_FAILURE'),
    ('paid-step-reports-a-step-where-no-run-started', STEP, '    if not any(gate.started.values()):\n        return', '    if False:\n        return'),
    ('paid-step-never-closes-the-plan', STEP, '    gate.close_plan()', '    pass'),
    ('paid-step-never-sweeps-the-runs-in-flight', STEP, '    session.spender.sweep()', '    pass'),
    ('paid-step-opt-in-is-not-the-cap-of-the-user', STEP, 'Decimal(arguments.cap_usd), arguments.agent', 'Decimal("1000"), arguments.agent'),
    ('paid-step-section-shows-the-cap-as-the-spend', STEP, '        f"- Recorded spend: {money(gate.spent)}.",', '        f"- Recorded spend: {money(gate.opt_cap)}.",'),
    ('paid-step-section-hides-the-denials', STEP, 'Denied: {gate.denials}.', 'Denied: 0.'),
    ('spend-charge-is-not-clamped-to-the-run-cap', SPEND, '        charge = min(Decimal(str(transcript_cost(lines))), self.run_cap)', '        charge = Decimal(str(transcript_cost(lines)))'),
    ('spend-failed-run-with-a-cost-is-free', SPEND, '            if ended_clean(lines) or charge > ZERO:', '            if ended_clean(lines):'),
    ('spend-denial-is-never-recorded', SPEND, '            if ended_clean(lines) or charge > ZERO:', '            if True:'),
    ('spend-timeout-counts-as-a-denial', SPEND, '        if result.timed_out:', '        if False:'),
    ('spend-sweep-leaves-runs-in-flight', SPEND, '            while self.gate.in_flight:\n                self.gate.time_out_run()', '            while False:\n                self.gate.time_out_run()'),
    ('spend-late-result-after-the-sweep-is-counted', SPEND, '            if self.swept:\n                return', '            if False:\n                return'),
    ('spend-run-starts-without-the-gate', SPEND, '            self.gate.start_run(self.plan_id)', '            pass'),
    ('spend-probe-runs-are-not-counted', SPEND, '        self.spender.probe_runs += 1', '        pass'),
    ('spend-refused-start-crashes-the-run', SPEND, '        except PipelineRefused:\n            return NOT_RUN', '        except PipelineRefused:\n            raise'),
    ('cli-paid-step-is-not-wired', CLI, '    if command == [PAID_COMMAND]:', '    if False:'),
)
