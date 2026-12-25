"""Scenario 'the document lists the routes' (rp-service-api): the OpenAPI document over the toy library."""

import json
import shutil
from dataclasses import make_dataclass
from enum import Enum
from http import HTTPStatus
from pathlib import Path
from typing import Any, TypedDict

import pytest
from openapi_spec_validator import validate
from pydantic import create_model

from rdf_persistence.api import Problem
from rdf_persistence.api.entrypoints.aggregate_openapi import AggregateOpenApi
from rdf_persistence.api.entrypoints.need import MODIFY_IT, MODIFY_TENANT
from rdf_persistence.api.entrypoints.problem_kinds import CONFLICT as VERSION_CONFLICT
from rdf_persistence.api.entrypoints.problem_kinds import IN_USE, KEY_CONFLICT, KINDS
from rdf_persistence.api.entrypoints.route_doc_constants import PATH_FILTER_DESCRIPTION
from rdf_persistence.core.domain.media import (
    JSON,
    JSON_LD,
    NDJSON,
    PROBLEM_JSON,
    REPRESENTATIONS,
    TURTLE,
)
from rdf_persistence.persistence.services.list_parameters import DEEP, HELD_BY, NOT_HELD_BY
from rdf_persistence.persistence.services.list_parameters import PARAMETERS as LISTING_PARAMETERS
from rdf_persistence.schema.services.schema_annotations import is_internal
from rdf_persistence.schema.services.schema_families import listable_slots
from rdf_persistence.schema.services.schema_roots import is_toolkit_written
from rdf_persistence.schema.services.schema_slots import holds_text
from tests.fixtures.library.domain.generated.books import Book
from tests.fixtures.library.services.generated.library_problems import HeldKeyProblem
from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService
from tests.unit.api.write_transformer_scene import label_from_author

pytestmark = pytest.mark.spec("rp-service-api", "The contract is published")

COMPONENT = "#/components/schemas/"
BOOKKEEPING = {
    "created",
    "modified",
    "creator",
    "contributor",
    "version",
    "graph",
    "kind",
    "owned_by",
}
TENANTS, TENANT = "/libraries", "/libraries/{t}"
SUCCESS = {200, 201, 204}

# (path, method, the statuses it answers with): the problem statuses are the error matrix's
READ = {200, 401, 403, 404, 406, 503}
LIST = {200, 400, 401, 403, 404, 406, 503}
CREATE = {201, 401, 403, 404, 406, 409, 413, 415, 422, 503}
REPLACE = {200, 401, 403, 404, 406, 409, 413, 415, 422, 428, 503}
DELETE = {204, 401, 403, 404, 409, 428, 503}
SELF_CHANGE = {200, 401, 403, 404, 406, 409, 503}  # take or drop oneself: no body, no If-Match
THREAD = {200, 400, 401, 403, 404, 503}  # split-the-api-kit D-7: no negotiation, a bad query
COMMENT_POSTED = {201, 401, 403, 404, 409, 413, 415, 422, 503}
BATCH = {200, 401, 403, 404, 409, 413, 415, 422, 428, 503}  # PD-14: the write kinds of a batch


DELETE_OF_A_WHOLE = DELETE | {413}  # its cascade may exceed max_roots (dependent-aggregates PD-18)


DELETE_OF_A_COLLECTION = DELETE_OF_A_WHOLE | {400}  # cascade=members: bad query, too many roots


def aggregate_routes(
    rp_path: str, *, written: bool = True, whole: bool = False, collects: bool = False
) -> list[tuple[str, str, set[int]]]:
    """The routes of a root; ``written=False`` for one the consumer writes through a session (PD-3).

    ``whole=True`` for a class that another class depends on: its delete answers 413 too.
    ``collects=True`` for a collection class: its delete takes ``cascade`` (PD-8).
    """
    collection, member = f"{TENANT}/{rp_path}", f"{TENANT}/{rp_path}/{{aggregate_id}}"
    reads = [
        (collection, "get", LIST),
        (member, "get", READ),
        (f"{member}/referrers", "get", LIST),
        (f"{member}/collections", "get", LIST),
        (f"{member}/comments", "get", THREAD),
        (f"{member}/comments", "post", COMMENT_POSTED),
        (f"{member}/history", "get", THREAD),  # model-extension D-6: paged, no negotiation
    ]
    removal = DELETE_OF_A_COLLECTION if collects else DELETE_OF_A_WHOLE if whole else DELETE
    writes = [(collection, "post", CREATE), (member, "put", REPLACE), (member, "delete", removal)]
    return reads + (writes if written else [])


ROUTES = [
    (TENANTS, "get", {200, 400, 401, 406, 503}),
    (TENANTS, "post", {201, 401, 413, 415, 422, 503}),
    (TENANT, "get", READ),
    (TENANT, "put", REPLACE),
    (TENANT, "delete", DELETE),
    (f"{TENANT}/grants", "get", {200, 401, 403, 404, 503}),
    (f"{TENANT}/grants", "put", {200, 401, 403, 404, 409, 413, 415, 422, 428, 503}),
    (f"{TENANT}/label", "put", {200, 401, 403, 404, 409, 413, 415, 422, 428, 503}),
    (f"{TENANT}/rp-events", "get", {200, 401, 403, 404, 503}),
    (f"{TENANT}/rp-transactions", "post", BATCH),
    (f"{TENANT}/rp-lookup", "get", {200, 400, 401, 403, 404, 406, 503}),
    (f"{TENANT}/rp-search", "get", {200, 400, 401, 403, 404, 406, 503}),
    # the prefix registry's routes (tenant-prefix-registry D-5), answering its two kinds besides the write kinds
    (f"{TENANT}/rp-prefixes", "get", {200, 401, 403, 404, 503}),
    (f"{TENANT}/rp-prefixes", "post", {201, 401, 403, 404, 409, 413, 415, 422, 503}),
    (
        f"{TENANT}/rp-prefixes/{{prefix_id}}",
        "put",
        {200, 401, 403, 404, 409, 413, 415, 422, 428, 503},
    ),
    (f"{TENANT}/rp-prefixes/{{prefix_id}}", "delete", DELETE),
    *aggregate_routes("audit-findings"),
    *aggregate_routes("audit-results", whole=True),
    *aggregate_routes("auditors", whole=True),  # its delete sweeps the results it checked (D-8)
    *aggregate_routes("audits", whole=True),
    *aggregate_routes("authors"),
    *aggregate_routes("book-collections", collects=True),
    *aggregate_routes("books"),
    (
        f"{TENANT}/books/{{aggregate_id}}/transitions",
        "post",
        REPLACE,
    ),  # the one class under a workflow
    (f"{TENANT}/books/{{aggregate_id}}/transitions", "get", LIST),
    # under an assignable workflow (the toy's review since react-layer DD-9): the assignees and their history
    (f"{TENANT}/books/{{aggregate_id}}/assignees", "put", REPLACE),
    # the caller takes or drops itself: no body and no version to send
    (f"{TENANT}/books/{{aggregate_id}}/assignees/self", "post", SELF_CHANGE),
    (f"{TENANT}/books/{{aggregate_id}}/assignees/self", "delete", SELF_CHANGE),
    (f"{TENANT}/books/{{aggregate_id}}/assignments", "get", LIST - {406}),  # JSON only
    (f"{TENANT}/rp-assignable", "get", THREAD),  # the assignable principals: JSON only, a bad query
    # a thread by its target's IRI: the member thread's answers, and a bad or absent `target`
    (f"{TENANT}/rp-comments", "get", THREAD),
    (f"{TENANT}/rp-comments", "post", COMMENT_POSTED | {400}),
    # the toy's second file class (file-routes-per-class D-14), with the file routes of the scans below
    *aggregate_routes("catalogue-files", written=False),
    (f"{TENANT}/catalogue-files", "post", {201, 401, 403, 404, 406, 409, 413, 415, 422, 503}),
    (f"{TENANT}/catalogue-files/{{aggregate_id}}", "delete", {204, 401, 403, 404, 409, 428, 503}),
    (
        f"{TENANT}/catalogue-files/{{aggregate_id}}",
        "put",
        {200, 401, 403, 404, 406, 409, 413, 415, 422, 428, 503},
    ),
    (f"{TENANT}/catalogue-files/{{aggregate_id}}/content", "get", {200, 401, 403, 404, 503}),
    (
        f"{TENANT}/catalogue-files/{{aggregate_id}}/content",
        "put",
        {200, 401, 403, 404, 406, 409, 413, 415, 422, 428, 503},
    ),
    *aggregate_routes("displays"),
    *aggregate_routes("loans"),
    *aggregate_routes("magazines"),
    *aggregate_routes("pamphlets"),
    *aggregate_routes("reviews"),
    *aggregate_routes("scans", written=False),
    # the file routes of a StoredFile class (split-the-api-kit D-7): an upload, its content and its delete
    (f"{TENANT}/scans", "post", {201, 401, 403, 404, 406, 409, 413, 415, 422, 503}),
    (f"{TENANT}/scans/{{aggregate_id}}", "delete", {204, 401, 403, 404, 409, 428, 503}),
    # the document change (file-routes-per-class D-4): the member's `put`, answered as a replace is
    (
        f"{TENANT}/scans/{{aggregate_id}}",
        "put",
        {200, 401, 403, 404, 406, 409, 413, 415, 422, 428, 503},
    ),
    (f"{TENANT}/scans/{{aggregate_id}}/content", "get", {200, 401, 403, 404, 503}),
    (
        f"{TENANT}/scans/{{aggregate_id}}/content",
        "put",
        {200, 401, 403, 404, 406, 409, 413, 415, 422, 428, 503},
    ),
    # the tenant dump and the restore (D-8)
    (f"{TENANT}/dump", "get", {200, 401, 403, 404, 409, 503}),
    ("/libraries/restore", "post", {201, 401, 403, 413, 422, 503}),
    *aggregate_routes("shelves", collects=True),
    *aggregate_routes("study-shelves", collects=True),
    *aggregate_routes("terms"),
    (f"{TENANT}/book-collections/{{aggregate_id}}/members", "get", LIST),
    (f"{TENANT}/shelves/{{aggregate_id}}/members", "get", LIST),
    (f"{TENANT}/study-shelves/{{aggregate_id}}/members", "get", LIST),
]
IDS = [f"{method.upper()} {path}" for path, method, _ in ROUTES]
# The aggregates ROUTES declares with ``written=False``: listed (``get``) but with no ``post``.
UNWRITTEN = {
    path.rsplit("/", 1)[-1]
    for path, method, _ in ROUTES
    if method == "get" and path.startswith(f"{TENANT}/") and path.count("/") == 3
} - {path.rsplit("/", 1)[-1] for path, method, _ in ROUTES if method == "post"}


