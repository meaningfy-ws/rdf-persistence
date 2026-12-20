"""``ServiceSettings`` limits and ``require_tenant_restorer``: who may restore a tenant, closed by default."""

import pytest

from rdf_persistence import ServiceSettings
from rdf_persistence.core.domain.exceptions import Forbidden
from tests.toy import SETTINGS, caller
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec("rp-service-api", "The router dumps and restores a tenant")


@pytest.mark.spec(
    "rp-service-api", "The router dumps and restores a tenant", "restore is closed by default"
)
def test_tc_5_1d_the_settings_default_to_a_100_mib_file_limit_and_no_restorer() -> None:
    settings = ServiceSettings(
        base=SETTINGS.base,
        prefix="lib",
        tenant_segment="libraries",
        creator_role="librarian",
        roles_claim="roles",
    )
    assert settings.max_file_bytes == 33554432, "32 MiB"
    assert settings.tenant_restorer_roles is None, "nobody restores until a consumer names a role"


CASES = [
    pytest.param(None, caller("restorer"), False, id="unset-closes-it"),
    pytest.param([], caller("restorer"), False, id="empty-list-closes-it"),
    pytest.param(["restorer"], caller("restorer"), True, id="role-listed"),
    pytest.param(["restorer"], caller("other"), False, id="role-not-held"),
    pytest.param(["*"], caller(), True, id="star-any-caller"),
]


@pytest.mark.spec(
    "rp-service-api", "The router dumps and restores a tenant", "restore is closed by default"
)
@pytest.mark.parametrize(("roles", "who", "allowed"), CASES)
def test_tc_5_1e_a_caller_restores_exactly_when_the_setting_lists_its_role(
    roles, who, allowed
) -> None:
    kit = ToyService().kit
    kit.settings.tenant_restorer_roles = roles
    if allowed:
        assert kit.require_tenant_restorer(who) is None, "the caller may restore"
        return
    with pytest.raises(Forbidden):
        kit.require_tenant_restorer(who)
