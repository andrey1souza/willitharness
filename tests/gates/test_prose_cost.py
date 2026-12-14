import re

from audit_fixtures import copy_audit_fixture
from files import write_tree

from willitharness.audit import build_audit
from willitharness.prose_cost import MIN_SENTENCE_CHARACTERS, prose_sentences_of

SHARE_SCALE = 1000
LONG_A = "Always run the full test suite before you push."
LONG_B = "Always run the full test suite before you commit."
FORBIDDEN_PHRASES = ("same as prompting", "the same as just prompting")
LINE = re.compile(r"^- (?P<path>\S+): (?P<kind>\w+), (?P<loads>always loaded|on demand), (?P<chars>\d+) characters, (?P<tenths>\d+)\.(?P<frac>\d)%$")
TOTAL = re.compile(r"^Always loaded: (\d+) characters, .*\nOn demand: (\d+) characters, .*\nTotal: (\d+) characters in (\d+) files\.$", re.MULTILINE)
DUPLICATE = re.compile(r'^- "(?P<text>.*)" is in: (?P<paths>.*)$', re.MULTILINE)
BACKED = "Script-backed rules:"
PLUGIN_REPO = "plugin-repo"
AGENTS_ONLY = "agents-only"


def prose_of(folder, ceiling=None):
    report = build_audit(folder.resolve(), ceiling=(ceiling or folder).resolve())
    assert "## Prose" in report, f"the report has no Prose section: {report!r}"
    return report.split("## Prose")[1].split("## Limits")[0], report


def source_lines(section):
    return [found for line in section.splitlines() if (found := LINE.match(line))]


def listed_duplicates(section):
    return {found["text"]: found["paths"].split(", ") for found in DUPLICATE.finditer(section)}


def backed_of(section):
    return section.split(BACKED)[1] if BACKED in section else ""