@pytest.fixture(scope="module")
def toy() -> ToyService:
    return ToyService()


@pytest.fixture(scope="module")
def document(toy: ToyService) -> dict[str, Any]:
    return toy.app.openapi()


def resolved(document: dict, parameter: dict) -> dict:
    """The parameter a ``$ref`` of ``#/components/parameters/`` names, or ``parameter`` itself."""
    ref = parameter.get("$ref")
    return document["components"]["parameters"][ref.rsplit("/", 1)[-1]] if ref else parameter


def operation(document: dict, path: str, method: str) -> dict:
    """The operation at ``path``, its parameters resolved: a shared parameter is read as an inline one."""
    op = document["paths"][path][method]
    if "parameters" not in op:
        return op
    return {**op, "parameters": [resolved(document, p) for p in op["parameters"]]}


def statuses(op: dict) -> set[int]:
    return {int(status) for status in op["responses"] if status.isdigit()}


def schema_of(media: dict) -> dict:
    return media["schema"]


@pytest.mark.spec("rp-service-api", "The contract is published", confidence="medium")
def test_the_events_route_answers_text_event_stream(document) -> None:  # TC-45
    ok = operation(document, f"{TENANT}/rp-events", "get")["responses"]["200"]
    assert list(ok["content"]) == ["text/event-stream"], (
        "the events route streams server-sent events"
    )


@pytest.mark.spec("rp-service-api", "The contract is published", confidence="medium")
def test_the_events_route_documents_each_event_as_event_data_id_and_retry(document) -> None:
    ok = operation(document, f"{TENANT}/rp-events", "get")["responses"]["200"]
    event = schema_of(ok["content"]["text/event-stream"])
    assert event["type"] == "object"
    assert set(event["properties"]) == {"event", "data", "id", "retry"}
    assert sorted(event["required"]) == ["data", "event"], "id and retry are optional"


def test_the_document_is_openapi_3_1_and_valid(document) -> None:
    assert document["openapi"].startswith("3.1"), document["openapi"]
    validate(document)


@pytest.mark.spec("rp-service-api", "The contract is published", "the document lists the routes")
@pytest.mark.spec(
    "rp-service-api",
    "The generic delete takes the marked dependents along",
    "the 413 of a swept delete is documented",
)
@pytest.mark.parametrize(("path", "method", "expected"), ROUTES, ids=IDS)
def test_every_route_is_listed_with_its_success_and_problem_responses(
    document, path, method, expected
) -> None:
    assert statuses(operation(document, path, method)) == expected, (
        "each route lists the statuses its table row expects"
    )


@pytest.mark.spec("rp-service-api", "The contract is published", "the document lists the routes")
def test_no_route_of_the_service_is_left_out_of_the_table(document) -> None:
    served = {
        (path, method)
        for path, operations in document["paths"].items()
        for method in operations
        if path not in {"/context.jsonld", "/shapes.ttl", "/workflows.json"}
    }
    assert served == {(path, method) for path, method, _ in ROUTES}, (
        "the table lists every route the service serves"
    )


@pytest.mark.spec("rp-discussion", confidence="medium")
def test_the_service_has_no_route_for_comments(document) -> None:
    """TC-48: the toolkit writes and reads them; a generic GET would leak their audience (PD-11).

    The one route that names the family is the thread by its target's IRI, which checks the target.
    """
    assert not [
        path
        for path in document["paths"]
        if "rp-comments" in path and path != f"{TENANT}/rp-comments"
    ], "no comments route is published"


@pytest.mark.spec("rp-service-api", "The contract is published", "the document lists the routes")
@pytest.mark.parametrize(("path", "method", "expected"), ROUTES, ids=IDS)
def test_a_problem_response_is_an_rfc_9457_problem_with_the_fixed_title(
    document, path, method, expected
) -> None:
    op = operation(document, path, method)
    # two kinds share 409: the description of a status names the titles of its kinds the route has
    for status in expected - SUCCESS:
        response = op["responses"][str(status)]
        refusing = (method, status) == ("post", 409) and path == f"{TENANT}/rp-transactions"
        refusing |= (method, status) == ("delete", 409) and path in {
            f"{TENANT}/authors/{{aggregate_id}}",
            f"{TENANT}/audit-findings/{{aggregate_id}}",
            f"{TENANT}/auditors/{{aggregate_id}}",
            # a cascade may be refused for a member that is referred to (PD-8)
            f"{TENANT}/shelves/{{aggregate_id}}",
            f"{TENANT}/study-shelves/{{aggregate_id}}",
            f"{TENANT}/book-collections/{{aggregate_id}}",
        }
        schema = (
            "InUseProblem" if refusing else "Problem"
        )  # a refusing class's 409 may say who refers
        answered = {"$ref": f"{COMPONENT}{schema}"}
        if "rp-prefixes" in path and method in {"post", "put"} and status in {409, 422}:
            # the statuses of the two prefix kinds also answer a PrefixProblem (D-5)
            answered = {"anyOf": [answered, {"$ref": f"{COMPONENT}PrefixProblem"}]}
        assert schema_of(response["content"][PROBLEM_JSON]) == answered, f"{status} is a {schema}"
        titles = [k.title for k in KINDS if k.status == status]
        assert any(title in response["description"] for title in titles), (
            f"{status} carries the problem's title"
        )


@pytest.mark.spec("rp-service-api", "A key clash is a problem of its own type")
@pytest.mark.parametrize(
    ("path", "method"), [(f"{TENANT}/books", "post"), (f"{TENANT}/books/{{aggregate_id}}", "put")]
)
def test_a_write_that_a_unique_key_can_refuse_lists_the_key_conflict(
    document, path, method
) -> None:  # TC-33
    description = operation(document, path, method)["responses"]["409"]["description"]
    assert KEY_CONFLICT.title in description, "the key conflict is listed"
    if method == "put":
        assert VERSION_CONFLICT.title in description, "beside the version conflict"


@pytest.mark.spec("rp-service-api", "A whole's delete removes its dependent parts")
@pytest.mark.parametrize(
    ("rp_path", "method", "status", "listed"),
    [
        ("audit-results", "post", 404, True),
        ("audit-results", "put", 404, True),
        ("audit-findings", "post", 404, True),
        ("audit-findings", "put", 404, True),
        ("audits", "delete", 413, True),
        ("audit-results", "delete", 413, True),  # a part with parts of its own is a whole too
        ("audit-findings", "delete", 413, False),  # nothing depends on a finding
        ("books", "delete", 413, False),
        ("authors", "delete", 413, False),
    ],
)
def test_a_dependent_class_lists_404_on_its_writes_and_a_whole_413_on_its_delete(
    document, rp_path, method, status, listed
) -> None:  # dependent-aggregates PD-18
    path = f"{TENANT}/{rp_path}" + ("" if method == "post" else "/{aggregate_id}")
    assert (str(status) in operation(document, path, method)["responses"]) is listed, (
        f"{method.upper()} {rp_path}: {status} listed is {listed}"
    )


@pytest.mark.spec("rp-service-api", "The contract is published", confidence="medium")
def test_fastapis_own_validation_error_is_not_published(document) -> None:
    assert "HTTPValidationError" not in document["components"]["schemas"], (
        "FastAPI's own validation error is not published"
    )
    assert "ValidationError" not in document["components"]["schemas"], (
        "FastAPI's own validation detail is not published"
    )


@pytest.mark.parametrize("rp_path", ["books", "scans", "shelves"])
def test_a_listing_takes_a_parameter_per_slot_of_the_type_and_the_paging_ones(
    toy, document, rp_path
) -> None:
    cls = toy.kit.documents.aggregates[rp_path]
    op = operation(document, f"{TENANT}/{rp_path}", "get")
    queries = {p["name"] for p in op["parameters"] if p["in"] == "query" and "." not in p["name"]}
    slots = listable_slots(toy.kit.view, cls)
    contains = {f"{name}~" for name, slot in slots.items() if holds_text(toy.kit.view, slot)}
    paging = {"limit", "offset", "sort", "absent", "id", "fields", "cursor"}
    membership = {HELD_BY, NOT_HELD_BY, DEEP}
    text_match = {"q", "q_in"} if contains else set()
    assert queries == {*slots, *contains, *paging, *membership, *text_match}, (
        "a listing takes a parameter per slot, a contains one per text slot, the paging ones, absent, id, fields and cursor, "
        "and the membership ones (held_by, not_held_by, deep) while a served class is a reference collection"
    )


def test_a_listing_declares_the_path_filters_through_a_reference_to_a_root(toy, document) -> None:
    """#1059: ``scan_of`` points at a book, so a scan listing takes the book's filters through it."""
    op = operation(document, f"{TENANT}/scans", "get")
    params = {p["name"]: p for p in op["parameters"] if p["in"] == "query"}
    book = listable_slots(toy.kit.view, toy.kit.documents.aggregates["books"])
    text = next(n for n, s in book.items() if holds_text(toy.kit.view, s))
    own = operation(document, f"{TENANT}/books", "get")["parameters"]
    assert (
        params[f"scan_of.{text}"]["schema"] == next(p for p in own if p["name"] == text)["schema"]
    ), "an equality path filter is typed as the target slot's own filter"
    assert params[f"scan_of.{text}~"]["schema"] == {"type": "string", "minLength": 1}
    assert not [n for n in params if n.count(".") > 3], "a path holds up to three references"
    assert "scan_of.nowhere" not in params, "a path the route refuses is not declared"


