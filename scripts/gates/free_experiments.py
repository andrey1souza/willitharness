import argparse
import hashlib
import json
import os
import random
import re
import stat
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import date
from functools import partial
from pathlib import Path

import experiment_results
from willitharness.inventory import build_inventory
from willitharness.usage import KIND_CHANNELS, Reading, default_folders, encoded_folder_name, merged_stats, read_folders, read_transcript

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEVELOP = Path.home() / "Develop"
REPOS = ("gated-delivery", "commonsense", "overwatch", "zanity")
PLUGIN_REPO = "gated-delivery"
AUDIT_ARGV = ("uv", "run", "willitharness", "audit")
LOAD_REPORT_ARGV = ("uv", "run", "willitharness", "load-report")
EXIT_OK = 0
SAMPLE_SEED = 20261203
SAMPLE_SIZE = 3
SAMPLE_MIN_COMPONENTS = 2
SAMPLE_PER_CLASS = 10
EX4_CASE_COUNT = 3
TIMING_ROUNDS = 3
DIGEST_CHUNK = 1 << 20
SESSION_HASH_LENGTH = 12
COMPONENT_ROW = re.compile(r"^\| (hook|git hook|hookify rule|mod module|skill|agent|command) \| (.+?) \| (.+?) \| (\d*) \| (yes|no) \| (.*) \|$")
PROSE_ROW = re.compile(r"^- (.+): (skill|agent|command|instruction|rule), (always loaded|on demand), (\d+) characters, (\d+\.\d)%$")
SCRIPT_PATH = re.compile(r"[\w.-]+(?:/[\w.-]+)+\.\w+")
DUPLICATE_ROW = re.compile(r'^- "(.*)" is in: (.+)$')
BACKED_ROW = re.compile(r"^- (.+?):(\d+): (.*)$")
USER_LEVEL_TITLE = "User-level files, not in the total above:"
PREDICTION_ROW = re.compile(r"^- (.+): predicted (not loaded|loads)")
SCRATCH_PREFIXES = ("-private-tmp", "-private-var-folders", "-tmp")
FOLDER_CATEGORIES = ("own", "scratch", "other")
STAND_IN_MASKER = "A stand-in for the user-level instruction file.\n"
IMPORT_LINE = "@AGENTS.md\n"
JQ_SKILL = 'select(.type=="assistant") | .message.content | arrays | .[] | select(.type=="tool_use" and .name=="Skill") | [.id, .input.skill] | @tsv'
JQ_AGENT = 'select(.type=="assistant") | .message.content | arrays | .[] | select(.type=="tool_use" and (.name=="Agent" or .name=="Task")) | [.id, .input.subagent_type] | @tsv'
JQ_SLASH = 'select(.type=="user") | .uuid as $id | .message.content | if type=="string" then . else (.[]? | select(.type=="text") | .text) end | scan("<command-name>/([^<\\\\s]+)</command-name>") | [$id, .[0]] | @tsv'
JQ_QUERIES = {"skill": JQ_SKILL, "agent": JQ_AGENT, "slash": JQ_SLASH}
RESULT_COMMAND = "uv run python scripts/gates/free_experiments.py {name}"
EXPERIMENT_CRITERIA = {
    "EX1": "For each repo, the inventory equals the hand list that was committed before the run.",
    "EX1B": "For each repo, the inventory equals the revised hand list that was committed before the repeat run.",
    "EX2": "The count of each plugin component equals the count of an independent reader (jq) on 3 sampled sessions. The distribution of sessions per skill is stored.",
    "EX3": "The report lists characters per component and the share of each source. The user-level lines are apart.",
    "EX4": "The static prediction equals the probe result in each of the 3 cases.",
    "EX5": "The owner reads 10 flagged items of each class. At least 9 of 10 are right in each class.",
    "EX6": "The hash of each repo tree is equal before and after each audit. The seconds of each audit are stored.",
}


