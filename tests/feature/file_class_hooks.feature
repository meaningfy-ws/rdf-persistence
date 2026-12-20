Feature: A consumer checks the files of a class before they are stored
  As a consumer of the toolkit
  I want a rule that sees the bytes of an upload
  So that a file the application cannot use is refused before anything is stored

  # spec: rp-file-store / A file validator sees the bytes before they are stored / a validator refuses the bytes
  Scenario: A validator refuses the bytes
    Given a service whose catalogue file validator refuses an empty file
    When an empty catalogue file is uploaded
    Then the answer is 422
    And neither a blob nor an aggregate is stored

  # spec: rp-file-store / A file validator sees the bytes before they are stored / a validator that crashes
  Scenario: A validator that crashes
    Given a service whose catalogue file validator raises KeyError
    When a catalogue file is uploaded
    Then the answer is 500
    And neither a blob nor an aggregate is stored

  # spec: rp-file-store / A file validator sees the bytes before they are stored / an unknown key
  Scenario: A key that is no file class
    When a service is installed with a validator keyed by Book
    Then the install stops with a ValueError naming Book
