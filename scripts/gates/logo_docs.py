import re
from pathlib import Path
from xml.etree import ElementTree

README_FILE = Path("README.md")
LOGO_FILE = Path("site") / "src" / "logo.svg"
SITE_TEMPLATE = Path("site") / "src" / "index.html"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
SWIRL_PATH = "M60 60 A5 5 0 0 1 70 60 A10 10 0 0 1 50 60 A15 15 0 0 1 80 60 A20 20 0 0 1 40 60 A25 25 0 0 1 90 60"
LOGO_PATH_TEXT = re.escape(LOGO_FILE.as_posix())
LOGO_LINK = re.compile(r"!\[[^\]]+\]\(" + LOGO_PATH_TEXT + r"\)|<img(?=[^>]*\bsrc=\"" + LOGO_PATH_TEXT + r"\")(?=[^>]*\balt=\"[^\"]+\")[^>]*>")
SECTION_START = "\n## "


def logo_file_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    if not (root / LOGO_FILE).is_file():
        return [f"{LOGO_FILE} does not exist. Rule: the README opens with the logo. Fix: restore the file."]
    try:
        svg = ElementTree.fromstring((root / LOGO_FILE).read_text())
    except ElementTree.ParseError as error:
        return [f"{LOGO_FILE} is not valid XML: {error}. Rule: the logo is a valid SVG. Fix: restore the file."]
    if svg.tag != f"{{{SVG_NAMESPACE}}}svg":
        return [f"{LOGO_FILE} has the root element {svg.tag!r}, not an svg element in {SVG_NAMESPACE}. Rule: the logo is a valid SVG. Fix: restore the file."]
    if SWIRL_PATH not in {path.get("d") for path in svg.iter(f"{{{SVG_NAMESPACE}}}path")}:
        return [f"{LOGO_FILE} has no swirl path. Rule: the logo is the red swirl badge. Fix: restore the path."]
    assert svg.tag.endswith("svg"), f"a valid logo has an svg root, got {svg.tag!r}"
    return []


def readme_logo_errors(root):
    assert root.is_dir(), f"{root} is not a directory. Fix: pass the repository root."
    opening = (root / README_FILE).read_text().split(SECTION_START, 1)[0]
    errors = [] if LOGO_LINK.search(opening) else [f"{README_FILE} does not show {LOGO_FILE} above its first section. Rule: the README opens with the logo. Fix: add the image link with a description."]
    errors += logo_file_errors(root)
    if f'd="{SWIRL_PATH}"' not in (root / SITE_TEMPLATE).read_text():
        errors.append(f"{SITE_TEMPLATE} does not draw the swirl path of {LOGO_FILE}. Rule: the page and the README show one logo. Fix: copy the path from the logo file.")
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}"
    return errors


CHECKS = {"readme-logo": readme_logo_errors}
