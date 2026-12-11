"""The service API answers for dependent parts (dependent-aggregates DEC-3, PD-18, A-17).

An audit A1 is the whole, its results R1 and R2 the parts; ``ada`` is the tenant's creator.
"""

import json

import httpx
import pytest

from rdf_persistence.core.domain.media import JSON
from tests.scene import PROBLEMS
from tests.toy_service import TENANT_BODY, ToyService

pytestmark = pytest.mark.spec(
    "rp-service-api", "A whole's delete removes its dependent parts", confidence="medium"
)

BODY = {"label": "Audit", "description": "An audit."}


class Audits:
    """A tenant of ``ada``, and the writes and reads of audits and results in it."""

    def __init__(self, service: ToyService, http: httpx.AsyncClient) -> None:
        self.http, self.headers = http, service.bearer("ada")
        self.iris = service.kit.iris
        self.path = self.tenant = ""

    async def set_up(self) -> "Audits":
        made = await self.http.post("/libraries", json=TENANT_BODY, headers=self.headers)
        self.path, self.tenant = made.headers["location"], made.json()["id"]
        return self

    def missing(self, rp_path: str) -> str:
        """An IRI the policy mints for this tenant, of no stored aggregate (#884 refuses any other)."""
        return str(self.iris.mint_aggregate(self.tenant, rp_path.removesuffix("s"), rp_path))

    async def post(self, collection: str, **slots: str) -> httpx.Response:
        return await self.http.post(
            f"{self.path}/{collection}", json={**BODY, **slots}, headers=self.headers
        )

    async def created(self, collection: str, **slots: str) -> str:
        made = await self.post(collection, **slots)
        assert made.status_code == 201, made.text
        return made.json()["id"]

    async def replace(self, iri: str, collection: str, **slots: str) -> httpx.Response:
        url = f"{self.path}/{collection}/{iri.rsplit('/', 1)[1]}"
        current = await self.http.get(url, headers=self.headers)
        return await self.http.put(
            url,
            content=json.dumps({**current.json(), **slots}),
            headers={**self.headers, "If-Match": current.headers["etag"], "Content-Type": JSON},
        )

    async def results_of(self, audit: str) -> list[str]:
        listed = await self.http.get(
            f"{self.path}/audit-results", params={"of_audit": audit}, headers=self.headers
        )
        assert listed.status_code == 200, listed.text
        return [item["id"] for item in listed.json()["items"]]


async def audits(service: ToyService, client: httpx.AsyncClient) -> Audits:
    return await Audits(service, client).set_up()


@pytest.mark.spec(
    "rp-service-api",
    "A whole's delete removes its dependent parts",
    "a part posted for a deleted whole",
)
async def test_a_result_posted_for_a_missing_audit_is_422_naming_the_pointer(service, client):
    lib = await audits(service, client)

    refused = await lib.post("audit-results", of_audit=lib.missing("audits"))

    assert refused.status_code == 422, refused.text
    assert refused.json()["type"] == f"{PROBLEMS}invalid-body", "the problem is an invalid body"
    assert "of_audit" in refused.json()["detail"], "the detail names the pointer slot"


async def test_a_result_posted_for_an_existing_audit_is_created(service, client):
    lib = await audits(service, client)
    a1 = await lib.created("audits")

    made = await lib.post("audit-results", of_audit=a1)

    assert made.status_code == 201, made.text


async def test_a_result_posted_for_a_result_instead_of_an_audit_is_422(service, client):
    lib = await audits(service, client)
    a1 = await lib.created("audits")
    r1 = await lib.created("audit-results", of_audit=a1)

    refused = await lib.post("audit-results", of_audit=r1)

    assert refused.status_code == 422, "the pointer must name an audit, not any aggregate"


@pytest.mark.spec(
    "rp-service-api",
    "A whole's delete removes its dependent parts",
    "a part moved to another whole",
)
async def test_a_replace_that_changes_the_audit_is_409_conflict(service, client):
    lib = await audits(service, client)
    a1, a2 = await lib.created("audits"), await lib.created("audits")
    r1 = await lib.created("audit-results", of_audit=a1)

    refused = await lib.replace(r1, "audit-results", of_audit=a2)

    assert refused.status_code == 409, refused.text
    assert refused.json()["type"] == f"{PROBLEMS}conflict", "the type ends in problems/conflict"


@pytest.mark.spec(
    "rp-service-api",
    "A whole's delete removes its dependent parts",
    "a part moved to another whole",
)
async def test_a_replace_naming_a_missing_audit_is_the_pointer_conflict_not_a_422(service, client):
    # a pointer that differs from the stored one is refused first (PD-4), so the reference check
    # never sees a missing whole on a replace: the whole of a stored part cannot be missing
    lib = await audits(service, client)
    r1 = await lib.created("audit-results", of_audit=await lib.created("audits"))

    refused = await lib.replace(r1, "audit-results", of_audit=lib.missing("audits"))

    assert refused.status_code == 409, refused.text
    assert refused.json()["type"] == f"{PROBLEMS}conflict", "the type ends in problems/conflict"


async def test_a_replace_that_keeps_the_audit_is_accepted(service, client):
    lib = await audits(service, client)
    a1 = await lib.created("audits")
    r1 = await lib.created("audit-results", of_audit=a1)

    kept = await lib.replace(r1, "audit-results", label="Renamed")

    assert kept.status_code == 200, kept.text


@pytest.mark.spec(
    "rp-service-api", "A whole's delete removes its dependent parts", "a whole's parts listed"
)
async def test_listing_on_the_pointer_returns_that_audits_results_only(service, client):  # A-17
    lib = await audits(service, client)
    a1, a2 = await lib.created("audits"), await lib.created("audits")
    r1 = await lib.created("audit-results", of_audit=a1)
    r2 = await lib.created("audit-results", of_audit=a1)
    r3 = await lib.created("audit-results", of_audit=a2)

    assert sorted(await lib.results_of(a1)) == sorted([r1, r2]), "A1's results, both"
    assert await lib.results_of(a2) == [r3], "A2's result, alone"


@pytest.mark.spec("rp-service-api", "A whole's delete removes its dependent parts")
@pytest.mark.parametrize("collection", ["audit-results", "audit-findings"])
async def test_a_dependent_class_posted_with_a_missing_whole_is_422(service, client, collection):
    lib = await audits(service, client)
    slot, whole = {
        "audit-results": ("of_audit", "audits"),
        "audit-findings": ("of_result", "audit-results"),
    }[collection]

    refused = await lib.post(collection, **{slot: lib.missing(whole)})

    assert refused.status_code == 422, f"{collection}: {refused.text}"
    assert slot in refused.json()["detail"], f"{collection}: the detail names the pointer slot"
