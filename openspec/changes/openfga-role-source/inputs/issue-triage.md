<!-- SECONDARY INPUT: preserved, never groomed. The EPIC (proposal.md) is the primary truth. -->

# Triage of the open issues

Read on 2026-12-23 from `gh issue list --state open --limit 200` (35 open), by title and, where the
title named access, roles or policy, by content. No issue was commented on, edited or closed.

**In scope: none.** No open issue asks for OpenFGA or for a second role source. The need comes from
the seed (stage 3 of `fine-grained-access`).

## Out of scope, named in the No-gos

| Issue | About | Why it stays out |
|---|---|---|
| #752 | a class's writes limited to a role | a policy rule, not a source of roles; roadmap trigger |
| #742 | a key conflict discloses a hidden holder | a disclosure question waiting for the owner; unrelated to where roles come from |
| #978 | comment listing answers with audience roles | belongs to collaboration |
| #963 | the cost of `held_by` | listing cost, delivered by `listing-query-cost` |
| #489 | membership rules beyond equality | a collection rule operator |
| #950 | routes for the sweep and application data | deferred collaboration routes |
| #515 | the in-use guard and a batch's pending writes | write guard |
| #863 | `Tenancy` passes through its catalogue and documents | this EPIC does not touch the `Tenancy` constructor |
| #946 | `install_service` takes 23 keywords | this EPIC adds no keyword (DEC-3) |
| #1006 | name each refused field in a 422 | problem documents |
| #1056 | live events over several processes | events |

## Unrelated

Review findings under the floor, performance, tests and tooling: #1206, #1203, #1199, #1198, #1193,
#1174, #1156, #1133, #1112, #1105, #1101, #1073, #1057, #1053, #1052, #1051, #1050, #971, #969,
#949, #947, #818, #698, #695, #629, #497, #252, #235, #125.
