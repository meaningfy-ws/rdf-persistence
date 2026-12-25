"""ReferenceCollections.member_source: the join of a plain shelf, else the list of ``members`` (listing-query-cost D-2, D-3)."""

import asyncio
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from rdflib import Dataset, Graph, Literal, URIRef

from rdf_persistence import (
    BadQuery,
    Forbidden,
    InvalidIri,
    NotFound,
    StoredDataInvalid,
    generated_models,
)
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy, load_role_definitions
from rdf_persistence.core.domain.generated.rp_core import Principal, RegistryKind
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.reference_collections.services.collection_rules import rule_plan
from rdf_persistence.reference_collections.services.collection_shape import collection_classes
from rdf_persistence.reference_collections.services.reference_collections import (
    ReferenceCollections,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.fixtures.library.domain.generated.books import Genre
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
    dune,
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


async def put(store: FakeStore, *extra: Literal, iri: str = S1, **slots) -> None:
    """Stores the shelf ``iri`` with ``slots``, and ``extra`` as further ``has_part`` objects."""
    model = a_shelf(iri, **slots)
    triples = list(toy_mapper().to_triples(model))
    triples += [(URIRef(iri), v.HAS_PART, value) for value in extra]
    async with fake_session(store, tenant_iri=TENANT) as session:
        await session.add_graph(iri, triples)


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
@pytest.mark.parametrize("deep", [False, True], ids=["shallow", "deep"])
async def test_a_shelf_with_one_plain_literal_gives_the_member_list(store, deep) -> None:
    await put(store, Literal("loose"), has_part=[B1])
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


# -- the deep walk --------------------------------------------------------------------------------

S2, S3, B2 = shelf_iri(2), shelf_iri(3), book_iri(2)
DEEP = pytest.mark.spec(
    "rp-service-api", JOINED, "a deep listing names only the collections it enters"
)


class Recording(FakeStore):
    """A store that keeps the text of every query it is asked."""

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[str] = []

    async def query(self, dataset: str, sparql: str):
        self.asked.append(sparql)
        return await super().query(dataset, sparql)


def source(iri: str, *, names: bool = True, rule=None) -> MemberSource:
    one = joined(source_names=names, rule=rule).join_sources[0]
    return one.model_copy(update={"source_collection": iri, "source_graph": graph_of(iri)})


async def deep_source(store: FakeStore, access=None, guard=None):
    async with shelves(store, access, guard) as collections:
        return await collections.member_source(S1, deep=True)


async def two_levels(store: FakeStore, **of_s2) -> None:
    """S1 nests B1 and S2; S2 nests B2."""
    await put(store, nests=True, has_part=[B1, S2])
    await put(store, iri=S2, **{"nests": True, "has_part": [B2], **of_s2})


@DEEP
async def test_a_deep_nesting_shelf_gives_one_source_per_collection_and_the_structure(
    store,
) -> None:
    await two_levels(store)
    found = await deep_source(store)
    assert found == MemberJoin(join_sources=[source(S1), source(S2)], join_structure=[S2])


@DEEP
async def test_a_sub_shelf_the_caller_may_not_read_is_not_entered(store) -> None:
    await two_levels(store)
    found = await deep_source(store, held(role("librarian"), bans=[ban(Action.READ, graph_of(S2))]))
    assert found == MemberJoin(join_sources=[source(S1)])


@DEEP
async def test_a_sub_shelf_gives_its_own_rule(store) -> None:
    await two_levels(store, membership_rule=cascade_poetry())
    found = await deep_source(store)
    expected = [source(S1), source(S2, rule=cascade_poetry())]
    assert found == MemberJoin(join_sources=expected, join_structure=[S2])


@DEEP
async def test_a_cycle_of_shelves_ends(store) -> None:
    await two_levels(store, has_part=[S1])
    found = await deep_source(store)
    expected = [source(S1), source(S2)]
    assert found == MemberJoin(join_sources=expected, join_structure=sorted([S1, S2]))


@pytest.mark.spec("rp-service-api", JOINED, "a deep listing of collections")
async def test_a_collection_of_collections_keeps_those_it_enters_as_members(store) -> None:
    await put(store, member_class="Shelf", has_part=[S2])
    await put(store, iri=S2, has_part=[B2])
    found = await deep_source(store)
    assert found == MemberJoin(join_sources=[source(S1), source(S2)])


@DEEP
@pytest.mark.parametrize(
    ("of_s2", "extra"),
    [({"has_part": [B2]}, (Literal("loose"),)), ({"has_part": [B2]}, ())],
    ids=["a plain literal in a sub-shelf", "no literal"],
)
async def test_one_plain_literal_anywhere_gives_the_member_list(store, of_s2, extra) -> None:
    await put(store, nests=True, has_part=[B1, S2])
    await put(store, *extra, iri=S2, **of_s2)
    async with shelves(store) as collections:
        found = await collections.member_source(S1, deep=True)
        listed = await collections.members(S1, deep=True)
    assert (found == listed) is bool(extra), "the member list with a literal, else the join"


@DEEP
@pytest.mark.parametrize(
    "walked",
    [{"nests": True, "has_part": [B1, S2]}, {"member_class": "Shelf", "has_part": [S2]}],
    ids=["nesting", "of collections"],
)
async def test_the_walk_asks_for_no_member_and_reads_no_whole_collection(walked) -> None:
    store = Recording()
    await store.create_dataset(FAKE_DATABASE)
    await put(store, **walked)
    await put(store, iri=S2, has_part=[B2], membership_rule=cascade_poetry())
    store.asked.clear()
    await deep_source(store)
    text = "\n".join(store.asked)
    assert not [b for b in (B1, B2) if b in text], "no query holds a member"
    assert "VALUES ?m" not in text, "no heads of the members are read"
    constructs = [q for q in store.asked if "CONSTRUCT" in q]
    assert all("isLiteral" in q for q in constructs), "every collection is read by its head"
    walks = [q for q in store.asked if "?held_source " in q]
    assert len(walks) == 1, "one walk, of the one collection that enters something"
    targets = (
        list(map(str, collection_classes(VIEW)))
        if "member_class" in walked
        else [str(VIEW.get_uri("Shelf", expand=True))]
    )
    assert all(f"<{t}>" in walks[0] for t in targets), "over the classes D-2 names for the case"
    assert len(constructs) == 2, "one head read per collection entered"


@DEEP
async def test_the_walk_is_trusted_and_asks_no_right_to_list(store) -> None:
    await two_levels(store)
    access = held(direct(Action.READ, graph_of(S1)), direct(Action.READ, graph_of(S2)))
    found = await deep_source(store, access, CallerGuard(POLICY, caller(principal=ADA), access))
    assert found == MemberJoin(join_sources=[source(S1), source(S2)], join_structure=[S2])


@DEEP
@pytest.mark.parametrize(
    ("of_s2", "of_s3", "listable", "error"),
    [
        ({}, {"member_class": "Author"}, True, StoredDataInvalid),
        (
            {"membership_rule": poetry("written_by.label")},
            {"member_class": "Author"},
            True,
            StoredDataInvalid,
        ),
        ({"membership_rule": poetry("written_by.label")}, {}, True, StoredDataInvalid),
        ({"membership_rule": cascade_poetry()}, {}, False, Forbidden),
    ],
    ids=["another member class", "that before the rule", "a rule with a path", "may not list"],
)
async def test_a_refused_sub_collection_raises_where_members_raises(
    store, of_s2, of_s3, listable, error
) -> None:
    await put(store, nests=True, has_part=[S2, S3])
    await put(store, iri=S2, **of_s2)
    await put(store, iri=S3, **of_s3)
    grants = [direct(Action.READ, graph_of(iri)) for iri in (S1, S2, S3)]
    access = held(role("librarian")) if listable else held(*grants)
    guard = CallerGuard(POLICY, caller(principal=ADA), access)
    async with shelves(store, access, guard) as collections:
        refused = await refusal(partial(collections.member_source, deep=True), S1)
        assert refused == await refusal(partial(collections.members, deep=True), S1)
    assert refused[0] is error


# -- the join against ``members``, run under the caller's guard -----------------------------------

SHELVES, BOOKS = (S1, S2, S3), (B1, B2)
# an aggregate the tenant does not hold, and an IRI that is no aggregate of the tenant
STRAYS = (book_iri(9), "https://example.org/elsewhere/thing")
LISTED = [str(VIEW.get_uri(name, expand=True)) for name in ("Book", "Shelf")]
AGGREGATE_KIND = URIRef(str(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]))


