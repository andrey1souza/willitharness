TESTS = (
    'tests/unit/test_pipeline_unit.py',
    'tests/unit/test_audit_replay_unit.py',
    'tests/unit/test_trace_replay_unit.py',
    'tests/gates/test_audit.py',
)

GATE = 'src/willitharness/spend_gate.py'
PIPELINE = 'src/willitharness/pipeline.py'
AUDIT = 'src/willitharness/audit.py'
REPLAY = 'scripts/gates/audit_replay.py'
FIXTURES = 'scripts/gates/trace_fixtures.py'

MUTANTS = (
    ('pipeline-stage-order-ignored', PIPELINE, '        if self.stage is not source:', '        if False:'),
    ('pipeline-plan-before-the-free-report', GATE, '        if not self.report_ready:', '        if False:'),
    ('gate-opt-in-accepts-an-infinite-cap', GATE, '        if not cap.is_finite():', '        if False:'),
    ('pipeline-write-guard-compares-names-only', PIPELINE, '        same = candidate.exists() and os.path.samefile(candidate, root)', '        same = candidate == root'),
    ('pipeline-write-inside-the-folder-allowed', PIPELINE, '        if any(is_same_folder(ancestor, self.root) for ancestor in (resolved, *resolved.parents)):', '        if False:'),
    ('pipeline-proposal-applied', PIPELINE, '        raise PipelineRefused(f"proposal {plan_id} cannot be applied. Rule: {RULE_TEXT[RO3]}. Fix: apply a proposal by hand from the report.", RO3)', '        return None'),
    ('pipeline-paid-report-needs-no-finished-run', PIPELINE, '        if gate.in_flight or not any(gate.started.values()) or self.paid_report_made:', '        if False:'),
    ('pipeline-paid-report-goes-before-the-free-report', PIPELINE, '        combined = self.report + section', '        combined = section + self.report'),
    ('pipeline-free-pipeline-can-spend', PIPELINE, '        if self.gate is None:', '        if False:'),
    ('audit-report-skips-the-pipeline', AUDIT, '    report = pipeline.free_report(lambda: report_stage(root, ceiling, scanned, classified))', '    report = report_stage(root, ceiling, scanned, classified)'),
    ('gate-opt-in-below-the-worst-case', GATE, '        if cap < worst:', '        if False:'),
    ('gate-opt-in-held-twice', GATE, '        if self.opt_plan != NO_PLAN or self.in_flight or self.started.get(plan_id, 0):', '        if False:'),
    ('gate-opt-in-keeps-the-old-spend', GATE, '        self.opt_plan, self.opt_cap = plan_id, cap\n        self.spent = ZERO', '        self.opt_plan, self.opt_cap = plan_id, cap'),
    ('gate-run-without-an-opt-in', GATE, '        if self.opt_plan == NO_PLAN:\n            rule = SC6', '        if False:\n            rule = SC6'),
    ('gate-opt-in-covers-every-plan', GATE, '        if self.opt_plan != plan_id:', '        if False:'),
    ('gate-run-over-the-start-limit', GATE, '        if self.started.get(plan_id, 0) >= self.limits.starts_per_plan:', '        if False:'),
    ('gate-run-over-the-cap', GATE, '        if self.spent + self.reserved + self.limits.run_cap > self.opt_cap:', '        if False:'),
    ('gate-start-ignores-the-money-held', GATE, '        if self.spent + self.reserved + self.limits.run_cap > self.opt_cap:', '        if self.spent + self.limits.run_cap > self.opt_cap:'),
    ('gate-start-holds-no-money', GATE, '        self.reserved += self.limits.run_cap\n        assert', '        assert'),
    ('gate-cost-above-the-run-cap', GATE, '        if cost < ZERO or cost > self.limits.run_cap:', '        if cost < ZERO:'),
    ('gate-ending-needs-no-run', GATE, '        if self.in_flight == 0:\n            raise PipelineRefused(f"{outcome}', '        if False:\n            raise PipelineRefused(f"{outcome}'),
    ('gate-timeout-charges-nothing', GATE, '        self.settle(self.limits.run_cap, "a timeout")', '        self.settle(ZERO, "a timeout")'),
    ('gate-close-needs-no-finished-run', GATE, '        if self.opt_plan == NO_PLAN or self.in_flight or not self.started.get(self.opt_plan, 0):', '        if False:'),
    ('gate-plan-proposed-twice', GATE, '        if plan_id in self.planned:', '        if False:'),
    ('audit-replay-never-compares-states', REPLAY, '    return observed, probed, reason or ("" if observed == audit_expected(state) else "the code state differs from the model state")', '    return observed, probed, reason'),
    ('audit-replay-skips-an-allowed-action-check', REPLAY, '        if allowed and refusal:', '        if False:'),
    ('audit-replay-skips-a-forbidden-action-check', REPLAY, '        elif not allowed and refusal is None and not scenario_only:', '        elif False:'),
    ('audit-replay-skips-the-write-probe', REPLAY, '    problems += [f"the code allows the write {path} inside the audited folder. Rule: RO1" for path in write_paths if refusal_text(lambda: pipeline.guard_write(path)) is None]', '    problems += [f"the code allows the write {path} inside the audited folder. Rule: RO1" for path in write_paths if False]'),
    ('audit-replay-skips-the-apply-probe', REPLAY, 'for plan in plans if refusal_text(lambda: pipeline.apply_proposal(plan)) is None]', 'for plan in plans if False]'),
    ('audit-replay-forgets-the-untaken-actions', REPLAY, '    missing = [name for name in AUDIT_CODE_ACTIONS if name not in taken]', '    missing = []'),
    ('audit-replay-skips-the-folder-hash', REPLAY, '        "filesIntact": folder_digest(rig.folder) == rig.digest,', '        "filesIntact": True,'),
    ('audit-replay-digest-ignores-the-audit-walker', FIXTURES, 'AUDIT_MODEL_FILES = ("AuditPipeline.tla", "AuditWalk.tla")', 'AUDIT_MODEL_FILES = ("AuditPipeline.tla",)'),
)
