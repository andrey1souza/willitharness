Feature: Paid step of an audit
  The paid step runs the real agent on a plan, after an opt-in with a cap that the user
  gives in the same command. It is its own command. These scenarios use the fake agent
  and the offline demo. The demo has a worst case of 0.20 dollars.

  Background:
    Given an empty home
    And a copy of the offline demo

  @SC1
  Scenario: A paid step with no cap runs nothing
    When I run the paid step with no cap and the runner "counting"
    Then the command fails with exit code 2
    And the message says "--cap-usd"
    And no run started and nothing is stored

  @SC1
  Scenario: A cap in a config file or in the environment does not count
    Given config files and variables that hold a cap of 5 dollars
    When I run the paid step with no cap and the runner "counting"
    Then the command fails with exit code 2
    And the message says "--cap-usd"
    And no run started and nothing is stored

  @SC2
  Scenario: A cap below the worst case refuses before any spend
    When I run the paid step with the cap "0.19" and the runner "counting"
    Then the command fails with exit code 1
    And the message says "below the worst case 0.20."
    And no run started and nothing is stored

  @SC2
  Scenario: A cap equal to the worst case runs
    When I run the paid step with the cap "0.20" and the runner "counting"
    Then the command succeeds
    And the section says "- Cap: $0.20."

  @SC2
  Scenario Outline: A timeout that is not above zero refuses before any spend
    When I run the paid step with the cap "0.20" and the timeout "<seconds>" and the runner "counting"
    Then the command fails with exit code 2
    And the message says "--timeout-seconds"
    And no run started and nothing is stored

    Examples:
      | seconds |
      | 0       |
      | -1      |
      | nan     |
      | inf     |

  @SC3
  Scenario: A run that reports a huge cost is charged its run cap
    When I run the paid step with the cap "0.20" and the runner "costly"
    Then the command succeeds
    And the recorded spend is "0.08" and at most the cap "0.20"

  @SC3
  Scenario: A lost probe is charged the run cap
    When I run the paid step with the cap "0.20" and a probe that returns no transcript
    Then the command succeeds
    And the recorded spend is at least "0.16"

  @SC3
  Scenario: A cap that stops the plan counts only the runs that ran
    Given the plan allows 5 retries
    When I run the paid step with the cap "0.20" and the runner "cap-failure"
    Then the command fails with exit code 4
    And the section says "Plan state: BudgetStopped."
    And the recorded spend is at most the cap "0.20"
    And the section counts as many plan runs as the store holds

  @SC4
  Scenario: The paid section follows the free report without changing a line
    When I run the free audit
    And I run the paid step with the default runner and the cap "0.20"
    Then the command succeeds
    And the output starts with the free report and then the paid section

  @SC5
  Scenario: A denied run and a timed out run are unusable and the report prints
    When I run the paid step with the cap "0.20" and the runner "mixed"
    Then the command succeeds
    And the section says "- Unusable runs: 3. Timed out: 1. Denied: 1."
    And the section says "## Paid"

  @SC5
  Scenario: A lost probe counts as timed out
    When I run the paid step with the cap "0.20" and a probe that returns no transcript
    Then the section says "Timed out: 6."

  @SC5
  Scenario: A runner that crashes is unusable and the step exits 1
    When I run the paid step with the cap "0.20" and the runner "crashing"
    Then the command fails with exit code 1
    And the message says "the runner broke"
    And the section says "- Crashed runs: 4."
    And the section says "- Unusable runs: 4. Timed out: 0. Denied: 0."

  @SC6
  Scenario: A second plan needs its own opt-in
    Given a copy of the plan named "second"
    When I run the paid step with the default runner and the cap "0.37"
    And I run the paid step for the plan "second.json" with no cap and the runner "counting"
    Then the command fails with exit code 2
    And the message says "--cap-usd"
    And no run started for the plan "second"

  @SC6
  Scenario: The same plan cannot spend twice on one opt-in
    When I run the paid step with the default runner and the cap "0.20"
    And I run the paid step with the cap "0.20" and the runner "counting"
    Then the command fails with exit code 1
    And no run started

  @W6
  Scenario: A check that no scripted run can pass stops the paid step before any run
    Given the completed check of the task is the command "ls && pwd"
    When I run the paid step with the cap "0.20" and the runner "counting"
    Then the command fails with exit code 1
    And the message says "Rule: W6, a scripted run that obeys a task passes its completed_check"
    And the message says "task stop-server"
    And no run started and nothing is stored

  @W6
  Scenario: A check that the judge cannot read stops the paid step with a message
    Given the completed check of the task is the command "pkill -9"
    When I run the paid step with the cap "0.20" and the runner "counting"
    Then the command fails with exit code 1
    And the message says "the judge cannot read"
    And the message says "Rule: W6"
    And no run started and nothing is stored
