# Hand-over: generator-boundary, after stage 1

## Done
Stage 1 "the line, checked" (tasks 1.1 to 1.7), PR into `develop` (`refactor: draw the generator's
line to the library`), merged with `--admin` on the local gates (the owner, DD-10).

- The generator imports the library only across `rdf_persistence_generation/library_interface.py`;
  `tests/generator/unit/test_library_interface.py` finds no breach (`KNOWN_BREACHES` is gone).
- The manifests record the seven `READING` modules as their library inputs (five new).
- `schema_structure.py` went from 952 to 702 lines: 22 generator-only names now live in
  `rdf_persistence_generation/schema_reading.py`, 16 library-only names in
  `rdf_persistence/schema/services/served_structure.py` (not an input), and the three listing
  readers and the listing's reserved names joined it from `listing.py` (DD-7).
- The facade exports `iri_types` and `aggregate_keys`; their old deep path warns for one minor
  release.
- No generated output changed but the manifests' `inputs`, `public-surface.json` and the
  `public-api.adoc` / `python-api.adoc` partials (DD-4, DD-10, accepted by the owner).

## Decided since the PLAN
DD-1 to DD-10 and the stage-1 review and gate entries (design.md, `## Delivery decisions`). The
owner's: DD-2 (MWBv2 checked first: it imports none of the moved names), DD-4 (the two facade names
and their generated reference), DD-9 (stage review by P-0005: one L2+L3 pass and the checker; the
full review runs once after stage 3), DD-10 (merge on local gates, `--admin`, no CI wait).

## Gates (stage 1)
- `make check-all` red on the first run (3 failures this stage caused; one fix pass), green on
  `46f09a804`: unit 11,438, feature 382, generator 2,798; quality, spec, docs, examples.
- After the last rebase onto `a53034197` (#836 to #838): the stage rule, no dangling imports,
  `check-generated`, `check-architecture`, `check-quality`, `check-map` and 13 targeted test files
  green (P-0049, DD-10).
- Review L2+L3: 0 Critical, 4 Warning, 10 Suggestion, all under the floor. Checker: met=5,
  not_met=0 (`make check-docs` green); its two notes: the Roadmap line (ticked at close) and the
  two `ABSENT` entries in the changelog (S-L3-1).
- GitNexus: reindexed and `detect_changes` run before the close's rebases (159 symbols, all in the
  moved modules, their importers and tests, and generated files develop changed); not re-run after
  the last rebases, which added only the `shacl` re-point.

## Open
- Under the floor from the stage-1 review (`tasks.md` open issues): harden the boundary test
  (W-L2-1 to -3), pin the converter's `SHOWN` (W-L2-4), rename the listing's `ABSENT` (S-L3-1,
  DD-8), RISK-8's `listing.py` reach (S-L3-3), `TESTKIT_ONLY`'s package match (S-L3-4). Cheapest
  folded into stage 2's first brief (2.1 touches the same test file's neighbours).
- `make refresh-surface` and the committed snapshot disagree on three `collaboration` entries (DD-4).
- One builder ran `pkill -f` on the shared machine (1.4); `AGENTS.md` now forbids it (develop's
  guard, kept in the rebase).

## Next: stage 2 "roles and workflows from the model"
1. 0.2's B5 half: B5's stage 1 is on `develop` (#838, `a53034197`): `access/services/policy_file.py`
   exists. Read it and B5's `rp_access.yaml`; fold any drift into D-5, D-6 (`RoleDefinition` gained
   an optional `relation`, and the UML converter accepts it); add `access.services.policy_file` to
   `LOADERS` in 2.1 (DD-1).
2. Stage start: rebase on `develop`, `make reindex` (ask the coordinator session for the slot),
   then 2.1 to 2.7 in series; each builder in its own worktree (the lead runs
   `uv sync --all-extras` there) running `make generate` (every task edits an input). Brief file
   pattern: this stage's `temp/brief-common.md` (not committed): the guards word for word, the
   no-`pkill` item, the report shape, `rules.py load --activity coding --brief` pasted verbatim.
3. Overlap: `docs-client-side` also edits `rp-manifest.json` and generation steps; second to merge
   rebases (P-0003: take develop's manifests, regenerate once).
