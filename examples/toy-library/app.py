"""The toy library service, over the toolkit's in-memory fakes."""

# tag::setup[]
from pathlib import Path

from fastapi import FastAPI
from library.domain import generated

from rdf_persistence import DEFAULT_IRIS, JwksTokenVerifier, ServiceSettings
from rdf_persistence.api import install_service
from rdf_persistence.testkit import (
    ISSUER,
    FakeFileStore,
    FakeIdentity,
    FakeStore,
    TokenSigner,
    file_key,
)

KEY_FILE = "toy-key.pem"  # the signing key, made on first use

settings = ServiceSettings(
    base="https://example.org/library/",
    prefix="lib",
    tenant_segment="libraries",
    creator_role="librarian",
    tenant_creator_roles=["founder"],
    roles_claim="roles",
)
signer = TokenSigner(roles_claim=settings.roles_claim, key=file_key(KEY_FILE))
verifier = JwksTokenVerifier(
    ISSUER, signer.audience, settings.roles_claim, iris=DEFAULT_IRIS, transport=signer.transport
)
# end::setup[]

# tag::service[]
app = FastAPI()
kit = install_service(
    app,
    schema=Path("models/library.yaml"),
    generated=generated,
    store=FakeStore(),
    files=FakeFileStore(),
    identity=FakeIdentity(),
    verifier=verifier,
    settings=settings,
    migrations=Path("migrations"),
    rules=Path("library/domain/generated/library.roles.yaml"),
    workflows=[Path("library/domain/generated/workflows/review.workflow.yaml")],
)
# end::service[]

# tag::main[]
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, port=8000)
# end::main[]
