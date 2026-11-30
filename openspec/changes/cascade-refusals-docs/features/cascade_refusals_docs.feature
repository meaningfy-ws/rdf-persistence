Feature: the collections how-to answers what a cascade refuses, in which order, and what it deletes
  The automated scenarios of this change are the spec's (rp-reference-collections, the cascade
  requirement), proven by T1 and T2 of design.md. The page itself is proven by a cold reader.

  @manual
  Scenario: a cold reader answers the issue's question from the page alone
    Given the source of docs/modules/ROOT/pages/howto/reference-collections.adoc and nothing else
    When a fresh reader answers questions Q0 to Q6 of tasks.md task 1.5 in writing
    Then every answer equals the answer key of design.md D-1 to D-4
    And no answer is hedged or drawn from outside the page
