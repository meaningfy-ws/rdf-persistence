Feature: A librarian keeps scanned files over REST
  As a client of the service
  I want to upload a scan with its metadata and read its bytes back
  So that no application route is needed to store a file the toolkit already keeps

  # spec: rp-service-api / The router serves a file's content / a scan is uploaded and read back
  Scenario: A scan is uploaded and read back
    Given a book b1 in a tenant
    When the librarian posts a 120 kB PDF scan of b1
    Then the answer is 201
    And the scan's byte size is 122880 and its digest is the PDF's
    And the scan's content is the same bytes as application/pdf, not to be sniffed

  # spec: rp-service-api / The router serves a file's content / a file route on an aggregate of another class
  Scenario: A file route on an aggregate of another class
    Given a book b1 in a tenant
    When the librarian deletes b1 through the scans route with b1's ETag
    Then the answer is 404
    And b1 is unchanged

  # spec: rp-service-api / The router serves a file's content / a file over the limit is refused
  Scenario: A file over the limit is refused
    Given a book b1 in a tenant that takes files of at most 1000 bytes
    When the librarian posts a scan of b1 of 1001 bytes
    Then the answer is 413
    And no scan and no blob is stored

  # spec: rp-service-api / The router serves a file's content / the client may not set the digest
  Scenario: The client may not set the digest
    Given a book b1 in a tenant
    When the librarian posts a scan of b1 whose document holds a sha256
    Then the answer is 422 naming sha256
    And no scan and no blob is stored

  # spec: rp-service-api / A file's document is changed without its bytes / the title of a scan is changed
  Scenario: The title of a scan is changed
    Given a book b1 in a tenant
    And a scan of b1 is stored
    When the librarian puts the scan's document with a new title and its ETag
    Then the answer is 200
    And the scan has the new title, with its digest and its content unchanged
