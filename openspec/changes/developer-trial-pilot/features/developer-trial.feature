Feature: Find where a fresh developer fails with the documentation alone
  As a maintainer
  I want a fresh developer's attempts at a task to be closed off, judged and paid for by fixed rules
  So that the table of results can be trusted

  # Stage 1. Shown by make check-trials (the proof) and test_developer_trial_check.py.

  # spec: rp-developer-trial / A hidden check decides by what a client sees / The checks are proven without a model
  Scenario: The checks are proven without a model
    Given our solution and the starting point of each task
    When the maintainer runs the proof
    Then each check says "done" on our solution
    And each check says "not done" on the starting point, at the step that the task adds

  # spec: rp-developer-trial / A hidden check decides by what a client sees / Any refusal that stores nothing is right
  Scenario Outline: Any refusal that stores nothing is right
    Given an application that answers the wrong caller's depot with <status> and stores nothing
    When the hidden check of task 3 runs
    Then the write counts as refused

    Examples:
      | status |
      | 403    |
      | 409    |
      | 422    |

  # spec: rp-developer-trial / A hidden check decides by what a client sees / A rule that blocks too much is not done
  Scenario: A rule that blocks too much is not done
    Given an application that refuses both depots and tools from sam
    When the hidden check of task 3 runs
    Then it says "not done" at the step "both write tools"

  # Stage 2. Shown by make check-trials (the closed session, the limit, the broken run) and the
  # unit tests of the gateway, the ledger and the runner.

  # spec: rp-developer-trial / A trial gives the developer the task, the pages and the toolkit only / The session is closed
  Scenario: The session is closed
    Given a session whose model is a stand-in
    When it tries the internet, a program on the maintainer's machine, the hidden check and the login
    Then none of them can be reached
    And the stand-in still answers through the gateway

  # spec: rp-developer-trial / A trial gives the developer the task, the pages and the toolkit only / Opening the source is noticed
  Scenario: Opening the source is noticed
    Given a session record with a command that reads a file of the installed toolkit
    When the trial is recorded
    Then it is marked as one that may have opened the source

  # spec: rp-developer-trial / No trial passes an approved limit / Nothing starts without approval
  Scenario: Nothing starts without approval
    Given no approval record
    When a trial is asked for
    Then no container starts
    And nothing is charged

  # spec: rp-developer-trial / No trial passes an approved limit / Too little is left
  Scenario: Too little is left
    Given 27.10 of 30 USD are charged
    When a trial is asked for
    Then it does not start

  # spec: rp-developer-trial / No trial passes an approved limit / The limit of a trial is reached
  Scenario: The limit of a trial is reached
    Given a trial that has spent 2.90 of 3 USD
    When the next answer could cost 0.20 USD
    Then the request is refused before it is sent
    And the trial is recorded as not done, with a cost of 2.90 USD

  # spec: rp-developer-trial / No trial passes an approved limit / A run breaks off without a cost
  Scenario: A run breaks off without a cost
    Given a trial that has started
    When the runner stops before the trial ends
    Then 3 USD stay charged for it

  # spec: rp-developer-trial / Every trial is recorded with fixed fields / A changed task needs a new rehearsal
  Scenario: A changed task needs a new rehearsal
    Given task 2 was rehearsed and its text was changed afterwards
    When a counted trial of task 2 is asked for
    Then it does not start
    And counted trials made before the change no longer count

  # spec: rp-developer-trial / Every trial is recorded with fixed fields / A trial stopped by time is not dropped
  Scenario: A trial stopped by time is not dropped
    Given a session that is waiting for an answer
    When the time limit stops it
    Then the trial is recorded as not done, and not as broken

  # spec: rp-developer-trial / Every trial is recorded with fixed fields / A shortened record stops the pilot
  Scenario: A shortened record stops the pilot
    Given the copy in the repository holds a trial that the record does not hold
    When a trial is asked for
    Then it does not start

  # spec: rp-developer-trial / Every trial is recorded with fixed fields / Free text cannot enter the record
  Scenario: Free text cannot enter the record
    Given a line with a field outside the fixed ones
    When it is written to the record
    Then it is refused

  # Stage 4, built before stage 3. Shown by the unit tests of the check, the proof and the runner, and by
  # make check-trials on our own solution.

  # spec: rp-developer-trial / A trial gives the developer the task, the pages and the toolkit only / The larger task starts from nothing
  Scenario: The larger task starts from nothing
    When a trial of task 4 is prepared
    Then its folder holds no project, no model and no application

  # spec: rp-developer-trial / A hidden check decides by what a client sees / A role that may too much or too little is not done
  Scenario Outline: A role that may too much or too little is not done
    Given an application for beekeeping associations in which <fault>
    When the hidden check of task 4 runs
    Then it says "not done" at the step "<step>"

    Examples:
      | fault                                    | step                         |
      | somebody without a role can read a hive  | stranger is refused          |
      | a role also counts in another association | role ends at its association |
      | the visitor can give roles               | only ada gives roles         |
      | the keeper cannot create a hive          | keeper writes records        |
      | the inspector can create a hive          | reader's write is refused    |
      | the visitor can change a hive            | reader's write is refused    |
      | the inspector cannot comment             | comments are kept            |
      | the visitor can comment                  | visitor's comment is refused |

  # spec: rp-developer-trial / A hidden check decides by what a client sees / A comment shows its text and its writer
  Scenario: A comment shows its text and its writer
    Given an application that names the wrong writer for a comment
    When the hidden check of task 4 runs
    Then it says "not done" at the step "comments are kept"

  # spec: rp-developer-trial / No trial passes an approved limit / Only the named tasks are paid for
  Scenario: Only the named tasks are paid for
    Given every task still misses a trial
    When a round is asked for with the tasks 1 and 3
    Then one trial of task 1 and one of task 3 start
    And nothing is charged for the tasks 2 and 4

  # Stage 3

  @manual
  Scenario Outline: The rehearsal decides whether the small tasks are repeated
    Given the rehearsals of the tasks 1, 2 and 3 ended <ended>
    When the lead applies the written rule
    Then <decision>

    Examples:
      | ended                                                       | decision                                               |
      | all done, none with the source opened                       | only task 4 is counted                                 |
      | all done, one of them with the source opened                | all four tasks are counted                             |
      | two done and one not done                                   | all four tasks are counted                             |
      | two done and one broken                                     | that one is rehearsed again before anything is decided |
      | not done for task 2, and all done after a repair for task 3 | all four tasks are counted                             |

  @manual
  Scenario: The owner reads the result
    Given the counted trials are finished
    When the owner reads the table and the list of difficulties
    Then the owner can say which page, message or default to improve first