@pytest.mark.spec(
    "rp-service-api",
    "The contract shows summaries, cursors, the stream and the lookup",
    "the books listing in the document",
    confidence="medium",
)
def test_a_listing_takes_a_repeatable_id_parameter_of_iris(document) -> None:  # D-9
    id_ = document["components"]["parameters"]["id"]
    assert id_["name"] == "id", "the component is the id parameter"
    assert id_["schema"]["type"] == "array", "id may be repeated"
    assert id_["schema"]["items"] == {"type": "string", "format": "iri"}, "each value is an IRI"
    assert id_["schema"]["maxItems"] == 50, "at most fifty values"
    assert id_["required"] is False, "id is optional"
    assert id_["explode"] is True, "each value is its own id="


@pytest.mark.spec(
    "rp-service-api",
    "The contract shows summaries, cursors, the stream and the lookup",
    confidence="medium",
)
def test_a_listing_takes_a_comma_separated_fields_parameter(document) -> None:  # D-8
    fields = document["components"]["parameters"]["fields"]
    assert (fields["name"], fields["in"], fields["required"]) == ("fields", "query", False), (
        "fields is an optional query parameter"
    )
    assert fields["schema"] == {"type": "array", "items": {"type": "string"}}, "a list of names"
    assert (fields["style"], fields["explode"]) == ("form", False), "sent as fields=a,b"


@pytest.mark.spec(
    "rp-service-api",
    "The contract shows summaries, cursors, the stream and the lookup",
    confidence="medium",
)
def test_a_listing_takes_an_opaque_cursor_parameter_of_text(document) -> None:  # D-11, D-30
    cursor = document["components"]["parameters"]["cursor"]
    assert (cursor["name"], cursor["in"], cursor["required"]) == ("cursor", "query", False), (
        "cursor is an optional query parameter"
    )
    assert cursor["schema"] == {"type": "string"}, (
        "an opaque text, as a page's next_cursor gives it"
    )
    assert "summary listing" not in cursor["description"], (
        "any aggregate listing takes it, summary or full body (DD-11)"
    )


@pytest.mark.spec(
    "rp-service-api",
    "The contract shows summaries, cursors, the stream and the lookup",
    "the lookup in the document",
)
def test_the_lookup_takes_text_type_and_limit_and_answers_items_as_json_only(
    document,
) -> None:  # the lookup in the document; D-14
    lookup = operation(document, f"{TENANT}/rp-lookup", "get")
    queries = {p["name"]: p for p in lookup["parameters"] if p["in"] == "query"}
    assert set(queries) == {"text", "type", "limit"}, "the lookup takes text, type and limit"
    assert queries["text"]["required"] is True, "the text is required"
    assert (queries["text"]["schema"]["minLength"], queries["text"]["schema"]["maxLength"]) == (
        1,
        200,
    ), "the text is 1 to 200 characters"
    assert queries["type"]["schema"]["type"] == "array", "the type may be repeated"
    limit = queries["limit"]["schema"]
    assert (limit["minimum"], limit["maximum"], limit["default"]) == (1, 200, 20), "limit 1..200"
    assert list(lookup["responses"]["200"]["content"]) == [JSON], "the lookup answers JSON only"
    page = document["components"]["schemas"]["LookupPage"]
    assert page["properties"]["items"]["items"] == {"$ref": f"{COMPONENT}LookupItem"}, (
        "the page holds items"
    )
    assert set(document["components"]["schemas"]["LookupItem"]["properties"]) == {
        "iri",
        "type",
        "rp_path",
        "id",
        "label",
    }, "an item holds its identity, its type, its path and its label"


@pytest.mark.spec("rp-service-api", "The router serves a search across types")
def test_the_search_takes_text_type_lang_limit_and_offset_and_answers_a_search_page_as_json_only(
    document,
) -> None:  # TC-2.1-8
    search = operation(document, f"{TENANT}/rp-search", "get")
    queries = {p["name"]: p for p in search["parameters"] if p["in"] == "query"}
    assert set(queries) == {"text", "type", "lang", "limit", "offset"}, "the five parameters"
    assert queries["text"]["required"] is True, "the text is required"
    assert (queries["text"]["schema"]["minLength"], queries["text"]["schema"]["maxLength"]) == (
        1,
        200,
    ), "the text is 1 to 200 characters"
    assert queries["type"]["schema"]["type"] == "array", "the type may be repeated"
    assert queries["lang"]["schema"]["type"] == "string", "the language is a tag"
    limit, offset = queries["limit"]["schema"], queries["offset"]["schema"]
    assert (limit["minimum"], limit["maximum"], limit["default"]) == (1, 200, 20), "limit 1..200"
    assert (offset["minimum"], offset["default"]) == (0, 0), "offset from 0"
    assert list(search["responses"]["200"]["content"]) == [JSON], "the search answers JSON only"
    assert search["responses"]["200"]["content"][JSON]["schema"] == {
        "$ref": f"{COMPONENT}SearchPage"
    }, "the page is a SearchPage"
    assert "total" not in document["components"]["schemas"]["SearchPage"]["properties"], "no total"


@pytest.mark.spec(
    "rp-service-api",
    "The contract shows summaries, cursors, the stream and the lookup",
    confidence="medium",
)
@pytest.mark.parametrize("rp_path", ["books", "shelves", "magazines"])
def test_every_aggregate_listing_refers_to_the_shared_id_fields_and_cursor_parameters(
    document, rp_path
) -> None:  # D-30, RISK-6
    refs = [
        p["$ref"]
        for p in document["paths"][f"{TENANT}/{rp_path}"]["get"]["parameters"]
        if "$ref" in p
    ]
    assert sorted(refs) == [
        f"#/components/parameters/{name}" for name in ("cursor", "fields", "id")
    ], "the listing points at the one definition of id, fields and cursor, and holds no copy"


@pytest.mark.spec(
    "rp-service-api",
    "The contract shows summaries, cursors, the stream and the lookup",
    confidence="medium",
)
def test_a_listing_answers_a_summary_page_by_a_schema_of_the_class(document) -> None:  # D-8, RISK-6
    summary = document["components"]["schemas"]["BookSummary"]
    assert summary["required"] == ["iri", "type", "rp_path", "id"], "the keys every item holds"
    names = set(summary["properties"])
    assert {"iri", "type", "rp_path", "id", "label", "genre", "authors", "isbn"} <= names, (
        "the identity, the label and each slot the listing can show"
    )
    assert not {"chapters", "creator"} & names, "no owned part, no bookkeeping slot"
    assert "/properties/" not in json.dumps(summary), "no pointer into a property"
    assert "theme" in document["components"]["schemas"]["MagazineSummary"]["properties"], (
        "a route's summary schema shows the slots of its family"
    )


@pytest.mark.spec("rp-service-api", "A listing filters through references")
@pytest.mark.parametrize(
    ("path", "method", "expected"),
    [
        (f"{TENANT}/books", "get", True),
        (f"{TENANT}/scans", "get", True),
        (f"{TENANT}/shelves", "get", True),
        (f"{TENANT}/books", "post", False),
        (f"{TENANT}/books/{{aggregate_id}}", "get", False),
        (TENANT, "get", False),
    ],
)
def test_an_aggregate_listing_describes_its_path_filters_and_no_other_operation_does(
    document, path, method, expected
) -> None:  # DEC-7, D-6
    description = operation(document, path, method).get("description", "")
    assert (PATH_FILTER_DESCRIPTION in description) is expected, (
        "only an aggregate listing carries the description of the path filters"
    )


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot")
def test_a_listing_takes_a_repeatable_absent_parameter_naming_a_listable_slot(
    toy, document
) -> None:  # D-3
    cls = toy.kit.documents.aggregates["books"]
    op = operation(document, f"{TENANT}/books", "get")
    absent = next(p for p in op["parameters"] if p["name"] == "absent")
    schema = absent["schema"]
    assert schema["type"] == "array", "absent may be repeated"
    assert schema["items"]["enum"] == sorted(listable_slots(toy.kit.view, cls)), (
        "the enum is the listable slot names"
    )
    assert absent["required"] is False, "absent is optional"


@pytest.mark.spec(
    "rp-service-api",
    "Listings filter by a case-insensitive substring",
    "the contract shows a contains parameter per string slot",
)
def test_a_listing_takes_a_contains_parameter_per_text_slot_right_after_its_equality_one(
    document,
) -> None:  # TC-10
    op = operation(document, f"{TENANT}/books", "get")
    names = [p["name"] for p in op["parameters"] if p["in"] == "query"]
    params = {p["name"]: p for p in op["parameters"] if p["in"] == "query"}
    for text in ("label", "description", "isbn", "authors"):
        assert names.index(f"{text}~") == names.index(text) + 1, (
            f"{text}~ is placed right after {text}"
        )
        assert params[f"{text}~"]["schema"] == {"type": "string", "minLength": 1}, (
            f"{text}~ is a non-empty string"
        )
        assert params[f"{text}~"]["description"] == (
            f"Only the books whose {text} contains this text, ignoring case. "
            "May be repeated: each must hold."
        ), f"{text}~ says what it does"
    assert not {"published~", "genre~", "shelf~"} & set(names), "a non-text slot has no contains"


