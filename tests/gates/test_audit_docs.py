from pathlib import Path

import audit_docs
import repo_checks
from files import write_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
README = "README.md"
AUDIT = "src/willitharness/audit.py"
RECOMMEND = "src/willitharness/recommend.py"
USAGE = "src/willitharness/usage.py"
RULES = "src/willitharness/pipeline_rules.py"
PRIVACY = "The reader keeps names, counts, times and versions. It keeps no message text."
OUTPUT = "The audit writes nothing to DIR except the report file you name with `--output FILE`. It refuses a FILE inside DIR."
POLICY = "The recommendation follows a fixed table. The table is a policy. It is not a measurement."
AUDIT_SOURCE = 'SECTION_HEADINGS = ("## What loads", "## Usage", "## Limits")\n'
RECOMMEND_SOURCE = f'POLICY_LINE = "{POLICY}"\n\n\nclass Recommendation(StrEnum):\n    KEEP = "Keep"\n    REPLACE_BY_SCRIPT = "ReplaceByScript"\n    SHRINK = "Shrink"\n'
USAGE_SOURCE = f'PRIVACY_RULE = "{PRIVACY}"\n'
RULES_SOURCE = f'AUDIT_OUTPUT_SENTENCE = "{OUTPUT}"\n'
GOOD_ROW = f"| `willitharness audit DIR` | A report with these sections: What loads, Usage and Limits. {PRIVACY} Each component gets one recommendation: keep, replace by script or shrink. {POLICY} {OUTPUT} | works |\n"
GOOD_FILES = {README: "# tool\n\n| Command | What | Status |\n|---|---|---|\n" + GOOD_ROW, AUDIT: AUDIT_SOURCE, RECOMMEND: RECOMMEND_SOURCE, USAGE: USAGE_SOURCE, RULES: RULES_SOURCE}


def audit_docs_errors_for(tmp_path, overrides):
    write_tree(tmp_path, {**GOOD_FILES, **overrides})
    return audit_docs.audit_docs_errors(tmp_path)


def row_with(old, new):
    assert old in GOOD_ROW, f"the good row lacks {old!r}. Fix: pick text from the row."
    return {README: GOOD_FILES[README].replace(old, new)}


def test_a_good_tree_has_no_errors(tmp_path):
    errors = audit_docs_errors_for(tmp_path, {})
    assert errors == [], f"a good tree must pass, got {errors}"


def test_the_real_readme_matches_the_real_audit():
    errors = audit_docs.audit_docs_errors(REPO_ROOT)
    assert errors == [], f"the README audit row must match the source, got {errors}"


def test_the_gate_is_registered_in_the_repo_checks():
    assert repo_checks.CHECKS["audit-docs"] is audit_docs.audit_docs_errors, f"the repo checks lack audit-docs, got {sorted(repo_checks.CHECKS)}"


def test_a_renamed_section_in_the_source_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, {AUDIT: AUDIT_SOURCE.replace("Usage", "Use")})
    assert len(errors) == 1 and "report sections" in errors[0] and "'Use'" in errors[0], f"got {errors}"


def test_a_section_missing_from_the_readme_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, row_with("What loads, Usage and Limits", "What loads and Limits"))
    assert len(errors) == 1 and "report sections" in errors[0], f"got {errors}"


def test_sections_in_another_order_are_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, row_with("What loads, Usage and Limits", "Usage, What loads and Limits"))
    assert len(errors) == 1 and "report sections" in errors[0], f"got {errors}"


def test_a_new_recommendation_in_the_source_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, {RECOMMEND: RECOMMEND_SOURCE + '    REMOVE = "Remove"\n'})
    assert len(errors) == 1 and "recommendations" in errors[0] and "'remove'" in errors[0], f"got {errors}"


def test_a_recommendation_missing_from_the_readme_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, row_with("keep, replace by script or shrink", "keep or shrink"))
    assert len(errors) == 1 and "recommendations" in errors[0], f"got {errors}"


def test_a_changed_privacy_sentence_in_the_source_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, {USAGE: USAGE_SOURCE.replace("no message text", "some message text")})
    assert len(errors) == 1 and "usage.py:PRIVACY_RULE" in errors[0], f"got {errors}"


def test_a_changed_policy_sentence_in_the_readme_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, row_with("The table is a policy.", "The table is a measurement."))
    assert len(errors) == 1 and "recommend.py:POLICY_LINE" in errors[0], f"got {errors}"


def test_a_row_without_the_section_list_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, row_with("these sections:", "these parts:"))
    assert len(errors) == 1 and "no sentence that lists the report sections" in errors[0], f"got {errors}"


def test_a_readme_without_the_audit_row_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, {README: "# tool\n"})
    assert len(errors) == 1 and "has no row" in errors[0], f"got {errors}"


def test_a_readme_that_drops_the_output_sentence_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, row_with(OUTPUT, "The audit writes nothing to DIR."))
    assert len(errors) == 1 and "pipeline_rules.py:AUDIT_OUTPUT_SENTENCE" in errors[0], f"got {errors}"


def test_a_changed_output_sentence_in_the_source_is_reported(tmp_path):
    errors = audit_docs_errors_for(tmp_path, {RULES: RULES_SOURCE.replace("refuses", "accepts")})
    assert len(errors) == 1 and "pipeline_rules.py:AUDIT_OUTPUT_SENTENCE" in errors[0], f"got {errors}"
