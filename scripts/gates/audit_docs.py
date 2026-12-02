import ast
import re
from pathlib import Path

README_FILE = Path("README.md")
AUDIT_SOURCE = Path("src") / "willitharness" / "audit.py"
RECOMMEND_SOURCE = Path("src") / "willitharness" / "recommend.py"
USAGE_SOURCE = Path("src") / "willitharness" / "usage.py"
RULES_SOURCE = Path("src") / "willitharness" / "pipeline_rules.py"
AUDIT_ROW_START = "| `willitharness audit DIR` |"
SECTIONS_CLAIM = re.compile(r"sections: ([^.]*)\.")
RECOMMENDATIONS_CLAIM = re.compile(r"one recommendation: ([^.]*)\.")
LIST_SEPARATOR = re.compile(r", | or | and ")
HEADING_PREFIX = "## "
SECTIONS_NAME = "SECTION_HEADINGS"
RECOMMENDATION_CLASS = "Recommendation"
QUOTED_CONSTANTS = ((USAGE_SOURCE, "PRIVACY_RULE"), (RECOMMEND_SOURCE, "POLICY_LINE"), (RULES_SOURCE, "AUDIT_OUTPUT_SENTENCE"))
NAME_WORD_SEPARATOR = "_"


def module_constant(source, name):
    assert isinstance(source, str), f"module_constant needs source text, got {type(source).__name__}. Fix: pass the file contents."
    assert name.isupper(), f"module_constant reads a constant, got {name!r}. Fix: pass an upper-case name."
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"the source assigns no {name}. Rule: the audit docs read this constant. Fix: restore it or update {__name__}.")


def member_names(source, class_name):
    assert isinstance(source, str), f"member_names needs source text, got {type(source).__name__}. Fix: pass the file contents."
    assert class_name, "member_names needs a class name. Fix: pass the enum class."
    for node in ast.parse(source).body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            names = [target.id for item in node.body if isinstance(item, ast.Assign) for target in item.targets if isinstance(target, ast.Name)]
            assert names, f"the class {class_name} assigns no member. Rule: the audit docs read the enum. Fix: restore the members."
            return names
    raise AssertionError(f"the source holds no class {class_name}. Rule: the audit docs read this enum. Fix: restore it or update {__name__}.")


def audit_row(readme_text):
    assert isinstance(readme_text, str), f"audit_row needs the README text, got {type(readme_text).__name__}. Fix: pass the file contents."
    rows = [line for line in readme_text.splitlines() if line.startswith(AUDIT_ROW_START)]
    assert len(rows) <= 1, f"{README_FILE} holds {len(rows)} audit rows. Rule: the audit has one row. Fix: merge them."
    return rows[0] if rows else None


def listed_words(row, claim):
    assert isinstance(row, str), f"listed_words needs the row text, got {type(row).__name__}. Fix: pass the audit row."
    assert hasattr(claim, "search"), f"listed_words needs a compiled pattern, got {claim!r}. Fix: compile it."
    found = claim.search(row)
    return LIST_SEPARATOR.split(found.group(1)) if found else None


def list_errors(row, claim, expected, label):
    assert isinstance(row, str), f"list_errors needs the row text, got {type(row).__name__}. Fix: pass the audit row."
    assert expected, f"list_errors needs the expected {label}. Fix: read them from the source."
    listed = listed_words(row, claim)
    if listed is None:
        return [f"{README_FILE} audit row has no sentence that lists the {label}. Rule: the row lists them in the form {claim.pattern!r}. Fix: restore the sentence."]
    if listed != list(expected):
        return [f"{README_FILE} audit row lists the {label} {listed}, but the source holds {list(expected)}. Rule: the listed {label} equal the source, in order. Fix: correct the row."]
    return []


def quoted_sentence_errors(row, sentence, source):
    assert isinstance(row, str), f"quoted_sentence_errors needs the row text, got {type(row).__name__}. Fix: pass the audit row."
    assert sentence, f"quoted_sentence_errors needs a sentence from {source}. Fix: read it from the source."
    if sentence in row:
        return []
    return [f"{README_FILE} audit row does not hold the sentence {sentence!r} of {source}. Rule: the row quotes the audit text word for word. Fix: copy the sentence or delete the claim."]


def audit_docs_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    row = audit_row((root / README_FILE).read_text())
    if row is None:
        return [f"{README_FILE} has no row that starts with {AUDIT_ROW_START!r}. Rule: the README documents the audit. Fix: restore the row."]
    headings = module_constant((root / AUDIT_SOURCE).read_text(), SECTIONS_NAME)
    sections = [heading.removeprefix(HEADING_PREFIX) for heading in headings]
    members = member_names((root / RECOMMEND_SOURCE).read_text(), RECOMMENDATION_CLASS)
    recommendations = [name.lower().replace(NAME_WORD_SEPARATOR, " ") for name in members]
    errors = list_errors(row, SECTIONS_CLAIM, sections, "report sections")
    errors += list_errors(row, RECOMMENDATIONS_CLAIM, recommendations, "recommendations")
    for source, name in QUOTED_CONSTANTS:
        errors += quoted_sentence_errors(row, module_constant((root / source).read_text(), name), f"{source}:{name}")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


CHECKS = {"audit-docs": audit_docs_errors}