@pytest.mark.spec(
    "rp-service-api",
    "A listing matches a text in any of several string slots",
    "the OpenAPI document offers the filter",
)
@pytest.mark.parametrize("rp_path", ["books", "scans", "shelves"])
def test_a_listing_offers_q_and_q_in_exactly_when_it_has_a_contains_parameter(
    document, rp_path
) -> None:  # D-7
    op = operation(document, f"{TENANT}/{rp_path}", "get")
    params = {p["name"]: p for p in op["parameters"] if p["in"] == "query"}
    slots = sorted(name[:-1] for name in params if name.endswith("~") and "." not in name)
    if not slots:
        assert not {"q", "q_in"} & set(params), "a class with no text slot offers neither"
        return
    assert params["q"]["schema"] == {"type": "string", "minLength": 1}, "q is a non-empty string"
    q_in = params["q_in"]
    assert q_in["schema"] == {
        "type": "array",
        "items": {"type": "string", "enum": slots},
        "minItems": 1,
    }, "q_in is a list of the text slots"
    assert (q_in["style"], q_in["explode"]) == ("form", True), "sent as q_in=a&q_in=b"


@pytest.mark.spec(
    "rp-service-api", "Listing filters type their values inline", "a multivalued slot's filter"
)
def test_the_filters_of_a_book_are_typed_by_the_schema(document) -> None:
    op = operation(document, f"{TENANT}/books", "get")
    params = {
        p["name"]: p
        for p in op["parameters"]
        if p["in"] == "query" and p["name"] not in LISTING_PARAMETERS
    }
    assert params["genre"]["schema"] == {"type": "array", "items": {"$ref": f"{COMPONENT}Genre"}}, (
        "an enum filter is repeatable, each value pointing at the enum component"
    )
    assert params["authors"]["schema"] == {"type": "array", "items": {"type": "string"}}, (
        "a list-valued filter is repeatable, each value a string"
    )
    limit = params["limit"]["schema"]
    assert limit["type"] == "integer", "the limit parameter is an integer"
    assert limit["maximum"] == 200, "the limit parameter is capped at 200"
    assert properties(document, "ListRequest")["limit"]["maximum"] == 200, "the bounds of PD-15"
    assert "-label" in params["sort"]["schema"]["enum"], "descending is the name with a minus sign"
    assert not {"creator", "chapters", "id"} & set(params), (
        "bookkeeping, parts and the id are not filters"
    )


@pytest.mark.spec("rp-service-api", "A listing filter takes any of several values of one slot")
@pytest.mark.parametrize("name", ["label", "genre", "authors"])
def test_an_equality_filter_is_repeatable_and_says_any_of_its_values_matches(
    document, name: str
) -> None:  # TC-3
    op = operation(document, f"{TENANT}/books", "get")
    parameter = next(p for p in op["parameters"] if p["name"] == name)
    assert parameter["schema"]["type"] == "array", f"{name} is an array of values"
    assert (parameter["style"], parameter["explode"]) == ("form", True), "each value its own name="
    assert (
        "May be repeated: an aggregate holding any of the values matches."
        in (parameter["description"])
    ), "the description says any of"
    assert "all the values must be present" not in parameter["description"], "no longer all"


@pytest.mark.spec(
    "rp-service-api", "A listing sorts by an aggregate's creation and modification times"
)
def test_the_listing_offers_the_four_stamp_sort_keys_and_the_summary_shows_two_date_times(
    document,
) -> None:  # TC-6, TC-7
    op = operation(document, f"{TENANT}/books", "get")
    sort = next(p for p in op["parameters"] if p["name"] == "sort")
    assert {"created", "-created", "modified", "-modified"} <= set(sort["schema"]["enum"]), (
        "the sort enum offers the stamps"
    )
    item = document["components"]["schemas"]["BookSummary"]
    for stamp in ("created", "modified"):
        assert item["properties"][stamp] == {"type": "string", "format": "date-time"}, (
            f"the summary item may show {stamp}"
        )
        assert stamp not in item["required"], f"{stamp} is optional"
    assert not {"created", "modified"} & set(properties(document, "Book")), (
        "a full document carries none"
    )


CURIE_NOTE = "A compact IRI with one of the schema's prefixes is read as the full IRI."


@pytest.mark.spec(
    "rp-service-api",
    "A listing filter reads a compact IRI as a body does",
    "the filter's documentation",
)
@pytest.mark.parametrize(
    ("name", "says"),
    [
        ("workflow_status", True),  # a uri slot
        ("sequel_of", True),  # a reference
        ("label", False),  # a string
        ("genre", False),  # an enum
    ],
)
def test_an_equality_filter_on_an_iri_says_a_compact_iri_is_read_in_full(
    document, name: str, says: bool
) -> None:  # TC-5
    op = operation(document, f"{TENANT}/books", "get")
    params = {p["name"]: p for p in op["parameters"] if p["in"] == "query"}
    assert (CURIE_NOTE in params[name]["description"]) is says, (
        f"the {name} filter's description {'carries' if says else 'omits'} the compact IRI note"
    )


@pytest.mark.spec(
    "rp-service-api", "Listing filters type their values inline", "a multivalued slot's filter"
)
def test_no_parameter_points_into_a_property(document) -> None:
    pointing = [
        (path, p["name"])
        for path, methods in document["paths"].items()
        for op in methods.values()
        for p in (resolved(document, p) for p in op.get("parameters", []))
        if "/properties/" in json.dumps(p["schema"])
    ]
    assert pointing == [], "no parameter points into a property"


def test_a_listing_answers_a_page_of_the_type(document) -> None:
    ok = operation(document, f"{TENANT}/books", "get")["responses"]["200"]["content"]
    body_page, summary_page = schema_of(ok[JSON])["anyOf"]
    assert body_page == {
        "allOf": [{"$ref": f"{COMPONENT}PagePosition"}],
        "properties": {"items": {"items": {"$ref": f"{COMPONENT}Book"}, "type": "array"}},
    }, "the full-body page: the page position plus the items of the listed type (DD-8)"
    assert summary_page == {"$ref": f"{COMPONENT}BookSummaryPage"}, "or the summary page"
    summary_properties = document["components"]["schemas"]["BookSummaryPage"]["properties"]
    assert summary_properties["items"] == {
        "items": {"$ref": f"{COMPONENT}BookSummary"},
        "type": "array",
    }, "the summary page is its own component, its items the class's summary"
    assert summary_properties["next_cursor"]["type"] == "string", "and it names its next_cursor"
    position = document["components"]["schemas"]["PagePosition"]["properties"]
    assert position["next_cursor"]["type"] == "string", (
        "the full-body page carries next_cursor through its page position (DD-11)"
    )
    assert JSON_LD in ok, "and the same page as JSON-LD"
    assert TURTLE not in ok, "never Turtle"
    assert schema_of(ok[NDJSON]) == {"$ref": f"{COMPONENT}BookSummary"}, (
        "the stream answers one summary of the class to a line"
    )


@pytest.mark.spec(
    "rp-service-api",
    "The contract shows summaries, cursors, the stream and the lookup",
    confidence="medium",
)
@pytest.mark.parametrize(
    "path", [TENANTS, f"{TENANT}/shelves/{{aggregate_id}}/members"], ids=["tenants", "members"]
)
def test_the_tenant_listing_and_the_members_route_document_no_ndjson_answer(
    document, path: str
) -> None:  # D-13
    ok = operation(document, path, "get")["responses"]["200"]["content"]
    assert NDJSON not in ok, "only an aggregate listing streams"


MEMBERS_PATHS = [
    pytest.param(f"{TENANT}/shelves/{{aggregate_id}}/members", True, id="shelves"),
    pytest.param(
        f"{TENANT}/book-collections/{{aggregate_id}}/members", True, id="book-collections"
    ),
    pytest.param(f"{TENANT}/books/{{aggregate_id}}/members", False, id="books"),
]


@pytest.mark.spec(
    "rp-service-api",
    "The router serves a collection's members",
    "the contract shows the route for each collection class",
)
@pytest.mark.parametrize(("path", "served"), MEMBERS_PATHS)
def test_the_contract_shows_the_members_route_for_each_collection_class_only(
    document, path, served
) -> None:  # PD-7
    assert (path in document["paths"]) is served, (
        "the route is in the contract of a collection class only"
    )


@pytest.mark.spec(
    "rp-service-api",
    "The router serves a collection's members",
    "the contract shows the route for each collection class",
)
@pytest.mark.parametrize("path", [p.values[0] for p in MEMBERS_PATHS if p.values[1]])
def test_the_members_operation_takes_deep_and_the_paging_and_answers_a_member_page(
    document, path
) -> None:
    op = operation(document, path, "get")
    params = {p["name"]: p for p in op["parameters"] if p["in"] == "query"}
    assert set(params) == {"deep", "limit", "offset"}, "only deep and the paging"
    assert params["deep"]["schema"] == {"type": "boolean"}, "deep is a boolean"
    assert params["deep"]["required"] is False, "deep is optional"
    ok = op["responses"]["200"]["content"]
    page = schema_of(ok[JSON])
    assert page["allOf"] == [{"$ref": f"{COMPONENT}MemberPage"}], "the answer is a member page"
    assert page["properties"]["items"]["items"] == {
        "type": "object",
        "properties": {"id": {"type": "string"}},
        "required": ["id"],
    }, "its items are documents with an id"
    assert JSON_LD in ok, "and the same page as JSON-LD"
    assert TURTLE not in ok, "never Turtle"
    assert op["tags"] == [path.split("/")[3]], "tagged with the path of the class"


