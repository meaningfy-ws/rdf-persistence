Feature: The identifier keeps its JSON-LD term
  As a developer whose clients read the service's JSON-LD
  I want the word id to always mean the node's identifier in a generated context
  So that a client reading my data never takes the identifier for an ordinary property

  # spec: rp-generation / a field named id beside the identifier
  Scenario Outline: A field shown as id beside the identifier
    Given a model whose objects have an identifier shown as id
    And a field "result id" that is also shown as id, declared <order> the identifier
    When the developer generates the JSON-LD context
    Then id stands for the node's identifier
    And the field "result id" has the term result_id

    Examples:
      | order  |
      | before |
      | after  |

  # spec: rp-generation / the new term in a class that makes it a list
  Scenario: A field that is used as a list in one class keeps its new term there
    Given a model whose objects have an identifier shown as id
    And a field "result id" that is also shown as id and is a list in one class
    When the developer generates the JSON-LD context
    Then id stands for the node's identifier
    And that class lists its values under the term result_id

  # spec: rp-generation / a class that narrows the field keeps the identifier's term
  Scenario: A class that narrows the field shown as id
    Given a model whose objects have an identifier shown as id
    And a field "result id" that is also shown as id, narrowed by one class
    When the developer generates the JSON-LD context
    Then id stands for the node's identifier
    And the field "result id" has the term result_id

  # spec: rp-generation / a field named like the identifier is refused
  Scenario: A field named id that is not the identifier is refused
    Given a model whose objects have an identifier named iri and shown as id
    And a second field named id that is not the identifier
    When the developer generates the JSON-LD context
    Then generation fails naming the second field and the term id

  # spec: rp-generation / a model with no identifier keeps its id field
  Scenario: A model with no identifier keeps its id field
    Given a model with no identifier
    And a field "event id" shown as id
    When the developer generates the JSON-LD context
    Then id stands for the field "event id"
