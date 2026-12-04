import json
import re
import statistics
from decimal import Decimal
from pathlib import Path

from willitharness.prose_cost import share_of

RESULT_FOLDER = Path("fixtures") / "experiments"
HAND_LISTS = {"EX1": RESULT_FOLDER / "ex1-hand-list.json", "EX1B": RESULT_FOLDER / "ex1b-hand-list.json"}
HAND_LIST_FILE = HAND_LISTS["EX1"]
RESULT_FILES = {name: RESULT_FOLDER / f"{name.lower()}.json" for name in ("EX1", "EX1B", "EX2", "EX3", "EX4", "EX5", "EX6")}
REQUIRED_KEYS = ("experiment", "date", "command", "criterion", "passed", "data", "summary")
DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}")
HOME_PATH = re.compile(r"(?:/Users|/home)/[^/\s\"'`]+/")
TOP_COUNT = 3
OWNER_BAR_RIGHT = 9
OWNER_BAR_OF = 10
SHARE_MISMATCH_SUFFIX = "_share_mismatches"
OWNER_AUTHOR = "owner"
AGENT_AUTHOR = "agent"
EX1_ENTRY_KEYS = ("hand", "inventory", "v0_listed")
SKILL_KIND = "skill"
AGENT_KIND = "agent"
COMMAND_KIND = "command"
OUTSIDE_FOLDERS = ("own", "other")


def read_result(root, name):
    assert isinstance(root, Path) and name in RESULT_FILES, f"read_result needs a root and one of {sorted(RESULT_FILES)}, got {root!r} and {name!r}. Fix: pass the repository root and an experiment name."
    path = root / RESULT_FILES[name]
    assert path.is_file(), f"{path} does not exist. Rule: each free experiment has a stored result. Fix: run the experiment and store its file."
    result = json.loads(path.read_text())
    assert isinstance(result, dict), f"{path} must hold one JSON object, got {type(result).__name__}. Fix: rewrite the file."
    return result


def hand_triples(hand_list):
    assert isinstance(hand_list, dict) and "repos" in hand_list, f"hand_triples needs the hand list object, got {hand_list!r}. Fix: pass the parsed hand list file."
    found = {repo: sorted(f"{item['kind']}|{item['path']}|{item['name']}" for item in entry["components"]) for repo, entry in hand_list["repos"].items()}
    assert all(found.values()), f"each repository of the hand list needs a component, got {found!r}. Fix: complete the hand list."
    return found


def ex1_summary(data):
    assert "repos" in data, f"EX1 data needs repos, got {sorted(data)}. Fix: store the repos."
    repos = data["repos"]
    entries = list(repos.values())
    for key in EX1_ENTRY_KEYS:
        assert all(key in entry for entry in entries), f"each EX1 repo needs the key {key}, got {[sorted(entry) for entry in entries]}. Fix: store {key} for each repo."
    hands = [set(entry["hand"]) for entry in entries]
    inventories = [set(entry["inventory"]) for entry in entries]
    pairs = list(zip(hands, inventories))
    summary = {
        "repos": len(repos),
        "repos_equal": sum(hand == inventory for hand, inventory in pairs),
        "hand_components": sum(map(len, hands)),
        "inventory_components": sum(map(len, inventories)),
        "extra_components": sum(len(inventory - hand) for hand, inventory in pairs),
        "missing_components": sum(len(hand - inventory) for hand, inventory in pairs),
        "v0_listed_components": sum(entry["v0_listed"] for entry in entries),
    }
    assert len(hands) == len(inventories) == summary["repos"], f"EX1 lost a repo: {summary!r}. Fix: store a hand list and an inventory for each repo."
    assert summary["repos_equal"] <= summary["repos"], f"EX1 counted more equal repos than repos: {summary!r}. Fix: count each repo once."
    return summary


def ex1_passed(data):
    summary = ex1_summary(data)
    assert summary["repos"] > 0, f"EX1 compared no repo: {summary!r}. Fix: store the repos."
    assert "hand_list_author" in data, f"EX1 needs the key hand_list_author, got {sorted(data)}. Fix: store the author."
    assert data["hand_list_author"] in (OWNER_AUTHOR, AGENT_AUTHOR), f"EX1 needs the hand list author owner or agent, got {data['hand_list_author']!r}. Fix: store the author."
    if summary["repos_equal"] != summary["repos"]:
        return False
    return True if data["hand_list_author"] == OWNER_AUTHOR else None


def rows_of_kind(data, kind):
    assert "components" in data and kind in (SKILL_KIND, AGENT_KIND, COMMAND_KIND), f"rows_of_kind needs the EX2 data and a kind, got {sorted(data)} and {kind!r}. Fix: store the components."
    rows = [row for row in data["components"] if row["kind"] == kind]
    assert all("sessions" in row for row in rows), f"each EX2 row needs a session count, got {rows!r}. Fix: store sessions."
    return rows


