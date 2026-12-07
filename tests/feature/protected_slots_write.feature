Feature: Writes keep hidden slots and refuse changes to frozen ones
  A replace by a caller who may not read a slot keeps the stored value of it, a write that names a
  slot the caller may not read or changes one the caller may not modify is refused, and so is the commit
  of a handler that dropped a hidden slot. Rita is a reader who is the editor of the book (she may
  modify it but reads neither `published` nor the chapter notes); Cora is a cataloguer (she reads
  `published` but may not modify it).

  Background:
    Given a library under the slot policy file, where Book.published is for cataloguers
    And the book "b1" published on "2020-01-01", written by the author "a1" and held by the shelf "s1"
    And Rita is the editor of the book "b1"
    And Cora is a cataloguer of the library

  # spec scenario: a replace without the hidden slot keeps it (rp-access)
  Scenario Outline: A replace without a hidden slot keeps it
    When Rita replaces the book "b1" without published through <surface>
    Then the write is accepted
    And the stored book still holds published "2020-01-01" and its notes

    Examples:
      | surface           |
      | REST              |
      | a checked session |

  # spec scenario: a caller without access changes a protected slot (rp-access)
  Scenario Outline: A caller without access changes a protected slot
    When <who> replaces the book "b1" with published "2021-01-01" through <surface>
    Then the write is refused
    And the stored book still holds published "2020-01-01" and its notes

    # Rita names a slot she cannot read; Cora changes one she may not modify (refused at the commit)
    Examples:
      | who  | surface           |
      | Rita | REST              |
      | Rita | a checked session |
      | Cora | REST              |
      | Cora | a checked session |

  # spec scenario: a handler drops a hidden slot (rp-access)
  Scenario: A handler drops a hidden slot
    When a handler for Rita replaces the book "b1" through a unit of work without completing it
    Then the write is refused
    And the stored book still holds published "2020-01-01" and its notes
