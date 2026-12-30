Feature: A stored write is not answered as failed when its confirmation cannot be read
  As a client of a service built on the library
  I want a write the store accepted to be answered as stored, or as not known, never as failed
  So that I do not send a create again and end up with two

  # spec: rp-aggregate-store / A commit that cannot be confirmed is not reported as a store fault / a fault at one moment
  Scenario: The store fails once after the write
    Given a service over the fake store with its relay running
    When inside a paused relay the store is told to fail the first read after the next update and a book is replaced
    Then the replacement is answered 200 with a new version and a read of the book shows the new label

  # spec: rp-aggregate-store / A commit that cannot be confirmed is not reported as a store fault / over the HTTP API
  Scenario: The store keeps failing after the write
    Given a service over the fake store with its relay running
    When inside a paused relay the store is told to fail the first two reads after the next update and a book is replaced
    Then the replacement is answered 503 unavailable, a read of the book shows the new label at a new version and, after the block, its activity is relayed
