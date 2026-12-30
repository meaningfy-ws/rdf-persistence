"""Steps of ``surface_parity.feature``: gated SPARQL shows what the HTTP API shows and no more (rp-sparql-surface).

The toy library is ``tests.sparql_world``. The scenarios compare what the HTTP API lists, renders and
streams with what a query over ``rp-sparql`` finds, caller by caller.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from pydantic import BaseModel
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import Dataset, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import Visibility
from rdf_persistence.access.domain.generated.rp_access import Action, AgentCeiling, PolicyDocument
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.served_structure import internal_predicates
from rdf_persistence.testkit import open_event_stream
from tests.events_follow import events_of, mount
from tests.scene import ban_reading, grant_role
from tests.sparql_world import World
from tests.toy import ROLES, graph_of
from tests.toy_service import (
    ADA,
    DUNE_BODY,
    RITA,
    body_of,
    nesting_shelf,
    principal_of,
    store_scan,
)

CAPABILITY = "rp-sparql-surface"
SHOWS_NOTHING_HIDDEN = "Gated SPARQL shows nothing the HTTP API hides"
READS = "A gated SPARQL endpoint answers from the graphs the caller may read"
NO_ACTIVITY = "Gated SPARQL offers no comment activity"
pytestmark = pytest.mark.spec(CAPABILITY, SHOWS_NOTHING_HIDDEN)
SPEC_SCENARIOS = {
    "the same books as the HTTP API": [
        pytest.mark.spec(CAPABILITY, SHOWS_NOTHING_HIDDEN, "the same books as the HTTP API"),
        pytest.mark.spec(
            "rp-graphql-surface",
            "GraphQL reads pass the same access check as the HTTP API",
            "the same books as the HTTP API",
        ),
    ],
    "the audit names the users who changed books, until a book is hidden": [
        pytest.mark.spec(CAPABILITY, READS, "the audit while nothing is hidden"),
        pytest.mark.spec(CAPABILITY, READS, "the audit while a book is hidden"),
    ],
    "the provenance graph shows a reader the activities on books that the event stream replays": (
        pytest.mark.spec(CAPABILITY, NO_ACTIVITY, "a posted comment")
    ),
}

scenarios("surface_parity.feature")

PROV = "http://www.w3.org/ns/prov#"
DCTERMS = "http://purl.org/dc/terms/"
BOOK = "http://purl.org/ontology/bibo/Book"
FILE_KEY = "https://meaningfy.ws/ns/rdf-persistence#fileKey"
BOOKS = f"SELECT DISTINCT ?b WHERE {{ GRAPH ?g {{ ?b a <{BOOK}> }} }}"
WHO = f"SELECT ?a ?w WHERE {{ GRAPH ?g {{ ?a <{PROV}wasAssociatedWith> ?w }} }}"
ACTIVITIES = f"SELECT DISTINCT ?a WHERE {{ GRAPH ?g {{ ?a a <{PROV}Activity> }} }}"
FIRST_ACTIVITY = (
    f"SELECT ?a WHERE {{ GRAPH ?g {{ ?a a <{PROV}Activity> ; <{PROV}startedAtTime> ?t }} }}"
    " ORDER BY ?t LIMIT 1"
)
BOOK_USERS = f"SELECT DISTINCT ?u WHERE {{ GRAPH ?g {{ ?g (<{DCTERMS}creator>|<{DCTERMS}contributor>) ?u }} }}"


class Made(BaseModel):
    """What the test reads of a generation in an event's activity."""

    entity: str


class Did(BaseModel):
    """What the test reads of an event's activity (each class of activity has more)."""

    was_associated_with: list[str] = []
    generations: list[Made] = []


@dataclass
class Seen:
    """What a scenario's callers and routes answered."""

    hidden: set[str] = field(default_factory=set)
    listed: set[str] = field(default_factory=set)
    found: set[str] = field(default_factory=set)
    aggregates: dict[str, tuple[str, str]] = field(default_factory=dict)  # class: (IRI, path)
    comment: str = ""
    sparql_activities: set[str] = field(default_factory=set)
    streamed_activities: set[str] = field(default_factory=set)  # those on books
    streamed_on_comment: set[str] = field(default_factory=set)
    sparql_users: set[str] = field(default_factory=set)
    streamed_users: set[str] = field(default_factory=set)


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()
    made.loop.close()


@pytest.fixture
def seen() -> Seen:
    return Seen()


def stored(world: World) -> Dataset:
    """Every graph the tenant's database holds."""
    database = world.service.kit.tenancy.database_of(world.scene.tenant_iri)
    quads = Dataset()
    quads.parse(data=world.run(world.store.export_quads(database)), format="nquads")
    return quads


# --- given ---------------------------------------------------------------------------------------


@given("a library tenant with three books and gated SPARQL switched on")
def _library(world: World) -> None:
    """The background: the world is served so."""


@given(
    parsers.re(
        r"(?P<caller>an editor|an editor with a Prohibition of read on a book) of the library$"
    )
)
def _caller(world: World, seen: Seen, caller: str) -> None:
    if caller != "an editor":
        world.run(ban_reading(world.scene, world.books["b1"]))
        seen.hidden = {world.books["b1"]}


