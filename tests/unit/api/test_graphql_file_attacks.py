"""Attacks on a file's document over GraphQL (graphql-rest-coverage 1.12; D-6, INV-4, RISK-12).

Each asks ``updateScan`` or ``deleteScan`` for what REST's file routes refuse, keep or hide.
"""

import json
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from graphql import GraphQLInputObjectType

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.persistence.services import transaction
from rdf_persistence.testkit import FakeStore
from tests.measures import generate_measures
from tests.scene import Scene, ban_reading, grant_role
from tests.toy import ROLES
from tests.toy_service import ADA, RITA, ToyService, principal_of
from tests.unit.api.file_scene import blobs, document, send, uploaded
from tests.unit.api.graphql_attacks import second_tenant, stored_text
from tests.unit.api.graphql_files import (
    BOTH,
    DELETE,
    FILES,
    REFUSALS,
    REFUSED,
    RESCANNED,
    SCAN_TAG,
    UPDATE,
    content,
    over_rest,
    scan,
    scans_with,
    url_of,
)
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
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS, written

pytestmark = pytest.mark.spec("rp-graphql-surface", FILES)
AS_REST = pytest.mark.spec("rp-graphql-surface", REFUSALS, REFUSED)
OWN = "    slots: [scan_of]\n"
CHANGE = 'updateScan(id: $id, version: $v, set: {label: "Mine"}) { id }'
REMOVE = "deleteScan(id: $id, version: $v) { id }"


# -- 1: a slot the service sets ---------------------------------------------------------------------


def test_a_service_slot_under_another_graphql_name_is_not_in_the_patch(tmp_path: Path) -> None:
    named = f"{OWN}    slot_usage:\n      sha256: {{annotations: {{rp_graphql_name: digest}}}}\n"
    toy = ToyService(schema=scans_with(tmp_path, OWN, named), toolkit=settings())
    schema = build_schema(toy.kit)
    assert "digest" in schema.type_map["Scan"].fields, "the name is in use"  # type: ignore[attr-defined]
    patch = schema.get_type("ScanPatch")
    assert isinstance(patch, GraphQLInputObjectType)
    assert set(patch.fields) == {"label", "description", "scan_of"}, "what a client writes"


# -- 2: what the caller may not see -----------------------------------------------------------------


@AS_REST
@BOTH
async def test_a_scan_out_of_reach_is_answered_as_over_rest(
    query: str, given: dict[str, Any]
) -> None:
    async with library() as scene:
        theirs = await second_tenant(scene, "omar")
        other = Scene(scene.service, scene.http)
        other.tenant = f"/libraries/{theirs['tenant'].rsplit('/', 1)[1]}"
        other.book_iri = theirs["book"]
        foreign = (await uploaded(other, who="omar")).json()["id"]
        banned, version = await scan(scene)
        await ban_reading(scene, banned)
        absent = f"{scene.tenant_iri}/scans/{uuid.UUID(int=0)}"
        doc = document(scene) if given else None
        before = await stored_text(scene)
        for iri, status in ((absent, 404), (foreign, 404), (banned, 403)):
            refused = await over_rest(scene, iri, version, doc)
            assert refused.status_code == status, refused.text
            same_problem(await post(scene, query, id=iri, v=version, **given), refused)
        assert await stored_text(scene) == before, "nothing written"


# -- 3: a scan through another class's mutation -----------------------------------------------------


async def test_a_scan_is_not_reached_through_another_class_s_mutation() -> None:
    async with library() as scene:
        iri, version = await scan(scene)
        before, keys = await stored_text(scene), await blobs(scene)
        fields = {
            f"{verb}{kind}": f"{verb}{kind}(id: $id, version: $v{given}) {{ id }}"
            for kind in ("Book", "CatalogueFile")
            for verb, given in (("update", ', set: {label: "Mine"}'), ("delete", ""))
        }
        query = f"mutation($id: ID!, $v: String!) {{ {' '.join(fields.values())} }}"
        answer = await post(scene, query, id=iri, v=version)
        assert problems(answer) == [([field], "not-found") for field in fields], answer
        assert await stored_text(scene) == before, "the scan is unchanged"
        assert await blobs(scene) == keys, "and has its bytes"


