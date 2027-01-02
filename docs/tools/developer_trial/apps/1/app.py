"""The tools of each branch, served over the toolkit's in-memory fakes."""

from pathlib import Path

from fastapi import FastAPI
from hire.domain import generated

from rdf_persistence import DEFAULT_IRIS, JwksTokenVerifier, ServiceSettings
from rdf_persistence.api import install_service
from rdf_persistence.testkit import FakeFileStore, FakeIdentity, FakeStore, TokenSigner, file_key

settings = ServiceSettings(
    base="https://example.org/hire/",
    prefix="hire",
    tenant_segment="branches",
    creator_role="staff",
    tenant_creator_roles=["founder"],
    roles_claim="roles",
)
signer = TokenSigner(roles_claim=settings.roles_claim, key=file_key("hire-key.pem"))
verifier = JwksTokenVerifier(
    "https://idp.test",
    signer.audience,
    settings.roles_claim,
    iris=DEFAULT_IRIS,
    transport=signer.transport,
)

app = FastAPI()
install_service(
    app,
    schema=Path("models/hire.yaml"),
    generated=generated,
    store=FakeStore(),
    files=FakeFileStore(),
    identity=FakeIdentity(),
    verifier=verifier,
    settings=settings,
    migrations=Path("migrations"),
)
