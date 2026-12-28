> Derives from: [`proposal.md`](proposal.md) (EPIC `confirm-stored-write`), DEC-1 to DEC-4.

## Context

Short names used here and in `tasks.md`: `P/` is `rdf_persistence/persistence/services/`, `D/` is
`docs/modules/ROOT/pages/`. `S-n` is a fact of `inputs/qa.md`.

Terms:

- *Update request*: the one guarded SPARQL update a commit sends (`CommitRequest.send`,
  `await self._scope.update(...)`). The store accepts it without error also when a guard refuses
  it and nothing is written (S-2).
- *Reading*: one run of `CommitRequest._confirmed`. It asks whether the commit took effect
  (`CONFIRM`), and when the answer is no it runs the diagnosis (`CommitRefusals.diagnose`), which
  raises the conflict or finds the commit applied and overtaken. A reading only reads.
- *Store fault*: a `StoreUnavailable` raised by the store port (S-4).
- *Unconfirmed*: both readings met a store fault, so nobody knows whether the commit is stored.

Today (`develop` 2e0b93906) `send` runs one reading. A store fault in it leaves `send` as a plain
`StoreUnavailable`, which every surface answers 503 `unavailable` (500 for an error with no row),
while the write may be stored (S-1). The page `D/howto/graphql.adoc`, "A mutation whose answer
fails", already tells a client that after a 500 or 503 the change "may be stored or not".

## Options compared

| | Option | What the caller gets for a stored write whose first reading faults | Cost | Verdict |
|---|---|---|---|---|
| A | Pages only: the HTTP API and MCP pages get the warning of the GraphQL page | a store error, as today | no code | the smallest; the stored write is still answered as failed |
| B | Name it: one reading, a fault raises `CommitUnconfirmed` | "sent, outcome unknown" | one class, a few lines | true, but a fault at one moment still costs the caller a read and a decision |
| C | Read again, then name it: two readings, `CommitUnconfirmed` only when both fault | the answer of a commit with no fault | B plus one loop | **chosen** (DEC-1) |
| D | Answer "stored" once the update returned | "stored" | less code than today | wrong: a refused request returns the same way (S-2) |
| E | A key that makes a create safe to repeat | a store error; the repeat is then harmless | a new header or argument on three surfaces, a stored key | a different change; it removes the harm, not the false answer (No-gos) |
| F | A problem type `unconfirmed` on top of C | as C, and a type an HTTP client can read | a new value of the generated `ProblemSlug`: model, OpenAPI, TypeScript | not planned; the owner's question (DEC-2) |

## Decisions

### D-1 Two readings at most, in `send`

The problem: `send` awaits one reading, so one store fault ends the commit. The decision: `send`
awaits a new private method `_settled(confirm, activity)` in place of `_confirmed(confirm, activity)`.
`_settled` runs the reading; on `StoreUnavailable` it runs it once more, at once; on a second
`StoreUnavailable` it logs one warning and raises `CommitUnconfirmed` from that fault. Because: a
reading only reads, so running it twice changes nothing in the store (DEC-1). What a reading finds
can still change between the two, when another writer commits meanwhile: rows 3 and 7 of the error
matrix and RISK-6. So:

```python
async def _settled(self, confirm: list[SparqlTerm], activity: Activity | None) -> bool:
    try:
        return await self._confirmed(confirm, activity)
    except StoreUnavailable:
        pass  # a fault at one moment: the second reading answers (confirm-stored-write D-1)
    try:
        return await self._confirmed(confirm, activity)
    except StoreUnavailable as fault:
        self._log.warning(UNCONFIRMED, extra=log_extra(LogContext(step="commit-unconfirmed", activity_id=...)))
        raise CommitUnconfirmed(UNCONFIRMED) from fault
```

`activity_id` is `activity.id`, or left out when `activity` is `None`. `UNCONFIRMED` is a module
constant of `P/commit_request.py` with exactly this text:
`the change was sent, but the store did not confirm it: it may be stored; read before sending it again`.
The sketch fixes the behaviour, not the wording of the code. Trap: do not catch anything wider than
`StoreUnavailable` (D-3), and do not move the `await self._publish(activity)` of `send`: it stays
after `_settled` returns true, so it runs once and only for a confirmed commit (D-4).

