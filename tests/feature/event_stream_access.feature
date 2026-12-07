Feature: A follower of a tenant's events hears only what it may read
  As a reader following a tenant's events
  I want deletes and revoked grants to respect my access
  So that the stream never discloses what I may not see

  # Server-sent events respect access

  # spec: rp-events / a delete the follower may see
  Scenario: A delete the follower may see
    Given a reader following the tenant's events
    When an editor deletes a book the reader may read
    Then the reader receives the delete with the book's IRI and none of its title or other values

  # spec: rp-events / a delete the follower may not see
  Scenario: A delete the follower may not see
    Given a reader with a Prohibition of read on one book, following the tenant's events
    When an editor deletes that book
    Then the reader receives no event of it

  # spec: rp-events / a revoked grant
  Scenario: A revoked grant
    Given a reader following the tenant's events, and access_ttl_seconds of 1
    When a book is replaced, then its grant is removed and, 2 seconds later, a book is replaced again
    Then the reader receives the first replace and no event of the second
