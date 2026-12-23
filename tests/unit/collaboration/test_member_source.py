"""ReferenceCollections.member_source: the join of a plain shelf, else the list of ``members`` (listing-query-cost D-2, D-3)."""

from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef

from rdf_persistence import BadQuery, Forbidden, NotFound, StoredDataInvalid, generated_models
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy, load_role_definitions
from rdf_persistence.collaboration.services.collection_rules import rule_plan
from rdf_persistence.collaboration.services.reference_collections import ReferenceCollections
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    ADA,
    MODULES,
    ROLES,
    TENANT,
    TOY_SCHEMA,
    Action,
    ban,
    book_iri,
    caller,
    direct,
    graph_of,
    held,
    poetry,
    role,
    shelf_iri,
    toy_mapper,
)
from tests.unit.collaboration.collaboration_data import a_shelf, cascade_poetry

JOINED = "A collection filter is joined inside the listing query"
AS_THE_LIST = pytest.mark.spec("rp-service-api", JOINED, "the join answers as the member list")

S1, B1 = shelf_iri(1), book_iri(1)
VIEW = load_schema(TOY_SCHEMA)
POLICY = AccessPolicy.from_rules(AccessRules(load_role_definitions(ROLES)))
SLOTS_POLICY = Path(__file__).parents[2] / "fixtures" / "library" / "library.slots.policy.yaml"
PROTECTED = AccessPolicy.from_document(load_policy(SLOTS_POLICY)).with_slot_rules(VIEW)
SHELF_GRAPH = URIRef(graph_of(S1))


class Hidden(CallerGuard):
    """A guard that shows no ``predicate``, as for a caller who holds no role its slot asks for."""

    def __init__(self, predicate: URIRef, *args) -> None:
        super().__init__(*args)
        self._predicate = predicate

    def visible(self, root: str, graph: Graph) -> Graph:
        shown = Graph()
        shown += (t for t in graph if t[1] != self._predicate)
        return shown


@pytest.fixture
async def store() -> FakeStore:
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    return fake


@asynccontextmanager
async def shelves(store: FakeStore, access=None, guard=None):
    """``ReferenceCollections`` for ada, a librarian unless ``access`` says otherwise."""
    listings = Listings(VIEW)
    access = access or held(role("librarian"))
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        listings=listings,
        guard=guard,
    ) as session:
        yield ReferenceCollections(
            session,
            view=VIEW,
            policy=POLICY,
            iris=DEFAULT_IRIS,
            mapper=toy_mapper(),
            models=generated_models(*MODULES),
            listings=listings,
            caller=caller(principal=ADA),
            access=access,
        )


async def put(store: FakeStore, *extra: Literal, **slots) -> None:
    """Stores the shelf S1 with ``slots``, and ``extra`` as further ``has_part`` objects."""
    model = a_shelf(S1, **slots)
    triples = list(toy_mapper().to_triples(model))
    triples += [(URIRef(S1), v.HAS_PART, value) for value in extra]
    async with fake_session(store, tenant_iri=TENANT) as session:
        await session.add_graph(S1, triples)


@pytest.mark.spec("rp-service-api", JOINED, "a plain shelf is joined")
async def test_a_plain_shelf_gives_the_join_of_its_one_source(store) -> None:
    await put(store, has_part=[book_iri(n) for n in range(1, 1001)])
    async with shelves(store) as collections:
        found = await collections.member_source(S1)
    assert found == joined(source_names=True)


def joined(*, source_names: bool, rule=None) -> MemberJoin:
    """The join of the shelf S1: its ``has_part`` if ``source_names``, and ``rule``'s listing."""
    fields = {}
    if rule is not None:
        plan = rule_plan(Listings(VIEW), a_shelf(S1, membership_rule=rule))
        fields = {"rule_targets": plan.targets, "rule_conditions": plan.conditions}
    source = MemberSource(
        source_collection=S1,
        source_graph=str(SHELF_GRAPH),
        source_names=source_names,
        **fields,
    )
    return MemberJoin(join_sources=[source])


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
@pytest.mark.parametrize("named", [[B1], []], ids=["a rule and has_part", "a rule alone"])
async def test_a_ruled_shelf_gives_its_rule_as_the_listing_of_its_member_class(
    store, named
) -> None:
    await put(store, has_part=named, membership_rule=cascade_poetry())
    async with shelves(store) as collections:
        found = await collections.member_source(S1)
    assert found == joined(source_names=bool(named), rule=cascade_poetry())


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
async def test_a_rule_the_caller_may_not_read_gives_no_rule(store) -> None:
    await put(store, has_part=[B1], membership_rule=cascade_poetry())
    access = held(role("librarian"))
    guard = Hidden(v.MEMBERSHIP_RULE, POLICY, caller(principal=ADA), access)
    async with shelves(store, access, guard) as collections:
        found = await collections.member_source(S1)
    assert found == joined(source_names=True)


