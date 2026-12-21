"""``install_mcp`` refuses a start-up that would leave the MCP surface open or unreachable (mcp-surface D-7).

TC-1.6-8, -9, -10, -14, -15 and -16. The extra is hidden by putting ``None`` in ``sys.modules``.
"""

import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import pytest

from rdf_persistence import DEFAULT_IRIS, InvalidIri, Iris, JwksTokenVerifier
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api import install_mcp
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.testkit.tokens import ISSUER
from tests.toy import SETTINGS
from tests.toy_mcp import MCP_SETTINGS, READ_ONLY, mcp_http, policy_of
from tests.toy_service import MCP_ORIGIN, ToyService

pytestmark = pytest.mark.spec(
    "rp-mcp-surface",
    "The MCP surface is a protected resource that acts through an agent",
    confidence="medium",
)

ROOT = Path(__file__).resolve().parents[3]
METADATA_PATH = "/.well-known/oauth-protected-resource/mcp"


def toy_with(
    update: Mapping[str, object] | None = None,
    ceilings: Mapping[str, Sequence[Action]] = READ_ONLY,
) -> ToyService:
    """The toy with MCP settings changed by ``update``; ``install_mcp`` is not called."""
    mcp = MCP_SETTINGS.model_copy(update=dict(update or {}))
    return ToyService(rules=policy_of(ceilings), toolkit=ToolkitSettings(mcp=mcp))


def own(toy: ToyService) -> TokenVerifier:
    return toy.mcp_verifier()


def rest_one(toy: ToyService) -> TokenVerifier:
    return toy.kit.verifier


def rest_audience(toy: ToyService) -> TokenVerifier:
    """A verifier of the right issuer whose audience is the HTTP API's."""
    return JwksTokenVerifier(
        ISSUER,
        toy.signer.audience,
        toy.signer.roles_claim,
        transport=toy.signer.transport,
        iris=DEFAULT_IRIS,
    )


def assistant_audience(toy: ToyService) -> TokenVerifier:
    """A verifier whose audience is the resource of the mismatched-path case."""
    return JwksTokenVerifier(
        ISSUER,
        f"{MCP_ORIGIN}/assistant",
        toy.mcp_signer.roles_claim,
        transport=toy.mcp_signer.transport,
        iris=DEFAULT_IRIS,
    )


def other_template(toy: ToyService) -> TokenVerifier:
    """A verifier that mints principals by a template the kit does not use."""
    people = SETTINGS.model_copy(
        update={"iri_policy": IriPolicy(principal_template="{base}people/{sub}")}
    )
    return JwksTokenVerifier(
        ISSUER,
        toy.mcp_signer.audience,
        toy.mcp_signer.roles_claim,
        transport=toy.mcp_signer.transport,
        iris=Iris(people),
    )


class Bare:
    """A verifier with no ``audience`` attribute, as any other ``TokenVerifier`` may be."""

    def __init__(self, inner: TokenVerifier) -> None:
        self._inner = inner

    @property
    def iris(self):
        return self._inner.iris

    async def verify(self, token: str):
        return await self._inner.verify(token)


async def taken() -> dict[str, str]:
    return {}


UNFIT = [
    pytest.param(
        {"resource": None},
        READ_ONLY,
        own,
        None,
        ValueError,
        r"settings\.mcp\.resource, which is not set",
        id="no-resource",
    ),
    pytest.param(
        {"authorization_servers": None},
        READ_ONLY,
        own,
        None,
        ValueError,
        r"settings\.mcp\.authorization_servers, which is not set",
        id="no-authorization-servers",
    ),
    pytest.param(
        {"agent": None},
        READ_ONLY,
        own,
        None,
        ValueError,
        r"settings\.mcp\.agent, which is not set",
        id="no-agent",
    ),
    pytest.param({}, READ_ONLY, rest_one, None, ValueError, "own audience", id="the-rest-verifier"),
    pytest.param({}, {}, own, None, ValueError, "no ceiling for", id="agent-without-ceiling"),
    pytest.param({}, READ_ONLY, own, "/mcp", ValueError, "already answers /mcp", id="path-taken"),
    pytest.param(
        {},
        READ_ONLY,
        own,
        METADATA_PATH,
        ValueError,
        f"already answers {METADATA_PATH}",
        id="metadata-path-taken",
    ),
    pytest.param(
        {}, READ_ONLY, rest_audience, None, ValueError, "audience 'rp-test'", id="the-rest-audience"
    ),  # TC-1.6-15
    pytest.param(
        {"resource": f"{MCP_ORIGIN}/assistant"},
        READ_ONLY,
        assistant_audience,
        None,
        ValueError,
        r"/assistant.*/mcp",
        id="resource-path-is-not-the-mount",
    ),  # TC-1.6-15
    pytest.param(
        {},
        READ_ONLY,
        other_template,
        None,
        InvalidIri,
        "principal",
        id="another-principal-template",
    ),  # TC-1.6-14
]


