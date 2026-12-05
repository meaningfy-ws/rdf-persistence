"""The policy guard against a real Fuseki: a restart with a changed policy fails."""

import pytest

from rdf_persistence.core.domain.exceptions import IriPolicyChanged
from rdf_persistence.iris.services.generated.rp_iris_services import IdKind, IdSpec, IriPolicy
from rdf_persistence.tenancy.services.iri_policy_guard import guard_iri_policy
from tests.integration.tenancy.file_stores import FAKE_FILES_ONLY

pytestmark = pytest.mark.spec(
    "rp-iri-policy", "The policy is fixed once a deployment has data", "a changed template"
)


@FAKE_FILES_ONLY
async def test_a_restart_with_a_changed_policy_fails(tenancy, store, settings):
    first = settings.model_copy(
        update={"iri_policy": IriPolicy(object_id=IdSpec(kind=IdKind.RANDOM, length=13))}
    )
    await guard_iri_policy(store, tenancy, first)
    await guard_iri_policy(store, tenancy, first)
    changed = IriPolicy(object_id=IdSpec(kind=IdKind.RANDOM, length=12))
    with pytest.raises(IriPolicyChanged, match=r"object_id\.length"):
        await guard_iri_policy(store, tenancy, settings.model_copy(update={"iri_policy": changed}))
