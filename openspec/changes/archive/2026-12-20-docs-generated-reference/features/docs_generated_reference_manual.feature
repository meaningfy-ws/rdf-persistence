@manual
Feature: The generated reference and the docs for agents, checked by hand
  The checks a test cannot make: an agent finding its way from llms.txt, and the facts of the
  hand-written tables surviving their replacement. Each is run by the lead and recorded in the
  change's evidence.
  Derives from: docs-generated-reference proposal.md "How it succeeds" rows 1 and 5; design.md D-4, D-7, D-8.

  @M1
  Scenario Outline: an adopter's agent answers from the docs of its release
    Given a fresh agent that has only the URL of llms.txt at the stage branch's head commit
    And it is told the installed release is the one in VERSION
    When it is asked "<question>"
    Then it answers "<answer>"
    And it names the page "<page>" as its source, read at that commit
    And evidence/agent-read.md records its path from llms.txt to the answer

    Examples:
      | question                                                   | answer                                   | page                         |
      | How long does the token verifier keep the provider's keys?  | 600 seconds, ttl_seconds of JwksSettings | reference/settings.adoc      |
      | What does a client need to list who refers to an aggregate? | read on the aggregate                    | reference/http-api.adoc      |
      | What may my code import from the toolkit?                   | only the names of rdf_persistence.__all__ | for-agents.adoc              |

  @M2
  Scenario Outline: no fact of a replaced table is lost
    Given the hand-written table <table> as it was at the stage's base commit
    When the checker compares each of its rows with the generated table that replaced it
    Then every name, default, bound, option and permission of the old row is in the new table or in the page's prose
    And evidence/docs-owed.md records one line per row

    Examples:
      | table                                        |
      | reference/rp-uml2linkml.adoc options          |
      | howto/generate.adoc [tool.rp-generate] keys   |
      | reference/settings.adoc groups and defaults   |
      | reference/settings.adoc IRI policy fields     |
      | reference/http-api.adoc routes                |
