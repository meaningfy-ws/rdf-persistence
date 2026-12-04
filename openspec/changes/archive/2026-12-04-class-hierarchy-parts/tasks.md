> Derives from: EPIC `class-hierarchy-parts` (proposal.md); issues #669, #673, #670, #693, #694, #691 (triage row 43); need served (AGENTS.md D-12): the first consumer's owned class hierarchy (#669). Decisions: DEC-1 to DEC-8 (proposal.md), D-1 to D-15 and RISK-1 to RISK-5 (design.md), Q-1 to Q-10, A-1 to A-3, Amendment 1 (inputs/qa.md).

Every task: the failing test first, in the tier named (`tests/unit`, `tests/generator/unit`,
`tests/feature`), seen red for the reason the test names; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make lint check-quality` once, after the edited test files are green
(P-0049). Commit body `Refs: class-hierarchy-parts <task> <D-n>`. Builders never commit, never run
`make generate` or `uv sync` in a shared worktree, never run by hand `make test`, `make test-fast`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`, and never wait with
`tail --pid`, `tail -f … | grep -m1` or `timeout`; the lead runs `make check-all` once per stage
before its PR and once after the fix pass (no adapter changes, so no `make test-containers`).
Each stage is one PR into `develop`.

**`rp-manifest.json` inputs.** A task marked **[manifest]** edits an input of an
`rp-manifest.json` (the generator package, `schema_structure.py`, the toy schema): until
`make generate` runs, every pytest session in that worktree stops. Its builder works in its own
worktree, runs `make generate` there after each edit, and the regenerated code goes into the
task's commit. No two [manifest] tasks run at once; stage 1's [manifest] tasks run one after
another.

**Module size.** A task that grows a module past its ceiling (`module-size-and-layers` DEC-3)
puts the new logic in a new module beside it; the old module gains only the call.

**Scenario map.** Every test a task adds, renames or removes gets its row in
`tests/audit/scenario-map.csv` in the same task; each scenario of `specs/` is named by at least
one row by the end of its stage (`make check-map`).

Specs: [gen](specs/rp-generation/spec.md), [store](specs/rp-aggregate-store/spec.md),
[api](specs/rp-service-api/spec.md), [refs](specs/rp-reverse-references/spec.md),
[uml](specs/rp-uml-import/spec.md).

## 0. Before the stages

