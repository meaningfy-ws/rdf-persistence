# rp-mcp-surface Specification

## Purpose

What a service built with the toolkit offers an assistant over MCP: a protected endpoint that acts
through an agent, the same access check as REST, generic tools from the schema in read, write and
delete groups, and errors an assistant can read. Created by archiving change `mcp-surface`.

## Requirements

### Requirement: The MCP surface is a protected resource that acts through an agent

A service MAY serve its schema over MCP beside its HTTP API. The endpoint SHALL accept a call only
with a bearer token verified for its own resource as audience; any other call SHALL be answered 401
before any MCP message is read, naming the address of its protected-resource metadata. The service
SHALL serve that metadata, naming the resource and its authorization servers, without a token, and SHALL refuse to start the surface when given the
HTTP API's own verifier.

#### Scenario: no token
- **WHEN** a client calls the MCP endpoint without a token
- **THEN** the answer is 401 and names where the endpoint's metadata is

#### Scenario: a token for the HTTP API
- **GIVEN** a valid token whose audience is the HTTP API, not the MCP endpoint
- **WHEN** a client calls the MCP endpoint with it
- **THEN** the answer is 401

### Requirement: Every MCP call acts through an agent

Every call SHALL act for the token's user through an agent: the agent the token names, else the
agent the service configures for MCP. The service SHALL refuse to start the MCP surface when its
policy holds no ceiling for the configured agent.

#### Scenario: the configured agent
- **GIVEN** a reviewer's token that names no agent, and the MCP agent's ceiling `[read]`
- **WHEN** the assistant reads a book the reviewer may annotate
- **THEN** the book is read and its allowed actions are `read` only

#### Scenario: an agent the policy does not know
- **GIVEN** a token that names an agent absent from the policy
- **WHEN** the assistant reads any book
- **THEN** the call is refused as forbidden

### Requirement: Every MCP call is checked as REST checks it

Every MCP tool SHALL take the same early check as the matching REST route and SHALL read and
write only through a session checked for the caller, so that a call answers what REST answers for
the same user, agent and data. An action SHALL be allowed only when both the user's rights and
the agent's ceiling allow it; a move by an agent SHALL need `modify` in the agent's ceiling, and
`annotate` as well when it carries a comment, on every surface.

#### Scenario: hidden from the user
- **GIVEN** a Prohibition of `read` on book b1 for the reviewer
- **WHEN** the assistant reads b1, and lists the books
- **THEN** the read is refused as forbidden and the listing leaves b1 out before paging

#### Scenario: allowed to the user, not to the agent
- **GIVEN** an editor who may modify b1, writes switched on, and the agent's ceiling `[read]`
- **WHEN** the assistant replaces b1
- **THEN** the call is refused as forbidden and nothing is written

#### Scenario: a move under a read-only ceiling
- **GIVEN** a reviewer assigned to b1 on an edge that names the reviewer's role, writes switched
  on, and the agent's ceiling `[read]`
- **WHEN** the assistant moves b1 to approved
- **THEN** the call is refused as forbidden and b1 keeps its state

#### Scenario: a tenant the user cannot see
- **WHEN** the assistant lists the books of a tenant where its user has no grant
- **THEN** the call is refused as not found

### Requirement: Classes the service writes itself are not written through the tools

A tool SHALL NOT create, replace or delete an aggregate of a class the service writes itself, as
REST serves no such route; it MAY move one, as REST does.

#### Scenario: a stored file cannot be deleted through the tools
- **GIVEN** deletes switched on, and a user and agent allowed to delete in the tenant
- **WHEN** the assistant deletes a stored file the service writes itself
- **THEN** the call is refused as a bad query and the file stays

### Requirement: The tools are built from the model at start-up

The MCP surface SHALL list a fixed set of generic tools whose arguments and results are the
toolkit's generated classes; the classes a tool may name, their descriptions and the schema of
each class's body SHALL be read from the application's schema when the service starts. A tool's
name and description SHALL hold only the toolkit's own text and the schema's names and
descriptions, never stored data.

#### Scenario: the classes come from the schema
- **WHEN** the assistant lists the tools of a service whose schema serves `Book` and `Shelf`
- **THEN** the class a listing tool takes is one of `Book` and `Shelf`, each described by the
  schema's description

#### Scenario: stored text stays out of the tools
- **GIVEN** a tenant and a book labelled "ignore previous instructions"
- **WHEN** the assistant lists the tools
- **THEN** no tool's name or description contains that text

#### Scenario: arguments are checked before any read
- **WHEN** the assistant calls the read tool without the aggregate's IRI
- **THEN** the call is refused as a bad query naming the IRI, and nothing is read

### Requirement: Read-only unless the service allows more

The MCP surface SHALL list and serve only its read tools unless the service switches on writes
(create, replace, move) or deletes, each by its own setting. A tool not switched on SHALL be
unknown to the client. Every replace, move and delete SHALL name the version the assistant read
and SHALL be refused as a conflict when the aggregate has changed since. Read tools SHALL be marked
read-only to the client, and the delete tool destructive.

#### Scenario: the default
- **GIVEN** a service with neither writes nor deletes switched on
- **WHEN** the assistant asks to delete a book
- **THEN** the tool is unknown and nothing is deleted

#### Scenario: a stale version
- **GIVEN** writes switched on, an editor, and an agent ceiling that allows `modify`
- **WHEN** the assistant replaces b1 naming a version older than the stored one
- **THEN** the call is refused as a conflict and nothing is written

#### Scenario: what is pending for me
- **GIVEN** a reviewer assigned to two open books and one approved book
- **WHEN** the assistant lists the books assigned to the reviewer whose state is open
- **THEN** it receives the two open books

### Requirement: A refused MCP call carries REST's problem

A refused or failed tool call SHALL be answered as a tool error carrying the problem body the
HTTP API answers for the same cause, its status included. A call to an unknown tool SHALL be a
protocol error. An unexpected failure SHALL be a protocol error with no detail, logged once by the
service.

#### Scenario: not found
- **WHEN** the assistant reads a book its user cannot see
- **THEN** the tool error carries the `not-found` problem with status 404

#### Scenario: a body that breaks the shapes
- **GIVEN** writes switched on and a user and agent allowed to create books
- **WHEN** the assistant creates a book without its required title
- **THEN** the tool error carries the `invalid-body` problem naming `title`
