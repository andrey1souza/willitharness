import repo_checks
import workflow_checks
from files import write_tree

REAL_WORKFLOW = (repo_checks.REPO_ROOT / workflow_checks.PAGES_WORKFLOW).read_text()
FILTERED_WORKFLOW = REAL_WORKFLOW.replace("    branches: [main]\n", "    branches: [main]\n    paths:\n      - 'site/**'\n", 1)
WORKFLOW_KEY = str(workflow_checks.PAGES_WORKFLOW)
PAGES_CHECK = {"pages-no-path-filter": workflow_checks.pages_filter_errors}


def test_a_filter_that_omits_the_readme_is_reported(tmp_path):
    write_tree(tmp_path, {WORKFLOW_KEY: FILTERED_WORKFLOW})
    assert FILTERED_WORKFLOW != REAL_WORKFLOW, f"the filtered copy must differ from the real workflow, got {FILTERED_WORKFLOW!r} and {REAL_WORKFLOW!r}"
    failures = repo_checks.run_checks(tmp_path, PAGES_CHECK)
    assert len(failures) == 1 and "filters the push by path" in failures[0], f"a path filter must fail the gate, got {failures}"


def test_the_real_workflow_passes(tmp_path):
    write_tree(tmp_path, {WORKFLOW_KEY: REAL_WORKFLOW})
    assert repo_checks.run_checks(tmp_path, PAGES_CHECK) == [], "the real workflow has no path filter"
    assert repo_checks.run_checks(repo_checks.REPO_ROOT, PAGES_CHECK) == [], "the repository workflow has no path filter"


def test_the_check_runs_in_the_repository_gate():
    assert "pages-no-path-filter" in repo_checks.CHECKS, "the check must be registered in repo_checks"
