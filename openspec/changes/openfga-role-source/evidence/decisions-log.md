# Decisions log of openfga-role-source

- 2026-12-23: the gate's run 1 came before the plan attack, in the order the dispatch named them.
- 2026-12-23: after the attack the design dropped the pinned model id (a model only gains
  relations), split batch checks, bounded the start-up pass and added a store name prefix.
- 2026-12-23: closing round · answered. The owner, on the item: "Accept all six, plan only"
  (`inputs/qa.md`, Q1 to Q6): DEC-2 and DEC-4 are decisions, no longer assumptions; DEC-6 and DEC-7
  added; INV-1 to INV-3 and the six scenarios confirmed; RISK-1 to RISK-7 accepted.
- 2026-12-23: the coordinator asked for a third gate run, by `gate-runner` as the independent reader
  (the method allows two, and run 2 was self-scored).
- 2026-12-23: after run 3 the design took one fixed OpenFGA model in place of a relation per role.
  INV-2 therefore reads "the record's grants", the wording the owner was asked about and confirmed;
  the earlier row text ("sourced grants of the declared relations") named a filter that no longer
  exists. The planner judges it the same fact. RISK-6 now names the tenant list's
  `allowed_actions`, a sharper statement of the accepted risk, not shown to the owner again.
- 2026-12-23: the owner, relayed by the coordinator: "I'm fine to merge is they are shaped or
  planned", then "I'm okay with 8.7" and higher. The plan pull request is merged on a logged gate of
  8.7/10 or more. Merging starts no delivery (DEC-6).
- 2026-12-23: after run 4, INV-2 was made precise: "with the source reachable" became "its sync
  succeeded (the source up and accepting)", with a failed sync or drop logged, as DEC-4 already
  says. A narrower wording than the owner confirmed, not shown to the owner again.
- 2026-12-23: the earlier design (D-7 of `design.md` and § 3 of `tasks.md` in
  `openspec/changes/archive/2026-12-19-fine-grained-access/`) is superseded: it revoked in OpenFGA
  before the record write, listed objects, gave each role a relation and added a selector setting.
  Its race (a slow resync re-adding a revoked tuple, a crash leaving it for good) is closed by
  DEC-2.
