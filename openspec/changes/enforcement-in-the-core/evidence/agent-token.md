# Does the e2e identity provider issue `act` by token exchange? (3.2, RISK-6), 2026-12-06

**Yes.** Zitadel `v4.20.1` (the image pinned in `rdf_persistence/testkit/containers/compose.yaml`,
`ghcr.io/zitadel/zitadel@sha256:4817dbd8…`) issues a JWT access token with an `act` claim from an RFC 8693
token exchange. Checked by `tests/e2e/test_agent_token.py` (green, one test, against the stack the
e2e lane starts: Zitadel with Postgres).

## What came back

Exchange of the librarian's access token (subject) with a second machine user's (actor), asking
for `requested_token_type=urn:ietf:params:oauth:token-type:jwt`:

```json
{"iss": "http://localhost:<port>", "sub": "<librarian id>", "aud": ["<project id>"],
 "client_id": "<exchange app>", "act": {"iss": "http://localhost:<port>", "sub": "<agent id>"}}
```

`sub` is the user, `act.sub` the agent, `act.iss` extra. The toolkit's `JwksTokenVerifier` reads it as
principal `{issuer}/users/<librarian id>` acting through agent `{issuer}/users/<agent id>`, which is
what D-3 expects (the test asserts both).

## What the provider needs first (all set up by the test)

1. The feature `oidcTokenExchange`: on by default in this version (`source: SOURCE_SYSTEM`).
2. The instance security setting `enableImpersonation`
   (`PUT /v2/settings/security {"enableImpersonation": true}`). Off by default: without it the
   exchange answers 403 `Errors.TokenExchange.Impersonation.PolicyDisabled`. It takes a moment to
   apply; the test retries until it does.
3. The actor holds an impersonator membership
   (`POST /management/v1/orgs/me/members`, role `ORG_ADMIN_IMPERSONATOR`). Without it: 404
   `membership not found`.
4. An OIDC application in the project with the grant type `OIDC_GRANT_TYPE_TOKEN_EXCHANGE`, whose
   client credentials authenticate the exchange. An API application (basic auth) answers
   `invalid_client`.
5. `requested_token_type` set to the JWT type; the default is an opaque, encrypted access token
   the toolkit cannot verify. The scope `urn:zitadel:iam:org:project:id:<project>:aud` puts the
   project in `aud`, which the verifier requires.

## What it means

- RISK-6 is closed for Zitadel: an agent can act, on the setup above. Zitadel's wording for the
  exchange is impersonation; the token still carries RFC 8693's `act`.
- A deployment must switch impersonation on and grant the agent the impersonator role: the access
  how-to (task 3.4) should say so.
- The agent's role: an impersonator may act as any user of the organisation, so the policy's
  ceiling (D-3) is the only limit on what the agent does, which is its purpose.
- The toolkit's own tests never need the exchange: they sign `act` with the testkit's signer.
