"""The subscription's types, and the value an activity gives them (graphql-read-write D-12)."""

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from graphql import GraphQLInterfaceType, GraphQLSchema, parse, print_type, validate_schema

from rdf_persistence import GrantSet
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.api.entrypoints.graphql_messages import Operation, activity_messages
from rdf_persistence.api.entrypoints.graphql_names import CLASS_KEY
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.graphql_subscription import activity_value
from rdf_persistence.collaboration.services.referrer_naming import classes_by_iri
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Add,
    Generation,
    Invalidation,
    Remove,
    Replace,
)
from rdf_persistence.schema.services.schema_families import concrete_members
from rdf_persistence.workflow.domain.generated.rp_workflow import Transition
from tests.events_follow import another_book, reshape_grants
from tests.scene import Scene, ban_reading
from tests.toy_service import ADA, ToyService, principal_of
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.subclass_issue import store

pytestmark = pytest.mark.spec(
    "rp-graphql-surface",
    "A client follows a tenant's changes over GraphQL",
    "a change arrives with its aggregate",
)

WHEN = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
ACT, ANN, ONE, TWO = "urn:activity", "urn:ann", "urn:one", "urn:two"


@pytest.fixture(scope="module")
def kit() -> ServiceKit:
    return ToyService().kit


@pytest.fixture(scope="module")
def schema(kit: ServiceKit) -> GraphQLSchema:
    return build_schema(kit)


@pytest.mark.parametrize(
    "printed",
    [
        "type Subscription {\n  activities: RpActivity\n}",
        "type RpActivity {\n  id: ID!\n  kind: String!\n  at: String\n  who: [ID!]!\n"
        "  changed: [RpChange!]!\n  started_at: String\n  service_agent: ID\n}",
        "type RpChange {\n  id: ID!\n  class_name: String\n  version: String\n"
        "  aggregate: RpAggregate\n  at: String\n  ended_version: String\n}",
        "interface RpAggregate {\n  id: ID!\n  version: String\n  allowed_actions: [String!]\n"
        "  held_roles: [String!]\n}",
    ],
    ids=lambda printed: printed.split()[1],
)
def test_the_schema_has_the_subscription_types(schema: GraphQLSchema, printed: str) -> None:
    named = schema.get_type(printed.split()[1])
    assert named is not None, "in the schema"
    assert print_type(named) == printed, "as D-12 prints it"


def test_the_aggregates_and_no_owned_part_implement_rp_aggregate(
    kit: ServiceKit, schema: GraphQLSchema
) -> None:
    interface = cast(GraphQLInterfaceType, schema.get_type("RpAggregate"))
    served = kit.documents.aggregates
    expected = {m for cls in served.values() for m in concrete_members(kit.view, str(cls.name))}
    assert {t.name for t in schema.get_possible_types(interface)} == expected, "aggregates only"
    assert validate_schema(schema) == [], "a schema graphql-core accepts"


def test_an_aggregate_is_the_object_of_its_class(schema: GraphQLSchema) -> None:
    interface = cast(GraphQLInterfaceType, schema.get_type("RpAggregate"))
    assert interface.resolve_type is not None
    value = {CLASS_KEY: "SpecialIssue"}
    found = interface.resolve_type(value, cast(Any, None), interface)
    assert found == "SpecialIssue", "the class it was rendered as"


@pytest.mark.parametrize("name", ["RpActivity", "RpChange", "RpAggregate", "Subscription"])
def test_a_class_named_like_a_subscription_type_stops_the_build(name: str) -> None:
    with pytest.raises(ValueError, match="set `rp_graphql_name` on it"):
        build_schema(named_kit(f"classes: {{{name}: {{}}}}"))


def made(entity: str, version: str, class_iri: str | None = None) -> Generation:
    return Generation(
        activity=ACT, at_time=WHEN, entity=entity, entity_version=version, entity_class=class_iri
    )


def ended(entity: str, version: str, class_iri: str | None = None) -> Invalidation:
    return Invalidation(
        activity=ACT, at_time=WHEN, entity=entity, entity_version=version, entity_class=class_iri
    )


