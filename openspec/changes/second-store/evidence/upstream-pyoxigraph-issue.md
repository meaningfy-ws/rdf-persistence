# Draft upstream issues for oxigraph/oxigraph (not filed: needs the owner's yes)

Measured on `pyoxigraph` 0.5.13, Python 3.13, x86-64 Linux.

## 1. A default graph built from several graphs keeps duplicate triples

```python
from pyoxigraph import NamedNode, Quad, Store

store = Store()
s, p, o = (NamedNode(f"urn:x:{n}") for n in "spo")
g1, g2 = NamedNode("urn:x:g1"), NamedNode("urn:x:g2")
store.add(Quad(s, p, o, g1))
store.add(Quad(s, p, o, g2))
rows = store.query("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }", default_graph=[g1, g2])
print(next(iter(rows))["n"].value)  # 2
```

Expected: 1. The default graph of a dataset with several `FROM` (or `default-graph-uri`) graphs is
their RDF merge, a set of triples (SPARQL 1.1 Query, section 13.2); Apache Jena Fuseki answers 1.
`use_default_graph_as_union=True` also answers 2.

## 2. A deeply nested query text overflows the stack and kills the process

```python
from pyoxigraph import Store

Store().query("ASK { FILTER(" + "1+" * 8000 + "1 > 0) }")  # SIGSEGV, exit 139
```

Expected: an exception (`SyntaxError` or `RecursionError`), not a crash. Nested braces,
parentheses and nested triple terms in N-Quads behave the same way.