@pytest.mark.spec(
    "rp-service-api",
    "The router serves a collection's members",
    "the contract shows the route for each collection class",
)
def test_a_member_page_pages_by_offset_and_carries_no_cursor(document) -> None:  # #989
    member_page = document["components"]["schemas"]["MemberPage"]
    assert "next_cursor" not in member_page["properties"], "the members route never sets one"
    assert {"items", "offset", "limit", "total", "hidden_count"} <= set(member_page["properties"])


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's referrers")
@pytest.mark.parametrize("rp_path", ["books", "scans", "shelves", "book-collections"])
def test_the_contract_shows_the_referrers_route_of_every_aggregate_class(
    document, rp_path
) -> None:  # PD-8
    op = operation(document, f"{TENANT}/{rp_path}/{{aggregate_id}}/referrers", "get")
    params = {p["name"] for p in op["parameters"] if p["in"] == "query"}
    assert params == {"limit", "offset", "with"}, "the paging and with"
    with_param = next(p for p in op["parameters"] if p["name"] == "with")
    assert with_param["schema"]["enum"] == ["label"], "with takes label only"  # T4
    page = schema_of(op["responses"]["200"]["content"][JSON])
    assert page == {"$ref": f"{COMPONENT}ReferrerPage"}, "the answer is a referrer page"


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's referrers")
def test_no_other_operation_takes_with(document) -> None:  # T4
    holders = {
        path
        for path, item in document["paths"].items()
        for op in item.values()
        if any(resolved(document, p)["name"] == "with" for p in op.get("parameters", []))
    }
    assert {p.rsplit("/", 2)[-1] for p in holders} == {"referrers"}, "only the referrers routes"


@pytest.mark.spec(
    "rp-service-api",
    "The router serves the collections that hold an aggregate",
    "the contract shows the route for each served class",
)
@pytest.mark.parametrize("rp_path", ["books", "scans", "shelves", "book-collections"])
def test_the_contract_shows_the_collections_route_of_every_aggregate_class(
    document, rp_path
) -> None:  # T3
    op = operation(document, f"{TENANT}/{rp_path}/{{aggregate_id}}/collections", "get")
    params = {p["name"] for p in op["parameters"] if p["in"] == "query"}
    assert params == {"limit", "offset"}, "only the paging"
    page = schema_of(op["responses"]["200"]["content"][JSON])
    assert page == {"$ref": f"{COMPONENT}CollectionPage"}, "the answer is a collection page"
    assert op["summary"].startswith("List the collections that hold a "), "the summary"


@pytest.mark.spec("rp-service-api", "The router moves an aggregate along its workflow")
def test_the_move_operation_takes_a_transition_request_and_answers_the_book(document) -> None:  # T3
    op = operation(document, f"{TENANT}/books/{{aggregate_id}}/transitions", "post")
    assert op["summary"] == "Move a Book along its workflow", "the summary names the class"
    assert list(op["requestBody"]["content"]) == [JSON], "the body is JSON only"
    assert schema_of(op["requestBody"]["content"][JSON]) == {
        "$ref": f"{COMPONENT}TransitionRequest"
    }, "the body is a transition request"
    assert set(op["responses"]["200"]["content"]) == set(REPRESENTATIONS), (
        "the answer is the document, in every representation a read gives"
    )
    assert [p["required"] for p in op["parameters"] if p["name"] == "If-Match"] == [True], (
        "a move requires its expected version"
    )
    assert "TransitionRequest" in document["components"]["schemas"], "the body is a component"


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves")
def test_the_history_operation_pages_the_transition_records_of_a_book_only(document) -> None:  # T3
    op = operation(document, f"{TENANT}/books/{{aggregate_id}}/transitions", "get")
    assert op["summary"] == "The moves of a Book", "the summary names the class"
    params = {p["name"] for p in op["parameters"] if p["in"] == "query"}
    assert params == {"limit", "offset"}, "only the paging"
    assert list(op["responses"]["200"]["content"]) == [JSON], "the answer is JSON only"
    page = schema_of(op["responses"]["200"]["content"][JSON])
    assert page == {"$ref": f"{COMPONENT}TransitionPage"}, "the answer is a transition page"
    assert "TransitionPage" in document["components"]["schemas"], "the page is a component"
    others = [
        path
        for path in document["paths"]
        if path.endswith("/transitions") and path != f"{TENANT}/books/{{aggregate_id}}/transitions"
    ]
    assert others == [], "no other class has a history or a move (no class under no workflow)"


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's thread")
def test_the_thread_operations_name_their_bodies_and_answers(document) -> None:  # D-7, D-8
    path = f"{TENANT}/books/{{aggregate_id}}/comments"
    listing, posting = operation(document, path, "get"), operation(document, path, "post")
    assert {p["name"] for p in listing["parameters"] if p["in"] == "query"} == {
        "limit",
        "offset",
    }, "the listing takes only the paging"
    assert schema_of(listing["responses"]["200"]["content"][JSON]) == {
        "$ref": f"{COMPONENT}ThreadPage"
    }, "the answer is a thread page"
    assert schema_of(posting["requestBody"]["content"][JSON]) == {
        "$ref": f"{COMPONENT}CommentRequest"
    }, "the body is a comment request"
    created = posting["responses"]["201"]
    assert schema_of(created["content"][JSON]) == {"$ref": f"{COMPONENT}Comment"}, "the comment"
    assert "Location" in created["headers"], "the thread is named in Location"
    assert {"ThreadPage", "CommentRequest", "Comment"} <= set(document["components"]["schemas"]), (
        "the bodies are components"
    )


@pytest.mark.spec("rp-service-api", "A collection is deleted with its members on request")
@pytest.mark.parametrize(
    ("rp_path", "cascades"),
    [("shelves", True), ("book-collections", True), ("books", False)],
)
def test_the_delete_of_a_collection_class_only_takes_the_cascade_parameter(
    document, rp_path, cascades
) -> None:  # PD-8
    op = operation(document, f"{TENANT}/{rp_path}/{{aggregate_id}}", "delete")
    params = {p["name"]: p for p in op["parameters"] if p["in"] == "query"}
    assert ("cascade" in params) is cascades, "cascade is taken by a collection class only"
    if cascades:
        assert params["cascade"]["schema"] == {"type": "string", "enum": ["members"]}, (
            "cascade takes members"
        )
        assert params["cascade"]["required"] is False, "cascade is optional"
    assert ("400" in op["responses"]) is cascades, "a bad cascade is a 400 on a collection only"


@pytest.mark.spec(
    "rp-service-api",
    "The router serves a collection's members",
    "the contract shows the route for each collection class",
    confidence="medium",
    part=True,
)
def test_member_page_is_a_component_of_a_schema_with_collection_classes(document) -> None:
    assert "MemberPage" in document["components"]["schemas"], "the toy library has collections"


