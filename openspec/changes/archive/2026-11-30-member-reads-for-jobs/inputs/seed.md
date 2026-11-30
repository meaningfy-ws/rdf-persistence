# Seeds of member-reads-for-jobs (secondary; never deleted or groomed)

The EPIC (`proposal.md`) is the shaped truth. This file keeps what it was shaped from:
rdf-persistence issues #527, #536 and #529, copied verbatim with `gh issue view <n> --json
title,body` on 2026-11-29, and the brief of the session (consumer change
`v2-05-target-and-fragments`, appetite SMALL).

## Issue #527: A background job acting as a member cannot read reference collection members

### Summary

A background job that acts as a member (a Hatchet worker, after v0.15's kit without the privileged identity, #410) cannot read the members of a reference collection through the public API, so it cannot see the members a `membership_rule` defines.

### Context

MWB2 change `v2-05-target-and-fragments`, task 3.4 (design.md R1-11), on rdf-persistence v0.20.0. A target version's graph is the union of the graphs loaded for the members of its ontology collection (a `ReferenceCollection`). The re-validation runs in the worker, on an event, as the member whose upload pushed it.

### Current (v0.20.0)

- `ServiceKit.collaboration(authorised)` takes only an `Authorised` answered by `require` or `require_aggregate` ("never one built by hand"); a job has a tenant and a principal, no token.
- `Collaboration.members(collection, deep=…)` and `collections_of(iri)` are the only public reads of members, rule members included, with `hidden_count`.
- `ServiceKit.session(tenant, principal)` gives the job a `Session`, which has no members read.
- Reading `has_part` from the stored collection misses rule-defined members, so a consumer doing that would be working around the toolkit.

### Expected

A trusted job acting as a principal can open a `Collaboration` (or read members) with the same access checks a request gets, e.g. `kit.job_collaboration(tenant, principal)` (an async context manager), or `Session.members(collection, deep=…)` returning a `MemberList`.

### Acceptance

- GIVEN a collection whose `membership_rule` selects two aggregates, one of them unreadable by the principal, WHEN a job acting as that principal reads its members, THEN one member is listed and `hidden_count` is 1.
- GIVEN the same job, WHEN it reads `collections_of` an aggregate held by two collections, THEN both are listed.

### Why the toolkit

Membership (stored and by rule) and the access filter on it are the toolkit's; every consumer with background jobs over collections needs them, and a per-application read of `has_part` would silently disagree with the routes.


## Issue #536: testkit: hide a collection from a member who reads its members

### Summary

The testkit's fakes cannot make a reference collection unreadable to a caller who can read its members (e.g. a prohibition on one collection for one member), so a consumer cannot test the `hidden_count` branch of `Collaboration.collections_of` or `members` without stubbing the toolkit.

### Context

MWB2 change `v2-05-target-and-fragments`, task 2.4: a file's load pushes one event per version of each ontology collection that holds it; collections hidden from the caller (`collections_of(file).hidden_count > 0`) get no event and a warning. rdf-persistence v0.20.0. The only way to reach that branch in a test today is to monkeypatch `Collaboration.collections_of`, which MWB2 refuses (a workaround of our library), so the branch is untested.

### Expected

A testkit way to prohibit one aggregate (a collection) for one principal while the principal keeps reading its members, e.g. a `prohibit(principal, iri)` helper on the fake access store, or documented use of the public access routes in the fakes to set such a prohibition.

### Acceptance

GIVEN two collections holding the same file, one prohibited for the member, WHEN the member's collaboration reads `collections_of(file)`, THEN one collection is listed and `hidden_count` is 1; the same for `members` of the prohibited collection (refused or hidden, as the toolkit defines).

### Why the toolkit

Access and its fakes are the toolkit's; a consumer stubbing `collections_of` drifts from the real behaviour (a renamed `hidden_count` would still pass).


## Issue #529: Collaboration and Session: expose the tenant they were opened for

### Summary

`Collaboration` (and its `Session`) expose no public tenant, and under the flat IRI policy an aggregate IRI does not carry one, so a service that reads a file's blob through a collaboration must be handed the tenant separately (`kit.bucket_of(tenant)`).

### Context

MWB2 change `v2-05-target-and-fragments`, task 2.1 (`version_graph(kit, collaboration, tenant, version)`), rdf-persistence v0.20.0, `aggregate_template=FLAT`.

### Expected

A read-only `Collaboration.tenant` (and `Session.tenant`), the tenant IRI it was opened for.

### Acceptance

GIVEN a collaboration opened with `kit.collaboration(checked)`, THEN `collaboration.tenant == checked.checked_target`.

### Why the toolkit

The collaboration already knows its tenant; every consumer passing it twice risks passing a different one. Not blocking: MWB2 passes the checked tenant.

