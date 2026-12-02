from pathlib import Path

import pytest
from files import write_tree
from python_floor import calls_since_313, floor_errors

REPO_ROOT = Path(__file__).resolve().parents[2]
BAD_READ = "from pathlib import Path\ntext = Path('a').read_text(encoding='utf-8', newline='')\n"
BAD_WRITE = "from pathlib import Path\nPath('a').write_text('x', newline='')\n"
GOOD = "from pathlib import Path\nwith Path('a').open(encoding='utf-8', newline='') as handle:\n    text = handle.read()\nother = Path('a').read_text(encoding='utf-8')\n"


@pytest.mark.parametrize("source", [BAD_READ, BAD_WRITE])
def test_a_text_method_with_newline_is_found(source):
    found = calls_since_313(source)
    assert len(found) == 1 and found[0][0] == 2, f"got {found}"


def test_open_with_newline_and_a_plain_read_text_are_allowed():
    found = calls_since_313(GOOD)
    assert found == [], f"got {found}"


def test_the_gate_names_the_file_and_line_of_a_bad_call(tmp_path):
    write_tree(tmp_path, {"src/a.py": BAD_READ, "scripts/b.py": GOOD})
    errors = floor_errors(tmp_path)
    assert len(errors) == 1 and errors[0].startswith("src/a.py:2 "), f"got {errors}"


def test_a_tree_with_no_source_folder_has_no_error(tmp_path):
    errors = floor_errors(tmp_path)
    assert errors == [], f"got {errors}"


def test_the_repository_has_no_call_that_needs_python_3_13():
    errors = floor_errors(REPO_ROOT)
    assert errors == [], f"got {errors}"
