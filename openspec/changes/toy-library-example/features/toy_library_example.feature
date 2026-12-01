# Derives from: toy-library-example (proposal.md DEC-1 to DEC-13; design.md D-2, D-4, D-5).
# Spec: rp-developer-checks "The toy-library example runs as its tutorial shows it",
#       "Every docs include resolves", "CI runs the static checks and the tests in parallel jobs".
# Bound by unit tests of the runner and the docs check (T1 to T5), not by step definitions over a
# service: each scenario is mapped by name in the scenario map.

Feature: The toy-library tutorial's example is run and its page includes it
  A reader copies the tutorial's files and runs them. The example holds those files, the checks
  run them as the reader would, and the page shows them, so a toolkit change that breaks what the
  page teaches fails before it merges.

  # S1, S2, S3 (T1, T2)
  Scenario Outline: The example's output is compared with what the page shows
    Given the expected output says "<expected>" on line <line>
    When the example prints "<printed>" on that line
    Then the comparison <result>

    Examples:
      | line | expected                                             | printed                                              | result                                                  |
      | 1    | library 201 /libraries/861fef1f-893c-460f-a6fc-8a3d2024c408 | library 201 /libraries/87cdd271-0622-458d-91c5-62efbd80f08f | passes                                                  |
      | 3    | ada: in_review 200                                   | ada: in_review 404                                   | fails naming line 3, what was expected and what came    |
      | 6    | rita edits 403                                       | rita edits 200                                       | fails naming line 6, what was expected and what came    |
      | 10   | book lib:review/accepted                             |                                                      | fails naming line 10 as missing                         |

  # S2 (T2)
  Scenario: The example stops in the middle of its story
    Given the example prints three lines and then stops with an error
    When the example is checked
    Then the check fails naming the first line that differs
    And it shows the end of the error the example wrote

  # S4 (T3)
  Scenario: A token signed by another process is accepted
    Given the example has no key file
    When Ada's token is signed in one process
    And the example's service receives it in another process
    Then Ada creates a library

  # S4, negative (T3)
  Scenario: A token the service refuses fails the check
    Given the service answers 401 to the signed token
    When the example is checked
    Then the check fails naming the status 401

  # S5 (T3)
  Scenario: The example's lock is stale
    Given the toolkit's version differs from the one the example's lock records
    When the example is checked
    Then the check fails before generating
    And it names the command that refreshes the lock

  # S6 (T4)
  Scenario: The tutorial's drawing gives the example's model
    Given the model drawn as the tutorial's step 2 says
    When it is converted as the tutorial's step 3 says
    Then the written files are the example's model files, byte for byte
    And the report has the five lines the page shows

  # S7 to S10 (T5)
  Scenario Outline: An include of a docs page is checked
    Given a page with the line "<line>"
    And the example's app file <state>
    When the docs are checked
    Then the include check <result>

    Examples:
      | line                                                      | state                                   | result                                     |
      | include::example$toy-library/app.py[tag=service]          | opens and closes the region service     | passes                                     |
      | include::example$toy-library/app.py[tag=service]          | has no region service                   | fails naming the page, the include and service |
      | include::example$toy-library/app.py[tag=service]          | opens the region service but never closes it | fails naming service                  |
      | include::example$toy-library/gone.py[]                    | exists                                  | fails naming the missing file              |
      | include::example$toy-library/app.py[tags=**]              | has no region at all                    | passes                                     |
      | include::example$toy-library/app.py[tags=setup;!service]  | opens and closes the region setup only  | passes                                     |
      | \include::partial$model/books.adoc[]                      | exists                                  | passes, the line is not checked            |
      | include::other:ROOT:example$x.py[tag=a]                   | exists                                  | passes, another module is not checked      |

  # S10 (T5)
  Scenario: An include through a symlinked folder
    Given the examples folder of the docs is a symlink to the example at the repository's root
    And a page includes a tagged region of the example's app file
    When the docs are checked
    Then the include check passes

  # CI requirement, new scenario
  Scenario: A change to the example alone runs the example's job
    Given a pull request that changes only a file of the example
    When CI runs
    Then the example's job runs and reports
