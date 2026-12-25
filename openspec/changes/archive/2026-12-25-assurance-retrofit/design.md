> Derives from: [`proposal.md`](proposal.md) (EPIC `assurance-retrofit`), DEC-1 to DEC-10.

# Design: assurance for access and data integrity

## Context

Four facts must stay true (proposal, DEC-9). Today tests exercise them, but no runtime condition
states them, the store suite has no case for the scoped read, and `make mutation` mutates no
access, persistence or tenancy service except `tenant_move.py`.

Where each fact is decided today:

- commit: every add, replace, remove and cascaded removal is kept by `Ledger.collect`
  (`persistence/services/commit_state.py`), with its guard;
- access: `AccessRules.require*` (`access/services/access.py`), then the agent's ceiling in
  `AccessPolicy.decide*` (`access/services/policy.py`);
- restore: `_moved` (`tenancy/services/tenant_restore.py`) rewrites the dump and refuses foreign
  graphs before anything is created.

## Goals / Non-Goals

Goals: a named test or contract fails for each broken invariant; the port promises that can be
provoked on every implementation are suite cases; every surviving mutant of the widened selection
is killed or listed as equivalent.

Non-goals: the proposal's No-gos. No change of behaviour for a correct caller.

## Decisions

The EPIC's DEC-1 to DEC-10 hold. The plan adds:

### DEC-11 Contracts sit where every write path meets

Decision: `Ledger.collect` (INV-1), `AccessRules.require`, `require_application` and
`require_tenant_creation` (INV-2), `AccessPolicy.decide`, `decide_verb`, `decide_application` and
`decide_tenant_creation` (INV-3), `decide_verb` also for INV-2, `_moved` (INV-4).
Because: each is a synchronous decision that reads no store, and nearly every write path passes
one of them.
So: no contract on `Transaction`, on a port method or on an adapter. The one path outside them,
`assign` and `change_self` (`collaboration/services/assignments.py`), is an async verb that reads
the store and refuses with its own `prohibits` and `within_ceiling` calls: a test covers it
(task 2.4), no contract.

### DEC-12 The decision methods take contracts although their impact is HIGH or CRITICAL

Decision: `impact` reports `require` HIGH and `decide` CRITICAL (index 606 commits behind HEAD);
they still take a decorator.
Because: the signature, the return and every raise of a correct implementation are unchanged
(DEC-3), and the invariant has no other home.
So: the warning goes to the developer in the closing round; the access tests run after each edit.

### DEC-13 No `.feature` file

Decision: the plan authors no Gherkin scenario.
Because: no behaviour a user can see changes; the facts are already scenarios of `rp-access`,
`rp-aggregate-store` and `rp-tenancy`.
So: the new tests carry `spec` markers for those requirements.

### DEC-14 The planner wrote the two spec deltas itself

Decision: inline, not by a subagent (`epic-planning` asks for one at LARGE).
Because: two short deltas; a briefed subagent would cost more than writing them.

### DEC-15 A decorated function only delegates

Decision: `collect`, `require*` and `decide*` keep their signatures and docstrings and hand their
body to an undecorated private method (`_keep`, `_require…`, `_decide…`), which the contract
wraps from outside. `_moved` already only calls `rewrite` and `check_graphs`.
Because: mutmut 3.8.1 makes no mutant in a decorated function, so a contract on the body would
take exactly the guarded code out of the mutation run.
So: the private methods are mutated, and a mutant that breaks an invariant dies on the contract.

## Algorithm / approach

A contract condition is a typed, named module function (`mypy` checks it), pure, with
`enabled=True` and a description that starts with the invariant id.

