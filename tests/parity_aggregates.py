"""The rows of ``graphql_parity.feature`` that complete an aggregate (graphql-rest-coverage D-16, INV-3, INV-5).

A move of a class the service writes, a delete with members, a file's document changed and deleted,
what a caller may do, and the address of a file's content. Each scenario works in two tenants of its
own, so it changes nothing another row reads. ``tests.parity_world`` names this module in
``STEP_MODULES``; its steps compare what the writes left.
"""

import json
from pathlib import Path

import httpx
import pytest
from pytest_bdd import parsers, then, when
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.schema.services import vocabulary as v
from tests.events_follow import reshape_grants
from tests.parity_data import Library
from tests.parity_runner import Parity, parity_of
from tests.parity_write_cases import Write, text_of
from tests.parity_writes import Left, _as_graph, _named, _statements, left_by
from tests.scene import Scene, grant_role
from tests.toy import SETTINGS, graph_of
from tests.toy_service import ADA, RITA, principal_of, unique_prefix
from tests.unit.api.cascade_shelves import Shelves
from tests.unit.api.file_scene import uploaded
from tests.unit.api.graphql_writes import post
from tests.unit.api.transition_scene import library_with

CAPABILITY = "rp-graphql-surface"
CASCADES = "GraphQL deletes a collection with its members"
FILES = "GraphQL serves a file's document"
SPEC_SCENARIOS = {
    "the same writes on one document": [
        pytest.mark.spec(
            CAPABILITY,
            "GraphQL writes aggregates as the HTTP API does",
            "a class the service writes itself",
        ),
        pytest.mark.spec(CAPABILITY, CASCADES, "a shelf deleted with its books"),
        pytest.mark.spec(CAPABILITY, FILES, "a file's document is changed and deleted"),
    ],
    "the same refusals of those writes": [
        pytest.mark.spec(CAPABILITY, CASCADES, "a member the caller may not delete"),
        pytest.mark.spec(
            CAPABILITY,
            "A refused mutation carries the HTTP API's problem",
            "a refusal is the HTTP API's refusal",
        ),
    ],
    "what the caller may do": pytest.mark.spec(
        CAPABILITY, "An aggregate says what its caller may do", "the same actions as the headers"
    ),
    "the address of a file's content": pytest.mark.spec(
        CAPABILITY, FILES, "the address needs the caller's own right"
    ),
}

CALLERS = {
    "a librarian": ADA,
    "a reader": RITA,
    "an editor with a Prohibition on a book": "ed",  # the book is dune, which the shelf top holds
    "a caller with a right on the shelf only": "sam",  # may delete the shelf top, and nothing else
}
_TRACKED = "id type: __typename label description created modified creator contributor"
SELECTED = {
    "pamphlets": _TRACKED,
    "scans": f"{_TRACKED} scan_of {{ id }} file_name media_type byte_size sha256 uploaded uploaded_by",
}
_CHANGE = Write("updateScan", "scan", text_of("Dune, rescanned", scan_of="<ulysses>"))
_DELETE = Write("deleteScan", "scan")
_CASCADE = "a delete of a shelf with its members"
DONE = {
    "a move of a pamphlet the service writes": Write("movePamphlet", "pamphlet", to="in_review"),
    _CASCADE: Write("deleteShelf", "top"),  # it holds dune and the shelf inner
    "a change of a scan's document": _CHANGE,
    "a delete of a scan": _DELETE,
}
REFUSED = {
    _CASCADE: Write("deleteShelf", "top", problem="forbidden"),
    "a change of a scan's document": Write(
        "updateScan", "scan", text_of("Mine"), problem="forbidden"
    ),
    "a delete of a scan": Write("deleteScan", "scan", problem="forbidden"),
    "a change of a scan with an old version": Write(
        "updateScan", "scan", text_of("Late"), problem="conflict", setup="outdated"
    ),
    "a delete of a scan with an old version": Write(
        "deleteScan", "scan", problem="conflict", setup="outdated"
    ),
}


# --- the tenants ------------------------------------------------------------------------------------


async def _let_sam_delete(scene: Scene, iri: str) -> None:
    """Not ``Shelves.grant_delete``, which drops the tenant's Prohibitions."""
    own = Grant(assignee=principal_of("sam"), target=graph_of(iri), action=Action.DELETE)

    def edit(held: GrantSet) -> GrantSet:
        return GrantSet(grants=[*(held.grants or []), own], prohibitions=held.prohibitions)

    await reshape_grants(scene, edit)


async def _two_tenants(parity: Parity) -> Parity:
    """Two new tenants of ``parity``'s service, each with a scan beside its library."""
    libraries = []
    for _ in range(2):
        scene = await Scene.set_up(parity.service, parity.http)
        library = Library(scene, {"dune": scene.book_iri})
        await library.fill()
        await library.grant()
        await _let_sam_delete(scene, library.iris["top"])
        library.iris["scan"] = (await uploaded(scene)).json()["id"]
        libraries.append(library)
    world = Parity(parity.service, parity.http, libraries)
    world.run = parity.run
    return world