WHEN_TEXT = "2026-01-02T03:04:05Z"  # ``WHEN``, as ``rp-events`` writes it


def change(
    entity: str, class_name: str | None, version: str | None, ended_version: str | None = None
) -> dict[str, str | None]:
    return {
        "id": entity,
        "class_name": class_name,
        "version": version,
        "at": WHEN_TEXT,
        "ended_version": ended_version,
    }


def activities(book: str) -> list[tuple[Activity, list[dict[str, str | None]]]]:
    """Each activity with the changes it gives; ``book`` is the IRI of the class ``Book``."""
    return [
        (Add(id=ACT, generations=[made(ONE, "1", book)]), [change(ONE, "Book", "1")]),
        (
            Replace(
                id=ACT,
                generations=[made(ONE, "2", book)],
                invalidations=[ended(ONE, "1", book)],
            ),
            [change(ONE, "Book", "2", "1")],
        ),
        (
            Transition(id=ACT, used_resource=ONE, generations=[made(ONE, "2", "urn:no-class")]),
            [change(ONE, None, "2")],
        ),
        (Remove(id=ACT, invalidations=[ended(ONE, "1")]), [change(ONE, None, None, "1")]),
        (
            Replace(
                id=ACT,
                generations=[made(TWO, "2", book)],
                invalidations=[ended(ONE, "1", book), ended(TWO, "1", book)],
            ),
            [change(TWO, "Book", "2", "1"), change(ONE, "Book", None, "1")],
        ),
    ]


@pytest.mark.parametrize(
    "case", range(5), ids=["add", "replace", "unknown-class", "remove", "two-aggregates"]
)
def test_an_activity_gives_its_kind_and_its_changes(kit: ServiceKit, case: int) -> None:
    activity, changed = activities(kit.view.get_uri("Book", expand=True))[case]
    value = activity_value(classes_by_iri(kit.view), activity)
    assert (value["id"], value["kind"]) == (ACT, type(activity).__name__), "named by its class"
    assert value["changed"] == changed, "one change per entity, the removals last"


@pytest.mark.parametrize(
    ("activity", "at", "who"),
    [
        (Add(id=ACT, ended_at_time=WHEN, was_associated_with=[ANN]), "2026-01-02T03:04:05Z", [ANN]),
        (Add(id=ACT), None, []),
    ],
    ids=["stated", "unstated"],
)
def test_an_activity_says_when_and_who(
    kit: ServiceKit, activity: Activity, at: str | None, who: list[str]
) -> None:
    value = activity_value(classes_by_iri(kit.view), activity)
    assert (value["at"], value["who"]) == (at, who), "as REST writes them"


@pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL reads what hangs on an aggregate",
    "the same lists as the HTTP API",
)
@pytest.mark.parametrize(
    ("activity", "started_at", "agent"),
    [
        (Add(id=ACT, started_at_time=WHEN, service_agent=ANN), WHEN_TEXT, ANN),
        (Add(id=ACT), None, None),
    ],
    ids=["stated", "unstated"],
)
def test_an_activity_says_when_it_started_and_through_which_agent(
    kit: ServiceKit, activity: Activity, started_at: str | None, agent: str | None
) -> None:
    value = activity_value(classes_by_iri(kit.view), activity)
    assert (value["started_at"], value["service_agent"]) == (started_at, agent), "as REST's"


FOLLOW = (
    "subscription { activities { id changed {"
    " id aggregate { ... on Book { label authors } ... on SpecialIssue { theme } } } } }"
)
DUNE = {"label": "Dune", "authors": ["Herbert"]}


@asynccontextmanager
async def library(**limits: int) -> AsyncIterator[Scene]:
    """The scene (one book) on a toy whose GraphQL bounds are ``limits``."""
    settings = GraphqlSettings(enabled=True, **limits)
    toy = ToyService(toolkit=ToolkitSettings(graphql=settings))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def sent(*items: Activity | str) -> AsyncIterator[Any]:
    """A feed of ``items``."""
    for item in items:
        yield item


