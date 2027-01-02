"""INV-4: a restored tenant holds only its own graphs, and a failed restore leaves no tenant (assurance-retrofit)."""

from collections.abc import AsyncIterator

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from rdflib import Dataset, URIRef
from rdflib.graph import DATASET_DEFAULT_GRAPH_ID

from rdf_persistence.core.domain.exceptions import InvalidBody, StoreUnavailable
from rdf_persistence.iris.domain.layout import comment_activities, graph_iri
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.tenant_restore import _moved
from tests.dump_helpers import (
    BLOB_BYTES,
    GRAPHS,
    RESTORER,
    STAMPS_GRAPH,
    dumped,
    edited,
    iris_of,
    make_world,
    moved,
    populated,
    refused,
    restored,
    state_of,
)
from tests.tenancy_world import BOOK_TYPE
from tests.toy import SETTINGS

pytestmark = pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")

IRIS = iris_of(SETTINGS)
OLD = str(IRIS.mint_tenant())
NEW = str(IRIS.mint_tenant())
BOOK = str(IRIS.mint_aggregate(OLD, BOOK_TYPE, "books"))
# the graphs of the dumped tenant that a restore carries to the new one
OWN = [
    str(IRIS.meta(OLD)),
    str(IRIS.registry(OLD)),
    str(IRIS.provenance(OLD)),
    str(comment_activities(IRIS.provenance(OLD))),
    str(STAMPS_GRAPH),
    str(graph_iri(BOOK)),
    str(IRIS.mint_loaded_graph(OLD, BOOK)),
    str(IRIS.mint_loaded_graph(OLD, OLD)),
]
OTHER = str(IRIS.mint_tenant())
FOREIGN = [
    str(DATASET_DEFAULT_GRAPH_ID),
    "http://elsewhere.example/g",
    str(IRIS.meta(OTHER)),
    str(graph_iri(str(IRIS.mint_aggregate(OTHER, BOOK_TYPE, "books")))),
    OLD,  # the root's IRI is not a graph
    str(comment_activities(IRIS.provenance(OTHER))),
    str(comment_activities(IRIS.registry(OLD))),
]


@given(graphs=st.lists(st.sampled_from(OWN + FOREIGN), unique=True, max_size=5))
@example([str(DATASET_DEFAULT_GRAPH_ID)])
@example(["http://elsewhere.example/g"])
def test_a_moved_dump_is_refused_or_holds_only_the_new_tenants_graphs(graphs) -> None:
    parsed = Dataset()
    for graph in graphs:
        parsed.graph(URIRef(graph)).add((URIRef("urn:s"), URIRef("urn:p"), URIRef("urn:o")))
    old_id, new_id = IRIS.tenant_id_of(OLD), IRIS.tenant_id_of(NEW)
    try:
        data = _moved(parsed, SETTINGS.base, old_id, new_id, NEW, IRIS)
    except InvalidBody:
        return
    held = {str(graph) for *_, graph in data.quads()}
    assert held <= {graph.replace(old_id, new_id) for graph in OWN}, "only the new tenant's graphs"


COMMENTS = str(comment_activities(IRIS.provenance(OLD)))
PROVENANCE = str(IRIS.provenance(OLD))


