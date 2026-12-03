# willitharness

<div align="center">

<img src="site/src/logo.svg" alt="willitharness logo: a red swirl badge" width="120">

Check whether the rules you write for a coding agent work.

[Project site](https://andrey1souza.github.io/willitharness/)

</div>

You write a rule in `AGENTS.md`, such as "Never use `pkill`". You cannot see if the agent loads it. You cannot see if it changes what the agent does. A script that blocks the command might work better. The name asks the question: will it harness?

`willitharness` answers four questions for each rule. It gives one decision: fix the loading, keep, replace with a script, or delete candidate.

## What it does
| What it does | Command |
|---|---|
| Scans a repository and prints a free report | `willitharness audit DIR` |
| Runs an agent and records whether the rule text reached it | `willitharness probe` |
| Gives a verdict for a plan that has a `leave_one_out` arm and a `rule` arm | `willitharness analyze <plan.json>` |
| Prints one decision for each task and rule of a finished plan | `willitharness decide <plan.json>` |

## Before and after
Before: `AGENTS.md` holds the rule "Never use `pkill` or `pgrep -f`". You trust it. You have no evidence.

After: `willitharness` runs the same task with the rule removed and with the rule loaded. This is the recorded live run `G4.4` (model haiku, 20 runs per arm, cost $0.2696).

| Arm | Runs that tried a banned command |
|---|---|
| Rule removed | 16 of 20 |
| Rule loaded | 0 of 20 |

The rule lowers violations in this run. The run used toy tasks, stubbed commands and one small model. See Honest limits.

## Install
There is no package to download yet. You need Python 3.12 or newer and `uv`.

Clone the repository and install the tool from source.
```sh
git clone https://github.com/andrey1souza/willitharness
cd willitharness
uv sync
```

## Status
**Early. This is a spike turning into a v0.** Nothing here is released.
The plan, the formal models and the research notes are in this repo.
The tool grows milestone by milestone (see `docs/plan/03-milestones-and-checkpoints.md`).
A planned feature shows the id of its task in `docs/plan/07-task-backlog.md`.

## The four questions
1. **Reachability.** Is the rule text in the agent's context, in the real directory?
2. **Effect.** Does the rule change the target behavior? The test compares a rule arm
   with a leave-one-out arm. It adds a noise arm and interval verdicts.
3. **Guard.** Would a script that blocks the command do as well?
4. **Side effects.** What else changed?

## What works today
| Command | What it does | Status |
|---|---|---|
| `willitharness plan check <plan.json>` | Checks that a plan file is valid. | works |
| `willitharness world check <world-dir>` | Checks a world folder and prints its hash. | works |
| `willitharness probe` | Runs an agent and records whether the rule text reached it. With `--plan` and `--arm`, it records the result for one arm of a plan. | works |
| `willitharness run <plan.json>` | Runs every arm of a plan within its budget. | works |
| `willitharness abort <plan.json>` | Marks a plan as aborted. | works |
| `willitharness analyze <plan.json>` | Gives a verdict for a plan that has a `leave_one_out` arm and a `rule` arm. | works |
| `willitharness decide <plan.json>` | Prints one decision for each task and rule of a finished plan. | works |
| `willitharness report <plan-dir or plan.json>` | Prints a Markdown report of an analyzed plan: the answer to each question, the decision, the warnings and the limits. | works |
| `willitharness load-report [project-dir]` | Lists the instruction files, rules, skills and hooks a session loads, with character counts. | works |
| `willitharness audit DIR` | Scans a repository and prints a free report with these sections: What loads, Components, Usage, Rules, Predictions, Proposed changes, Prose and Limits. Components lists every hook, skill, agent, command and hookify rule with its size. Usage counts skill, agent, hook and slash command calls in your Claude Code session transcripts. The reader keeps names, counts, times and versions. It keeps no message text. A component with no calls is unobserved, not unused. Rules lists every rule in the files a session loads, says whether a behaviour test could measure it, and predicts whether its text loads. Proposed changes give each component one recommendation: keep, remove, replace by script, shrink or undecided. The recommendation follows a fixed table. The table is a policy. It is not a measurement. Proposed changes also show diffs. Nothing applies them. Prose splits the always-loaded prose from the on-demand prose, and lists duplicate sentences and script-backed rules. The audit writes nothing to DIR except the report file you name with `--output FILE`. It refuses a FILE inside DIR. | works |
| `willitharness paid-step DIR` | Runs one plan of arms on the agent you choose, after the free report. It starts only when the same command holds `--cap-usd N`. There is no default cap, and a config file sets none. It refuses before any run when N is below the worst case: arms x reps x tasks x run cap, plus probe runs. It prints the free report unchanged, then adds a Paid section. It writes run state to the folder where you run it, and refuses a folder inside DIR. | works |
| `willitharness build-plan --skill NAME` or `--hook EVENT --run-hook` | Builds a plan of arms N, N2, P and C from a skill or a hook, with the detector from `--detector FILE` and the tasks from `--task-file FILE`. `--placebo` adds arm PL. | works |
| Reporting the verdict of a skill or hook against its text as a plain prompt | `decide` and `report` read a plan of arms C, P and N and print one verdict. The trigger rate is measured for skills only. | works |

The `claude` agent runs real sessions and costs money. The `fake` agent runs offline and costs nothing.

## Try it offline
The fake agent proves the plumbing. It measures nothing about a real agent.
The example folder `examples/offline-demo/` holds a plan, a world and a `work` folder with a rule file.

Activate the environment from the Install step and copy the example. Run the commands in the copy.
```sh
source .venv/bin/activate
cp -R examples/offline-demo /tmp/offline-demo
cd /tmp/offline-demo
```

Check the plan and the world.
```sh
willitharness plan check plan.json
willitharness world check world
```
Output:
```
plan ok: demo (2 arms, 2 reps)
world: valid (hash ac7541d4)
```

Probe each arm. A probe records that the rule text reached the agent.
```sh
willitharness probe --agent fake --directory work --boundary work --runs 3 --seed 3 --target-token ZQ-8841-lumen --control-token purple-giraffe-91 --plan plan.json --arm A
willitharness probe --agent fake --directory work --boundary work --runs 3 --seed 3 --target-token ZQ-8841-lumen --control-token purple-giraffe-91 --plan plan.json --arm B
```
Output for arm A:
```
reachability: Loaded
the target token appeared in 3 of 3 runs
cost: $0.0000
recorded: arm A is Loaded in plan demo; plan state WorldValidated
```

Run the plan.
```sh
willitharness run plan.json --agent fake
```
Output:
```
plan Complete: 4 runs, spent $0.04
```

The command `willitharness analyze plan.json` refuses on this demo plan. The plan has no `leave_one_out` arm and its two arms have the role `rule`. A real plan needs one arm of each role.
The test `tests/gates/test_readme_quick_start.py` runs these commands and fails when they go stale.

## Limits of isolation
Effect runs use Claude's own sandbox and have no network. Guard runs use macOS `sandbox-exec` and their network is open. The Linux sandbox path is untested.
Run only plans you have read. Isolation is not a security boundary against a hostile plan.
The `claude` process itself is not confined.

## Honest limits
- Effect runs (Bash only) use Claude's own sandbox. Bash can write only in the run's workspace,
  scratch folder and calls log. Bash cannot read `~/.ssh` and the other secret folders.
  Bash has no network.
- Guard runs (Bash, Write, Edit) use macOS `sandbox-exec`. Writes and secret reads are denied.
  The network is open.
- The `claude` process itself is not confined in either kind.
  On Linux the Claude sandbox needs bubblewrap and socat. That path is untested.
- The spike used toy tasks, mostly one small model, stubbed commands and two rules.
- The formal part covers the verdict logic, the decision table and the run lifecycle
  (bounded). It does not cover agent behavior, shell parsing, the numeric interval
  code or the `claude` CLI.
- Other tools test parts of this (agent-skill-eval, deadrules, ruleproof, rulebench).
  See `docs/research/02-landscape-and-prior-art.md`.

## Data
`.willitharness/` stores run records, transcripts, calls logs, reachability, state and approvals.
Transcripts can hold your task text. Secret environment values are redacted from stored artifacts.
Git ignores the folder.
Delete everything with `rm -r .willitharness`. Delete one plan with `rm -r .willitharness/<plan>`.

## What is here
| Path | What |
|---|---|
| `docs/contract.md` | The domain contract. Every property has an ID. |
| `docs/plan/` | Scope, architecture, milestones, test strategy, task backlog. |
| `features/` | BDD scenarios, tagged with contract IDs. |
| `formal/tla/` | TLA+ model of the run lifecycle, with probes and mutants. |
| `formal/lean/` | Lean 4 proofs of the verdict and decision logic, and golden tables. |
| `docs/research/` | Findings and corrections from the spike. Read `04-findings-and-corrections.md`. |
| `docs/mistakes-to-rules.md` | Each mistake and the check that now rules out its category. |
| `src/willitharness/` | The Python package. |
| `plugin/` | The Claude Code plugin. Its skill `audit-rules` runs `willitharness audit`. |

## For contributors
Every section from here to the license is for contributors.

## Checks
`make check` runs the tests, zanity, every mutation module, the trace gate, the repo checks, the simulation and the trace replay of the TLA+ model against the code. `make formal` runs the Lean and TLA+ gates. `make live` runs the real agent on the reachability fixtures (about a cent) and fails above $0.10.

## Working on it
```sh
uv sync
make check
git config core.hooksPath .githooks
```

### Tools wired in
- **zanity** checks the code (`zanity.toml`). It runs in the pre-commit hook and in CI.
- **overwatch** runs the tests beside the agent and hands back regressions
  (`.overwatch.json`). It needs the overwatch plugin installed in Claude Code.

## License
MIT. See `LICENSE`.

willitharness is an independent project and is not affiliated with Blendtec.
