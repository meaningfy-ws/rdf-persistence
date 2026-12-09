"""``declined_file_classes`` names the stored-file classes whose file routes a consumer serves itself (file-routes-per-class D-3)."""

import pytest
from fastapi import FastAPI

from rdf_persistence.api.entrypoints.route_checks import route_keys
from tests.scene import Scene
from tests.toy_service import ADA, ToyService, principal_of, store_scan

REQUIREMENT = "A consumer may decline the file routes of named classes"
SCANS = "/libraries/{t}/scans"
SCAN_MEMBER = f"{SCANS}/{{aggregate_id}}"
CATALOGUE = "/libraries/{t}/catalogue-files"
CATALOGUE_MEMBER = f"{CATALOGUE}/{{aggregate_id}}"


def file_operations(toy: ToyService, collection: str) -> set[tuple[str, str]]:
    """``(method, path)`` of the upload, content read, content replace, document change and delete operations of the document."""
    member = f"{collection}/{{aggregate_id}}"
    wanted = {
        ("post", collection),
        ("put", member),
        ("get", f"{member}/content"),
        ("put", f"{member}/content"),
        ("delete", member),
    }
    paths = toy.app.openapi()["paths"]
    return {(method, path) for path, item in paths.items() for method in item} & wanted


def toolkit_routes(toy: ToyService, collection: str) -> set[tuple[str, str]]:
    """``(method, path)`` of the upload, content read, content replace, document change and delete routes the app mounts."""
    member = f"{collection}/{{aggregate_id}}"
    wanted = {
        ("POST", collection),
        ("PUT", member),
        ("GET", f"{member}/content"),
        ("PUT", f"{member}/content"),
        ("DELETE", member),
    }
    mounted = {(method, path) for (method, _), path in route_keys(toy.app.router.routes)}
    return mounted & wanted


async def own() -> dict:
    return {"mine": True}


async def start(app: FastAPI) -> None:
    async with app.router.lifespan_context(app):
        pass


@pytest.mark.spec("rp-service-api", REQUIREMENT, "one class declined, the others served")
def test_a_declined_class_has_no_file_route_and_no_operation_and_the_other_has_all_five() -> None:
    toy = ToyService(declined_file_classes={"Scan"})
    assert toolkit_routes(toy, SCANS) == set(), "no route of the declined class"
    assert file_operations(toy, SCANS) == set(), "no operation of the declined class"
    assert len(toolkit_routes(toy, CATALOGUE)) == 5, "the other file class keeps its routes"
    assert len(file_operations(toy, CATALOGUE)) == 5, "and its operations"


@pytest.mark.spec(
    "rp-service-api",
    "A file's document is changed without its bytes",
    "a declined class has no document change",
)
def test_tc_1_5i_a_declined_class_has_no_document_change_and_the_other_class_has_one() -> None:
    toy = ToyService(declined_file_classes={"Scan"})
    assert ("PUT", SCAN_MEMBER) not in toolkit_routes(toy, SCANS), "no route on a member of scans"
    assert ("put", SCAN_MEMBER) not in file_operations(toy, SCANS), "no operation on scans"
    assert ("PUT", CATALOGUE_MEMBER) in toolkit_routes(toy, CATALOGUE), "catalogue-files has it"
    assert ("put", CATALOGUE_MEMBER) in file_operations(toy, CATALOGUE), "and its operation"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a name that is no file class")
@pytest.mark.parametrize(
    ("declined", "named"),
    [
        pytest.param({"Book"}, "Book", id="a root that is no file class"),
        pytest.param({"Nope"}, "Nope", id="an unknown name"),
        pytest.param({"Scan", "Nope", "Book"}, "Book", id="the first of several, sorted"),
    ],
)
def test_a_name_that_is_no_file_class_stops_the_service_naming_it(
    declined: set[str], named: str
) -> None:
    with pytest.raises(ValueError, match="declined_file_classes") as refused:
        ToyService(declined_file_classes=declined)
    assert f"names {named}," in str(refused.value), "the message names the first unknown"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a class declined twice over")
def test_a_class_declined_with_the_files_family_stops_the_service() -> None:
    with pytest.raises(ValueError, match="declined as a family") as refused:
        ToyService(declined_file_classes={"Scan"}, declined_routes={"files"})
    assert "files" in str(refused.value), "the message names the family"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "the consumer serves the declined class")
async def test_a_consumer_route_on_a_declined_class_serves_and_the_service_starts() -> None:
    toy = ToyService(declined_file_classes={"Scan"})
    toy.app.add_api_route("/libraries/{t}/scans", own, methods=["POST"])
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        answer = await http.post("/libraries/t1/scans")
    assert answer.json() == {"mine": True}, "the consumer's route answers"


# (method, consumer path, toolkit path) of each file route a consumer may repeat
CLASHES = [
    pytest.param("POST", "/libraries/{t}/scans", SCANS, id="upload"),
    pytest.param("GET", "/libraries/{t}/scans/{x}/content", f"{SCAN_MEMBER}/content", id="content"),
    pytest.param("PUT", "/libraries/{t}/scans/{x}/content", f"{SCAN_MEMBER}/content", id="replace"),
    pytest.param("DELETE", "/libraries/{t}/scans/{x}", SCAN_MEMBER, id="delete"),
    pytest.param("PUT", "/libraries/{t}/scans/{x}", SCAN_MEMBER, id="document-change"),
]


@pytest.mark.spec("rp-service-api", REQUIREMENT, "the consumer serves the declined class")
async def test_tc_1_5j_a_consumer_put_on_a_declined_member_is_served() -> None:
    toy = ToyService(declined_file_classes={"Scan"})
    toy.app.add_api_route("/libraries/{t}/scans/{x}", own, methods=["PUT"])
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        answer = await http.put("/libraries/t1/scans/s1")
    assert answer.json() == {"mine": True}, "the consumer's route answers"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "the consumer serves the declined class")
@pytest.mark.parametrize(("method", "path", "toolkit_path"), CLASHES)
async def test_a_consumer_file_route_on_a_class_not_declined_stops_the_start_naming_both_keywords(
    method: str, path: str, toolkit_path: str
) -> None:
    toy = ToyService()
    toy.app.add_api_route(path, own, methods=[method])
    with pytest.raises(ValueError) as refused:
        await start(toy.app)
    message = str(refused.value)
    assert toolkit_path in message, "the message names the toolkit's route"
    assert "declined_file_classes" in message, "the hint names the class keyword"
    assert "declined_routes ('files')" in message, "the hint names the family keyword"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "the consumer serves the declined class")
async def test_a_consumer_route_on_another_file_class_than_the_declined_one_stops_the_start() -> (
    None
):
    toy = ToyService(declined_file_classes={"Scan"})
    toy.app.add_api_route("/libraries/{t}/catalogue-files", own, methods=["POST"])
    with pytest.raises(ValueError, match="declined_file_classes"):
        await start(toy.app)


@pytest.mark.spec("rp-service-api", REQUIREMENT, "one class declined, the others served")
async def test_reading_a_declined_class_still_answers() -> None:
    toy = ToyService(declined_file_classes={"Scan"})
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        scan = await store_scan(toy.kit, scene.tenant_iri, principal_of(ADA))
        member = f"{scene.tenant}/scans/{scan.id.rsplit('/', 1)[1]}"
        read = await http.get(member, headers=scene.headers(ADA))
        listing = await http.get(f"{scene.tenant}/scans", headers=scene.headers(ADA))
    assert read.status_code == 200, read.text
    assert listing.status_code == 200, listing.text