def follow(scene: Scene, feed: AsyncIterator[Any], query: str = FOLLOW) -> AsyncGenerator[Any]:
    """ada's messages of ``feed``."""
    kit = scene.service.kit
    operation = Operation(build_schema(kit), parse(query), GraphqlRequest(query=query))
    ada = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)
    tenant = scene.tenant_iri.rsplit("/", 1)[-1]
    return activity_messages(kit, ada, tenant, operation, feed)


def adds(scene: Scene, *entities: str, class_name: str = "Book") -> Add:
    """An ``Add`` of ``entities``, each of ``class_name``."""
    class_iri = scene.service.kit.view.get_uri(class_name, expand=True)
    return Add(id=ACT, generations=[made(e, "1", class_iri) for e in entities])


def aggregates(message: Any) -> list[Any]:
    """The aggregate of each change of a message that has no error."""
    _, result = message
    assert result.errors is None, result.errors
    return [change["aggregate"] for change in result.data["activities"]["changed"]]


async def test_a_created_book_arrives_with_its_title_and_its_author() -> None:
    async with library() as scene:
        (message,) = [m async for m in follow(scene, sent(adds(scene, scene.book_iri)))]
        assert message[0] == ACT, "the activity's IRI, the message's id"
        assert aggregates(message) == [DUNE], "read at delivery"


@pytest.mark.parametrize(
    ("of_activity", "of_change"),
    [
        ({}, {}),
        (
            {"started_at": WHEN_TEXT, "service_agent": ANN},
            {"at": WHEN_TEXT, "ended_version": "1"},
        ),
    ],
    ids=["none-selected", "all-selected"],
)
async def test_a_message_carries_only_what_is_selected_of_the_history_fields(
    of_activity: dict[str, str], of_change: dict[str, str]
) -> None:
    query = (
        f"subscription {{ activities {{ id {' '.join(of_activity)}"
        f" changed {{ id version {' '.join(of_change)} }} }} }}"
    )
    async with library() as scene:
        book = scene.service.kit.view.get_uri("Book", expand=True)
        activity = Replace(
            id=ACT,
            started_at_time=WHEN,
            service_agent=ANN,
            generations=[made(scene.book_iri, "2", book)],
            invalidations=[ended(scene.book_iri, "1", book)],
        )
        ((_, result),) = [m async for m in follow(scene, sent(activity), query)]
        changed = {"id": scene.book_iri, "version": "2", **of_change}
        expected = {"id": ACT, **of_activity, "changed": [changed]}
        assert result.data == {"activities": expected}, result.errors


async def test_a_change_of_a_class_below_a_served_one_is_read() -> None:
    async with library() as scene:
        body = {"type": "SpecialIssue", "label": "one", "description": "d", "theme": "Trees"}
        issue = await store(scene, "SpecialIssue", body)
        activity = adds(scene, issue.iri, class_name="SpecialIssue")
        (message,) = [m async for m in follow(scene, sent(activity))]
        assert aggregates(message) == [{"theme": "Trees"}], "as its concrete class"


@pytest.mark.parametrize("what", ["removal", "tenant-root"])
async def test_nothing_is_read_for_a_removal_or_an_unserved_class(what: str) -> None:
    async with library() as scene:
        activity = {
            "removal": Remove(id=ACT, invalidations=[ended(scene.book_iri, "1")]),
            "tenant-root": adds(scene, scene.tenant_iri, class_name="Library"),
        }[what]
        (message,) = [m async for m in follow(scene, sent(activity))]
        assert aggregates(message) == [None], "null, and no error of a read"


async def test_max_aggregates_counts_again_for_each_message() -> None:
    async with library(max_aggregates=1) as scene:
        activity = adds(scene, scene.book_iri)
        found = [aggregates(m) async for m in follow(scene, sent(activity, activity))]
        assert found == [[DUNE], [DUNE]], "one read each"


