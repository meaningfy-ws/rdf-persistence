Feature: Protected slots are hidden on every read
  A caller who may not read a slot is shown no value of it on any read path, over REST or through a
  checked session, and may not filter or sort by it. Each scenario runs on both surfaces.

  # spec scenario: a reader cannot see a protected slot (rp-access), over every read path (RISK-3)
  Scenario Outline: A reader's answer holds no value of a protected slot
    Given a library under the slot policy file, where Book.published is for cataloguers
    And the book "b1" published on "2020-01-01", written by the author "a1" and held by the shelf "s1"
    When Rita reads <path> through <surface>
    Then the answer holds no published value of the book "b1"

    # Only the book (JSON, JSON-LD, Turtle), the listing and the summaries can carry `published`, so
    # they are the positive controls. The lookup, the referrers and the members rows cannot carry it:
    # for those three the scenario is a no-leak check, not a positive control.
    Examples:
      | path                  | surface           |
      | the book as JSON      | REST              |
      | the book as JSON-LD   | REST              |
      | the book as Turtle    | REST              |
      | the full listing      | REST              |
      | the summaries         | REST              |
      | the lookup            | REST              |
      | the author's referrers | REST             |
      | the shelf's members   | REST              |
      | the book as JSON      | a checked session |
      | the book as JSON-LD   | a checked session |
      | the book as Turtle    | a checked session |
      | the full listing      | a checked session |
      | the summaries         | a checked session |
      | the lookup            | a checked session |
      | the author's referrers | a checked session |
      | the shelf's members   | a checked session |

  # the same rule, the other way: a librarian is shown it, so the reader's case proves something
  Scenario Outline: A librarian is shown the protected slot
    Given a library under the slot policy file, where Book.published is for cataloguers
    And the book "b1" published on "2020-01-01", written by the author "a1" and held by the shelf "s1"
    When Ada reads <path> through <surface>
    Then the answer holds the published value of the book "b1"

    Examples:
      | path                | surface           |
      | the book as JSON    | REST              |
      | the book as JSON-LD | REST              |
      | the book as Turtle  | REST              |
      | the full listing    | REST              |
      | the summaries       | REST              |
      | the book as JSON    | a checked session |
      | the book as JSON-LD | a checked session |
      | the book as Turtle  | a checked session |
      | the full listing    | a checked session |
      | the summaries       | a checked session |

  # spec scenario: a hidden slot takes its owned parts with it (rp-access)
  Scenario Outline: A hidden slot takes its owned parts with it
    Given a library under the slot policy file, where Book.published is for cataloguers
    And the book "b1" published on "2020-01-01", written by the author "a1" and held by the shelf "s1"
    When <who> reads the book as Turtle through <surface>
    Then the answer holds <notes> about notes

    Examples:
      | who  | surface           | notes   |
      | Rita | REST              | nothing |
      | Ada  | REST              | some    |
      | Rita | a checked session | nothing |
      | Ada  | a checked session | some    |

  # spec scenario: a filter would reveal a protected value (rp-access)
  Scenario Outline: A filter or a sort on a protected slot is refused
    Given a library under the slot policy file, where Book.published is for cataloguers
    And the book "b1" published on "2020-01-01", written by the author "a1" and held by the shelf "s1"
    When <who> lists the books <asked> through <surface>
    Then the listing is <outcome>

    Examples:
      | who  | asked                      | surface           | outcome  |
      | Rita | filtered on published      | REST              | refused  |
      | Rita | sorted by published        | REST              | refused  |
      | Rita | sorted by label            | REST              | answered |
      | Ada  | filtered on published      | REST              | answered |
      | Rita | filtered on published      | a checked session | refused  |
      | Rita | sorted by published        | a checked session | refused  |
      | Rita | sorted by label            | a checked session | answered |
      | Ada  | filtered on published      | a checked session | answered |

  # spec scenario: a referrer through a protected slot (rp-access)
  Scenario Outline: A referrer through a protected slot is not listed
    Given a library under the slot policy file, where Book.written_by is for cataloguers
    And the book "b1" published on "2020-01-01", written by the author "a1" and held by the shelf "s1"
    When <who> reads the author's referrers through <surface>
    Then the book "b1" is <listed> among them

    Examples:
      | who  | surface           | listed     |
      | Rita | REST              | not listed |
      | Ada  | REST              | listed     |
      | Rita | a checked session | not listed |
      | Ada  | a checked session | listed     |
