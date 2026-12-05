"""The SPARQL Catalogue's lookup over the fake store: ranks, the label order and the types in scope (catalogue-port D-14, D-17)."""

import pytest
from rdflib import RDF, RDFS, SKOS, Literal, URIRef

from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    LookupKind,
    LookupPlan,
    LookupRow,
)
from rdf_persistence.persistence.services.session import Session
from tests.toy import AUTHOR, BOOK_CLASS, author_iri, book_iri

pytestmark = pytest.mark.spec("rp-catalogue", "Lookup finds aggregates across types by text")

TERM = URIRef("https://example.org/ns/library#Term")
ROWS = [
    LookupRow(class_iri=str(c), row_predicate=str(p), row_kind=k)
    for c, p, k in (
        (BOOK_CLASS, SKOS.prefLabel, LookupKind.LABEL),
        (AUTHOR, SKOS.prefLabel, LookupKind.LABEL),
        (TERM, RDFS.label, LookupKind.LABEL),
        (TERM, SKOS.definition, LookupKind.MARKED),
    )
]


def plan_for(text: str, *, types=(BOOK_CLASS, AUTHOR, TERM), **update: object) -> LookupPlan:
    rows = [row for row in ROWS if row.class_iri in {str(t) for t in types}]
    return LookupPlan(
        lookup_text=text, types=[str(t) for t in types], rows=rows, limit=20, **update
    )  # type: ignore[arg-type]


async def stored(session: Session, iri: str, cls: URIRef, *values: tuple[URIRef, Literal]) -> None:
    root = URIRef(iri)
    await session.add_graph(iri, [(root, RDF.type, cls), *[(root, p, o) for p, o in values]])


def labelled(text: str, lang: str | None = None) -> tuple[URIRef, Literal]:
    return SKOS.prefLabel, Literal(text, lang=lang)


def numbers(roots: list[URIRef]) -> list[int]:
    return [next(n for n in range(1, 100) if book_iri(n) == str(root)) for root in roots]


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "exact, then prefix, then the rest",
)
async def test_the_groups_come_in_rank_order_each_by_its_lowest_label_value_then_by_iri(
    toy_session,
):
    # 1: the IRI asked; 2, 3: label equal (two books of one label, by IRI); 4, 5: starts with, by label;
    # 6: contains; 7: another marked slot only; 8: no match
    await stored(toy_session, book_iri(1), BOOK_CLASS, labelled("Emma"))
    await stored(toy_session, book_iri(3), BOOK_CLASS, labelled("DUNE"))
    await stored(toy_session, book_iri(2), BOOK_CLASS, labelled("dune"))
    await stored(toy_session, book_iri(5), BOOK_CLASS, labelled("Dune Messiah"))
    await stored(toy_session, book_iri(4), BOOK_CLASS, labelled("Dune Encyclopedia"))
    await stored(toy_session, book_iri(6), BOOK_CLASS, labelled("Children of Dune"))
    await stored(
        toy_session,
        book_iri(7),
        TERM,
        (RDFS.label, Literal("Aardvark", lang="en")),  # sorts before "Children of Dune"
        (SKOS.definition, Literal("A dune animal", lang="en")),
    )
    await stored(toy_session, book_iri(8), BOOK_CLASS, labelled("Emma"))
    found = await toy_session.catalogue.lookup(plan_for("dune", candidates=[book_iri(1)]))
    assert numbers(found) == [1, 2, 3, 4, 5, 6, 7], (
        "the IRI, equal labels by IRI, starts-with by label, contains, the marked slot; no Emma"
    )


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "ordered by the lowest label value",
)
@pytest.mark.parametrize(
    ("text", "expected"),
    [("o", [1, 3, 2]), ("BIBLIO", [3])],
    ids=["lowest-label-value-of-any-language", "any-language-ignoring-case"],
)
async def test_a_label_in_any_language_matches_and_orders_by_the_lowest_value(
    toy_session, text, expected
):
    await stored(
        toy_session,
        book_iri(1),
        TERM,
        (RDFS.label, Literal("Zoo", lang="en")),
        (RDFS.label, Literal("atlas", lang="fr")),
    )
    await stored(toy_session, book_iri(2), TERM, (RDFS.label, Literal("Book", lang="en")))
    await stored(toy_session, book_iri(3), TERM, (RDFS.label, Literal("Bibliothèque", lang="fr")))
    found = await toy_session.catalogue.lookup(plan_for(text))
    assert numbers(found) == expected, "a tagged label matches as a plain one; A's `atlas` < Book"


async def test_a_lookup_with_no_match_answers_nothing(toy_session):  # S2-5
    await stored(toy_session, book_iri(1), BOOK_CLASS, labelled("Emma"))
    found = await toy_session.catalogue.lookup(plan_for("nobody", candidates=[book_iri(9)]))
    assert found == [], "no root: not the one unbound row an aggregate query gives on no match"


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "an exact IRI outside the types asked",
)
@pytest.mark.parametrize(
    ("text", "types", "hide", "exact", "expected"),
    [
        ("dune", (BOOK_CLASS, AUTHOR), None, None, [book_iri(1), book_iri(2), author_iri(1)]),
        ("dune", (BOOK_CLASS,), None, None, [book_iri(1), book_iri(2)]),
        ("dune", (BOOK_CLASS, AUTHOR), book_iri(2), None, [book_iri(1), author_iri(1)]),
        ("nobody", (BOOK_CLASS,), None, author_iri(1), []),
        ("nobody", (BOOK_CLASS, AUTHOR), None, author_iri(1), [author_iri(1)]),
    ],
    ids=["all-types", "narrowed", "hidden-graph", "exact-iri-outside-types", "exact-iri-in-types"],
)
async def test_only_aggregates_of_the_types_in_scope_and_not_hidden_are_answered(
    toy_session, text, types, hide, exact, expected
):
    await stored(toy_session, book_iri(1), BOOK_CLASS, labelled("Dune"))
    await stored(toy_session, book_iri(2), BOOK_CLASS, labelled("Dune Messiah"))
    await stored(toy_session, author_iri(1), AUTHOR, labelled("Dune Fan Club"))
    plan = plan_for(
        text,
        types=types,
        candidates=[exact] if exact else None,
        hidden_graphs=[str(graph_iri(hide))] if hide else None,
    )
    found = await toy_session.catalogue.lookup(plan)
    assert sorted(map(str, found)) == sorted(expected), (
        "the roots of the types in scope, not hidden"
    )
