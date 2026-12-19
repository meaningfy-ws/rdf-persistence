"""A file class with ``rp_load_as_graph`` loads its bytes as the aggregate's graph (file-routes-per-class D-7)."""

from typing import Any

import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from tests.toy_service import principal_of
from tests.unit.api.file_scene import blobs, send, served, uploaded

REQUIREMENT = "An RDF file class loads its bytes as the aggregate's graph"
FIRST = b"<urn:a> <urn:p> <urn:b> .\n<urn:b> <urn:p> 'two' .\n"
SECOND = b"<urn:c> <urn:p> <urn:d> .\n"
CATALOGUE = {"doc": {"label": "Catalogue"}}


def upload(scene: Any, name: str, data: bytes) -> Any:
    return send(scene, url=f"{scene.tenant}/catalogue-files", name=name, data=data, **CATALOGUE)


async def loaded_of(scene: Any, iri: str) -> list[Any]:
    kit = scene.service.kit
    async with kit.session(scene.tenant_iri, principal_of("ada")) as session:
        return await session.loaded_graphs(iri)


async def holds(scene: Any, graph: Any) -> bool:
    kit = scene.service.kit
    access, _ = await kit.tenancy.get(scene.tenant_iri)
    asked = await kit.store.query(access.database_name, f"ASK {{ GRAPH <{graph}> {{ ?s ?p ?o }} }}")
    return bool(asked.askAnswer)


@pytest.mark.spec("rp-file-store", REQUIREMENT, "an upload loads the graph")
async def test_tc_2_4a_an_upload_registers_one_graph_isomorphic_to_the_file() -> None:
    async with served() as scene:
        created = await upload(scene, "cat.ttl", FIRST)
        assert created.status_code == 201, created.text
        iri = created.json()["id"]
        [loaded] = await loaded_of(scene, iri)
        async with scene.service.kit.session(scene.tenant_iri, principal_of("ada")) as session:
            graph = await session.loaded_graph(iri, str(loaded))
        assert isomorphic(graph, Graph().parse(data=FIRST, format="turtle")), "the file's triples"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a replacement leaves no stale graph")
async def test_tc_2_4b_a_replacement_registers_the_new_graph_and_empties_the_old() -> None:
    async with served() as scene:
        created = await upload(scene, "cat.ttl", FIRST)
        iri = created.json()["id"]
        [old] = await loaded_of(scene, iri)
        replaced = await send(
            scene,
            "PUT",
            f"{created.headers['location']}/content",
            name="cat2.ttl",
            data=SECOND,
            **CATALOGUE,
            **{"If-Match": created.headers["etag"]},
        )
        assert replaced.status_code == 200, replaced.text
        [new] = await loaded_of(scene, iri)
        assert new != old, "the new graph is the only one registered"
        assert not await holds(scene, old), "the earlier graph is empty"
        assert await holds(scene, new), "the new graph holds the second file"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a media type that is no RDF format")
async def test_tc_2_4c_a_media_type_that_is_no_rdf_format_is_415_and_puts_nothing() -> None:
    async with served() as scene:
        refused = await upload(scene, "cat.pdf", b"%PDF-1.7")
        assert refused.status_code == 415, refused.text
        for accepted in ("text/turtle", "application/n-triples", "application/rdf+xml"):
            assert accepted in refused.json()["detail"], f"the detail names {accepted}"
        assert "application/ld+json" in refused.json()["detail"], "the detail names all four"
        assert scene.service.files.sent("put") == [], "no blob was put"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "bytes that do not parse")
async def test_tc_2_4d_bytes_that_do_not_parse_are_422_and_leave_nothing() -> None:
    async with served() as scene:
        refused = await upload(scene, "bad.ttl", b"this is not turtle")
        assert refused.status_code == 422, refused.text
        assert refused.json()["type"].endswith("/invalid-body"), "the problem kind"
        assert await blobs(scene) == [], "the blob is deleted again"
        listing = await scene.http.get(
            f"{scene.tenant}/catalogue-files", headers=scene.headers("ada")
        )
        assert listing.json()["total"] == 0, "no aggregate was written"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a replacement leaves no stale graph")
async def test_tc_2_4e_a_stale_if_match_is_409_and_the_old_graph_stays_registered() -> None:
    async with served() as scene:
        created = await upload(scene, "cat.ttl", FIRST)
        iri = created.json()["id"]
        before = await loaded_of(scene, iri)
        stale = await send(
            scene,
            "PUT",
            f"{created.headers['location']}/content",
            name="cat2.ttl",
            data=SECOND,
            **CATALOGUE,
            **{"If-Match": '"stale"'},
        )
        assert stale.status_code == 409, stale.text
        assert await loaded_of(scene, iri) == before, "the old graph is still registered"
        assert await holds(scene, before[0]), "and still holds its triples"


@pytest.mark.spec("rp-file-store", REQUIREMENT)
async def test_a_class_without_the_tag_loads_nothing() -> None:
    async with served() as scene:
        created = await uploaded(scene)
        assert await loaded_of(scene, created.json()["id"]) == [], "a scan is stored as before"