### D-2 `CommitUnconfirmed` is a `StoreUnavailable`

The problem: the caller needs a name for "sent, outcome unknown" (DEC-2). The decision: the class
`CommitUnconfirmed(StoreUnavailable)` in `rdf_persistence/core/domain/exceptions.py`, directly below
`StoreUnavailable`, with a one-sentence docstring: the update request of a commit was sent and the
store did not confirm it, so the change may be stored. It is exported from `rdf_persistence` beside
`StoreUnavailable`. Because: `kind_of` finds the row of an ancestor (S-5), so no row is added to
`ERROR_KINDS` and no surface module changes. So: `tests/unit/api/test_problems.py` gets the row
`(exceptions.CommitUnconfirmed, 503, "unavailable")`, which its test "the table has a row for every
error class" requires. Trap: no `(errors.CommitUnconfirmed, UNAVAILABLE)` row in
`api/entrypoints/problem_kinds.py`; the ancestor's row answers.

What each surface answers, by the existing code:

| Surface | One fault (second reading holds) | Unconfirmed |
|---|---|---|
| Library (`Session`, `UnitOfWork`, `Transaction`) | returns, or raises the conflict, as with no fault | raises `CommitUnconfirmed`; a batched commit adds its "n of m batches committed before it" (S-10) |
| HTTP API | the status of a write with no fault (200, 201, 204, 409, …) | 503, problem type `unavailable`, no `detail` |
| GraphQL | the field's object, or its refusal | the mutation field is `null` with the 503 `unavailable` problem; no `extensions.applied`, since it is not known to be applied |
| MCP | the tool's result, or its refusal | the tool's error with the 503 `unavailable` problem; no `applied` member |

The unconfirmed column is the answer these surfaces give to the same fault today when the store
raises `StoreUnavailable`; the status and type do not change.

### D-3 Only a store fault is read again

The problem: a second reading must not hide another error (DEC-3). The decision: `_settled` catches
`StoreUnavailable` and nothing else. A `Conflict`, `KeyConflict` or `InUse` of the diagnosis, a
`DatabaseGone`, and any other exception leave `send` unchanged from the reading that raised them,
the first or the second, and start no further reading. `CommitUnconfirmed`
cannot come out of a reading, so the second `except` cannot wrap one. So: no `except Exception`.

### D-4 Nothing runs after an unconfirmed commit

The problem: what happens to the work after a commit (DEC-4). The decision: nothing new.

