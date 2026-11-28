Feature: A consumer composes the service kit without workarounds
  # Derives from: EPIC kit-api-gaps (DEC-1, DEC-2, DEC-4); issues #410, #414, #477.
  # Specs: rp-identity "A kit may be built without an identity",
  #        rp-service-api "A consumer authorises a further aggregate by IRI",
  #        rp-workflow "A service takes workflows already loaded".

  Scenario: a worker kit commits as a member
    Given a kit built without an identity
    And a member of a tenant
    When a unit of work commits a new book in the tenant as that member
    Then the book is stored

  Scenario: an identity operation on a kit without one
    Given a kit built without an identity
    When the consumer lists the accounts through the kit
    Then the kit refuses, naming the missing identity and the operation

  Scenario Outline: authorise a further aggregate of the tenant
    Given a member holding an authorisation on <first>
    And another book of the tenant on which the member <rule>
    When the consumer authorises reading that book under the same authorisation
    Then the answer is <answer>

    Examples:
      | first           | rule                       | answer                                  |
      | the tenant      | may read                   | an authorisation whose target is the book |
      | a batch of books| may read                   | an authorisation whose target is the book |
      | the tenant      | is prohibited from reading | forbidden                               |
      | the tenant      | has no grant and no role   | not found                               |

  Scenario: an aggregate of another tenant is not found
    Given a member holding an authorisation on one tenant
    When the consumer authorises reading a book of another tenant
    Then the answer is not found

  Scenario: a rule and the kit share one set of workflows
    Given the workflows loaded once from the service's files
    And a rule that refuses the edit of a book in state "in_review", holding the review workflow
    When the service is built with those workflows
    And a librarian moves a book from "draft" to "in_review"
    And the writer edits the book
    Then the edit is refused by the rule

  Scenario: workflows loaded for another schema stop the service
    Given workflows loaded over a schema in which books follow no workflow
    When the service is built with them
    Then building it fails, naming the book class