@AS_THE_LIST
async def test_an_empty_shelf_gives_a_source_that_names_nothing(store) -> None:
    await put(store)
    async with shelves(store) as collections:
        found = await collections.member_source(S1)
    assert found == joined(source_names=False)


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
@pytest.mark.parametrize(
    ("slots", "policy", "grant", "error"),
    [
        (
            {"membership_rule": poetry("published", "2020-01-01")},
            PROTECTED,
            role("reader"),
            StoredDataInvalid,
        ),
        ({"membership_rule": poetry("written_by.label")}, POLICY, None, StoredDataInvalid),
        (
            {"membership_rule": cascade_poetry(), "member_class": "Chapter"},
            POLICY,
            None,
            StoredDataInvalid,
        ),
        (
            {"membership_rule": poetry("published", "2020-01-01")},
            PROTECTED,
            direct(Action.READ, graph_of(S1)),
            Forbidden,
        ),
    ],
    ids=["a protected slot", "a path", "a class not served", "may not list, before the slot"],
)
async def test_a_rule_members_refuses_is_refused_the_same(
    store, slots, policy, grant, error
) -> None:
    await put(store, **slots)
    access = held(grant or role("librarian"))
    guard = CallerGuard(policy, caller(principal=ADA), access)
    async with shelves(store, access, guard) as collections:
        refused = await refusal(collections.member_source, S1)
        assert refused == await refusal(collections.members, S1)
    assert refused[0] is error


@AS_THE_LIST
@pytest.mark.parametrize(
    ("slots", "extra", "deep"),
    [
        ({"has_part": [B1]}, (), True),
        ({"has_part": [B1]}, (Literal("loose"),), False),
    ],
    ids=["deep", "one plain literal"],
)
async def test_any_other_shelf_gives_the_member_list(store, slots, extra, deep) -> None:
    await put(store, *extra, **slots)
    async with shelves(store) as collections:
        found = await collections.member_source(S1, deep=deep)
        assert found == await collections.members(S1, deep=deep)


@AS_THE_LIST
async def test_a_shelf_whose_has_part_the_caller_may_not_read_names_nothing(store) -> None:
    await put(store, has_part=[B1])
    access = held(role("librarian"))
    guard = Hidden(v.HAS_PART, POLICY, caller(principal=ADA), access)
    async with shelves(store, access, guard) as collections:
        found = await collections.member_source(S1)
    assert found == joined(source_names=False)


async def refusal(read, *arguments) -> tuple[type, str]:
    with pytest.raises((BadQuery, Forbidden, NotFound, StoredDataInvalid)) as raised:
        await read(*arguments)
    return type(raised.value), str(raised.value)


@AS_THE_LIST
async def test_one_language_tagged_has_part_raises_what_members_raises(store) -> None:
    iris = [book_iri(n) for n in range(1, 1001)]
    await put(store, Literal("loose", lang="en"), has_part=iris)
    async with shelves(store) as collections:
        refused = await refusal(collections.member_source, S1)
        assert refused == await refusal(collections.members, S1)
    assert refused[0] is StoredDataInvalid


@AS_THE_LIST
@pytest.mark.parametrize(
    ("iri", "banned", "error"),
    [(B1, False, BadQuery), (shelf_iri(9), False, NotFound), (S1, True, Forbidden)],
    ids=["not a collection", "unknown", "forbidden"],
)
async def test_what_members_refuses_is_refused_the_same(store, iri, banned, error) -> None:
    await put(store, has_part=[B1])
    async with fake_session(store, tenant_iri=TENANT) as session:
        await session.add_graph(
            B1, [(URIRef(B1), URIRef("http://purl.org/dc/terms/title"), Literal("Dune"))]
        )
    bans = [ban(Action.READ, graph_of(S1))] if banned else None
    async with shelves(store, held(role("librarian"), bans=bans)) as collections:
        refused = await refusal(collections.member_source, iri)
        assert refused == await refusal(collections.members, iri)
    assert refused[0] is error
