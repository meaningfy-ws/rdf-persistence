"""Steps of ``gated_sparql.feature``: a caller queries a tenant over the gated SPARQL route (rp-sparql-surface).

One toy service over a ``FakeStore`` (it evaluates the query text over the dataset sent) and one event loop
per scenario. Three books ``b1``, ``b2``, ``b3`` with the titles Dune, Emma and Ulysses; Ada is the editor.
"""

import asyncio
import json
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet, ToolkitSettings
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    Grant,
    PolicyDocument,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import SparqlSettings
from rdf_persistence.testkit import FakeStore
from tests.scene import Scene, ban_reading
from tests.toy import ROLES, graph_of
from tests.toy_service import ADA, DUNE_BODY, OMAR, ToyService, principal_of

CAPABILITY = "rp-sparql-surface"
READS = "A gated SPARQL endpoint answers from the graphs the caller may read"
ADMITS = "Gated SPARQL admits only a caller who may read the whole tenant"
SUBSET = "Gated SPARQL runs only a checked subset of queries"
BOUNDS = "Gated SPARQL bounds what a query costs"
SPEC_SCENARIOS = {
    "an editor queries every book": pytest.mark.spec(
        CAPABILITY, READS, "an editor queries every book"
    ),
    "a hidden book is not in the dataset": pytest.mark.spec(
        CAPABILITY, READS, "a hidden book is not in the dataset"
    ),
    "the audit while nothing is hidden": pytest.mark.spec(
        CAPABILITY, READS, "the audit while nothing is hidden"
    ),
    "the audit while a book is hidden": pytest.mark.spec(
        CAPABILITY, READS, "the audit while a book is hidden"
    ),
    "comments stay with their audience": pytest.mark.spec(
        CAPABILITY, READS, "comments stay with their audience"
    ),
    "the surface is off": pytest.mark.spec(CAPABILITY, READS, "the surface is off"),
    "who is admitted": pytest.mark.spec(CAPABILITY, ADMITS, "who is admitted"),
    "a refused query": pytest.mark.spec(CAPABILITY, SUBSET, "a refused query"),
    "an injection in a filter value stays a value": pytest.mark.spec(
        CAPABILITY, SUBSET, "an injection in a filter value stays a value"
    ),
    "a limit": pytest.mark.spec(CAPABILITY, BOUNDS, "a limit"),
}

scenarios("gated_sparql.feature")

TITLES = ("Dune", "Emma", "Ulysses")
SKOS_LABEL = "http://www.w3.org/2004/02/skos/core#prefLabel"
BOOK = "http://purl.org/ontology/bibo/Book"
FILE_KEY = "https://meaningfy.ws/ns/rdf-persistence#fileKey"
BOOKS = f"SELECT ?t WHERE {{ ?b a <{BOOK}> ; <{SKOS_LABEL}> ?t }}"
# Each description of the feature, and the text it stands for.
QUERIES = {
    "an insertion of data": "INSERT DATA { <urn:a> <urn:b> <urn:c> }",
    "a description of a book": "DESCRIBE <urn:a>",
    "a query reading from a named graph it names": "SELECT ?s FROM NAMED <urn:g> WHERE { ?s <urn:p> ?o }",
    "a query calling a remote service": "SELECT ?s WHERE { SERVICE <http://x.example/> { ?s <urn:p> ?o } }",
    "every statement of every subject": "SELECT * WHERE { ?s ?p ?o }",
    "the storage key of a stored file": f"SELECT ?k WHERE {{ ?f <{FILE_KEY}> ?k }}",
    "a query naming the store's union graph": "SELECT ?s WHERE { GRAPH <urn:x-arq:UnionGraph> { ?s <urn:p> ?o } }",
    "a path of zero or more steps": "SELECT ?s WHERE { ?s <urn:p>* ?o }",
    "a query of 200 bytes": "ASK { ?s <urn:p> ?o } #" + "x" * 177,
    "any query on a tenant of 3 books": BOOKS,
    "a construction of every book": f"CONSTRUCT {{ ?b <{SKOS_LABEL}> ?t }} WHERE {{ ?b <{SKOS_LABEL}> ?t }}",
    "a second query while one runs": BOOKS,
}
LIMITS = {
    "a query size of 100 bytes": {"max_query_bytes": 100},
    "at most 2 graphs": {"max_graphs": 2},
    "an answer size of 100 bytes": {"max_result_bytes": 100},
    "one query at a time": {"max_concurrent": 1},
}
STATUSES = {
    "unauthorised": 401,
    "not found": 404,
    "forbidden": 403,
    "the results": 200,
    "payload too large": 413,
    "service unavailable": 503,
}
BAD_QUERY = "a bad query naming "


