"""The routes of a tenant's prefix registry (tenant-prefix-registry D-5; tests T5, T6; W1, W2; E4 to E8).

``ada`` is a librarian (reads and modifies), ``rita`` a reader, ``omar`` sees nothing of the tenant.
How a refusal maps to a problem is proven in ``test_problems.py``: here one case each names the field.
"""

import shutil
from pathlib import Path

import httpx
import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import PrefixProblem
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    PrefixEntry,
    PrefixList,
)
from tests.scene import Scene
from tests.toy import TOY_SCHEMA
from tests.toy_service import ADA, OMAR, RITA, assert_problem
from tests.unit.api.transition_scene import served

EPO = "http://data.europa.eu/a4g/ontology#"
M8G = "http://data.europa.eu/m8g/"


def _body(prefix: str = "epo", namespace: str = EPO) -> dict[str, str]:
    return {"prefix_name": prefix, "namespace_iri": namespace}


async def _declared(scene: Scene, prefix: str = "epo") -> httpx.Response:
    return await scene.http.post(
        f"{scene.tenant}/rp-prefixes", json=_body(prefix), headers=scene.headers(ADA)
    )


async def test_the_routes_answer_their_rows_through_the_worked_examples(scene: Scene) -> None:
    """D-5's four rows, W1 (two aliases) and W2 (rename and remove follow the versions)."""
    first = await _declared(scene, "epo")
    held = await _declared(scene, "epo-not")
    entry = PrefixEntry.model_validate(held.json())
    member = f"{scene.tenant}/rp-prefixes/{entry.prefix_id}"
    assert (first.status_code, held.status_code) == (201, 201), "a declaration is created"
    first_tag = held.headers["etag"]
    assert first_tag == f'"{entry.version}"', "the ETag is the entry's version"
    assert held.headers["location"] == member, "Location is the PUT path of the new entry"

    listed = await scene.http.get(f"{scene.tenant}/rp-prefixes", headers=scene.headers(RITA))
    names = [e.prefix_name for e in PrefixList.model_validate(listed.json()).entries]
    assert (listed.status_code, names) == (200, ["epo", "epo-not"]), "a reader lists, sorted"

    put = {"If-Match": first_tag}
    taken = await scene.http.put(member, json=_body("epo"), headers=scene.headers(ADA, **put))
    problem = assert_problem(taken, 409, "prefix-taken", PrefixProblem)
    assert problem.field == "prefix_name", "the taken prefix is named"

    renamed = await scene.http.put(
        member, json=_body("epo-con", M8G), headers=scene.headers(ADA, **put)
    )
    assert renamed.status_code == 200, "a rename is done"
    assert renamed.headers["etag"] != first_tag, "a rename is a new version"
    assert PrefixEntry.model_validate(renamed.json()).prefix_name == "epo-con", "the new entry"

    stale = await scene.http.delete(member, headers=scene.headers(ADA, **put))
    assert_problem(stale, 409, "conflict")
    removed = await scene.http.delete(
        member, headers=scene.headers(ADA, **{"If-Match": renamed.headers["etag"]})
    )
    assert removed.status_code == 204, "the removal at the current version is done"
    after = await scene.http.get(f"{scene.tenant}/rp-prefixes", headers=scene.headers(ADA))
    assert [e["prefix_name"] for e in after.json()["entries"]] == ["epo"], "the removed is gone"


