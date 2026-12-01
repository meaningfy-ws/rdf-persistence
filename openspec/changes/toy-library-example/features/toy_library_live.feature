# Derives from: toy-library-example (proposal.md DEC-8; design.md Tests M1).
# Run by a person once at delivery; the run is recorded in evidence/acceptance.md.

@manual
Feature: The toy library served live, as step 7 of the tutorial shows
  The live server is what a reader tries by hand. It is not run on every pull request; the
  in-process run and the token across processes are.

  Background:
    Given a fresh clone of the repository with the example's dependencies installed
    And no key file in the example

  Scenario: A token from the signing script is accepted by the live server
    Given the example's server is started from the example's folder
    And Ada's token is signed with the example's signing script in a second terminal
    When Ada creates a library with that token
    Then the server answers 201 with the library's location
    And the server printed no token

  Scenario: The key outlives a restart, the data does not
    Given Ada has a token and has created a library on the live server
    When the server is stopped and started again
    And Ada lists the libraries with the same token
    Then the server answers 200 with no library

  Scenario: A call without a token
    Given the example's server is started
    When a library is created without a token
    Then the server answers 401
