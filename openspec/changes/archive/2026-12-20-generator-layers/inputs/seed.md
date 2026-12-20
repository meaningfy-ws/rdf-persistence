<!-- SECONDARY INPUT: preserved, never groomed. Not shaped yet: no proposal.md. -->

# Seed of generator-layers

**Origin:** `module-size-and-layers` DEC-7, follow-up **F3** (#818), which asked for one EPIC and
waited for `generator-boundary` (delivered and archived 2026-12-05). Named as an EPIC candidate by
the portfolio review of 2026-12-18 (`../../README.md`, § The portfolio review), which adds the
generator's review floors: they edit the modules F3 splits, so each module is touched once.

**The need:** `rdf_persistence_generation/` outside `uml/` gets the four layers
`entrypoints > services > adapters > domain` with an import-linter contract, as `uml/` has, and
each of its seven modules over 300 lines is split by concern (about 3,157 lines, #818).

**Issues it takes:**

- #818 (F3): the layers and the splits.
- #629: the UML converter's floors, first of all the missing contracts inside its split packages.
- #695: the floors of `generation-across-targets` (the feature test split by rule, and the rest).
- #698, item 1: `ToolkitTypescriptGenerator.source_folder` set after construction.

**Appetite (the issue's estimate):** LARGE.

**Waits for:** nothing merged. Every task edits an input of an `rp-manifest.json`, so its builders
work in their own worktrees and run `make generate` there (`AGENTS.md`, guards for builders).
It should not run beside `client-for-servers` stage 1 or the fix session for #1046 and #1058,
which edit the same generator extensions.

**Questions for its shaping session:** the module map; whether the floors of #629 and #695 are
one stage or ride with each split; which generated outputs must stay byte-identical.
