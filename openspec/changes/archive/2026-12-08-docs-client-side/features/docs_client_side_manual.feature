@manual
Feature: The client-side pages, checked by hand
  The checks a test cannot make: a reader carrying out the React tutorial, and the explanation's
  table read against the generator. Each is run by the lead and recorded in evidence/cold-read.md.
  Derives from: docs-client-side proposal.md "How it succeeds" rows 2 and 3; design.md D-5, D-6.

  @M1
  Scenario: a cold reader goes from the first API to a React page
    Given a fresh agent that has only the built pages tutorials/first-api.adoc and tutorials/first-react-app.adoc
    And the first-api project serving on port 8000, Node 22 and npm
    When it carries out tutorials/first-react-app.adoc
    Then the browser page lists the books of one library
    And a book added on the page appears in the list after a reload
    And evidence/cold-read.md records every step with no stuck point left

  @M2
  Scenario: the explanation names every generated artefact
    Given the page architecture/generate-and-configure.adoc
    And the steps of rdf_persistence_generation/steps.py and the rp-openapi script on develop
    When the checker lists each file a step writes
    Then each file has one row, with its side, its form and an xref to the page that says how to change it
