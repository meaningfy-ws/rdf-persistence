"""``NoIdentity``: the identity of a kit built without one; every method says so (kit-api-gaps PD-1)."""

import pytest

from rdf_persistence import IdentityNotWired, NoIdentity

pytestmark = pytest.mark.spec("rp-identity", "A kit may be built without an identity")

# Each of the methods of the port, with arguments of the right shape.
METHODS = [
    ("display_names", (["acct-1"],)),
    ("find_by_email", ("ada@example.org",)),
    ("list_accounts", ()),
    ("disable", ("acct-1",)),
    ("enable", ("acct-1",)),
    ("grant_global_role", ("acct-1", "admin")),
    ("remove_global_role", ("acct-1", "admin")),
]


@pytest.mark.spec(
    "rp-identity",
    "A kit may be built without an identity",
    "an identity operation on a kit without one",
)
@pytest.mark.parametrize(("method", "args"), METHODS, ids=[name for name, _ in METHODS])
async def test_every_method_raises_identity_not_wired_naming_itself(method, args) -> None:
    with pytest.raises(IdentityNotWired) as raised:
        await getattr(NoIdentity(), method)(*args)
    assert str(raised.value) == (
        f"{method}: the kit has no identity; pass identity= to ServiceKit or install_service"
    ), "the message names the method and the fix"


def test_the_port_has_no_method_that_no_identity_lacks() -> None:
    from rdf_persistence.access.services.identity import Identity

    port = {n for n in vars(Identity) if not n.startswith("_")}
    assert port == {name for name, _ in METHODS}, "the table covers the whole port"
    missing = [n for n in port if not callable(getattr(NoIdentity, n, None))]
    assert not missing, f"NoIdentity lacks {missing}"
