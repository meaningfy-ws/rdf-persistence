"""What the search conformance cases share: the IRIs, the lookup rows, the seeding and the plan builder (search D-7).

``search_conformance`` holds the cases; this module holds what builds their data and their plans, so
each case reads as the data it seeds and the roots it expects.
"""

from collections.abc import Sequence

from rdflib import RDF, RDFS, SKOS, Literal, URIRef

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import fill, term, triples_block
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    LookupKind,
    LookupRow,
    SearchHits,
    SearchPlan,
)
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v

EX = "http://example.org/"
REGISTRY = URIRef(f"{EX}registry")
BOOK, TERM, OTHER = (URIRef(f"{EX}{name}") for name in ("Book", "Term", "Other"))
DESCRIPTION, NOTE = URIRef(f"{EX}description"), URIRef(f"{EX}note")
LABEL = SKOS.prefLabel

_SEED = "INSERT DATA { GRAPH $registry { $entry } GRAPH $graph { $triples } }"


def lookup_rows(*rows: tuple[URIRef, URIRef, LookupKind]) -> list[LookupRow]:
    """The rows of ``(class, predicate, kind)`` triples."""
    return [
        LookupRow(class_iri=str(cls), row_predicate=str(p), row_kind=kind) for cls, p, kind in rows
    ]


BOOK_ROWS = lookup_rows(
    (BOOK, LABEL, LookupKind.LABEL),
    (BOOK, DESCRIPTION, LookupKind.MARKED),
)
TERM_ROWS = lookup_rows(
    (TERM, RDFS.label, LookupKind.LABEL),
    (TERM, SKOS.definition, LookupKind.MARKED),
    (TERM, NOTE, LookupKind.MARKED),
)


def root(n: int) -> str:
    """The IRI of the n-th aggregate a case seeds."""
    return f"{EX}things/{n:04d}"


async def seed(
    store: Store,
    dataset: str,
    registry: URIRef,
    iri: str,
    cls: URIRef,
    *values: tuple[URIRef, Literal],
) -> None:
    """Store the aggregate ``iri`` of ``cls``: its registry row and its graph, holding ``values``."""
    node, graph = URIRef(iri), graph_iri(iri)
    entry = triples_block(
        [
            (graph, v.REGISTRY_KIND, v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            (graph, v.REGISTRY_OWNED_BY, node),
        ]
    )
    triples = triples_block([(node, RDF.type, cls), *[(node, p, o) for p, o in values]])
    text = fill(_SEED, registry=term(registry), entry=entry, graph=term(graph), triples=triples)
    await store.update(dataset, text)


def plan(  # noqa: PLR0913 -- a plan's own options, all keyword-only
    *words: str,
    types: Sequence[URIRef] = (BOOK,),
    rows: Sequence[LookupRow] | None = None,
    lang: str | None = None,
    hidden: Sequence[str] = (),
    limit: int = 20,
    offset: int = 0,
) -> SearchPlan:
    """The plan for ``words`` over ``types``: the rows of those types unless ``rows`` are given."""
    chosen = {str(t) for t in types}
    every = [*BOOK_ROWS, *TERM_ROWS]
    return SearchPlan(
        search_words=list(words),
        types=sorted(chosen),
        rows=[r for r in every if r.class_iri in chosen] if rows is None else list(rows),
        search_language=lang,
        hidden_graphs=list(hidden),
        limit=limit,
        offset=offset,
    )


async def found(catalogue: Catalogue, search: SearchPlan) -> SearchHits:
    """The hits of ``search``."""
    return await catalogue.search(search)


def numbers(hits: SearchHits) -> list[int]:
    """The numbers of the roots of ``hits``, as ``root`` made them, in order."""
    return [int(iri.rsplit("/", 1)[1]) for iri in hits.hit_roots]
