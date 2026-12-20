# Manual check of the EPIC mcp-surface: a real MCP client against a deployment and its identity
# provider (design D-10). No step definitions: a person runs it.
# Record each run in the change's evidence (step, pass or fail, date, environment).
#
# Setup: a deployment of a service that calls install_mcp with allow_writes and allow_deletes on, a
# policy file whose agent has the ceiling [read, modify], an identity provider that issues tokens whose
# audience is settings.mcp.resource, with `act` naming the agent, and an MCP client that signs in
# through the protected-resource metadata (for example a desktop assistant). The user has an editor
# grant on one tenant. See docs/modules/ROOT/pages/howto/mcp.adoc.
#
# Not shown, and why: each rule has an automated test (tests/unit/api/test_mcp_*.py and
# tests/feature/mcp_surface.feature); this file shows only what they cannot: the client, the browser
# sign-in and the identity provider.

@manual
Feature: A user's assistant works on the service over MCP
  The user connects an MCP client to the service, signs in, and the assistant reads and edits
  within its ceiling; the change is recorded against the assistant.

  Background:
    Given the service is deployed with the MCP endpoint at its resource URL
    And the policy gives the assistant's agent the ceiling read and modify
    And the user has the editor role on a tenant that holds the book "b1"

  Scenario: The client finds the issuer and signs the user in
    When the user adds the endpoint to the MCP client without a token
    Then the client learns the identity provider from the protected-resource metadata
    And the user signs in at the identity provider and the client holds an access token

  Scenario: The assistant reads and replaces a book
    When the user asks the assistant to change the title of "b1"
    Then the assistant lists the read tools and the write tools
    And the assistant reads "b1", replaces it at the version it read, and the book shows the new title

  Scenario: The assistant may not delete beyond its ceiling
    When the user asks the assistant to delete "b1"
    Then the delete is refused as forbidden because the ceiling lacks delete
    And "b1" is still there

  Scenario: The change is recorded against the assistant
    When the user reads the history of "b1" after the replace
    Then the replace names the user, and the assistant as its service agent acting on the user's behalf