async def put_book(store: FakeStore, iri: str, genre: Genre) -> None:
    book = dune(iri, chapters=1).model_copy(update={"genre": genre.value})
    async with fake_session(store, tenant_iri=TENANT) as session:
        await session.add_graph(iri, toy_mapper().to_triples(book))


async def second_graph(store: FakeStore, model, other: str) -> None:
    """Gives the root of ``model`` a second typed aggregate graph, that of ``other``, stating ``model``."""
    extra = URIRef(graph_of(other))
    registry = URIRef(str(DEFAULT_IRIS.registry(TENANT)))
    data = Dataset()
    for triple in toy_mapper().to_triples(model):
        data.graph(extra).add(triple)
    data.graph(registry).add((extra, v.REGISTRY_KIND, AGGREGATE_KIND))
    data.graph(registry).add((extra, v.REGISTRY_OWNED_BY, URIRef(model.id)))
    await store.import_quads(FAKE_DATABASE, data.serialize(format="nquads").encode())


async def both_answers(store: FakeStore, access) -> tuple[object, object]:
    """What a listing held by S1, deep, and one that leaves it out show: by the join, and by
    ``members``; a refusal of the source is its type and text."""
    guard = CallerGuard(POLICY, caller(principal=ADA), access)
    answers = []
    for read in ("member_source", "members"):
        listings = Listings(VIEW)
        async with open_session(
            store,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=Principal(id=ADA),
            listings=listings,
            guard=guard,
        ) as session:
            collections = ReferenceCollections(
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
            try:
                found = await getattr(collections, read)(S1, deep=True)
            except (BadQuery, Forbidden, NotFound, StoredDataInvalid, InvalidIri) as error:
                answers.append((type(error).__name__, str(error)))
                continue
            if isinstance(found, MemberJoin):
                filters = ({"held_join": found}, {"excluded_join": found})
            else:
                iris = found.member_iris or []
                filters = ({"held_iris": iris}, {"excluded_iris": iris})
            pages = []
            for filtered in filters:
                plan = ListPlan(
                    target=LISTED[0],
                    targets=LISTED,
                    projection=ListProjection.IRI,
                    limit=200,
                    offset=0,
                    **filtered,
                )
                page = await session.catalogue.page(plan)
                pages.append((page.total, sorted(str(root) for root, _ in page.items)))
            answers.append(pages)
    return answers[0], answers[1]


@st.composite
def a_nest(draw) -> dict:
    """The slots of three shelves that may hold each other, cycles and strays included."""
    nest = {}
    for iri in SHELVES:
        member_class = draw(st.sampled_from(["Book", "Shelf"]))
        rule = poetry("label", "picked") if member_class == "Shelf" else cascade_poetry()
        held_by_name = st.lists(st.sampled_from([*SHELVES, *BOOKS, *STRAYS]), unique=True)
        nest[iri] = {
            "member_class": member_class,
            "nests": draw(st.booleans()),
            "has_part": draw(held_by_name) or None,
            "membership_rule": draw(st.sampled_from([None, rule])),
            "label": draw(st.sampled_from(["picked", "other"])),
        }
    return nest


async def build(nest: dict) -> FakeStore:
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    await put_book(store, B1, Genre.POETRY)
    await put_book(store, B2, Genre.FICTION)
    for iri, slots in nest.items():
        await put(store, iri=iri, **slots)
    return store


@DEEP
@pytest.mark.slow
@given(nest=a_nest())
def test_a_deep_join_lists_what_members_lists(nest) -> None:
    """INV-1 over nests of nesting shelves and collections of collections; probe of D-4."""

    async def case() -> None:
        store = await build(nest)
        joined_answer, listed_answer = await both_answers(store, held(role("librarian")))
        assert joined_answer == listed_answer, "the join answers as the member list"

    asyncio.run(case())


@DEEP
@pytest.mark.slow
@given(
    nest=a_nest(),
    banned=st.sets(st.sampled_from([S2, S3, B1, B2])),
    seconds=st.sets(st.sampled_from(BOOKS)),
    hidden_seconds=st.booleans(),
)
def test_a_deep_join_hides_what_members_hides(nest, banned, seconds, hidden_seconds) -> None:
    """INV-2 with unreadable sub-collections and members, and books of two typed graphs whose second
    graph may be hidden; probe of D-2. A shelf of two typed graphs is the next test."""

    async def case() -> None:
        store = await build(nest)
        bans = [graph_of(iri) for iri in banned]
        for n, iri in enumerate(sorted(seconds)):
            other = book_iri(100 + n)
            await second_graph(store, dune(iri, chapters=1), other)
            bans += [graph_of(other)] if hidden_seconds else []
        access = held(role("librarian"), bans=[ban(Action.READ, g) for g in bans] or None)
        joined_answer, listed_answer = await both_answers(store, access)
        assert joined_answer == listed_answer, "the join answers as the member list"

    asyncio.run(case())


@DEEP
async def test_a_rule_met_only_in_a_hidden_graph_enters_no_collection(store) -> None:
    """S1, a collection of collections, holds S2 by rule only; only a hidden graph of S2 meets it."""
    await put_book(store, B2, Genre.FICTION)
    await put(store, member_class="Shelf", membership_rule=poetry("label", "picked"))
    await put(store, iri=S2, has_part=[B2], label="other")
    await second_graph(store, a_shelf(S2, label="picked"), shelf_iri(100))
    access = held(role("librarian"), bans=[ban(Action.READ, graph_of(shelf_iri(100)))])
    joined_answer, listed_answer = await both_answers(store, access)
    assert joined_answer == listed_answer, (
        "B2 is held only through a collection members never enters"
    )
