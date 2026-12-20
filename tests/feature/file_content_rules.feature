Feature: A consumer's rule reads a stored file when it checks a write
  As a consumer of the toolkit
  I want a rule that reads the file another aggregate keeps
  So that a write is checked against what the file holds

  # spec: rp-file-store / An aggregate validator reads a stored file / a validator checks a write against a stored file
  Scenario: A write naming a column the stored file lacks is refused
    Given a stored CSV file whose header lacks the column isbn
    And a book rule that refuses a write when the header of its scan lacks isbn
    When the book is written
    Then the answer is 422
    And the book is unchanged

  # spec: rp-file-store / An aggregate validator reads a stored file / a validator checks a write against a stored file
  Scenario: A write naming a column the stored file has is accepted
    Given a stored CSV file whose header holds the column isbn
    And a book rule that refuses a write when the header of its scan lacks isbn
    When the book is written
    Then the answer is 200