def silent_count(rows):
    assert all("calls" in row and "slash" in row for row in rows), f"each row needs calls and slash, got {rows!r}. Fix: store both counts."
    silent = sum(row["calls"] + row["slash"] == 0 for row in rows)
    assert 0 <= silent <= len(rows), f"silent_count gave {silent} for {len(rows)} rows. Fix: count each row once."
    return silent


def ex2_summary(data):
    skills, agents, commands = (rows_of_kind(data, kind) for kind in (SKILL_KIND, AGENT_KIND, COMMAND_KIND))
    sessions = [row["sessions"] for row in skills]
    outside = [sum(row["by_folder"][folder] for folder in OUTSIDE_FOLDERS) for row in skills]
    sample = data["sample"]
    summary = {
        "sessions_read": data["sessions_read"],
        "own_folder_sessions": data["own_folder_sessions"],
        "skills": len(skills),
        "skills_without_calls": silent_count(skills),
        "skills_without_calls_outside_scratch": outside.count(0),
        "agents_without_calls": silent_count(agents),
        "commands_without_calls": silent_count(commands),
        "least_sessions_of_a_skill": min(sessions),
        "median_sessions_of_a_skill": statistics.median(sessions),
        "most_sessions_of_a_skill": max(sessions),
        "sampled_sessions": len(sample),
        "compared_counts": sum(len(item["components"]) for item in sample),
        "count_mismatches": sum(row["tool"] != row["independent"] for item in sample for row in item["components"]),
    }
    assert summary["skills"] > 0, f"EX2 found no skill in {sorted(data)}. Fix: store the components of the plugin."
    assert summary["own_folder_sessions"] <= summary["sessions_read"], f"EX2 counted more own sessions than sessions: {summary!r}. Fix: count own sessions inside the sessions read."
    return summary


def ex2_passed(data):
    summary = ex2_summary(data)
    assert summary["count_mismatches"] <= summary["compared_counts"], f"EX2 counted more mismatches than counts: {summary!r}. Fix: count each pair once."
    assert summary["sampled_sessions"] >= 0, f"EX2 sampled a negative number of sessions: {summary!r}. Fix: count sessions only."
    return summary["sampled_sessions"] > 0 and summary["count_mismatches"] == 0


def files_to_half(sizes):
    assert sizes and all(size >= 0 for size in sizes), f"files_to_half needs sizes, got {sizes!r}. Fix: pass the characters of each file."
    total, running = sum(sizes), 0
    for count, size in enumerate(sorted(sizes, reverse=True), start=1):
        running += size
        if running * 2 >= total:
            assert 1 <= count <= len(sizes), f"files_to_half counted {count} files of {len(sizes)}. Fix: count each file once."
            return count
    raise AssertionError(f"files_to_half reached no half of {total} in {sizes!r}. Fix: pass non-negative sizes.")


def prose_numbers(repo, entry):
    assert isinstance(entry, dict) and "files" in entry, f"prose_numbers needs the EX3 entry of {repo!r}, got {entry!r}. Fix: store the files of the repo."
    files = entry["files"]
    sizes = [item["characters"] for item in files]
    numbers = {f"{repo}_files": len(sizes), f"{repo}_characters": sum(sizes)}
    if sizes:
        total = sum(sizes)
        numbers[f"{repo}_top_{TOP_COUNT}_percent"] = float(Decimal(share_of(sum(sorted(sizes, reverse=True)[:TOP_COUNT]), total).rstrip("%")))
        numbers[f"{repo}_files_to_half"] = files_to_half(sizes)
        numbers[f"{repo}{SHARE_MISMATCH_SUFFIX}"] = sum(item["share"] != share_of(item["characters"], total) for item in files)
    assert numbers[f"{repo}_files"] == len(files), f"prose_numbers lost a file of {repo}: {numbers!r}. Fix: count each file once."
    return numbers


def ex3_summary(data):
    assert "repos" in data, f"EX3 data needs repos, got {sorted(data)}. Fix: store the repos."
    repos = data["repos"]
    summary = {"repos": len(repos), "repos_with_prose": sum(bool(entry["files"]) for entry in repos.values())}
    for repo, entry in repos.items():
        summary.update(prose_numbers(repo, entry))
    assert summary["repos_with_prose"] <= summary["repos"], f"EX3 counted more repos with prose than repos: {summary!r}. Fix: count each repo once."
    return summary


