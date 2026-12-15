Feature: Audit of a harness
  The free audit reads an audited folder and prints one report. It needs no agent
  run and no money. It writes nothing to the audited folder.

  Background:
    Given an empty home

  @IN1
  Scenario: The inventory reads a fixed list of paths and never a worktree copy
    Given a copy of the audit fixture "plugin-repo"
    And the folder has the file ".claude/worktrees/agent-1/plugin/agents/copy.md" with the text "A copy."
    When I audit the folder
    Then the components table lists the path "plugin/skills/alpha/SKILL.md"
    And the components table lists no path with "worktrees"
    And the components table lists no path with "notes/SKILL.md"

  @IN2
  Scenario: The size of a component is the characters of its file text
    Given a copy of the audit fixture "plugin-repo"
    When I audit the folder
    Then the component "plugin/skills/alpha/SKILL.md" has the size of its file text
    And the hook "PreToolUse Bash" has the size of the command of "plugin/hooks/hooks.json" plus the script "plugin/hooks/guard-bash.mjs"

  @IN3
  Scenario: A hooks file with neither the Claude Code layout nor a modules list is listed as unsupported format
    Given a copy of the audit fixture "unknown-layout-repo"
    When I audit the folder
    Then the components table marks "hooks/hooks.json" as "unsupported format" with the size of its file text

  @IN4
  Scenario: The inventory runs no code of the audited folder
    Given a copy of the audit fixture "plugin-repo"
    And the hook script "plugin/hooks/guard-bash.mjs" would write the marker "ran.txt" if it ran
    When I audit the folder
    Then the marker "ran.txt" does not exist

  @IN4
  Scenario: The inventory runs no code of a mod module
    Given a copy of the audit fixture "registry-repo"
    And the hook script "hooks/register.ts" would write the marker "ran.txt" if it ran
    When I audit the folder
    Then the marker "ran.txt" does not exist

  @IN6
  Scenario: A mod module is sized by the union of the files that its relative imports reach
    Given a copy of the audit fixture "registry-repo"
    When I audit the folder
    Then the mod row 1 of "hooks/hooks.json" is "./register.ts" with the size of the files "hooks/register.ts, hooks/first.ts, hooks/deep.ts, hooks/left.ts, hooks/right.ts, hooks/shared.ts, hooks/lib/index.ts" and the note "code size, not context cost"

  @IN6
  Scenario: A file that two modules reach is counted once and a repeated module is already counted
    Given a copy of the audit fixture "shared-modules-repo"
    When I audit the folder
    Then the mod row 1 of "hooks/hooks.json" is "./one.ts" with the size of the files "hooks/one.ts, hooks/common.ts" and the note "code size, not context cost"
    And the mod row 2 of "hooks/hooks.json" is "./two.ts" with the size of the files "hooks/two.ts" and the note "code size, not context cost"
    And the mod row 3 of "hooks/hooks.json" is "./one.ts" with size 0 and the note "already counted in hooks/hooks.json ./one.ts; code size, not context cost"

  @IN6
  Scenario: Two hooks files that list the same module give two rows told apart by path
    Given a copy of the audit fixture "shared-modules-repo"
    When I audit the folder
    Then the mod row 1 of ".claude/hooks/hooks.json" is "./one.ts" with the size of the files ".claude/hooks/one.ts" and the note "code size, not context cost"
    And the mod row 2 of ".claude/hooks/hooks.json" is "../../hooks/common.ts" with the size of the files "hooks/common.ts" and the note "code size, not context cost"

  @IN6
  Scenario: A link that stays inside the folder is read and a link that leaves it is refused
    Given a copy of the audit fixture "link-modules-repo"
    And the folder has a link "hooks/inner.ts" to the file "hooks/real.ts" of the folder
    And the folder has a link "hooks/outer.ts" to a file outside the folder with the text "export const outside = 1;"
    When I audit the folder
    Then the mod row 1 of "hooks/hooks.json" is "./inner.ts" with the size of the files "hooks/real.ts" and the note "code size, not context cost"
    And the mod row 2 of "hooks/hooks.json" is "./outer.ts" with no size and the note "module outside the folder"
    And the report does not say "export const outside"

  @IN6
  Scenario: A mod module shows as not observable in the usage table and the audit goes on
    Given a copy of the audit fixture "registry-repo"
    When I audit the folder
    Then the components table lists the path "hooks/hooks.json"
    And the usage row of "./register.ts" says "not observable"
    And the usage row of "./register.ts" shows no counts
    And the proposed changes hold no diff

  @IN7
  Scenario: A modules list that is missing, outside, empty or of the wrong shape gives a named row
    Given a copy of the audit fixture "odd-modules-repo"
    When I audit the folder
    Then the mod row 1 of "hooks.json" is "modules" with no size and the note "unsupported format"
    And the mod row 1 of "hooks/hooks.json" is "./missing.ts" with no size and the note "module not found"
    And the mod row 2 of "hooks/hooks.json" is "../../outside.ts" with no size and the note "module outside the folder"
    And the mod row 1 of ".claude/hooks/hooks.json" is "modules" with no size and the note "no module listed"

  @IN7
  Scenario: A hooks file with both keys gives hook rows and module rows
    Given a copy of the audit fixture "both-keys-repo"
    When I audit the folder
    Then the components table lists "hook" "PreToolUse Bash" with the size of the hook command "echo checked"
    And the mod row 1 of "hooks/hooks.json" is "./mod.ts" with the size of the files "hooks/mod.ts" and the note "code size, not context cost"

  @IN8
  Scenario: A hooks file of another agent is not listed and the limits say so
    Given the folder has the file ".codex/hooks.json" with the text "{}"
    When I audit the folder
    Then the components table lists no path with ".codex"
    And the report says "Claude Code only is audited. Files of other agents are listed, not audited."

  @IN10 @IN11
  Scenario: Files of other agents are listed in their own section and are not audited
    Given a copy of the audit fixture "other-agents-repo"
    When I audit the folder
    Then the section of other agents lists "Codex" "integrations/codex-hooks.json" with the size of its file text
    And the section of other agents lists "Codex" ".codex-plugin/plugin.json" with the size of its file text
    And the section of other agents lists "OpenCode" "integrations/opencode.js" with the size of its file text
    And the section of other agents lists "Pi" "integrations/pi.js" with the size of its file text
    And the components table lists no path with "integrations"
    And the components table lists no path with ".codex-plugin"
    And the report says "No components found."
    And the proposed changes say "None. No change follows from the text of this folder alone."
    And the report says "Claude Code only is audited. Files of other agents are listed, not audited."

  @IN9
  Scenario: A command that only a mod's code names is not seen as guarded
    Given a copy of the audit fixture "mod-guard-repo"
    When I audit the folder
    Then the proposed changes say "### Guard entry for CLAUDE.md:1"
    And the report says "A mod's code is not read by the guard check, so a rule that a mod enforces is not seen as guarded."

  @IN5
  Scenario: A hookify rule file is a component and a link is listed and never read
    Given the folder has the file ".claude/hookify.block.local.md" with the text "Block it."
    And the folder has a link ".claude/hookify.link.local.md" to a file outside the folder with the text "Text behind the link."
    When I audit the folder
    Then the components table lists "hookify rule" "hookify.block.local.md" with the size of its file text
    And the components table lists "hookify rule" "hookify.link.local.md" with no size and a note that ECC is predicted not to load it
    And the report does not say "Text behind the link."

  @US1
  Scenario: Usage counts the events of the sessions that ran inside the audited folder
    Given the folder has the file ".claude/skills/local/SKILL.md" with the text "Skill text."
    And a session "s1" of the audited folder calls the skill "local" on day 2
    And a session "s2" of the audited folder calls the skill "local" on day 5
    And a session "s3" of another project calls the skill "local" on day 7
    When I audit the folder
    Then the usage row of "local" shows 2 calls and 2 sessions from day 2 to day 5

  @US2
  Scenario: A component with no events is unobserved and never unused
    Given the folder has the file ".claude/skills/local/SKILL.md" with the text "Skill text."
    And the folder has the file ".claude/skills/idle/SKILL.md" with the text "Idle text."
    And a session "s1" of the audited folder calls the skill "local" on day 2
    And a session "s2" of the audited folder calls the skill "local" on day 4
    When I audit the folder
    Then the usage row of "idle" says "unobserved in 2 sessions"
    And the report does not say "unused"

  @US3
  Scenario: The usage reader keeps no message text
    Given the folder has the file ".claude/skills/local/SKILL.md" with the text "Skill text."
    And a session "s1" of the audited folder calls the skill "local" on day 2
    When I audit the folder
    Then the report holds none of the private text of the sessions

  @US4
  Scenario: A line that cannot be read is counted and the audit goes on
    Given the folder has the file ".claude/skills/local/SKILL.md" with the text "Skill text."
    And a session "s1" of the audited folder calls the skill "local" on day 2
    And the session "s1" of the audited folder also holds the line "not json {"
    And the session "s1" of the audited folder also holds the line "[1, 2]"
    When I audit the folder
    Then the usage row of "local" shows 1 calls and 1 sessions from day 2 to day 2
    And the report says "2 unreadable lines"

  @US5
  Scenario: A session that ran in a temp folder is left out of the usage and counted in the report
    Given the folder has the file "plugin/skills/alpha/SKILL.md" with the text "Skill text."
    And a session "s1" of the audited folder calls the skill "alpha" on day 2
    And a session "s2" of another project calls the skill "alpha" on day 4
    And a session "s3" of the temp folder "/tmp/agent-run" calls the skill "alpha" on day 6
    When I audit the folder
    Then the usage row of "alpha" shows 2 calls and 2 sessions from day 2 to day 4
    And the report says "left out: 1 sessions that ran in temp folders"

  @US6
  Scenario: A plugin that the user settings turn off shows no counts and is never recommended from usage
    Given the folder has the plugin manifest of the plugin "plug"
    And the folder has the file "plugin/skills/alpha/SKILL.md" with the text "Skill text."
    And the settings of the home turn off the plugin "plug@market"
    And a session "s1" of another project calls the skill "plug:alpha" on day 2
    When I audit the folder
    Then the usage row of "alpha" says "plugin disabled in settings: it cannot run, so zero calls does not mean unused"
    And the usage row of "alpha" shows no counts
    And the recommendation row of "plugin/skills/alpha/SKILL.md" says "Undecided"

  @US7 @US8
  Scenario: A mod counts each delivered note once in every folder when the user settings turn its plugin on
    Given a copy of the audit fixture "mod-usage-repo"
    And the settings of the home turn on the plugin "modplug@market"
    And a session "s1" of the audited folder holds the plugin note "u1" of the plugin "modplug" on day 3
    And a session "s1" of the audited folder holds the plugin note "u1" of the plugin "modplug" on day 3
    And a session "s2" of another project holds the plugin note "u2" of the plugin "modplug" on day 7
    And a session "s3" of another project holds the plugin note "u3" of the plugin "otherplug" on day 8
    When I audit the folder
    Then the usage row of "./register.ts" shows 2 calls and 2 sessions from day 3 to day 7
    And the usage row of "./register.ts" has the scope "all folders"
    And the report holds none of the private text of the sessions

  @US8
  Scenario: A mod counts only the notes of this folder when the user settings do not turn its plugin on
    Given a copy of the audit fixture "mod-usage-repo"
    And a session "s1" of the audited folder holds the plugin note "u1" of the plugin "modplug" on day 3
    And a session "s2" of another project holds the plugin note "u2" of the plugin "modplug" on day 7
    When I audit the folder
    Then the usage row of "./register.ts" shows 1 calls and 1 sessions from day 3 to day 3
    And the usage row of "./register.ts" has the scope "this repo"

  @US8
  Scenario: A mod in the folder .claude and a git hook count only the sessions of this folder
    Given a copy of the audit fixture "mod-usage-repo"
    And the settings of the home turn on the plugin "modplug@market"
    And a session "s1" of the audited folder holds the plugin note "u1" of the plugin "modplug" on day 3
    When I audit the folder
    Then the usage row of "./local.ts" has the scope "this repo"
    And the usage row of "pre-commit" has the scope "this repo"

  @US6 @US8
  Scenario: A mod of a plugin that the user settings turn off shows no counts
    Given a copy of the audit fixture "mod-usage-repo"
    And the settings of the home turn off the plugin "modplug@market"
    And a session "s1" of the audited folder holds the plugin note "u1" of the plugin "modplug" on day 3
    When I audit the folder
    Then the usage row of "./register.ts" says "plugin disabled in settings: it cannot run, so zero calls does not mean unused"
    And the usage row of "./register.ts" shows no counts

  @US9
  Scenario: A mod with no note says that a mod can stay silent and never says unobserved
    Given a copy of the audit fixture "mod-usage-repo"
    And a session "s1" of the audited folder calls the skill "alpha" on day 2
    When I audit the folder
    Then the usage row of "./register.ts" says "no note seen; a mod can stay silent"
    And the usage row of "./register.ts" does not say "unobserved in"
    And the proposed changes hold no diff

  @RD1
  Scenario: A sentence that is equal in two components is a duplicate
    Given the folder has the file "CLAUDE.md" with the text "- Always run the full test suite before you push."
    And the folder has the file "plugin/agents/r.md" with the text "  ALWAYS RUN THE FULL TEST SUITE BEFORE YOU PUSH.  "
    When I audit the folder
    Then the report says "- "always run the full test suite before you push." is in: CLAUDE.md, plugin/agents/r.md"

  @RD1
  Scenario: A rule that names a script that exists is script-backed
    Given the folder has the file "CLAUDE.md" with the text "- Run `scripts/check.sh` before every commit."
    And the folder has the file "scripts/check.sh" with the text "echo ok"
    When I audit the folder
    Then the report says "Script-backed rules:"
    And the report says "CLAUDE.md:1"

  @RD1
  Scenario: A rule that names a script without its folder is script-backed when one file has that name
    Given the folder has the file "CLAUDE.md" with the text "- Run `check.sh` before every commit."
    And the folder has the file "bin/check.sh" with the text "echo ok"
    When I audit the folder
    Then the report says "names bin/check.sh, which exists in the repo"
    And the report says "Script-backed rules:"
    And the report does not say "which does not exist in the repo"
    And the proposed changes say "+- See `bin/check.sh`."

  @RD1
  Scenario: A rule that names a script without its folder gets no claim when two files have that name
    Given the folder has the file "CLAUDE.md" with the text "- Run `check.sh` before every commit."
    And the folder has the file "bin/check.sh" with the text "echo ok"
    And the folder has the file "tools/check.sh" with the text "echo ok"
    When I audit the folder
    Then the report says "names `check.sh`, which more than one file of the repo has; no script is claimed"
    And the report says "No rule names a script that exists."
    And the report does not say "does not exist in the repo"
    And the report does not say "which exists in the repo"
    And the proposed changes hold no diff

  @RD1
  Scenario: A rule that names a script without its folder keeps the missing-file reason when no file has that name
    Given the folder has the file "CLAUDE.md" with the text "- Run `check.sh` before every commit."
    And the folder has the file "bin/other.sh" with the text "echo ok"
    When I audit the folder
    Then the report says "names `check.sh`, which does not exist in the repo"
    And the report says "No rule names a script that exists."

  @RD1
  Scenario Outline: A script that sits only in a skipped folder gives no claim
    Given the folder has the file "CLAUDE.md" with the text "- Run `check.sh` before every commit."
    And the folder has the file "<path>" with the text "echo ok"
    When I audit the folder
    Then the report says "No rule names a script that exists."
    And the report does not say "which exists in the repo"
    And the proposed changes hold no diff

    Examples:
      | path                      |
      | .venv/bin/check.sh        |
      | node_modules/pkg/check.sh |
      | __pycache__/check.sh      |

  @RD2
  Scenario Outline: The free report never says that a component is the same as prompting
    Given a copy of the audit fixture "<fixture>"
    When I audit the folder
    Then the report does not say "same as prompting"

    Examples:
      | fixture      |
      | plugin-repo  |
      | agents-only  |

  @PC1
  Scenario: The prose cost of a component is its size and its load class
    Given the folder has the file "CLAUDE.md" with the text "- Rule one here."
    And the folder has the file "plugin/agents/r.md" with the text "Agent text."
    When I audit the folder
    Then the prose section lists "CLAUDE.md" as "instruction", "always loaded" with the size of its file text
    And the prose section lists "plugin/agents/r.md" as "agent", "on demand" with the size of its file text

  @PC2
  Scenario: The shares of the sources add up to the whole
    Given the folder has the file "CLAUDE.md" with the text "- Rule one here."
    And the folder has the file "plugin/agents/r.md" with the text "Agent text."
    And the folder has the file "plugin/commands/c.md" with the text "A command."
    When I audit the folder
    Then the shares of the prose sources add up to the total

  @PC2
  Scenario: A user-level file has its own line and is not in the total
    Given the folder has the file "CLAUDE.md" with the text "- Rule one here."
    And the folder above holds the file "CLAUDE.md" with the text "- A user-level rule."
    When I audit the folder with the folder above as the ceiling
    Then the prose section lists the file above on its own line
    And the prose total counts only the files of the audited folder

  @PC3
  Scenario: A duplicate gets a proposal that deletes the copy
    Given the folder has the file "CLAUDE.md" with the text "- Always run the full test suite before you push."
    And the folder has the file ".claude/rules/r.md" with the text "- Always run the full test suite before you push."
    When I audit the folder
    Then the proposed changes say "Delete this copy."

  @PC3
  Scenario: A line that two on-demand components share gets no delete proposal
    Given the folder has the file "plugin/commands/commit.md" with the text "- Show the staged and unstaged diff here: !`git diff HEAD`"
    And the folder has the file "plugin/commands/commit-push-pr.md" with the text "- Show the staged and unstaged diff here: !`git diff HEAD`"
    When I audit the folder
    Then the proposed changes hold no diff

  @PC3
  Scenario: A script-backed rule gets a proposal that points to its script
    Given the folder has the file "CLAUDE.md" with the text "- Run `scripts/check.sh` before every commit."
    And the folder has the file "scripts/check.sh" with the text "echo ok"
    When I audit the folder
    Then the proposed changes say "+- See `scripts/check.sh`."

  @PC3
  Scenario: Any other prose gets no rewrite
    Given the folder has the file "CLAUDE.md" with the text "- Keep every function short and clear."
    When I audit the folder
    Then the proposed changes hold no diff

  @RC1
  Scenario: Every input gives one recommendation and the same one each time
    When I ask for the recommendation of every input twice
    Then every input has one recommendation and both answers are equal

  @RC2
  Scenario Outline: A measured DeleteCandidate gives Remove
    Given a component with usage "<usage>", backing "<backing>", duplicate "<duplicate>" and evidence "DeleteCandidate"
    Then the recommendation is "Remove"

    Examples:
      | usage         | backing      | duplicate |
      | Used          | ScriptBacked | Duplicate |
      | TooFewSessions | NoScript    | Unique    |

  @RC3
  Scenario Outline: A measured ReplaceWithPrompt gives Shrink
    Given a component with usage "<usage>", backing "<backing>", duplicate "<duplicate>" and evidence "ReplaceWithPrompt"
    Then the recommendation is "Shrink"

    Examples:
      | usage      | backing      | duplicate |
      | Unobserved | ScriptBacked | Unique    |
      | Used       | NoScript     | Duplicate |

  @RC4
  Scenario Outline: A measured keep gives Keep and no free signal overrides it
    Given a component with usage "<usage>", backing "<backing>", duplicate "<duplicate>" and evidence "<evidence>"
    Then the recommendation is "Keep"
    And the recommendation is not marked as a free signal

    Examples:
      | usage      | backing      | duplicate | evidence       |
      | Unobserved | ScriptBacked | Duplicate | KeepComponent  |
      | Unobserved | ScriptBacked | Duplicate | InsuranceKeep  |

  @RC5
  Scenario Outline: A duplicate gives Shrink when no measurement decides
    Given a component with usage "<usage>", backing "<backing>", duplicate "Duplicate" and evidence "<evidence>"
    Then the recommendation is "Shrink"

    Examples:
      | usage      | backing      | evidence     |
      | Unobserved | ScriptBacked | NotTested    |
      | Used       | NoScript     | Inconclusive |

  @RC5
  Scenario: A component gets no Shrink from a duplicate when the report proposes no delete in it
    Given the folder has the file "CLAUDE.md" with the text "- Always run the full test suite before you push."
    And the folder has the file "plugin/skills/s/SKILL.md" with the text "- Always run the full test suite before you push."
    When I audit the folder
    Then the report says "is in: CLAUDE.md, plugin/skills/s/SKILL.md"
    And the proposed changes hold no diff
    And the recommendation row of "plugin/skills/s/SKILL.md" says "Undecided"

  @RC6
  Scenario: A component gets no ReplaceByScript from a script when the report proposes no pointer in it
    Given the folder has the file "plugin/skills/s/SKILL.md" with the text "Run scripts/check.sh before every commit."
    And the folder has the file "scripts/check.sh" with the text "echo ok"
    When I audit the folder
    Then the proposed changes hold no diff
    And the recommendation row of "plugin/skills/s/SKILL.md" says "Undecided"

  @RC6
  Scenario Outline: A script-backed rule gives ReplaceByScript when no measurement decides
    Given a component with usage "<usage>", backing "ScriptBacked", duplicate "Unique" and evidence "<evidence>"
    Then the recommendation is "ReplaceByScript"

    Examples:
      | usage      | evidence     |
      | Used       | NotTested    |
      | Unobserved | Inconclusive |

  @RC7
  Scenario Outline: Unobserved gives Remove and too few sessions or an unobservable kind gives Undecided
    Given a component with usage "<usage>", backing "NoScript", duplicate "Unique" and evidence "NotTested"
    Then the recommendation is "<value>"

    Examples:
      | usage          | value     |
      | Unobserved     | Remove    |
      | TooFewSessions | Undecided |
      | NotObservable  | Undecided |

  @RC8
  Scenario: Used, unique and not script-backed gives Keep as a free signal
    Given a component with usage "Used", backing "NoScript", duplicate "Unique" and evidence "NotTested"
    Then the recommendation is "Keep"
    And the recommendation is marked as a free signal

  @RO1
  Scenario Outline: The audit leaves every file and the file list of the folder equal
    Given a copy of the audit fixture "<fixture>"
    When I audit the folder
    Then the folder has the same files and hashes as before

    Examples:
      | fixture             |
      | plugin-repo         |
      | agents-only         |
      | masked              |
      | registry-repo       |
      | shared-modules-repo |
      | both-keys-repo      |
      | odd-modules-repo    |
      | unknown-layout-repo |

  @RO2
  Scenario: The free audit starts no process and opens no network connection
    When I audit every fixture folder with a trap on processes and connections
    Then the trap never fired

  @RO3
  Scenario Outline: The tool offers no command that applies a proposal
    Given the folder has the file "CLAUDE.md" with the text "- Run `scripts/check.sh` before every commit."
    And the folder has the file "scripts/check.sh" with the text "echo ok"
    When I run the command "<word>" on the folder
    Then the command fails with exit code 2
    And the message says "unknown command"
    And the folder has the same files and hashes as before

    Examples:
      | word           |
      | apply          |
      | apply-proposal |
      | accept         |
      | fix            |

  @RO4
  Scenario: An output file inside the audited folder is refused
    Given a copy of the audit fixture "plugin-repo"
    When I audit the folder with the output file "out/report.md" inside it
    Then the command fails with exit code 1
    And the message says "RO4"
    And the folder has the same files and hashes as before

  @RO4
  Scenario: An output file outside the audited folder gets the report
    Given a copy of the audit fixture "plugin-repo"
    When I audit the folder with an output file outside it
    Then the command succeeds
    And the output file holds the report that the command printed
