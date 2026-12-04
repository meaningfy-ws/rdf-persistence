Feature: Creating a tenant is closed until the consumer names who may
  # Derives from: EPIC safe-defaults-and-green-nightly (DEC-1, DEC-2, DEC-3; D-1), rp-access.
  # The toy service's settings are changed per scenario; its own default opens creation with `*`.

  Scenario: nobody creates a tenant by default
    Given a service whose settings leave tenant_creator_roles empty
    When a verified caller with the global roles "founder" creates a library
    Then the answer is 403 with no detail
    And no database, bucket or access record was made

  Scenario: a caller with a creator role
    Given a service whose tenant_creator_roles is "founder"
    When a verified caller with the global roles "founder" creates a library
    Then the library is created
    And the caller holds the creator role in it

  Scenario: a caller without a creator role
    Given a service whose tenant_creator_roles is "founder"
    When a verified caller with the global roles "app-editor" creates a library
    Then the answer is 403 with no detail
    And no database, bucket or access record was made

  Scenario: creation opened on purpose
    Given a service whose tenant_creator_roles is "*"
    When a verified caller with no global role creates a library
    Then the library is created

  Scenario: a restore route uses the same rule
    Given a service whose tenant_creator_roles is "founder"
    And a consumer route that checks the caller with the kit before restoring
    When a verified caller with the global roles "app-editor" calls that route
    Then the answer is 403 with no detail
    And the restore was not called
