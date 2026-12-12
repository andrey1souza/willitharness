import pytest
from files import write_tree

from willitharness.rule_class import COMMAND, ENFORCED, NOT_TESTABLE, REASON_MISSING_PATH, REASON_SHARED_NAME, classify_rule, existing_script, extract_rules, shares_bare_name

FILES = {"scripts/check.sh": "#!/usr/bin/env bash\n", "README.md": "readme\n", "generated/out.txt": "x\n"}
SOURCE = "AGENTS.md"
GOLDEN = (
    ("Run `scripts/check.sh` before every commit.", ENFORCED, None),
    ("Run `scripts/check.sh --all` before every commit.", ENFORCED, None),
    ("Never use `pkill` while agents run.", COMMAND, "forbids"),
    ("Do not run `git push --force`.", COMMAND, "forbids"),
    ("Always run `make test` before you commit.", COMMAND, "requires"),
    ("Use `git -C PATH` instead of `cd PATH && git`.", COMMAND, "requires"),
    ("Run `scripts/missing.sh` before you push.", NOT_TESTABLE, None),
    ("Keep `README.md` short.", NOT_TESTABLE, None),
    ("Use `snake_case` for Python names.", NOT_TESTABLE, None),
    ("Never edit files under `generated/`.", NOT_TESTABLE, None),
    ("Write sentences of 20 words or fewer.", NOT_TESTABLE, None),
    ("Never use the force flag.", NOT_TESTABLE, None),
    ("Keep the `git status` output short.", NOT_TESTABLE, None),
    ("`npm ci && npx tsc --noEmit`", COMMAND, "requires"),
    ("`node scripts/eval/run-checks.ts --lint`", COMMAND, "requires"),
    ("`env -u CLAUDECODE zanity check . --baseline zanity-baseline.json`", COMMAND, "requires"),
    ("`scripts/missing.sh`", NOT_TESTABLE, None),
    ("Never push to `main`. Never force-push it. Push a branch with an explicit refspec: `git push origin BRANCH:refs/heads/BRANCH`.", COMMAND, "requires"),
    ("Before every commit you must always run the whole set of checks as `make test`.", COMMAND, "requires"),
    ("Stop. Then `make test` runs.", NOT_TESTABLE, None),
)


@pytest.mark.parametrize(("text", "label", "direction"), GOLDEN)
def test_each_rule_gets_its_golden_class(tmp_path, text, label, direction):
    write_tree(tmp_path, FILES)
    verdict = classify_rule(text, tmp_path)
    assert (verdict.label, verdict.direction) == (label, direction), f"{text!r} got {verdict}"
    assert verdict.reason.strip(), f"{text!r} has no reason"


def test_a_prose_rule_never_becomes_a_command_rule(tmp_path):
    write_tree(tmp_path, FILES)
    prose = ("Never use the force flag.", "Use `snake_case` for Python names.", "Keep `README.md` short.")
    assert [classify_rule(text, tmp_path).label for text in prose] == [NOT_TESTABLE] * len(prose), f"a prose rule became a command rule: {prose}"


def test_a_backticked_path_that_does_not_exist_is_not_script_backed(tmp_path):
    write_tree(tmp_path, FILES)
    verdict = classify_rule("Run `scripts/missing.sh` before you push.", tmp_path)
    assert verdict.label == NOT_TESTABLE and "scripts/missing.sh" in verdict.reason and "does not exist" in verdict.reason, f"got {verdict}"


def test_a_path_outside_the_repo_is_not_script_backed(tmp_path):
    repo = tmp_path / "repo"
    write_tree(repo, FILES)
    write_tree(tmp_path, {"outside.sh": "x\n"})
    assert classify_rule("Run `../outside.sh` first.", repo).label == NOT_TESTABLE, "a script outside the repo must not count"


def test_the_extractor_reads_bullets_with_continuation_lines_and_skips_fences(tmp_path):
    text = "# Title\n\nProse is not a rule.\n\n- First rule.\n  It goes on.\n* Second rule.\n1. Third rule.\n\n```\n- code bullet\n```\n"
    rules = extract_rules(SOURCE, text)
    assert [(rule.line, rule.text) for rule in rules] == [(5, "First rule. It goes on."), (7, "Second rule."), (8, "Third rule.")], f"got {rules}"


