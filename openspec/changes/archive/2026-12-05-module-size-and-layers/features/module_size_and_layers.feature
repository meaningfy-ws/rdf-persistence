Feature: Modules stay small and layers import in one direction
  As a maintainer of the toolkit
  I want every module held to a size and every adapter kept from reaching into the services
  So that no module grows unseen and the layers keep the direction the owner set

  # module-size-and-layers, DEC-2 to DEC-4: rp-developer-checks "A module holds at most 300 lines"

  Rule: a module holds at most 300 lines, unless it is listed with a ceiling or exempt

    Scenario Outline: a module that is not listed
      Given a module of <lines> lines in <package> that is not listed
      When the size check runs
      Then it <verdict>

      Examples:
        | package                     | lines | verdict                                        |
        | the library                 | 300   | passes                                         |
        | the library                 | 301   | fails and names the module with its 301 lines  |
        | the generator               | 300   | passes                                         |
        | the generator               | 301   | fails and names the module with its 301 lines  |

    Scenario Outline: a listed module against its ceiling
      Given a module listed with a ceiling of 2188 lines
      When it holds <lines> lines
      Then the size check <verdict>

      Examples:
        | lines | verdict                                                       |
        | 2188  | passes                                                        |
        | 2189  | fails and names the module, its 2189 lines and its ceiling    |
        | 300   | fails and says to drop the module from the list               |

    Scenario: a listed module that no longer exists
      Given a module listed with a ceiling
      When the module is removed
      Then the size check fails and says to drop it from the list

    Scenario: a generated module of any size
      Given a module under a generated package that holds 1135 lines
      When the size check runs
      Then it passes

    Scenario: the exempt table of public names
      Given the package root holds the table of public names, exempt with its reason
      When it holds 514 lines
      Then the size check passes

  # module-size-and-layers, DEC-5: the converter's split packages keep their sibling order

  Rule: inside each split package of the converter, the siblings import in one order

    Scenario Outline: an import against the sibling order
      Given the converter's package <package>
      When its module <importer> imports its module <imported>
      Then the architecture check fails and names both modules

      Examples:
        | package               | importer        | imported     |
        | adapters/qea          | rows            | subtree      |
        | services/aggregates   | findings        | screening    |
        | services/classes      | class_definitions | enumerations |
        | services/links        | dependent_parts | refusals     |
        | services/conventions  | names           | notes        |
        | services/workflows    | placement       | statechart   |

    Scenario: a new split package without its contract
      Given a new package below a layer of the converter holding two modules
      When no import contract names it as a container
      Then the converter's tests fail and name the package

    Scenario: a listed converter pass goes missing
      Given the signature test lists a pass that no module defines
      When the converter's tests run
      Then they fail and name the missing pass

  # module-size-and-layers, DEC-6, DEC-8 to DEC-12: rp-package-boundaries "Layers import downward only"

  Rule: only services import adapters; no adapter imports a service or an entrypoint

    Scenario Outline: an import between the layers of the library
      When a module in <from> imports from <to>
      Then the architecture check <verdict>

      Examples:
        | from                     | to                                   | verdict                         |
        | files/adapters           | core/services                        | fails and names both modules    |
        | access/adapters          | api/entrypoints                      | fails and names both modules    |
        | persistence/services     | persistence/adapters                 | passes                          |
        | tenancy/services         | access/adapters/generated            | passes                          |
        | api/entrypoints          | access/adapters/jwks                 | fails and names both modules    |
        | api/entrypoints          | access/adapters/generated            | passes                          |
        | api/entrypoints          | core/adapters/telemetry              | passes                          |
        | api/entrypoints          | core/adapters/_http                  | fails and names both modules    |
        | iris/domain              | core/services                        | fails and names both modules    |

    Scenario: an entrypoint reaches an adapter through a service
      Given a service that imports an adapter
      When an entrypoint imports that service
      Then the architecture check passes

    Scenario: an import waiting to be removed
      Given an adapter's import of a service is on the waiting list
      When the adapter no longer makes that import
      Then the contract tests fail and say to drop the pair from the list

    Scenario: a waiting import that is not an adapter's
      Given the waiting list names a pair whose importer is a service
      When the contract tests run
      Then they fail and name the pair

    Scenario: the verifier built without its IRI policy
      When a JWKS token verifier is built without an IRI policy
      Then it is refused, naming the missing policy

    Scenario: no behaviour changes for a caller
      Given a service built from the public names of the toolkit before this change
      When it is built and run after this change, with its verifier given its IRI policy
      Then every request, response and stored triple is the same as before
