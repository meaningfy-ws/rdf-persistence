"""``declined_routes`` names the families of toolkit routes a consumer serves itself (split-the-api-kit D-11)."""

import pytest

from tests.toy_service import ToyService

pytestmark = pytest.mark.spec("rp-service-api", "A misspelt family")

# (declined_routes, the name the ValueError must carry or None when accepted)
FAMILIES = [
    pytest.param({"comments"}, None, id="comments"),
    pytest.param({"assignees"}, None, id="assignees"),
    pytest.param({"files"}, None, id="files"),
    pytest.param({"tenant-dump"}, None, id="tenant-dump"),
    pytest.param({"comment"}, "comment", id="misspelt"),
    pytest.param({"comments", "tenant_dump"}, "tenant_dump", id="one-bad-among-good"),
]


@pytest.mark.parametrize(("declined", "refused"), FAMILIES)
def test_a_family_name_is_checked_before_anything_is_created(
    declined: set[str], refused: str | None
) -> None:
    if refused is None:
        ToyService(declined_routes=declined)
        return
    with pytest.raises(ValueError, match=refused) as raised:
        ToyService(declined_routes=declined)
    assert refused in str(raised.value), "the message names the misspelt family"


@pytest.mark.spec("rp-service-api", "A consumer may decline a family of toolkit routes")
async def test_a_declined_family_has_no_route_and_no_operation() -> None:
    toy = ToyService(declined_routes={"comments"})
    async with toy.client() as http:
        response = await http.post("/libraries/t1/books/b1/comments", json={})
    assert response.status_code == 404, "no toolkit route answers a declined family"
    assert not [path for path in toy.app.openapi()["paths"] if path.endswith("/comments")], (
        "the OpenAPI document holds no comments operation"
    )