@pytest.fixture(scope="module")
def plain_schema(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The toy library's schema without its collection classes (no ``ReferenceCollection`` anywhere)."""
    root = tmp_path_factory.mktemp("plain")  # a copy: the fixture is never edited
    project = root / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    books = books.replace("  - rdf_persistence/model/rp_collections\n", "")
    books = books.replace(", ReferenceCollection]", "]")
    start, end = books.index("  BookCollection:\n"), books.index("  Display:\n")
    (project / "books.yaml").write_text(books[:start] + books[end:])
    return project / "library.yaml"


@pytest.mark.spec("rp-service-api", "The router serves a collection's members", confidence="medium")
def test_member_page_is_no_component_of_a_schema_without_collection_classes(plain_schema) -> None:
    doc = ToyService(schema=plain_schema).app.openapi()
    assert "MemberPage" not in doc["components"]["schemas"], "no collection class, no member page"
    assert not [p for p in doc["paths"] if p.endswith("/members")], "and no members route"


@pytest.mark.spec(
    "rp-service-api",
    "A listing filters by the collections that hold its aggregates",
    confidence="medium",
)
def test_a_listing_declares_the_membership_filters_when_a_served_class_is_a_collection(
    document, plain_schema
) -> None:
    def declared(doc: dict) -> dict[str, dict]:
        op = operation(doc, f"{TENANT}/books", "get")
        return {p["name"]: p for p in op["parameters"] if p["in"] == "query"}

    held = declared(document)
    for name in ("held_by", "not_held_by"):
        assert held[name]["schema"] == {"type": "string", "format": "iri"}, f"{name} is one IRI"
    assert held["deep"]["schema"] == {"type": "boolean", "default": False}, "deep defaults to false"
    assert all(held[n]["description"] for n in ("held_by", "not_held_by", "deep")), "each is said"
    plain = declared(ToyService(schema=plain_schema).app.openapi())
    assert not {"held_by", "not_held_by", "deep"} & plain.keys(), "no collection, no filter"


def test_the_tenant_listing_answers_a_page_of_tenant_summaries(document) -> None:
    ok = operation(document, TENANTS, "get")["responses"]["200"]["content"][JSON]
    assert schema_of(ok)["properties"]["items"]["items"] == {"$ref": f"{COMPONENT}TenantSummary"}, (
        "the tenant listing answers a page of summaries"
    )


def test_a_book_is_created_and_replaced_with_the_json_or_json_ld_body(document) -> None:
    for method, path in (("post", f"{TENANT}/books"), ("put", f"{TENANT}/books/{{aggregate_id}}")):
        body = operation(document, path, method)["requestBody"]
        assert body["required"], f"{method} needs a body"
        assert schema_of(body["content"][JSON]) == {"$ref": f"{COMPONENT}BookWrite"}, (
            "a book body is declared in JSON, as the write form"
        )
        assert JSON_LD in body["content"], "a book body is declared in JSON-LD"


@pytest.mark.spec(
    "rp-service-api",
    "A create or replace body asks only what the client sends",
    "a class without derived slots",
)
def test_the_bodies_name_the_write_forms_and_the_answers_the_class(document, toy) -> None:  # T10
    books, member = f"{TENANT}/books", f"{TENANT}/books/{{aggregate_id}}"
    answer = operation(document, books, "post")["responses"]["201"]["content"][JSON]
    assert schema_of(answer) == {"$ref": f"{COMPONENT}Book"}, (
        "the answer is the class, not its form"
    )
    assert schema_of(operation(document, member, "get")["responses"]["200"]["content"][JSON]) == {
        "$ref": f"{COMPONENT}Book"
    }, "a read answers the class"
    components = set(document["components"]["schemas"])
    forms = {f"{name}Write" for name in toy.kit.write_set}
    assert "BookWrite" in forms, "a book is in the write set"
    assert forms <= components, "component_roots lists every write form of the write set"
    assert "Book" in components, "and the class stays"


@pytest.mark.spec("rp-service-api", "A create or replace body asks only what the client sends")
@pytest.mark.parametrize(
    ("write_set", "named"),
    [
        (frozenset({"Book"}), "BookWrite"),  # in W: its form
        (frozenset(), "Book"),  # outside W (another folder's schema): its class, no dangling ref
    ],
)
def test_a_kind_outside_the_write_set_keeps_its_class_in_the_bodies(  # T10
    toy, write_set: frozenset[str], named: str
) -> None:
    view = toy.kit.view
    docs = AggregateOpenApi(
        view,
        view.get_class("Book"),
        "books",
        cascades=False,
        wholes=frozenset(),
        write_set=write_set,
    )
    for route in (docs.create(MODIFY_TENANT), docs.replace(MODIFY_IT)):
        assert route.requestBody is not None, "a write has a body"
        media = route.requestBody.content[JSON]
        assert media.schema_ is not None, "the body has a schema"
        assert media.schema_.ref == f"{COMPONENT}{named}", f"the body names {named}"


# -- T11: a route with subclasses lists its family (spec: the OpenAPI lists the family) --

FAMILY = {"anyOf": [{"$ref": f"{COMPONENT}Magazine"}, {"$ref": f"{COMPONENT}SpecialIssue"}]}
WRITE_FAMILY = {
    "anyOf": [{"$ref": f"{COMPONENT}MagazineWrite"}, {"$ref": f"{COMPONENT}SpecialIssueWrite"}]
}


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "the OpenAPI lists the family",
)
def test_the_magazines_bodies_answers_and_items_are_any_of_the_family(document) -> None:
    magazines, member = f"{TENANT}/magazines", f"{TENANT}/magazines/{{aggregate_id}}"
    for method, path in (("post", magazines), ("put", member)):
        body = operation(document, path, method)["requestBody"]["content"]
        assert schema_of(body[JSON]) == WRITE_FAMILY, f"the {method} body is any of the write forms"
    for method, path, status in (
        ("post", magazines, "201"),
        ("get", member, "200"),
        ("put", member, "200"),
    ):
        answer = operation(document, path, method)["responses"][status]["content"]
        assert schema_of(answer[JSON]) == FAMILY, f"the {method} answer is any of the family"
    page = schema_of(operation(document, magazines, "get")["responses"]["200"]["content"][JSON])
    body_page = page["anyOf"][0]
    assert body_page["properties"]["items"]["items"] == FAMILY, "the listing's items are too"
    assert page["anyOf"][1] == {"$ref": f"{COMPONENT}MagazineSummaryPage"}, (
        "or the route's summary page"
    )


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "the OpenAPI create body leaves out a subclass served elsewhere",
)
def test_the_shelves_create_body_leaves_out_the_subclass_served_elsewhere(document) -> None:
    shelves, member = f"{TENANT}/shelves", f"{TENANT}/shelves/{{aggregate_id}}"

    def forms(path: str, method: str) -> list[str]:
        body = operation(document, path, method)["requestBody"]["content"]
        return [form["$ref"].removeprefix(COMPONENT) for form in schema_of(body[JSON])["anyOf"]]

    assert forms(shelves, "post") == ["ShelfWrite", "SpecialShelfWrite"], (
        "the create body holds the members the shelves route serves, not StudyShelf"
    )
    assert forms(member, "put") == ["ShelfWrite", "SpecialShelfWrite", "StudyShelfWrite"], (
        "the replace body is left as it was"
    )
    answer = operation(document, shelves, "post")["responses"]["201"]["content"][JSON]
    assert {"$ref": f"{COMPONENT}StudyShelf"} in schema_of(answer)["anyOf"], (
        "the answers still include StudyShelf"
    )


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "the OpenAPI lists the family",
)
def test_the_magazines_listing_filters_and_sorts_on_the_subclass_slot(document) -> None:
    op = operation(document, f"{TENANT}/magazines", "get")
    params = {p["name"]: p for p in op["parameters"] if p["in"] == "query"}
    theme = document["components"]["schemas"]["SpecialIssue"]["properties"]["theme"]
    assert params["theme"]["schema"] == {
        "type": "array",
        "items": {k: v for k, v in theme.items() if k != "description"},
    }, "the theme filter's values are typed by the subclass's property"
    assert "theme" in params["sort"]["schema"]["enum"], "theme is a sort key"
    assert "theme" in params["absent"]["schema"]["items"]["enum"], "and an absent key"


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "the OpenAPI lists the family",
)
def test_a_route_without_subclasses_names_its_class_alone(document) -> None:
    body = operation(document, f"{TENANT}/books", "post")["requestBody"]["content"]
    assert schema_of(body[JSON]) == {"$ref": f"{COMPONENT}BookWrite"}, (
        "the books' body is BookWrite alone"
    )
    assert "theme" not in {
        p["name"] for p in operation(document, f"{TENANT}/books", "get")["parameters"]
    }, "and takes no filter of the magazines'"


@pytest.fixture(scope="module")
def transformed_document() -> dict[str, Any]:
    return ToyService(write_transformers={"Book": [label_from_author]}).app.openapi()


@pytest.mark.spec("rp-service-api", "A consumer derives slots on the generic writes")
def test_a_class_with_a_write_transformer_keeps_its_json_and_json_ld_bodies(  # PD-8
    transformed_document,
) -> None:
    for method, path in (("post", f"{TENANT}/books"), ("put", f"{TENANT}/books/{{aggregate_id}}")):
        content = operation(transformed_document, path, method)["requestBody"]["content"]
        assert set(content) == {JSON, JSON_LD}, f"the {method} of a transformed book lists both"


@pytest.mark.spec("rp-service-api", "A batch operation carries a JSON-LD body")
def test_a_batch_operation_shows_its_content_type_and_the_two_values(  # DEC-11
    transformed_document,
) -> None:
    schemas = transformed_document["components"]["schemas"]
    ref = schemas["WriteOperation"]["properties"]["content_type"]["$ref"]
    assert ref.startswith(COMPONENT), "the operation's content_type is a component"
    assert set(schemas[ref.removeprefix(COMPONENT)]["enum"]) == {JSON, JSON_LD}, (
        "content_type takes the two media types"
    )


def test_a_read_answers_every_representation_and_the_version(document) -> None:
    ok = operation(document, f"{TENANT}/books/{{aggregate_id}}", "get")["responses"]["200"]
    assert set(ok["content"]) == set(REPRESENTATIONS), "a read answers in the seven types"  # TC-61
    assert len(REPRESENTATIONS) == 7, "seven"
    assert all(schema_of(ok["content"][m]) == {"type": "string"} for m in REPRESENTATIONS[2:]), (
        "each RDF serialisation is text"
    )
    assert schema_of(ok["content"][JSON]) == {"$ref": f"{COMPONENT}Book"}, (
        "the JSON answer is the type's component"
    )
    assert "ETag" in ok["headers"], "a read returns its version"


@pytest.mark.spec("rp-service-api", "Reads tell the caller what it may do", confidence="medium")
@pytest.mark.parametrize("path", [TENANT, f"{TENANT}/books/{{aggregate_id}}"])
def test_a_read_documents_the_allowed_actions_header(document, path) -> None:
    ok = operation(document, path, "get")["responses"]["200"]
    description = ok["headers"]["Allowed-Actions"]["description"]
    assert "read, modify, delete, administer" in description, f"{path}: the order is documented"


def test_a_create_answers_the_location_and_the_version(document) -> None:
    created = operation(document, f"{TENANT}/books", "post")["responses"]["201"]
    assert {"Location", "ETag"} <= set(created["headers"]), (
        "a create returns its location and version"
    )


@pytest.mark.parametrize(
    "path",
    [TENANT, f"{TENANT}/books/{{aggregate_id}}", f"{TENANT}/grants", f"{TENANT}/label"],
)
def test_an_update_carries_its_expected_version_in_if_match(document, path) -> None:
    op = operation(document, path, "put")
    headers = [p for p in op["parameters"] if p["in"] == "header" and p["name"] == "If-Match"]
    assert [h["required"] for h in headers] == [True], "an update requires its expected version"


def test_a_delete_carries_its_expected_version_in_if_match(document) -> None:
    op = operation(document, f"{TENANT}/books/{{aggregate_id}}", "delete")
    assert [p["required"] for p in op["parameters"] if p["name"] == "If-Match"] == [True], (
        "a delete requires its expected version"
    )


@pytest.mark.parametrize(
    ("path", "method", "body"),
    [
        (TENANTS, "post", "TenantCreate"),
        (f"{TENANT}/label", "put", "LabelUpdate"),
        (f"{TENANT}/grants", "put", "GrantSet"),
        (TENANT, "put", "Library"),
    ],
)
def test_the_bodies_of_the_tenant_routes_are_declared(document, path, method, body) -> None:
    content = operation(document, path, method)["requestBody"]["content"]
    assert schema_of(content[JSON]) == {"$ref": f"{COMPONENT}{body}"}, (
        "each tenant route declares its body component"
    )


BATCH_PATH = f"{TENANT}/rp-transactions"


@pytest.mark.spec("rp-service-api", "Several aggregates are written in one transaction")
def test_the_batch_route_takes_a_write_batch_and_answers_a_write_batch_result(document) -> None:
    op = operation(document, BATCH_PATH, "post")
    assert schema_of(op["requestBody"]["content"][JSON]) == {"$ref": f"{COMPONENT}WriteBatch"}, (
        "the batch body is a WriteBatch"
    )
    assert schema_of(op["responses"]["200"]["content"][JSON]) == {
        "$ref": f"{COMPONENT}WriteBatchResult"
    }, "the batch answers a WriteBatchResult"


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", confidence="medium"
)
def test_the_batch_route_lists_the_key_conflict_and_the_refusal_of_a_use(document) -> None:
    description = operation(document, BATCH_PATH, "post")["responses"]["409"]["description"]
    assert KEY_CONFLICT.title in description, "the key conflict is listed"
    assert VERSION_CONFLICT.title in description, "beside the version conflict"
    assert IN_USE.title in description, "a schema with a refusing class lists the in-use refusal"