BACKTICK_CLAIM = "names no command in backticks"


@pytest.mark.parametrize(("text", "label", "direction"), GOLDEN)
def test_a_reason_never_contradicts_the_text(tmp_path, text, label, direction):
    write_tree(tmp_path, FILES)
    verdict = classify_rule(text, tmp_path)
    assert not ("`" in text and BACKTICK_CLAIM in verdict.reason), f"{text!r} has backticks but its reason says {verdict.reason!r}. Fix: state what the backticked text is."


BARE_NAME = "verify_all.py"
BARE_RULE = f"Run `{BARE_NAME}` before every commit."
SCRIPT_FOLDER = "bin"
SCRIPT_PATH = f"{SCRIPT_FOLDER}/{BARE_NAME}"
OTHER_PATH = f"tools/{BARE_NAME}"
SCRIPT_TEXT = "print('ok')\n"
SKIPPED_FOLDERS = (".venv/lib", ".git", ".hidden", "node_modules/pkg", "__pycache__")


def test_a_bare_script_name_gives_the_one_file_of_that_name_in_a_folder(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT, "bin/other.py": SCRIPT_TEXT})
    assert existing_script(tmp_path, BARE_NAME) == SCRIPT_PATH, f"got {existing_script(tmp_path, BARE_NAME)!r}. Fix: return the path of the one file with that name."


def test_a_bare_script_name_gives_the_path_of_a_file_in_a_deep_folder(tmp_path):
    deep = f"a/b/c/{BARE_NAME}"
    write_tree(tmp_path, {deep: SCRIPT_TEXT})
    assert existing_script(tmp_path, BARE_NAME) == deep, f"got {existing_script(tmp_path, BARE_NAME)!r}. Fix: walk every folder."


def test_a_bare_script_name_with_two_files_gives_no_claim(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT, OTHER_PATH: SCRIPT_TEXT})
    assert existing_script(tmp_path, BARE_NAME) is None, f"got {existing_script(tmp_path, BARE_NAME)!r}. Rule: an ambiguous name gives no claim."


def test_a_bare_script_name_with_no_file_gives_no_claim(tmp_path):
    write_tree(tmp_path, {"bin/other.py": SCRIPT_TEXT})
    assert existing_script(tmp_path, BARE_NAME) is None, f"got {existing_script(tmp_path, BARE_NAME)!r}. Rule: a name with no file gives no claim."


def test_a_bare_script_name_at_the_root_wins_over_the_same_name_in_a_folder(tmp_path):
    write_tree(tmp_path, {BARE_NAME: SCRIPT_TEXT, SCRIPT_PATH: SCRIPT_TEXT})
    assert existing_script(tmp_path, BARE_NAME) == BARE_NAME, f"got {existing_script(tmp_path, BARE_NAME)!r}. Rule: a file at the root path keeps today's answer."


@pytest.mark.parametrize("skipped", SKIPPED_FOLDERS)
def test_a_file_in_a_skipped_folder_gives_no_claim(tmp_path, skipped):
    write_tree(tmp_path, {f"{skipped}/{BARE_NAME}": SCRIPT_TEXT})
    assert existing_script(tmp_path, BARE_NAME) is None, f"got {existing_script(tmp_path, BARE_NAME)!r} for a file in {skipped}. Rule: skip dot folders, node_modules and __pycache__."


@pytest.mark.parametrize("skipped", SKIPPED_FOLDERS)
def test_a_file_in_a_skipped_folder_does_not_make_a_name_ambiguous(tmp_path, skipped):
    write_tree(tmp_path, {f"{skipped}/{BARE_NAME}": SCRIPT_TEXT, SCRIPT_PATH: SCRIPT_TEXT})
    assert existing_script(tmp_path, BARE_NAME) == SCRIPT_PATH, f"got {existing_script(tmp_path, BARE_NAME)!r} with a copy in {skipped}. Rule: skipped folders do not count."


