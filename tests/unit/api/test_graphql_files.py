"""A stored file's document over GraphQL: changed and deleted as REST's file routes do (graphql-rest-coverage D-6)."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from graphql import ExecutionResult, GraphQLInputObjectType, parse
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy, load_role_definitions
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.graphql_answers import written
from rdf_persistence.api.entrypoints.graphql_calls import execute
from rdf_persistence.api.entrypoints.graphql_messages import Operation, activity_messages
from rdf_persistence.api.entrypoints.graphql_mutations import WRITE, Write
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.graphql_types import NOTHING_DECLINED, Declined
from rdf_persistence.api.entrypoints.surface_writes import AppliedUnread
from rdf_persistence.api.services.multipart_upload import SERVICE_SLOTS
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity, Add, Generation
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore, assert_isomorphic
from tests.feature.protected_slots_steps import SLOTS_POLICY
from tests.scene import Scene, ban_reading, grant_role
from tests.toy import ROLES, SETTINGS
from tests.toy_mcp import tenant_of
from tests.toy_service import ADA, OMAR, RITA, TENANT_BODY, ToyService, principal_of
from tests.unit.api.file_scene import blobs, document, uploaded
from tests.unit.api.graphql_writes import (
    library,
    made,
    post,
    problems,
    rest,
    same_problem,
    settings,
    version_of,
)
from tests.unit.api.transition_scene import library_with

FILES = "GraphQL serves a file's document"
CHANGED = "a file's document is changed and deleted"
NO_GRANT = "the address needs the caller's own right"
REFUSALS = "A refused mutation carries the HTTP API's problem"
REFUSED = "a refusal is the HTTP API's refusal"
UPDATES = "An update changes only what it names"
pytestmark = pytest.mark.spec("rp-graphql-surface", FILES)

UPDATE = (
    "mutation($id: ID!, $v: String!, $set: ScanPatch!) {"
    " updateScan(id: $id, version: $v, set: $set) { id version label scan_of { id } sha256 } }"
)
DELETE = "mutation($id: ID!, $v: String!) { deleteScan(id: $id, version: $v) { id } }"
RESCANNED = {"label": "Dune, rescanned"}
BOTH = pytest.mark.parametrize(
    ("query", "given"), [(UPDATE, {"set": RESCANNED}), (DELETE, {})], ids=["update", "delete"]
)
NOW = datetime(2026, 1, 2, tzinfo=UTC)
SCAN_OF = URIRef("http://schema.org/exampleOfWork")


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    async with library() as made_scene:
        yield made_scene


async def scan(scene: Scene) -> tuple[str, str]:
    """A stored scan of the scene's book: its IRI and its version."""
    created = await uploaded(scene)
    return created.json()["id"], created.headers["etag"].strip('"')


def url_of(scene: Scene, iri: str) -> str:
    return f"{scene.tenant}/scans/{iri.rsplit('/', 1)[1]}"


async def over_rest(
    scene: Scene, iri: str, version: str, doc: dict[str, Any] | None, who: str = ADA
) -> httpx.Response:
    """REST's change of the document of the scan ``iri`` to ``doc``; none: its delete."""
    headers = scene.headers(who, **{"If-Match": f'"{version}"'})
    method = "DELETE" if doc is None else "PUT"
    return await scene.http.request(method, url_of(scene, iri), json=doc, headers=headers)


async def content(scene: Scene, iri: str) -> httpx.Response:
    return await scene.http.get(f"{url_of(scene, iri)}/content", headers=scene.headers(ADA))


async def stored(scene: Scene, iri: str) -> Graph:
    """The document of the scan ``iri`` as stored, in names two tenants share, without what each upload draws anew."""
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        graph, _, _ = await session.get_graph(iri)
    drawn = {v.FILE_KEY, v.predicate("uploaded")}
    found = Graph()
    for predicate, value in graph.predicate_objects(URIRef(iri)):
        if predicate not in drawn:
            shared = URIRef("urn:x:book") if str(value) == scene.book_iri else value
            found.add((URIRef("urn:x:scan"), predicate, shared))
    return found


# the update


