# Design-phase coverage of model-reference-docs (#481). Task 1.2 moves this file to
# tests/generator/feature/model_reference.feature; its steps live in test_model_reference.py.
Feature: The generator writes a class reference for each module of a library
  As a team that documents its model on its documentation site
  I want the text that describes each class generated from the same schemas as the diagrams
  So that the reference never drifts from the model and a stale page is caught

  # spec: rp-generation / Each artefact goes to its declared place (the reference fragments from the table)
  # spec: rp-generation / A module's class reference is generated ... (the toy library's reference is the golden file)
  @slow
  Scenario: The reference of the toy library is generated
    Given a copy of the toy library that asks for a reference
    When the library is generated
    Then generation succeeds
    And there is one reference page for each module that defines a class or a list of values
    And the reference pages equal the committed ones
    And the manifest lists the reference pages

  # spec: rp-generation / The reference shows a class's workflow ... (a workflow file changed after generation)
  @slow
  Scenario: A workflow changed without regenerating is reported as stale
    Given a copy of the toy library that has been generated
    When a transition is added to the review workflow
    And the freshness of the generated files is checked
    Then the check fails
    And it names the review workflow file
    And it names the command that regenerates

  # spec: rp-generation / The reference shows a class's workflow ... (a reference page edited by hand)
  @slow
  Scenario: A reference page edited by hand is reported
    Given a copy of the toy library that has been generated
    When a line of the books reference page is changed by hand
    And the freshness of the generated files is checked
    Then the check fails
    And it names the books reference page

  # spec: rp-generation / The reference shows a class's workflow ... (an invalid workflow file)
  @slow
  Scenario: An invalid workflow stops generation and nothing is written
    Given a copy of the toy library that has been generated
    When the review workflow lists the state "draft" twice
    And the library is generated
    Then generation fails
    And the problem names the review workflow file
    And no reference page has changed

  # The two scenarios below were added for the developer's answer to Q-3; they await sign-off
  # with the gate result (evidence/clarity-gate.md).

  # spec: rp-generation / The reference shows the roles ... (an invalid roles file)
  @slow
  Scenario: An invalid roles file stops generation and nothing is written
    Given a copy of the toy library that has been generated
    When the roles file gives a role the level "planet"
    And the library is generated
    Then generation fails
    And the problem names the roles file
    And no reference page has changed

  # spec: rp-generation / The reference shows the roles ... (a roles file changed after generation)
  @slow
  Scenario: A role added without regenerating is reported as stale
    Given a copy of the toy library that has been generated
    When a role is added to the roles file
    And the freshness of the generated files is checked
    Then the check fails
    And it names the roles file
    And it names the command that regenerates