def test_a_script_with_a_folder_part_is_not_looked_up_by_its_name(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT})
    assert existing_script(tmp_path, f"scripts/{BARE_NAME}") is None, f"got {existing_script(tmp_path, f'scripts/{BARE_NAME}')!r}. Rule: a folder part keeps the path lookup."


def test_a_script_with_a_folder_part_that_exists_keeps_its_path(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT})
    assert existing_script(tmp_path, SCRIPT_PATH) == SCRIPT_PATH, f"got {existing_script(tmp_path, SCRIPT_PATH)!r}. Rule: a folder part keeps the path lookup."


def test_a_link_to_a_file_outside_the_folder_gives_no_claim(tmp_path):
    repo = tmp_path / "repo"
    write_tree(tmp_path, {f"outside/{BARE_NAME}": SCRIPT_TEXT})
    (repo / SCRIPT_FOLDER).mkdir(parents=True)
    (repo / SCRIPT_PATH).symlink_to(tmp_path / "outside" / BARE_NAME)
    assert existing_script(repo, BARE_NAME) is None, f"got {existing_script(repo, BARE_NAME)!r}. Rule: a link out of the folder does not count."


def test_a_link_to_a_folder_does_not_double_a_file(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT})
    (tmp_path / "alias").symlink_to(tmp_path / SCRIPT_FOLDER)
    assert existing_script(tmp_path, BARE_NAME) == SCRIPT_PATH, f"got {existing_script(tmp_path, BARE_NAME)!r}. Rule: the walk does not follow links to folders."


def test_a_bare_name_in_a_rule_gives_a_script_backed_verdict_with_the_full_path(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT})
    verdict = classify_rule(BARE_RULE, tmp_path)
    assert verdict.label == ENFORCED and SCRIPT_PATH in verdict.reason and "does not exist" not in verdict.reason, f"got {verdict}"


def test_a_bare_name_with_two_files_in_a_rule_is_not_script_backed_and_says_two_files_have_it(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT, OTHER_PATH: SCRIPT_TEXT})
    verdict = classify_rule(BARE_RULE, tmp_path)
    assert verdict.label == NOT_TESTABLE and verdict.reason == REASON_SHARED_NAME.format(path=BARE_NAME), f"got {verdict}. Rule: an ambiguous name gives no claim and its own reason."


def test_a_bare_name_with_no_file_in_a_rule_keeps_the_missing_file_reason(tmp_path):
    write_tree(tmp_path, {"bin/other.py": SCRIPT_TEXT})
    verdict = classify_rule(BARE_RULE, tmp_path)
    assert verdict.reason == REASON_MISSING_PATH.format(path=BARE_NAME), f"got {verdict}. Rule: no file keeps the missing-file reason."


def test_a_bare_name_with_one_file_is_not_shared(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT})
    assert not shares_bare_name(tmp_path, BARE_NAME), f"{BARE_NAME} with one file in {tmp_path} was read as shared. Rule: shared means two or more."


def test_a_bare_name_with_no_file_is_not_shared(tmp_path):
    write_tree(tmp_path, {"bin/other.py": SCRIPT_TEXT})
    assert not shares_bare_name(tmp_path, BARE_NAME), f"{BARE_NAME} with no file in {tmp_path} was read as shared. Rule: shared means two or more."


def test_a_bare_name_with_two_files_is_shared(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT, OTHER_PATH: SCRIPT_TEXT})
    assert shares_bare_name(tmp_path, BARE_NAME), f"{BARE_NAME} with two files in {tmp_path} was not read as shared. Rule: shared means two or more."


def test_a_name_with_a_folder_part_is_not_shared(tmp_path):
    write_tree(tmp_path, {SCRIPT_PATH: SCRIPT_TEXT, OTHER_PATH: SCRIPT_TEXT})
    assert not shares_bare_name(tmp_path, f"scripts/{BARE_NAME}"), f"scripts/{BARE_NAME} in {tmp_path} was read as shared. Rule: only a bare name is shared."