@pytest.mark.spec("rp-graphql-surface", FILES, CHANGED)
async def test_an_update_changes_the_title_and_keeps_the_file(scene: Scene) -> None:
    iri, version = await scan(scene)
    before, keys = (await rest(scene, "scans", iri)).json(), await blobs(scene)
    assert set(SERVICE_SLOTS) <= set(before), "the service set all six"
    answer = await post(scene, UPDATE, id=iri, v=version, set=RESCANNED)
    assert "errors" not in answer, answer
    after = await rest(scene, "scans", iri)
    assert after.json() == {**before, **RESCANNED}, "the title only: the six service values stay"
    assert answer["data"]["updateScan"] == {
        "id": iri,
        "version": after.headers["etag"].strip('"'),
        "label": RESCANNED["label"],
        "scan_of": {"id": scene.book_iri},
        "sha256": before["sha256"],
    }, "what is stored now"
    assert (await content(scene, iri)).content == b"%PDF-1.7 a scan", "the same bytes"
    assert await blobs(scene) == keys, "under the same key"


async def test_a_null_removes_a_slot(scene: Scene) -> None:
    iri, version = await scan(scene)
    answer = await post(scene, UPDATE, id=iri, v=version, set={"scan_of": None})
    assert "errors" not in answer, answer
    assert "scan_of" not in (await rest(scene, "scans", iri)).json(), "gone"


@pytest.mark.spec("rp-graphql-surface", REFUSALS, REFUSED)
@pytest.mark.parametrize(
    ("label", "status"), [("Two", 409), (None, 422)], ids=["a valid document", "no title"]
)
async def test_an_old_version_is_refused_as_rest_refuses_it(
    scene: Scene, label: str | None, status: int
) -> None:
    iri, old = await scan(scene)
    first = await over_rest(scene, iri, old, document(scene, label="One"))
    assert first.status_code == 200, first.text
    doc = {key: value for key, value in document(scene, label=label).items() if value}
    refused = await over_rest(scene, iri, old, doc)
    assert refused.status_code == status, "a fault of the document is told first"
    same_problem(await post(scene, UPDATE, id=iri, v=old, set={"label": label}), refused)
    assert (await rest(scene, "scans", iri)).json() == first.json(), "nothing changed"


class LaggingStore(FakeStore):
    """A ``FakeStore`` whose reads ``behind`` answers, up to the first that holds a file's document."""

    behind: FakeStore | None = None

    async def query(self, dataset: str, sparql: str) -> Any:
        if self.behind is None:
            return await super().query(dataset, sparql)
        found = await self.behind.query(dataset, sparql)
        if found.graph is not None and (None, v.FILE_KEY, None) in found.graph:
            self.behind = None
        return found

    async def copied(self) -> FakeStore:
        copy = FakeStore()
        for name in await self.list_datasets():
            await copy.create_dataset(name)
            await copy.import_quads(name, await self.export_quads(name))
        return copy


@pytest.mark.spec("rp-graphql-surface", UPDATES, "a version newer than the one merged")
async def test_a_version_newer_than_the_document_read_changes_nothing() -> None:
    store = LaggingStore()
    toy = ToyService(store=store, toolkit=settings())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        iri, old = await scan(scene)
        behind = await store.copied()
        theirs = await over_rest(scene, iri, old, document(scene, label="Theirs"))
        newer = theirs.headers["etag"].strip('"')
        store.behind = behind
        answer = await post(scene, UPDATE, id=iri, v=newer, set={"description": "Mine."})
        assert store.behind is None, "the old document was read"
        assert problems(answer) == [(["updateScan"], "conflict")], answer
        assert (await rest(scene, "scans", iri)).json() == theirs.json(), "their change stands"


# who may


@pytest.mark.spec("rp-graphql-surface", REFUSALS, REFUSED)
@BOTH
async def test_a_reader_is_refused_as_rest_refuses_it(
    scene: Scene, query: str, given: dict[str, Any]
) -> None:
    iri, version = await scan(scene)
    doc = document(scene, **RESCANNED) if given else None
    refused = await over_rest(scene, iri, version, doc, RITA)
    assert refused.status_code == 403, refused.text
    answer = await post(scene, query, headers=scene.headers(RITA), id=iri, v=version, **given)
    same_problem(answer, refused)
    assert await version_of(scene, "scans", iri) == version, "nothing changed"


@BOTH
async def test_an_aggregate_of_another_class_is_not_found(
    scene: Scene, query: str, given: dict[str, Any]
) -> None:
    version = scene.book_etag.strip('"')
    answer = await post(scene, query, id=scene.book_iri, v=version, **given)
    assert [slug for _, slug in problems(answer)] == ["not-found"], answer
    assert await version_of(scene, "books", scene.book_iri) == version, "the book is unchanged"


