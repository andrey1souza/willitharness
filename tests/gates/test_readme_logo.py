import pytest

import logo_docs
import repo_checks
from files import write_tree

SWIRL = "M60 60 A5 5 0 0 1 70 60 A10 10 0 0 1 50 60 A15 15 0 0 1 80 60 A20 20 0 0 1 40 60 A25 25 0 0 1 90 60"
LOGO_PATH = "site/src/logo.svg"
GOOD_README = f"# t\n\n![t logo: a red swirl badge]({LOGO_PATH})\n\nGoal.\n\n## Next\nx\n"
GOOD_LOGO = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><circle cx="60" cy="60" r="56"/><path d="{SWIRL}"/></svg>\n'
GOOD_PAGE = f'<svg class="icon"><path d="{SWIRL}" class="stroke-white"/></svg>\n'
GOOD_FILES = {"README.md": GOOD_README, LOGO_PATH: GOOD_LOGO, "site/src/index.html": GOOD_PAGE}


def test_a_readme_that_opens_with_an_existing_swirl_logo_passes(tmp_path):
    write_tree(tmp_path, GOOD_FILES)
    assert logo_docs.readme_logo_errors(tmp_path) == [], "a README with the logo link, the file and the page path must pass"
    assert "readme-logo" in repo_checks.CHECKS, "the logo check must be registered"


def test_a_readme_without_the_logo_link_is_reported(tmp_path):
    write_tree(tmp_path, {**GOOD_FILES, "README.md": GOOD_README.replace(f"![t logo: a red swirl badge]({LOGO_PATH})\n\n", "")})
    errors = logo_docs.readme_logo_errors(tmp_path)
    assert len(errors) == 1 and "does not show site/src/logo.svg above its first section" in errors[0], f"got {errors}"


def test_a_centered_logo_image_with_a_description_passes(tmp_path):
    centered = f'# t\n\n<div align="center">\n\n<img src="{LOGO_PATH}" alt="t logo" width="120">\n\nGoal.\n\n</div>\n\n## Next\nx\n'
    write_tree(tmp_path, {**GOOD_FILES, "README.md": centered})
    assert logo_docs.readme_logo_errors(tmp_path) == [], "an img tag with the logo path and a description must pass"


@pytest.mark.parametrize(
    "image",
    [
        f'<img src="{LOGO_PATH}" width="120">',
        f'<img src="{LOGO_PATH}" alt="" width="120">',
        '<img src="site/src/other.svg" alt="t logo">',
    ],
)
def test_a_centered_image_that_is_not_the_described_logo_is_reported(tmp_path, image):
    write_tree(tmp_path, {**GOOD_FILES, "README.md": f'# t\n\n<div align="center">\n\n{image}\n\n</div>\n\n## Next\nx\n'})
    errors = logo_docs.readme_logo_errors(tmp_path)
    assert len(errors) == 1 and "above its first section" in errors[0], f"got {errors}"


def test_a_logo_link_below_the_first_section_is_reported(tmp_path):
    readme = f"# t\n\nGoal.\n\n## Next\n![t logo: a red swirl badge]({LOGO_PATH})\n"
    write_tree(tmp_path, {**GOOD_FILES, "README.md": readme})
    errors = logo_docs.readme_logo_errors(tmp_path)
    assert len(errors) == 1 and "above its first section" in errors[0], f"got {errors}"


def test_a_logo_link_with_no_description_is_reported(tmp_path):
    write_tree(tmp_path, {**GOOD_FILES, "README.md": GOOD_README.replace("![t logo: a red swirl badge]", "![]")})
    errors = logo_docs.readme_logo_errors(tmp_path)
    assert len(errors) == 1 and "above its first section" in errors[0], f"got {errors}"


def test_a_missing_logo_file_is_reported(tmp_path):
    write_tree(tmp_path, GOOD_FILES)
    (tmp_path / LOGO_PATH).unlink()
    errors = logo_docs.readme_logo_errors(tmp_path)
    assert errors == ["site/src/logo.svg does not exist. Rule: the README opens with the logo. Fix: restore the file."], f"got {errors}"


@pytest.mark.parametrize(
    "logo, message",
    [
        ("<svg xmlns=", "is not valid XML"),
        (GOOD_LOGO.replace("http://www.w3.org/2000/svg", "http://example.com/other"), "has the root element"),
        (GOOD_LOGO.replace("<svg ", "<div ").replace("</svg>", "</div>"), "has the root element"),
        (GOOD_LOGO.replace(SWIRL, "M0 0"), "has no swirl path"),
        (GOOD_LOGO.replace("<path", "<line"), "has no swirl path"),
    ],
)
def test_a_logo_file_that_is_not_the_swirl_svg_is_reported(tmp_path, logo, message):
    write_tree(tmp_path, {**GOOD_FILES, LOGO_PATH: logo})
    errors = logo_docs.readme_logo_errors(tmp_path)
    assert len(errors) == 1 and message in errors[0], f"got {errors}"


def test_a_page_that_draws_another_swirl_is_reported(tmp_path):
    write_tree(tmp_path, {**GOOD_FILES, "site/src/index.html": GOOD_PAGE.replace(SWIRL, "M0 0")})
    errors = logo_docs.readme_logo_errors(tmp_path)
    assert len(errors) == 1 and "does not draw the swirl path" in errors[0], f"got {errors}"
