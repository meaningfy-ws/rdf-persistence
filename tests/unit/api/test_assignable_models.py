"""The models of the assignable read and of the identity display names (collaboration-for-clients 1.1)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.access.adapters.generated.rp_access_adapters import (
    ZitadelQuery,
    ZitadelUser,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    AssignablePrincipal,
)

pytestmark = pytest.mark.spec(
    "rp-workflow",
    "A tenant lists the principals who may be assigned",
    "the granted people with their names",
)
IDENTITY = pytest.mark.spec(
    "rp-identity",
    "Accounts are administered through the identity port",
    "display names in one call",
)

PRINCIPAL = "https://issuer.example/users/u1"


def test_assignable_principal_needs_no_display_name() -> None:
    item = AssignablePrincipal(principal=PRINCIPAL, tenant_roles=["reader"])
    assert item.display_name is None, "the name is optional: an unnamed person is still listed"
    page = AssignablePage(principals=[item], total=1, limit=10, offset=0)
    assert page.principals[0].principal == PRINCIPAL, "the page holds the item"


def test_assignable_principal_refuses_an_email() -> None:
    with pytest.raises(ValidationError):
        AssignablePrincipal(principal=PRINCIPAL, tenant_roles=[], email="a@b.example")


@IDENTITY
def test_zitadel_user_decodes_the_display_name_and_the_machine_name() -> None:
    person = ZitadelUser.model_validate(
        {
            "userId": "u1",
            "state": "USER_STATE_ACTIVE",
            "username": "x",
            "human": {"profile": {"displayName": "Rita"}},
        }
    )
    assert person.human.profile.displayName == "Rita", "the person's display name is read"
    machine = ZitadelUser.model_validate(
        {
            "userId": "m1",
            "state": "USER_STATE_ACTIVE",
            "username": "x",
            "machine": {"name": "Robot"},
        }
    )
    assert machine.machine.name == "Robot", "the service account's name is read"


@IDENTITY
def test_in_user_ids_query_keeps_the_user_id_pattern() -> None:
    query = ZitadelQuery.model_validate({"inUserIdsQuery": {"userIds": ["u1", "u-2"]}})
    assert query.inUserIdsQuery.userIds == ["u1", "u-2"], "the ids are kept"
    with pytest.raises(ValidationError):
        ZitadelQuery.model_validate({"inUserIdsQuery": {"userIds": ["bad id!"]}})
