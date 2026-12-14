TESTS = (
    'tests/unit/test_plan_site_unit.py',
)

SOURCE = 'src/willitharness/plan_site.py'

MUTANTS = (
    ('plan-site-missing-world-directory-accepted', SOURCE, 'if not world_dir.is_dir():', 'if False:'),
    ('plan-site-world-directory-is-the-project', SOURCE, 'return PlanSite(root, plan, world_dir)', 'return PlanSite(root, plan, root)'),
    ('plan-site-world-without-tasks-accepted', SOURCE, '    if not tasks:\n', '    if False:\n'),
    ('plan-site-tasks-not-sorted', SOURCE, 'tuple(sorted(task_commands(site.world_dir)))', 'tuple(task_commands(site.world_dir))'),
)
