Feature: A session opened without the kit enforces what the kit enforces
  # Derives from: EPIC safe-defaults-and-green-nightly (DEC-4, DEC-5, D-2, LD-1).
  # Spec: rp-aggregate-store "the kit and the factory agree".

  Scenario Outline: A session <way> refuses a duplicate key and a referenced removal
    Given a tenant of the toy service
    When a session is opened <way>
    Then a second book with the same ISBN is refused with a key conflict and is not stored
    And the removal of an author a book refers to is refused as in use and the author stays

    Examples:
      | way                      |
      | through the service kit  |
      | with open_schema_session |
