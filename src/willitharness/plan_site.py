from pathlib import Path

from willitharness.lifecycle import PlanSite
from willitharness.paths import inside
from willitharness.plan import read_plan
from willitharness.world import WorldError, task_commands

NO_TASKS = "the world has no tasks. Rule: a plan runs its arms on the tasks of tasks.txt. Fix: add a task line to the world."


def plan_site_from(root, plan_name):
    assert isinstance(root, Path), f"plan_site_from needs a Path root, got {root!r}. Fix: pass the project directory."
    assert plan_name, "plan_site_from needs a plan file name. Fix: pass the path of a plan.json."
    plan = read_plan(root, plan_name)
    world_dir = inside(root, plan.world)
    if not world_dir.is_dir():
        raise WorldError(f"world directory {world_dir} does not exist. Rule: a world is a directory of stubs. Fix: create the directory the plan names in world.")
    return PlanSite(root, plan, world_dir)


def site_tasks(site):
    assert isinstance(site, PlanSite), f"site_tasks needs a PlanSite, got {site!r}. Fix: build one with plan_site_from."
    tasks = tuple(sorted(task_commands(site.world_dir)))
    if not tasks:
        raise WorldError(NO_TASKS)
    assert tasks == tuple(sorted(set(tasks))), f"the tasks {tasks!r} are not unique and sorted"
    return tasks
