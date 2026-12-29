Feature: A file's hooks fill fields from its bytes and learn what a write left behind
  As an application that serves files
  I want my code to fill a file's fields in the upload's own commit, and to be told what a change or a removal left behind
  So that a list of files shows what their content says, and nothing that lost a file goes unnoticed

  # Stage 1

  # spec: rp-file-store / A callback runs after a file commit / an upload calls the callback once
  Scenario: An upload has no earlier state
    Given a service with a callback on a file class
    When a file is uploaded
    Then the callback runs once with the change "upload", the version the answer names and no previous aggregate

  # spec: rp-file-store / A callback runs after a file commit / a change names what it left behind
  Scenario: A change names what it left behind
    Given a service with a callback on a file class and a stored file labelled "first"
    When its bytes are replaced with a document labelled "second" and then its document is changed
    Then the record of the replacement holds a previous aggregate labelled "first" and that of the document change one labelled "second"

  # spec: rp-file-store / A callback runs after a file commit / an earlier aggregate that does not decode
  Scenario: An earlier aggregate that does not decode
    Given a service with a callback on a file class and a stored file whose aggregate does not decode
    When its document is changed
    Then the answer is 200, the callback runs with no previous aggregate and a warning is logged

  # spec: rp-file-store / A callback runs after a file commit / a removal calls no after_commit callback
  Scenario: A removal calls no after_commit callback
    Given a service with an after_commit callback on a file class and a stored file
    When the file is deleted
    Then the callback does not run

  # spec: rp-file-store / A callback runs after a file is removed / a removal calls its callback
  Scenario: A removal calls its callback
    Given a service with an after_removal callback on a file class and a stored file
    When the file is deleted over the HTTP API
    Then the answer is 204 and the callback runs once with the change "remove", the version the file had and the removed aggregate

  # spec: rp-file-store / A callback runs after a file is removed / a removal over GraphQL
  Scenario: A removal over GraphQL
    Given a service with an after_removal callback on a file class, deletes switched on, and a stored file
    When the file is deleted over GraphQL
    Then the callback runs once with the change "remove"

  # spec: rp-file-store / A callback runs after a file is removed / a refused removal calls nothing
  Scenario: A refused removal calls nothing
    Given a service with an after_removal callback on a file class and a stored file
    When a delete names a stale version
    Then the answer is 409 and no callback runs

  # spec: rp-file-store / A callback runs after a file is removed / a failing removal callback does not change the answer
  Scenario: A failing removal callback does not change the answer
    Given a service with an after_removal callback that raises and a second one
    When a file is deleted
    Then the answer is 204, a warning is logged and the second callback runs

  # spec: rp-file-store / A callback runs after a file is removed / a key that is no file class
  Scenario: A removal callback for a class that is no file class
    When a service is installed with after_removal keyed by a class that is not a file class
    Then the start-up fails naming the key

  # Stage 2

  # spec: rp-file-store / A fill hook fills a file's slots from its bytes / an upload fills the slots in its one commit
  Scenario: An upload fills the slots in its one commit
    Given a file class that loads its bytes as a graph and names its label and description as filled, with a fill hook
    When a Turtle file of two statements is uploaded with a document that names neither slot
    Then the answer is 201 with both slots filled, and a read answers the same document at the same version

  # spec: rp-file-store / A document does not set a filled slot / a document that names a filled slot
  Scenario Outline: A document that names a filled slot is refused
    Given the same class and a stored file of it
    When <write> sends a document that names the label
    Then the answer is 422 naming the slot and nothing is stored or changed

    Examples:
      | write                      |
      | an upload                  |
      | a replacement of the bytes |
      | a document-only change     |

  # spec: rp-file-store / A fill hook fills a file's slots from its bytes / a replacement fills the slots again
  Scenario: A replacement fills the slots again
    Given the same class and a stored file of it
    When its bytes are replaced with a file of three statements
    Then the filled slots hold the hook's answer for the new bytes at the version the answer names

  # spec: rp-file-store / A document does not set a filled slot / a document-only change keeps the filled slots
  Scenario: A document-only change keeps the filled slots
    Given the same class and a stored file of it
    When its document is changed
    Then the filled slots hold what they held and the fill hook has not run

  # spec: rp-file-store / A fill hook that fails stores nothing / a hook that refuses
  Scenario: A hook that refuses
    Given the same class with a fill hook that refuses
    When a file is uploaded
    Then the answer is 422 and neither a blob nor an aggregate is stored

  # spec: rp-file-store / A fill hook that fails stores nothing / a hook that crashes or answers another slot
  Scenario: A hook that crashes or answers another slot
    Given the same class with a fill hook that crashes, or answers a slot that is not filled
    When a file is uploaded
    Then the answer is 500 and neither a blob nor an aggregate is stored

  # spec: rp-file-store / A fill hook that fails stores nothing / a required filled slot left out
  Scenario: A required filled slot left out
    Given the same class with a fill hook whose answer leaves out the label
    When a file is uploaded
    Then the answer is 422 and neither a blob nor an aggregate is stored

  # spec: rp-file-store / A fill hook that fails stores nothing / a failed fill on a replacement
  Scenario: A failed fill on a replacement
    Given the same class, a stored file of it and a fill hook that now refuses
    When its bytes are replaced
    Then the answer is 422 and a read shows the earlier values, digest and version

  # spec: rp-file-store / Filled slots and fill hooks are checked at start-up / filled slots with no hook
  Scenario: Filled slots with no hook
    When a service is installed for a schema whose served file class names filled slots, with no fill hook for it
    Then the start-up fails naming the class and the slots

  # spec: rp-file-store / Filled slots and fill hooks are checked at start-up / a hook for a class that names no filled slot
  Scenario: A hook for a class that names no filled slot
    When a service is installed with a fill hook for a class that names no filled slot
    Then the start-up fails naming the key

  # spec: rp-file-store / Filled slots and fill hooks are checked at start-up / a filled slot the service sets
  Scenario: A filled slot the service sets
    When a service is installed for a schema whose served file class names sha256 as filled
    Then the start-up fails naming the class and the slot

  # spec: rp-file-store / A fill hook fills a file's slots from its bytes / a class with no filled slot behaves as before
  Scenario: A class with no filled slot behaves as before
    Given a file class that names no filled slot and no fill hook
    When a file is uploaded with a document that sets its label
    Then the label is stored as sent

  # spec: rp-graphql-surface / GraphQL serves a file's document / a filled slot is not in the update
  Scenario: A filled slot is not in GraphQL's update
    Given a file class that names its description as filled and a stored file of it
    When a librarian updates its label over GraphQL
    Then the update's input has no field for the description, and the answer holds the new label and the stored description

  # spec: rp-graphql-surface / GraphQL serves a file's document / a file class with only filled slots
  Scenario: A file class with only filled slots has no GraphQL update
    Given a file class whose every slot a client could send is filled
    When the GraphQL schema is built
    Then it has the class's delete and no update for it

  # spec: rp-generation / A file class names the slots its fill hook fills / on a file class
  Scenario: The generator accepts filled slots on a file class
    Given a schema whose file class names its label as filled
    When the generator runs
    Then it reports no problem, the class's component declares the label read-only and its shape carries the read-only hint

  # spec: rp-generation / A file class names the slots its fill hook fills / the file key cannot be filled
  Scenario: The file key cannot be filled
    Given a schema whose file class names its file key as filled
    When the generator runs
    Then it fails naming the class and the value

  # spec: rp-generation / A file class names the slots its fill hook fills / a client-written class keeps its component
  Scenario: A client-written class keeps its component
    Given a schema whose client-written class names its label as derived
    When the generator runs
    Then the class's component does not declare the label read-only