# -- 4: two mutations on one scan in one request ----------------------------------------------------


@AS_REST
@pytest.mark.parametrize(
    ("first", "second", "doc", "left"),
    [(CHANGE, REMOVE, None, 1), (REMOVE, CHANGE, RESCANNED, 0)],
    ids=["a delete after an update", "an update after a delete"],
)
async def test_the_second_mutation_of_one_version_is_refused_as_over_rest(
    first: str, second: str, doc: dict[str, Any] | None, left: int
) -> None:
    async with library() as scene:
        iri, version = await scan(scene)
        query = f"mutation($id: ID!, $v: String!) {{ a: {first} b: {second} }}"
        answer = await post(scene, query, id=iri, v=version)
        assert answer["data"] == {"a": {"id": iri}, "b": None}, answer
        same_problem(answer, await over_rest(scene, iri, version, doc and document(scene, **doc)))
        assert len(await blobs(scene)) == left, "the bytes go with the document only"


async def test_a_later_update_at_the_new_version_builds_on_the_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        iri, version = await scan(scene)
        drawn = map(lambda n: uuid.UUID(int=n), range(1, 20))
        pinned = SimpleNamespace(uuid4=lambda: next(drawn))
        monkeypatch.setattr(transaction, "uuid", pinned)  # X4
        query = (
            f"mutation($id: ID!, $v: String!, $new: String!) {{ a: {CHANGE} old: {CHANGE}"
            ' b: updateScan(id: $id, version: $new, set: {description: "Next."})'
            " { label description } }"
        )
        answer = await post(scene, query, id=iri, v=version, new=str(uuid.UUID(int=1)))
        assert problems(answer) == [(["old"], "conflict")], answer
        assert answer["data"]["b"] == {"label": "Mine", "description": "Next."}, "both are kept"


# -- 5: a write between the read and the write ------------------------------------------------------


async def test_a_file_replaced_after_the_read_is_not_written_over() -> None:
    async with library() as scene:
        iri, version = await scan(scene)

        async def replaced() -> None:
            theirs = document(scene, label="Theirs")
            url = f"{url_of(scene, iri)}/content"
            match = {"If-Match": f'"{version}"'}
            sent = await send(scene, "PUT", url, data=b"their bytes", doc=theirs, **match)
            assert sent.status_code == 200, sent.text

        store = scene.service.store
        assert isinstance(store, FakeStore)
        store.after_read(iri, replaced)
        answer = await post(scene, UPDATE, id=iri, v=version, set=RESCANNED)
        assert problems(answer) == [(["updateScan"], "conflict")], answer
        assert (await rest(scene, "scans", iri)).json()["label"] == "Theirs", "their document"
        assert (await content(scene, iri)).content == b"their bytes", "and their bytes stand"


# -- 6: rights held as an assignee ------------------------------------------------------------------


@pytest.fixture
def assignable_scans(tmp_path: Path) -> Iterator[tuple[Path, ModuleType]]:
    """The toy library whose scans are under a workflow: its schema and its generated package."""
    old = f"StoredFile]\n{OWN}    annotations:\n"
    new = f"StoredFile, UnderWorkflow]\n{OWN}    annotations:\n      workflow: review\n"
    copied = scans_with(tmp_path, old, new)
    name = "ms"  # the package the measures project generates; the library's modules lie beside its schema
    project = copied.parent.rename(tmp_path / name)
    (project / "__init__.py").write_text("")
    schema, _ = generate_measures(project, (project / copied.name).read_text())
    sys.path.insert(0, str(tmp_path))
    try:
        package = __import__(f"{name}.domain.generated", fromlist=["generated"])
        yield schema, package
    finally:
        sys.path.remove(str(tmp_path))
        for module in [m for m in sys.modules if m == name or m.startswith(f"{name}.")]:
            del sys.modules[module]