@given("a scan with a stored file and a shelf")
def _scan_and_shelf(world: World, seen: Seen) -> None:
    scene = world.scene
    scan = world.run(
        store_scan(world.service.kit, scene.tenant_iri, principal_of(ADA), file_key="held-key")
    )
    shelf = world.run(
        world.http.post(
            f"{scene.tenant}/shelves", json=body_of(nesting_shelf()), headers=scene.headers(ADA)
        )
    )
    assert shelf.status_code == 201, shelf.text
    seen.aggregates = {
        "Book": (scene.book_iri, scene.book),
        "Scan": (scan.id, f"{scene.tenant}/scans/{scan.id.rsplit('/', 1)[-1]}"),
        "Shelf": (shelf.json()["id"], shelf.headers["location"]),
    }


@given(
    parsers.re(
        r'Ada left a comment "(?P<text>[^"]+)" on a book for (?P<who>librarians only|everyone)$'
    )
)
def _comment(world: World, seen: Seen, text: str, who: str) -> None:
    body = {"body_value": text, "comment_audience": [] if who == "everyone" else ["librarian"]}
    made = world.run(
        world.http.post(f"{world.scene.book}/comments", json=body, headers=world.scene.headers(ADA))
    )
    assert made.status_code == 201, made.text
    seen.comment = made.json()["id"]


@given("Mia, a second librarian, created a book")
def _mia(world: World) -> None:
    scene = world.scene
    world.run(grant_role(scene, "mia", "librarian"))
    made = world.run(
        world.http.post(f"{scene.tenant}/books", json=DUNE_BODY, headers=scene.headers("mia"))
    )
    assert made.status_code == 201, made.text


async def _agent_writes(world: World) -> None:
    scene, kit, http = world.scene, world.service.kit, world.http
    ceiling = AgentCeiling(agent=principal_of("bot"), actions=list(Action))
    document = PolicyDocument(roles=load_role_definitions(ROLES), agents=[ceiling])
    kit.policy = AccessPolicy.from_document(document).with_iris(kit.iris)
    token = world.service.signer.issue(sub=ADA, extra={"act": {"sub": "bot"}})
    bearer = {"Authorization": f"Bearer {token}"}

    async def current(path: str) -> dict[str, str]:
        held = await http.get(path, headers=bearer)
        return {**bearer, "If-Match": held.headers["etag"]}

    other = f"{scene.tenant}/books/{world.books['b2'].rsplit('/', 1)[-1]}"
    review = {"target_state": "in_review"}
    for answer in (
        await http.put(scene.book, json=DUNE_BODY, headers=await current(scene.book)),
        await http.post(
            f"{scene.book}/transitions", json=review, headers=await current(scene.book)
        ),
        await http.delete(other, headers=await current(other)),
    ):
        assert answer.is_success, answer.text


@given("an agent acting for Ada replaced a book, moved it to review and deleted another")
def _agent(world: World) -> None:
    world.run(_agent_writes(world))


# --- when ----------------------------------------------------------------------------------------


@when("the caller lists the books over the HTTP API and finds them over gated SPARQL")
def _list_and_find(world: World, seen: Seen) -> None:
    scene = world.scene
    listing = world.run(world.http.get(f"{scene.tenant}/books", headers=scene.headers(ADA)))
    assert listing.status_code == 200, listing.text
    seen.listed = {item["id"] for item in listing.json()["items"]}
    seen.found = world.rows(world.run(world.ask(BOOKS)), "b")


@when('Ada is barred from reading the book "b1"')
def _barred(world: World) -> None:
    world.run(ban_reading(world.scene, world.books["b1"]))


@when("Ada asks which users carried out an activity, by graph")
def _who(world: World) -> None:
    world.ask_as(WHO)


async def _replay(world: World, seen: Seen) -> None:
    """Rita's stream, resumed after the tenant's first activity, and her SPARQL answers over the same history."""
    scene = world.scene
    rita = scene.headers(RITA)
    await world.service.kit.relay.run_once()
    first = next(iter(world.rows(await world.ask(FIRST_ACTIVITY, rita), "a")))
    seen.sparql_activities = world.rows(await world.ask(ACTIVITIES, rita), "a") - {first}
    seen.sparql_users = world.rows(await world.ask(BOOK_USERS, rita), "u")
    opened = await open_event_stream(
        world.service.app,
        events_of(scene, mount(world.service, "/fast")),
        headers={**rita, "Last-Event-ID": first},
        events=len(seen.sparql_activities) + 1,  # and the comment's, which SPARQL does not name
        timeout=5.0,
    )
    for event in opened.events:
        did = Did.model_validate_json(event.data)
        if seen.comment in {made.entity for made in did.generations}:
            seen.streamed_on_comment.add(event.id)
        else:
            seen.streamed_activities.add(event.id)
            seen.streamed_users.update(did.was_associated_with)


@when(
    "Rita, a reader of the whole tenant, replays the tenant's events and asks gated SPARQL for the activities and the users of the books"
)
def _rita(world: World, seen: Seen) -> None:
    world.run(_replay(world, seen))


