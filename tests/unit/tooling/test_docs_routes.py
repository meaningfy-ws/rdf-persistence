"""docs/tools/routes_table.py writes the routes table of the HTTP API page from the served OpenAPI
golden (docs-generated-reference task 2.2, D-5)."""

import importlib.util
import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-developer-checks", "The generated reference is fresh", confidence="medium"
)

ROOT = Path(__file__).resolve().parents[3]
_SPEC = importlib.util.spec_from_file_location("routes_table", ROOT / "docs/tools/routes_table.py")
assert _SPEC, "the routes_table script was found"
assert _SPEC.loader, "the routes_table script has a loader"
routes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(routes)

GOLDEN = ROOT / "tests/fixtures/library/golden/openapi/openapi.json"
SERVED = "Served on the classes that mix in ReferenceCollection."
CASCADE = "With ?cascade=members, removes its members too, all or nothing."
FILTER = "A filter may go through up to 3 references."


def _op(tags, summary, description, ok=None):
    op = {
        "summary": summary,
        "description": description,
        "responses": {"200": {"description": "ok"}},
    }
    if tags is not None:
        op["tags"] = tags
    if ok:
        ok_schema = {"$ref": f"#/components/schemas/{ok}"}
        op["responses"]["200"]["content"] = {"application/json": {"schema": ok_schema}}
    return op


def _root(tag, cls):
    """The read of one aggregate, from which the table learns the class of the root at `tag`."""
    path = f"/libs/{{t}}/{tag}/{{aggregate_id}}"
    return path, "get", _op([tag], f"Read a {cls}", "Needs: read on it.", ok=cls)


def _doc(*operations):
    paths = {}
    for path, method, op in operations:
        paths.setdefault(path, {})[method] = op
    return {"openapi": "3.1.0", "paths": paths}


TENANTS = ("/libs", "get", _op(["tenants"], "List the tenants", "Needs: a token."))


def _rows(table):
    """Each row as [route, method, does, needs], the cells without their backticks."""
    lines = [line for line in table.splitlines() if line.startswith("|") and line != "|==="]
    return [line[1:].split(" |", 3) for line in lines[1:]]  # the first line is the header


def _members(tag, cls):
    path = f"/libs/{{t}}/{tag}/{{aggregate_id}}/members"
    return path, "get", _op([tag], f"List the members of a {cls}", f"Needs: read on it. {SERVED}")


def test_two_roots_with_the_same_op_give_one_row_with_the_placeholders():
    document = _doc(
        TENANTS,
        _root("shelves", "Shelf"),
        _members("shelves", "Shelf"),
        _root("study-shelves", "StudyShelf"),
        _members("study-shelves", "StudyShelf"),
    )

    members = [r for r in _rows(routes.routes_table(document)) if "members" in r[0]]

    assert members == [
        [
            "`{prefix}/{tenant_segment}/{t}/{rp_path}/{aggregate_id}/members`",
            "`GET`",
            f"List the members of a {{Class}}. {SERVED}",
            "read on it",
        ]
    ], "one row, the path, the summary and the sentence in the placeholders"


def test_an_operation_without_a_needs_sentence_raises_naming_its_method_and_path():
    document = _doc(TENANTS, ("/libs/{t}/x", "post", _op(["tenants"], "Do x", "Does x.")))

    with pytest.raises(ValueError, match=r"POST /libs/\{t\}/x"):
        routes.routes_table(document)


def test_two_roots_with_one_route_and_different_needs_raise_naming_both():
    plain = _root("shelves", "Shelf")
    other = _root("study-shelves", "StudyShelf")
    other[2]["description"] = "Needs: modify on it."

    with pytest.raises(ValueError, match=r"read on it.*modify on it"):
        routes.routes_table(_doc(TENANTS, plain, other))


def test_a_delete_with_a_cascade_sentence_on_some_roots_gives_two_rows_the_plain_one_first():
    path = "/libs/{t}/{tag}/{aggregate_id}"
    cascading = (
        path.replace("{tag}", "shelves"),
        "delete",
        _op(["shelves"], "Delete a Shelf", f"Needs: delete on it. {CASCADE}"),
    )
    plain = (
        path.replace("{tag}", "books"),
        "delete",
        _op(["books"], "Delete a Book", "Needs: delete on it."),
    )
    document = _doc(TENANTS, _root("shelves", "Shelf"), _root("books", "Book"), cascading, plain)

    deletes = [r for r in _rows(routes.routes_table(document)) if r[1] == "`DELETE`"]

    assert [r[2] for r in deletes] == [
        "Delete a {Class}",
        f"Delete a {{Class}}. {CASCADE}",
    ], "the unconditioned text first, then the one with the sentence"
    assert deletes[1][0] == "", "the second row of a route leaves its route cell empty"


