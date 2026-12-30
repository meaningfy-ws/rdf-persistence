<!-- SECONDARY INPUT: the shaping session of 2026-12-28. Never groomed. The EPIC (../proposal.md)
     is the shaped truth. -->

# Q&A record for confirm-stored-write, session 2026-12-28

fit: 4 · development · consulted: `openspec/specs/rp-aggregate-store` ("Stale writes are refused"), `openspec/specs/rp-messages` ("One message per commit reaches observers along the class hierarchy"), `openspec/specs/rp-service-api` (the problem kinds), `graphql-rest-coverage` D-30, `graphql-applied-answer` No-gos

need: no consumer change names it · needed by issue 1324, the entry on `graphql-rest-coverage` D-30, and the owner's "Plan it" of 2026-12-28 · extends `rdf_persistence/persistence/services/commit_request.py` · smallest: the commit reads its confirmation a second time after a store fault, and names the outcome it still cannot read; left out: a key that makes a create safe to repeat, a fault of the update request itself, a new problem type

## Inputs read

- `seeds/brief-2026-12-28.md`: the brief, the entry of issue 1324 and D-30.
- Issue 1324 (`gh issue view 1324`), read as information.
- `AGENTS.md`, `docs/modules/ROOT/pages/develop/agents.adoc`.
- The commit path at `develop` 2e0b93906: `persistence/services/commit_request.py`,
  `commit_refusals.py`, `transaction.py`, `session_scope.py`, `write_request.py`, `unit_of_work.py`.
- What runs after a commit: `api/entrypoints/kit_events.py`, `events/services/relay.py`,
  `api/services/file_upload.py`.
- How an error becomes an answer: `api/entrypoints/problem_kinds.py`, `problems.py`,
  `tests/unit/api/test_problems.py`.
- The specs `rp-aggregate-store`, `rp-messages`; the pages `howto/graphql.adoc` (sections "Send
  again" and "A mutation whose answer fails"), `howto/serve.adoc` ("A retry"),
  `howto/store-and-read.adoc` (the retry of a batch), `howto/test.adoc` ("Aim a fault at the request").
- The archived `graphql-applied-answer`, as the precedent and for its no-gos.
- `origin/feature/graphql-rest-coverage` at 47a2789c5: its difference to `develop` and its open tasks.

## Settled by the inputs

| Id | Fact | Source |
|---|---|---|
| S-1 | The fault is real at `develop` 2e0b93906. A throwaway test armed `FakeStore.on("query", StoreUnavailable("x"))` from `FakeStore.after_update`, then `session.add_graph`: the call raised `StoreUnavailable`, and the next read found the graph stored. The test was not kept | run on 2026-12-28 |
| S-2 | The store accepts a guarded update request without error also when a guard refuses it and nothing is written. So "the update returned" does not mean "stored": only a read tells | `write_request.py`, `commit_request.py` `_confirmed` |
| S-3 | Every write of every surface, and the toolkit's own writes through a session, reach the store through `CommitRequest.send`; `Transaction.commit` is its only caller | `transaction.py:297`, GitNexus `impact` on `_confirmed`: LOW, one caller |
| S-4 | A store fault is `StoreUnavailable` by the contract of the store port | `persistence/services/store.py` |
| S-5 | An error class is answered by its row in `ERROR_KINDS`, found through its ancestors, on REST, GraphQL and MCP alike; a 503 problem carries no `detail` | `problem_kinds.py` `kind_of`, `problems.py` `problem_for`, `test_an_outage_hides_where_the_store_or_the_provider_is` |
| S-6 | The commit's activity is stored by the same update request, marked pending. The relay sends every pending activity to the event bus and the event streams on its next round, which starts on a wake or after `relay_interval_seconds`, whether the hook ran or not | `write_request.py` `RECORD`, `relay.py` `run`, `_drain` |
| S-7 | The session's hook `on_commit` (the in-process message bus, then the relay's wake) runs only after a confirmation that held; a commit reported as a false conflict is recorded and not handed over | `commit_request.py:152`, `rp-messages` |
| S-8 | A repeated replace, move or delete carries the version read and is refused once the first one is stored; a repeated command with the same activity IRI is refused; a repeated create makes a second aggregate | `howto/graphql.adoc` "Send again", `howto/serve.adoc` "A retry", `rp-messages` "a reused activity IRI" |
| S-9 | An upload keeps its bytes when its write fails but a graph names them, and keeps them when that cannot be read | `file_upload.py` `_put_and_write`, `_is_named` |
| S-10 | A batched commit adds "n of m batches committed before it" to whatever a batch raises and raises it again; the page tells the caller to commit again after `StoreUnavailable`, and an added root already stored as written is skipped | `unit_of_work.py` `_write_batches`, `howto/store-and-read.adoc` |
| S-11 | A stored write whose read-back by the surface fails, after the commit returned, is a different fault with its own answer (`AppliedUnread`, `extensions.applied`) | `graphql-applied-answer`, `graphql-rest-coverage` D-2 |
| S-12 | `rdf_persistence.core.domain.exceptions` is an input of the generated manifests | `rdf_persistence_generation/library_interface.py` |