def hiding_policy() -> AccessPolicy:
    """The toy's roles, with ``Scan.scan_of`` for a cataloguer alone: hidden from a librarian, who may modify a scan."""
    held = load_policy(SLOTS_POLICY)
    toy = load_role_definitions(ROLES)
    known = {role.role for role in toy}
    only = {"reader_roles": ["cataloguer"], "modifier_roles": ["cataloguer"]}
    rule = held.slots[0].model_copy(update={"class_name": "Scan", "slot_name": "scan_of", **only})
    roles = [*toy, *(role for role in held.roles if role.role not in known)]
    return AccessPolicy.from_document(held.model_copy(update={"roles": roles, "slots": [rule]}))


async def hidden_scan(scene: Scene, *, has_value: bool) -> tuple[str, str]:
    """A scan a cataloguer uploaded, with or without the slot ada may not read: its IRI and version."""
    await grant_role(scene, "mia", "cataloguer")
    doc = document(scene)
    if not has_value:
        del doc["scan_of"]
    created = await uploaded(scene, who="mia", doc=doc)
    return created.json()["id"], created.headers["etag"].strip('"')


@pytest.mark.parametrize(
    ("has_value", "status", "slugs"),
    [(True, 403, ["forbidden"]), (False, 200, [])],
    ids=["a hidden value", "none"],
)
async def test_a_slot_hidden_from_the_caller_fares_as_under_rest_s_put(  # RISK-12
    has_value: bool, status: int, slugs: list[str]
) -> None:
    async with library(toy_args={"rules": hiding_policy()}) as one:
        other = await Scene.set_up(one.service, one.http)
        iri, version = await hidden_scan(one, has_value=has_value)
        before = await stored(one, iri)
        assert ((None, SCAN_OF, None) in before) is has_value
        seen = (await rest(one, "scans", iri)).json()
        assert "scan_of" not in seen, "hidden from the caller"
        sent = {key: value for key, value in seen.items() if key not in SERVICE_SLOTS}
        changed = await over_rest(one, iri, version, {**sent, **RESCANNED})
        assert changed.status_code == status, changed.text

        twin, version = await hidden_scan(other, has_value=has_value)
        answer = await post(other, UPDATE, id=twin, v=version, set=RESCANNED)
        assert [slug for _, slug in problems(answer)] == slugs, answer
        after = await stored(one, iri)
        assert_isomorphic(await stored(other, twin), after)
        assert set(after.objects(None, SCAN_OF)) == set(before.objects(None, SCAN_OF)), "kept"


# the delete


@pytest.mark.spec("rp-graphql-surface", FILES, CHANGED)
async def test_a_delete_removes_the_document_and_the_bytes(scene: Scene) -> None:
    iri, version = await scan(scene)
    answer = await post(scene, DELETE, id=iri, v=version)
    assert answer == {"data": {"deleteScan": {"id": iri}}}
    assert (await rest(scene, "scans", iri)).status_code == 404, "no document"
    assert await blobs(scene) == [], "and no bytes"


def scans_with(tmp_path: Path, old: str, new: str) -> Path:
    """A copy of the toy library whose ``scans.yaml`` has the edit made."""
    schema = library_with(tmp_path)
    scans = schema.parent / "scans.yaml"
    text = scans.read_text()
    assert old in text, f"the fixture still has {old!r}"
    scans.write_text(text.replace(old, new))
    return schema


SCAN_TAG = "      rp_path: scans\n"
SCAN_OWN = "    slots: [scan_of]\n    annotations:\n"


@pytest.mark.spec("rp-graphql-surface", REFUSALS, REFUSED)
async def test_a_scan_in_use_is_refused_naming_the_referrers_the_caller_may_read(
    tmp_path: Path,
) -> None:
    schema = scans_with(tmp_path, SCAN_TAG, f"{SCAN_TAG}      rp_on_referenced_delete: refuse\n")
    async with library(toy_args={"schema": schema}) as scene:
        iri, version = await scan(scene)
        shelf = {"label": "S", "description": "d", "member_class": "Scan", "has_part": [iri]}
        readable, hidden = [await made(scene, "shelves", shelf) for _ in range(2)]
        await ban_reading(scene, hidden)
        refused = await over_rest(scene, iri, version, None)
        answer = await post(scene, DELETE, id=iri, v=version)
        found = answer["errors"][0]["extensions"]["problem"]
        assert [row["referrer"] for row in found["referrers"]] == [readable], found
        assert found["hidden_count"] == 1, "the other is counted"
        assert hidden not in str(answer), "and not named"
        same_problem(answer, refused)
        assert (await content(scene, iri)).status_code == 200, "the scan and its bytes stay"


# the address of the content

ADDRESS = "query($id: ID!) { scan(id: $id) { content_url } }"