```python
def _guards_the_version_read(self, graph, read_at, parts) -> bool: ...  # a precondition
    # read_at is None -> parts[0] == absent(graph, len(self.roots))
    # else            -> parts[0] == at_version(graph, read_at)

def _no_prohibition_applies(self, caller, access, target_iri, action) -> bool: ...
    # no Prohibition of caller.principal on the tenant or the target's graph names the action,
    # or names read while the action implies read. Read from access.prohibitions directly.

def _a_grant_or_role_permits(self, caller, access, target_iri, action, relations) -> bool: ...
    # allows(permitted_actions(...), action), or action != read, the assignee relation is named
    # and action is in relation_actions(...)

def _a_global_role_permits_on_application_data(self, caller, action) -> bool: ...
    # require_application: allows(system_actions(caller), action)

def _a_creator_role_is_held(self, caller, creator_roles) -> bool: ...
    # require_tenant_creation: "*" in creator_roles, or caller.global_roles shares one with it

def _agent_is_listed_for(self, caller, action) -> bool: ...
    # no agent, or the action (read: any action) is in self._agents.ceiling_of(caller.agent)
def _agent_is_listed_to_modify(self, caller) -> bool: ...
    # for decide_tenant_creation, which has no ``action`` argument

def _only_minted_graphs(result, tenant, iris) -> bool: ...    # no default graph; every graph
    # is meta, registry, provenance, stamps, an aggregate or a loaded graph of the tenant
```

A condition reads the facts (grants, prohibitions, ceilings, graphs); it does not call the
method it guards. The INV-1 condition reuses the guard builders, so a builder that drops the
version passes it; the batch property (task 1.4) is what catches that. Each invariant has a test
that states it without the condition's helpers.

Port rows: the error and postcondition promises of the six ports' docstrings were compared with
their suites (2026-12-23). Two have no case and can be asked of every implementation:
`Store.query_within` (empty `graphs` is `ValueError`, an answer past `max_bytes` is
`QueryRefused`, only the named graphs are read) and `FileStore.write_from` / `read_into` (the
bytes come back, a missing blob is `NotFound`). The other promises are cases already, or are left
out with the reason: `Catalogue.search` reflecting every earlier commit, and the reader's
transaction effects (`find` and `file_content` after a removal, the version dependency), which
need a transaction the suites do not hold and are tested on the real classes; `StoreUnavailable` and `IdentityUnavailable`
(no portable way to provoke them); `file_content`'s `PayloadTooLarge` and missing-blob `NotFound`
(the testkit's reader holds bytes, not a sized file in a blob store; the real reader's own tests
cover them); `any_hidden_referrer`'s `RuntimeError` for a reader without a root (a property of
how each reader is built).

Suite coverage: a unit test holds the table of implementations and the test module that runs each
one's suite, and fails when a class of the package has every public method of a port and is not
in the table or the exclusions (`NoIdentity`, `GuardedCatalogue`, `ToolkitStore`, `TracedStore`:
each refuses or passes through).

Mutation: one selection in `setup.cfg`, adding `access/services/*`, `persistence/services/*` and
`tenancy/services/*` with `tests/unit/access`, `tests/unit/persistence` and `tests/unit/tenancy`.
One theme is run with `uv run mutmut run "rdf_persistence.<theme>.*"`.

The `fermut` trial (DEC-8) runs before any survivor is triaged: `fermut` 0.10.0 on the lines
this change touched in `rdf_persistence/access` (the delegated bodies of DEC-15 among them)
against `tests/unit/access`, the themed layout, compared with `mutmut`'s mutants of the same
functions on those lines. It is chosen only when the run completes on that layout, both tools
made at least one mutant there, and both leave the same survivors (by line). Then add
`tests/mutate_changed.py` and `make mutate-changed`; else keep `mutmut` alone.
`evidence/fermut-trial.md` records the counts and both lists.

Idempotency: a condition reads and changes nothing, so evaluating it twice equals once.

| Anti-pattern | Do instead | Why |
|---|---|---|
| A condition that calls the code it guards | State the fact from the inputs | Both would be wrong together |
| A condition that asks the store | A test against the port | It runs on every call and can fail for I/O |
| A lambda condition | A typed named function | `mypy` skips lambda bodies |
| Weakening a condition or a test to kill or hide a mutant | Add the missing test, or list the mutant as equivalent with why | The run would stop telling |
| A new exception type for a case a caller can cause | It is not a contract; keep the existing refusal | No public interface breaks |

## Invariants

