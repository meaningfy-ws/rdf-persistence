Feature: An assistant reads a book for its user
  # Derives from: EPIC mcp-surface (DEC-2, DEC-3, DEC-4, DEC-12), rp-mcp-surface.
  # The toy library is served over MCP at https://toy.example/mcp; Ada is its librarian (she reads,
  # modifies and deletes), Omar has no grant. Stage 1 serves the read tool only. Every call goes
  # through the edge, the SDK's app and the toolkit's checks, over an ASGI transport.

  Background:
    Given a library with the book "b1", made by Ada, served over MCP with the agent ceiling "read"

  Scenario: no token
    When a client calls the MCP endpoint without a token
    Then the answer is 401
    And the answer names where the endpoint's metadata is

  Scenario: a token for the HTTP API
    When a client calls the MCP endpoint with a token for the HTTP API
    Then the answer is 401

  Scenario: the configured agent
    When the assistant reads the book "b1" for Ada
    Then the book is read
    And its allowed actions are "read"

  Scenario: an agent the policy does not know
    When the assistant reads the book "b1" for Ada through the agent "stranger"
    Then the tool error is "forbidden" with status 403

  # The read half of the requirement; the listing leaves b1 out before paging is stage 2's step.
  Scenario: hidden from the user
    Given a Prohibition of read on the book "b1" for Ada
    When the assistant reads the book "b1" for Ada
    Then the tool error is "forbidden" with status 403

  Scenario: arguments are checked before any read
    When the assistant reads a book without giving its IRI
    Then the tool error is "bad-query" with status 400
    And the error names "iri"
    And nothing was read from the store

  Scenario: not found
    When the assistant reads the book "b1" for Omar
    Then the tool error is "not-found" with status 404

  # Stage 2: the listing. The library's review workflow lets a book be assigned.
  Scenario: what is pending for me
    Given the book "p1" assigned to Rita, in review
    And the book "p2" assigned to Rita, in review
    And the book "p3" assigned to Rita, in draft
    And the book "p4" assigned to Ada, in review
    When the assistant lists the books assigned to Rita in review for Rita
    Then the page holds "p1, p2"
    And the page total is 2

  Scenario: hidden from the user in a listing
    Given the book "p1" assigned to Rita, in review
    And the book "p2" assigned to Rita, in review
    And a Prohibition of read on the book "p2" for Ada
    When the assistant lists the books in review for Ada
    Then the page holds "p1"
    And the page total is 1

  Scenario: a tenant the user cannot see
    When the assistant lists the books in review for Omar
    Then the tool error is "not-found" with status 404

  # Stage 3: the write group. Ada is the book's editor (she modifies it).
  Scenario: an assistant replaces a book for its editor
    Given writes are switched on and the agent ceiling is "read, modify"
    When the assistant replaces the book "b1" for Ada naming the version it read
    Then the book is read
    And the book's label is "Dune Messiah"

  Scenario: allowed to the user, not to the agent
    Given writes are switched on and the agent ceiling is "read"
    When the assistant replaces the book "b1" for Ada naming the version it read
    Then the tool error is "forbidden" with status 403
    And the book keeps its label

  Scenario: a stale version
    Given writes are switched on and the agent ceiling is "read, modify"
    When the assistant replaces the book "b1" for Ada naming a stale version
    Then the tool error is "conflict" with status 409
    And the book keeps its label

  Scenario: a body that breaks the shapes
    Given writes are switched on and the agent ceiling is "read, modify"
    When the assistant creates a book without its title for Ada
    Then the tool error is "invalid-body" with status 422
    And the error names "prefLabel"
