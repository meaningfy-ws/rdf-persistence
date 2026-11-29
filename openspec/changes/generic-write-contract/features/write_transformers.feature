# Not yet signed off: awaiting the developer (evidence/signoff.md, tasks.md 0.12).
# Task 2.7 copies these scenarios verbatim to tests/feature/write_transformers.feature, with their steps.
# Each scenario names its requirement: rp-service-api / A consumer derives slots on the generic
# writes, or / Plain JSON by default, RDF serialisations on request.

Feature: The service fills a field the client does not send
  The library names each book after its ISBN and its author. The client never sends that name;
  the service derives it on every create and replace, through the generic routes and in a batch.

  Background:
    Given the service derives a book's label from its ISBN and its author's label
    And Ada has a library with the author "Frank Herbert"

  # spec scenarios: a required slot the client does not send; the transformer overwrites the client's value
  Scenario Outline: A new book gets its derived name
    When Ada adds a book with ISBN "0441013597" by "Frank Herbert" <label>
    Then the book is stored with the label "0441013597 by Frank Herbert"

    Examples:
      | label                      |
      | and no label               |
      | and the label "My copy"    |

  # spec scenario: a replace gets the stored aggregate
  Scenario: A changed author renames the book
    Given Ada has the author "Brian Herbert"
    And the book with ISBN "0441013597" by "Frank Herbert"
    When Ada replaces the book with "Brian Herbert" as its author
    Then the book is stored with the label "0441013597 by Brian Herbert"

  # spec scenario: in a batch
  Scenario: Two books added together are each named
    When Ada adds together two books by "Frank Herbert", with ISBNs "1" and "2" and no labels
    Then the books are stored with the labels "1 by Frank Herbert" and "2 by Frank Herbert"

  # spec scenario: an author the writer may not read
  Scenario: An author the writer may not read names nothing
    Given Bob may add books but may not read the author "Frank Herbert"
    When Bob adds a book with ISBN "0441013597" by "Frank Herbert" and no label
    Then the answer is an invalid body
    And no book is stored

  # spec scenario: a transformer refuses
  Scenario: The rule refuses a book
    Given the service refuses a book without an author, saying "no author"
    When Ada adds a book with ISBN "0441013597" and no author
    Then the answer is an invalid body saying "no author"
    And no book is stored

  # spec scenario: a transformed class takes plain JSON only
  Scenario: A book in JSON-LD is refused
    When Ada adds a book by "Frank Herbert" written as JSON-LD
    Then the answer is an unsupported media type
    And no book is stored