@pytest.mark.parametrize(
    ("kwargs", "status", "slug"),
    [
        (
            {"content": "x", "headers": {"Content-Type": "text/plain"}},
            415,
            "unsupported-media-type",
        ),
        ({"content": "{", "headers": {"Content-Type": "application/json"}}, 422, "invalid-body"),
        ({"json": {"prefix_name": "epo"}}, 422, "invalid-body"),
        ({"json": {**_body(), "extra": "x"}}, 422, "invalid-body"),
        ({"json": _body("1a")}, 422, "invalid-prefix-declaration"),
    ],
    ids=["not-json", "unparsed", "key-missing", "key-extra", "form-refused"],
)
async def test_a_body_that_cannot_be_read_or_breaks_its_form_is_refused(
    scene: Scene, kwargs: dict, status: int, slug: str
) -> None:
    """E4 and the refused form: the media type, the parse, the keys; the form names its field."""
    extra = kwargs.pop("headers", {})
    response = await scene.http.post(
        f"{scene.tenant}/rp-prefixes", headers=scene.headers(ADA, **extra), **kwargs
    )
    if slug == "invalid-prefix-declaration":
        refused = assert_problem(response, status, slug, PrefixProblem)
        assert refused.field == "prefix_name", "the field is named"
    else:
        assert_problem(response, status, slug)


@pytest.mark.parametrize(
    ("if_match", "status", "slug"),
    [
        (None, 428, "precondition-required"),
        ('"v9", "v8"', 409, "conflict"),
        ("*", 200, None),
        ('"v9", {etag}', 200, None),
    ],
    ids=["missing", "none-names-it", "any", "one-names-it"],
)
async def test_if_match_decides_a_replace(
    scene: Scene, if_match: str | None, status: int, slug: str | None
) -> None:
    """E5: no header, a list that does not name the version, ``*``, a list that does (read through ``heads``)."""
    declared = await _declared(scene)
    entry = PrefixEntry.model_validate(declared.json())
    extra = {"If-Match": if_match.format(etag=declared.headers["etag"])} if if_match else {}
    response = await scene.http.put(
        f"{scene.tenant}/rp-prefixes/{entry.prefix_id}",
        json=_body("epo", M8G),
        headers=scene.headers(ADA, **extra),
    )
    if slug:
        assert_problem(response, status, slug)
    assert response.status_code == status, response.text


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize("object_id", ["bad%20id", "absent"])
async def test_an_id_that_names_no_declaration_is_not_found(
    scene: Scene, method: str, object_id: str
) -> None:
    """E6: an id that cannot be minted, an id with nothing stored there (with ``*``, which reads the version)."""
    response = await scene.http.request(
        method,
        f"{scene.tenant}/rp-prefixes/{object_id}",
        json=_body() if method == "PUT" else None,
        headers=scene.headers(ADA, **{"If-Match": "*"}),
    )
    assert_problem(response, 404, "not-found")


@pytest.mark.parametrize(
    ("method", "path", "who", "status", "slug"),
    [
        ("POST", "rp-prefixes", RITA, 403, "forbidden"),
        ("PUT", "rp-prefixes/any", RITA, 403, "forbidden"),
        ("DELETE", "rp-prefixes/any", RITA, 403, "forbidden"),
        ("GET", "rp-prefixes", OMAR, 404, "not-found"),
        ("POST", "rp-prefixes", OMAR, 404, "not-found"),
    ],
)
async def test_the_tenant_gate_answers_before_the_body_is_read(
    scene: Scene, method: str, path: str, who: str, status: int, slug: str
) -> None:
    """E7: a reader's write is forbidden, a caller who cannot see the tenant finds nothing."""
    response = await scene.http.request(
        method, f"{scene.tenant}/{path}", headers=scene.headers(who, **{"If-Match": "*"})
    )
    assert_problem(response, status, slug)


async def test_a_schema_without_the_module_has_no_prefix_route(tmp_path: Path) -> None:
    """T6, E8: no ``rp_prefixes`` import, no route."""
    project = tmp_path / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    schema = (project / "library.yaml").read_text()
    line = "  - rdf_persistence/model/rp_prefixes\n"
    assert line in schema, "the fixture still imports the module"
    (project / "library.yaml").write_text(schema.replace(line, ""))
    async with served(schema=project / "library.yaml") as scene:
        absent = await scene.http.get(f"{scene.tenant}/rp-prefixes", headers=scene.headers(ADA))
    assert absent.status_code == 404, "the router mounts no prefix route"
