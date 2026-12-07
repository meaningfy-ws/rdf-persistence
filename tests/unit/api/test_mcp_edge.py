"""The MCP edge (mcp-surface D-4): the bearer check, the agent and the protected-resource metadata."""

import json
from collections.abc import AsyncIterator

import httpx
import pytest

from rdf_persistence import DEFAULT_IRIS, JwksTokenVerifier
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import McpSettings
from rdf_persistence.api.entrypoints.mcp_edge import McpEdge, metadata_endpoint, metadata_url
from rdf_persistence.core.domain.media import PROBLEM_JSON
from rdf_persistence.testkit import TokenSigner
from rdf_persistence.testkit.tokens import ISSUER
from tests.toy_service import principal_of, toy_key

pytestmark = pytest.mark.spec("rp-mcp-surface", confidence="medium")

BASE = "https://toy.example/"
RESOURCE = "https://toy.example/mcp"
METADATA = "https://toy.example/.well-known/oauth-protected-resource/mcp"
AGENT = "https://toy.example/agents/mcp"
SETTINGS = McpSettings(resource=RESOURCE, authorization_servers=[ISSUER], agent=AGENT)
BEARER = f'Bearer resource_metadata="{METADATA}"'
INVALID_BEARER = f'{BEARER}, error="invalid_token"'


def verifier_of(signer: TokenSigner) -> JwksTokenVerifier:
    return JwksTokenVerifier(
        ISSUER,
        signer.audience,
        signer.roles_claim,
        iris=DEFAULT_IRIS,
        transport=signer.transport,
    )


class Inner:
    """An ASGI app that records its calls and answers the caller and the path it received."""

    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self, scope, receive, send) -> None:
        self.calls += 1
        caller = scope["state"]["rp_mcp_caller"]
        body = json.dumps(
            {
                "principal": caller.principal,
                "agent": caller.agent,
                "path": scope["path"],
                "root_path": scope["root_path"],
            }
        ).encode()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": body})


class World:
    def __init__(self) -> None:
        self.mcp_signer = TokenSigner(key=toy_key(), audience=RESOURCE)
        self.rest_signer = TokenSigner(key=toy_key())  # the REST audience
        self.inner = Inner()
        self.edge = McpEdge(
            self.inner,
            verifier=verifier_of(self.mcp_signer),
            settings=SETTINGS,
            base=BASE,
            metadata_url=metadata_url(SETTINGS),
        )

    def token(self, **claims) -> str:
        return self.mcp_signer.issue(sub="u1", roles=[], **claims)


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
async def http(world: World) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=world.edge)
    async with httpx.AsyncClient(transport=transport, base_url="https://toy.example") as client:
        yield client


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def assert_problem(response: httpx.Response, slug: str, status: int) -> None:
    assert response.status_code == status, "the status of the problem"
    assert response.headers["content-type"].startswith(PROBLEM_JSON), "a problem document"
    assert response.json()["type"] == f"{BASE}problems/{slug}", "the kind of the problem"


@pytest.mark.spec(
    "rp-mcp-surface",
    "The MCP surface is a protected resource that acts through an agent",
    "no token",
)
async def test_no_token_is_refused_with_the_metadata_address(world: World, http) -> None:
    """TC-1.3-1"""
    response = await http.post("/mcp")

    assert_problem(response, "invalid-token", 401)
    assert response.headers["www-authenticate"] == BEARER, "the header names the metadata, no error"
    assert world.inner.calls == 0, "the inner app is not reached"


@pytest.mark.parametrize(
    "case",
    ["expired", "bad-signature", "not-bearer"],
)
async def test_a_refused_token_is_a_401_with_the_error(world: World, http, case: str) -> None:
    """TC-1.3-2"""
    if case == "expired":
        headers = bearer(world.token(expires_in=-3600))
    elif case == "bad-signature":
        stranger = TokenSigner(audience=RESOURCE)  # a key the verifier does not trust
        headers = bearer(stranger.issue(sub="u1", roles=[]))
    else:
        headers = {"Authorization": "Bearer "}

    response = await http.post("/mcp", headers=headers)

    assert_problem(response, "invalid-token", 401)
    if case != "not-bearer":
        assert response.headers["www-authenticate"] == INVALID_BEARER, "the error is named"
    assert world.inner.calls == 0, "the inner app is not reached"


