@manual
Feature: The records are held to what a person read and to what exists

  Background:
    Given the owner has read the architecture page
    And the decision rows that exist are "present"

  Scenario: a present row edited after the reading
    When the title of a present decision row is edited
    And "make check-records" runs
    Then it fails and asks for a new reading of the page

  Scenario: a present row naming a missing file
    When the file of a present decision row is set to a page that does not exist
    And "make check-records" runs
    Then it fails naming the row
