# Design: class-hierarchy-parts

> Derives from: EPIC `class-hierarchy-parts` ([proposal.md](proposal.md)); issues #669, #673,
> #670, #693, #694, #691. Decisions DEC-1 to DEC-8 (proposal.md) are cited, not restated; D-1 to
> D-15 below are the planning decisions; questions Q-1 to Q-10, assumptions A-1 to A-3 and the
> attack's amendment in [inputs/qa.md](inputs/qa.md). Appetite LARGE, two stages, after
> `catalogue-port`.

## Context

`rdf_persistence/schema/services/specificity.py` holds `most_specific(view, names, *,
family_iris=None)`: of the class names given, the leaves (no other name's class IRI is in a leaf's
family IRIs); of several leaves the first by name; None for none. `family_iris` lets a caller
supply its own "descends from" relation; by default it is `family` (`schema_structure.py`: the
class then its descendants by `is_a` and mixins; with `concrete=True` abstract and mixin
descendants are dropped, the class itself stays). `served_root` in the same module is the most
specific served root whose family holds a class. Callers today: `Documents` (`served_class`,
`stored_class`), the collections route (`router.py`), `reference_collections.collection_class`,
`referrer_naming.located`.

Where the hierarchy is lost today (read 2026-12-02, and checked by the attack):

