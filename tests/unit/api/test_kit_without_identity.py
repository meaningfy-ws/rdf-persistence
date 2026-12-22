"""A kit built without an identity has a ``NoIdentity``; a route that uses it answers 500 (kit-api-gaps PD-1, PD-2)."""

import httpx
import pytest
from fastapi import FastAPI

from rdf_persistence import NoIdentity
from rdf_persistence.api import ServiceKit, install_service
from rdf_persistence.testkit import FakeIdentity
from tests.fixtures.library.domain import generated
from tests.toy import REVIEW_WORKFLOW, TOY_MIGRATIONS, TOY_SCHEMA
from tests.toy_service import ToyService, assert_problem

pytestmark = pytest.mark.spec("rp-identity", "A kit may be built without an identity")


def wiring(toy: ToyService) -> dict:
    """Every argument of the kit but ``identity``, shared with ``toy``."""
    return {
        "schema": TOY_SCHEMA,
        "generated": generated,
        "store": toy.store,
        "files": toy.files,
        "verifier": toy.kit.verifier,
        "rules": toy.kit.policy.rules,
        "settings": toy.settings,
        "workflows": [REVIEW_WORKFLOW],
        "migrations": TOY_MIGRATIONS,
    }


@pytest.mark.spec(
    "rp-identity", "A kit may be built without an identity", "the fault reaches a route"
)
async def test_a_consumer_route_that_uses_the_missing_identity_answers_an_internal_error() -> None:
    app = FastAPI()
    kit = install_service(app, **wiring(ToyService()))

    @app.get("/accounts")
    async def accounts() -> list:
        return await kit.identity.list_accounts()

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        response = await http.get("/accounts")
    problem = assert_problem(response, 500, "internal-error")
    assert "identity" not in (problem.detail or ""), "the caller is not told about our wiring"


def test_a_kit_built_without_identity_has_a_no_identity() -> None:
    kit = ServiceKit(**wiring(ToyService()))
    assert isinstance(kit.identity, NoIdentity), "the default is the null object, not None"


def test_install_service_without_identity_gives_a_kit_with_a_no_identity() -> None:
    kit = install_service(FastAPI(), **wiring(ToyService()))
    assert isinstance(kit.identity, NoIdentity), "install_service passes the default through"


@pytest.mark.spec("rp-identity", "A kit may be built without an identity", confidence="medium")
def test_a_kit_built_with_an_identity_keeps_it() -> None:
    mine = FakeIdentity()
    kit = ServiceKit(**wiring(ToyService()), identity=mine)
    assert kit.identity is mine, "the given identity is kept"
