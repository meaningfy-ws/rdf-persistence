"""Whether the identity provider the e2e lane runs issues a token with an ``act`` claim (RISK-6).

A service agent acts for a user through a token whose ``act`` claim names the agent (D-3). The
toolkit reads that claim; it never asks for one. This test asks the provider for a token by token
exchange (RFC 8693), the user's token as the subject and the agent's as the actor, and checks that
the toolkit's verifier reads the answer as the user acting through the agent. What the provider
needs for it, and its version, are in
``openspec/changes/archive/2026-12-06-enforcement-in-the-core/evidence/agent-token.md``.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from rdf_persistence import DEFAULT_IRIS, JwksTokenVerifier, zitadel_roles_claim
from rdf_persistence.testkit import access_token, create_machine_user, wait_until_async

pytestmark = pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")

EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"
ACCESS_TOKEN = "urn:ietf:params:oauth:token-type:access_token"
JWT = "urn:ietf:params:oauth:token-type:jwt"
IMPERSONATOR = "ORG_ADMIN_IMPERSONATOR"  # the org role that lets a user act through another's token


@asynccontextmanager
async def impersonation_on(client: httpx.AsyncClient) -> AsyncIterator[None]:
    """Turn impersonation on for the instance, and put the previous setting back on exit.

    Token exchange is on by default in this version; impersonation is not. The instance is shared.
    """
    read = await client.get("/v2/settings/security")
    assert read.is_success, read.text
    previous = bool(read.json().get("settings", {}).get("enableImpersonation", False))
    enabled = await client.put("/v2/settings/security", json={"enableImpersonation": True})
    assert enabled.is_success, enabled.text
    try:
        yield
    finally:
        await client.put("/v2/settings/security", json={"enableImpersonation": previous})


async def test_the_provider_issues_act_by_token_exchange(zitadel_project) -> None:
    server, project_id = zitadel_project.server, zitadel_project.project_id
    user = next(u for u in zitadel_project.machine_users if u.name == "librarian")
    agent = create_machine_user(zitadel_project, f"agent{uuid.uuid4().hex[:8]}")
    admin = {
        "Authorization": f"Bearer {server.admin_pat}",
        "x-zitadel-orgid": zitadel_project.organisation_id,
    }
    async with (
        httpx.AsyncClient(base_url=server.url, headers=admin, timeout=30) as client,
        impersonation_on(client),
    ):
        member = await client.post(
            "/management/v1/orgs/me/members",
            json={"userId": agent.user_id, "roles": [IMPERSONATOR]},
        )
        assert member.is_success, member.text
        app = await client.post(
            f"/management/v1/projects/{project_id}/apps/oidc",
            json={
                "name": "agent-exchange",
                "redirectUris": ["http://localhost/callback"],
                "responseTypes": ["OIDC_RESPONSE_TYPE_CODE"],
                "grantTypes": [
                    "OIDC_GRANT_TYPE_AUTHORIZATION_CODE",
                    "OIDC_GRANT_TYPE_TOKEN_EXCHANGE",
                ],
                "appType": "OIDC_APP_TYPE_WEB",
                "authMethodType": "OIDC_AUTH_METHOD_TYPE_BASIC",
            },
        )
        assert app.is_success, app.text
        made = app.json()
        form = {
            "grant_type": EXCHANGE,
            "subject_token": access_token(zitadel_project, user),
            "subject_token_type": ACCESS_TOKEN,
            "actor_token": access_token(zitadel_project, agent),
            "actor_token_type": ACCESS_TOKEN,
            "requested_token_type": JWT,
            "scope": f"openid urn:zitadel:iam:org:project:id:{project_id}:aud",
        }

        async def exchanged() -> httpx.Response | None:
            """The answer, or ``None`` while the provider has not yet applied the impersonation setting."""
            answer = await client.post(
                "/oauth/v2/token", auth=(made["clientId"], made["clientSecret"]), data=form
            )
            return None if "PolicyDisabled" in answer.text else answer

        answer = await wait_until_async(exchanged, "the impersonation setting", timeout=30)
    assert answer.is_success, answer.text
    async with JwksTokenVerifier(
        server.url,
        project_id,
        zitadel_roles_claim(project_id),
        iris=DEFAULT_IRIS,
        allow_insecure_issuer=True,
    ) as verifier:
        caller = await verifier.verify(answer.json()["access_token"])
    assert caller.principal == f"{server.url}/users/{user.user_id}", "the user is the principal"
    assert caller.agent == f"{server.url}/users/{agent.user_id}", "the agent is in the act claim"
