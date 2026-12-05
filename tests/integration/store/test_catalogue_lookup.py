"""The SPARQL Catalogue's lookup query on a real Fuseki (catalogue-port D-14, D-17): ranks, labels in any language, types in scope."""

import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import RDF, RDFS, SKOS, Literal, URIRef

from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    LookupKind,
    LookupPlan,
    LookupRow,
)
from rdf_persistence.persistence.services.session import Session
from tests.integration.store.sessions import BOOK, book, session_for

pytestmark = pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "an exact IRI outside the types asked",
)

TERM = URIRef("https://example.org/ns/library#Term")
ROWS = [
    LookupRow(class_iri=str(BOOK), row_predicate=str(SKOS.prefLabel), row_kind=LookupKind.LABEL),
    LookupRow(class_iri=str(TERM), row_predicate=str(RDFS.label), row_kind=LookupKind.LABEL),
    LookupRow(class_iri=str(TERM), row_predicate=str(SKOS.definition), row_kind=LookupKind.MARKED),
]


@pytest.fixture
async def store(fuseki) -> AsyncIterator[FusekiStore]:
    async with FusekiStore(fuseki.url, fuseki.user, fuseki.password) as client:
        yield client


@pytest.fixture
async def session(store: FusekiStore) -> AsyncIterator[Session]:
    database = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(database)
    yield session_for(store, database)
    await store.drop_dataset(database)


def plan_for(text: str, *types: URIRef, **update: object) -> LookupPlan:
    chosen = types or (BOOK, TERM)
    return LookupPlan(
        lookup_text=text,
        types=[str(t) for t in chosen],
        rows=[row for row in ROWS if row.class_iri in {str(t) for t in chosen}],
        limit=20,
        **update,  # type: ignore[arg-type]
    )


async def stored(session: Session, n: int, cls: URIRef, *values: tuple[URIRef, Literal]) -> None:
    root = URIRef(book(n))
    await session.add_graph(book(n), [(root, RDF.type, cls), *[(root, p, o) for p, o in values]])


def label(text: str, lang: str | None = None) -> tuple[URIRef, Literal]:
    return (RDFS.label if lang else SKOS.prefLabel), Literal(text, lang=lang)


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "exact, then prefix, then the rest",
)
async def test_the_groups_come_in_rank_order_and_a_label_in_any_language_counts(session):
    await stored(session, 1, BOOK, label("Emma"))  # asked by IRI, whatever its label
    await stored(session, 2, BOOK, label("DUNE"))
    await stored(session, 3, BOOK, label("Dune Messiah"))
    await stored(session, 4, BOOK, label("Children of Dune"))
    await stored(
        session, 5, TERM, label("Aardvark", "en"), (SKOS.definition, Literal("A dune", "en"))
    )
    await stored(session, 6, TERM, label("Sand", "en"), label("Düne", "de"), label("dune", "fr"))
    await stored(session, 7, BOOK, label("Emma"))
    found = await session.catalogue.lookup(plan_for("dune", candidates=[book(1)]))
    assert [str(root) for root in found] == [book(n) for n in (1, 2, 6, 3, 4, 5)], (
        "the IRI; equal labels (a tagged one too); starts with; contains; the marked slot; no Emma"
    )


@pytest.mark.parametrize(
    ("text", "types", "hide", "exact", "expected"),
    [
        ("dune", (BOOK, TERM), None, None, [1, 2, 3]),
        ("dune", (TERM,), None, None, [3]),
        ("dune", (BOOK, TERM), 2, None, [1, 3]),
        ("nobody", (BOOK,), None, 3, []),
        ("nobody", (BOOK, TERM), None, 3, [3]),
        ("nobody", (BOOK, TERM), None, None, []),
    ],
    ids=["all", "narrowed", "hidden", "exact-iri-outside-types", "exact-iri-in-types", "no-match"],
)
async def test_only_aggregates_of_the_types_in_scope_and_not_hidden_are_answered(
    session, text, types, hide, exact, expected
):
    await stored(session, 1, BOOK, label("Dune"))
    await stored(session, 2, BOOK, label("Dune Messiah"))
    await stored(session, 3, TERM, label("Dune Fan Club", "en"))
    plan = plan_for(
        text,
        *types,
        candidates=[book(exact)] if exact else None,
        hidden_graphs=[str(graph_iri(book(hide)))] if hide else None,
    )
    found = await session.catalogue.lookup(plan)
    assert sorted(map(str, found)) == sorted(book(n) for n in expected), (
        "the roots of the types in scope that are not hidden; nothing for no match"
    )