@pytest.mark.spec(
    "rp-tenancy", "A tenant's dump, restore and move carry its comment activity graph"
)
@pytest.mark.parametrize(
    ("graph", "accepted"),
    [
        pytest.param(COMMENTS, True, id="the-name"),
        pytest.param(f"{COMMENTS}/", False, id="trailing-slash"),
        pytest.param(f"{COMMENTS}/comments", False, id="doubled-suffix"),
        pytest.param(f"{PROVENANCE}/Comments", False, id="upper-case"),
        pytest.param(f"{PROVENANCE}/comment%73", False, id="percent-encoded-letter"),
        pytest.param(f"{PROVENANCE}%2Fcomments", False, id="percent-encoded-slash"),
        pytest.param(f"{COMMENTS}?a=1", False, id="query"),
        pytest.param(f"{COMMENTS}#a", False, id="fragment"),
        pytest.param(f"{PROVENANCE}comments", False, id="no-slash"),
        pytest.param(str(comment_activities(IRIS.access(OLD))), False, id="under-access"),
        pytest.param(str(comment_activities(IRIS.meta(OLD))), False, id="under-meta"),
        pytest.param(str(comment_activities(STAMPS_GRAPH)), False, id="under-stamps"),
    ],
)
def test_a_restore_accepts_the_comment_activity_graph_by_its_exact_name_only(
    graph: str, accepted: bool
) -> None:
    parsed = Dataset()
    parsed.graph(URIRef(graph)).add((URIRef("urn:s"), URIRef("urn:p"), URIRef("urn:o")))
    try:
        _moved(parsed, SETTINGS.base, IRIS.tenant_id_of(OLD), IRIS.tenant_id_of(NEW), NEW, IRIS)
        passed = True
    except InvalidBody:
        passed = False
    assert passed == accepted, "only the name itself is the tenant's comment activity graph"


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant's dump, restore and move carry its comment activity graph",
    "a dump and a restore",
)
async def test_a_restore_accepts_the_comment_activity_graph_and_drops_its_relay_marks() -> None:
    world = await populated(await make_world(iris_of(SETTINGS), SETTINGS))
    graph = comment_activities(world.iris.provenance(world.tenant))
    marks = " ; ".join(f'<{mark}> "2026-01-01T00:00:00Z"' for mark in v.RELAY_PLUMBING)
    await world.store.update(
        world.database,
        f"INSERT DATA {{ GRAPH <{graph}> {{ <urn:uuid:a> <{v.ENTITY}> <{world.book}> ; {marks} }} }}",
    )

    summary = await restored(world, await dumped(world))

    database = (await world.tenancy.records.get(summary.id))[0].database_name
    new_graph = comment_activities(world.iris.provenance(summary.id))
    rows = await world.store.query(
        database, f"SELECT ?p ?o WHERE {{ GRAPH <{new_graph}> {{ <urn:uuid:a> ?p ?o }} }}"
    )
    assert {(row.p, str(row.o)) for row in rows} == {
        (v.ENTITY, moved(world, world.book, summary.id))
    }, "the record is kept under the new tenant, its relay marks are dropped"


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant's dump, restore and move carry its comment activity graph",
    "a comment activity graph of another tenant",
)
@pytest.mark.spec(
    "rp-tenancy",
    "A tenant's dump, restore and move carry its comment activity graph",
    "the suffix under another graph",
)
@pytest.mark.parametrize(
    "graph",
    [
        pytest.param(comment_activities(IRIS.provenance(OTHER)), id="another-tenants"),
        pytest.param(None, id="the-suffix-under-the-registry"),
    ],
)
async def test_a_restore_refuses_a_graph_with_the_suffix_that_is_not_its_own(graph) -> None:
    world = await populated(await make_world(iris_of(SETTINGS), SETTINGS))
    graph = graph or comment_activities(world.iris.registry(world.tenant))
    line = f"<urn:uuid:a> <{v.ENTITY}> <{world.book}> <{graph}> .\n".encode()
    data = edited(await dumped(world), GRAPHS, lambda nq: nq + line)

    reason = await refused(world, data)

    # the restore moves the dumped tenant's own id, so only what follows it is known in advance
    assert str(graph).removeprefix(str(world.tenant)) in reason, "the refusal names the graph"


async def _one_blob() -> AsyncIterator[tuple[str, bytes]]:

    yield "k1", BLOB_BYTES


@pytest.mark.spec("rp-tenancy", "A restore that fails leaves no tenant")
@pytest.mark.parametrize(
    ("fake", "operation", "after", "dropped"),
    [
        ("store", "create_dataset", 0, True),
        ("files", "create_bucket", 0, True),
        ("store", "import_quads", 0, True),
        ("files", "put", 0, True),
        ("store", "list_datasets", 1, True),  # the first call draws the tenant id
        ("files", "list_buckets", 0, True),
        ("store", "update", 0, False),  # the access record's write
    ],
    ids=[
        "create_dataset",
        "create_bucket",
        "import_quads",
        "put",
        "list_datasets",
        "list_buckets",
        "record write",
    ],
)
async def test_a_restore_that_fails_at_any_step_leaves_no_tenant(
    fake, operation, after, dropped
) -> None:
    world = await populated(await make_world(iris_of(SETTINGS), SETTINGS))
    parsed = Dataset()
    parsed.parse(data=await world.store.export_quads(world.database), format="nquads")
    before = await state_of(world)
    creates = len(world.store.sent("create_dataset"))
    getattr(world, fake).on(operation, StoreUnavailable("the step failed"), after=after)

    with pytest.raises(StoreUnavailable, match="the step failed"):
        await world.tenancy.restore(
            parsed, world.iris.tenant_id_of(world.tenant), _one_blob(), RESTORER
        )

    assert len(world.store.sent("create_dataset")) == creates + 1, "the failure is past the draw"
    left = await state_of(world)
    assert left[2] == before[2], "no access record"
    if dropped:  # a failed record write leaves database and bucket to the sweep (RISK-5)
        assert left == before, "no database or bucket is left"