def test_a_root_whose_tag_ends_with_another_root_tag_is_replaced_whole():
    document = _doc(
        TENANTS,
        _root("shelves", "Shelf"),
        _root("study-shelves", "StudyShelf"),
        (
            "/libs/{t}/study-shelves",
            "get",
            _op(["study-shelves"], "List the study-shelves", "Needs: read on the tenant."),
        ),
    )

    table = routes.routes_table(document)

    assert "`{prefix}/{tenant_segment}/{t}/{rp_path}`" in table, "the listing path is generalised"
    assert "study-" not in table, "no half-replaced `study-{rp_path}`"
    assert "List the {rp_path}" in table, "the summary names the placeholder too"


def test_an_untagged_operation_keeps_its_path_and_goes_after_the_tagged_rows():
    context = ("/context.jsonld", "get", _op(None, "Context", "Needs: nothing."))
    document = _doc(context, TENANTS, _root("books", "Book"))

    rows = _rows(routes.routes_table(document))

    assert [r[0] for r in rows] == [
        "`{prefix}/{tenant_segment}`",
        "`{prefix}/{tenant_segment}/{t}/{rp_path}/{aggregate_id}`",
        "`{prefix}/context.jsonld`",
        "`/openapi.json`",
    ], "tagged rows first, then the untagged one, then the fixed OpenAPI row"
    assert rows[0][2] == "List the tenants", "the tenants tag is no root: its word stays"
    assert rows[2][3] == "nothing", "its need is the sentence without its opening and its full stop"


def test_the_golden_renders_with_the_tenant_segment_and_the_openapi_row_last():
    golden = json.loads(GOLDEN.read_text())

    rows = _rows(routes.routes_table(golden))

    assert all("libraries" not in r[0] for r in rows), "the tenant segment is a placeholder"
    assert rows[-1][0] == "`/openapi.json`", "the OpenAPI document is the fixed last row"
    assert len(rows) < 60, "the 162 operations of the roots merge into a few dozen rows"


def test_a_route_added_to_the_document_changes_the_table():
    before = _doc(TENANTS, _root("books", "Book"))
    after = _doc(
        TENANTS,
        _root("books", "Book"),
        ("/libs/{t}/rp-lookup", "get", _op(["tenants"], "Look up", "Needs: a token.")),
    )

    assert routes.routes_table(before) != routes.routes_table(after), "the partial differs"
    assert "rp-lookup" in routes.routes_table(after), "and holds the new route"


def test_the_listing_filter_sentence_is_not_in_the_does_column():
    document = _doc(
        TENANTS,
        _root("books", "Book"),
        (
            "/libs/{t}/books",
            "get",
            _op(["books"], "List the books", f"Needs: read on the tenant. {FILTER}"),
        ),
    )

    listing = [r for r in _rows(routes.routes_table(document)) if r[0].endswith("{rp_path}`")]

    assert [r[2] for r in listing] == ["List the {rp_path}"], "only the summary"


@pytest.mark.parametrize(
    "condition",
    [
        "Not mounted when `declined_routes` names `files`.",
        "Mounted when the schema imports `rp_prefixes`.",
        "On every class under a workflow, unless `declined_routes` names `assignees`.",
    ],
)
def test_a_mount_condition_sentence_reaches_the_does_column_and_a_plain_fact_does_not(condition):
    document = _doc(
        TENANTS,
        _root("books", "Book"),
        (
            "/libs/{t}/books/{aggregate_id}/x",
            "get",
            _op(["books"], "Do x", f"Needs: read on it. Oldest first, JSON only. {condition}"),
        ),
    )

    row = [r for r in _rows(routes.routes_table(document)) if r[0].endswith("/x`")]

    assert [r[2] for r in row] == [f"Do x. {condition}"], "the condition shows, the fact does not"


def test_the_four_file_routes_show_the_class_condition_and_the_decline_in_does():
    golden = json.loads(GOLDEN.read_text())
    served = "Served on the classes with `StoredFile`."
    declined = "Not mounted when `declined_routes` names `files`."
    files = [r for r in _rows(routes.routes_table(golden)) if served in r[2] and declined in r[2]]

    assert len(files) == 4, "upload, content, content replace and the file delete"


def test_every_mount_condition_the_golden_states_reaches_a_does_cell():
    golden = json.loads(GOLDEN.read_text())
    conditions = {
        sentence
        for _, _, op in routes.operations(golden)
        for sentence in routes.sentences(op.get("description", ""))[1:]
        if "declined_routes" in sentence or "Mounted" in sentence or "StoredFile" in sentence
    }

    table = routes.routes_table(golden)

    assert conditions, "the golden states mount conditions"
    assert [c for c in conditions if c not in table] == [], "each is in a Does cell"