@pytest.mark.spec("rp-service-api", "Several aggregates are written in one transaction")
def test_only_the_problems_of_the_batch_name_the_failing_operation(document) -> None:
    carrying = {
        (path, method, status)
        for path, operations in document["paths"].items()
        for method, op in operations.items()
        for status, response in op["responses"].items()
        if "Operation-Index" in response.get("headers", {})
    }
    expected = {(BATCH_PATH, "post", str(s)) for s in BATCH - {200}}
    assert carrying == expected, "Operation-Index is on each problem of the batch and nowhere else"


def test_the_tenant_routes_answer_their_models(document) -> None:
    created = operation(document, TENANTS, "post")["responses"]["201"]["content"][JSON]
    grants = operation(document, f"{TENANT}/grants", "get")["responses"]["200"]["content"][JSON]
    root = operation(document, TENANT, "get")["responses"]["200"]["content"][JSON]
    assert schema_of(created) == {"$ref": f"{COMPONENT}TenantSummary"}, (
        "a tenant create answers its summary"
    )
    assert schema_of(grants) == {"$ref": f"{COMPONENT}GrantSet"}, (
        "a grant read answers the grant set"
    )
    assert schema_of(root) == {"$ref": f"{COMPONENT}Library"}, "the root answers the library"


def test_every_route_but_the_context_asks_for_a_bearer_token(document) -> None:
    assert document["components"]["securitySchemes"]["bearerAuth"]["scheme"] == "bearer", (
        "the bearer scheme is declared"
    )
    for path, method, _ in ROUTES:
        assert operation(document, path, method)["security"] == [{"bearerAuth": []}], path


# --- the component schemas ----------------------------------------------------------------------


def properties(document: dict, name: str) -> dict:
    return document["components"]["schemas"][name].get("properties", {})


def test_the_schemas_of_every_type_and_of_the_toolkit_bodies_are_components(document) -> None:
    schemas = set(document["components"]["schemas"])
    assert {
        "Book", "Scan", "Library", "Genre", "Chapter", "Note", "Page", "Problem", "TenantCreate",
        "TenantSummary", "LabelUpdate", "GrantSet", "ListRequest", "Filter",
    } <= schemas, "every type and toolkit body is a component"  # fmt: skip


def test_a_bookkeeping_slot_is_published_only_if_required_or_toolkit_written(
    document, toy: ToyService
) -> None:
    """react-layer DD-13: a document hides its bookkeeping; a toolkit-written class shows it read-only."""
    view = toy.kit.view
    schemas = document["components"]["schemas"]
    written = {
        name
        for name in schemas
        if name in view.all_classes() and is_toolkit_written(view.get_class(name))
    }
    assert written, "the toy has a toolkit-written class (its comment), or the test attacks nothing"
    published = {
        (name, prop)
        for name, schema in schemas.items()
        for prop in schema.get("properties", {})
        if prop in BOOKKEEPING
    }
    # a batch answers the version each written aggregate now has: a result field, not a slot
    leaked = published - {("WriteResult", "version")}
    # a class whose model requires its bookkeeping slot shows it (DD-9)
    leaked -= {("PrefixEntry", "version")}
    # a summary shows the stamps when fields names them (listing-queries DEC-4)
    leaked -= {(n, p) for n, p in leaked if n.endswith("Summary") and p in {"created", "modified"}}
    # a toolkit-written class shows its tracking, read-only (DD-13)
    shown_by_toolkit = {(n, p) for n, p in leaked if n in written}
    leaked -= shown_by_toolkit
    assert not leaked, f"no bookkeeping slot is published unless its class requires it: {leaked}"
    assert shown_by_toolkit, "a toolkit-written class shows its tracking"
    for name, prop in shown_by_toolkit:
        assert schemas[name]["properties"][prop].get("readOnly") is True, (
            f"{name}.{prop} is shown read-only"
        )
        assert prop not in schemas[name].get("required", []), f"{name}.{prop} is not required"


def test_no_internal_slot_is_in_a_component_schema(document, toy) -> None:
    internal = {s.name for s in toy.kit.view.class_induced_slots("Scan") if is_internal(s)}
    assert internal, "the toy's scan keeps a stored file, whose slots are internal"
    assert not internal & set(properties(document, "Scan")), "no internal slot is published"


def test_the_iri_of_a_document_is_read_only(document) -> None:
    assert properties(document, "Book")["id"]["readOnly"] is True, "the service assigns it"


def test_the_components_reference_only_components_that_exist(document) -> None:
    text = json.dumps(document)
    refs = {part.split('"')[0] for part in text.split(COMPONENT)[1:]}
    names = set(document["components"]["schemas"])
    assert {r.split("/")[0] for r in refs} <= names, (
        "every reference points at a component that exists"
    )


def test_the_document_is_the_same_each_time_it_is_built(document) -> None:
    again = ToyService().app.openapi()
    assert json.dumps(again) == json.dumps(document), (
        "the document is identical each time it is built"
    )


async def test_the_document_is_served_where_fastapi_serves_it(toy) -> None:
    async with toy.client() as http:
        served = await http.get("/openapi.json")
    assert served.status_code == 200, "the document is served"
    assert served.json() == json.loads(json.dumps(toy.app.openapi())), (
        "the served document is the built one"
    )


def test_every_status_the_document_names_has_a_problem_kind_or_is_a_success() -> None:
    kinds = {k.status for k in KINDS}
    named = set().union(*(s for _, _, s in ROUTES)) - SUCCESS
    assert named <= kinds, f"unknown problem statuses {named - kinds}"
    assert all(HTTPStatus(s) for s in named), (
        "every status the document names is a real HTTP status"
    )


@pytest.mark.spec("rp-tenancy", "The application keeps its own aggregates outside any tenant")
def test_an_application_class_has_no_path_and_no_component(document) -> None:
    """TC-12: ``Template`` lives in the application database, so the tenant routes leave it out."""
    assert not [path for path in document["paths"] if "templates" in path], (
        "an application class has no path"
    )
    assert "Template" not in document["components"]["schemas"], (
        "an application class has no component"
    )


HELD_REF = {"$ref": f"{COMPONENT}HeldKeyProblem"}
BOOKS = f"{TENANT}/books"


def problem_schema(response: dict) -> dict:
    return response["content"][PROBLEM_JSON]["schema"]


def widened(former: dict) -> dict:
    return {"anyOf": [former, HELD_REF]}


@pytest.fixture(scope="module")
def refusing_document() -> dict[str, Any]:
    return ToyService(refusal_problems=[HeldKeyProblem]).app.openapi()


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule refuses a write with its own problem",
    "the document lists the problem",
    part=True,
)
def test_a_registered_refusal_problem_is_a_component(refusing_document) -> None:
    """TC-1: the class is listed with its own fields."""
    held = refusing_document["components"]["schemas"]["HeldKeyProblem"]
    assert "holder" in held["properties"], "the extra field is described"
    assert "holder" in held["required"], "the extra field is required"


FILE_TAGS = {"scans", "catalogue-files"}  # the toy's stored-file classes, by path


def tagged_writes(document: dict, tag: str, method: str) -> list[str]:
    """The paths of the ``method`` operations tagged ``tag`` in ``document``; none is a failure.

    A file class has two ``put``: the document change at the member and the bytes replace at its
    content (file-routes-per-class D-4); every one of them is a write the test covers.
    """
    found = [
        path
        for path, methods in document["paths"].items()
        if method in methods
        and methods[method].get("tags") == [tag]
        and (method != "post" or "{aggregate_id}" not in path)  # a create is at the collection path
        and not path.endswith(
            ("/transitions", "/comments", "/assignees")
        )  # a move, a comment and an assignment are no generic write
    ]
    assert found, f"{tag} has a {method} operation, found none"
    assert len(found) == (2 if method == "put" and tag in FILE_TAGS else 1), (
        f"{tag} has the {method} operations it serves, found {found}"
    )
    return found


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule refuses a write with its own problem",
    "the document lists the problem",
    part=True,
)
@pytest.mark.parametrize(
    "aggregate", sorted(set(ToyService().kit.documents.aggregates) - UNWRITTEN)
)
@pytest.mark.parametrize("method", ["post", "put"], ids=["create", "replace"])
@pytest.mark.parametrize("status", ["409", "422"])
def test_a_generic_write_answers_the_refusal_problem_too(
    refusing_document, document, aggregate: str, method: str, status: str
) -> None:  # TC-1
    for path in tagged_writes(document, aggregate, method):
        former = problem_schema(operation(document, path, method)["responses"][status])
        answered = problem_schema(operation(refusing_document, path, method)["responses"][status])
        assert answered == widened(former), f"{method} {path} {status} is a union with the former"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule refuses a write with its own problem",
    "the document lists the problem",
    part=True,
)
def test_only_the_widened_answers_differ(refusing_document, document) -> None:
    """TC-1: every other response of every operation, ``default`` aside, is as without refusals."""
    changed = {
        (path, method, status)
        for path, methods in document["paths"].items()
        for method, op in methods.items()
        for status, response in op["responses"].items()
        if status != "default"
        and response != refusing_document["paths"][path][method]["responses"][status]
    }
    assert changed, "the refusals change some answers"
    for path, method, status in changed:
        assert status in ("409", "422"), f"{method} {path} {status} changed"
        assert method in ("post", "put"), f"{method} {path} {status} changed"
        tag = operation(document, path, method)["tags"][0]
        assert tag != "tenants", f"{method} {path} {status}: a tenant route widened"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule refuses a write with its own problem",
    "the document lists the problem",
    part=True,
)
def test_every_default_answer_lists_the_problem(refusing_document, document) -> None:
    """TC-2: each operation with a ``default`` has the union; the context route has none."""
    seen = 0
    for path, methods in document["paths"].items():
        for method, op in methods.items():
            after = refusing_document["paths"][path][method]["responses"]
            if "default" not in op["responses"]:
                assert "default" not in after, f"{method} {path} gained a default"
                continue
            seen += 1
            assert problem_schema(after["default"]) == widened(
                problem_schema(op["responses"]["default"])
            ), f"{method} {path} default"
    assert seen, "some operation has a default"
    assert refusing_document["paths"]["/context.jsonld"] == document["paths"]["/context.jsonld"], (
        "the context route is unchanged"
    )


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule refuses a write with its own problem",
    "a registered name that is already a component",
)
def test_a_name_already_a_component_stops_the_service() -> None:
    """TC-3."""

    class Book(Problem):
        pass

    with pytest.raises(ValueError, match="Book"):
        ToyService(refusal_problems=[Book])


