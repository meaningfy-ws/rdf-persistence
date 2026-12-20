## ADDED Requirements

### Requirement: A commit made through a service agent names the agent

When a commit is made in a session checked for a caller who acts through a service agent, its
activity SHALL be associated with both the user and the agent, SHALL name the agent as its
service agent, and SHALL state that the agent acted on the user's behalf
(`prov:actedOnBehalfOf`). A commit made with no agent SHALL record its activity as before, and
activities recorded before SHALL stay as they are.

#### Scenario: an assistant replaces a book
- **GIVEN** an editor and an assistant agent whose ceiling allows `modify`
- **WHEN** the assistant replaces book b1 for the editor
- **THEN** one `Replace` activity is recorded, associated with the editor and the assistant, the
  assistant named as its service agent and as having acted on the editor's behalf

#### Scenario: a user's own replace
- **WHEN** the editor replaces book b1 through the HTTP API with no agent
- **THEN** the `Replace` activity is associated with the editor only and names no service agent
