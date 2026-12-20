<!-- SECONDARY INPUT: preserved, never groomed. -->

# Q&A record of mcp-surface (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-04 and could not ask the developer. The questions go to
the developer in one round through the lead. Each gives a little context, the options and one
recommendation with its reason (R-0014). Evidence: [recheck.md](recheck.md); the backlog row:
[seed.md](seed.md).

**The developer's answers (2026-12-04, through the coordinator):** option (a) for every question,
Q-B8-1 to Q-B8-7. Q-B8-5 confirmed explicitly: read-only by default, separate `allow_writes` and
`allow_deletes`, a version on every write, read-only and destructive markers. RISK-11 (a token's
`act` agent acting under its own, possibly wider, ceiling) accepted by the developer. These are the
developer's answers, not the planner's assumptions; the todos the (a) options leave stay in
`tasks.md` *Open issues*, with the one-line change B5's how-to needs ("the surface's verifier",
DEC-2), left as a todo there and not edited in B5's folder.

## Round 1 (shaping, 2026-12-04): answered by the developer

| Q | Answer | Decision it feeds |
|---|---|---|
| Q-B8-1 which MCP library | (a) the official SDK's low-level server | DEC-1, D-1 |
| Q-B8-2 how the endpoint authenticates | (a) the toolkit's own edge, a verifier for the MCP audience | DEC-2, D-4 |
| Q-B8-3 who the agent is | (a) the token's `act`, else one configured MCP agent; RISK-11 accepted | DEC-3, D-4 |
| Q-B8-4 the shape of the tools | (a) nine generic tools with a class argument | DEC-5, D-3, D-6 |
| Q-B8-5 how writes are guarded | (a), confirmed explicitly | DEC-6, D-2 |
| Q-B8-6 the agent in the audit | (a) in the commit's PROV activity | DEC-9, D-9 |
| Q-B8-7 a commit-time shape guard | (a) none | DEC-10 |

### Q-B8-1 Which MCP library?

Context: P-0008 says reuse first. The official Python SDK (`mcp` 2.3.0, October 2026) implements
MCP 2026-07-28; `fastapi-mcp` (0.4.0, July 2025, on `mcp` 1.x) turns FastAPI routes into tools.

- **(a) Recommended:** the official SDK's low-level `Server`, stateless HTTP, mounted by
  `install_mcp`, in an optional extra. It takes tool schemas as plain JSON Schema, so they can come
  from the model at start-up; only three toolkit modules import it.
- (b) `fastapi-mcp`: no tool code, but one tool per REST operation (nine per class), it replays the
  REST route in process with the same token (which MCP's token rules forbid), and it has not
  followed the 2026-07-28 revision.
- (c) The SDK's high-level `MCPServer`: its own auth helpers, but schemas from Python type hints,
  so model-derived schemas need generated Python per class.

### Q-B8-2 How does the endpoint authenticate?

Context: MCP 2026-07-28 makes a protected server an OAuth 2.1 resource server: it must check that
the token was issued for it (audience), serve RFC 9728 metadata and answer 401 pointing to it.
The toolkit already verifies JWTs against the issuer's keys (`JwksTokenVerifier`), with one
audience.

- **(a) Recommended:** the toolkit's own edge in front of the SDK. The composition root builds a
  second verifier whose audience is the MCP endpoint; `install_mcp` refuses the REST verifier
  object. The edge serves the metadata and the 401. No OAuth scopes: the policy decides.
  Preview: `install_mcp(app, kit, verifier=JwksTokenVerifier(issuer, audience="https://api.example.org/mcp", ...))`.
- (b) The REST verifier as is: simpler set-up, but a token for the REST API works on MCP too, the
  replay the spec forbids.
- (c) The SDK's auth: documented only for the high-level server (Q-B8-1 (c)), and it would bypass
  the toolkit's verifier, which reads B5's `act` claim.

### Q-B8-3 Who is the agent?

Context: B5 lets a service agent act for a user with at most the user's rights, named by the
token's `act` claim and capped by its ceiling in the policy file. An ordinary MCP client gets a
token through the user's login and usually carries no `act`.

- **(a) Recommended:** the token's `act` agent when present, else one agent configured for the MCP
  surface (`settings.mcp.agent`), whose ceiling the policy must hold or the surface does not start.
  No MCP call ever has the user's full rights.
  Preview: `agents: [{agent: https://id.example.org/users/assistant, actions: [read]}]`.
- (b) No agent: the assistant acts with all the user's rights; simplest, but against F-P4-003.
- (c) The OAuth client id (`azp`) as the agent, a ceiling per client: finer, but clients that
  register dynamically get ids nobody can put in the policy beforehand.

### Q-B8-4 What shape do the tools take?

Context: option B says routes and tools are built at start-up from the schema. An assistant chooses
worse among many tools.

- **(a) Recommended:** nine generic tools (list tenants, describe a class, list, read, look up;
  create, replace, move; delete), each taking the class by name from an enum the schema fills;
  `describe_class` gives a class's body schema. The arguments and results are generated classes.
- (b) A tool per class and operation (`create_Book`, `list_Book`, …): exact schemas per tool, but
  about 150 tools for 30 classes.
- (c) Both, chosen by a setting: twice the code and tests for a need no story shows.

### Q-B8-5 How are writes guarded?

Context: Supabase and Directus default to read-only and keep deletes off. MCP's own confirmation
(elicitation) fails on stateless 2026-07-28 connections.

- **(a) Recommended:** read tools only by default; `allow_writes` (create, replace, move) and
  `allow_deletes` as two settings, both off; every write names the version it read; tools marked
  read-only or destructive so the client asks the person first.
- (b) Also a two-step confirm: a write returns a preview and a handle, a second call commits. Safer
  against a misled assistant, but it needs state across calls (DEC-8).
- (c) One switch for writes and deletes together: simpler, but a deployment that wants edits gets
  deletes too.

### Q-B8-6 Does the audit name the agent?

Context: B5 left a todo for B8: a commit's PROV activity names only the user. Story S6 (who did
what) cannot tell the assistant's writes from the user's.

- **(a) Recommended:** the activity is associated with the user and the agent, names the agent in
  an optional slot `service_agent`, and states `agent prov:actedOnBehalfOf user`. No migration.
- (b) Only in the trace (a span attribute): no model change, but the audit does not hold it.
- (c) Later, in its own change.

### Q-B8-7 A shape check at commit?

Context: B5 left a todo: decide a commit-time SHACL guard when a surface writes without a body.
Every MCP write either sends a body the generic write validates or is a move the workflow checks.

- **(a) Recommended:** none; the todo closes for MCP.
- (b) A guard on every commit: catches a write that skips validation, but a body and a stored
  aggregate validate differently (B5's note), and no MCP path needs it.
