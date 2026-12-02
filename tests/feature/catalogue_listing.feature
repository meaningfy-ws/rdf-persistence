Feature: Listings go through the Catalogue and answer as they always did
  A client lists the aggregates of a class with filters, a sort and a page; the Catalogue
  changes how the page is read, never what it holds.

  Background:
    Given Ada has a library with five books, three of genre fiction

  # spec scenario: a paged, filtered and sorted listing (rp-catalogue)
  Scenario: A paged, filtered and sorted listing
    When Ada lists the books with "genre=fiction&sort=label&limit=2&offset=1"
    Then the page holds "Dune" and "Ulysses", in that order
    And the total is 3
