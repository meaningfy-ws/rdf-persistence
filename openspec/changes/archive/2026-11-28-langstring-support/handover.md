# Hand-over: langstring-support, delivered and archived (2026-11-28)

**Delivered:** stage 1 (#474, "rdflib terms, and one form for decimal numbers") and stage 2
("lang_string", the PR that carries this archive), both admin-merged into `develop` on green local
gates (the owner's instruction). The spec deltas are synced into `openspec/specs/`
(`rp-generation`, `rp-service-api`, `rp-uml-import`); `proposal.md` holds the reconciliation table.

**Stage 2 gates on the final code:** quality all pass; unit 9377; feature 152; generator 2277;
containers (Fuseki) 386. One L2+L3 review: 8 findings, none Critical; W1 to W3 fixed (D-17), the
rest under the floor.

**Decisions to validate:** D-10 to D-18 in `design.md` (the lead's). D-1 to D-8 accepted; D-9 and
D-16 are the owner's.

**Not done, by decision:** the consumer (MWBv2) is not notified (the owner); a read-only check found
it needs only a regenerate. P-0042 (move `main` forward in the release workflow) is outside this
EPIC.

**Notes for the next session:** Serena cannot be activated on a worktree in this CLI (no
`activate_project`), so builders used it read-only against the main checkout; builders sharing a
worktree run pytest with `-p no:rdf_persistence_generation.testkit.freshness` while generator
sources are mid-edit (D-6, D-11). The worktree `.worktrees/langstring-support` is removed after the
merge; its `temp/` probes go with it.
