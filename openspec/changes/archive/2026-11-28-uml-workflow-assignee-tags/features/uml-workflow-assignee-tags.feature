# Design-phase coverage for uml-workflow-assignee-tags (#471). Task 1.3 copies these scenarios into
# tests/generator/feature/uml_import.feature; step definitions are the builder's.
# Traces: the spec delta's requirement "A drawn workflow carries its assignee settings" (R) and
# design.md's error matrix (E).
Feature: A drawn workflow carries its assignee settings

  Background:
    Given the loan workflow drawn as a Statechart diagram with the roles librarian and reader

  # R: an assignable workflow with a clearing transition; defaults are left out
  Scenario Outline: The machine's and the transition's settings reach the workflow file
    Given the diagram's state machine tagged assignable "<assignable>"
    And the refusal transition tagged clears assignees "<clears>"
    When the model is converted
    Then the workflow is <workflow>
    And the refusal transition <transition>

    Examples:
      | assignable | clears | workflow                     | transition                  |
      | true       | true   | assignable                   | clears the assignees        |
      | true       |        | assignable                   | keeps the assignees         |
      | false      |        | written without assignable   | is written without clearing |
      |            |        | written without assignable   | is written without clearing |

  # R, E: a value that is not true or false; an unknown name; a tag twice
  Scenario Outline: A wrong tag is a convention problem
    Given the <element> tagged <tag>
    When the model is checked
    Then the check reports a <rule> problem naming the <named>
    And the check fails

    Examples:
      | element               | tag                      | rule                | named     |
      | diagram state machine | assignable "yes"         | workflow definition | diagram   |
      | diagram state machine | asignable "true"         | workflow definition | diagram   |
      | refusal transition    | clears assignees "1"     | workflow transition | transition |
      | refusal transition    | clears assignees twice   | workflow transition | transition |

  # R, E: a clearing transition on a workflow that is not assignable
  Scenario: A clearing transition on a workflow that is not assignable
    Given the diagram owned by no state machine
    And the refusal transition tagged clears assignees "true"
    When the model is checked
    Then the check reports a workflow definition problem naming the diagram and the refusal transition
    And the check fails

  # R, E: a misdrawn machine
  Scenario Outline: A state machine the converter cannot place
    Given a state machine in the converted packages that <shape>
    When the model is converted
    Then the run fails naming the state machine
    And nothing is written

    Examples:
      | shape                                  |
      | owns no Statechart diagram             |
      | owns two Statechart diagrams           |
      | sits inside another element            |

  # R: states moved under the machine
  Scenario: States drawn as children of the machine
    Given the diagram's state machine tagged assignable "true"
    And the diagram's states drawn as children of the state machine
    When the model is converted
    Then the workflow is assignable