## Questions

The planner could not ask the owner (the brief). Each question below goes to the owner in the
planner's report with its options; the plan stands on the recommendation until the owner answers.
The owner answered on 2026-12-29, through the coordinating session; the questions as the owner
read them and the answers are quoted below.

## Q: "Should I build this plan, after the fixes already queued?"
- Answer (owner, 2026-12-29): "Build it".
- → `tasks.md`, Precondition; `handover.md`

## Q: Does an HTTP, GraphQL or MCP client get a problem type of its own for "sent, outcome unknown"?
- Asked because: a 503 problem carries no `detail` (S-5), so without a type of its own a client
  cannot tell this case from an outage that sent nothing. A new type is a new value of the generated
  `ProblemSlug`: a change of the model, the OpenAPI document and the TypeScript types.
- Recommended and planned: no new type; the error is a `StoreUnavailable`, answered 503
  `unavailable`.
- Answer (owner, 2026-12-29), to "Should REST, GraphQL and MCP clients get their own "may be
  stored" error too?": "No, keep today's answer".
- → DEC-2

## Q: Is a fault of the update request itself part of this change?
- Asked because: when the update request fails or times out, the store may still have applied it,
  or may still be applying it, so the caller is in the same doubt.
- Recommended and planned: no; it keeps its answer of today.
- Answer (owner, 2026-12-29), to "Leave out the case where the write request itself fails, as no
  check can settle it?": "Leave it out".
- → No-gos

## Test scenarios (taken, no question on them)

1. One fault of the confirming read: the write is answered as stored.
2. The confirming read keeps failing: the caller is told the outcome is unknown, and the write is found stored.
3. One fault, and the commit was refused: the caller gets the conflict, nothing is stored.
4. The hook of the session receives the activity once in case 1 and not at all in case 2; in case 2 the stored activity still leaves through the relay.
5. An error that is not a store fault is raised as today, after one reading.

## Invariants (proposed by the planner, confirmed by the owner on 2026-12-29)

The owner read them in plain words: a write the store accepted, but whose check failed, always
raises the new "may be stored" error in Python, never the plain "unavailable" one; and the
in-process hook runs at most once per write, and never for a write that ended in an error. Asked
"Are the two rules in the comment above right as worded?", the owner answered "Yes".

1. Once the store has accepted a commit's update request, no store fault reaches the caller as a plain `StoreUnavailable`: it is a `CommitUnconfirmed` or it is answered by the second reading. Holds: the second case of the scenarios. Breaks: today, S-1.
2. The hook receives the activity of one commit at most once, and never of a commit that raised. Holds: scenario 4. Breaks: a second reading that called the hook after the first had.

## Risks named

- The second reading follows the first at once, so a store that is down for longer than one read
  still ends in "outcome unknown". Likely for a real outage, harmless: the answer is then true.
- A caller that reads `StoreUnavailable` as "nothing was sent" is wrong today and stays wrong unless
  it reads the new class or the page.
