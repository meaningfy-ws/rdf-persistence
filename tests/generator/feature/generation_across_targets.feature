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