def ex3_passed(data):
    summary = ex3_summary(data)
    mismatches = sum(value for key, value in summary.items() if key.endswith(SHARE_MISMATCH_SUFFIX))
    apart = all(entry["user_level_apart"] for entry in data["repos"].values())
    assert mismatches >= 0, f"EX3 counted a negative mismatch total: {summary!r}. Fix: count mismatches only."
    assert apart in (True, False), f"EX3 read {apart!r} for the user-level lines. Fix: store a flag for each repo."
    return summary["repos_with_prose"] > 0 and apart and mismatches == 0


def ex4_summary(data):
    assert "cases" in data and "controls" in data, f"EX4 data needs cases and controls, got {sorted(data)}. Fix: store both."
    cases, controls = data["cases"], data["controls"]
    summary = {
        "cases": len(cases),
        "predicted_masked": sum(case["predicted"] == "masked" for case in cases),
        "predicted_loaded": sum(case["predicted"] == "loaded" for case in cases),
        "probe_results_stored": sum(case["probe"] is not None for case in cases),
        "controls_predicted_masked": sum(control["predicted"] == "masked" for control in controls),
    }
    assert summary["predicted_masked"] + summary["predicted_loaded"] == summary["cases"], f"EX4 has a prediction that is neither masked nor loaded: {summary!r}. Fix: store masked or loaded."
    assert summary["probe_results_stored"] <= summary["cases"], f"EX4 stored more probe results than cases: {summary!r}. Fix: store one result for each case."
    return summary


def ex4_passed(data):
    cases = data["cases"]
    assert cases, f"EX4 needs cases, got {cases!r}. Fix: store the cases."
    assert all(case["predicted"] in ("masked", "loaded") for case in cases), f"each EX4 prediction must be masked or loaded, got {cases!r}. Fix: store the prediction."
    if any(case["probe"] is None for case in cases):
        return None
    return all(case["predicted"] == case["probe"] for case in cases)


def ex5_summary(data):
    assert "classes" in data, f"EX5 data needs classes, got {sorted(data)}. Fix: store the classes."
    summary = {}
    for name, entry in data["classes"].items():
        key, sample = name.replace("-", "_"), entry["sample"]
        summary[f"{key}_pool"] = entry["pool"]
        summary[f"{key}_sampled"] = len(sample)
        summary[f"{key}_mechanical_ok"] = sum(item["mechanical_ok"] for item in sample)
        summary[f"{key}_owner_verdicts_stored"] = sum(item["owner_verdict"] is not None for item in sample)
    assert summary, "EX5 stored no class. Fix: store the duplicate and script-backed classes."
    assert all(value >= 0 for value in summary.values()), f"EX5 counted a negative number: {summary!r}. Fix: count items only."
    return summary


def ex5_passed(data):
    samples = [entry["sample"] for entry in data["classes"].values()]
    assert samples, f"EX5 needs classes, got {samples!r}. Fix: store the classes."
    verdicts = [item["owner_verdict"] for sample in samples for item in sample]
    assert all(verdict in (None, "right", "wrong") for verdict in verdicts), f"each owner verdict is right, wrong or null, got {verdicts!r}. Fix: store one of the three."
    if None in verdicts:
        return None
    return all(sum(item["owner_verdict"] == "right" for item in sample) * OWNER_BAR_OF >= len(sample) * OWNER_BAR_RIGHT for sample in samples)


def ex6_summary(data):
    assert "repos" in data, f"EX6 data needs repos, got {sorted(data)}. Fix: store the repos."
    entries = list(data["repos"].values())
    runs = [run for entry in entries for run in entry["runs"]]
    seconds = [run["seconds"] for run in runs]
    summary = {
        "repos": len(entries),
        "repos_unchanged": sum(entry["hash_before"] == entry["hash_after"] and all(run["hash_after"] == entry["hash_before"] for run in entry["runs"]) for entry in entries),
        "audits": len(runs),
        "audits_exit_zero": sum(run["exit_code"] == 0 for run in runs),
        "least_seconds": min(seconds),
        "most_seconds": max(seconds),
    }
    assert summary["audits"] > 0, f"EX6 stored no audit run: {sorted(data)}. Fix: store the runs."
    assert summary["least_seconds"] > 0, f"EX6 stored a run of {summary['least_seconds']} seconds. Fix: store the measured seconds."
    return summary


def ex6_passed(data):
    summary = ex6_summary(data)
    assert summary["repos_unchanged"] <= summary["repos"], f"EX6 counted more unchanged repos than repos: {summary!r}. Fix: count each repo once."
    assert summary["audits_exit_zero"] <= summary["audits"], f"EX6 counted more exits than audits: {summary!r}. Fix: count each audit once."
    return summary["repos_unchanged"] == summary["repos"] and summary["audits_exit_zero"] == summary["audits"]