async def test_an_error_in_one_message_leaves_the_next() -> None:
    async with library() as scene:
        never_stored = scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "book", "books")
        gone = adds(scene, str(never_stored))
        feed = sent(gone, adds(scene, scene.book_iri))
        first, second = [m async for m in follow(scene, feed)]
        errors = first[1].errors or []
        assert [type(e.original_error) for e in errors] == [NotFound], "REST's problem"
        assert aggregates(second) == [DUNE], "the stream goes on"


async def test_each_message_reads_access_again_and_shows_only_what_it_may() -> None:
    async with library() as scene:
        other, _, _ = await another_book(scene)
        both = adds(scene, scene.book_iri, other)

        async def feed() -> AsyncIterator[Activity]:
            yield both
            await ban_reading(scene, scene.book_iri)
            yield adds(scene, scene.book_iri)  # nothing left of it: no message
            yield both

        query = "subscription { activities { changed { id } } }"
        found = [m[1].data async for m in follow(scene, feed(), query)]
        ids = [[c["id"] for c in data["activities"]["changed"]] for data in found]
        assert ids == [[scene.book_iri, other], [other]], "cut to what may be read now"


async def test_lost_access_leaves_the_generator() -> None:
    async with library() as scene:
        ban = Prohibition(assignee=principal_of(ADA), target=scene.tenant_iri, action=Action.READ)
        await reshape_grants(scene, lambda held: GrantSet(grants=held.grants, prohibitions=[ban]))
        with pytest.raises(Forbidden):
            await anext(follow(scene, sent(adds(scene, scene.book_iri))))


async def test_a_signal_passes_unchanged() -> None:
    async with library() as scene:
        found = [m async for m in follow(scene, sent("reset", "keep-alive"))]
        assert found == ["reset", "keep-alive"], "for the wire to say"


class Sessions:
    """A pass-through spy on the kit's checked sessions: how many opened and closed."""

    def __init__(
        self, kit: ServiceKit, inside: Callable[[], Awaitable[object]] | None = None
    ) -> None:
        self.opened = self.closed = 0
        self._open, self._inside = kit.checked_session, inside

    @asynccontextmanager
    async def __call__(self, *args: Any) -> AsyncIterator[Any]:
        async with self._open(*args) as session:
            self.opened += 1
            try:
                if self._inside is not None:
                    await self._inside()
                yield session
            finally:
                self.closed += 1


async def test_each_message_opens_and_closes_its_own_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        sessions = Sessions(scene.service.kit)
        monkeypatch.setattr(scene.service.kit, "checked_session", sessions)  # X2
        activity = adds(scene, scene.book_iri)
        seen = [
            (sessions.opened, sessions.closed)
            async for _ in follow(scene, sent(activity, activity))
        ]
        assert seen == [(1, 1), (2, 2)], "closed before the message is handed on"


class Feed:
    """A feed of one activity, again and again, that says when it is closed."""

    def __init__(self, activity: Activity) -> None:
        self.closed = False
        self.items = self._items(activity)

    async def _items(self, activity: Activity) -> AsyncIterator[Activity]:
        try:
            while True:
                yield activity
        finally:
            self.closed = True


async def test_closing_after_a_message_closes_the_feed() -> None:
    async with library() as scene:
        feed = Feed(adds(scene, scene.book_iri))
        messages = follow(scene, feed.items)
        await anext(messages)
        await messages.aclose()
        assert feed.closed, "at once, not at garbage collection"


async def test_leaving_while_a_message_is_made_closes_the_session_and_the_feed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        inside = asyncio.Event()

        async def held() -> None:
            inside.set()
            await asyncio.Event().wait()

        sessions = Sessions(scene.service.kit, held)
        monkeypatch.setattr(scene.service.kit, "checked_session", sessions)  # X2
        feed = Feed(adds(scene, scene.book_iri))
        waiting = asyncio.ensure_future(anext(follow(scene, feed.items)))
        await asyncio.wait_for(inside.wait(), 5)
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting
        assert (sessions.opened, sessions.closed) == (1, 1), "no session left open"
        assert feed.closed, "and the feed with it"