def run_tool(argv, folder):
    assert argv and isinstance(folder, Path), f"run_tool needs a command and a folder, got {argv!r} and {folder!r}. Fix: pass both."
    assert folder.is_dir(), f"{folder} is not a directory. Rule: the tool audits a folder. Fix: pass an existing folder."
    started = time.monotonic()
    done = subprocess.run([*argv, str(folder)], cwd=PROJECT_ROOT, capture_output=True, text=True, check=False)
    seconds = round(time.monotonic() - started, 1)
    assert seconds >= 0, f"the clock ran backwards for {argv!r}. Fix: use the monotonic clock."
    return done.stdout, done.returncode, seconds


def audit_section(report, heading):
    lines = report.splitlines()
    assert heading in lines, f"the report has no section {heading!r}. Rule: the audit prints its sections. Fix: check the audit output."
    start = lines.index(heading) + 1
    end = next((index for index in range(start, len(lines)) if lines[index].startswith("## ")), len(lines))
    assert start <= end <= len(lines), f"audit_section found the end {end} before the start {start} of {heading!r}. Fix: check the report."
    return lines[start:end]


def repo_audit_report(repo):
    assert repo in REPOS, f"audit_report needs one of {REPOS}, got {repo!r}. Fix: pass a repo name."
    report, code, _ = run_tool(AUDIT_ARGV, DEVELOP / repo)
    assert code == EXIT_OK and report, f"the audit of {repo} exited {code}. Rule: the free audit ends with exit 0. Fix: run the audit by hand and read its error."
    return report


def inventory_triples(report):
    assert isinstance(report, str) and report, f"inventory_triples needs the report text, got {report!r}. Fix: pass the audit output."
    rows = [row for row in map(COMPONENT_ROW.match, audit_section(report, "## Components")) if row]
    triples = sorted(f"{row.group(1)}|{row.group(2)}|{row.group(3).replace(chr(92) + '|', '|')}" for row in rows)
    assert len(triples) == len(set(triples)), f"the inventory lists a component twice: {triples!r}. Fix: check the report."
    return triples


def collect_ex1(name="EX1"):
    hand = experiment_results.hand_triples(json.loads((PROJECT_ROOT / experiment_results.HAND_LISTS[name]).read_text()))
    repos = {}
    for repo in REPOS:
        legacy, code, _ = run_tool(LOAD_REPORT_ARGV, DEVELOP / repo)
        assert code == EXIT_OK, f"load-report of {repo} exited {code}. Fix: run it by hand and read its error."
        paths = [triple.split("|")[1] for triple in hand[repo]]
        repos[repo] = {"hand": hand[repo], "inventory": inventory_triples(repo_audit_report(repo)), "v0_listed": sum(path in legacy for path in paths)}
    assert set(repos) == set(REPOS), f"EX1 lost a repo: {sorted(repos)}. Fix: collect every repo."
    assert all(entry["hand"] for entry in repos.values()), f"EX1 has an empty hand list: {repos!r}. Fix: complete the hand list."
    return {"hand_list_author": experiment_results.AGENT_AUTHOR, "repos": repos}


def folder_category(folder, own):
    assert isinstance(folder, str) and isinstance(own, str), f"folder_category needs two names, got {folder!r} and {own!r}. Fix: pass folder names."
    category = FOLDER_CATEGORIES[0] if folder == own else FOLDER_CATEGORIES[1] if folder.startswith(SCRATCH_PREFIXES) else FOLDER_CATEGORIES[2]
    assert category in FOLDER_CATEGORIES, f"folder_category gave {category!r}. Fix: return one of {FOLDER_CATEGORIES}."
    return category


def session_hash(session):
    assert len(session) == 2, f"session_hash needs a (folder, name) pair, got {session!r}. Fix: pass a session key."
    shown = hashlib.sha256("/".join(session).encode()).hexdigest()[:SESSION_HASH_LENGTH]
    assert len(shown) == SESSION_HASH_LENGTH, f"session_hash gave {shown!r}. Fix: keep {SESSION_HASH_LENGTH} characters."
    return shown


