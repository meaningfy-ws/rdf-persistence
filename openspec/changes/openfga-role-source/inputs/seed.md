<!-- SECONDARY INPUT: preserved, never groomed. Not shaped yet: no proposal.md. -->

# Seed of openfga-role-source

**Origin:** stage 3 of `fine-grained-access`, cut on 2026-12-19 by owner decision ("apply the
recommended cuts and order changes") so that the two delivered stages (#930, #994) could be
archived. The portfolio review of 2026-12-18 had parked it: no consumer asks for it.

**The need:** OpenFGA as a second source of a caller's roles behind the one access policy, fed one
way from the access records, for a deployment that already runs OpenFGA or later needs roles that
flow through relationships.

**Trigger to shape it:** a consumer needs roles derived from relations, or runs OpenFGA already.

**Where the design is:** the archived `fine-grained-access`: `proposal.md` DEC-10 and DEC-11,
`design.md` D-7 with RISK-6 and RISK-8, `tasks.md` § 3 (tasks 3.1 to 3.6, never started, kept
there word for word) and `inputs/qa-2026-12-05.md`. They were planned on the code of 2026-12-05
and are re-read before use.

**Todos that came with the stage** (from the archived `tasks.md`, § Open issues):

- Roles that flow through relationships in OpenFGA (seed Q-7 of `fine-grained-access`): the reason
  OpenFGA was kept; an EPIC of its own when a story needs it.
- Security N1 (DD-29): a frozen slot freezes its link, not the content of a part whose class has
  no rule. It was to be stated in `howto/access.adoc` with stage 3's docs; it is not stated yet.

## The requirement that left the delta (verbatim, never merged into `rp-access`)

### Requirement: An alternative role source agrees with the access records

If OpenFGA is configured as the role source, the roles it returns SHALL be fed only from the access
records, one way; Prohibitions, actions, ceilings and slot rules SHALL still be decided by the
policy; and every cell of the toy library's permission matrix SHALL get the same decision as with
the access records. A revocation SHALL take effect in OpenFGA before the access record changes;
every writer of grants, tenant creation included, SHALL sync; a failure SHALL leave fewer roles,
never more.

#### Scenario: the permission matrix under both sources
- **GIVEN** the toy library's roles, grants and prohibitions, synced to OpenFGA
- **WHEN** every cell of the permission matrix is decided with each source
- **THEN** every decision is equal

#### Scenario: a grant change counts at the next decision
- **GIVEN** OpenFGA as the role source
- **WHEN** a grant is removed through the grants endpoint
- **THEN** the next request by that caller is decided without it

#### Scenario: OpenFGA unreachable
- **GIVEN** OpenFGA as the role source and OpenFGA stopped
- **WHEN** a caller makes a request
- **THEN** the request is refused as unavailable, never allowed
