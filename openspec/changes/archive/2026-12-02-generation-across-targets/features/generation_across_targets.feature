# Proposed by the planner on 2026-12-01, provisional; the owner signs the scenarios off at review.
# Tasks 1.3, 2.3 and 3.3 copy their part verbatim to
# tests/generator/feature/generation_across_targets.feature, with their steps.
# Each scenario names its spec requirement and scenario.

Feature: A project with several generation targets
  A developer generates one project from several schemas: a model converted from UML, value
  schemas that reuse its classes, and a schema lock that records what is stored.

  # rp-uml-import / A converted schema names the package it is generated into
  Rule: A converted model can be reused by another target

    # spec scenario: a value target holds a converted class
    Scenario: A value schema holds a class converted from UML
      Given a UML model converted with the package "app.domain.generated"
      And a value schema that imports the converted records and lists their notices
      When the developer generates the project
      Then the value code uses the converted notice class from "app.domain.generated.app_records"
      And the value code defines no notice class of its own

    # spec scenario: no package in the settings file
    Scenario: A model converted without a package is converted as before
      Given a UML model converted without a package
      Then no converted schema names a package

    # spec scenario: a package that is not a dotted name
    Scenario Outline: A package that is not a Python name is refused
      Given the converter's settings name the package "<package>"
      When the developer converts the model
      Then the conversion stops as unusable, naming "<package>"
      And nothing is written

      Examples:
        | package       |
        | app/domain    |
        | app..domain   |
        | 1app.domain   |

  # rp-generation / One IRI names one element across a project's targets
  Rule: One IRI names one thing across the project

    # spec scenarios: one class IRI in two value targets; a slot in one target and an enum value
    # in another; one property with two ranges
    Scenario Outline: Two schemas of the project give one IRI to two different things
      Given a schema of one target with <first> on the IRI "ex:item"
      And a schema of another target with <second> on the IRI "ex:item"
      When the developer generates the project
      Then generation stops, naming "ex:item" and both elements with their schemas
      And nothing is written

      Examples:
        | first                     | second                     |
        | the class "PlanItem"      | the class "PlanItem"       |
        | the enum "Kind"           | the class "Item"           |
        | the slot "status"         | an enum value meaning it   |
        | the class "Item"          | the slot "item"            |
        | the text slot "item"      | the number slot "item"     |

    # spec scenario: two classes on one IRI inside one target
    Scenario: Two classes of one schema on one IRI are refused
      Given a schema with the classes "Item" and "Entry", both on the IRI "ex:Item"
      When the developer generates the project
      Then generation stops, naming "ex:Item" and both classes

    # spec scenario: a module shared by two targets
    Scenario: A schema both targets import counts once
      Given two targets that import one schema with the class "PlanItem" on "ex:PlanItem"
      When the developer generates the project
      Then generation succeeds

    # spec scenario: one property under two names
    Scenario: One property under two names, both text, passes
      Given a slot "release_tag" in one target and a slot "tag" in another, both text, on one IRI
      When the developer generates the project
      Then generation succeeds

    # spec scenario: technical modules
    Scenario: Technical schemas are not compared
      Given two technical targets whose schemas give one IRI to a slot and an enum value
      When the developer generates the project
      Then generation succeeds

  # rp-schema-migrations / A project that re-seeds may reset the lock at an unchanged version
  Rule: A lock is reset only on purpose, and the lock says so

    Background:
      Given the library schema at version "1" with its lock
      And the project declares that the library's deployments are re-seeded
      And the slot "shelf" of the book is renamed "location" at version "1"

    # spec scenario: a rename at the same version without the flag
    Scenario: Without the reset the rename is refused
      When the developer generates the project
      Then generation stops and asks for a new version

    # spec scenario: a rename at the same version with the flag
    Scenario: With the reset the rename is accepted and recorded
      When the developer generates the project, resetting the lock
      Then generation succeeds and lists each accepted change
      And the lock at version "1" records the accepted changes

    # spec scenario: the next run keeps the record
    Scenario: A later generation keeps the record
      Given the developer generated the project, resetting the lock
      When the developer generates the project again
      Then the lock is unchanged

    # spec scenarios: a project that keeps data; a raised version
    Scenario Outline: The reset is refused where it could hide stored data
      Given <situation>
      When the developer generates the project, resetting the lock
      Then generation stops, naming <named>
      And nothing is written

      Examples:
        | situation                                  | named                        |
        | the migrations folder holds a migration    | the migrations folder        |
        | the schema's version is raised to "2"      | the versions "1" and "2"     |

    # spec scenario: a target that does not declare it re-seeds
    Scenario: A project that has not declared re-seeding cannot reset
      Given the project no longer declares that the library's deployments are re-seeded
      When the developer generates the project, resetting the lock
      Then the command stops as unusable, naming the missing declaration
      And nothing is written

    # spec scenario: two targets with migrations
    Scenario: Only the target that declares re-seeding is reset
      Given a second schema with its own lock, not declared as re-seeded, with a slot renamed
      When the developer generates the project, resetting the lock
      Then generation stops, asking the second schema for a new version
      And nothing is written

    Scenario: The reset cannot be combined with a check
      When the developer checks the project, resetting the lock
      Then the command stops as unusable
