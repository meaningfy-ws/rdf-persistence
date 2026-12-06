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
from tests.toy_service import ADA, OMAR, RITA, ToyService, assert_problem
from tests.unit.api.transition_scene import served

pytestmark = pytest.mark.spec("rp-service-api", "The router serves a tenant's prefix declarations")

EPO = "http://data.europa.eu/a4g/ontology#"
M8G = "http://data.europa.eu/m8g/"


def _body(prefix: str = "epo", namespace: str = EPO) -> dict[str, str]:
    return {"prefix_name": prefix, "namespace_iri": namespace}


async def _declared(scene: Scene, prefix: str = "epo") -> httpx.Response:
    return await scene.http.post(
        f"{scene.tenant}/rp-prefixes", json=_body(prefix), headers=scene.headers(ADA)
    )


@pytest.mark.spec(
    "rp-service-api", "The router serves a tenant's prefix declarations", "create then list"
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


async def test_the_entry_carries_its_version_and_the_document_declares_it(scene: Scene) -> None:
    """TC-1.4d-3: the create answer's body holds ``version`` (the ETag); so does the ``PrefixEntry`` component."""
    declared = await _declared(scene)
    body = declared.json()
    assert body.get("version") == declared.headers["etag"].strip('"'), (
        "the body carries the version"
    )
    component = ToyService().app.openapi()["components"]["schemas"]["PrefixEntry"]
    assert "version" in component["properties"], "the document declares the version"


@pytest.mark.spec(
    "rp-service-api", "The router serves a tenant's prefix declarations", "a refused field"
)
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


@pytest.mark.spec(
    "rp-service-api",
    "The router serves a tenant's prefix declarations",
    "replace and delete need the current version",
)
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


def _prefix_operations(document: dict) -> dict[tuple[str, str], dict]:
    """The operations of the document on a prefix path, by (method, path from ``/rp-prefixes``)."""
    return {
        (method, "/rp-prefixes" + path.split("/rp-prefixes")[1]): operation
        for path, item in document["paths"].items()
        if "/rp-prefixes" in path
        for method, operation in item.items()
    }


EITHER = "Problem|PrefixProblem"  # DD-13: the status is shared with problems that carry no field


def _schema_name(content: dict) -> str:
    media = content.get("application/json") or content["application/problem+json"]
    schema = media["schema"]
    refs = [alternative["$ref"] for alternative in schema.get("anyOf", [schema])]
    return "|".join(ref.rsplit("/", 1)[1] for ref in refs)


@pytest.mark.parametrize(
    ("method", "path", "success", "answer", "body", "problems"),
    [
        ("get", "/rp-prefixes", "200", "PrefixList", None, {}),
        (
            "post",
            "/rp-prefixes",
            "201",
            "PrefixEntry",
            "PrefixDeclarationBody",
            {"422": EITHER, "409": EITHER, "415": "Problem"},
        ),
        (
            "put",
            "/rp-prefixes/{prefix_id}",
            "200",
            "PrefixEntry",
            "PrefixDeclarationBody",
            {"422": EITHER, "409": EITHER, "428": "Problem"},
        ),
        (
            "delete",
            "/rp-prefixes/{prefix_id}",
            "204",
            None,
            None,
            {"409": "Problem", "428": "Problem"},
        ),
    ],
)
def test_the_document_lists_the_four_prefix_operations(
    method: str,
    path: str,
    success: str,
    answer: str | None,
    body: str | None,
    problems: dict[str, str],
) -> None:
    """T6: each operation names its body, its answer and its problems; the prefix ones carry the field."""
    document = ToyService().app.openapi()
    operation = _prefix_operations(document)[(method, path)]
    components = document["components"]["schemas"]
    for name in ("PrefixDeclarationBody", "PrefixEntry", "PrefixList", "PrefixProblem"):
        assert name in components, f"{name} is a component of the document"
    responses = operation["responses"]
    assert success in responses, "the success answer is documented"
    if answer:
        assert _schema_name(responses[success]["content"]) == answer, "the answer's schema"
    request = operation.get("requestBody")
    assert (_schema_name(request["content"]) if request else None) == body, "the request body"
    for status, schema in problems.items():
        named = _schema_name(responses[status]["content"]) if status in responses else None
        assert named == schema, f"{status} is answered with {schema}"
    for status in ("401", "403", "404"):
        assert status in responses, f"{status} is documented"


@pytest.mark.spec(
    "rp-service-api", "The router serves a tenant's prefix declarations", "no module, no route"
)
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
        listed = await scene.http.get("/openapi.json")
    assert absent.status_code == 404, "the router mounts no prefix route"
    assert not _prefix_operations(listed.json()), "the document lists no prefix operation"
