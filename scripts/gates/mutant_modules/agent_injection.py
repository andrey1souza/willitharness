TESTS = (
    'tests/unit/test_agent_injection_unit.py',
    'tests/unit/test_lifecycle_unit.py',
    'tests/gates/test_probe_command.py',
    'tests/gates/test_audit_paid_step.py',
)

LIFECYCLE = 'src/willitharness/lifecycle.py'
SPEND = 'src/willitharness/paid_spend.py'
STEP = 'src/willitharness/paid_step.py'
CLI = 'src/willitharness/cli.py'

MUTANTS = (
    ('run-cost-is-not-read-from-the-injected-function', LIFECYCLE, 'parsed.state, cost(lines), plan.run_cap_usd)', 'parsed.state, 0.0, plan.run_cap_usd)'),
    ('finish-job-passes-a-zero-cost-function', LIFECYCLE, 'judged_record(started, result, site.plan, context.setup.cost)', 'judged_record(started, result, site.plan, lambda lines: 0.0)'),
    ('spender-charge-is-not-read-from-the-injected-function', SPEND, 'Decimal(str(self.cost(lines)))', 'Decimal(str(0))'),
    ('paid-step-spender-gets-a-zero-cost-function', STEP, 'Spender(gate, PLAN_ID, run_cap, runners.agent.cost)', 'Spender(gate, PLAN_ID, run_cap, lambda lines: 0.0)'),
    ('paid-step-run-setup-gets-a-zero-cost-function', STEP, 'cost=runners.agent.cost)', 'cost=lambda lines: 0.0)'),
    ('paid-step-default-model-is-fixed', STEP, 'parser.add_argument("--model", default=default_model)', 'parser.add_argument("--model", default="haiku")'),
    ('paid-step-default-model-is-the-agent-name', STEP, 'sorted([*runners.run, *runners.setup]), runners.agent.default_model)', 'sorted([*runners.run, *runners.setup]), runners.agent.name)'),
    ('probe-default-model-is-fixed', CLI, '    parser.add_argument("--model", default=DEFAULT_AGENT.default_model)\n    parser.add_argument("--run-budget-usd"', '    parser.add_argument("--model", default="unlisted-model")\n    parser.add_argument("--run-budget-usd"'),
    ('run-default-model-is-fixed', CLI, '    parser.add_argument("--model", default=DEFAULT_AGENT.default_model)\n    arguments = parser.parse_args(argv)\n    try:\n        site = plan_site_from', '    parser.add_argument("--model", default="unlisted-model")\n    arguments = parser.parse_args(argv)\n    try:\n        site = plan_site_from'),
    ('probe-cost-is-zero', CLI, 'sum(DEFAULT_AGENT.cost(lines) for lines in transcripts)', 'sum(0.0 for lines in transcripts)'),
    ('run-setup-gets-a-zero-cost-function', CLI, 'cost=DEFAULT_AGENT.cost)', 'cost=lambda lines: 0.0)'),
)
