# Traces: specs/rp-prefix-registry/spec.md and specs/rp-service-api/spec.md (tenant-prefix-registry);
# issue #653 items 1 to 7 and its acceptance. Design: design.md#error-matrix (E1 to E8).
Feature: A tenant's prefix declarations
  A tenant keeps the prefixes its people write in compact IRIs, each bound to a namespace.
  Readers read them; anyone allowed to modify the tenant edits them.

  Background:
    Given a tenant "t1" whose schema includes the prefix registry
    And a member "mia" allowed to modify "t1"
    And a reader "rob" allowed only to read "t1"

  # F1: rp-prefix-registry "a declaration stays in its tenant"; rp-service-api "create then list"
  Scenario: A declaration is read back in its tenant only
    Given a tenant "t2" with no declarations
    When "mia" declares "epo" for "http://data.europa.eu/a4g/ontology#" in "t1"
    Then the prefix mapping of "t1" binds "epo" to "http://data.europa.eu/a4g/ontology#"
    And the prefix mapping of "t2" is empty

  # F2: "a declaration is checked on write" (E1, E2)
  Scenario Outline: A declaration of the wrong form is refused, naming its field
    When "mia" declares "<prefix>" for "<namespace>" in "t1"
    Then the declaration is refused for its form, naming the field "<field>"
    And "t1" has no declarations

    Examples:
      | prefix | namespace                 | field         |
      |        | http://example.org/       | prefix_name   |
      | 1a     | http://example.org/       | prefix_name   |
      | a.     | http://example.org/       | prefix_name   |
      | a b    | http://example.org/       | prefix_name   |
      | ex     | example.org/              | namespace_iri |
      | ex     | http://example.org/a      | namespace_iri |

  # F3: "a prefix the tenant already holds"; "aliases are both kept" (E3)
  Scenario: Aliases are kept and a held prefix is refused
    Given "t1" declares "cv" for "http://data.europa.eu/m8g/"
    When "mia" declares "cpov" for "http://data.europa.eu/m8g/" in "t1"
    Then "t1" lists both "cv" and "cpov" for "http://data.europa.eu/m8g/"
    When "mia" declares "cv" for "http://example.org/" in "t1"
    Then the declaration is refused as taken, naming the field "prefix_name"

  # F4: rp-service-api "replace and delete need the current version" (E5)
  @stage2
  Scenario Outline: A change needs the declaration's current version
    Given "t1" declares "ex" for "http://example.org/" and it was replaced once since
    When "mia" removes "ex" giving <version>
    Then the removal is <outcome>

    Examples:
      | version              | outcome                       |
      | no version           | refused as needing a version  |
      | the first version    | refused as out of date        |
      | the current version  | done                          |

  # F5: "a reader without modify" (E7)
  @stage2
  Scenario: A reader reads and cannot write
    Given "t1" declares "dct" for "http://purl.org/dc/terms/"
    When "rob" lists the declarations of "t1"
    Then "rob" sees "dct"
    When "rob" declares "ex" for "http://example.org/" in "t1"
    Then the declaration is refused as forbidden

  # F6: "a job reads the mapping"
  Scenario: A background job acting for a member reads the mapping
    Given "t1" declares "epo" for "http://data.europa.eu/a4g/ontology#"
    When a job acting for "mia" without a token reads the prefix mapping of "t1"
    Then the mapping binds "epo" to "http://data.europa.eu/a4g/ontology#"

  # F7: rp-prefix-registry "prefixes set on the in-memory store"
  Scenario: A test sets prefixes without a store
    Given a tenant on the in-memory store
    When a test declares "epo" and "dct" for that tenant
    Then the prefix mapping of that tenant holds "epo" and "dct"

  # F8: "the module is not imported"; "no module, no route" (E8)
  @stage2
  Scenario: Without the registry in the schema there is nothing to reach
    Given a tenant whose schema leaves out the prefix registry
    When a reader lists its prefix declarations
    Then the list is not found
    And a service reading its prefix mapping is told the registry is not in the schema
