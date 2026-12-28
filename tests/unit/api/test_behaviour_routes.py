"""The behaviour data the service publishes beside its context: ``shapes.ttl`` and ``workflows.json`` (react-layer D-1, DEC-5)."""

from pathlib import Path

import httpx
import pytest
from rdflib import Graph, URIRef

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ServedWorkflows
from tests.toy import GENERATED, TOY_SCHEMA
from tests.toy_service import ToyService
from tests.unit.api.graph_helpers import same
from tests.unit.collaboration.collaboration_data import copy_schema, edit

pytestmark = pytest.mark.spec("rp-service-api", "The behaviour data is published")

# The keys the served bodies hold, at every level: a slot added to a model fails the test naming it.
TOP_KEYS = {"workflows", "followed_by"}
ROW_KEYS = {"class_name", "workflow_name", "moves_served"}
WORKFLOW_KEYS = {
    "id",
    "workflow_name",
    "workflow_states",
    "initial_state",
    "workflow_transitions",
    "assignable",
}
TRANSITION_KEYS = {
    "from_state",
    "to_state",
    "transition_roles",
    "comment_required",
    "clears_assignees",
}


def shape_by_shape(graph: Graph) -> dict[str, Graph]:
    """``graph`` cut into one graph per IRI with its blank nodes: rdflib compares a large graph too slowly."""
    parts = {str(s): graph.cbd(s) for s in graph.subjects(unique=True) if isinstance(s, URIRef)}
    covered = set().union(*parts.values())
    assert sum(map(len, parts.values())) == len(covered) == len(graph), "one part per triple"
    return parts


@pytest.mark.spec("rp-service-api", "The behaviour data is published", "the shapes are read")
async def test_the_shapes_are_served_as_turtle_without_a_token(
    client: httpx.AsyncClient,
) -> None:  # TC-1.1-1
    response = await client.get("/shapes.ttl")
    assert response.status_code == 200, "public, as the context is"
    assert response.headers["content-type"].startswith("text/turtle"), "the media type"
    served = shape_by_shape(Graph().parse(data=response.text, format="turtle"))
    generated = shape_by_shape(Graph().parse(GENERATED / "shapes.ttl", format="turtle"))
    assert same(served, generated), "the shapes it validates with"


@pytest.mark.spec("rp-service-api", "The behaviour data is published", "the workflows are read")
async def test_the_workflows_are_served_with_the_classes_that_follow_them(
    client: httpx.AsyncClient,
) -> None:  # TC-1.1-2
    response = await client.get("/workflows.json")
    assert response.status_code == 200, "public"
    body = ServedWorkflows.model_validate(response.json())
    assert [w.workflow_name for w in body.workflows] == ["review"], "the toy's one workflow"
    names = [row.class_name for row in body.followed_by]
    # books.yaml gives `workflow: review` to Book alone, and no class inherits from Book.
    assert names == ["Book"], "every served class under review, and no other"
    assert names == sorted(names), "sorted by class name"
    assert {row.workflow_name for row in body.followed_by} == {"review"}, "every row names it"
    book = next(row for row in body.followed_by if row.class_name == "Book")
    assert (book.class_name, book.workflow_name, book.moves_served) == ("Book", "review", True)
    review = body.workflows[0]
    assert review.workflow_states, "the served workflow has states"
    assert review.workflow_transitions, "and transitions"


@pytest.mark.spec(
    "rp-service-api", "The behaviour data is published", "a service without workflows"
)
async def test_a_service_without_a_workflow_serves_two_empty_lists(
    tmp_path: Path,
) -> None:  # TC-1.1-3
    folder = copy_schema(tmp_path)
    edit(folder, "books.yaml", "      workflow: review\n", "")
    toy = ToyService(schema=folder / TOY_SCHEMA.name, workflows=())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        response = await http.get("/workflows.json")
    assert response.json() == {"workflows": [], "followed_by": []}, "both lists are empty"


async def test_the_openapi_document_describes_both_without_security(
    client: httpx.AsyncClient,
) -> None:  # TC-1.1-4
    document = (await client.get("/openapi.json")).json()
    for path in ("/shapes.ttl", "/workflows.json"):
        operation = document["paths"][path]["get"]
        assert "security" not in operation, f"{path} needs no token"
    assert "ServedWorkflows" in document["components"]["schemas"], "the body is a component"
    assert "ServedWorkflowClass" in document["components"]["schemas"], "and its rows"
    assert "Workflow" in document["components"]["schemas"], "and so is the workflow it holds"


async def test_a_service_mounted_under_a_prefix_serves_both_there() -> None:  # TC-1.1-6
    toy = ToyService(mount="/v1")
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        statuses = [
            (await http.get(f"/v1/{name}")).status_code for name in ("shapes.ttl", "workflows.json")
        ]
    assert statuses == [200, 200], "both answer under the mount"


@pytest.mark.spec("rp-service-api", "The behaviour data is published", "the workflows are read")
async def test_a_declined_move_shows_in_its_class_row() -> None:  # TC-1.1-7
    toy = ToyService(declined_moves=["Book"])
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        body = ServedWorkflows.model_validate((await http.get("/workflows.json")).json())
    served = {row.class_name: row.moves_served for row in body.followed_by}
    assert served["Book"] is False, "the declined class"
    assert all(v for name, v in served.items() if name != "Book"), "the others"


async def test_the_body_holds_exactly_the_keys_the_models_name(
    client: httpx.AsyncClient,
) -> None:  # TC-1.1-8
    body = (await client.get("/workflows.json")).json()
    assert set(body) == TOP_KEYS, "the top level"
    assert all(set(row) == ROW_KEYS for row in body["followed_by"]), "a row"
    review = body["workflows"][0]
    assert set(review) == WORKFLOW_KEYS, "a workflow"
    assert all(set(m) == TRANSITION_KEYS for m in review["workflow_transitions"]), "a transition"


@pytest.mark.spec(
    "rp-service-api", "The behaviour data is published", "a deployment that keeps them closed"
)
async def test_a_service_with_publish_behaviour_off_serves_and_describes_neither() -> (
    None
):  # TC-1.1-9
    toy = ToyService(publish_behaviour=False)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        statuses = [(await http.get(f"/{n}")).status_code for n in ("shapes.ttl", "workflows.json")]
        document = (await http.get("/openapi.json")).json()
        paths = document["paths"]
        context = (await http.get("/context.jsonld")).status_code
    assert statuses == [404, 404], "neither answers"
    assert not {"/shapes.ttl", "/workflows.json"} & set(paths), "neither is described"
    schemas = document["components"]["schemas"]
    assert not {"ServedWorkflows", "ServedWorkflowClass"} & set(schemas), "nor its body"
    assert context == 200, "the context stays"