def jq_events(path, channel):
    assert channel in JQ_QUERIES and path.is_file(), f"jq_events needs a channel of {sorted(JQ_QUERIES)} and a file, got {channel!r} and {path!r}. Fix: pass both."
    done = subprocess.run(["jq", "-r", JQ_QUERIES[channel], str(path)], capture_output=True, text=True, check=False)
    assert done.returncode == EXIT_OK, f"jq failed on a sampled session with exit {done.returncode}. Rule: the independent reader must read the file. Fix: install jq and check the file."
    pairs = {tuple(line.split("\t")) for line in done.stdout.splitlines() if line}
    assert all(len(pair) == 2 for pair in pairs), f"jq gave a malformed line for {channel}: {pairs!r}. Fix: check the jq program."
    return sorted(name for _, name in pairs)


def independent_count(events, kind, name):
    assert kind in KIND_CHANNELS and name, f"independent_count needs a kind and a name, got {kind!r} and {name!r}. Fix: pass a component."
    wanted = name if kind == "skill" else name.removesuffix(".md")
    channels = ("skill", "slash") if kind in ("skill", "command") else ("agent",)
    found = sum(1 for channel in channels for seen in events[channel] if seen == wanted or seen.endswith(":" + wanted))
    assert found >= 0, f"independent_count gave {found}. Fix: count events only."
    return found


def sample_components(items, folder, session):
    assert items and folder.is_dir(), f"sample_components needs components and the transcript folder, got {items!r} and {folder!r}. Fix: pass both."
    path = folder / session[0] / f"{session[1]}.jsonl"
    reading = Reading()
    read_transcript(reading, path, False, session)
    events = {channel: jq_events(path, channel) for channel in JQ_QUERIES}
    rows = []
    for item in items:
        merged = merged_stats(item, reading)
        tool = sum(merged[channel].count for channel in KIND_CHANNELS[item.kind])
        rows.append({"kind": item.kind, "name": item.name, "tool": tool, "independent": independent_count(events, item.kind, item.name)})
    assert len(rows) == len(items), f"sample_components lost a component of {items!r}. Fix: keep every component."
    return {"session": session_hash(session), "components": rows}


def component_row(item, reading, own):
    assert item.kind in KIND_CHANNELS and isinstance(own, str), f"component_row needs a component and the own folder name, got {item!r} and {own!r}. Fix: pass both."
    merged = merged_stats(item, reading)
    sessions = set().union(*(stats.sessions for stats in merged.values()))
    categories = Counter(folder_category(folder, own) for folder, _ in sessions)
    row = {"kind": item.kind, "name": item.name, "calls": sum(merged[channel].count for channel in ("skill", "agent", "hook")), "slash": merged["slash"].count, "sessions": len(sessions), "by_folder": {key: categories.get(key, 0) for key in FOLDER_CATEGORIES}}
    assert sum(row["by_folder"].values()) == row["sessions"], f"component_row lost a session of {item.name}: {row!r}. Fix: count each session in one category."
    return row, sessions


def collect_ex2():
    root = DEVELOP / PLUGIN_REPO
    folders = default_folders()
    reading = read_folders(root, folders)
    own = encoded_folder_name(root)
    items = [item for item in build_inventory(root) if item.kind in ("skill", "agent", "command")]
    components, owners, variety = [], {}, Counter()
    for item in items:
        row, sessions = component_row(item, reading, own)
        components.append(row)
        variety.update(sessions)
        owners.update({session: folder for session in sessions for folder in folders if (folder / session[0] / f"{session[1]}.jsonl").is_file()})
    candidates = sorted(session for session in owners if variety[session] >= SAMPLE_MIN_COMPONENTS)
    assert len(candidates) >= SAMPLE_SIZE, f"only {len(candidates)} sessions hold {SAMPLE_MIN_COMPONENTS} components. Rule: EX2 samples {SAMPLE_SIZE} such sessions. Fix: read more transcripts."
    sample = [sample_components(items, owners[session], session) for session in random.Random(SAMPLE_SEED).sample(candidates, SAMPLE_SIZE)]
    window = reading.windows[False]
    assert len(sample) == SAMPLE_SIZE and all(entry["components"] for entry in sample), f"EX2 must sample {SAMPLE_SIZE} sessions with components, got {sample!r}. Fix: check the sample."
    return {
        "sessions_read": len(window.sessions),
        "own_folder_sessions": sum(folder == own for folder, _ in window.sessions),
        "reader": "jq 1 per channel: Skill calls, Agent and Task calls, and slash command tags, one event per tool id or user uuid",
        "sample_seed": SAMPLE_SEED,
        "sample_rule": "Three sessions drawn at random from the sessions that hold calls of at least 2 components",
        "components": components,
        "sample": sample,
    }


