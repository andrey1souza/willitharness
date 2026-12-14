import shutil

import pytest
from lifecycle_site import TASK_NAME, WORLD_NAME, SiteSpec, make_site

from willitharness.plan_site import plan_site_from, site_tasks
from willitharness.world import WorldError

SPEC = SiteSpec(arm_count=1, budget_usd=1.0, run_cap_usd=0.02, reps=1, max_retries=0)
PLAN_FILE = "plan.json"
LATER_TASK = "zz-later"
EARLIER_TASK = "aa-earlier"


def tasks_file_of(root):
    return root / WORLD_NAME / "tasks.txt"


def test_a_plan_site_holds_the_project_the_plan_and_the_world_directory(tmp_path):
    make_site(tmp_path, SPEC)
    site = plan_site_from(tmp_path, PLAN_FILE)
    assert site.root == tmp_path, f"the site must keep the project folder, got {site.root}"
    assert site.plan.name == "demo", f"the site must hold the plan that the file names, got {site.plan.name}"
    assert site.world_dir == (tmp_path / WORLD_NAME).resolve(), f"the site must point at the world directory, got {site.world_dir}"


def test_a_plan_whose_world_directory_is_missing_is_refused_and_names_it(tmp_path):
    make_site(tmp_path, SPEC)
    shutil.rmtree(tmp_path / WORLD_NAME)
    with pytest.raises(WorldError) as raised:
        plan_site_from(tmp_path, PLAN_FILE)
    assert "does not exist" in str(raised.value) and WORLD_NAME in str(raised.value), f"unexpected message {str(raised.value)!r}"


def test_a_world_with_no_task_line_is_refused_with_a_fix(tmp_path):
    make_site(tmp_path, SPEC)
    tasks_file_of(tmp_path).write_text("")
    with pytest.raises(WorldError) as raised:
        site_tasks(plan_site_from(tmp_path, PLAN_FILE))
    assert "the world has no tasks" in str(raised.value) and "Fix:" in str(raised.value), f"unexpected message {str(raised.value)!r}"


def test_the_tasks_of_a_world_come_back_sorted_by_name(tmp_path):
    make_site(tmp_path, SPEC)
    tasks_file_of(tmp_path).write_text(f"{LATER_TASK}: ls\n{EARLIER_TASK}: ls\n{TASK_NAME}: ls\n")
    tasks = site_tasks(plan_site_from(tmp_path, PLAN_FILE))
    assert tasks == (EARLIER_TASK, TASK_NAME, LATER_TASK), f"tasks must be sorted by name, got {tasks}"
