# Q&A record of value-class-mapping (secondary; never deleted or groomed)

The planner ran as a subagent with the owner away and could not ask. Each question holds the
options, the answer the planner recommends, and its evidence; every answer is a DEC of
`proposal.md` with status **proposed, owner to confirm**. A different answer re-opens the PLAN, not
the EPIC, unless it is marked as a re-shape. Code facts were read on `develop` at `9eed2ea1`.

## Round 1 (2026-11-29)

**Q-1 What API?** A. Two new `Mapper` methods, `value_to_graph(obj, root=None) -> Graph` and
`value_from_graph(cls, graph, root=None)`. B. An optional root on `to_graph` / `from_graph`.
C. Free functions. Answer A (DEC-1). Evidence: `from_graph` takes a `graph_iri` for the tracking
slots (`mapper.py` l.227-242) and `to_graph` an aggregate's `id` (l.167-171); a value has neither.
C would need the view and the models the `Mapper` already holds.

**Q-2 Named or blank root?** A. Blank by default, named when the caller gives one. B. Always named.
C. Always blank. Answer A (DEC-2). Evidence: the issue's expected API; `RDFLibDumper` writes a blank
root; a caller that wants a stable IRI may still name one.

**Q-3 How is a blank root found?** A. The one node typed with the class IRI that is no triple's
object; none or several is a `ValueError`, and the caller names one. B. The first typed node.
C. A marker predicate. Answer A (DEC-2). Evidence: a nested value is always some triple's object
(`_write_part`, l.219-223); B is silent on a graph holding two; C adds vocabulary.

**Q-4 Which slots nest?** The fixture `LoanCheck.check_findings` ranges over `LoanFinding`, which has
no identifier and is not `owned` (value modules are exempt from the ownership rules, rp-generation
"A value module generates never-stored domain values"). Today `_term` raises on it (l.215) and
`_value` reads it as an IRI string (l.294-296). A. On the value path, a slot nests when it is owned
or its range class has no identifier slot (LinkML inlines such a class). B. Require `owned` on value
slots. Answer A (DEC-3). Evidence: B needs a generator rule change and a model change for every value.

**Q-5 Empty list.** Nothing is written for `[]` or `None` (`_listed`, l.336-339); the generated
default is `None` (`loan_checks.py` l.58), so `[]` reads back as `None` today. A. Read an absent
multivalued slot as `[]` on the value path. B. Write `rdf:nil` for `[]`. C. Keep `None`. Answer A
(DEC-4). Evidence: B makes `rdf:nil` read as a finding by any other reader of the graph (SPARQL,
LinkML's loader, the generated shape's `sh:BlankNodeOrIRI` lets it pass), and neither LinkML's
dumper nor the aggregate path writes it; C fails the issue's acceptance.

**Q-6 Order of a list.** RDF keeps no order; `_read` sorts objects by text (l.262), and a blank
node's label is random, so nested values come back in a random order. A. Sort nested values by
their JSON dump: deterministic, order not kept. B. `rdf:List`. Answer A (DEC-5); B a No-go.

**Q-7 Reuse LinkML's dumper and loader (P-0008)?** The loader fails on `class_class_uri`; the
dumper writes and differs from the mapper's own rules (mapper.py docstring, l.8-14). A. Extend the
mapper; prove by a test that it reads what `RDFLibDumper` writes. B. Dumper for writing, mapper for
reading. Answer A (DEC-7).

**Q-8 Generator, model or session change?** None needed: the value classes are generated already,
and `load_graph` / `replace_graph(loaded_graphs=…)` / `loaded_graph` store and read the graph.
Answer: no change (DEC-8); no task edits an `rp-manifest.json` input, so no `make generate`.

**Q-9 Test scenarios and risks.** Taken from the issue's acceptance plus the edges found in Q-3 to
Q-6; risks asked by the general questions of R-0002 (`design.md#risks`).

## Round 2: the owner's decisions (2026-11-29, relayed by the coordinator)

- Accepted as proposed: DEC-1 (the two methods, the existing ones unchanged, a class with an id
  refused), DEC-4 (a missing list reads as `[]`), DEC-5 (a stable deterministic order, not the
  original), and DEC-3, DEC-6, DEC-8.
- **Changed, DEC-2:** the root is always a named IRI the caller gives; `root` is required on both
  methods; no blank-node root and no root-finding by structure. Q-2's answer is B, Q-3 falls away.
- Followed through by the planner: DEC-7 keeps the mapper's own rules but drops the test that read
  LinkML's `RDFLibDumper` output (its blank root cannot be read by a named-root reader as it is);
  `value_to_graph` is the only supported producer. Tests T1, T2, T5 rewritten, T8 dropped, task
  1.2 (the interop) removed and the later tasks renumbered.