async def address_of(scene: Scene, iri: str) -> str:
    """The ``content_url`` GraphQL answers ada for the scan ``iri``."""
    answer = await post(scene, ADDRESS, id=iri)
    assert "errors" not in answer, answer
    return answer["data"]["scan"]["content_url"]


def path_in(address: str) -> str:
    """The path of ``address`` on the test's server, which answers at the service's base."""
    assert address.startswith(SETTINGS.base), "from the service's own base"
    return f"/{address.removeprefix(SETTINGS.base)}"


@pytest.mark.spec("rp-graphql-surface", FILES, NO_GRANT)
@pytest.mark.parametrize("mount", ["", "/v1"], ids=["no prefix", "a prefix"])
async def test_the_address_is_where_rest_serves_the_content(mount: str) -> None:
    toy = ToyService(toolkit=settings(), mount=mount)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = Scene(toy, http)
        url = f"{mount}/libraries"
        tenant = await http.post(url, json=TENANT_BODY, headers=scene.headers(ADA))
        scene.tenant = tenant.headers["location"]
        created = await uploaded(scene, doc={"label": "Dune", "description": "A scan."})
        path = path_in(await address_of(scene, created.json()["id"]))
        assert path == f"{created.headers['location']}/content", "REST's address"
        served = await http.get(path, headers=scene.headers(ADA))
        assert served.content == b"%PDF-1.7 a scan", "the bytes"
        assert (await http.get(path)).status_code == 401, "nothing without a token"


@pytest.mark.spec("rp-graphql-surface", FILES, NO_GRANT)
@pytest.mark.parametrize(("who", "status"), [(RITA, 200), (OMAR, 404), (ADA, 403)])
async def test_the_address_asks_for_the_caller_s_own_right(
    scene: Scene, who: str, status: int
) -> None:
    iri, _ = await scan(scene)
    path = path_in(await address_of(scene, iri))
    await ban_reading(scene, iri)  # ada, from here on
    answer = await scene.http.get(path, headers=scene.headers(who))
    assert answer.status_code == status, "a reader, an outsider, and one banned from the scan"


@pytest.mark.spec("rp-graphql-surface", FILES)
async def test_a_message_answers_the_address_a_query_does(scene: Scene) -> None:
    iri, version = await scan(scene)
    kit = scene.service.kit
    scan_class = kit.view.get_uri("Scan", expand=True)
    generation = Generation(
        activity="urn:a", at_time=NOW, entity=iri, entity_version=version, entity_class=scan_class
    )

    async def feed() -> AsyncIterator[Activity]:
        yield Add(id="urn:a", generations=[generation])

    query = "subscription { activities { changed { aggregate { ... on Scan { content_url } } } } }"
    operation = Operation(build_schema(kit), parse(query), GraphqlRequest(query=query))
    caller = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)
    ((_, result),) = [
        message
        async for message in activity_messages(kit, caller, tenant_of(scene), operation, feed())
    ]
    assert result.errors is None, result.errors
    (change,) = result.data["activities"]["changed"]
    assert change["aggregate"] == {"content_url": await address_of(scene, iri)}


CHANGE = (
    "mutation($id: ID!, $v: String!, $set: ScanPatch!) {"
    " updateScan(id: $id, version: $v, set: $set) { id label content_url } }"
)


@pytest.mark.spec(
    "rp-graphql-surface",
    "An applied mutation is answered as applied",
    "an applied mutation whose answer fails",
)
@pytest.mark.parametrize("why", ["too large", "not rendered", "not read again"])
async def test_an_applied_mutation_cut_short_keeps_the_address(
    monkeypatch: pytest.MonkeyPatch, why: str
) -> None:
    async with library(max_result_bytes=1000) as scene:
        iri, version = await scan(scene)
        address = await address_of(scene, iri)
        label = "x" * 2000 if why == "too large" else "Two"
        given = {"id": iri, "v": version, "set": {"label": label}}
        if why == "not read again":
            answer = await changed_but_unread(scene, given)
        else:
            if why == "not rendered":
                fail_the_answer(monkeypatch, scene)
            answer = await post(scene, CHANGE, **given)
        (error,) = answer["errors"]
        assert error["extensions"]["applied"]["id"] == iri, "said as applied, not refused"
        left = {"id": iri, "label": None, "content_url": address}
        assert answer["data"]["updateScan"] == left, answer