# ``Pamphlet`` under the review and written by the service. Not ``Book``: ``parity_of`` makes the books
# of its tenants by ``POST``, which such a class has not. Without ``UnderWorkflow``, whose slots the
# fixture's generated components do not give a pamphlet.
_PATH = "      rp_path: pamphlets\n      database: tenant\n"
_SERVICE_PAMPHLET = (_PATH, f"{_PATH}      workflow: review\n      rp_writes: service\n")


async def _with_pamphlets(world: Parity) -> Parity:
    """The two tenants of ``world`` with a pamphlet each, stored as the service stores one."""
    kit = world.service.kit
    for library in (world.first, world.second):
        tenant = library.scene.tenant_iri
        iri = str(kit.iris.mint_aggregate(tenant, "pamphlet", "pamphlets"))
        body = {"id": iri, **text_of("A pamphlet")}  # the workflow gives it its first state
        async with kit.session(tenant, principal_of(ADA)) as session:
            await session.add_graph(iri, kit.documents.expand(body, kit.view.get_class("Pamphlet")))
        library.iris["pamphlet"] = iri
    return Parity(world.service, world.http, [world.first, world.second])


# --- the writes -------------------------------------------------------------------------------------


async def _cascaded(world: Parity, who: str) -> tuple[Left, Left]:
    """The shelf top deleted with its members, over the HTTP API in the first tenant and GraphQL in the second."""
    query = (
        "mutation($id: ID!, $version: String!) {"
        " deleteShelf(id: $id, version: $version, cascade: true) { id } }"
    )
    both = []
    for library in (world.first, world.second):
        scene, iri = library.scene, library.iris["top"]
        shelves = Shelves(scene)
        before = await _statements(world, library)
        if library is world.first:
            sent = await shelves.cascade(iri, who=who)
            problem = None if sent.is_success else sent.json()
        else:
            version = (await shelves.version(iri)).strip('"')
            answer = await post(scene, query, headers=scene.headers(who), id=iri, version=version)
            (error,) = answer.get("errors") or [None]
            assert answer["data"] == {"deleteShelf": None if error else {"id": iri}}, answer
            problem = error and error["extensions"]["problem"]
        after = await _statements(world, library)
        added = after - before
        started = {row[1] for row in added if row[2] == v.ACTIVITY_STARTED}
        if problem:
            problem.pop("instance", None)
        both.append(
            Left(
                None,
                problem and json.loads(_named(world, json.dumps(problem))),
                _as_graph(world, added),
                _as_graph(world, before - after),
                sorted(
                    tuple(sorted(str(o) for _, s, p, o in added if s == node and p == RDF.type))
                    for node in started
                ),
            )
        )
    return both[0], both[1]


def _mask_file_key(graph: Graph) -> None:
    """Each upload draws its key at random, so two tenants never share one."""
    key, value = (URIRef(f"urn:parity:{place}") for place in "po")
    for quad in list(graph.subjects(key, v.FILE_KEY)):
        graph.set((quad, value, Literal("a file key")))


async def _written(world: Parity, who: str, write: Write) -> tuple[Write, Left, Left]:
    if write.kind == "Shelf":
        return write, *await _cascaded(world, who)
    rest, graphql = await left_by(world, who, write, SELECTED[write.collection])
    for left in (rest, graphql):
        _mask_file_key(left.removed)
        if left.answer and write.kind == "Scan":
            assert left.answer.pop("uploaded"), "a time of its own in each tenant"
    if write.kind == "Pamphlet":
        # REST prints a state that is no slot; GraphQL has a field per slot.
        assert rest.answer
        assert rest.answer.pop("workflow_status") == "review:in_review"
    return write, rest, graphql


def _on_a_service_library(
    parity: Parity, who: str, write: Write, tmp_path: Path, request: pytest.FixtureRequest
) -> tuple[Write, Left, Left]:
    """``write`` on the patched library, in a service of its own on the lane's store."""
    opened, prefix = None, None
    if isinstance(parity.service.store, FusekiStore):  # a client of its own: another event loop
        fuseki, toolkit = (request.getfixturevalue(name) for name in ("fuseki", "toolkit"))
        opened = FusekiStore(fuseki.url, fuseki.user, fuseki.password, http=toolkit.http)
        prefix = unique_prefix()
    schema = library_with(tmp_path, _SERVICE_PAMPHLET)
    with parity_of(opened, prefix, schema) as patched:
        world = patched.run(_with_pamphlets(patched))
        return patched.run(_written(world, who, write))


