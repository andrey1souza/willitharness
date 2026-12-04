# 10. Free experiments result, 2026-12-03

Task T101 ran the free experiments EX1 to EX6 of `05-experiments.md` on its four repositories.
Each result is a file in `fixtures/experiments/`. Each file holds its command, its date, its data and its summary.
The check `free-experiment-results` compares each summary with its data. It also compares the verdict with its data.
A number in this note carries the tag `[check:free-results]`. The plan gate then compares it with the stored summaries.
The run read files and transcripts only. It started no agent and spent no money.
The stored files hold relative paths, counts and hashes. They hold no transcript text, no session name and no absolute path.

## Verdicts
| ID | Verdict | What is open |
|---|---|---|
| EX1 | Open. The inventory equals the second agent hand list. STOP-V1 fired on the first run and the repeat clears it | The owner has not read either hand list (Q0) |
| EX2 | Counts equal. The hypothesis depends on Q3 | MIN_USAGE_SESSIONS has no value (Q3) |
| EX3 | Pass | No size threshold for Shrink |
| EX4 | Open | No probe result is stored (Q4) |
| EX5 | Open | The owner has not read the items (Q5) |
| EX6 | Pass | The time limit is an owner decision (Q6) |

## EX1: the inventory against the hand list
The first hand list is `fixtures/experiments/ex1-hand-list.json`. It was committed before the first run. A file walk and `jq` wrote it.
An agent wrote the hand list. The owner did not write or read it. The criterion of `05-experiments.md` names the owner.
First run, stored in `ex1.json`: the inventory equals the first hand list in 4 of 4 repos. [check:free-results]
That hand list holds 29 components. The inventory holds 29. It lists 0 extra components and misses 0. [check:free-results]
The inventory no longer lists the Codex hooks file. IN1 names no `.codex` path, and the plan skips other agents. The owner decided this.
The hooks file of overwatch, in the folder `hooks`, is listed as "unsupported format". It matches the hand list. IN3 holds on this file.
The v0 audit, `load-report`, listed 0 of the 29 components. [check:free-results]

### STOP-V1 and the repeat
The first hand list put one kind outside the list: the hookify rule file in the folder `.claude`. Two repos hold such a file.
Each one is a link to a user-level file that does not exist. The inventory skipped both. So the first run missed a kind in 2 of 4 repos. [check:free-results]
This is the case of STOP-V1: the inventory misses a kind in 2 or more repos. [param] Part B stops until the list of paths is revised, and EX1 is repeated.
The owner decided that a hookify rule file is a component and that the audit flags a link (Q2). IN5 holds this rule.
The list is revised. The inventory now lists each hookify rule file directly in the folder `.claude`. Its name starts with hookify and ends with local.md.
A link shows no size and a note. The note predicts that the ECC hookify plugin does not load it. The prediction is not verified.
The inventory never reads through a link. It lists no hookify file in a deeper folder.
The second hand list is `fixtures/experiments/ex1b-hand-list.json`. It names the hookify files. It was committed before the repeat run.
The repeat is stored in `ex1b.json`. The inventory equals the second hand list in 4 of 4 repos. [check:free-results]
The second hand list holds 31 components. The inventory holds 31. It lists 0 extra components and misses 0. [check:free-results]
The repeat shows that the first run missed the hookify kind, and the revised list holds. STOP-V1 is cleared for this list.
Verdict: open. The criterion needs a hand list that the owner writes. The stored verdict stays open until the author of a hand list is the owner.
- Q0. The owner reads both hand lists, `ex1-hand-list.json` and `ex1b-hand-list.json`. If the owner accepts the second one, the author in `ex1b.json` becomes owner and the verdict becomes pass.

