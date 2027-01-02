# The generation scenarios of the change's features/write_bodies.feature (generic-api-client-types),
# signed off by the owner on 2026-12-01; the served scenarios stay in tests/feature/write_bodies.feature.
# Requirements: rp-generation / A class names the slots its writes derive.

Feature: The generated write forms ask only what the client sends
  A client typed from the published contract sends neither the identifier the service mints nor a
  slot the service derives, and its body is accepted.

  # rp-generation scenario: a derived label (proven on the generated forms, design.md T7; that such
  # a body is then stored is rp-service-api "a required slot the client does not send")
  Scenario: A derived label is not asked
    Given a library schema whose books derive their label
    When the schema is generated
    Then the book's write form requires neither the identifier nor the label
    And a book body with neither is valid against the book's write form
    And the book itself still requires both

  # rp-generation scenario: a derived slot that is no slot of the class. Scan is a file class, which
  # may carry the annotation (file-hooks D-5), but not for its internal file key
  Scenario Outline: A derived-slot annotation that cannot hold fails generation
    Given a library schema whose <class> carries rp_derived "<value>"
    When the schema is generated
    Then generation fails with a problem naming <class>

    Examples:
      | class | value        |
      | Book  | lable        |
      | Book  | id           |
      | Book  | label  isbn  |
      | Scan  | file_key     |

  # rp-generation scenario: on a service-written root
  Scenario: A derived slot on a service-written root that is no file class fails generation
    Given a library schema whose service-written Book carries rp_derived "label"
    When the schema is generated
    Then generation fails with a problem naming Book
