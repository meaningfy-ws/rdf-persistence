Feature: An administrator dumps a tenant and restores it as a new one
  As an operator of the service
  I want to move a tenant's content over REST, and only when the deployment allows it
  So that no application route is needed for the work the toolkit already does

  # spec: rp-service-api / The router dumps and restores a tenant / an administrator moves a tenant's content into a new tenant
  Scenario: an administrator moves a tenant's content into a new tenant
    Given a tenant t1 with a book and a stored file
    And the settings name the restorer role "restorer"
    When ada, who holds the global role "restorer", gets t1's dump and posts it to restore
    Then the answers are 200 and 201
    And the new tenant holds t1's book and file content under a new IRI

  # spec: rp-service-api / The router dumps and restores a tenant / a caller without the restorer role may not restore
  Scenario: a caller without the restorer role may not restore
    Given a tenant t1 with a book and a stored file
    And the settings name the restorer role "restorer"
    When ada, who holds no global role "restorer", posts t1's dump to restore
    Then the answer is 403
    And no tenant is created

  # spec: rp-service-api / The router dumps and restores a tenant / restore is closed by default
  Scenario: restore is closed by default
    Given a tenant t1 with a book and a stored file
    And the settings name no restorer role
    When ada, who holds the global role "restorer", posts t1's dump to restore
    Then the answer is 403
    And no tenant is created

  # spec: rp-service-api / The router dumps and restores a tenant / a modifier may not dump
  Scenario: a modifier may not dump
    Given a tenant t1 with a book and a stored file
    And mia may modify t1 but not administer it
    When mia gets t1's dump
    Then the answer is 403