def prose_entry(report):
    assert isinstance(report, str) and report, f"prose_entry needs the report text, got {report!r}. Fix: pass the audit output."
    prose = audit_section(report, "## Prose")
    rows = [row for row in map(PROSE_ROW.match, prose) if row]
    shown = [(row.group(1), row) for row in rows]
    files = [{"path": path, "kind": row.group(2), "loads": row.group(3), "characters": int(row.group(4)), "share": row.group(5) + "%"} for path, row in shown if not path.startswith("/")]
    titles = [USER_LEVEL_TITLE in audit_section(report, heading) for heading in ("## Components", "## Prose")]
    mixed = [row for path, row in shown if path.startswith("/")]
    assert len(files) + len(mixed) == len(rows), f"prose_entry lost a row of {rows!r}. Fix: sort each row once."
    return {"files": files, "user_level_apart": all(titles) and not mixed}


def collect_ex3():
    repos = {repo: prose_entry(repo_audit_report(repo)) for repo in REPOS}
    assert set(repos) == set(REPOS), f"EX3 lost a repo: {sorted(repos)}. Fix: collect every repo."
    assert all("files" in entry for entry in repos.values()), f"EX3 has an entry with no files key: {repos!r}. Fix: store files for each repo."
    return {"repos": repos}


def prediction_of(report):
    assert isinstance(report, str) and report, f"prediction_of needs the report text, got {report!r}. Fix: pass the audit output."
    rows = [row for row in map(PREDICTION_ROW.match, audit_section(report, "## Predictions")) if row]
    states = {row.group(1): "masked" if row.group(2) == "not loaded" else "loaded" for row in rows}
    assert states.get("AGENTS.md") in ("masked", "loaded"), f"the report predicts no state for AGENTS.md: {states!r}. Fix: run the audit on a folder with AGENTS.md."
    return states["AGENTS.md"]


def scratch_prediction(tmp, name, files):
    assert isinstance(tmp, Path) and tmp.is_dir(), f"scratch_prediction needs a scratch folder, got {tmp!r}. Fix: pass an existing folder."
    assert files and "AGENTS.md" in files, f"scratch_prediction needs files with AGENTS.md, got {sorted(files)}. Fix: include AGENTS.md."
    folder = tmp / name
    folder.mkdir()
    for file_name, text in files.items():
        (folder / file_name).write_text(text)
    return prediction_of(run_tool(AUDIT_ARGV, folder)[0])


def collect_ex4():
    agents_text = (DEVELOP / PLUGIN_REPO / "AGENTS.md").read_text()
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw).resolve()
        (tmp / "CLAUDE.md").write_text(STAND_IN_MASKER)
        controls = [
            {"case": "copy with AGENTS.md and a stand-in masker above it", "predicted": scratch_prediction(tmp, "plain", {"AGENTS.md": agents_text})},
            {"case": "copy with CLAUDE.md holding @AGENTS.md and the same masker above it", "predicted": scratch_prediction(tmp, "imported", {"AGENTS.md": agents_text, "CLAUDE.md": IMPORT_LINE})},
        ]
    cases = [
        {"case": "gated-delivery masked", "predicted": prediction_of(repo_audit_report(PLUGIN_REPO)), "probe": None},
        {"case": "gated-delivery with @AGENTS.md", "predicted": controls[1]["predicted"], "probe": None},
        {"case": "commonsense masked", "predicted": prediction_of(repo_audit_report("commonsense")), "probe": None},
    ]
    assert len(cases) == EX4_CASE_COUNT, f"EX4 needs the {EX4_CASE_COUNT} cases of its criterion, got {cases!r}. Fix: store {EX4_CASE_COUNT} cases."
    assert [control["predicted"] for control in controls] == ["masked", "loaded"], f"the controls must show that the import changes the prediction, got {controls!r}. Fix: check the scratch copies."
    return {"probe_status": "not run: a probe starts the paid claude CLI and needs the approval of the owner", "cases": cases, "controls": controls}


