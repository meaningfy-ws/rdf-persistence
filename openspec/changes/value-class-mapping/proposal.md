<!-- Parents: issue #530 (all sections); #301 (value modules, archive of domain-values-and-fixes);
     rp-generation "A value module generates never-stored domain values"; rp-aggregate-store
     "RDF files load into a graph of their own" and "A loaded graph can be read back" (AG-2).
     Consumer need (D-12): MWB2 change v2-05-target-and-fragments, R1-2, stores a value-class
     report as an aggregate's loaded graph and reads it back; that change names this change id. -->

# EPIC: value-class-mapping

## Appetite

SMALL. One capability touched in a few places (the `Mapper`, its tests, two docs pages); the
session's loaded graphs are reused as they are. One stage, one PR. Golden-thread parents: issue
#530, #301, the rp-generation and rp-aggregate-store requirements named above. Consumer need: the
first consumer keeps a machine-made value in an aggregate's loaded graph (`inputs/seed.md`).

## Why

A value class (`module_kind: value`) has no `id` and is no aggregate, so the `Mapper` cannot write
it (`to_graph` reads `obj.id`) and reads it only from a named root (`from_graph` takes an IRI).
LinkML's own loader fails on the generated classes and its dumper writes a blank root. A consumer
that keeps a computed record (a report, a check) in an aggregate's loaded graph, the toolkit's place
for machine-made RDF, has no way to round-trip it and would re-root graphs by hand.

## Solution outline

- **Two `Mapper` methods.** `value_to_graph(obj, root=None) -> Graph` writes a value at a blank
  node, or at the IRI the caller names; `value_from_graph(cls, graph, root=None)` reads it back,
  finding the blank root itself when none is named.
- **The value path nests what LinkML inlines.** A slot whose range class has no identifier is a
  nested node, an enum its meaning IRI, a reference an IRI, as the aggregate path writes them.
- **A read is deterministic.** An absent list reads as `[]`; nested values come back in one order.
- **The caller stores it as today**: serialise, `load_graph`, commit with `loaded_graphs`, read
  with `loaded_graph`. No generator, model or session change.

The PLAN: [`design.md`](design.md) (decisions D-1 to D-5, error matrix, risks) and
[`tasks.md`](tasks.md).

## Key decisions

Each decision is **status: proposed, owner to confirm**; the planner took it with the owner away
(`inputs/qa.md`, the question named). A different answer re-opens the PLAN.

- **DEC-1** (Q-1): `Mapper.value_to_graph(obj, root: URIRef | None = None) -> Graph` and
  `Mapper.value_from_graph(cls, graph, root: URIRef | BNode | None = None) -> M`. `to_graph`,
  `to_triples` and `from_graph` are unchanged. *Rejected:* an optional root on `to_graph` /
  `from_graph` (their tracking and identity contract is an aggregate's); free functions.
- **DEC-2** (Q-2, Q-3): The root is a blank node unless the caller names an IRI. With no root
  named, the reader takes the one node of the graph typed with the class's IRI that is no triple's
  object; none or several is a `ValueError`, and the caller names the root. *Rejected:* always a
  named root (a made-up IRI per value); the first typed node (silent on two); a marker predicate.
- **DEC-3** (Q-4): On the value path, a slot nests (a node of the graph) when it is owned or its
  range class has no identifier slot, LinkML's own inlining rule; any other class-ranged slot is an
  IRI. The aggregate path is unchanged. *Rejected:* requiring `owned` on value slots (a generator
  rule and a model change for every value).
- **DEC-4** (Q-5): An absent multivalued slot reads back as `[]` on the value path, so `[]` and
  `None` both come back as `[]`. *Rejected:* an `rdf:nil` marker; reading `None` (fails #530's
  acceptance).
- **DEC-5** (Q-6): A list keeps no order (RDF); the reader returns nested values sorted by their
  JSON dump and other values by text, the same list on every read. *Rejected:* `rdf:List` (No-gos).
- **DEC-6**: Both methods refuse a class with an identifier slot (`ValueError`, naming
  `to_graph` / `from_graph`); a value that does not validate raises the generated class's
  `ValidationError`, as `from_graph` does.
- **DEC-7** (Q-7, P-0008): The mapper's own rules write and read values; LinkML's loader is not
  used (it fails on `class_class_uri`), and a test proves the reader reads what LinkML's
  `RDFLibDumper` writes. *Rejected:* the dumper for writing (two encodings of one value).
- **DEC-8** (Q-8): No generator, model, session or adapter change; no `make generate`.

## Rabbit-holes

- The value path shares `_write` / `_read` with the aggregate path; it must not change what the
  aggregate path writes or reads (every existing mapper test stays unchanged and green).
- Root search must not depend on the node being a `BNode`: a store may hand back blank nodes
  relabelled, and a caller may name an IRI root (`design.md#d-2`).
- Equality of a read value with the original holds for lists already in the reader's order;
  tests compare such lists, never rely on insertion order (DEC-5).

## No-gos

- Ordered lists (`rdf:List`, `list_elements_ordered`). Trigger: a consumer needs a value's order.
- A session call that loads a value (`Session.load_value`) or a `load_graph` taking a `Graph`.
  Trigger: a second consumer repeats the serialise-and-load lines.
- Changing the aggregate path's nesting or empty-list reading.
- A value class with an identifier, or an inlined class with an identifier inside a value.
- Patching the generated classes so LinkML's `RDFLibLoader` works.

---

## What Changes

- `Mapper.value_to_graph` and `Mapper.value_from_graph` (new, public through `Mapper`).
- Docs: `user-manual/files.adoc` (a value in a loaded graph), `architecture/generation.adoc`
  (a value is never stored as an aggregate, but may be written into a graph).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: ADDED "A value maps to and from a graph".
- `rp-generation`: MODIFIED "A value module generates never-stored domain values" (never stored as
  an aggregate; the mapper may write it into a graph).

## Impact

`rdf_persistence/persistence/services/mapper.py`; tests `tests/unit/persistence/test_mapper_values.py`
(new), `tests/feature/value_class_mapping.feature` and `test_value_class_mapping.py` (new),
`tests/integration/store/test_loading.py`; `tests/audit/scenario-map.csv`; docs
`user-manual/files.adoc`, `architecture/generation.adoc`; `CHANGELOG.md`. No model change, no
`make generate`, no adapter change.
