"""A catalogue of 1,226 aggregates written straight to a Fuseki dataset, for the catalogue timings.

Used by the timing spike (``openspec/changes/catalogue-port/evidence/probes``) and, later, by the
catalogue budgets of this tier. It writes RDF, never generated classes: the timings need the shape
and the weight of the data, not its decoding. Each aggregate has its own graph and a registry entry;
its graph holds a label in two languages, a description in two languages, a code, six string slots,
two references and two owned parts, so a body weighs like a real one.
"""

from dataclasses import dataclass
from uuid import UUID

from rdflib import RDF, XSD, Dataset, Graph, Literal, URIRef

from rdf_persistence import FusekiStore
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services import vocabulary as v

TENANT = "https://example.org/libraries/catalogue"
REGISTRY = URIRef(f"{TENANT}/registry")
LIB = "https://example.org/ns/library#"
BIBO = "http://purl.org/ontology/bibo/"
SKOS = "http://www.w3.org/2004/02/skos/core#"
DCT = "http://purl.org/dc/terms/"

LABEL = URIRef(SKOS + "prefLabel")
DESCRIPTION = URIRef(DCT + "description")
CODE = URIRef(BIBO + "isbn")
WRITTEN_BY, SEQUEL_OF, CHAPTER = (URIRef(LIB + n) for n in ("writtenBy", "sequelOf", "chapter"))
NUMBER = URIRef(BIBO + "chapter")
STRING_SLOTS = tuple(URIRef(f"{LIB}slot{n}") for n in range(1, 7))
CHAPTER_CLASS = URIRef(BIBO + "Chapter")
BOOK, PAMPHLET, MAGAZINE, AUTHOR = (
    URIRef(BIBO + "Book"),
    URIRef(LIB + "Pamphlet"),
    URIRef(LIB + "Magazine"),
    URIRef(LIB + "Author"),
)
# (rp_path, class, how many): 1,226 in all, as the demo this stands for.
type Classes = tuple[tuple[str, URIRef, int], ...]
CLASSES: Classes = (
    ("books", BOOK, 800),
    ("pamphlets", PAMPHLET, 200),
    ("magazines", MAGAZINE, 100),
    ("authors", AUTHOR, 126),
)
TOTAL = sum(count for _, _, count in CLASSES)
DESCRIBE = (
    "A long description of the entry, written for the catalogue, that runs over a few sentences"
)
# The words the search guard looks for: in the English description of every fourth entry (search D-8).
SEARCHED = "desert planet"


@dataclass(frozen=True)
class Entry:
    """One aggregate of the catalogue: its root, its class, its number and its graph."""

    root: URIRef
    type: URIRef
    number: int
    graph: Graph

    @property
    def name(self) -> URIRef:
        """The IRI of the aggregate's named graph."""
        return graph_iri(str(self.root))


def _roots(classes: Classes, tenant: str) -> list[tuple[URIRef, URIRef, int]]:
    roots: list[tuple[URIRef, URIRef, int]] = []
    for path, cls, count in classes:
        for _ in range(count):
            n = len(roots)
            roots.append((URIRef(f"{tenant}/{path}/{UUID(int=n + 1)}"), cls, n))
    return roots


def _body(
    root: URIRef, cls: URIRef, n: int, roots: list[tuple[URIRef, URIRef, int]], authors: int
) -> Graph:
    graph = Graph()
    graph.add((root, RDF.type, cls))
    for tag, word in (("en", "Dune Chronicle"), ("de", "Dünen Chronik")):
        graph.add((root, LABEL, Literal(f"{word} {n:04d}", lang=tag)))
        said = f"{DESCRIBE} number {n} in {tag}"
        if tag == "en" and n % 4 == 0:
            said = f"{said}, on a {SEARCHED}"
        graph.add((root, DESCRIPTION, Literal(said, lang=tag)))
    graph.add((root, CODE, Literal(f"CODE-{n:05d}")))
    for k, slot in enumerate(STRING_SLOTS):
        graph.add((root, slot, Literal(f"value {k} of the entry {n}, a short string")))
    graph.add((root, WRITTEN_BY, roots[-1 - n % authors][0]))
    graph.add((root, SEQUEL_OF, roots[(n + 1) % len(roots)][0]))
    for part in (1, 2):
        node = URIRef(f"{root}/part/{part}")
        graph.add((root, CHAPTER, node))
        graph.add((node, RDF.type, CHAPTER_CLASS))
        graph.add((node, NUMBER, Literal(part, datatype=XSD.integer)))
        graph.add((node, DESCRIPTION, Literal(f"Part {part} of the entry {n}", lang="en")))
    return graph


def entries(classes: Classes = CLASSES, tenant: str = TENANT, scale: int = 1) -> list[Entry]:
    """The aggregates of ``classes`` (1,226 by default) under ``tenant``, ``scale`` times each class count, in IRI order within each class."""
    classes = tuple((path, cls, count * scale) for path, cls, count in classes)
    roots = _roots(classes, tenant)
    authors = classes[-1][2]
    return [Entry(root, cls, n, _body(root, cls, n, roots, authors)) for root, cls, n in roots]


def dataset(catalogue: list[Entry], tenant: str = TENANT) -> Dataset:
    """The registry graph of ``tenant`` and one graph per aggregate, as one dataset."""
    data = Dataset()
    registry = data.graph(URIRef(f"{tenant}/registry"))
    for entry in catalogue:
        registry.add((entry.name, v.REGISTRY_GRAPH, entry.name))
        registry.add((entry.name, v.REGISTRY_KIND, v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]))
        registry.add((entry.name, v.REGISTRY_OWNED_BY, entry.root))
        named = data.graph(entry.name)
        for triple in entry.graph:
            named.add(triple)
    return data


async def load(store: FusekiStore, database: str, catalogue: list[Entry]) -> None:
    """Create ``database`` and write the catalogue into it with one request."""
    await store.create_dataset(database)
    await store.import_quads(database, dataset(catalogue).serialize(format="nquads").encode())
