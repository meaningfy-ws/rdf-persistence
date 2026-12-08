# Acceptance demo of the EPIC react-layer (epic-delivery, appetite LARGE: the demo is mandatory). The
# developer replays the six UI journeys of tests/integration/ui (s1 to s6) in a visible, slowed-down
# browser, then accepts or lists what is missing. Decided by the owner, 2026-12-08.
# No step definitions: a person runs it.
# Record each run in the change's evidence/acceptance.md (step, story, pass or fail, date, environment).
#
# Setup: install the browsers once (make ui-browsers) and build the web app (make build-web). Then run
# each journey headed and slowed, one file at a time, with the headed and slow-motion options of the UI
# lane (uv run pytest tests/integration/ui/test_s<n>_*.py --headed --slowmo 800). The app runs only
# inside the lane's fixtures, over the toy library's fakes, with a new tenant for each scenario; the
# journeys sign the users in by token, since a sign-in screen is out of scope.
#
# Not shown, and why (each is proved elsewhere):
# - S7, the assistant over MCP: waits for B8; no screen.
# - S8, regenerate, migrate and the page picks up the field: generator and migration tests, and the
#   component test of a field added; a journey over a second model version is a todo of tasks.md.
# - The spec scenarios a field added to the model, two terms for one property, an edit keeps what the
#   form does not show and a field rendered by the application: component tests.
# - The save outline's answers 412, 422 and 403: component tests; only the 409 answer is in the app (step 8).
# - A consumer that does not ask: a generator test; nothing to show in a browser.
# - Sign-in, the discussion's anchor and audience, words in text, the delete event's cut, provenance,
#   audit, dump and restore: other backlog items (B5, B6, B7, B9, B12, B13) and the end-to-end tests.
# - A filtered second page: paging and the genre filter are in no journey; step 15 shows the label filter only.

@manual
Feature: Acceptance demo: one model gives the library its screens, its review and its history
  The developer watches the six UI journeys in a visible browser and sees that the screens, the
  forms, the review of a book, the live page and the history all follow from the model.

  Background:
    Given the web app is built and the UI journeys run in a visible browser, slowed down
    And a library for Ghent has the librarian, two reviewers, A and B, and an administrator

  # S1 (spec scenario: the toy's book)
  Scenario: The navigation lists the registered classes
    When the librarian opens the app
    Then the navigation lists the registered classes
    And the page is accessible

  # S1
  Scenario: Each registered class has a list
    When the librarian opens each class from the navigation
    Then each list shows its heading and "Nothing here yet."
    And the page is accessible

  # S1 (spec scenario: the toy's book)
  Scenario: A book is created with a sequel picked by typing
    Given a book "Dune Messiah"
    When the librarian creates the book "Dune" of genre fiction with the sequel picked by typing "Dun"
    Then the detail of "Dune" shows fiction and the sequel as a button
    And the page is accessible

  # S1
  Scenario: A book is edited and deleted
    Given a book "Dune"
    When the librarian edits the genre of "Dune" to poetry
    Then the detail shows poetry
    When the librarian deletes the book
    Then the list of books no longer has "Dune"

  # S1 (spec scenario: a referenced author is deleted)
  Scenario: An author two books name is not deleted
    Given the author "Herbert" wrote the books "Dune" and "Emma"
    When the librarian deletes the author "Herbert"
    Then the dialog lists the two books, each a button that opens its detail

  # S2 (the librarian puts a book through review, the upload part)
  Scenario: A scan of a new book is uploaded
    When the librarian creates the book "Dune" and uploads "scan.pdf" of 256 bytes as a scan of it
    Then the detail of the scan names the book and offers its content
    And the page is accessible

  # S2 (spec scenario: a required value is missing)
  Scenario: A book with no label is refused
    When the librarian creates a book with no label
    Then the form says "Label is required" and the librarian stays on it
    And nothing is sent

  # S2 (spec scenario: the save outline, the 409 answer only)
  Scenario: Two pages edit one book
    Given a book "Dune"
    When two pages open the edit form of "Dune" and each saves a genre in turn
    Then the second page shows "This was changed since you opened it."

  # S3 (spec scenario: a librarian puts a book through review, the comment part)
  Scenario: A reviewer comments and the librarian replies
    Given a book "Dune" assigned to reviewer A
    When reviewer A comments "Is the genre right?"
    And the librarian replies "Yes, it is fiction." to "Is the genre right?"
    Then reviewer A sees "Is the genre right?" followed by "Yes, it is fiction."
    And the page is accessible

  # S4 (spec scenario: a librarian puts a book through review, the move part)
  Scenario: The librarian assigns a reviewer and moves the book to review
    Given a book "Dune"
    When the librarian assigns reviewer A on the Assignees page
    And the librarian moves the book to in_review
    Then the detail shows in_review
    And the page is accessible

  # S4 (spec scenario: an assigned and an unassigned reviewer; a reader opens a book, observed only)
  Scenario: Only the assigned reviewer has a move
    Given a book "Dune" assigned to reviewer A and in review
    When reviewer A opens the book
    And reviewer B opens the book
    Then reviewer A has the moves "Move to accepted" and "Move to draft"
    And reviewer B has no move
    And reviewer B is offered no edit and no delete, as a thing to look at, not one the journey checks

  # S4 (spec scenario: a librarian puts a book through review, the decision part)
  Scenario: The assigned reviewer accepts the book
    Given a book "Dune" assigned to reviewer A and in review
    When reviewer A opens the book
    And reviewer A moves the book to accepted
    Then the detail shows accepted and no move
    And the page is accessible

  # S5 (spec scenario: a librarian puts a book through review, the live part)
  Scenario: The reviewer accepts a book the librarian has open
    Given a book "Dune" assigned to the reviewer
    And the librarian has the book open
    And the librarian moves the book to review with "please review"
    And the reviewer has the book open
    When the reviewer accepts the book with "fine"
    Then the librarian's page shows the book accepted without a reload
    And the page is accessible

  # S6 (spec scenario: a librarian puts a book through review, the history part)
  Scenario: The history lists both moves, oldest first
    Given a book "Dune" assigned to the reviewer
    And the librarian moved the book to review with "please review"
    And the reviewer accepted the book with "fine"
    When the librarian opens the book
    Then the history lists "please review" and then "fine"
    And the page is accessible

  # S5, search (spec scenario: a filtered second page, partly: the label filter only)
  Scenario: Books are found by a word of their label
    Given the books "Sunrise", "Dune" and "Emma"
    When the librarian filters the books with the label containing "un"
    Then the list holds "Sunrise" and "Dune" only
    And the page is accessible

  # S6, export
  Scenario: An administrator exports the library
    Given a book "Dune"
    When the administrator exports the library
    Then a download named after the library arrives and is not empty

  # spec scenario: the ledger is complete (S1 to S8)
  Scenario: The story ledger is complete
    When the lead opens the change's evidence/story-ledger.md and walks its summary
    Then every step has a status
    And no step served is left unproved

  # DEC-9 and DEC-11: the bespoke code and the friction are recorded
  Scenario: The bespoke code and the friction are shown
    When the lead shows the change's evidence/app-share.md and evidence/friction.md
    Then the bespoke page lines are counted by story, 188 in all, with 11 lines of wiring
