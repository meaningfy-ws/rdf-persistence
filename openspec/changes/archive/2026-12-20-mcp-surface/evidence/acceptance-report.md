# Acceptance report: mcp-surface

For a reader who has not followed the EPIC. Change: `openspec/changes/mcp-surface`.

## 1. In short

An assistant (an AI program) acting for a person could not use a service built with the toolkit:
only the REST interface existed. The toolkit now offers a second interface, MCP (Model Context
Protocol, the standard way assistants call tools). A service owner adds one call, `install_mcp`,
and the service answers assistants at `/mcp`. Each call is checked against the person's own rights
and against a ceiling for the assistant, the same decision REST uses. Reading is on by default;
writing and deleting are separate switches, off until the owner turns them on. Every change an
assistant makes is recorded with both the person and the assistant.

## 2. What was done

- Planning: [#800](https://github.com/meaningfy-ws/rdf-persistence/pull/800).
- Stage 1, the edge and one tool: [#965](https://github.com/meaningfy-ws/rdf-persistence/pull/965).
  Sign-in check, the discovery document, the first read tool, error answers.
- Stage 2, the read tools: [#993](https://github.com/meaningfy-ws/rdf-persistence/pull/993).
  `list_tenants`, `describe_class`, `list_aggregates`, `lookup`, and the how-to page.
- Stage 3, writes, deletes and the audit:
  [#1098](https://github.com/meaningfy-ws/rdf-persistence/pull/1098) (the assistant named in the
  activity record) and [#1099](https://github.com/meaningfy-ws/rdf-persistence/pull/1099)
  (`create_aggregate`, `replace_aggregate`, `move_aggregate`, `delete_aggregate`; the manual test
  script).

## 3. How it was done

The official MCP SDK carries the protocol, behind an optional install extra `mcp`. A small edge in
front of it checks the sign-in token for the MCP address (not the REST one) and names the assistant.
The tools are generic: class names and body shapes come from the model at start-up. Tools decide
nothing about access; each calls the same kit that REST calls. Error answers come from one shared
function. The record of each change gained the assistant's name and a delegation triple.

## 4. Decisions to vet

None of these was validated by you beyond the planning answers (Q-B8-1 to 7). Recommendation: accept
all.

- **Scenarios signed off by the lead** (2026-12-07), on your "choose what is best"; consequence:
  none seen, none changed since.
- **DD-1: no new `require_ceiling`.** The platform already had `within_ceiling` and the move already
  uses it, so the planned edit was dropped; REST and MCP agree (tested).
- **DD-2: a plain route at `/mcp` instead of a mount, and host and origin checks on.** Consequence:
  `/mcp/` with a trailing slash is not served.
- **DD-4: an unexpected failure answers -32603 with no detail** and one log record.
- **DD-9: `openspec validate --strict` is not the gate**; it fails only on length warnings in the
  spec text written at planning.
- **Floor lists** (findings not fixed, DD-5, DD-7, DD-9): moved to GitHub issues by this close.

## 5. Demo and assessment

LARGE appetite, so the demo is mandatory. Run on 2026-12-20 on `develop`:
`tests/feature/mcp_surface.feature` (through `tests/feature/test_mcp_surface.py`) on the toy
service, with the SDK's own client over the real HTTP stack: 14 tests passed (the file's 14
scenarios). Seen: no token and a token meant for REST are refused; the configured assistant and an
unknown assistant are told apart; a book hidden from the user is hidden from the assistant, in a
read and in a listing; bad arguments and a missing book get the right problem answer; a reviewer's
assistant lists what is pending for them (story S7); an editor's assistant replaces a book; a write
allowed to the user but beyond the assistant's ceiling is refused; a stale version and a body that
breaks the shapes are refused. Pass. The delete, move, oversized-body and foreign-host cases are
proven by the unit and attack tests of the merged stages, not re-shown here.

Not shown: `tests/manual/mcp_client.feature` against a real identity provider. No such deployment
was available; see `evidence/manual-run.md`. The first consumer has not yet used the surface.

## 6. Measurements

No numeric target was defined. The PLAN's verification held: every scenario of `specs/` maps to a
test (`make check-map`), and `make check-all` was green at each stage.

## 7. Left open

- The manual run against a real identity provider (task 4.2).
- The notice to the first consumer's owner is drafted, not sent (task 4.1).
- Findings under the floor are in GitHub issues; the largest: the write tools re-state
  `DocumentApi`'s create, replace and remove.
- The open issues in `tasks.md` (a work handle across calls, more tool groups, per-class tools,
  scopes, a `search` tool, cascade delete, splitting `problems.py`) wait for a story that needs them.

## 8. Your answer

Answered 2026-12-20: `accept mcp-surface`.