SUMMARIES = {"EX1": ex1_summary, "EX1B": ex1_summary, "EX2": ex2_summary, "EX3": ex3_summary, "EX4": ex4_summary, "EX5": ex5_summary, "EX6": ex6_summary}
PASSED = {"EX1": ex1_passed, "EX1B": ex1_passed, "EX2": ex2_passed, "EX3": ex3_passed, "EX4": ex4_passed, "EX5": ex5_passed, "EX6": ex6_passed}


def result_header_errors(relative, name, result, text):
    assert isinstance(relative, Path) and name in RESULT_FILES, f"result_header_errors needs a path and an experiment name, got {relative!r} and {name!r}. Fix: pass both."
    assert all(key in result for key in REQUIRED_KEYS), f"result_header_errors needs a result with every key, got {sorted(result)}. Fix: check the keys first."
    errors = []
    if not isinstance(result["date"], str) or not DATE_PATTERN.fullmatch(result["date"]):
        errors.append(f"{relative} has the date {result['date']!r}. Rule: a result has a date as YYYY-MM-DD. Fix: store the day of the run.")
    if not isinstance(result["command"], str) or not result["command"].strip():
        errors.append(f"{relative} has an empty command. Rule: a result holds the command that made it. Fix: store the command.")
    if HOME_PATH.search(text):
        errors.append(f"{relative} holds an absolute home path. Rule: a stored result is public. Fix: write the path relative to the repository or to ~.")
    if result["experiment"] != name:
        errors.append(f"{relative} names the experiment {result['experiment']!r}. Rule: the file name and the experiment agree. Fix: store {name}.")
    return errors


def derived_errors(relative, name, result, hands):
    assert isinstance(relative, Path) and name in SUMMARIES, f"derived_errors needs a path and an experiment name, got {relative!r} and {name!r}. Fix: pass both."
    assert isinstance(result.get("data"), dict), f"derived_errors needs a result with data, got {result!r}. Fix: check the keys first."
    data, errors = result["data"], []
    derived = json.loads(json.dumps(SUMMARIES[name](data)))
    verdict = PASSED[name](data)
    if result["summary"] != derived:
        errors.append(f"{relative} has a summary that differs from its data: stored {result['summary']!r}, data gives {derived!r}. Rule: each summary number comes from the stored data. Fix: recompute the summary.")
    if result["passed"] != verdict:
        errors.append(f"{relative} states passed {result['passed']!r}, but its data gives {verdict!r}. Rule: the verdict comes from the stored data. Fix: recompute the verdict.")
    if name in hands and {repo: sorted(entry["hand"]) for repo, entry in data["repos"].items()} != hands[name]:
        errors.append(f"{relative} holds a hand list that differs from {HAND_LISTS[name]}. Rule: the hand list is committed before the run and never edited after. Fix: restore the hand list.")
    return errors


def result_file_errors(root, name, hands):
    assert isinstance(root, Path) and name in RESULT_FILES, f"result_file_errors needs a root and an experiment name, got {root!r} and {name!r}. Fix: pass both."
    assert isinstance(hands, dict), f"result_file_errors needs the hand triples of each hand list, got {hands!r}. Fix: pass a dict of hand_triples output."
    relative = RESULT_FILES[name]
    if not (root / relative).is_file():
        return [f"{relative} does not exist. Rule: each free experiment has a stored result. Fix: run {name} and store its file."]
    text = (root / relative).read_text()
    result = json.loads(text)
    missing = [key for key in REQUIRED_KEYS if key not in result]
    if missing:
        return [f"{relative} lacks {', '.join(missing)}. Rule: a result holds its command and its date. Fix: store the keys {', '.join(REQUIRED_KEYS)}."]
    return [*result_header_errors(relative, name, result, text), *derived_errors(relative, name, result, hands)]


def result_errors(root):
    assert isinstance(root, Path) and root.is_dir(), f"result_errors needs the repository root, got {root!r}. Fix: pass the repository root."
    hands = {name: hand_triples(json.loads((root / path).read_text())) for name, path in HAND_LISTS.items()}
    errors = [error for name in RESULT_FILES for error in result_file_errors(root, name, hands)]
    assert all(isinstance(error, str) for error in errors), f"errors must be text, got {errors!r}. Fix: return text only."
    return errors


def result_numbers(root):
    assert isinstance(root, Path) and root.is_dir(), f"result_numbers needs the repository root, got {root!r}. Fix: pass the repository root."
    found = set()
    for name in RESULT_FILES:
        found |= {Decimal(str(value)) for value in read_result(root, name)["summary"].values() if isinstance(value, (int, float)) and not isinstance(value, bool)}
    assert all(isinstance(value, Decimal) for value in found), f"result_numbers must give decimals, got {found!r}. Fix: convert each summary number."
    return found


CHECKS = {"free-experiment-results": result_errors}
