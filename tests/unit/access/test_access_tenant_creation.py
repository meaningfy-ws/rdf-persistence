"""``AccessRules.require_tenant_creation``: who may create a tenant, from the token's global roles and the setting alone."""

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.core.domain.exceptions import Forbidden
from tests.toy import ADA, caller

pytestmark = pytest.mark.spec(
    "rp-access", "Creating a tenant is closed until the consumer names who may"
)

NO_ROLES = VerifiedCaller(principal=ADA, global_roles=None)

CASES = [
    pytest.param(caller(), [], False, id="no-role-empty-setting"),
    pytest.param(caller("founder"), [], False, id="founder-empty-setting"),
    pytest.param(caller("founder"), ["founder"], True, id="founder-listed"),
    pytest.param(caller("app-editor"), ["founder"], False, id="other-role-not-listed"),
    pytest.param(caller(), ["*"], True, id="star-allows-no-role"),
    pytest.param(caller(), ["*", "founder"], True, id="star-wins-over-names"),
    pytest.param(NO_ROLES, ["founder"], False, id="roles-absent"),
    pytest.param(caller("Founder"), ["founder"], False, id="case-matters"),
    pytest.param(caller("founder"), [" founder"], False, id="spaces-matter"),
]


@pytest.mark.parametrize(("who", "creator_roles", "allowed"), CASES)
def test_a_caller_creates_a_tenant_exactly_when_a_role_or_star_is_listed(
    who, creator_roles, allowed
):
    rules = AccessRules([])  # no role definition is read
    if allowed:
        assert rules.require_tenant_creation(who, creator_roles) is None, "the caller may create"
        return
    with pytest.raises(Forbidden):
        rules.require_tenant_creation(who, creator_roles)