async def changed_but_unread(scene: Scene, given: dict[str, Any]) -> dict[str, Any]:
    """The answer to ``CHANGE`` when the read after the stored write fails, as a move's may."""
    kit = scene.service.kit
    schema = build_schema(kit)
    assert schema.mutation_type is not None

    async def unread(*_: Any) -> Any:
        raise AppliedUnread(given["id"], "2", kit.view.get_class("Scan"))

    schema.mutation_type.fields["updateScan"].extensions[WRITE] = unread
    caller = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)
    request = GraphqlRequest(query=CHANGE, variables=given)
    result = await execute(kit, schema, caller, tenant_of(scene), request)
    assert isinstance(result, ExecutionResult)
    return json.loads(written(result, {"data": result.data}, 1000))


def fail_the_answer(monkeypatch: pytest.MonkeyPatch, scene: Scene) -> None:
    """The second render as JSON fails: the first is of the document an update merges into."""
    documents, asked = scene.service.kit.documents, []
    render = documents.render

    async def failing(*args: Any) -> Any:
        asked.append(args)
        if len(asked) > 1:
            raise RuntimeError("secret")
        return await render(*args)

    monkeypatch.setattr(documents, "render", failing)


# which fields there are


def declining(*families: str, classes: tuple[str, ...] = ()) -> Declined:
    return frozenset(families), frozenset(classes)


@pytest.mark.parametrize(
    ("declined", "found"),
    [
        (NOTHING_DECLINED, {"Scan", "CatalogueFile", "CatalogueFileInterface"}),
        (declining(classes=("Scan",)), {"CatalogueFile"}),
        (declining("files"), set()),
    ],
    ids=["none declined", "a class declined", "the family declined"],
)
def test_only_a_class_whose_content_rest_serves_has_the_address(
    tmp_path: Path, declined: Declined, found: set[str]
) -> None:
    schema = scans_with(tmp_path, SCAN_OWN, f"    is_a: CatalogueFile\n{SCAN_OWN}")
    kit = ToyService(schema=schema, toolkit=settings()).kit
    types = build_schema(kit, declined).type_map
    having = {name for name, of in types.items() if "content_url" in getattr(of, "fields", {})}
    assert having == found, "no book, no interface a declined class implements"


@pytest.mark.parametrize(
    ("switches", "declined", "found"),
    [
        ({}, NOTHING_DECLINED, {"updateScan", "deleteScan"}),
        ({"writes": False}, NOTHING_DECLINED, {"deleteScan"}),
        ({"deletes": False}, NOTHING_DECLINED, {"updateScan"}),
        ({}, declining("files"), set()),
        ({}, declining(classes=("Scan",)), set()),
        ({}, declining(classes=("CatalogueFile",)), {"updateScan", "deleteScan"}),
    ],
    ids=["both", "writes off", "deletes off", "family declined", "declined", "another declined"],
)
def test_a_file_class_has_what_rest_mounts_and_no_create(
    switches: dict[str, bool], declined: Declined, found: set[str]
) -> None:
    mutation = build_schema(ToyService(toolkit=settings(**switches)).kit, declined).mutation_type
    fields = set(mutation.fields) if mutation else set()
    assert {field for field in fields if field.endswith("Scan")} == found


def test_the_patch_of_a_file_class_has_no_slot_the_service_sets() -> None:
    patch = build_schema(ToyService(toolkit=settings()).kit).get_type("ScanPatch")
    assert isinstance(patch, GraphQLInputObjectType)
    assert set(patch.fields) == {"label", "description", "scan_of"}, "what a client writes"


@pytest.mark.parametrize(
    ("field", "given"),
    [("updateCatalogueFile", {"set": RESCANNED}), ("deleteCatalogueFile", {})],
    ids=["update", "delete"],
)
async def test_the_mutation_of_a_parent_does_not_reach_a_declined_class(
    tmp_path: Path, field: str, given: dict[str, Any]
) -> None:
    child = f"    is_a: CatalogueFile\n{SCAN_OWN}      rp_load_as_graph: false\n"
    schema = scans_with(tmp_path, SCAN_OWN, child)
    async with library(toy_args={"schema": schema}) as scene:
        kit = scene.service.kit
        iri, version = await scan(scene)
        caller = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)
        tenant, args = tenant_of(scene), {"id": iri, "version": version, **given}

        def write_of(declined: Declined) -> Write:
            mutation = build_schema(kit, declined).mutation_type
            assert mutation is not None
            return mutation.fields[field].extensions[WRITE]

        with pytest.raises(BadQuery, match="Scan"):
            await write_of(declining(classes=("Scan",)))(kit, caller, tenant, args)
        assert await version_of(scene, "scans", iri) == version, "nothing changed"
        await write_of(NOTHING_DECLINED)(kit, caller, tenant, args)  # reached when served
