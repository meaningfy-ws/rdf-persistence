# EPIC: OpenFGA as a second source of a caller's roles

Parents: `fine-grained-access` (`openspec/changes/archive/2026-12-19-fine-grained-access/proposal.md`,
DEC-1, DEC-10, DEC-11; stage 3, cut 2026-12-19) · `rp-access` ·
ADR-009. Kind: development. Starts after: none. **Delivery waits for a consumer's request** (DEC-6).

## Appetite

MEDIUM: one new capability (a role source port and its OpenFGA adapter) with tests and docs;
access and tenancy touched lightly.

## Why

A deployment that runs OpenFGA, or will later need roles that flow through relationships, has no way
to plug it into the toolkit: roles come from the access records only. The owner ordered this shaped
and planned (2026-12-23). No consumer has asked for it yet, so it is planned and not delivered
(DEC-6).

## Kind

`development`: it adds one new capability, a role source port and its OpenFGA adapter.

## Solution outline

The access policy may carry a **role source**. The access record stays the only place grants are
written. The toolkit copies each tenant's grants to the source after every write, and at each request
asks the source to confirm the caller's grants before the policy decides. The policy still decides:
actions, Prohibitions, agent ceilings and slot rules do not move. OpenFGA is the one adapter,
installed by an optional extra and passed in by the composition root.

**Success:** with OpenFGA as the role source, every cell of the toy library's permission matrix
decides as with the access records; without a role source, behaviour is unchanged.

**Demo:** switch the toy service to OpenFGA; a member reads a book; remove the grant and the next
request is refused; stop OpenFGA and the request answers 503.

## Key decisions

- **DEC-1** The access record stays the only record of grants; the source is fed one way from it.
  Because: one owner per fact (`fine-grained-access` DEC-1). So: no route reads or writes grants in
  the source's terms. Not: two-way sync.
- **DEC-2** A source only confirms: the effective grants of a caller are the record's grants that the
  source also holds. Because: a revocation racing a resync, a crash or a missed writer can then only
  leave fewer roles. So: the caller's grants are filtered, never added to; revocation takes effect
  with the record. Not: the seed's "revoke in the source before the record".
- **DEC-3** The role source is attached to the policy (`with_role_source`), which already reaches the
  request check and the tenancy. Because: no new keyword or setting selector to thread through
  `install_service`, the kit and `Tenancy`. So: the composition root builds the adapter; none means
  today's behaviour.
- **DEC-4** After the record is stored, a failed sync is logged at ERROR and the write succeeds; the
  next write or start-up repairs it. Because: DEC-2 makes the lag safe, and a 503 on a stored write
  invites a second tenant or a skipped assignee release. So: no writer raises on the source. Not:
  answering 503 for a stored write.
- **DEC-5** At request time a source that cannot answer refuses the request as unavailable (503).
  Because: falling back to the record would hide an outage of the configured source. So: no fallback.
- **DEC-6** Plan only: delivery waits for a consumer's request. Because: no consumer asks, and a
  source fed from the records changes no decision; the owner: "Accept all six, plan only"
  (2026-12-23). So: no task starts until a consumer that runs OpenFGA or needs relation roles asks,
  and the code facts and impact lines are then read again. Not: delivering now.
- **DEC-7** Roles derived from relationships are out. Because: they need a story of their own. So:
  an EPIC of their own. Not: a relation model in this one.

## Rabbit-holes

- Asking the source to list what a caller holds: listing is truncated by the server. Ask it to
  confirm the grants already read from the record.
- Using tenant and graph IRIs as OpenFGA ids: they may not fit the id rules. Hash them.
- The OpenFGA server and Python SDK behaviour is assumed until the spike; the spike comes before the
  adapter.
- `oversized-modules` and `listing-query-cost` move files: re-read the named files at delivery start.

## No-gos

- Roles derived from relationships: an EPIC of its own when a story needs them (DEC-7).
- Decisions, Prohibitions, ceilings or slot rules in OpenFGA; two-way sync; tuples written by a
  consumer; caching of the source's answers; a policy UI.
- A second adapter.
- Whole-record computations (tenant listing, assignable principals, assignee release) stay on the
  record.
- Anything in a consumer repository.
- Related open issues, not taken: #752, #742, #978, #963, #489, #950, #515, #863, #946, #1006, #1056
  (reasons in `inputs/issue-triage.md`).

---

## What Changes

- A role source port; `AccessPolicy.with_role_source`; the request check and collaboration's lookup
  of another principal confirm grants through it.
- Grant writers copy a tenant's grants to the source; start-up copies every tenant's.
- A new error, `RoleSourceUnavailable`, answered as the existing unavailable problem (503).
- An OpenFGA adapter, its settings group and the optional extra `openfga`.
- Docs: `howto/access.adoc` (also states that a frozen slot freezes its link, not the content of a
  part whose class has no rule), `architecture/access-control.adoc`, `adr/adr-009-access-engine.adoc`,
  `adr/index.adoc`, `questions.adoc`, `architecture/index.adoc`,
  `architecture/open-decisions.adoc`. No new page.

No breaking change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-access`: an optional role source confirms the grants of the access record.

## Impact

`rdf_persistence/access/` (ports, rules, policy, adapter, settings schema), `tenancy/services/`
(access records, tenant create, delete, restore), `api/entrypoints/` (request check, collaboration,
start-up), `testkit/containers/`, `pyproject.toml` (extra `openfga`, dependency `openfga-sdk`).
