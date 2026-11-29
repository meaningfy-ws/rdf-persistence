Feature: Behaviour left under the review floors
  The toolkit agrees with itself: the same commit judges a referrer as the store does, a nesting
  tree cannot be broken by two racing saves, and a consumer's refusal classes may share their
  definitions. Spec deltas of floor-behaviour-fixes.

  # rp-service-api, "two registered classes share an equal definition" and its neighbours
  Scenario Outline: A consumer registers two refusal classes that bring a definition named Status
    Given a refusal class "First" whose definitions hold Status as <first>
    And a refusal class "Second" whose definitions hold Status as <second>
    When the service starts
    Then the start-up <outcome>

    Examples:
      | first        | second       | outcome                                         |
      | one of x     | one of x     | succeeds and lists Status once                  |
      | one of x     | one of y     | is refused, naming Status and Second            |

  # rp-service-api, "a name FastAPI uses"
  Scenario: A refusal class takes a name FastAPI already uses
    Given a refusal class named "HTTPValidationError"
    When the service starts
    Then the start-up is refused, naming "HTTPValidationError"

  # rp-reference-collections, "a member-class change races a new holder"
  Scenario: A shelf's member class changes while another save nests it
    Given a shelf S of books that no nesting shelf holds
    And Ada reads S to change its member class to authors
    And Bob reads nesting shelf P to make it hold S
    When Bob saves P first
    And Ada then saves S
    Then Ada's save is refused as a conflict that does not name P
    And S still holds books

  # rp-reference-collections, "a member-class change with no holder"
  Scenario: A shelf no one nests changes its member class
    Given a shelf S of books that no nesting shelf holds
    When Ada saves S with member class authors
    Then S holds authors

  # rp-reference-collections, "a member-class change in the transaction that frees it"
  Scenario: One transaction frees a shelf and changes its member class
    Given a shelf S of books that nesting shelf P holds
    When one transaction saves P without S and then S with member class authors
    Then both saves are stored

  # rp-reverse-references, "an untyped root added in the same commit"
  Scenario Outline: A root added in the commit that removes the author it links to
    Given authors may not be deleted while referred to
    And a stored author A
    When one transaction removes A and adds <root> linking to A
    Then the commit <outcome>

    Examples:
      | root                 | outcome                           |
      | a root with no type  | is applied                        |
      | a book               | is refused as in use, naming A    |