@AS_REST
@pytest.mark.slow
async def test_an_assignee_writes_the_scan_it_is_assigned_and_no_other(
    tmp_path: Path, assignable_scans: tuple[Path, ModuleType]
) -> None:
    schema, package = assignable_scans
    keeper = RoleDefinition(
        role="keeper",
        level=RoleLevel.TENANT,
        actions=[Action.MODIFY, Action.DELETE],
        relation=RelationCondition.ASSIGNEE,
    )
    toy_args = {
        "schema": schema,
        "package": package,
        "rules": AccessRules([*load_role_definitions(ROLES), keeper]),
        "workflows": [
            written(tmp_path, "review.yaml", f"{REVIEW_FOR_REVIEWERS}assignable: true\n")
        ],
    }
    async with library(toy_args=toy_args) as scene:
        await grant_role(scene, RITA, "keeper")
        hers = scene.headers(RITA)
        (mine, version), (other, unassigned) = await scan(scene), await scan(scene)
        assigned = await scene.http.put(
            f"{url_of(scene, mine)}/assignees",
            json={"assigned_to": [principal_of(RITA)]},
            headers=scene.headers(ADA, **{"If-Match": f'"{version}"'}),
        )
        assert assigned.status_code == 200, assigned.text

        for query, given, doc in (
            (UPDATE, {"set": RESCANNED}, document(scene)),
            (DELETE, {}, None),
        ):
            refused = await over_rest(scene, other, unassigned, doc, RITA)
            assert refused.status_code == 403, refused.text
            answer = await post(scene, query, headers=hers, id=other, v=unassigned, **given)
            same_problem(answer, refused)

        before = await rest(scene, "scans", mine)
        version = before.headers["etag"].strip('"')
        passed_on = {"assigned_to": [principal_of(ADA)]}
        refused = await over_rest(scene, mine, version, document(scene, **passed_on), RITA)
        assert refused.status_code == 403, refused.text
        answer = await post(scene, UPDATE, headers=hers, id=mine, v=version, set=passed_on)
        same_problem(answer, refused)

        answer = await post(scene, UPDATE, headers=hers, id=mine, v=version, set=RESCANNED)
        assert "errors" not in answer, answer
        after = (await rest(scene, "scans", mine)).json()
        assert after == {**before.json(), **RESCANNED}, "the state and the assignee stay"
        version = await version_of(scene, "scans", mine)
        answer = await post(scene, DELETE, headers=hers, id=mine, v=version)
        assert answer == {"data": {"deleteScan": {"id": mine}}}


# -- 7: what the consumer declined ------------------------------------------------------------------


async def test_a_served_schema_gives_no_way_to_a_declined_class(tmp_path: Path) -> None:
    child = f"    is_a: CatalogueFile\n{OWN}    annotations:\n      rp_load_as_graph: false\n"
    schema = scans_with(tmp_path, f"{OWN}    annotations:\n", child)
    async with library(toy_args={"schema": schema}) as scene:
        iri, version = await scan(scene)  # stored while the class was served
        toy = scene.service
        declining = ToyService(
            store=toy.store,
            files=toy.files,
            schema=schema,
            toolkit=settings(),
            declined_file_classes=["Scan"],
        )
        async with declining.app.router.lifespan_context(declining.app), declining.client() as http:
            scene.service, scene.http = declining, http
            for field in (CHANGE, REMOVE):
                own = f"mutation($id: ID!, $v: String!) {{ {field} }}"
                answer = await post(scene, own, id=iri, v=version)
                assert "data" not in answer, f"no such field: {answer}"
                parent = own.replace("Scan", "CatalogueFile")
                answer = await post(scene, parent, id=iri, v=version)
                assert [slug for _, slug in problems(answer)] == ["bad-query"], answer
            assert await version_of(scene, "scans", iri) == version, "nothing changed"


# -- 8: a very large document -----------------------------------------------------------------------


