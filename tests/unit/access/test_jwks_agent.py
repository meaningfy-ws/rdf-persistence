"""``JwksTokenVerifier`` and the agent of a token: the ``act`` claim names the agent acting for the user."""

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.adapters.jwks import JwksTokenVerifier
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.core.domain.exceptions import InvalidToken
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.testkit import TokenSigner, shared_key
from rdf_persistence.testkit.tokens import ISSUER

pytestmark = pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")

ROLES = ["editor"]


@pytest.fixture
def signer() -> TokenSigner:
    return TokenSigner(key=shared_key())


@pytest.fixture
def verifier(signer: TokenSigner) -> JwksTokenVerifier:
    return JwksTokenVerifier(
        ISSUER, signer.audience, signer.roles_claim, iris=DEFAULT_IRIS, transport=signer.transport
    )


async def test_an_act_subject_is_the_agent_and_the_user_stays_the_principal(
    signer: TokenSigner, verifier: JwksTokenVerifier
) -> None:
    token = signer.issue(sub="u1", roles=ROLES, extra={"act": {"sub": "a1"}})
    caller = await verifier.verify(token)
    assert caller.principal == f"{ISSUER}/users/u1", "the principal is the user"
    assert caller.agent == f"{ISSUER}/users/a1", "the agent is minted as a user is"
    assert caller.global_roles == ROLES, "the roles are the user's"


async def test_a_token_without_act_has_no_agent(
    signer: TokenSigner, verifier: JwksTokenVerifier
) -> None:
    caller = await verifier.verify(signer.issue(sub="u1"))
    assert caller.agent is None, "no act claim, no agent"


@pytest.mark.parametrize(
    "act",
    [
        "a1",
        {},
        {"sub": "."},
        {"sub": ""},
        {"sub": "a1", "act": {"sub": "a2"}},
        {"sub": " a"},
    ],
    ids=[
        "not-an-object",
        "no-subject",
        "unusable-subject",
        "empty-subject",
        "chain",
        "padded-subject",
    ],
)
async def test_a_malformed_act_is_an_invalid_token(
    signer: TokenSigner, verifier: JwksTokenVerifier, act: object
) -> None:
    with pytest.raises(InvalidToken):
        await verifier.verify(signer.issue(sub="u1", extra={"act": act}))


def test_the_gate_carries_the_agent_into_authorised() -> None:
    caller = VerifiedCaller(
        principal=f"{ISSUER}/users/u1", agent=f"{ISSUER}/users/a1", global_roles=ROLES
    )
    access = CallerAccess(tenant=f"{ISSUER}/t", state=TenantState.ACTIVE)
    authorised = Gate.authorised(caller, access, f"{ISSUER}/b1")
    assert authorised.agent == f"{ISSUER}/users/a1", "the agent is copied"