| Id | Invariant | Kind | Example (holds; breaks) | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 | A commit of several aggregates of one tenant applies every change or none; a stale version refuses it | history | Two replaces with current versions both apply; one stale version and neither does | create: `add_graph`; update: `replace_graph`; replace: `replace_graph`; delete: `remove`; bulk or import: none (a restore creates a new tenant, INV-4); internal: the cascade's `_remove_read` | `Ledger.collect` | one property over batches of add, replace and remove with at most one stale or taken root; one test of a part changed between discovery and commit |
| INV-2 | Denial wins, and what is not permitted is denied | state | An editor replaces a book; a prohibited editor, or a caller with no grant, is refused | create, update, replace, delete: `AccessRules.require`; bulk or import: `require_tenant_creation`, `require_application`; internal: a workflow move, `decide_verb` (its own `prohibits`), `assign` and `change_self` (their own `prohibits(modify)`), and the cascaded delete, which asks `prohibited_targets` for the action itself (DD-31, unchanged) | `access/services/access.py` | one property per `require` method over drawn grants, prohibitions and roles; one for `decide_verb`; one test of `assign` and `change_self` with `modify` prohibited; the existing cascade prohibition tests |
| INV-3 | A service agent is allowed an action only when its user is and the policy lists it for the agent | state | An agent with `modify` acts for an editor; an unlisted agent, or one acting for a viewer, is refused | create, update, replace, delete: `decide`; bulk or import: `decide_tenant_creation`, `decide_application`; internal: a workflow move, `decide_verb`, and `assign` and `change_self`, which write after `decide(read)` with `within_ceiling(modify)` | `access/services/policy.py` | one property per `decide` method over drawn ceilings and users; one test that a read-only or unlisted agent can neither assign, take nor drop |
| INV-4 | A tenant restored under a new id has every quad in a graph minted for that tenant, and a failed restore leaves no tenant | history | A clean dump restores; a quad in a foreign graph, or a failure at any step, leaves no access record | create, update, replace, delete: none; bulk or import: `TenantRestore.restore`; internal: none | `tenant_restore._moved` | one property over drawn dumps; one test that fails each step of `restore` in turn |

A write of the access record that did not apply leaves the database and bucket for the start-up
sweep (documented); no record means no tenant. A record write that applied and then failed to
confirm leaves a complete tenant although `restore` raised: see RISK-5.

## Error matrix

| Case | Raised | Detected by | Fallback |
|---|---|---|---|
| A version is stale or a graph is taken | `Conflict` (unchanged) | the commit's confirmation | nothing written; the caller reads again |
| A caller is prohibited or not permitted | `Forbidden` or `NotFound` (unchanged) | the decision | nothing written |
| A dump holds a foreign or default graph | `InvalidBody` (unchanged) | `check_graphs` | nothing created |
| `query_within` with no graph; an answer over `max_bytes` | `ValueError`; `QueryRefused` | the store | none |
| A contract is broken (a defect in the toolkit) | `icontract.ViolationError`, an `AssertionError`; over HTTP a 500 | the contract | none: fix the defect; a precondition stops before the write, a postcondition of a decision before anything is written |

## Risks / Trade-offs

- RISK-1: a condition stricter than the code refuses a correct call in production.
  Mitigate: each condition states only what the implementation already guarantees; the whole unit
  and feature suites run with it on.
- RISK-2: the widened selection is slow and noisy.
  Accept: run by hand per theme, never in a gate.
- RISK-3: the number of survivors is unknown, so stage 5 may outgrow one builder per theme.
  Mitigate: one task per theme; the lead splits a theme by module when its first run lists more
  survivors than one brief holds; no survivor is dropped unrecorded.
- RISK-4: decorators on `require` (HIGH) and `decide` (CRITICAL) run on every decision.
  Accept: about 1.5 µs per condition (skillery's figure, not measured here).

- RISK-5: INV-4's "a failed restore leaves no tenant" does not hold when the access record's
  write applies and its confirmation or response is then lost.
  Accept: the tenant is whole (record, database, bucket), and closing the gap changes the
  commit protocol, which is not this change.

## Open Questions

None.