@pytest.mark.spec(
    "rp-service-api", "A consumer rule refuses a write with its own problem", confidence="medium"
)
def test_a_class_registered_twice_is_listed_once() -> None:
    """TC-3b."""
    doc = ToyService(refusal_problems=[HeldKeyProblem, HeldKeyProblem]).app.openapi()
    got = problem_schema(operation(doc, BOOKS, "post")["responses"]["409"])
    assert got["anyOf"].count(HELD_REF) == 1, "listed once"


@pytest.mark.spec(
    "rp-service-api", "A consumer rule refuses a write with its own problem", confidence="medium"
)
def test_the_base_problem_alone_leaves_the_document_as_it_is(document) -> None:
    """TC-3b."""
    assert ToyService(refusal_problems=[Problem]).app.openapi() == document, "no change"


def problem_bringing(name: str, definition: str, values: tuple[str, ...]) -> type[Problem]:
    """A test-only ``Problem`` named ``name`` whose ``$defs`` hold an enum ``definition``."""
    enum = Enum(definition, {value: value for value in values})
    return create_model(name, __base__=Problem, kind=(enum, ...))


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule refuses a write with its own problem",
    "two registered classes share an equal definition",
)
def test_two_problems_with_an_equal_definition_list_it_once() -> None:
    """TC-3c: an equal shared ``$defs`` entry is one component both classes refer to."""
    first = problem_bringing("FirstProblem", "Status", ("x",))
    second = problem_bringing("SecondProblem", "Status", ("x",))
    doc = ToyService(refusal_problems=[first, second]).app.openapi()
    schemas = doc["components"]["schemas"]
    status_ref = {"$ref": f"{COMPONENT}Status"}
    assert schemas["Status"]["enum"] == ["x"], "Status is a component, once"
    for name in ("FirstProblem", "SecondProblem"):
        assert schemas[name]["properties"]["kind"] == status_ref, f"{name} refers to Status"


@pytest.mark.spec("rp-service-api", "A consumer rule refuses a write with its own problem")
@pytest.mark.parametrize(
    ("registered", "match"),
    [
        pytest.param(
            [
                problem_bringing("FirstProblem", "Status", ("x",)),
                problem_bringing("SecondProblem", "Status", ("y",)),
            ],
            r"SecondProblem brings Status.*another body",
            id="different-bodies",
        ),
        pytest.param(
            [problem_bringing("FirstProblem", "Book", ("x",))],
            r"FirstProblem brings Book",
            id="definition-named-like-an-aggregate",
        ),
        pytest.param(
            [
                problem_bringing("HeldKeyProblem", "Status", ("x",)),
                problem_bringing("HeldKeyProblem", "Status", ("y",)),
            ],
            r"HeldKeyProblem is already a component",
            id="two-classes-one-name",
        ),
        pytest.param(
            [problem_bringing("HTTPValidationError", "Status", ("x",))],
            r"HTTPValidationError is already a component",
            id="fastapi-name",
        ),
    ],
)
def test_a_clashing_refusal_problem_stops_the_service(registered, match: str) -> None:
    """TC-3d: a differing definition, a clash with a component, a twin class or a FastAPI name."""
    with pytest.raises(ValueError, match=match):
        ToyService(refusal_problems=registered)


OWN = "/own"


def own_problem(kind: str) -> type:
    """A consumer's class named ``Problem`` with the field ``mine``, of one of the kinds FastAPI publishes."""
    match kind:
        case "dataclass":
            return make_dataclass("Problem", [("mine", int)], module="shop.routes")
        case "typed-dict":
            typed = TypedDict("Problem", {"mine": int})  # noqa: UP013 -- the name must be Problem
            typed.__module__ = "shop.routes"
            return typed
    return create_model("Problem", __module__="shop.routes", mine=(int, ...))


def document_with(*answers: Any, refusal_problems: tuple[type[Problem], ...] = ()) -> dict:
    """The toy's document with one consumer route per type of ``answers``, at ``/own/0`` and on."""
    app = ToyService(refusal_problems=refusal_problems).app
    for i, answer in enumerate(answers):
        app.add_api_route(f"{OWN}/{i}", lambda: None, response_model=answer, methods=["GET"])
    return app.openapi()


def own_answer(document: dict, i: int = 0) -> dict:
    return document["paths"][f"{OWN}/{i}"]["get"]["responses"]["200"]["content"][JSON]["schema"]


OWN_MODELS = "A consumer's own model keeps its schema in the document"


@pytest.mark.spec("rp-service-api", OWN_MODELS, "a model named like a toolkit component")
@pytest.mark.parametrize("kind", ["model", "dataclass", "typed-dict"])
def test_a_consumer_class_named_like_a_component_is_published_beside_it(
    document, kind: str
) -> None:
    published = document_with(own_problem(kind))
    schemas = published["components"]["schemas"]
    assert own_answer(published) == {"$ref": f"{COMPONENT}shop__routes__Problem"}
    assert set(schemas["shop__routes__Problem"]["properties"]) == {"mine"}, "its own fields"
    assert schemas["Problem"] == document["components"]["schemas"]["Problem"], "the toolkit's stays"
    kept = {path: item for path, item in published["paths"].items() if not path.startswith(OWN)}
    assert kept == document["paths"], "the toolkit's routes refer to the toolkit's Problem"


@pytest.mark.spec("rp-service-api", OWN_MODELS, "a model named like a toolkit component", part=True)
def test_a_nested_consumer_model_is_renamed_in_the_models_that_hold_it() -> None:
    outer = create_model("Report", first=(own_problem("model"), ...))
    published = document_with(list[outer])
    report = published["components"]["schemas"]["Report"]
    assert report["properties"]["first"] == {"$ref": f"{COMPONENT}shop__routes__Problem"}


@pytest.mark.spec("rp-service-api", OWN_MODELS, "a model named like a toolkit component", part=True)
@pytest.mark.parametrize("place", ["responses", "openapi_extra"])
def test_a_reference_written_by_hand_still_means_the_toolkits_component(place: str) -> None:
    app = ToyService().app
    refused = {"409": {"content": {JSON: {"schema": {"$ref": f"{COMPONENT}Problem"}}}}}
    written = {"responses": refused}
    if place == "openapi_extra":
        written = {"openapi_extra": written}
    app.add_api_route(f"{OWN}/0", lambda: None, response_model=own_problem("model"), **written)
    published = app.openapi()
    answers = published["paths"][f"{OWN}/0"]["get"]["responses"]
    assert answers["409"]["content"] == refused["409"]["content"]
    assert own_answer(published) == {"$ref": f"{COMPONENT}shop__routes__Problem"}


@pytest.mark.spec("rp-service-api", OWN_MODELS, "a model named like a toolkit component", part=True)
def test_a_consumer_model_of_a_webhook_is_published_beside_the_component() -> None:
    app = ToyService().app
    app.webhooks.add_api_route("sold", lambda: None, response_model=own_problem("model"))
    answer = app.openapi()["webhooks"]["sold"]["get"]["responses"]["200"]
    assert answer["content"][JSON]["schema"] == {"$ref": f"{COMPONENT}shop__routes__Problem"}


@pytest.mark.spec("rp-service-api", OWN_MODELS, "a route that answers a generated class")
def test_a_generated_or_registered_class_on_a_consumer_route_keeps_its_component(document) -> None:
    published = document_with(Book, Problem, HeldKeyProblem, refusal_problems=(HeldKeyProblem,))
    refs = [own_answer(published, i) for i in range(3)]
    assert refs == [{"$ref": f"{COMPONENT}{n}"} for n in ("Book", "Problem", "HeldKeyProblem")]
    added = published["components"]["schemas"].keys() - document["components"]["schemas"].keys()
    assert added == {"HeldKeyProblem"}, "no second component for a class the document has"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule refuses a write with its own problem",
    "the document lists the problem",
    part=True,
)
def test_an_optional_field_is_absent_not_null_and_a_required_one_keeps_its_null() -> None:
    """#987: the wire leaves out a None (``exclude_none``), so the document says absent, not null."""
    noted = create_model(
        "NotedProblem", __base__=Problem, note=(str | None, None), held=(str | None, ...)
    )
    schemas = ToyService(refusal_problems=[noted]).app.openapi()["components"]["schemas"]
    properties = schemas["NotedProblem"]["properties"]
    assert properties["note"]["type"] == "string", "an optional field is its plain type"
    assert "anyOf" not in properties["note"], "an optional field is left out, never null"
    assert {"type": "null"} in properties["held"]["anyOf"], "a required field keeps its null"
    nullable = [
        f"{component}.{name}"
        for component, schema in schemas.items()
        for name, prop in schema.get("properties", {}).items()
        if name not in schema.get("required", []) and {"type": "null"} in prop.get("anyOf", [])
    ]
    assert not nullable, f"no optional property of a component is nullable: {nullable}"
