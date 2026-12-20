"""The guarded catalogue and protected slots (fine-grained-access D-4, DD-4): refused filters and sorts, filtered results."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.domain.generated.rp_access import SlotRule
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import BadQuery, Forbidden
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    ListPlan,
    LookupPlan,
    SearchHits,
    SearchPlan,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.scope_guard import GuardedCatalogue
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import BIBO, TOY_SCHEMA, book_iri, caller, dune, held, role, toy_mapper
from tests.unit.persistence.dependent_helpers import opened
from tests.unit.persistence.scope_guard_helpers import RecordingGuard

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
B1, B2 = book_iri(1), book_iri(2)
BOOK = BIBO + "Book"
NOTE = "https://example.org/ns/library#Note"
MARGIN_NOTE = "https://example.org/ns/library#MarginNote"
PUBLISHED = URIRef("http://purl.org/dc/terms/issued")
TITLE = URIRef("http://purl.org/dc/terms/title")
SEQUEL_OF = URIRef("https://example.org/ns/library#sequelOf")
TEXT = URIRef("http://schema.org/text")

VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")
POLICY = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
OPEN_POLICY = AccessPolicy.from_document(
    DOCUMENT.model_copy(update={"slots": None})
).with_slot_rules(VIEW)
MARGIN_POLICY = AccessPolicy.from_document(
    DOCUMENT.model_copy(
        update={
            "slots": [
                SlotRule(class_name="MarginNote", slot_name="text", modifier_roles=["librarian"])
            ]
        }
    )
).with_slot_rules(VIEW)
READER = held(role("reader"))
LIBRARIAN = held(role("librarian"))


class FakeCatalogue:
    """A ``Catalogue`` that records the plans it is given and answers one fixed set of graphs."""

    def __init__(self, graphs: dict[str, Graph]) -> None:
        self.graphs = graphs
        self.plans: list[ListPlan] = []

    def _everything(self) -> Graph:
        merged = Graph()
        for graph in self.graphs.values():
            merged += graph
        return merged

    def _page(self) -> CataloguePage:
        return CataloguePage(items=[(URIRef(i), g) for i, g in self.graphs.items()], offset=0)

    async def construct(self, plan: ListPlan) -> Graph:
        self.plans.append(plan)
        return self._everything()

    async def page(self, plan: ListPlan) -> CataloguePage:
        self.plans.append(plan)
        return self._page()

    async def lookup(self, plan: LookupPlan) -> list[URIRef]:
        return []

    async def search(self, plan: SearchPlan) -> SearchHits:
        return SearchHits(hit_roots=[], has_more=False)

    async def walk(self, plan: ListPlan) -> AsyncIterator[CataloguePage]:
        self.plans.append(plan)
        yield self._page()


def books() -> dict[str, Graph]:
    return {iri: toy_mapper().to_graph(dune(iri, published="2020-01-01")) for iri in (B1, B2)}


def guarded(policy: AccessPolicy, access) -> tuple[GuardedCatalogue, FakeCatalogue, CallerGuard]:
    guard = CallerGuard(policy, caller(), access)
    inner = FakeCatalogue(books())
    return GuardedCatalogue(inner, guard), inner, guard


def plan(
    conditions: list[Condition] | None = None,
    *,
    sort_by: URIRef | None = None,
    target: str = BOOK,
    targets: list[str] | None = None,
    any_of: list[Condition] | None = None,
    match_any: list[Condition] | None = None,
) -> ListPlan:
    return ListPlan(
        target=target,
        targets=targets or [target],
        conditions=conditions,
        any_of=any_of,
        match_any=match_any,
        sort_by=None if sort_by is None else str(sort_by),
        limit=10,
        offset=0,
    )


PUBLISHED_IS = Condition(predicate=str(PUBLISHED), value="2020-01-01")
TITLE_IS = Condition(predicate=str(TITLE), value="Dune")
PUBLISHED_OF_SEQUEL = Condition(predicate=str(PUBLISHED), value="2020-01-01", via=[str(SEQUEL_OF)])
TEXT_IS = Condition(predicate=str(TEXT), value="a note")
PUBLISHED_ANY = Condition(
    predicate=str(PUBLISHED), value="2020-01-01", any_of=["2020-01-01", "2021-01-01"]
)
TITLE_ANY = Condition(predicate=str(TITLE), value="Dune", any_of=["Dune", "Emma"])
TITLE_HAS = Condition(predicate=str(TITLE), value="dun", contains=True)
PUBLISHED_HAS = Condition(predicate=str(PUBLISHED), value="dun", contains=True)
PUBLISHED_OF_SEQUEL_ANY = Condition(
    predicate=str(PUBLISHED),
    value="2020-01-01",
    any_of=["2020-01-01", "2021-01-01"],
    via=[str(SEQUEL_OF)],
)


@pytest.mark.parametrize(
    ("policy", "access", "asked", "refused"),
    [
        (POLICY, READER, plan([PUBLISHED_IS]), "published"),
        (POLICY, READER, plan(sort_by=PUBLISHED), "published"),
        (POLICY, READER, plan([PUBLISHED_OF_SEQUEL]), "published"),
        (POLICY, LIBRARIAN, plan([PUBLISHED_IS]), None),
        (POLICY, LIBRARIAN, plan(sort_by=PUBLISHED), None),
        (POLICY, LIBRARIAN, plan([PUBLISHED_OF_SEQUEL]), None),
        (POLICY, READER, plan([TITLE_IS], sort_by=TITLE), None),
        (POLICY, READER, plan(any_of=[PUBLISHED_ANY]), "published"),
        (POLICY, READER, plan(any_of=[PUBLISHED_OF_SEQUEL_ANY]), "published"),
        (POLICY, LIBRARIAN, plan(any_of=[PUBLISHED_ANY]), None),
        (POLICY, LIBRARIAN, plan(any_of=[PUBLISHED_OF_SEQUEL_ANY]), None),
        (POLICY, READER, plan(any_of=[TITLE_ANY]), None),
        (POLICY, READER, plan(match_any=[TITLE_HAS, PUBLISHED_HAS]), "published"),
        (POLICY, LIBRARIAN, plan(match_any=[TITLE_HAS, PUBLISHED_HAS]), None),
        (POLICY, READER, plan(match_any=[TITLE_HAS]), None),
        (OPEN_POLICY, READER, plan([PUBLISHED_IS], sort_by=PUBLISHED), None),
        (
            MARGIN_POLICY,
            READER,
            plan([TEXT_IS], target=NOTE, targets=[MARGIN_NOTE, NOTE]),
            "text",
        ),
        (MARGIN_POLICY, READER, plan([TEXT_IS], target=NOTE, targets=[NOTE]), None),
    ],
    ids=[
        "reader filter",
        "reader sort",
        "reader via",
        "librarian filter",
        "librarian sort",
        "librarian via",
        "reader, open slots",
        "reader any-of",
        "reader any-of via",
        "librarian any-of",
        "librarian any-of via",
        "reader any-of, open slot",
        "reader text match on a hidden slot",
        "librarian text match",
        "reader text match, open slot",
        "no rules",
        "family: a rule on a descendant refuses",
        "family: no descendant in the plan",
    ],
)
@pytest.mark.spec(
    "rp-service-api",
    "A listing matches a text in any of several string slots",
    "a slot the caller may not read",
)
async def test_a_filter_or_sort_on_a_slot_the_caller_may_not_read_is_refused(
    policy, access, asked, refused
) -> None:
    """TC-1.4-1 to -4, -7: refused naming the slot, before the inner catalogue is asked; else planned and run."""
    catalogue, inner, _ = guarded(policy, access)
    if refused is None:
        await catalogue.page(asked)
        assert len(inner.plans) == 1, "the plan ran"
        return
    with pytest.raises(BadQuery) as raised:
        await catalogue.page(asked)
    assert str(raised.value) == (
        f"the slot {refused} cannot be used to filter or sort this listing"
    ), "the refusal names the slot of the rule"
    assert not inner.plans, "nothing reached the store"


HIDDEN = "https://example.org/t1/book/9/graph"


@pytest.mark.spec("rp-service-api", "A listing filters by the collections that hold its aggregates")
@pytest.mark.parametrize(
    ("membership", "lists", "refused"),
    [
        ({"held_iris": [B1]}, True, False),
        ({"held_iris": []}, True, False),
        ({"excluded_iris": [B1]}, True, False),
        ({"held_iris": [B1]}, False, True),
        ({"held_iris": []}, False, True),
        ({"excluded_iris": [B1]}, False, True),
    ],
    ids=[
        "held, may list",
        "none held, may list",
        "excluded, may list",
        "held, may not list",
        "none held, may not list",
        "excluded, may not list",
    ],
)
async def test_a_membership_listing_is_an_enumeration_the_guard_hides_and_refuses(
    membership, lists, refused
) -> None:
    """D-9: the resolved IRIs are no ``iris``; the hidden graphs and ``require_listing`` still apply."""
    guard = RecordingGuard(hides=[HIDDEN], lists=lists)
    inner = FakeCatalogue(books())
    catalogue = GuardedCatalogue(inner, guard)
    asked = plan().model_copy(update=membership)
    if refused:
        with pytest.raises(Forbidden):
            await catalogue.page(asked)
        assert not inner.plans, "nothing reached the store"
        return
    await catalogue.page(asked)
    [seen] = inner.plans
    assert seen.hidden_graphs == [HIDDEN], "the guard's hidden graphs are in the plan"
    assert (seen.held_iris, seen.excluded_iris) == (
        asked.held_iris,
        asked.excluded_iris,
    ), "the membership passes through as given"
    assert ("require_listing",) in guard.calls, "the caller was asked whether they may list"


async def test_a_trusted_block_refuses_no_filter() -> None:
    """The toolkit's own listings (a write rule, a membership rule) name any slot."""
    catalogue, inner, guard = guarded(POLICY, READER)
    with guard.trusted("write-rule"):
        await catalogue.page(plan([PUBLISHED_IS]))
    assert len(inner.plans) == 1, "the plan ran"