| After-commit work | One fault | Unconfirmed |
|---|---|---|
| `on_commit` (the message bus in this process, then the relay's wake) | called once, after the second reading | not called |
| The stored activity, the event bus and the event streams | relayed as for any commit | if the commit is stored, the activity is pending in the store and the relay sends it on its next round, at the latest after `relay_interval_seconds` (S-6) |
| The served command | spent before the update is sent, as today | spent; a repeat with the same activity IRI is refused if the first is stored (S-8) |
| An uploaded file's bytes | kept | kept while a graph names them or that cannot be read (S-9) |
| A repeat by the caller | none needed | if the first is stored: a replace or a move is refused by the version (`Conflict`), a delete finds the root gone (`NotFound`). Create: makes a second aggregate, so read first (No-gos) |

So: the builder adds no call. The observers in this process miss the activity of an unconfirmed,
stored commit, as they miss one reported as a false conflict (`rp-messages`).

### D-5 The page and the changelog

`D/howto/store-and-read.adoc`, in the section that shows `except StoreUnavailable as outage` after
a batched commit: one paragraph after that example. It says, in the page's own second person:
`CommitUnconfirmed` is a `StoreUnavailable` raised when the change was sent and the store did not
confirm it; the change may be stored; read the roots before you write them again. The example
above it commits the same unit of work again for any `StoreUnavailable`, so the paragraph also
says what that does after `CommitUnconfirmed`: added roots stored as written are skipped; a
replaced root of the unconfirmed batch, if stored, is then refused with a `Conflict` against your
own write, because the unit of work still holds the version from before; a removed root, if
stored, raises `NotFound`, because it is gone. Read the root and compare before you take either
for someone else's change. The example itself stays.

Two sentences elsewhere become false and are corrected, each by one added sentence:

- `D/architecture/commits.adoc`, after "A failing batch writes nothing of itself.": "The one
  exception is a batch that raised `CommitUnconfirmed`: it may be stored."
- `D/architecture/data-flows.adoc`, after the paragraph "*The confirmation.* …": "When a store
  fault keeps the `ASK` from answering, it is asked once more; when it fails again, the commit
  raises `CommitUnconfirmed`."

Each of the three pages gains a claim, so the builder checks the whole page against the code and
moves its `:page-checked:` to the day of the edit (`D/develop/agents.adoc`, "Pages checked against
the code").


`CHANGELOG.md`, under `[Unreleased]`, `### Fixed`, one entry in the form of its neighbours, naming
`confirm-stored-write`, `CommitUnconfirmed` and the page.

## Algorithm / approach

1. `send` builds and sends the update request as today.
2. `send` awaits `_settled`: reading 1; on a store fault, reading 2; on a second store fault,
   `CommitUnconfirmed`.
3. If `_settled` returns true and there is an activity, `send` publishes it, as today.

Example, one fault: a book at version v1 is replaced. The update is accepted and stores v2. The
`CONFIRM` read of reading 1 raises `StoreUnavailable`. Reading 2 asks `CONFIRM`, which is true. The
commit returns; the caller holds v2; the hook receives the `Replace` activity once.

Example, unconfirmed: the same, and the `CONFIRM` read of reading 2 raises too. The caller gets
`CommitUnconfirmed`; over the HTTP API, 503 `unavailable`. A `GET` shows v2. The hook received
nothing; the relay sends the stored `Replace` on its next round.

## Invariants

| Id | Invariant | Kind | Example | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 | Once the store accepted a commit's update request, a store fault of its confirmation reaches the caller only as `CommitUnconfirmed`, never as a plain `StoreUnavailable` | history | holds: two faulting readings raise `CommitUnconfirmed`; breaks: today, one faulting reading raises `StoreUnavailable` for a stored write | create, update, replace, delete, bulk (each batch of a batched commit) and internal (the toolkit's own commits through a session): all by `Transaction.commit` → `CommitRequest.send`, the one path (S-3). A write that reaches the store without a commit has no confirmation and is not under this invariant | service, `P/commit_request.py` | task 1.2: case b) over add (create), replace (update, replace) and remove (delete) on a session, which is also how the toolkit's own commits are made (internal); case f) for a batched commit (bulk) |
| INV-2 | The hook receives the activity of one commit at most once, and never of a commit that raised | history | holds: one fault, the hook's list has one activity; breaks: a second reading that published after the first had, or a publication before `CommitUnconfirmed` | create, update, replace, delete, bulk and internal: each publishes only in `CommitRequest.send`, after its reading returns true; no kind publishes elsewhere | service, `P/commit_request.py` | task 1.2, on a session, which is also how the toolkit's own commits are made (internal): case a) (once, over add, replace and remove), cases b) and c) (never after a raise); case f) for a batched commit (bulk) |

Both rows are proposed by the planner (`inputs/qa.md`); the planner could not ask the owner. The
owner's yes to building, the precondition of `tasks.md`, is asked together with these two rows and
confirms them; a change to a row is a revision of this PLAN before task 1.1.

## Error matrix

After the store accepted the update request. "Hook" is `on_commit`.

