# Upstream issues for oxigraph/oxigraph

1 is filed as oxigraph/oxigraph#2145 and 2 as oxigraph/oxigraph#2146. 3 and 4 are drafts, not
filed: filing needs the owner's yes.

Measured on `pyoxigraph` 0.5.13, Python 3.13, x86-64 Linux; no later version was tried.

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

## 3. `NOT IN ()` removes every solution

```python
from pyoxigraph import NamedNode, Quad, Store

store = Store()
store.add(Quad(NamedNode("urn:x:s"), NamedNode("urn:x:p"), NamedNode("urn:x:o")))
print(len(list(store.query("SELECT ?s WHERE { ?s ?p ?o FILTER(?s NOT IN ()) }"))))  # 0
```

Expected: 1. `NOT IN` of an empty list is true (SPARQL 1.1 Query, section 17.4.1.10); Apache Jena
Fuseki keeps the row. `FILTER(!(?s IN ()))` also answers 0.

## 4. A space between `CONCAT` or `COALESCE` and `(` is a parse error

```python
from pyoxigraph import Store

Store().query('SELECT (CONCAT ("a") AS ?v) {}')  # SyntaxError: expected ENCODE_FOR_URI
Store().query('SELECT (CONCAT("a") AS ?v) {}')  # parses
```

Expected: both parse, as white space between tokens is not significant (SPARQL 1.1 Query, section
19.3). `COALESCE (?x, 1)` fails the same way; `STR (?x)` parses.