@pytest.mark.parametrize("method", ["construct", "page", "walk"])
@pytest.mark.parametrize(("access", "sees"), [(READER, False), (LIBRARIAN, True)])
async def test_the_results_of_a_listing_leave_out_hidden_slots(method, access, sees) -> None:
    """DD-4: every item of a construct, page or walk passes the guard, with the caller's tenant roles."""
    catalogue, _, _ = guarded(POLICY, access)
    asked = plan()
    if method == "construct":
        graphs = [await catalogue.construct(asked)]
    elif method == "page":
        graphs = [g for _, g in (await catalogue.page(asked)).items]
    else:
        graphs = [g for page in [p async for p in catalogue.walk(asked)] for _, g in page.items]
    assert graphs, "the listing answered"
    assert all(bool(list(g.triples((None, PUBLISHED, None)))) is sees for g in graphs), (
        "the published triples"
    )
    assert all(len(set(g.subjects(RDF.type, URIRef(BOOK)))) >= 1 for g in graphs), "books stay"
    if method == "construct":
        assert len(set(graphs[0].subjects(RDF.type, URIRef(BOOK)))) == 2, "both books are listed"


async def test_a_stored_rule_on_a_protected_slot_is_refused_by_find(store: FakeStore) -> None:
    """TC-1.4-9: a rule written before the policy is run through the catalogue: refused for a reader."""
    async with opened(store, listings=Listings(VIEW)) as system:
        await system.add_graph(B1, toy_mapper().to_triples(dune(B1, published="2020-01-01")))
    found = {}
    for name, access in (("reader", READER), ("librarian", LIBRARIAN)):
        guard = CallerGuard(POLICY, caller(), access)
        async with opened(store, listings=Listings(VIEW), guard=guard) as session:
            try:
                found[name] = await session.find(Book, published="2020-01-01")
            except BadQuery as refusal:
                found[name] = str(refusal)
    assert found["reader"] == (
        "the slot published cannot be used to filter or sort this listing"
    ), "the reader is refused"
    assert found["librarian"] == [B1], "the librarian finds the book"
