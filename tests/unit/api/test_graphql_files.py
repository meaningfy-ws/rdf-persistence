"""A stored file's document over GraphQL: changed and deleted as REST's file routes do (graphql-rest-coverage D-6)."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from graphql import GraphQLInputObjectType
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy, load_role_definitions
from rdf_persistence.api.entrypoints.graphql_mutations import WRITE, Write
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.graphql_types import NOTHING_DECLINED, Declined
from rdf_persistence.api.services.multipart_upload import SERVICE_SLOTS
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore, assert_isomorphic
from tests.feature.protected_slots_steps import SLOTS_POLICY
from tests.scene import Scene, ban_reading, grant_role
from tests.toy import ROLES
from tests.toy_mcp import tenant_of
from tests.toy_service import ADA, RITA, ToyService, principal_of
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


# which fields there are


def declining(*families: str, classes: tuple[str, ...] = ()) -> Declined:
    return frozenset(families), frozenset(classes)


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
    own = "    slots: [scan_of]\n    annotations:\n"
    child = f"    is_a: CatalogueFile\n{own}      rp_load_as_graph: false\n"
    schema = scans_with(tmp_path, own, child)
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
