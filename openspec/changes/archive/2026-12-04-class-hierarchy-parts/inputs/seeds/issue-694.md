<!-- verbatim from meaningfy-ws/rdf-persistence #694, read 2026-12-02 -->
# #694 refactor: one most-specific class rule or a stated exception

The library has two "most specific class" rules.

`review-floor-sweep` (#689) put one rule in `rdf_persistence/schema/services/specificity.py` (`most_specific`: of the given classes, one whose family holds none of the others, decided by class IRI; of several leaves, the first by name; none when two share a `class_uri`), used by `Documents`, the collections route, the referrers' address and `collection_class`.

`rdf_persistence/collaboration/services/aggregate_validators.py` keeps its own `_most_specific`, older than that change: the one type every other type descends from, through its `lines` map, and None when there is none. The two disagree for two unrelated types: the shared rule takes the first by name, the validators' rule takes none.

The stricter answer may be intended for validation (a validator should not pick a type at random), but nothing says so, and `specificity.py`'s docstring claims one rule. Raised by the epic's full review (L3 S1 and the L4+L5 notes, `openspec/changes/archive/2026-12-02-review-floor-sweep/design.md`).

**To decide:** state why the validators keep the stricter rule (a line in both docstrings), or make it a mode of the shared rule, with a test of the two-unrelated-types case either way.

