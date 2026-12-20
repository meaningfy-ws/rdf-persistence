"""Step 8: one AsciiDoc fragment per module (DEC-2, D-2, PD-25).

The stock ``gen-doc`` writes one Markdown page per element and knows nothing of aggregates. This
subclass keeps its ``cardinality`` and ``uri`` helpers, opens the schema through the metamodel import
map, and fills the generated view-models (``DocModule`` and the ones it holds); the template writes
every line of AsciiDoc. Aggregate roles come from the ``schema_structure`` helpers the diagram and the
lock use (D-3), workflows and roles from the annotations ``model_behaviour`` reads, never from files (D-4, D-9).
"""
