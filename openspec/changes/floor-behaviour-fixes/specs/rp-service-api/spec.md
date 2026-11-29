## MODIFIED Requirements

### Requirement: A consumer rule refuses a write with its own problem

`install_service` and `ServiceKit` SHALL take optional `refusal_problems`, any iterable of
generated classes that extend `Problem`, a generator included, and SHALL register every class it
yields; start-up SHALL refuse one that does not extend `Problem`, naming it. A write rule SHALL be
able to raise `RuleRefusal(problem)` with an instance of a registered class whose status is the
integer 409 or 422. The write SHALL then be refused before anything is written, and every write
that runs the rules SHALL answer with that problem: its status, type, title, detail and every
extra field. A refusal whose problem is not of a registered class, or whose status is not the
integer 409 or 422 (a float or a boolean included), SHALL be answered as the 500 internal-error
problem and logged once, naming the rule's problem class or its status, with the refusal's
traceback, which names the rule (D-22); a refusal that is answered SHALL NOT be logged as an
error. In-process, the commit SHALL raise the `RuleRefusal`.
The OpenAPI document SHALL list each registered class as a component schema, and the 409 and 422
answers of the generic create and replace routes and every operation's `default` answer SHALL
accept it beside their problem schema; start-up SHALL refuse a registered class whose name is
already a component, or is another registered class's, or is `HTTPValidationError` or
`ValidationError`, naming it. A definition a registered class brings in its `$defs` SHALL be
listed once as a component: when its name is already a component of the routes or brought by
another registered class, start-up SHALL go on if the two bodies are equal, and SHALL refuse
otherwise, naming the definition and the class that brought it; a definition named
`HTTPValidationError` or `ValidationError` SHALL be refused likewise. The models of the
application's own routes are not checked. With no registered class the document SHALL be unchanged.

#### Scenario: a refusal with a consumer problem type
- **GIVEN** a registered problem class `HeldKeyProblem` with an extra slot `holder`, and a write rule for `Book` that raises `RuleRefusal(HeldKeyProblem(type=T, title="Key held", status=409, detail=d, holder=h))`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is 409 with problem type `T`, detail `d` and `holder` `h`, and nothing is written

#### Scenario: a 422 refusal
- **GIVEN** the same class and a rule that refuses with status 422 and problem type `T`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is 422 with problem type `T` and the rule's detail

#### Scenario: an unregistered problem class
- **GIVEN** a rule that raises `RuleRefusal` with an instance of a `Problem` subclass not in `refusal_problems`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is the 500 internal-error problem, with none of the rule's fields, and the log names the class

#### Scenario: a status outside 409 and 422
- **GIVEN** a rule that refuses with a registered class and status 403
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is the 500 internal-error problem, and nothing is written

#### Scenario: a status equal to 409 but not an integer (S2)
- **GIVEN** a rule that refuses with a registered class built with `model_construct` and status `409.0`, or `True`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is the 500 internal-error problem, and exactly one error record names the status

#### Scenario: registered through a generator (S1)
- **GIVEN** `refusal_problems` given as a generator of registered classes
- **WHEN** the service starts and a rule refuses with one of them at 409
- **THEN** the answer is that problem; and a generator yielding a class that does not extend `Problem` stops the start-up, naming it

#### Scenario: a class that is not a problem
- **GIVEN** `refusal_problems` naming a class that does not extend `Problem`
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

#### Scenario: the document lists the problem
- **GIVEN** the registered problem class `HeldKeyProblem`
- **WHEN** a client reads `/openapi.json`
- **THEN** `HeldKeyProblem` is a component schema with `holder`
- **AND** the 409 and 422 answers of the create and replace of every aggregate class, and every `default` answer, accept `HeldKeyProblem` or their former problem schema
- **AND** no other answer changes

#### Scenario: a registered name that is already a component
- **GIVEN** a registered `Problem` subclass named like an aggregate class of the schema
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

#### Scenario: two registered classes share an equal definition
- **GIVEN** two registered `Problem` subclasses whose `$defs` both hold an equal `Status` definition
- **WHEN** the service starts and a client reads `/openapi.json`
- **THEN** it starts, and `Status` is one component schema that both classes refer to

#### Scenario: two registered classes bring different definitions of one name
- **GIVEN** two registered `Problem` subclasses whose `$defs` hold `Status` with different bodies
- **WHEN** the service starts
- **THEN** it refuses to start, naming `Status` and the second class

#### Scenario: a definition named like a component, with another body
- **GIVEN** a registered `Problem` subclass whose `$defs` hold a definition named like an aggregate class of the schema
- **WHEN** the service starts
- **THEN** it refuses to start, naming the definition and the class

#### Scenario: two distinct classes with one name
- **GIVEN** two distinct registered `Problem` subclasses both named `HeldKeyProblem`
- **WHEN** the service starts
- **THEN** it refuses to start, naming `HeldKeyProblem`

#### Scenario: a name FastAPI uses
- **GIVEN** a registered `Problem` subclass named `HTTPValidationError`
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

