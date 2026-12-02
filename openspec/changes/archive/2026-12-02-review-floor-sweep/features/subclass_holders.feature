# Amendment (Q-13 b), owner's answers of 2026-12-01: the referrers' address and the nesting check
# use the same most-specific rule as the collections route. Proven over HTTP on the extended toy.
# Requirements: rp-service-api / A referrer says where to read it;
#               rp-reference-collections / A collection may nest collections of its own kind.
# The two-type case (a collection stored as Shelf and StudyShelf) is a unit test (T15b).

Feature: A special kind of shelf is read, followed and nested as its own kind
  A client follows a referrer to where it is served, and a nesting shelf holds only shelves of its
  own kind, also when that kind is a special case of a shelf.

  Background:
    Given Ada has a library with the book "b1"

  # spec scenario: a referrer of a subclass with no path of its own
  Scenario Outline: A referring shelf says where to read it
    Given a <kind> "h1" names the book "b1"
    When Ada lists the referrers of the book "b1"
    Then "h1" is listed as a <class> read at <path>
    And reading "h1" there returns it

    Examples:
      | kind          | class        | path          |
      | special shelf | SpecialShelf | shelves       |
      | study shelf   | StudyShelf   | study-shelves |

  # spec scenario: a nesting subclass collection holds its own kind only
  Scenario Outline: A nesting special shelf holds special shelves only
    Given a <member kind> "m1" of books
    When Ada saves a nesting special shelf of books holding "m1"
    Then the save is <outcome>

    Examples:
      | member kind   | outcome                                     |
      | special shelf | accepted                                    |
      | shelf         | refused as a member of the wrong class      |
      | study shelf   | refused as a member of the wrong class      |