| # | Reading 1 | Reading 2 | The caller gets | Stored | Hook |
|---|---|---|---|---|---|
| 1 | `CONFIRM` true | not run | returns | yes | once |
| 2 | store fault | `CONFIRM` true | returns | yes | once |
| 3 | store fault | `CONFIRM` false, the diagnosis raises | that `Conflict`, `KeyConflict` or `InUse` | no; or stored and then overwritten (row 7) | not called |
| 4 | store fault | store fault | `CommitUnconfirmed`, a warning logged with step `commit-unconfirmed` | not known; yes when the request was applied | not called |
| 5 | `CONFIRM` false, then a store fault in any later read of the same reading (the `CONFIRM` without the activity, the diagnosis, or the read of the activity after it) | complete | what reading 2 says: row 2, 3, 7 or 9 | as reading 2 says | as reading 2 says |
| 6 | `DatabaseGone`, or any error that is not `StoreUnavailable`; or a store fault, with that error in reading 2 | not run, or raises that error | that error, unchanged | not known, as today | not called |
| 7 | store fault | applied, and overtaken by another writer before reading 2 | the answer a reading gives an overtaken commit today. Another graph of the commit still holds its token (a commit of several roots): returns, published exactly when its activity is stored. No graph holds it (a commit of one root): a `Conflict`, the false conflict `CommitRefusals.diagnose` documents | was stored, then overwritten | as today: once, or not called with the false conflict |
| 8 | store fault, after the consumer's `RemovalRefusal.in_use` ran in the diagnosis | complete | row 2 or row 3; `in_use` may run twice | as reading 2 says | as reading 2 says |
| 9 | store fault | `CONFIRM` false with the activity and true without it: a commit of removes only whose roots another writer had already removed (`_confirmed` returns false) | returns, as today | nothing was written | not called, as today |

Before the update request is sent, and when the update request itself fails, nothing changes: the
error of today (No-gos).

Row 7 is not new: a commit overtaken between its update and its one reading gets the same answer
today (`tests/unit/persistence/test_session_activity_adversarial.py`, "an overwritten commit is
recorded, not published and conflicts"). What this change adds is time for it to happen (RISK-6).

Row 8: `in_use` builds a refusal from rows it is given and may read; it writes nothing, so a second
run only costs its reads.

## Risks / Trade-offs

- **RISK-1** A store that is down for longer than one read ends in `CommitUnconfirmed` although
  reading again later would settle it; so does a fault that reading again cannot cure (a store
  fault is also a 401, a 403 or a redirect of the store). Likely in a real outage, and harmless:
  the answer is true, and the caller reads once the store is back. The cost is time: when both
  reads time out, the caller waits two read timeouts (30 s each by default) where it waits one
  today, and for an unreachable store each read already makes the HTTP adapter's connection
  attempts (`max_attempts`, 3 by default). Accepted; no pause and no setting is added (No-gos).
- **RISK-2** A caller that takes any `StoreUnavailable` for "nothing was sent" is wrong today and
  stays wrong unless it reads the class or the page. Likely for HTTP clients, which cannot see the
  class. Mitigation: the page of D-5; the problem type is the owner's question (DEC-2).
- **RISK-3** Scope trap: handling a fault of the update request "while here". It needs a different
  answer (the store may still be applying the request) and is a no-go. Do not add it.
- **RISK-4** `rdf_persistence/core/domain/exceptions.py` is an input of the generated manifests
  (S-12), so every pytest session in the builder's worktree stops until `make generate` runs. The
  builder works in a worktree of its own and runs it there (`tasks.md`, task 1.1).
- **RISK-5** A new public name changes three generated records: the manifests, the public-surface
  snapshot and the reference partials. Each has its make target, named in task 1.1; a diff in them
  beyond the one name is a stop. The count `NAMES` of `tests/unit/package/test_public_surface.py`
  is written by hand and goes from 181 to 182.
- **RISK-6** A stored commit of one root that another writer overtakes before reading 2 is
  answered with a `Conflict` (row 7). Today that needs the other writer inside the gap between the
  update and the one reading; with a second reading it can also be inside the first, failed
  reading, up to a read timeout long. Unlikely (a store fault and a second writer of the same root
  in the same seconds), and the outcome is the one a later writer already causes today: the
  caller reads again and finds the other writer's value, the activity is stored and relayed, the
  hook is not called. Before this change the same case answered a store error. Accepted; the
  diagnosis is not changed (No-gos).

## Open Questions

For the owner; the plan stands on the recommendation until answered (`inputs/qa.md`).

1. A problem type of its own for "sent, outcome unknown" over the HTTP API, GraphQL and MCP?
   Recommended: no (DEC-2, option F).
2. Is a fault of the update request itself part of this change? Recommended: no (No-gos, RISK-3).
3. Are INV-1 and INV-2 the facts that must stay true, as worded? Recommended: yes. The gate leaves
   this gap open until the owner answers (`evidence/clarity-gate.md`).