def named_script_exists(repo, text):
    assert repo in REPOS and isinstance(text, str), f"named_script_exists needs a repo of {REPOS} and a text, got {repo!r} and {text!r}. Fix: pass both."
    found = [token for token in SCRIPT_PATH.findall(text) if not token.startswith(("http", "~", "."))]
    exists = any((DEVELOP / repo / token).is_file() for token in found)
    assert exists in (True, False), f"named_script_exists gave {exists!r}. Fix: return a flag."
    return exists


def normalized_text(repo, name):
    target = (DEVELOP / repo / name).resolve()
    assert repo in REPOS and target.is_relative_to((DEVELOP / repo).resolve()), f"normalized_text reads inside one repo, got {repo!r} and {name!r}. Fix: pass a repo and a path inside it."
    text = " ".join(target.read_text().lower().split()) if target.is_file() else ""
    assert text == " ".join(text.split()), f"normalized_text left extra spaces in {name!r}. Fix: join the words with one space."
    return text


def flagged_items(repo, prose):
    assert repo in REPOS and isinstance(prose, list), f"flagged_items needs a repo of {REPOS} and the prose lines, got {repo!r} and {prose!r}. Fix: pass both."
    duplicates, backed = [], []
    for line in prose:
        duplicate, rule = DUPLICATE_ROW.match(line), BACKED_ROW.match(line)
        if duplicate:
            files = duplicate.group(2).split(", ")
            found = len(files) > 1 and all(" ".join(duplicate.group(1).split()) in normalized_text(repo, name) for name in files)
            duplicates.append({"repo": repo, "files": files, "mechanical_ok": found, "owner_verdict": None})
        if rule and (DEVELOP / repo / rule.group(1)).is_file():
            backed.append({"repo": repo, "location": f"{rule.group(1)}:{rule.group(2)}", "mechanical_ok": named_script_exists(repo, rule.group(3)), "owner_verdict": None})
    assert all(item["owner_verdict"] is None for item in [*duplicates, *backed]), f"the agent must not set an owner verdict, got {duplicates!r} and {backed!r}. Fix: leave owner_verdict null."
    return duplicates, backed


def collect_ex5():
    duplicates, backed = [], []
    for repo in REPOS:
        found = flagged_items(repo, audit_section(repo_audit_report(repo), "## Prose"))
        duplicates += found[0]
        backed += found[1]
    classes = {"duplicate": {"pool": len(duplicates), "sample": duplicates[:SAMPLE_PER_CLASS]}, "script-backed": {"pool": len(backed), "sample": backed[:SAMPLE_PER_CLASS]}}
    assert all(entry["pool"] >= len(entry["sample"]) for entry in classes.values()), f"EX5 sampled more than its pool: {classes!r}. Fix: sample from the pool."
    assert all(len(entry["sample"]) <= SAMPLE_PER_CLASS for entry in classes.values()), f"EX5 sampled more than {SAMPLE_PER_CLASS} items of a class: {classes!r}. Fix: cut the sample."
    return {"sample_rule": "The first 10 flagged items of each class, in the order of the reports of the four repos. The owner reads each item at its location and sets owner_verdict to right or wrong.", "classes": classes}


def content_hash(path):
    assert path.is_file() and not path.is_symlink(), f"content_hash needs a regular file, got {path!r}. Fix: pass a file that is not a link."
    content = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(DIGEST_CHUNK), b""):
            content.update(chunk)
    assert len(content.hexdigest()) == len(hashlib.sha256().hexdigest()), f"content_hash built a short digest for {path}. Fix: return the full digest."
    return content.hexdigest()


