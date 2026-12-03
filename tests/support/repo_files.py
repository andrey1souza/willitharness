from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO_ROOT / "docs" / "contract.md"
FEATURES_PATH = REPO_ROOT / "features"
TAG_MARK = "@"


def contract_text():
    assert CONTRACT_PATH.is_file(), f"{CONTRACT_PATH} is not a file. Fix: restore the contract."
    return CONTRACT_PATH.read_text()


def features_without_tags(destination, names):
    assert names, "features_without_tags needs the tags to remove. Fix: name at least one."
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(FEATURES_PATH.glob("*.feature")):
        lines = [
            " ".join(word for word in line.split(" ") if word.removeprefix(TAG_MARK) not in names) if line.strip().startswith(TAG_MARK) else line
            for line in path.read_text().splitlines()
        ]
        (destination / path.name).write_text("\n".join(lines) + "\n")
    assert any(destination.glob("*.feature")), f"features_without_tags wrote no file to {destination}"
    return destination