@pytest.mark.spec(
    "rp-mcp-surface",
    "The MCP surface is a protected resource that acts through an agent",
    "a token for the HTTP API",
)
async def test_a_token_for_the_http_api_is_refused(world: World, http) -> None:
    """TC-1.3-3 (RISK-4)"""
    token = world.rest_signer.issue(sub="u1", roles=[])

    response = await http.post("/mcp", headers=bearer(token))

    assert_problem(response, "invalid-token", 401)
    assert world.inner.calls == 0, "the inner app is not reached"


@pytest.mark.parametrize(
    ("scope_type", "incoming", "answers"),
    [
        pytest.param(
            "websocket",
            [{"type": "websocket.connect"}],
            [{"type": "websocket.close", "code": 1008, "reason": ""}],
            id="websocket-is-closed",
        ),
        pytest.param(
            "lifespan",
            [{"type": "lifespan.startup"}, {"type": "lifespan.shutdown"}],
            [{"type": "lifespan.startup.complete"}, {"type": "lifespan.shutdown.complete"}],
            id="lifespan-is-completed-by-the-edge",
        ),
        pytest.param("other", [], [], id="an-unknown-scope-is-dropped"),
    ],
)
async def test_a_scope_that_is_not_http_never_reaches_the_inner_app(
    world: World, scope_type: str, incoming: list[dict], answers: list[dict]
) -> None:
    """DD-5 F1-1: the edge is the authentication boundary, whatever routes to it."""
    queue = list(incoming)
    sent: list[dict] = []

    async def receive() -> dict:
        return queue.pop(0)

    async def send(message: dict) -> None:
        sent.append(message)

    await world.edge({"type": scope_type, "path": "/mcp", "headers": []}, receive, send)

    assert world.inner.calls == 0, "the inner app is not reached"
    assert sent == answers, "the edge answers the scope itself"


@pytest.mark.parametrize(
    ("act", "agent"),
    [
        pytest.param(None, AGENT, id="no-act-takes-the-configured-agent"),
        pytest.param({"sub": "a2"}, principal_of("a2"), id="act-wins"),
    ],
)
async def test_the_caller_acts_through_an_agent(world: World, http, act, agent: str) -> None:
    """TC-1.3-4 and TC-1.3-5"""
    extra = None if act is None else {"act": act}

    response = await http.post("/mcp", headers=bearer(world.token(extra=extra)))

    assert response.status_code == 200, "the inner app answers"
    seen = response.json()
    assert seen["principal"] == principal_of("u1"), "the token's user"
    assert seen["agent"] == agent, "the agent of the call"
    assert (seen["path"], seen["root_path"]) == ("/", "/mcp"), (
        "the inner app is mounted at the path"
    )


async def test_unavailable_issuer_keys_are_a_503(world: World, http) -> None:
    """TC-1.3-6"""
    token = world.token()
    world.mcp_signer.unreachable = True

    response = await http.post("/mcp", headers=bearer(token))

    assert_problem(response, "unavailable", 503)
    assert world.inner.calls == 0, "the inner app is not reached"


async def test_the_metadata_is_public() -> None:
    """TC-1.3-7"""
    from fastapi import FastAPI

    app = FastAPI()
    app.add_api_route("/.well-known/oauth-protected-resource/mcp", metadata_endpoint(SETTINGS))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://toy.example") as client:
        response = await client.get("/.well-known/oauth-protected-resource/mcp")

    assert response.status_code == 200, "no token needed"
    assert response.json() == {
        "resource": RESOURCE,
        "authorization_servers": [ISSUER],
        "bearer_methods_supported": ["header"],
    }, "the RFC 9728 document"


def test_the_metadata_url_follows_rfc_9728() -> None:
    assert metadata_url(SETTINGS) == METADATA, "origin, well-known, then the path of the resource"
