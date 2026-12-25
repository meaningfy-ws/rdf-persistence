"""Attack on the query builders: an IRI that would leave its ``<...>`` is refused in every slot, and a
cursor's root stays one literal. ``term()`` itself is proven in ``tests/unit/core/test_sparql.py``."""

import pytest
from rdflib import Literal, URIRef
from rdflib.plugins.sparql import prepareQuery

from rdf_persistence.core.domain.generated.rp_core import AggregateKey
from rdf_persistence.core.domain.sparql import SparqlError, term
from rdf_persistence.persistence.services.catalogue_queries import (
    body_query,
    graphs_query,
    summary_query,
    walk_query,
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    KeysetPosition,
    ListPlan,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.listing_query import listing_query
from rdf_persistence.persistence.services.unique_keys import (
    KeyClaim,
    diagnosis,
    duplicates_query,
    guard,
)
from rdf_persistence.persistence.services.write_request import add_parts, remove_parts

pytestmark = pytest.mark.spec("rp-aggregate-store", "SPARQL is never built by concatenating input")

OK = "https://example.org/x"
GOOD = URIRef(OK)
HOSTILE_IRIS = [f"{OK}{bad}DROP ALL" for bad in ("> } ; ", "\n", '"', "}", " ")]


def plan(**fields) -> ListPlan:
    return ListPlan(**{"target": OK, "limit": 5, "offset": 0, **fields})


def joined(collection=OK, graph=OK, rule=OK) -> MemberJoin:
    source = MemberSource(source_collection=collection, source_graph=graph, rule_targets=[rule])
    return MemberJoin(join_sources=[source])


def key(root_class=OK, predicate=OK) -> AggregateKey:
    return AggregateKey(key_name="k", root_class=root_class, key_predicates=[predicate])


def claim(**fields) -> KeyClaim:
    return KeyClaim(key(**fields), OK, (Literal("v"),))


def listing(**fields) -> str:
    return listing_query(GOOD, plan(**fields))


SLOTS = {
    "registry": lambda h: listing_query(URIRef(h), plan()),
    "target": lambda h: listing(target=h),
    "targets": lambda h: listing(targets=[h]),
    "sort_by": lambda h: listing(sort_by=h),
    "stamp_sort_by": lambda h: listing(sort_by=h, sort_on_graph=True),
    "iris": lambda h: listing(iris=[h]),
    "held_iris": lambda h: listing(held_iris=[h]),
    "excluded_iris": lambda h: listing(excluded_iris=[h]),
    "hidden_graphs": lambda h: listing(hidden_graphs=[h]),
    "condition_predicate": lambda h: listing(conditions=[Condition(predicate=h, value="v")]),
    "join_collection": lambda h: listing(held_join=joined(collection=h)),
    "join_graph": lambda h: listing(held_join=joined(graph=h)),
    "join_rule_type": lambda h: listing(excluded_join=joined(rule=h)),
    "summary_predicates": lambda h: summary_query(GOOD, plan(summary_predicates=[h])),
    "summary_stamps": lambda h: summary_query(GOOD, plan(summary_stamps=[h])),
    "walk_target": lambda h: walk_query(GOOD, plan(target=h), None),
    "graphs_roots": lambda h: graphs_query(GOOD, [URIRef(h)], plan()),
    "add_graph": lambda h: add_parts(URIRef(h), GOOD, GOOD, 0, [], []),
    "remove_root": lambda h: remove_parts(GOOD, GOOD, URIRef(h), GOOD, "1"),
    "dependent_pair": lambda h: remove_parts(GOOD, GOOD, GOOD, GOOD, "1", [(GOOD, URIRef(h))]),
    "key_predicate": lambda h: guard(claim(predicate=h), GOOD, []),
    "key_root_class": lambda h: diagnosis([claim(root_class=h)], GOOD, []),
    "key_excluded_root": lambda h: guard(claim(), GOOD, [URIRef(h)]),
    "duplicates_predicate": lambda h: duplicates_query(key(predicate=h), GOOD),
}


@pytest.mark.parametrize("hostile", HOSTILE_IRIS)
@pytest.mark.parametrize("slot", SLOTS)
def test_a_hostile_iri_is_refused_in_every_slot_of_a_builder(slot, hostile) -> None:
    with pytest.raises(SparqlError):
        SLOTS[slot](hostile)


@pytest.mark.parametrize("build", [body_query, summary_query, walk_query])
def test_a_hostile_cursor_root_stays_one_literal(build) -> None:
    root = 'x"\n}\\u0022 > ; DROP ALL ; #'
    position = KeysetPosition(after_root=root)
    if build is walk_query:
        text = build(GOOD, plan(), position)
    else:
        text = build(GOOD, plan(after=position))

    prepareQuery(text)
    assert str(term(Literal(root))) in text, "the root is written as its escaped literal"
    assert text.count("DROP ALL") == text.count(str(term(Literal(root)))), "and nowhere else"