@when(
    parsers.re(rf"(?P<caller>{'|'.join(CALLERS)}) does (?P<write>.+) over both surfaces$"),
    target_fixture="written",
)
def _does(
    parity: Parity, caller: str, write: str, tmp_path: Path, request: pytest.FixtureRequest
) -> tuple[Write, Left, Left]:
    act, who = DONE[write], CALLERS[caller]
    if act.kind == "Pamphlet":
        return _on_a_service_library(parity, who, act, tmp_path, request)
    return parity.run(_written(parity.run(_two_tenants(parity)), who, act))


@when(
    parsers.re(rf"(?P<caller>{'|'.join(CALLERS)}) tries (?P<write>.+) over both surfaces$"),
    target_fixture="written",
)
def _tries(parity: Parity, caller: str, write: str) -> tuple[Write, Left, Left]:
    world = parity.run(_two_tenants(parity))
    return parity.run(_written(world, CALLERS[caller], REFUSED[write]))


# --- what the caller may do -------------------------------------------------------------------------

# Of the book ulysses, which is assigned to pat: who asks, and the premise, an action and the roles.
HOLDERS = {
    "a reader": (RITA, "read", ["reader"]),
    "an editor": ("ed", "delete", ["librarian"]),
    "an assignee of a book": ("pat", "annotate", ["reader", "reviewer"]),
    "a caller with a right on one book only": ("mia", "read", []),
}
Said = dict[str, list[str]]


async def _rights(parity: Parity, who: str) -> tuple[Said, Said]:
    """The two headers in the first tenant, and the two fields in the second."""
    world = await _two_tenants(parity)
    for library in (world.first, world.second):
        scene, iri = library.scene, library.iris["ulysses"]
        await grant_role(scene, "pat", "reader")
        await grant_role(scene, "pat", "reviewer")  # annotates, as an assignee only
        path = f"books/{iri.rsplit('/', 1)[1]}"
        etag = (await world.get(library, ADA, path)).headers["etag"]
        done = await world.http.put(
            f"{scene.tenant}/{path}/assignees",
            json={"assigned_to": [principal_of("pat")]},
            headers=scene.headers(ADA, **{"If-Match": etag}),
        )
        assert done.status_code == 200, done.text
    iri = world.first.iris["ulysses"]
    headers = (await world.get(world.first, who, f"books/{iri.rsplit('/', 1)[1]}")).headers
    query = '{ book(id: "<ulysses>") { allowed_actions held_roles } }'
    answer = await world.post(world.second, who, query)
    assert "errors" not in answer, answer
    said = {
        "allowed_actions": headers["Allowed-Actions"].split(", "),
        "held_roles": [role for role in headers["Held-Roles"].split(",") if role],
    }
    return said, answer["data"]["book"]


@when(
    parsers.re(rf"(?P<holder>{'|'.join(HOLDERS)}) reads (?:one|that) book over both surfaces$"),
    target_fixture="rights",
)
def _reads_rights(parity: Parity, holder: str) -> tuple[str, Said, Said]:
    return holder, *parity.run(_rights(parity, HOLDERS[holder][0]))


@then("the allowed actions and held roles of GraphQL are those of the HTTP API's two headers")
def _same_rights(rights: tuple[str, Said, Said]) -> None:
    holder, rest, graphql = rights
    _, action, roles = HOLDERS[holder]
    assert action in rest["allowed_actions"], f"the premise: {rest}"
    assert rest["held_roles"] == roles, "the premise"
    assert graphql == rest


# --- the address of a file's content ----------------------------------------------------------------


@when("a reader reads a scan over GraphQL with its content address", target_fixture="addressed")
def _reads_address(parity: Parity) -> tuple[Parity, str]:
    world = parity.run(_two_tenants(parity))
    query = '{ scan(id: "<scan>") { content_url } }'
    answer = parity.run(world.post(world.second, RITA, query))
    assert "errors" not in answer, answer
    return world, answer["data"]["scan"]["content_url"]


def _fetched(world: Parity, address: str, headers: dict[str, str]) -> httpx.Response:
    assert address.startswith(SETTINGS.base), f"from the service's own base: {address}"
    path = f"/{address.removeprefix(SETTINGS.base)}"
    return world.run(world.http.get(path, headers=headers))


@then("the address is the one the HTTP API serves the content at")
def _same_address(addressed: tuple[Parity, str]) -> None:
    world, address = addressed
    iri = world.first.iris["scan"]
    rest = world.run(world.get(world.first, RITA, f"scans/{iri.rsplit('/', 1)[1]}/content"))
    assert rest.status_code == 200, rest.text
    found = _fetched(world, address, world.second.scene.headers(RITA))
    assert (found.status_code, found.content) == (200, rest.content), "the same bytes"
    assert found.headers["content-type"] == rest.headers["content-type"], "of the same type"


@then("fetched without a token it is refused")
def _needs_a_token(addressed: tuple[Parity, str]) -> None:
    assert _fetched(*addressed, {}).status_code == 401
