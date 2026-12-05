@manual
Feature: The adopter's first hour and the restructured docs, checked by hand
  The checks a test cannot make: a reader carrying out a page, the built site, and the run
  against a published release. Each is run by the lead and recorded in the change's evidence.
  Derives from: docs-first-hour proposal.md "How it succeeds" rows 1, 3 and 4; design.md D-1, D-4, D-8, D-14.

  @M1
  Scenario: a cold reader reaches the API over HTTP from the start page
    Given a fresh agent that has only the built pages index.adoc and tutorials/first-api.adoc
    And an empty folder, Python 3.12, uv and the network
    When it carries out the tutorial from the start page's adopter door
    Then a create request and a read request answer over HTTP and the OpenAPI page opens
    And evidence/cold-read.md records every step with no stuck point left

  @M2
  Scenario: a cold reader follows the LinkML-first how-to
    Given a fresh agent that has only the built page howto/linkml-from-diagrams.adoc and the first-api project
    When it edits the model, regenerates and opens the generated diagrams
    Then the diagrams show the edit
    And evidence/cold-read.md records every step with no stuck point left

  @M3
  Scenario Outline: an old URL redirects on the built site
    Given the site built by make build-docs after stage 2
    When the old page <old> is opened
    Then the browser lands on <new>

    Examples:
      | old                                | new                          |
      | user-manual/install.html           | howto/install.html           |
      | user-manual/index.html             | howto/index.html             |
      | tutorials/getting-started.html     | tutorials/first-api.html     |

  @M4
  Scenario: the first release after stage 1 runs the tutorial
    Given a release whose tag the example pins exists on GitHub
    When the lead runs make check-example-release
    Then it passes, and the run is recorded in evidence/acceptance.md