@pytest.mark.parametrize(("update", "ceilings", "verifier", "route", "error", "match"), UNFIT)
def test_a_start_up_that_would_not_serve_safely_is_refused(
    update: Mapping[str, object],
    ceilings: Mapping[str, Sequence[Action]],
    verifier: Callable[[ToyService], TokenVerifier],
    route: str | None,
    error: type[Exception],
    match: str,
) -> None:  # TC-1.6-8, -14, -15
    toy = toy_with(update, ceilings)
    if route is not None:
        toy.app.add_api_route(route, taken, methods=["GET"])
    before = len(toy.app.router.routes)
    with pytest.raises(error, match=match):
        install_mcp(toy.app, toy.kit, verifier=verifier(toy))
    assert len(toy.app.router.routes) == before, "nothing is mounted when the start-up is refused"


def test_a_verifier_that_states_no_audience_is_checked_by_identity_only() -> None:  # TC-1.6-16
    toy = toy_with()
    install_mcp(toy.app, toy.kit, verifier=Bare(toy.mcp_verifier()))
    paths = {getattr(route, "path", None) for route in toy.app.router.routes}
    assert {"/mcp", METADATA_PATH} <= paths, "the endpoint and its metadata are served"


MCP_POST = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


async def installed_post(headers: Mapping[str, str], content: bytes, *, max_body_bytes: int):
    """One POST to the installed endpoint of a toy whose body limit is ``max_body_bytes``."""
    toy = ToyService(
        rules=policy_of(READ_ONLY),
        toolkit=ToolkitSettings(mcp=MCP_SETTINGS.model_copy()),
        max_body_bytes=max_body_bytes,
    )
    install_mcp(toy.app, toy.kit, verifier=toy.mcp_verifier())
    async with (
        toy.app.router.lifespan_context(toy.app),
        mcp_http(toy, {**toy.mcp_bearer("ada"), **MCP_POST, **headers}) as http,
    ):
        return await http.post("/mcp", content=content)


async def test_a_body_over_the_limit_is_a_413_after_the_token() -> None:  # DD-5 F1-2
    response = await installed_post({}, b" " * 4096, max_body_bytes=1024)
    assert response.status_code == 413, "the SDK's body limit, the kit's max_body_bytes"


@pytest.mark.parametrize(
    ("header", "value", "status"),
    [
        pytest.param("Host", "evil.example", 421, id="foreign-host"),
        pytest.param("Origin", "https://evil.example", 403, id="foreign-origin"),
    ],
)
async def test_a_foreign_host_or_origin_is_refused_with_a_valid_token(
    header: str, value: str, status: int
) -> None:  # DD-5 F1-2
    response = await installed_post({header: value}, b"{}", max_body_bytes=1024)
    assert response.status_code == status, f"the SDK refuses a foreign {header}"


def test_without_the_extra_the_message_names_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # TC-1.6-9
    toy = toy_with()
    monkeypatch.setitem(sys.modules, "mcp", None)
    with pytest.raises(ImportError, match=re.escape("rdf-persistence[mcp]")):
        install_mcp(toy.app, toy.kit, verifier=toy.mcp_verifier())


def test_importing_the_package_does_not_import_the_sdk() -> None:  # TC-1.6-10
    probe = (
        "import sys, rdf_persistence, rdf_persistence.api;"
        "assert 'mcp' not in sys.modules, 'mcp loaded by import rdf_persistence.api';"
        "rdf_persistence.api.install_mcp;"
        "assert 'mcp' not in sys.modules, 'mcp loaded by the name install_mcp'"
    )
    done = subprocess.run(
        [sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