| Path | Code | What happens to a subclass part |
|---|---|---|
| Generated model | `pydantic_split.after_generate_slot` keeps the range as the field type; each module is generated from its own module's view (`_generator(path, …)`) | A subclass instance is kept but dumps as the base; a dict validates to the base; the abstract base is instantiable (probe, qa.md) |
| OpenAPI components | `components.py` runs the JSON Schema generator without range descendants | Part items are `$ref` the range, closed |
| Frames | `jsonld_context.build_frame` nests the range's own slots only | A member's own owned part or reference is not framed as one |
| Mapper read | `Mapper._value` → `self._read(self._model(slot.range), …)` | Read as the range class |
| Mapper write | `Mapper._write` types the node by `type(obj)` | Correct already |
| Plain-JSON write | `Documents._typed_parts(value, str(slot.range))` → `_typed(item, range)` | Keys checked on the range; `type` changes `@type` only |
| JSON-LD write | `_double_values` → `_named_class` per node | Typed by `@type`; an abstract-only `@type` is accepted |
| SHACL | linkml's closed shapes ignore the properties of `is_a` children (attack: `lib:Magazine` ignores `lib:theme`) | A member by `is_a` passes; a member by mixin only may not (RISK-3) |
| Create | Every create (single and batch `POST`, both media types) passes `Documents._settle(…, creating=True)`, whose guard accepts any class of the route's family | A served subclass is accepted through its parent's route (#693) |
| OpenAPI create body | `openapi.py`: one `_write` schema for create and replace | Lists every concrete member |
| Referrers | `referrer_naming.named` returns one tuple per `ReferrerRow` (one per stored type); the router's `total` is `len(items)` | Listed and counted once per type (#691) |
| Validators | `aggregate_validators._most_specific(types, lines)`, `lines` from `_chain` (`is_a` only) | Its own stricter rule (#694) |
| Converter | `uml/services/shared_slots.share` | Two ranges of one role from one class narrow silently (#670) |
| Testkit | `strategies._slot_values` draws the range's own fields; `conformance.graph_of` dumps then expands as plain JSON | Never draws a member; a dumped member without `type` is refused after D-5 |

Blast radius of DEC-1 (scratchpad probe over `rdf_persistence/model/rp.yaml` and the toy, confirmed
by the attack): of the 22 inlined class-ranged slots none ranges over a class with a concrete
descendant, and no family shares a `class_uri`. Only the toy additions and consumer schemas change.

## Goals / Non-Goals

**Goals:** the scenarios below; the requirements of `specs/`; the six issues closed; the "known
limit" sentences gone from `architecture/index.adoc` (§Mapper), `architecture/generation.adoc`
(*Kinds*) and the `mapper.py` module docstring; every existing test unchanged unless a task names it.

**Non-Goals:** the EPIC's No-gos; a consumer subclass of a toolkit class in the toolkit's
generated union (Rabbit-holes); a JSON-LD node typed as a class carrying a descendant's slot
(follow-up 4.3).

## Decisions

<a id="d-1"></a>
### D-1 The concrete family, one definition (DEC-1, DEC-2, DEC-3)
`concrete_members(view, name) -> list[str]`, new in `schema/services/schema_structure.py` (already
an `rp-manifest.json` input the generator imports; `specificity.py` stays out of the generator's
imports, review-floor-sweep 3.2): `family(view, name, concrete=True)` names, without `name` when it
is abstract or a mixin. Order: the range first when concrete, then its concrete descendants by
name. A slot whose members are `[R]` or none keeps today's type and reading. Callers: the Python
and TypeScript generators, `components.py`, `build_frame`, the mapper, `Documents`, the testkit.

**Which slots.** Only a slot the generators type as the class itself: an inlined class-ranged slot
(`inlined` or `inlined_as_list`), which is every owned part and every nested value. A reference
(a class-ranged slot not inlined, generated as an IRI string) is never a union: `Loan.lends` over
the abstract `LendingItem` stays `str` (No-gos).

<a id="d-2"></a>
### D-2 The Python union, members from the whole run (DEC-1)
The members are computed on the **target root's** view (the view `render` builds for the whole
run), never on the module's own view, which misses descendants declared in importing modules
(attack B: `books.yaml`'s view has 8 descendants of `Activity`, `library.yaml`'s 12). `render`
passes each module's generator a map `slot key → members`. In `after_generate_slot` the field's
range text becomes the members joined by ` | ` (inside `list[…]` when multivalued); the range is
the slot's induced range, so a narrowing `slot_usage` narrows the union. The import step
(`_get_imports`, which imports the range only) also imports every member, so the first-pass text
shows the members, the cycle analysis sees them, and a member that closes a cycle is deferred by
the existing `_defer` path (PD-5: `if _TYPE_CHECKING:` and the package's `model_rebuild()` lines).

<a id="d-3"></a>
### D-3 TypeScript and OpenAPI components (DEC-2)
Both already read the whole target root: `typescript.render` builds one `_generator(schema_path)`
over it, and `components._generated(schema_path)` one `JsonSchemaGenerator`; no per-module trap.
`typescript.py` `range()` returns the members' interface names joined by ` | `; a held slot's
write form is the union of the members' write forms. `components.py` gives such a slot's items
`anyOf` the members' read schemas, and in the write forms `anyOf` the members' write forms, when
there are two or more members.

<a id="d-4"></a>
### D-4 The mapper's part class (DEC-3)
`Mapper._value`, when the slot nests, reads the part as `_part_class(slot, term, graph)`: the
stored `rdf:type` IRIs of `term`, kept when they name one of the slot range's members, then
`most_specific` of their names. No stored type and members `[R]`: `R`, as today. Otherwise
`StoredDataInvalid`: `"<owner>.<slot> holds <node> typed <types>, which is none of <members>"`.
The members per range are cached as `_slots_of` caches slots. The value path (`values=True`) uses
the same rule. Two members sharing one `class_uri` are no leaves for `most_specific`: such a part
is refused (RISK-5).

<a id="d-5"></a>
### D-5 The part class in a write body, before any IRI is minted (#673, DEC-1)
Both body walks that already name each part's class decide it, before `_settle` mints part IRIs,
so the answer is the same under every IRI policy (attack J):
- plain JSON: `_typed_parts` types each part by its named class (below) and checks its keys on
  that class;
- JSON-LD: `_double_value`, for a slot that holds an owned part, walks the node as its named class;
- the named class: the classes the part's `type` / `@type` names (a string or a list; today
  `_named_class` ignores a list), in this order of checks:
  1. a named class outside the range's family → the existing `_type_of` refusal
     (`"a <range> cannot be typed <value>"`), whatever the range;
  2. else `most_specific` of the named classes (A-2's rule, as the read); none named → the range;
  3. that class not one of the range's members (it is abstract) → `InvalidBody`:
     `"a <range> is abstract: name one of <members>"`.
  All three answer 422 `invalid-body`.

<a id="d-6"></a>
### D-6 The create refusal, in `_settle` (DEC-4)
`served_elsewhere(view, route_cls, type_names) -> str | None`, new in `specificity.py`: the
`rp_path` of the first (by name) root type whose `served_root` is not `route_cls`, or None. "Any
root type", not the class `stored_class` picks: a JSON-LD root typed `{SpecialShelf, StudyShelf}`
would otherwise pass as `SpecialShelf` (attack I). It is called once, in `Documents._settle` when
`creating`, beside the existing family guard there ("a create may name any class of the route's
family"), which every create path (single and batch `POST`, both media types) goes through; it
raises `InvalidBody`: `"a <class> is created at <path>"`. A descendant with no path of its own
has the route's class as `served_root`: accepted.

<a id="d-7"></a>
### D-7 The OpenAPI create body (DEC-4)
The create body gets its own schema when the route's family holds a member served elsewhere:
`anyOf` the write forms of the concrete members whose `served_root` is the route's class. The
replace body stays as it is today (`openapi.py`'s shared `_write`), and so do the answers and
listing items. Whether a replace through the parent's route of a served subclass is reachable is
not changed here (task 0.1 notes what `_settle`'s replace guard answers).

<a id="d-8"></a>
### D-8 The strict mode, the validators' own relation (DEC-5)
`most_specific(…, unrelated="first" | "none")`, default `"first"`. With `"none"`, several leaves
give None. `aggregate_validators` maps its root type IRIs to names (`self._names`), calls
`most_specific(view, names, family_iris=lambda n: {URIRef(_iri(view, d)) for d in
view.class_descendants(n, mixins=False)}, unrelated="none")` (a `URIRef`: `most_specific` compares
`URIRef`s, and the validators' `_iri` returns a plain `str`, which never equals one) and maps the answer back to its IRI
(`_iri`). The validators thus keep their `is_a`-only relation (their `_chain` is `is_a` only), so
a root typed `{A, B}` with `B` taking `A` as a mixin is still refused (attack C); `_most_specific`
is deleted. One function; the relation is the caller's, as it is today for `Documents`.

<a id="d-9"></a>
### D-9 Referrers once (DEC-6)
`referrer_naming.named` groups rows by `(referrer, predicate, subject_class)`: the class is
`most_specific` of the referrer's known types (unknown types kept only when none is known, as
today); the slot is named on the subject class when a part refers, else on that class, as today
(`test_without_narrowing_a_part_that_refers_names_its_aggregate` unchanged). The router's `total`
(`len(items)`) then counts the referrer once per slot.

<a id="d-10"></a>
### D-10 The converter rule (DEC-7)
A new `UmlRule` member (`ROLE_RANGES`), checked in `shared_slots.share` beside `_check_one_iri`:
the usages of one slot name grouped by holder label; a holder with two or more distinct
`shape.range` values is a problem `"<Class>.<role> draws <role> to <A> and <B>: draw one
association to an abstract parent of both"`. A problem blocks conversion and fails `--check`.

<a id="d-11"></a>
### D-11 The toy additions (DEC-8)
In `tests/fixtures/library/books.yaml`: abstract `Format` (`lib:Format`); `PrintFormat` (`pages`,
integer; `printed_by`, range `Author`, a reference); `DigitalFormat` (`file_size`, integer;
`checksums`, owned, multivalued, range `Checksum`); `Checksum` (`algorithm`, `value`, strings); all
owned classes with `mixins: [Described]` and `rp_unlabelled: true`, as `Chapter`
(`checks/hard.py` `_described_problems`). `Book.formats` (range `Format`, multivalued, inlined,
owned). `MarginNote` is_a `Note` with `margin_side` (string). Every element has its IRI, label and
definition. Parts get minted IRIs, as chapters do.

<a id="d-12"></a>
### D-12 Frames hold the members' slots (DEC-1)
`build_frame` runs on the whole target root's view already (`jsonld_context.render` →
`load_schema(schema_path)`). It builds a part slot's nested frame from the union of its members' induced slots
(references stay `@embed: @never`, owned parts nest), with `type_terms` the range's family as
today. Proved by `DigitalFormat.checksums` (nested) and `PrintFormat.printed_by` (an IRI).

<a id="d-13"></a>
### D-13 A union member's dump names its class (A-3, confirmed 2026-12-02)
A dump of a model whose class is a member of some generated union carries `type` (its class
name), so a dump validates back as the same member and is accepted as a plain-JSON body. The
generator marks such classes (`__rp_member__: ClassVar[bool] = True`); `RpModel` gets one
`model_serializer(mode="wrap")` that adds `type` for marked classes only, and never for a class
that keeps `type` as its own (`core/domain/base.py` `_keeps_type`: a field named or aliased `type`, or extra
fields allowed). Every other model dumps as today. Rejected: a `Literal` field (DEC-1); accepting the loss (a `PrintFormat` with `pages`
unset dumps to `{}` and validates back as a `DigitalFormat`, attack F).

<a id="d-14"></a>
### D-14 The testkit (DEC-1)
`strategies._slot_values` draws an owned slot's value from one of its members (`st.sampled_from`
the members, then that member's fields), so property tests meet every member.
`conformance.graph_of` needs no change once D-13 holds (the dump carries `type`).

<a id="d-15"></a>
### D-15 Order and stages
Stage 1, the type follows the part (1.1 to 1.7): D-1/D-2, D-3, D-13/D-14, D-11 with D-4 (one
task: the toy's union needs the mapper, attack E), D-12, D-5, docs. Stage 2, the rule's other
users (2.1 to 2.5): D-8, D-6/D-7, D-9, D-10, docs. One PR per stage into `develop`.

## Algorithm / approach

Worked example (S1, S3). A book with `formats: [PrintFormat(id=f1, pages=300, printed_by=a1),
DigitalFormat(id=f2, file_size=4, checksums=[Checksum(id=c1, …)])]`. Generated: `formats:
list[PrintFormat | DigitalFormat]`. Write: `f1` typed `lib:PrintFormat`, `f2` typed
`lib:DigitalFormat`, `c1` nested (unchanged code). Read: `f1`'s types ∩ members → `PrintFormat`;
`model_dump()` gives `{"id": "f1", "type": "PrintFormat", "pages": 300, "printed_by": "a1"}` (D-13)
and validates back to the same. `f1` typed `{lib:Format}` only: no member → `StoredDataInvalid`
(S2). `f1` typed `{lib:Format, lib:PrintFormat}`: `PrintFormat` (A-2).

Worked example (S4, S5). `POST …/books` with `"formats": [{"pages": 300}]`: `_named_class` →
`Format`, abstract → 422 `a Format is abstract: name one of DigitalFormat, PrintFormat`, before
any part IRI is minted. `{"type": "PrintFormat", "pages": 300}`: keys checked on `PrintFormat`,
stored.

Worked example (S7). `POST …/shelves`, `"type": "StudyShelf"`: `served_elsewhere(Shelf,
[StudyShelf])` → `study-shelves` → 422. JSON-LD root typed `{SpecialShelf, StudyShelf}`: the
same. `"type": "SpecialShelf"`: None → 201.

Worked example (S8). Rows `(s1, Shelf, members)`, `(s1, StudyShelf, members)` → one item `(s1,
StudyShelf, members)`; `total` 1.

Idempotency: every change is a pure function of the schema and the data stored or sent; reads and
refusals have no side effect; nothing is retried.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Compute the members in each caller, or on a module's own view | `concrete_members` on the target root's view | One rule; attack B |
| Guess a class for an abstract-typed stored part | `StoredDataInvalid` | DEC-3 |
| Add a `type` field or `Literal` to models | Union + `_read_type`, `type` added on dump only (D-13) | DEC-1 |
| Import a member eagerly across a cycle | The existing `_defer` path | Rabbit-holes |
| A second most-specific function | `most_specific(…, family_iris=…, unrelated=…)` | DEC-5 |
| Import `specificity.py` from the generator | `schema_structure.concrete_members` | Keeps it out of the manifest inputs |
| Refuse after part IRIs are minted | Refuse in the body walk | Same answer under every IRI policy |
| Hand-edit generated code | Edit the YAML, `make generate` | AGENTS.md principle 2 |
| Consumer terms (RML) in tests or docs | The toy's `Format` family | AGENTS.md principle 3 |

## Error matrix

| Failure mode | How it is detected | Expected handling | Fallback |
|---|---|---|---|
| Stored part typed outside the members | D-4 | `StoredDataInvalid` naming owner, slot, node, types, members (S2) | none: the data is fixed by SPARQL |
| Stored part typed only as the abstract range | D-4 | the same | the how-to's SPARQL retype (DEC-3) |
| Stored part with two member types | D-4 | `most_specific` (A-2) | — |
| Stored part untyped, members `[R]` | D-4 | read as `R`, as today | — |
| Two members share one `class_uri` | D-4 | refused, both named (RISK-5) | change the schema |
| Part names an abstract class, or no `type` over an abstract range (plain JSON or JSON-LD) | D-5 step 3 | 422 naming the range and its members (S4), before any IRI is minted | client names a member |
| Part names a class outside the family (abstract range or not) | D-5 step 1 (`_type_of`) | 422 `a <range> cannot be typed <value>`, as today | — |
| JSON-LD part with a list `@type` of the range and a member | D-5 step 2 | the member (A-2) | — |
| `POST` of a served descendant through its parent's route: single, batch, either media type, or as one of two root types | D-6 in `_settle` | 422 naming its path (S7); a batch keeps its all-or-nothing rule | client posts to the named path |
| Two unrelated types, strict mode; a mixin pair | D-8 | None; the validators refuse as today (S9) | — |
| Referrer with two types | D-9 | one item per slot, most specific class (S8) | — |
| One role, two ranges, in UML | D-10 | problem; `--check` fails; nothing written (S10) | redraw with an abstract parent |
| A member module closes an import cycle | task 1.1's cycle fixture | deferred import (D-2) | — |
| A member's own owned part or reference in a read | D-12, S6 | nested part / IRI | — |
| A member by mixin only refused by a closed SHACL shape | none planned (no such member in the toy) | RISK-3 | follow-up 4.4 |
| A union member with its own `type` field, or extra fields allowed | D-13 (`_keeps_type`) | no `type` added; its own `type` kept | — |
| A model dump without `type` (models not regenerated) | — | validates by smart union, as before | regenerate |

## Risks / Trade-offs

- **RISK-1** Consumer type checks break on a slot that becomes a union (likely, low): accepted; the
  release note shows the `isinstance` narrowing.
- **RISK-2** `catalogue-port` moves `documents.py`, `router.py` and `openapi.py` code first
  (certain, medium): mitigated; the PLAN cites symbols, and task 0.1 re-reads them on `develop`.
- **RISK-3** SHACL: linkml's closed shapes ignore `is_a` children's properties (attack), so an
  `is_a` member passes; a member that joins a family only by mixin would be refused (unlikely, high
  for that schema): accepted; S6 proves the `is_a` case; trigger and follow-up in task 4.4.
- **RISK-4** A long union validates slower (unlikely, low): accepted.
- **RISK-5** Two members sharing one `class_uri` make such a part unreadable (unlikely: none in the
  toolkit or toy, attack K; high for that schema): accepted; the `StoredDataInvalid` names both.
- **Trade-off** DEC-4 refuses a create that works today, under a flat IRI policy too (A-1).

## Scenarios (signed off 2026-12-02, Q-9b; S3 and S6 sharpened after the attack)

| Id | Scenario | Spec |
|---|---|---|
| S1 | A book with a PrintFormat and a DigitalFormat round-trips, each as its own class with its fields, its reference and its owned checksum | rp-aggregate-store |
| S2 | A stored format typed outside the members, or only as `Format`, is refused with `StoredDataInvalid` naming the allowed classes | rp-aggregate-store |
| S3 | A dump of the book (also with `exclude_none` and a member's own slot unset) validates back as the same members | rp-generation |
| S4 | A plain-JSON format without `type` is refused (422, names `Format` and its members) | rp-service-api |
| S5 | `{type: PrintFormat, pages: 300}` is stored as a PrintFormat | rp-service-api |
| S6 | GET then PUT of a book with both kinds succeeds unchanged (checksums nested, `printed_by` an IRI); an untyped note stays a Note; a typed MarginNote keeps `margin_side` | rp-service-api |
| S7 | A StudyShelf `POST`ed to `…/shelves` is refused naming `study-shelves`; a SpecialShelf there is accepted | rp-service-api |
| S8 | A referrer stored as Shelf and StudyShelf is listed once per slot as StudyShelf; `total` counts it once | rp-reverse-references |
| S9 | Two unrelated types: the shared rule takes the first by name, the strict mode gives None, the validators still refuse, a mixin pair included | unit only (no requirement changes) |
| S10 | `rp-uml2linkml --check` refuses one role to two classes; the abstract-parent model converts as today | rp-uml-import |
| S11 | The generated Python, TypeScript and OpenAPI components type `formats` as `PrintFormat \| DigitalFormat` | rp-generation |

## Open Questions

None open. A-1, A-2 and A-3 (inputs/qa.md) were confirmed by the developer on 2026-12-02.

## Delivery decisions

Taken by the lead on the developer's behalf (R-0007), for validation at the end.

- **DD-1** (stage 1, task 0.2) GitNexus rates `RpModel` CRITICAL (every generated model inherits
  it) and `Mapper._value`, `Documents._typed_parts` and `_double_value` HIGH or CRITICAL by process
  count (their shared-axes risk is LOW); the index is stale (evidence/delivery.md). Gone ahead on
  the PLAN's own mitigation: D-13's serializer touches marked classes only, D-4 and D-5 add a branch
  for slots whose range has members, and `make check-all` runs every test before the PR.
- **DD-2** (stage 1, step 1) The `@manual` demo feature lives in
  `tests/manual/class_hierarchy_parts_demo.feature`, not `tests/feature/` as task 3.1 wrote:
  `bdd-gherkin` keeps manual features apart from the automated ones. The automated feature
  `tests/feature/class_hierarchy_parts.feature` carries every HTTP scenario of S1 to S7, and S8
  sits beside the other referrer scenarios in `aggregate_referrers.feature` (amended by DD-20); S2, S3,
  S9, S10 and S11 are proven by unit and generator tests, as their tasks say.
- **DD-3** (stage 1, Challenge) Serena is not activated on the stage worktree; the reviewer, the
  checker and the fixers read with Read, Grep and git only, every path absolute.
- **DD-4** (stage 1, Challenge) On the developer's request to work in parallel, the reviewer and the
  checker ran while `make check-all` ran, on the same head; neither ran tests, and the gate result
  is in the PR body.
- **DD-5** (stage 1, rebase) The rebase onto `origin/develop` (11 commits) conflicted only in
  `tests/audit/scenario-map.csv`, both sides appending rows: both kept. No generated file
  conflicted, so no `make generate`. The first `make check-all` stopped at `ruff format` on
  `tests/unit/api/test_documents_strict.py` (a comment past the line limit): lead-fixed and folded
  into task 1.6's commit. `make reindex` could not take the index lock (another session's analyze);
  `detect_changes` and `impact` ran on the existing index (24 commits behind). Outside DD-1 they
  rate `Mapper._read` and `Documents._named_class` CRITICAL and `Documents._unknown` HIGH (by
  process count; 1 to 4 direct callers, shared-axes risk LOW): taken to the developer with the PR.
- **DD-6** (stage 1, Challenge) The review set is one L2+L3 pass (P-0005 and the developer's stage
  brief), run as `reviewer-merged` (opus), not the five single lenses `epic-delivery` sets for a
  LARGE stage with a recorded risk; the full review runs at the end of stage 2. The skill and the
  `code-reviewer` contract do not list an L2+L3 group: a skillery feedback item.
- **DD-7** (stage 1, finding W4, re-labelled Critical) D-13's wrap serializer, annotated `-> Any`,
  makes `model_json_schema(mode="serialization")` `{}` for every `RpModel` subclass, marked or not
  (probe on the stage head). D-13 promised every other model dumps as today and DD-1 went ahead on
  that; a consumer using a `response_model` loses its schema. Fix: the serialization schema of an
  unmarked model is the handler's, pinned by a test; a marked model's still validates its dump.
- **DD-8** (stage 1, finding W1, re-labelled Critical) A JSON-LD part sent with `@type` `[Format,
  PrintFormat]` is read as `PrintFormat` but stored with both types, against the rp-service-api
  requirement this stage adds ("an abstract class SHALL never be stored as a part's type"). Fix: the
  JSON-LD walk sets the part's `@type` to the chosen class, as the plain-JSON walk does; one stored
  type asserted for both media types.
- **DD-9** (stage 1, gates) The first full `make check-all` on 183b68cde passed every non-test
  check (lint, types, architecture, bindings, docs, generated code matches its sources, the toy
  example) and was stopped in the unit lane by the 30-minute background limit, the machine shared
  with about ten other sessions. The fixers of DD-7 and DD-8 worked in their own worktrees
  meanwhile. One `make check-all` on the head with both fixes stands as the pre-PR run and T3;
  the PR body carries it.
- **DD-10** (stage 1, gates) That run (78d346b5e) passed every non-test check and the toy example,
  and the unit lane gave 11202 passed, 1 failed: `test_contract.py::
  test_every_json_body_is_valid_against_its_schema[POST /libraries/{t}/reviews]`, schemathesis
  finding a review whose `Invalidation` part answers an `id` its schema forbids. That is the open
  #736 (and #729), filed before this stage on a class with no subclass (`Invalidation` keeps its
  type, D-1): not a defect of this stage, not fixed here. `make test` stops at the first red lane,
  so the feature and generator lanes ran on their own afterwards, on the same head: feature 368
  passed; generator 2735 passed, 2 failed, both this stage's (the toy additions of task 1.4,
  D-11): the hard check's planted `owned: maybe` now lands on `formats`, the first owned slot,
  not `chapters`; the lock test's rename of `Note` missed `MarginNote`'s `is_a: Note`. Both
  lead-fixed (one line each, no new test).
- **DD-11** (stage 1, gates) The T3 `make check-all` runs with the one #736 case deselected
  (`PYTEST_ADDOPTS=--deselect …[POST /libraries/{t}/reviews]`), so `make test` reaches every lane;
  the PR body names the deselection.
- **DD-12** (stage 1, gates) That T3 run (4d7f2d37f) passed every non-test check and the unit lane
  (11202 passed), and failed one feature scenario this stage added, "a read then a replace keeps
  both kinds", about once in twenty runs: a JSON read lists a multivalued slot's parts in no set
  order (`Documents.frame` walks an unordered graph) and the step compared two reads list against
  list. One fixer (systematic debugging) refuted a second copy of the toy's classes and the
  mapper's order (the ids were equal, the order not the mapper's IRI order); the step now compares
  lists in any order, ids included (0 failures in 60 runs). The feature and generator lanes then
  ran on the fixed head (P-0049: the fix is test-only; the unit lane and every non-test check were
  green on 4d7f2d37f). Follow-ups 4.5 and 4.6.
- **DD-13** (stage 1, rebase after #757) `module-size-and-layers` stage 1 merged first and brought
  the size guard (`tests/unit/tooling/test_module_size.py`, ceilings measured on develop). This
  stage grew five listed modules past them: `documents.py` 949 → 976, `mapper.py` 667 → 677,
  `schema_structure.py` 925 → 952, `pydantic_split.py` 733 → 795, `typescript.py` 576 → 594. The
  ceilings are raised in this PR, as `develop/index.adoc` allows ("raises that ceiling in the same
  diff, where review sees it"), not split: the stage was built before the guard, its new logic
  already sits in new modules (`part_class.py`, `part_types.py`, `pydantic_members.py`), and
  `module-size-and-layers` stages 2 and 3, which merge after this one, are the splitting stages.
  Re-run after the rebase (P-0049): `make lint check-architecture check-map` and the tests #757
  added or changed (69 passed).
- **DD-5 answer** (2026-12-03) The developer accepted going ahead on `Mapper._read`,
  `Documents._named_class` and `Documents._unknown` on the same mitigation as DD-1.
- **DD-14** (stage 2, Prepare) Build order: 2.1 in the stage worktree, 2.3 and 2.4 at once in their
  own worktrees (`.worktrees/chp-2-3`, `.worktrees/chp-2-4`, both at 9e05eca44; 2.4 is
  [manifest]); 2.2 after 2.1 (both edit `specificity.py` and `test_specificity.py`); 2.5 last.
  Their commits are cherry-picked onto the stage branch; `scenario-map.csv` rows from both sides
  are kept. Serena is activated on the stage worktree only: the 2.3 and 2.4 builders read and edit
  with Read and Edit on absolute paths (as DD-3).
- **DD-15** (stage 2, Prepare) No `make reindex` at stage start: the planning session rebuilt the
  index from scratch on develop 9e05eca44 (the corrupted embeddings table), which is this branch's
  base with no change yet, so impact ran on that index. `make reindex`, `detect_changes` and
  `impact` run again before the stage's last commit. Impact: `most_specific` CRITICAL by process
  count (6 direct callers, 17 processes, shared axes MEDIUM); `Documents._settle` HIGH (1 direct
  caller, 3 processes, shared axes LOW); `aggregate_validators._select`, `referrer_naming.named`,
  `shared_slots.share` LOW; `openapi.py`'s `_write` is an attribute (line 607), not indexed.
- **DD-16** (stage 2, developer's answer 2026-12-04) On the two above: go ahead with 2.1, adding one
  characterisation test that pins each existing default caller of `most_specific` answering as
  before for two unrelated types; go ahead with 2.2 (the DEC-4 refusal is the intended change).
- **DD-17** (stage 2, task 2.2) The create refusal and the create body live in new modules
  (`api/services/create_guard.py`, `api/entrypoints/create_body.py`); `documents.py` gains the
  import and the call (979 → 982) and `openapi.py` the import and `self._create` (980 → 982). Both
  ceilings are raised by those lines in the same diff, as `develop/index.adoc` allows; the lead had
  bounded it at six lines before the brief.
- **DD-18** (stage 2, gates) DD-10's deselection is dropped: #736 and #729 were fixed by #740, and
  the first stage-2 `make check-all` (4ddf225f2) ran the unit lane without it, the
  `test_contract.py` case `POST /libraries/{t}/reviews` included, and that case passed. #736 is
  still open on GitHub: the developer may close it.
- **DD-19** (stage 2, gates) That run passed every non-test check and the toy example; the unit lane
  gave 11233 passed, 3 failed. Two were task 2.2's omissions, lead-fixed: the two new modules had no
  row in `tests/unit/layout_table.py`; the served OpenAPI golden still listed `StudyShelfWrite` in
  the shelves create body, which D-7 removes on purpose (`make refresh-served-golden`: three lines
  of `openapi.json`, the TypeScript golden unchanged). The third,
  `test_events_route.py::test_a_reader_whose_queue_filled_resumes_and_gets_every_missed_activity_once`,
  timed out at 3 s under load (the TC-36 flake its file's history chases) and passed alone: not this
  stage's code, not chased (P-0049); the next `make check-all` runs it again.
- **DD-20** (stage 2, Decide and fix) The review set was one L2+L3 pass (`reviewer-merged`, opus)
  and one checker, at once on 05bd8bcd4 (P-0005, the developer's stage brief; as DD-4 and DD-6).
  No Critical finding was raised. Two are re-labelled Critical and lead-fixed (at most ten lines,
  no new test): **W1 / checker 2**, the S8 scenario in `class_hierarchy_parts.feature` was bound
  by no step module (a signed-off scenario that looks proven there and never runs; DD-2 said the
  file carries every HTTP scenario of S1 to S8): the unbound copy is removed, the header and the
  step module's docstring point at `aggregate_referrers.feature`, where task 2.3 proves S8 (DD-2
  amended to that); **W2**, the new architecture section said the validators refuse every root on
  two lines, while `_select` refuses only when a rule applies to one of them: the sentence now says
  so. The fix pass is test text and one doc sentence: per P-0049, the T3 run is the checks those
  edits could break (the edited feature step module, `make lint check-docs check-map`), not a
  second `make check-all`; CI runs on the head.
- **DD-21** (acceptance, developer's rejection 2026-12-04, Q1 b) The demo showed that a book whose
  format is stored typed only `lib:Format` reads 200 over plain JSON with `"type": "Format"` (the
  framing shows the stored type), which a `PUT` of that body then refuses; only the `Mapper`
  refused it (S2). Decided: the plain-JSON read of an aggregate (`Documents.render`, media type
  JSON) refuses, as the `Mapper` does, a part that `PartClasses.of` refuses (typed outside the
  members, only as an abstract class, or untyped over a range with descendants): `StoredDataInvalid`
  with the `Mapper`'s text, answered 500 `internal-error` as every stored-data refusal is. The
  JSON-LD and RDF forms keep showing the stored data as it is, so it can be inspected and repaired
  (the how-to's update). Fix stage task 3.3; scenario "a plain JSON read of a part stored as the
  abstract class" in rp-service-api.
- **DD-22** (acceptance, developer's answer 2026-12-04, Q2 b) S10 was shown through the converter's
  API only: no `.qea` draws one role to two classes. Decided: a feature scenario in
  `tests/generator/feature/uml_import.feature` builds that model as a `.qea` (`QeaBuilder`) and runs
  `rp-uml2linkml --check` on it (it fails naming the role and both classes), and the abstract-parent
  model passes the check. Fix stage task 3.4.
- **DD-23** (acceptance, 2026-12-04, Q3) The developer validated DD-1 to DD-20 as taken.
- **DD-24** (fix stage, Prepare) `make reindex`, then impact: `Documents.render` CRITICAL by process
  count (1 direct caller, 9 processes: every JSON read and every create or replace answer), shared
  axes LOW. Gone ahead on DD-1's mitigation, which the developer accepted for DD-5: the check walks
  only slots whose range has a concrete descendant (members other than the range alone), so a
  schema without such a slot reads as before, and a write's answer renders parts the write just
  checked. Taken to the developer with the PR.
- **DD-25** (fix stage, gates and check) `make check-all` passed on 6ba7eb15d (unit 11253, feature
  374, generator 2748, every non-test check and the examples); one checker on the same head, at
  once (as DD-4): met 6, partial 1, no Critical. `detect_changes`: MEDIUM, `render` and
  `Documents.__init__` in three response flows. No fix pass: every finding is under the floor.

Under the floor (fix stage, checker and lead; none fixed):
- checker 6 the commit recording DD-21 to DD-24 cites task 3.1 in its trace, not 3.3 and 3.4.
- checker 3 the feature's refusal step accepts a problem with no detail (`or detail is None`); the
  unit JSON-LD test asserts `Format` is among the kinds, not the exact list.
- checker 2 no test pins DD-24's skip (a slot whose range has no concrete descendant is not
  checked); the existing read tests cover it indirectly.
- lead `StoredParts` finds the root as the node typed with the served class that nothing points
  at: a root some statement of its own graph refers to is not checked (fails open, reads as before
  this stage); the walk recomputes each class's induced slots per node and runs on the event loop,
  not in a thread as framing does.
- unexpected `documents.py`'s media import was collapsed to one line to make room (981 lines,
  ceiling 982).

Under the floor (stage 2, reviewer L2+L3 and checker; none fixed in this stage):
- W3 S10's second scenario asserts no problem only, not that the converted slot ranges over the
  abstract parent unnarrowed; its row draws a plain class, not one marked abstract.
- W4 `create_body._served_by` restates the rule `served_elsewhere` holds (one call would do).
- W5 `create_body.py` copies `openapi.py`'s form choice and the one-or-`anyOf` step; one helper
  would also give back `openapi.py`'s two ceiling lines (DD-17).
- S1 the converter's problem names the first two targets when a role is drawn to three or more.
- S2 `create_body` would return `anyOf: []` for a route that serves none of its kinds (an abstract
  route class whose members are all served elsewhere); no schema has one.
- S3 `aggregate_validators.py`'s ceiling stays 694 while the file is 689 lines.
- S4 `create_guard._class_at` maps the path back to its class (a 500 if two served roots shared a
  path); `served_elsewhere` could return the class, against D-6's `str`.
- 2.1 `_select` calls `_model_class` rather than repeating D-8's call at both sites (the ceiling).
- 2.3 `named`'s `or min(names)` fallback is never reached under the default mode.
- 2.3 and 2.4: tests written after the code (never seen red); each commit body judges why the
  outcome is not in doubt. The 2.3 builder ran one bare `git stash` (restored by its SHA, the
  shared stash list left empty).
- checker 1 the PR body's Results placeholder: filled before the merge.

Under the floor (stage 1, reviewer L2+L3 and checker; none fixed in this stage):
- W2 a flattened JSON-LD body (a part as its own `@graph` node, `{"@id"}` in the slot) gets a false
  422 over an abstract range, and the `@graph` node is not checked by D-5; no regression for a
  range without members. For stage 2 or a follow-up issue.
- W3 the abstract refusal names the chosen class, not the range, when a part names an abstract
  intermediate class; the toy has none.
- W5 no test reads or refuses a nested value over a family through `value_from_graph`.
- W6 / checker 1 the scenario "an empty part over an abstract range" has no row of its own in
  `scenario-map.csv` (the case is tested, `test_part_types.py`; `make check-map` green).
- W7 `howto/migrate.adoc` quotes the members as "PrintFormat, DigitalFormat"; the code orders them
  by name.
- W8 / checker 2 commits 7f31ffc2e and 28cdb99d1 do not name every existing test they edited
  (`test_documents_strict.py`, `test_iri_policy_minting.py`, `test_model_guard.py`,
  `layout_table.py`); listed here instead.
- checker 4 the toy's "union in Python, TypeScript and OpenAPI" is proven by its regenerated goldens
  and the toy round-trip strategies, the scenario's own tests run on the fixture.
- S1 two feature scenarios repeat unit cases of `test_part_types.py` (P-0048).
- S2 the spec delta and CHANGELOG write `PrintFormat | DigitalFormat`; the generated order is by
  name.
- S3 no import-linter contract keeps `specificity.py` out of the generator (it holds today).
- S4 a docstring cites 2.2 and 2.4 for the referrers task 2.3; `FORMATS` unused in
  `test_mapper_part_class.py`. The Roadmap ticks of 0.1 to 0.3 (checker 3) are synced with the
  hand-over.
- From the earlier session's L2+L3 pass on the same range (rdf-persistence-ce, handed over
  2026-12-03), beyond the above: D-4's "untyped part, members `[R]`" branch has no positive test;
  the "held with two or more members" predicate is restated in four places (`held_members`,
  `members_of_run`/`_members_of`, `strategies._part`, `jsonld_context._member_slots`; D-1
  anti-pattern); `part_types.py` recomputes `concrete_members` per part (no cache);
  `documents.py` (972) and `schema_structure.py` (952 lines) near the module ceiling; an abstract
  range with no concrete descendant gives "name one of " empty; `mapper._value` calls `_enter`
  twice; `UNION = " | "` defined twice; `_member_slots` keeps the first slot of a name across
  members; `pytest.ini` has no `filterwarnings = error`.