def test_PC1_each_prose_file_is_listed_with_its_characters_and_load_class(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": "- Rule one here.\n", ".claude/rules/a.md": "---\npaths: x\n---\nA rule.\n", ".claude/rules/b.md": "Plain rule.\n", "plugin/agents/r.md": "Agent text.\n"})
    section, _ = prose_of(tmp_path)
    found = {line["path"]: (line["kind"], line["loads"], int(line["chars"])) for line in source_lines(section)}
    expected = {
        "CLAUDE.md": ("instruction", "always loaded", len("- Rule one here.\n")),
        ".claude/rules/a.md": ("rule", "on demand", len("---\npaths: x\n---\nA rule.\n")),
        ".claude/rules/b.md": ("rule", "always loaded", len("Plain rule.\n")),
        "plugin/agents/r.md": ("agent", "on demand", len("Agent text.\n")),
    }
    assert found == expected, f"got {found}"


def test_PC2_the_shares_of_the_sources_add_up_to_the_whole_in_integers(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": "x" * 70, "plugin/agents/r.md": "y" * 30, "plugin/commands/c.md": "z" * 33})
    section, _ = prose_of(tmp_path)
    always, on_demand, total, count = map(int, TOTAL.search(section).groups())
    lines = source_lines(section)
    assert always + on_demand == total == sum(int(line["chars"]) for line in lines) and count == len(lines) == 3, f"got {section!r}"
    assert always == 70 and on_demand == 63, f"got {section!r}"
    for line in lines:
        assert int(line["tenths"]) * 10 + int(line["frac"]) == int(line["chars"]) * SHARE_SCALE // total, f"wrong share in {line.string}"


def test_PC2_a_user_level_file_is_a_separate_line_and_not_in_the_total(tmp_path):
    repo = tmp_path / "repo"
    write_tree(tmp_path, {"CLAUDE.md": "u" * 40})
    write_tree(repo, {"CLAUDE.md": "r" * 10})
    section, _ = prose_of(repo, ceiling=tmp_path)
    assert "Total: 10 characters in 1 files." in section, f"got {section!r}"
    assert f"{tmp_path.resolve()}/CLAUDE.md: 40 characters" in section, f"got {section!r}"


def test_RD1_a_sentence_equal_after_trimming_and_lower_casing_in_two_components_lists_both(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {LONG_A}\n", "plugin/agents/r.md": f"  {LONG_A.upper()}  \n"})
    section, _ = prose_of(tmp_path)
    assert listed_duplicates(section) == {LONG_A.lower(): ["CLAUDE.md", "plugin/agents/r.md"]}, f"got {section!r}"


def test_two_sentences_that_differ_by_one_word_are_not_duplicates(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {LONG_A}\n", "plugin/agents/r.md": f"{LONG_B}\n"})
    section, _ = prose_of(tmp_path)
    assert listed_duplicates(section) == {}, f"got {section!r}"


def test_a_sentence_repeated_inside_one_component_is_not_a_duplicate(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {LONG_A}\n- {LONG_A}\n"})
    section, _ = prose_of(tmp_path)
    assert listed_duplicates(section) == {}, f"got {section!r}"


def test_a_sentence_in_a_fenced_block_or_a_code_span_is_ignored(tmp_path):
    same = f"```\n{LONG_A}\n```\nNote: `{LONG_A}`\n"
    write_tree(tmp_path, {"CLAUDE.md": same, "plugin/agents/r.md": same})
    section, _ = prose_of(tmp_path)
    assert listed_duplicates(section) == {}, f"got {section!r}"


def test_two_sentences_that_differ_only_inside_a_code_span_are_not_duplicates(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": "Run `make one` before you push the work.\n", "plugin/agents/r.md": "Run `make two` before you push the work.\n"})
    section, _ = prose_of(tmp_path)
    assert listed_duplicates(section) == {}, f"got {section!r}"


def test_a_sentence_shorter_than_the_minimum_is_ignored(tmp_path):
    short = "Yes, do it."
    assert len(short) < MIN_SENTENCE_CHARACTERS <= len(LONG_A), f"the minimum {MIN_SENTENCE_CHARACTERS} must separate {short!r} from {LONG_A!r}"
    write_tree(tmp_path, {"CLAUDE.md": f"- {short}\n", "plugin/agents/r.md": f"- {short}\n"})
    section, _ = prose_of(tmp_path)
    assert listed_duplicates(section) == {}, f"got {section!r}"


def test_a_paragraph_splits_at_sentence_end_and_a_bullet_is_its_own_sentence():
    text = f"# Title of the file\n\n{LONG_A} {LONG_B}\n- {LONG_A}\n  continued over two lines here.\n"
    expected = [LONG_A.lower(), LONG_B.lower(), LONG_A.lower(), "continued over two lines here."]
    assert prose_sentences_of(text) == expected, f"got {prose_sentences_of(text)}"


def test_a_sentence_is_not_split_after_an_abbreviation():
    for abbreviation in ("e.g.", "i.e.", "etc.", "vs."):
        for follower in ("run", "Run"):
            text = f"Use other tools, {abbreviation} {follower} the full linter before every commit please."
            assert prose_sentences_of(text) == [text.lower()], f"split after {abbreviation} before {follower}: {prose_sentences_of(text)}"


def test_RD1_a_rule_naming_a_script_that_exists_is_script_backed_and_a_missing_script_is_not(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": "- Run `scripts/check.sh` before every commit.\n- Run `scripts/gone.sh` before every release.\n", "scripts/check.sh": "echo ok\n"})
    section, _ = prose_of(tmp_path)
    backed = backed_of(section)
    assert "CLAUDE.md:1" in backed and "scripts/check.sh" in backed, f"got {section!r}"
    assert "CLAUDE.md:2" not in backed and "gone.sh" not in backed, f"a missing script was listed: {section!r}"


def test_RD2_the_free_report_never_says_a_component_is_the_same_as_prompting(tmp_path):
    for name in (PLUGIN_REPO, AGENTS_ONLY):
        copy = copy_audit_fixture(tmp_path, name)
        _, report = prose_of(copy)
        assert not [phrase for phrase in FORBIDDEN_PHRASES if phrase in report.lower()], f"{name} report holds one of {FORBIDDEN_PHRASES}"


def test_the_phrase_check_can_fail():
    assert [phrase for phrase in FORBIDDEN_PHRASES if phrase in "This rule is the same as prompting.".lower()], f"the phrase check must catch one of {FORBIDDEN_PHRASES}"


def test_a_sentence_of_exactly_the_minimum_length_counts_and_one_character_less_does_not():
    assert prose_sentences_of("Always run all tests.\n") == ["always run all tests."], "a sentence of 20 characters must count"
    assert prose_sentences_of("Always run all test.\n") == [], "a sentence of 19 characters must not count"


def test_a_sentence_with_extra_spaces_and_tabs_equals_the_same_sentence_with_single_spaces():
    found = prose_sentences_of("Always run  the full\ttest suite before you push.\n")
    assert found == ["always run the full test suite before you push."], f"got {found}"


def test_a_sentence_in_three_components_lists_all_three_paths(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {LONG_A}\n", "plugin/agents/r.md": f"{LONG_A}\n", "plugin/agents/s.md": f"{LONG_A}\n"})
    section, _ = prose_of(tmp_path)
    assert listed_duplicates(section) == {LONG_A.lower(): ["CLAUDE.md", "plugin/agents/r.md", "plugin/agents/s.md"]}, f"got {section!r}"


def test_a_masked_file_is_not_counted_and_is_reported_as_not_counted(tmp_path):
    write_tree(tmp_path, {"CLAUDE.md": f"- {LONG_A}\n", "AGENTS.md": f"- {LONG_B}\n"})
    section, _ = prose_of(tmp_path)
    assert [line["path"] for line in source_lines(section)] == ["CLAUDE.md"], f"a masked file must not be a source line, got {section!r}"
    assert "Not counted: 1 masked files" in section, f"got {section!r}"