@AS_REST
@pytest.mark.parametrize(
    ("text", "status", "refusals"),
    [
        ("l" * 3000, 413, [(["updateScan"], "payload-too-large")]),
        ("é" * 800, 200, []),  # 3200 bytes of text as UTF-8, 9600 if escaped
    ],
    ids=["too large", "not ASCII, and small enough"],
)
async def test_a_document_too_large_for_rest_is_not_stored(
    text: str, status: int, refusals: list[tuple[list[str], str]]
) -> None:
    """Two updates, each under ``max_body_bytes``: their merged document is bounded as REST's body is."""
    async with library(toy_args={"max_body_bytes": 4000}) as scene:
        (iri, version), (other, its_version) = await scan(scene), await scan(scene)
        sent = document(scene, label=text, description=text)
        over = await over_rest(scene, other, its_version, sent)
        assert over.status_code == status, over.text
        first = await post(scene, UPDATE, id=iri, v=version, set={"label": text})
        version = first["data"]["updateScan"]["version"]
        answer = await post(scene, UPDATE, id=iri, v=version, set={"description": text})
        assert problems(answer) == refusals, "GraphQL answers as REST does"


@AS_REST
@pytest.mark.parametrize(
    ("over", "status", "refusals"),
    [(0, 200, []), (1, 413, [(["updateScan"], "payload-too-large")])],
    ids=["at the limit", "one byte over"],
)
async def test_the_limit_counts_the_document_a_rest_client_must_send(
    over: int, status: int, refusals: list[tuple[list[str], str]]
) -> None:
    """The root's ``id`` and ``type`` are in what a ``GET`` answers, but a ``PUT`` needs neither."""
    async with library(toy_args={"max_body_bytes": 4000}) as scene:
        (iri, version), (other, its_version) = await scan(scene), await scan(scene)
        label = "l" * 2000  # in an update of its own, as a request is bounded too
        smallest = document(scene, label=label, description="")
        size = len(json.dumps(smallest, separators=(",", ":")))
        text = "d" * (4000 - size + over)
        sent = await over_rest(scene, other, its_version, {**smallest, "description": text})
        assert len(sent.request.content) == 4000 + over, "REST's own count"
        assert sent.status_code == status, sent.text
        first = await post(scene, UPDATE, id=iri, v=version, set={"label": label})
        version = first["data"]["updateScan"]["version"]
        answer = await post(scene, UPDATE, id=iri, v=version, set={"description": text})
        assert problems(answer) == refusals, "GraphQL answers as REST does"


@AS_REST
async def test_a_stale_update_of_a_document_grown_too_large_is_a_conflict() -> None:
    async with library(toy_args={"max_body_bytes": 4000}) as scene:
        iri, version = await scan(scene)
        await post(scene, UPDATE, id=iri, v=version, set={"label": "l" * 3000})
        late = {"description": "d" * 3000}  # too large only with the label it has not seen
        refused = await over_rest(scene, iri, version, document(scene, **late))
        assert refused.status_code == 409, refused.text
        same_problem(await post(scene, UPDATE, id=iri, v=version, set=late), refused)


# -- 9: a referrer the caller may not read ----------------------------------------------------------


async def test_a_hidden_referrer_is_counted_and_nothing_of_it_is_told(tmp_path: Path) -> None:
    schema = scans_with(tmp_path, SCAN_TAG, f"{SCAN_TAG}      rp_on_referenced_delete: refuse\n")
    async with library(toy_args={"schema": schema}) as scene:
        iri, version = await scan(scene)
        body = {"label": "Secret", "description": "d", "member_class": "Scan", "has_part": [iri]}
        hidden = await made(scene, "shelves", body)
        await ban_reading(scene, hidden)
        answer = await post(scene, DELETE, id=iri, v=version)
        assert problems(answer) == [(["deleteScan"], "in-use")], answer
        assert answer["errors"][0]["extensions"]["problem"]["hidden_count"] == 1, "counted"
        told = str(answer).lower()
        for word in (hidden.lower(), "secret", "shel"):  # its id, its name, its type or path
            assert word not in told, f"{word} is told"
