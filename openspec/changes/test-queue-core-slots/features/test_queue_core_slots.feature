@manual
Feature: Heavy test runs share the machine's core slots
  The lead's acceptance check of test-queue-core-slots (TC-10), on the shared development machine,
  after the merge. S is the number of core slots (17 on 20 cores while CORE_RESERVE is 3).
  Record the outcome in evidence/acceptance.md.

  # rp-developer-checks, "a container run and a lane side by side"
  Scenario: A lane starts beside a container run
    Given "make test-containers" running in one worktree
    When "make test-fast" starts in another worktree
    Then it starts within 10 seconds
    And its count line names S minus 4 workers

  # rp-developer-checks, "a narrow run beside a wide one"
  Scenario: A container run starts beside a lone lane
    Given "make test-fast" running alone in one worktree
    When "make test-containers" starts in another worktree
    Then it starts within 10 seconds

  # rp-testkit, "a killed run's stack"
  Scenario: A killed container run leaves no stack behind
    Given "make test-containers" killed with SIGKILL once its stack is up
    When "make test-containers" runs again
    Then "docker ps -a" lists no "rp-test-" project of the killed process
    And "docker volume ls" lists no volume of that project
