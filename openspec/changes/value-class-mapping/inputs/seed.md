# Seed of value-class-mapping (secondary; never deleted or groomed)

The seed is issue #530, "Mapper: write and read a generated value class (no id) to and from a
graph", read in full on 2026-11-29 with `gh issue view 530`. Related: #301 (value modules).

Its points, as the issue states them:

- **Summary.** A consumer cannot serialise a generated value class (`module_kind: value`: no `id`,
  not an aggregate) to RDF, or read one back from a loaded graph, through the toolkit's public API,
  so a machine-made record that belongs in an aggregate's loaded graph (AG-2) cannot round-trip.
- **Current.** `Mapper.to_graph` / `to_triples` need an `id` (`AttributeError` on a value class).
  `Mapper.from_graph(cls, iri, graph, graph_iri)` reads a value only from a named root; LinkML's
  `RDFLibDumper` writes the root as a blank node, so the consumer would rename it to a made-up IRI.
  LinkML's `RDFLibLoader` fails on these classes (`class_class_uri`).
- **Expected.** The `Mapper` (de)serialises a value class rooted at a node the caller names, or a
  blank node it finds, e.g. `mapper.value_to_graph(obj, root: URIRef | None = None) -> Graph` and
  `mapper.value_from_graph(cls, graph, root: URIRef | None = None)`, with nested inlined classes and
  enums, as for aggregates.
- **Acceptance.** (1) A value class with a nested inlined list and an enum slot, written and read
  back, equals the original, an empty list included. (2) That graph loaded for an aggregate with
  `load_graph`, read with `loaded_graph` and the toolkit, gives the same object back.
- **Why the toolkit.** Loaded graphs are the toolkit's place for machine-made RDF (AG-2), and value
  modules are its own (#301).

The consumer's need (D-12): the first consumer's change `v2-05-target-and-fragments`, R1-2, stores
a value-class report as an aggregate's loaded graph and reads it back.

The brief of the planning session: change id `value-class-mapping`, appetite SMALL to MEDIUM; the
planner decides named vs blank root, how a blank root is found, the API names, and whether any
generator change is needed. The owner is away: every open question is decided as a proposed DEC.
