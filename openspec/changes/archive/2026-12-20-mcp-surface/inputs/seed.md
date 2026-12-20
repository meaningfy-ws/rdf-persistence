<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of mcp-surface (backlog B8)

The seed is backlog row 7, **B8 MCP surface**, of the toolkit critical review, approved by the
owner on 2026-12-04: `openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`,
§ Backlog.

| Field | Value (as P8 states it) |
|---|---|
| Wave | 7 |
| Appetite | LARGE |
| Why | the LLM requirement of the review's DEC-13, second surface in order (REST, MCP, gated SPARQL, GraphQL) |
| Findings | F-P5-002 (critical; the MCP part, SPARQL is B9), F-P4-001, F-P4-002, F-P4-003 |
| Risk | none: a new surface |
| Depends on | B5 (`enforcement-in-the-core`) |
| Open questions | none in P8 |

The finding texts: F-P5-002 in `analysis/p5-target.md` (Findings; story S7 "Reviewer asks an
assistant what is pending for me"); F-P4-001 to F-P4-003 in `analysis/p4-landscape.md` (Findings;
the peer notes on Supabase and Directus, the MCP 2026-07-28 notes, sources S2, D6, W16 to W18).
Option B (`analysis/p6-generate-or-configure.md`, § Owner's decision; row "Routes and MCP tools":
built at start-up from the schema, one generic surface per protocol).

The lead's personal brief added, for this change (2026-12-04):

- The surface sits on B5's single decision point (`enforcement-in-the-core` DEC-1, DEC-7, DEC-12,
  D-3, D-6, D-11). An MCP tool call is a caller acting through an agent: plan how the server
  authenticates (OAuth 2.1 per the MCP authorization spec, or the service's JWKS tokens) and how
  every tool call reaches the same check as REST. B5's open todos (the agent in the PROV activity;
  a commit-time SHACL guard for writes without a body; revocation inside a long session; the agent
  dropped by `require_principal`) are B8's to decide.
- Reuse first (P-0008): the official MCP Python SDK or fastapi-mcp; compare and recommend one.
  Tools derived from the model (option B), not hand-written per class.
- B6 (`split-the-api-kit`) splits the kit and adds routes: name the kit parts B8 calls and keep to
  B6's names. B10 (`generator-boundary`) may supply schemas.
- Security is central: tool descriptions and results are untrusted-input boundaries (prompt
  injection); writes need confirmation semantics or read-only defaults; an agent never exceeds the
  user's rights. State the error matrix.
- Questions go to the developer in one round, each marked as an ASSUMPTION in the text. Do not run
  `make reindex`, GitNexus analyze, tests or `make generate`; read code only.

Outside sources read while shaping (2026-12-04): PyPI metadata of `mcp` (2.3.0, 2026-10-02) and
`fastapi-mcp` (0.4.0, 2025-07-28); the MCP Python SDK v2 documentation
(`py.sdk.modelcontextprotocol.io`: authorization, ASGI mounting, low-level server, tools,
elicitation, testing) and the MCP specification 2026-07-28 (basic/authorization, server/tools), read
by a fetch helper. Its findings are in [recheck.md](recheck.md) § Outside facts.
