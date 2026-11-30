# Design: value-class-mapping

> Derives from: EPIC `value-class-mapping` (`proposal.md`, issue #530). Its DEC-1 to DEC-8 are
> cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

## Context

Code facts, read on `develop` at `9eed2ea1`, all in
`rdf_persistence/persistence/services/mapper.py` unless named:

- `to_graph(obj)` (l.167-171) calls `self._write(obj, URIRef(getattr(obj, "id")), graph)`: a value
  has no `id`, hence #530's `AttributeError`. `to_triples` (l.162) wraps it.
- `_write(obj, subject, graph)` (l.203-210) writes `rdf:type` (the class IRI,
  `view.get_uri(name, expand=True)`) and every non-tracking slot through `_term`.
- `_term` (l.212-217): an owned part (`holds_owned_part`, `schema_structure.py` l.143) is written by
  `_write_part`; any other `BaseModel` value raises `ValueError("… is not owned: give its IRI")`.
- `_write_part` (l.219-223): a class with no identifier slot gets a `BNode()`.
- `from_graph(cls, iri, graph, graph_iri)` (l.227-242) needs `(URIRef(iri), None, None)` in the
  graph; `_read` (l.244-266) refuses a blank node only for a class with an identifier, sorts a
  slot's objects with `_by_text_and_tag` (l.262, l.331) and leaves an absent slot out of `data`.
- `_value` (l.268-296): a class-ranged slot that is not owned is `holds_iri` (`schema_structure.py`
  l.148) and is read as `str(term)`.
- `_schema_names[type(obj).__name__]` raises `KeyError` for a class outside the view (l.204).
- The toy value module `tests/fixtures/library/values/loan_checks.yaml`: `LoanCheck`
  (`check_status: LoanStatus`, required, both values with a `meaning`; `check_findings:
  LoanFinding`, multivalued, not owned) and `LoanFinding` (`finding_code` required,
  `finding_message`). Generated in `tests/fixtures/library/domain/generated/values/loan_checks.py`,
  where `check_findings` defaults to `None` (l.58). Neither class has an identifier.
- `Session.load_graph(iri, data: bytes, *, rdf_format)` (`session.py` l.1199) parses and
  `put_graph`s the graph as it is, blank nodes included (no skolemising, unlike a commit's
  `_skolemised`, l.364); `loaded_graph(iri, graph_iri)` (l.1229) reads it back by CONSTRUCT.

## Goals / Non-Goals

**Goals:** the ADDED requirement of `specs/rp-aggregate-store/spec.md`, the MODIFIED requirement
of `specs/rp-generation/spec.md`, in one stage. **Non-Goals:** the EPIC's No-gos; any change to
what `to_graph`, `to_triples` or `from_graph` write or read.

## Decisions

### D-1

**`value_to_graph(obj: BaseModel, root: URIRef) -> Graph`** (DEC-1, DEC-2, DEC-6):

1. `name = self._schema_names.get(type(obj).__name__)`; `None`: `ValueError("<Cls> is not a class
   of the schema")`.
2. `self._identifier(name)` is set: `ValueError("<Cls> has an identifier: write it with to_graph")`.
3. `root` is not a `URIRef` (a `BNode`, a `str`, `None`): `TypeError("root must be an IRI
   (URIRef)")`. The type hint alone does not stop a caller passing a `BNode`, which is a `str`.
4. `self._write(obj, root, graph, values=True)`; return the graph. Nested values with no
   identifier are blank nodes (`_write_part`, unchanged).

### D-2

**`value_from_graph(cls: type[M], graph: Graph, root: URIRef) -> M`** (DEC-2):

1. Steps 1 to 3 of D-1 on `cls` (message of step 2: "read it with from_graph").
2. `(root, None, None)` not in `graph` → `ValueError("the graph has no statements about <root>")`,
   the message of `from_graph` (l.241).
3. `return self._read(cls, root, graph, None, frozenset(), values=True)`: no tracking graph. The
   reader follows the nested blank nodes from the root, so their labels never matter.

No type check of the root: like `from_graph`, the reader trusts the caller's IRI and class. A graph
holding several values, of one class or more, is read one root at a time.

### D-3

**The value path** (DEC-3, DEC-4, DEC-5): `_write`, `_term`, `_read`, `_value` take a keyword
`values: bool = False`, passed down to nested calls; the aggregate path passes nothing and is
unchanged. A private `_nests(slot, values) -> bool` is `holds_owned_part(self.view, slot) or
(values and slot.range in self.view.all_classes() and self._identifier(slot.range) is None)`.

- `_term` and `_value` test `_nests` where they test `holds_owned_part` today; `_write_part` is
  reused as it is (a blank node for a class with no identifier, its IRI otherwise).
- `_read`, with `values`: a multivalued slot with no object sets `data[slot] = []` (DEC-4); a slot
  that `_nests` has its values sorted by `model_dump_json()` before they are set (DEC-5); other
  values keep the order of l.262.
- No helper goes into `schema_structure.py` (an `rp-manifest.json` input): `_nests` stays private
  in `mapper.py`, so no task needs `make generate`.

The module docstring gains one paragraph: what the value path writes, the named root, the
empty-list and order rules.

### D-4

**Docs** (lead or docs builder). `user-manual/files.adoc`, after "Reading a loaded graph back": a
subsection "A value in a loaded graph": `value_to_graph`, `graph.serialize(format="turtle")
.encode()`, `load_graph`, `replace_graph(..., loaded_graphs=[loaded])`, then `loaded_graph` and
`value_from_graph`; the root the caller mints (a `urn:uuid:` IRI, or one under its aggregate) and
keeps to read the value back; the empty-list and order rules; that `value_to_graph` is the only
supported producer (DEC-7); the toy's `LoanCheck` as the example.
`architecture/generation.adoc#value-modules`, first sentence: values are never stored as
aggregates; the mapper may write one into a graph, such as a loaded graph. `CHANGELOG.md`: the What
Changes of the EPIC. No new page, so `questions.adoc` is unchanged.

### D-5

**No LinkML interop test** (DEC-7, revised after the owner's DEC-2). The proposed T8 read what
`RDFLibDumper` writes; the dumper writes a blank root, which the named-root reader does not take,
so T8 and its spec scenario are dropped. `value_to_graph` is the only supported producer; the
docs (D-4) say so. The id T8 stays unused so the other test ids keep their meaning.

## Error matrix

| Input or state | Result |
|---|---|
| `value_to_graph` / `value_from_graph` of a class outside the mapper's view | `ValueError`, "not a class of the schema" |
| … of a class with an identifier slot (an aggregate root, an owned part) | `ValueError` naming `to_graph` / `from_graph` |
| a nested class missing from the `GeneratedModels` given to the mapper | `LookupError` (`GeneratedModels.named`), as today |
| `root` absent from the graph | `ValueError`, "no statements about" |
| `root` not a `URIRef` (`None`, a `BNode`, a plain `str`) | `TypeError`, "root must be an IRI" |
| `root` names a node of another class | read as `cls` as given; a missing required slot raises `ValidationError` (no type check, as `from_graph`) |
| a graph written by another tool with a blank root (LinkML's dumper) | not read: no IRI to name (DEC-7) |
| a required slot missing, or a value of the wrong type in the graph | the generated class's `ValidationError` |
| a language-tagged literal where none belongs, or none in a `lang_string` slot | `StoredDataInvalid` (l.282-293), as today |
| a list holding two equal literals | one value back: RDF keeps a set (accepted, as on the aggregate path) |
| two equal nested values | both back: two blank nodes |
| an enum value with no `meaning` | a literal of its text, read back as the text, as today |

## Risks

R-0002's questions, answered for this change. RISK-1 to RISK-3, with what each accepts, were
accepted by the owner on 2026-11-30.

- **RISK-1. What outside the work could change?** A triple store hands the nested blank nodes of
  a loaded graph back relabelled or skolemised. *Who is hurt, how badly:* the consumer, whose
  stored values would no longer read; high, low likelihood. *What we do:* the root is a named IRI
  the store keeps as it is, and the reader follows nested nodes from it without using their labels
  (D-2); T11 reads a value back from the real store. *What we accept:* a store that drops blank
  nodes altogether is out of reach; T11 would show it first.
- **RISK-2. The value's class changes after values were stored** (a slot made required, a class
  renamed). *Who is hurt:* the consumer reading an old loaded graph; it gets a `ValidationError` or
  a missing root. *What we do:* nothing here; the error matrix names it. *What we accept:* migrating
  stored values is the consumer's, by a SPARQL migration over its loaded graphs (rp-schema-migrations).
- **RISK-3. The aggregate path changes by accident** through the shared `_write` / `_read`. *Who is
  hurt:* every consumer; high. *What we do:* `values` defaults to `False`; every existing test of
  `tests/unit/persistence/test_mapper*.py` stays unchanged and green (task 1.1 acceptance).

## Tests

How the work succeeds and fails, and how that is checked, before it is built (R-0003). Unit tests
use `value_mapper()`: `Mapper(load_schema(<loan_checks.yaml>), generated_models(loan_checks))`, a
helper in `tests/toy.py` beside `toy_mapper()`. No existing test moves or is rewritten.

| Id | Tier, file | Proves |
|---|---|---|
| T1 | unit, `test_mapper_values.py` | a `LoanCheck` (status `overdue`, findings `a` and `b`) written at `https://example.org/checks/1` has that IRI typed `lib:LoanCheck`, the status as `lib:LoanStatusOverdue`, two blank finding nodes, and reads back equal from that IRI |
| T2 | unit, same | two checks written at two IRIs into one graph (graph union) each read back equal from their own IRI |
| T3 | unit, same | `check_findings=[]` and `None` both read back as `[]` |
| T4 | unit, same | findings given as `b`, `a` read back as `a`, `b`, twice the same; two equal findings both kept |
| T5 | unit, same | refusals: a root not in the graph is a `ValueError`; a `BNode`, a `str` or `None` as the root, in either method, is a `TypeError` |
| T6 | unit, same | the toy mapper refuses `Book` in both methods, and `LoanCheck` when its view lacks it (`ValueError`) |
| T7 | unit, same | a graph missing `finding_code` raises `ValidationError` |
| T8 | (dropped) | was LinkML dumper interop; dropped by D-5 |
| T9 | unit, existing `test_mapper*.py` | unchanged and green: the aggregate path holds (RISK-3) |
| T10 | feature, `value_class_mapping.feature` | a check loaded for a book and committed, read back by a new session with `loaded_graph`, equals it (FakeStore) |
| T11 | integration, `tests/integration/store/test_loading.py` | T10 on the real store (RISK-1) |

## Delivery decisions

The lead's, recorded during delivery (R-0007); the developer may overrule any.

- **D-6. A CRITICAL impact on `Mapper._read` is RISK-3, not a new risk.** GitNexus at stage start
  rates `_read` CRITICAL (25 symbols, 35 processes: every aggregate read). That is the shared path
  RISK-3 names, accepted by the owner on 2026-11-30 with its mitigation (`values=False` by
  default, T9 unchanged and green). The stage proceeds; the mark carries `risk=recorded`, and the
  review pass names RISK-3 as its focus. `_write` is LOW (19 symbols).
- **D-7. `Mapper._read` must stay within Xenon rank B (finding G-1, from the lead's first
  `make check-all`).** The value path's sort and empty-list rule raised `_read` to rank C, and
  `clean-code` refuses it (the builder's task gate had stopped at the time limit, so it was not seen
  earlier). Fix: split `_read` so that each block is rank B or better, behaviour unchanged on both
  paths (T1 to T7, T9 green); no `noqa`, no Xenon exclusion, no change to the thresholds.
- **D-8. The review set is one L2+L3 pass and the checker.** P-0005's stage pass is one pass of
  L2 and L3; its full review (L1, L2, L3 apart, L4+L5 together) is scoped to MEDIUM and above
  (`develop/agents.adoc#challenge`), and this EPIC is SMALL with one stage, as `tasks.md` plans.
  The checker reads the lead's `make check-all` and does not re-run tests.