class WaitingStore(FakeStore):
    """A ``FakeStore`` whose ``query_within`` waits for ``release`` once ``block`` is set."""

    def __init__(self) -> None:
        super().__init__()
        self.block = False
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def query_within(self, *args, **kwargs):
        if self.block:
            self.started.set()
            await self.release.wait()
        return await super().query_within(*args, **kwargs)


class World:
    """One toy library with three books, and the answers the scenario's callers got."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.answers: list[httpx.Response] = []
        self.serve(SparqlSettings(enabled=True))

    def serve(self, sparql: SparqlSettings) -> None:
        """Serve a fresh library under ``sparql``; the previous one, if any, is closed first."""
        if hasattr(self, "http"):
            self.close()
        self.store = WaitingStore()
        self.service = ToyService(store=self.store, toolkit=ToolkitSettings(sparql=sparql))
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.run(self.lifespan.__aenter__())
        self.scene = self.run(Scene.set_up(self.service, self.http))
        self.books = {"b1": self.scene.book_iri}
        self.run(self._add_books())

    async def _add_books(self) -> None:
        for name, title in zip(("b2", "b3"), TITLES[1:], strict=True):
            made = await self.http.post(
                f"{self.scene.tenant}/books",
                json={**DUNE_BODY, "label": title},
                headers=self.scene.headers(ADA),
            )
            self.books[name] = made.json()["id"]

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))

    async def ask(self, text: str, headers: dict[str, str] | None = None) -> httpx.Response:
        """The route's answer to ``text``; Ada's bearer unless ``headers`` say otherwise."""
        path = f"{self.scene.tenant}/rp-sparql"
        sent = self.scene.headers(ADA) if headers is None else headers
        return await self.http.get(path, params={"query": text}, headers=sent)

    def ask_as(self, text: str, headers: dict[str, str] | None = None) -> None:
        self.answers.append(self.run(self.ask(text, headers)))

    def rows(self, answer: httpx.Response, name: str) -> set[str]:
        assert answer.status_code == 200, answer.text
        return {row[name]["value"] for row in json.loads(answer.text)["results"]["bindings"]}


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()
    made.loop.close()


# --- given ---------------------------------------------------------------------------------------


@given("a library tenant with three books and gated SPARQL switched on")
def _library(world: World) -> None:
    """The background: the world is served so."""


@given(parsers.re(r'Ada has a Prohibition of read on the book "(?P<name>b\d)"$'))
def _prohibition(world: World, name: str) -> None:
    world.run(ban_reading(world.scene, world.books[name]))


@given("gated SPARQL is not switched on")
def _off(world: World) -> None:
    world.serve(SparqlSettings(enabled=False))


@given(parsers.re(r"gated SPARQL is served with (?P<setting>.+)$"))
def _served_with(world: World, setting: str) -> None:
    world.serve(SparqlSettings(enabled=True, **LIMITS[setting]))


@given(parsers.re(r'Ada left a comment "(?P<text>[^"]+)" on the book "b1" for librarians only$'))
def _comment(world: World, text: str) -> None:
    body = {"body_value": text, "comment_audience": ["librarian"]}
    made = world.run(
        world.http.post(f"{world.scene.book}/comments", json=body, headers=world.scene.headers(ADA))
    )
    assert made.status_code == 201, made.text


@given(
    parsers.re(
        r'the policy names the agent "(?P<agent>\w+)" with the actions "(?P<actions>[^"]+)"$'
    )
)
def _agent(world: World, agent: str, actions: str) -> None:
    document = PolicyDocument(
        roles=load_role_definitions(ROLES),
        agents=[
            AgentCeiling(
                agent=principal_of(agent), actions=[Action(a) for a in actions.split(", ")]
            )
        ],
    )
    kit = world.service.kit
    kit.policy = AccessPolicy.from_document(document).with_iris(kit.iris)


@given(parsers.re(r'Pat is granted read on the book "(?P<name>b\d)" only$'))
def _pat(world: World, name: str) -> None:
    scene = world.scene
    held = GrantSet.model_validate(
        world.run(world.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))).json()
    )
    pat = Grant(
        assignee=principal_of("pat"), target=graph_of(world.books[name]), action=Action.READ
    )
    world.run(
        scene.set_grants(
            GrantSet(grants=[*(held.grants or []), pat], prohibitions=held.prohibitions)
        )
    )


# --- when ----------------------------------------------------------------------------------------


@when("Ada asks for the title of every book")
def _titles(world: World) -> None:
    world.ask_as(BOOKS)


@when('Ada asks for the statements of the graph of the book "b1" by its name')
def _by_name(world: World) -> None:
    world.ask_as(
        f"SELECT ?s WHERE {{ GRAPH <{graph_of(world.books['b1'])}> {{ ?s <{SKOS_LABEL}> ?t }} }}"
    )


@when("Ada asks who carried out each recorded activity")
def _audit(world: World) -> None:
    world.ask_as("SELECT ?a ?w WHERE { ?a <http://www.w3.org/ns/prov#wasAssociatedWith> ?w }")


@when("Ada asks for the text of every statement whose predicate is the comment's body")
def _comment_text(world: World) -> None:
    world.ask_as("SELECT ?t WHERE { ?c <http://www.w3.org/ns/oa#bodyValue> ?t }")


@when("Ada queries for a title equal to a text that closes the string and adds a pattern")
def _injection(world: World) -> None:
    world.ask_as(
        f'SELECT ?b WHERE {{ ?b <{SKOS_LABEL}> ?t FILTER (?t = "x\\" }} UNION {{ ?s <urn:p> ?o #") }}'
    )


@when(
    parsers.re(
        r"(?P<caller>a caller without a token|an outsider with no grant|a reader granted one book only"
        r"|an agent the policy does not name|an agent within its ceiling|an editor of the tenant)"
        r" sends a query$"
    )
)
def _caller_sends(world: World, caller: str) -> None:
    scene, signer = world.scene, world.service.signer
    agent = lambda who, name: {  # noqa: E731 - a token for ``who`` acting through the agent ``name``
        "Authorization": f"Bearer {signer.issue(sub=who, extra={'act': {'sub': name}})}"
    }
    headers = {
        "a caller without a token": {},
        "an outsider with no grant": scene.headers(OMAR),
        "a reader granted one book only": scene.headers("pat"),
        "an agent the policy does not name": agent(ADA, "zed"),
        "an agent within its ceiling": agent(ADA, "bot"),
        "an editor of the tenant": scene.headers(ADA),
    }
    world.ask_as(BOOKS, headers[caller])


async def _second_while_one_runs(world: World) -> httpx.Response:
    world.store.block = True
    first = asyncio.ensure_future(world.ask(BOOKS))
    await world.store.started.wait()
    second = await world.ask(BOOKS)
    world.store.release.set()
    await first
    return second


@when(parsers.re(r"Ada sends (?P<query>.+)$"))
def _ada_sends(world: World, query: str) -> None:
    if query == "a second query while one runs":
        world.answers.append(world.run(_second_while_one_runs(world)))
    else:
        world.ask_as(QUERIES[query])


# --- then ----------------------------------------------------------------------------------------


@then("the answer holds the three titles")
def _three(world: World) -> None:
    assert world.rows(world.answers[-1], "t") == set(TITLES), "the three books' titles"


@then('the first answer holds the titles of "b2" and "b3"')
def _two(world: World) -> None:
    assert world.rows(world.answers[0], "t") == set(TITLES[1:]), "the two readable books' titles"


@then("the second answer holds nothing")
def _second_nothing(world: World) -> None:
    assert world.rows(world.answers[1], "s") == set(), "the hidden graph is not in the dataset"


@then("the answer holds nothing")
def _nothing(world: World) -> None:
    answer = world.answers[-1]
    assert answer.status_code == 200, answer.text
    assert json.loads(answer.text)["results"]["bindings"] == [], "no row"


@then("the answer names Ada")
def _names_ada(world: World) -> None:
    assert principal_of(ADA) in world.rows(world.answers[-1], "w"), "Ada carried out an activity"


@then(parsers.re(r"the answer is (?P<answer>.+)$"))
def _answer(world: World, answer: str) -> None:
    got = world.answers[-1]
    if answer.startswith(BAD_QUERY):
        reason = answer.removeprefix(BAD_QUERY)
        assert got.status_code == 400, got.text
        assert reason in got.json()["detail"], f"the problem names {reason!r}: {got.text}"
    else:
        assert got.status_code == STATUSES[answer], got.text


@then("the store ran no query")
def _no_store_call(world: World) -> None:
    assert world.store.sent("query_within") == [], "refused before the store"
