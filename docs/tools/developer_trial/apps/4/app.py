"""The records of beekeeping associations, served over the toolkit's in-memory fakes."""

from pathlib import Path

from bees.domain import generated
from fastapi import FastAPI

from rdf_persistence import DEFAULT_IRIS, JwksTokenVerifier, ServiceSettings
from rdf_persistence.api import install_service
from rdf_persistence.testkit import FakeFileStore, FakeIdentity, FakeStore, TokenSigner, file_key

settings = ServiceSettings(
    base="https://example.org/bees/",
    prefix="bees",
    tenant_segment="associations",
    creator_role="administrator",
    tenant_creator_roles=["founder"],
    roles_claim="roles",
)
signer = TokenSigner(roles_claim=settings.roles_claim, key=file_key("bees-key.pem"))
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
    schema=Path("models/bees.yaml"),
    generated=generated,
    store=FakeStore(),
    files=FakeFileStore(),
    identity=FakeIdentity(),
    verifier=verifier,
    settings=settings,
    migrations=Path("migrations"),
    rules=Path("bees/domain/generated/bees.roles.yaml"),
)
