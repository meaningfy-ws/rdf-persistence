Feature: A consumer serves the files of one class itself
  As a consumer of the toolkit
  I want to decline the file routes of one stored-file class
  So that my own upload route serves it, while the other classes keep the toolkit's file routes

  # spec: rp-service-api / A consumer may decline the file routes of named classes / one class declined, the others served
  Scenario: One class declined, the others served
    Given a service that declines the file routes of scans
    When the service starts
    Then it serves no upload route on scans
    And it serves the toolkit's upload route on catalogue files

  # spec: rp-service-api / A consumer may decline the file routes of named classes / the consumer serves the declined class
  Scenario: The consumer serves the declined class
    Given a service that declines the file routes of scans
    And a consumer upload route for scans added after the service is installed
    When a caller posts to scans
    Then the consumer route answers
    And the service started without error
