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
  `tests/feature/class_hierarchy_parts.feature` carries every HTTP scenario of S1 to S8; S2, S3,
  S9, S10 and S11 are proven by unit and generator tests, as their tasks say.
