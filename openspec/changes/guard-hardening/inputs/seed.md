# Seeds of guard-hardening (secondary; never deleted or groomed)

Captured 2026-11-29 from the lead's brief to the planner (owner away).

- Change id `guard-hardening`; appetite SMALL to MEDIUM, planner's judgement; internal (toolkit
  correctness), no consumer need.
- Issue #533 *GuardContext: a hand-built context silently guards nothing*: options (1) fail closed
  until a commit-side checker is wired, (2) warn once, (3) keep as is; GitNexus impact HIGH; map
  every construction site.
- Issue #517 *Nesting guard: `_require_nested_alike` does not `rely_on` the nested heads it
  reads*: fix and test (two transactions, `Conflict` on commit, on fakes and on Fuseki).
- Issue #516, first item only: the cascade's service-written check (D-16 / DEC-13) moves from the
  router into `Collaboration.delete_cascade`, after its `max_roots` bound. The rest of #516 is out
  of scope.
- Context read: `archive/2026-11-29-floor-behaviour-fixes/design.md` ("Full review", L1-1, L1-2);
  `archive/2026-11-29-generic-api-collection-routes/design.md` (Stage 1 and 2 challenge, D-16).
- Owner rules for the activity: R-0005 (gate ≥ 8.8 accepted, gaps folded in), R-0002 (risk by the
  general questions), R-0003 (success and failure stated, and how checked, before the work),
  R-0012 (a todo in tasks.md per open issue).