- [x] 0.1 Wait for `catalogue-port` to merge into `develop` (RISK-2). Then the lead re-reads on
  `develop` every symbol design.md cites (its Context table and D-1 to D-14), notes what
  `_settle`'s replace guard answers for a served subclass through its parent's route
  ([D-7](design.md#d-7)), and amends design.md where a symbol moved. Accept: a line in
  `evidence/delivery.md` "symbols re-read on <sha>", with any amendment named.
- [x] 0.2 Lead: `make reindex`, then GitNexus impact on `after_generate_slot`, `render`
  (pydantic_split), `build_frame`, `Mapper._value`, `Documents._typed_parts`,
  `Documents._double_value`, `Documents._settle`, `referrer_naming.named`, `most_specific`,
  `aggregate_validators._select`, `shared_slots.share`, `RpModel`; a HIGH or CRITICAL goes to the
  developer before stage 1.
- [x] 0.3 Lead: the developer's answer on A-3 is recorded: yes, 2026-12-02 (inputs/qa.md).

## 1. Stage 1: the type follows the part ([D-15](design.md#d-15))

- [x] 1.1 [manifest] `schema_structure.concrete_members` ([D-1](design.md#d-1)) and the Python
  union ([D-2](design.md#d-2)): the members on the target root's view, passed to each module's
  generator; the member imports in the first pass. Tests in `tests/generator/unit/` on a fixture
  schema of two modules: an abstract range with two concrete subclasses, one of them in the
  importing module (the cycle case); a concrete range with one subclass; a `slot_usage` that
  narrows the range; a reference over an abstract range. Assert the field text, and that the
  generated package imports and rebuilds. Then `make generate` leaves the toolkit's generated code
  unchanged. Accept ([gen](specs/rp-generation/spec.md)): "a member declared in an importing
  module", "a concrete range keeps its place first" (on the fixture), "a reference stays an IRI",
  "a range with no concrete descendant is unchanged".
- [x] 1.2 [manifest] TypeScript and OpenAPI components ([D-3](design.md#d-3)), on 1.1's fixture,
  using `concrete_members` on the views they already build over the whole root. Accept: the
  TypeScript and OpenAPI halves of "the union in Python, TypeScript and OpenAPI" (on the
  fixture). After 1.1.
- [x] 1.3 [manifest] The member's dump ([D-13](design.md#d-13)) and the testkit strategies
  ([D-14](design.md#d-14)): the generator's `__rp_member__` mark, `RpModel`'s wrap serializer
  (skipping `_keeps_type` classes), `strategies._slot_values` over the members. Tests:
  `tests/unit/core/` (a marked class dumps `type`; an unmarked one and a `_keeps_type` one do not)
  and 1.1's fixture (dump with `exclude_none`, validate back). Accept: "a dump validates back as
  the same member" (on the fixture); every existing dump test unchanged. After 1.2 and 0.3.
- [x] 1.4 [manifest] The toy additions ([D-11](design.md#d-11)) and the mapper's part class
  ([D-4](design.md#d-4)), one task (the toy's union needs the mapper: attack E), in its own
  worktree. Write the mapper tests in `tests/unit/persistence/` against the toy first; edit
  `books.yaml`; `make generate`; then `Mapper._value`. The enumerating tests that go red (OpenAPI
  families, snapshots, "a class with no subclass", the property tests) are edited in the same
  commit, each named in its body. Accept ([store](specs/rp-aggregate-store/spec.md)): "An owned
  part is read as the class it is stored as", its four scenarios; ([gen](specs/rp-generation/spec.md))
  "the union in Python, TypeScript and OpenAPI" and "a dump validates back" on the toy. After 1.3.
- [x] 1.5 [manifest] The frames ([D-12](design.md#d-12)): `build_frame` over the members' slots.
  Test in `tests/generator/unit/test_ext_jsonld_context.py`: `Book`'s frame nests `checksums`
  under `formats` and keeps `printed_by` at `@embed: @never`. After 1.4.
- [x] 1.6 The write-body part class and the abstract refusal ([D-5](design.md#d-5)), in
  `tests/unit/api/` (the three checks in order, a list `@type`, a type outside the family over an
  abstract range) and a new `tests/feature/class_hierarchy_parts.feature`. Write "a read then a
  replace keeps both kinds" first. Accept ([api](specs/rp-service-api/spec.md)): "A plain JSON
  part is typed by the class it names", its five scenarios. After 1.5.
- [x] 1.7 Docs: the "known limit" sentences out of `architecture/index.adoc` (§Mapper),
  `architecture/generation.adoc` (*Kinds*) and the `mapper.py` module docstring, the rule stated
  ([D-1](design.md#d-1), [D-4](design.md#d-4), [D-13](design.md#d-13)); in the how-to on stored
  data, the SPARQL update that retypes a part stored as an abstract class (DEC-3), with the
  `StoredDataInvalid` text it answers, proved by a unit test in 1.4's mapper test file against an
  in-memory graph; the release note's RISK-1 paragraph (the `isinstance` narrowing). Accept:
  `make check-docs` (checker). After 1.6.

## 2. Stage 2: the rule's other users ([D-15](design.md#d-15))

- [x] 2.1 The strict mode ([D-8](design.md#d-8)): `most_specific(…, unrelated=…)`;
  `aggregate_validators` calls it with its `is_a` relation as `family_iris`; `_most_specific`
  deleted. Tests in `tests/unit/schema/test_specificity.py` (two unrelated types: first by name by
  default, None with `"none"`) and `tests/unit/collaboration/test_aggregate_validators.py` (new: a
  root typed `{A, B}`, `B` taking `A` as a mixin, still refused). Accept: S9; the existing
  validator tests unchanged and green.
- [x] 2.2 `specificity.served_elsewhere`, called in `Documents._settle` when creating
  ([D-6](design.md#d-6)); the OpenAPI create body ([D-7](design.md#d-7)). Tests:
  `tests/unit/schema/test_specificity.py`, the feature file of 1.6 (S7: single, batch, plain JSON,
  JSON-LD with two root types), the OpenAPI test. Accept ([api](specs/rp-service-api/spec.md)): "A
  route serves its class's subclasses as themselves", its two new scenarios, the others unchanged.
- [x] 2.3 Referrers once ([D-9](design.md#d-9)), the `named` unit tests and
  `tests/feature/aggregate_referrers.feature`. Accept ([refs](specs/rp-reverse-references/spec.md)):
  "a referrer stored with two types"; `test_without_narrowing_a_part_that_refers_names_its_aggregate`
  and the other referrer scenarios unchanged.
- [x] 2.4 [manifest] The converter rule ([D-10](design.md#d-10)), `tests/generator/unit/` with a
  two-association model and the abstract-parent model. Accept ([uml](specs/rp-uml-import/spec.md)):
  "One role of a class ranges over one class", both scenarios.
- [x] 2.5 Docs: a section "which class a node is" (the rule, its strict mode, its users: routes,
  mapper, documents, referrers, validators, the create refusal) beside the mapper's description in
  `architecture/index.adoc`; `specificity.py`'s module docstring lists the same users;
  `questions.adoc` gains the question if a new page is made. Accept: `make check-docs` (checker).

## 3. Acceptance

- [x] 3.1 Lead: the acceptance demo (`epic-delivery`), a `@manual` feature
  (`tests/manual/class_hierarchy_parts_demo.feature`, DD-2): S1 to S11 against the toy, the converter
  refusal on its fixture. The developer accepts or lists what is missing. Done 2026-12-04: S2 (HTTP)
  and S10 (CLI) rejected, fixed by 3.3 and 3.4, then accepted (`evidence/acceptance.md`).
- [x] 3.3 Fix stage ([DD-21](design.md)): the plain-JSON read refuses a part `PartClasses.of`
  refuses. Tests: `tests/unit/api/` (`render` as JSON over a graph whose format is typed only
  `lib:Format`: `StoredDataInvalid` naming `Book.formats`; as JSON-LD: the stored type kept) and
  the scenario in `tests/feature/class_hierarchy_parts.feature`. Accept
  ([api](specs/rp-service-api/spec.md)): "a plain JSON read of a part stored as the abstract
  class".
- [x] 3.4 Fix stage ([DD-22](design.md)): S10 through the CLI, a `.qea` built with `QeaBuilder`,
  in `tests/generator/feature/uml_import.feature`. Accept ([uml](specs/rp-uml-import/spec.md)):
  "One role of a class ranges over one class", both scenarios, through `--check`.
- [x] 3.2 Lead: the stage PRs close #669, #673, #670, #693, #694, #691 (`Closes #n`); row 43 of
  `openspec/changes/README.md` marked delivered.

## 4. Follow-ups (R-0012)

- [ ] 4.1 Propose an issue: a consumer's subclass of a toolkit class is not in the toolkit's
  generated union (Rabbit-holes): what it breaks, and when it would matter. Drafted, awaiting the
  developer's decision (`evidence/followup-drafts.md`).
- [ ] 4.2 Tell the first consumer's session, when stage 1 merges, that its slot types change on
  `make generate` (RISK-1), that dumps of union members carry `type` ([D-13](design.md#d-13)), and
  that DEC-4 refuses a subclass created through its parent's route. Drafted, not sent, awaiting
  the developer's decision (`evidence/followup-drafts.md`).
- [x] 4.3 Filed as #785. Propose an issue (attack, unexpected): a JSON-LD node typed as a class but carrying a
  descendant's slot passes SHACL (the closed shape ignores `is_a` children's properties) and the
  mapper then drops the value; true today for `SpecialIssue.theme` on a `Magazine` node.
- [ ] 4.4 Propose an issue (RISK-3), triggered when a schema makes a part member by mixin only:
  its closed SHACL shape refuses the member's own slots. Drafted, awaiting the developer's
  decision (`evidence/followup-drafts.md`).
- [ ] 4.5 Propose an issue (DD-12): a JSON read lists a multivalued slot's values in no set order
  (`Documents.frame` frames an unordered graph), so two reads of the same aggregate may differ;
  decide whether the read sorts them (a behaviour change) or the spec states no order. Drafted,
  awaiting the developer's decision (`evidence/followup-drafts.md`).
- [x] 4.6 Filed as #786. Propose an issue (DD-7, DD-12): `RpModel`'s wrap serializer warns
  `PydanticSerializationUnexpectedValue` ("Expected 7 fields but got 6: Expected `Note`") when a
  `list[Note | MarginNote]` holds a `Note`; the dump is right today, the warning hides real ones.
  Look at it in stage 2, before the full review.

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 0.3 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] 1.7 · [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [x] 3.1 · [x] 3.2 · [x] 3.3 · [x] 3.4 · [ ] 4.1 · [ ] 4.2 · [x] 4.3 · [ ] 4.4 · [ ] 4.5 · [x] 4.6

## Verification

`openspec validate class-hierarchy-parts --strict`; per stage `make check-all` (lead); the clarity
gate ≥ 9/10 logged in `evidence/clarity-gate.md`; the acceptance demo (3.1).