## EX2: usage of the plugin components of gated-delivery
The tool read 3790 sessions. 1117 of them ran in the folder of gated-delivery. [check:free-results]
The criterion holds. An independent reader, `jq`, counted 57 component counts in 3 sampled sessions. 0 counts differed. [check:free-results]
The plugin has 12 skills. 0 skills have zero calls. [check:free-results]
Sessions per skill: the least is 3, the median is 42 and the most is 826. [check:free-results]
10 of 12 skills have no session outside the scratch folders of the harness runs. [check:free-results]
Those scratch sessions are test runs of the harness. They are not daily use of the skills.
Zero calls: 2 agents and 3 commands. [check:free-results]
The hypothesis "at least one skill has zero calls" is false for all sessions. It is true outside the scratch folders.
`05-experiments.md` says: when every skill is used, the unobserved class stays in the report but proposes nothing.
That rule fires on all sessions and not outside the scratch folders. So no plan text changes until Q3 is settled.
MIN_USAGE_SESSIONS has no value. No component is known to be unused, so the data has nothing to calibrate against. `recommend.py` keeps its value unset.
- Q3. Do the sessions of scratch folders count as use? The answer sets the verdict of EX2 and the value of MIN_USAGE_SESSIONS.

## EX3: prose cost
Only gated-delivery has prose that the report counts: 19 files with 217456 characters. All are on demand. [check:free-results]
The other three repos have 0 files. The `AGENTS.md` of commonsense is masked, so it is not counted. [check:free-results]
The report lists the characters and the share of each file. The user-level file is in separate lines. The criterion holds.
The 3 largest files hold 41.5% of the characters. 5 files hold half of them. [check:free-results]
Verified in `fixtures/experiments/ex2.json` and `ex3.json`: the three largest skills are also the three most used skills.
Size does not show waste in this data. The Shrink threshold has no value. Size ranks the report and does not enter the table.

## EX4: the mask prediction against the probe
The report predicts 3 cases: gated-delivery masked, gated-delivery with `@AGENTS.md` loaded, and commonsense masked. [check:free-results]
2 predictions are masked and 1 is loaded. The case with `@AGENTS.md` ran on a copy in a scratch folder. [check:free-results]
The same copy without the import is predicted masked. This control shows that the import changes the prediction.
0 probe results are stored. [check:free-results]
A probe starts the paid `claude` CLI, so this run did not start it. No file or transcript holds the earlier observations.
Verdict: open. The criterion compares each prediction with its probe result.
- Q4. Does the owner approve the 3 paid probes of EX4, or give the three earlier probe outputs? [check:free-results]

## EX5: the detectors of duplicate and script-backed rules
The report flags 12 duplicate sentences and 13 script-backed rules in the four repos. [check:free-results]
The sample is the first 10 items of each class. The file lists each item by its location. [check:free-results]
A mechanical check passed on 10 of 10 duplicate items and on 10 of 10 script-backed items. [check:free-results]
The check shows that the sentence is in each file and that the named script exists. It is not the reading of the owner.
0 owner verdicts are stored. [check:free-results]
The bar stays: at least 9 of 10 right in each class. [param]
Verdict: open. The test accepts the owner verdicts when the owner stores them.
- Q5. The owner reads the 10 items of each class and sets `owner_verdict` to right or wrong in `fixtures/experiments/ex5.json`. [check:free-results]

## EX6: the audit writes nothing and ends
The audit ran 3 times on each of 4 repos, 12 runs in all. All 12 exited 0. [check:free-results]
The tree digest of each repo was equal before and after: 4 of 4 repos. The criterion holds. [check:free-results]
The digest function is `tree_digest` in `scripts/gates/free_experiments.py`. It reads links by their target. It sees a new empty folder.
The audits took from 5.6 to 11.5 seconds. The longest audit is gated-delivery, which reads the most transcripts. [check:free-results]
The time limit of the free audit has no value. `05-experiments.md` sets none before the first measure.
- Q6. Which time limit does the free audit get? The measure is in `fixtures/experiments/ex6.json`.

## Limits
- One machine, one day. The session count grows each day.
- The four repos are the owner's own repositories. Another repo can give another result.
- The result of EX2 depends on the scope rule of `usage.py`. A plugin component counts calls from every folder.