# --- then ----------------------------------------------------------------------------------------


@then("both name the same books")
def _same_books(world: World, seen: Seen) -> None:
    readable = set(world.books.values()) - seen.hidden
    assert seen.listed == readable, "the HTTP API lists the books the caller may read"
    assert seen.found == seen.listed, "gated SPARQL finds the books the HTTP API lists"


@then("GraphQL pages the books the HTTP API lists")
def _pages_same_books(world: World, seen: Seen) -> None:
    scene = world.scene
    response = world.run(
        world.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": "{ bookPage { items { id } } }"},
            headers=scene.headers(ADA),
        )
    )
    assert response.status_code == 200, response.text
    paged = {item["id"] for item in response.json()["data"]["bookPage"]["items"]}
    assert paged == seen.listed, "GraphQL pages the books the HTTP API lists"


@then(
    "each predicate stored beyond the HTTP API's rendering of them is refused, or stated about the graph's own IRI"
)
def _beyond_rendering(world: World, seen: Seen) -> None:
    served = world.service.kit.sparql.served_predicates
    held, unexplained, left_over = stored(world), {}, set()
    for name, (iri, path) in seen.aggregates.items():
        rendered = world.run(world.http.get(path, headers=world.scene.headers(ADA, Accept=JSON_LD)))
        assert rendered.status_code == 200, f"{name}: {rendered.text}"
        shown = set(Graph().parse(data=rendered.text, format="json-ld").predicates())
        graph = held.graph(URIRef(graph_of(iri)))
        for predicate in set(graph.predicates()) - shown:
            left_over.add(str(predicate))
            about_the_graph = all(s == URIRef(graph_of(iri)) for s in graph.subjects(predicate))
            if str(predicate) in served and not about_the_graph:
                unexplained.setdefault(name, []).append(str(predicate))
    assert FILE_KEY in left_over, "the stored file's key is stored and not rendered"
    assert unexplained == {}, (
        "a predicate the HTTP API does not show and the surface does not refuse"
    )


@then("gated SPARQL refuses the key of the stored file")
def _refuses_key(world: World) -> None:
    answer = world.run(world.ask(f"SELECT ?k WHERE {{ ?f <{FILE_KEY}> ?k }}"))
    assert answer.status_code == 400, answer.text
    assert "is not served" in answer.json()["detail"], answer.text


@then(parsers.re(r'no answer of gated SPARQL holds "(?P<text>[^"]+)"$'))
def _no_text(world: World, text: str) -> None:
    served = world.service.kit.sparql.served_predicates
    predicates = {str(p) for _, p, _, _ in stored(world).quads()}
    assert "http://www.w3.org/ns/oa#bodyValue" in predicates, "the comment's text is stored"
    for predicate in sorted(predicates):
        answer = world.run(world.ask(f"SELECT ?o WHERE {{ ?s <{predicate}> ?o }}"))
        assert answer.status_code == (200 if predicate in served else 400), answer.text
        assert text not in answer.text, f"the text is held by the answer on {predicate}"


@then("each predicate of the graphs a query reaches may be queried, or is one kept back on purpose")
def _complete(world: World) -> None:
    kit = world.service.kit
    everything = Visibility(tenant_readable=True, hidden=[])
    reached = world.run(kit.sparql.dataset(world.scene.tenant_iri, everything))
    held = stored(world)
    found = {str(p) for iri in reached for p in held.graph(URIRef(iri)).predicates()}
    assert {FILE_KEY, f"{PROV}actedOnBehalfOf", f"{PROV}used"} <= found, "the writes left them"
    kept_back = {*map(str, internal_predicates(kit.view)), *map(str, v.RELAY_PLUMBING)}
    assert found - kit.sparql.served_predicates - kept_back == set(), "stored, and not to be asked"


@then("the first answer names Ada and Mia")
def _names_both(world: World) -> None:
    named = world.rows(world.answers[0], "w")
    assert named == {principal_of(ADA), principal_of("mia")}, "the two users who changed books"


@then("the second answer holds nothing")
def _second_nothing(world: World) -> None:
    assert world.rows(world.answers[1], "w") == set(), "no row while a book is hidden"


@then("SPARQL and the event stream name the same activities on books")
def _same_activities(seen: Seen) -> None:
    assert seen.sparql_activities, "the history holds activities"
    on_books = seen.sparql_activities - seen.streamed_on_comment
    assert seen.streamed_activities == on_books, "the stream replays what SPARQL lists"


@then("SPARQL names no activity on a comment")
def _no_comment_activity(seen: Seen) -> None:
    assert not seen.sparql_activities & seen.streamed_on_comment, "SPARQL lists none of them"


@then("the event stream names the comment's activity")
def _streams_comment(seen: Seen) -> None:
    assert len(seen.streamed_on_comment) == 1, "the stream replays the posting of the comment"


@then("SPARQL and the event stream name the same users of the books")
def _same_users(seen: Seen) -> None:
    assert seen.sparql_users == seen.streamed_users, (
        "the users of the books are those the stream names"
    )
