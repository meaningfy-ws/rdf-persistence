"""W3 of tenant-prefix-registry: a job reads a tenant's prefixes for a principal through the kit."""

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from tests.scene import Scene
from tests.toy_service import ADA, RITA, principal_of

pytestmark = pytest.mark.spec(
    "rp-prefix-registry",
    "A collaboration reads the tenant's prefix mapping",
    "a job reads the mapping",
)

EPO = "http://data.europa.eu/a4g/ontology#"


async def test_a_member_job_reads_the_mapping_that_was_declared(scene: Scene) -> None:
    kit = scene.service.kit
    librarian = await kit.require_principal(
        scene.tenant_iri, principal_of(ADA), Action.MODIFY, agent=None
    )
    async with kit.collaboration(librarian) as collaboration:
        await collaboration.prefixes.declare("epo", EPO)
    authorised = await kit.require_principal(
        scene.tenant_iri, principal_of(RITA), Action.READ, agent=None
    )
    async with kit.collaboration(authorised) as collaboration:
        mapping = await collaboration.prefixes.mapping()
    assert mapping == {"epo": EPO}, "the member's job gets what was declared"