def entry_record(root, path):
    assert path.is_relative_to(root), f"entry_record needs a path inside {root}, got {path!r}. Fix: pass a path of the tree."
    mode = path.lstat().st_mode
    kind = "L" if stat.S_ISLNK(mode) else "F" if stat.S_ISREG(mode) else "D" if stat.S_ISDIR(mode) else "O"
    detail = os.readlink(path) if kind == "L" else content_hash(path) if kind == "F" else ""
    assert kind in ("L", "F", "D", "O"), f"entry_record gave the kind {kind!r}. Fix: return one of the four kinds."
    return f"{path.relative_to(root).as_posix()}\0{kind}{detail}", kind


def tree_digest(root):
    assert root.is_dir(), f"tree_digest needs a folder, got {root!r}. Fix: pass a repo folder."
    digest, kinds = hashlib.sha256(), Counter()
    for folder, names, filenames in os.walk(root):
        names.sort()
        for entry in sorted(names + filenames):
            record, kind = entry_record(root, Path(folder) / entry)
            kinds[kind] += 1
            digest.update(record.encode() + b"\n")
    assert kinds["F"] >= 0 and kinds["L"] >= 0, f"tree_digest counted a negative total for {root}. Fix: count entries only."
    return digest.hexdigest(), kinds["F"], kinds["L"]


def timed_audits(folder):
    assert folder.is_dir(), f"timed_audits needs a repo folder, got {folder!r}. Fix: pass an existing folder."
    runs = []
    for _ in range(TIMING_ROUNDS):
        _, code, seconds = run_tool(AUDIT_ARGV, folder)
        runs.append({"seconds": seconds, "exit_code": code, "hash_after": tree_digest(folder)[0]})
    assert len(runs) == TIMING_ROUNDS, f"timed_audits lost a round: {runs!r}. Fix: run every round."
    return runs


def collect_ex6():
    repos = {}
    for repo in REPOS:
        folder = DEVELOP / repo
        before, files, links = tree_digest(folder)
        runs = timed_audits(folder)
        repos[repo] = {"files": files, "symlinks": links, "hash_before": before, "hash_after": runs[-1]["hash_after"], "runs": runs}
    assert set(repos) == set(REPOS), f"EX6 lost a repo: {sorted(repos)}. Fix: collect every repo."
    assert all(entry["hash_before"] and len(entry["runs"]) == TIMING_ROUNDS for entry in repos.values()), f"EX6 lost a hash or a run: {repos!r}. Fix: store both for each repo."
    return {"audit_command": "uv run willitharness audit ~/Develop/REPO", "rounds": TIMING_ROUNDS, "hash": "sha256 over the path, the kind and the content hash of every entry of the tree, links by their target", "repos": repos}


COLLECTORS = {"EX1": collect_ex1, "EX1B": partial(collect_ex1, "EX1B"), "EX2": collect_ex2, "EX3": collect_ex3, "EX4": collect_ex4, "EX5": collect_ex5, "EX6": collect_ex6}


def store(name):
    assert name in COLLECTORS, f"store needs one of {sorted(COLLECTORS)}, got {name!r}. Fix: pass an experiment name."
    data = json.loads(json.dumps(COLLECTORS[name]()))
    result = {
        "experiment": name,
        "date": date.today().isoformat(),
        "command": RESULT_COMMAND.format(name=name),
        "criterion": EXPERIMENT_CRITERIA[name],
        "passed": experiment_results.PASSED[name](data),
        "data": data,
        "summary": json.loads(json.dumps(experiment_results.SUMMARIES[name](data))),
    }
    path = PROJECT_ROOT / experiment_results.RESULT_FILES[name]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n")
    assert json.loads(path.read_text()) == result, f"{path} does not hold the result. Fix: check the file system."
    return result


def main(argv):
    assert isinstance(argv, list), f"main needs a list of arguments, got {argv!r}. Fix: pass sys.argv[1:]."
    assert all(isinstance(item, str) for item in argv), f"every argument must be text, got {argv!r}. Fix: pass sys.argv[1:]."
    parser = argparse.ArgumentParser(prog="free_experiments")
    parser.add_argument("names", nargs="+", choices=sorted(COLLECTORS))
    arguments = parser.parse_args(argv)
    for name in arguments.names:
        result = store(name)
        print(f"{name}: passed {result['passed']}, summary {result['summary']}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
