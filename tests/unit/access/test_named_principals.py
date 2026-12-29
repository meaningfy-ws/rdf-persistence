"""named_principals: principals to display names in one port call, and the fallback when it cannot."""

import logging

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.access.services.identity import Identity, NoIdentity, named_principals
from rdf_persistence.core.domain.exceptions import IdentityUnavailable
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.testkit.fake_ports import FakeIdentity

pytestmark = pytest.mark.spec(
    "rp-identity",
    "Accounts are administered through the identity port",
    "display names in one call",
)

ISSUER = "https://id.example.org"


def principal(sub: str) -> str:
    return str(DEFAULT_IRIS.principal(ISSUER, sub))


def identity(**names: str) -> FakeIdentity:
    return FakeIdentity(
        [AccountSummary(account_id=a, user_name=a, active=True) for a in names], names=names
    )


async def test_the_names_come_back_by_principal_in_one_call():
    fake = identity(a1="Ann", b2="Bob")
    named, read = await named_principals(
        fake, DEFAULT_IRIS, [principal("a1"), principal("b2"), principal("c3")]
    )
    assert named == {principal("a1"): "Ann", principal("b2"): "Bob"}, "unknown c3 left out"
    assert read, "the names were read, though c3 has none"
    assert len(fake.sent("display_names")) == 1, "one call for many principals"


@pytest.mark.parametrize(
    "principals", [[], ["https://example.org/not-a-principal"]], ids=["none", "foreign"]
)
async def test_no_id_means_no_call(principals):
    fake = identity(a1="Ann")
    named = await named_principals(fake, DEFAULT_IRIS, principals)
    assert named == ({}, True), "nothing to name, so nothing stayed unread"
    assert fake.sent("display_names") == [], "no call"


async def test_with_no_id_an_identity_that_is_not_wired_still_read_nothing(caplog):
    with caplog.at_level(logging.WARNING):
        named = await named_principals(NoIdentity(), DEFAULT_IRIS, [])
    assert named == ({}, False), "nothing could have been read"
    assert caplog.records == [], "no name is missing, so no warning"


@pytest.mark.parametrize("sub", ["a@b.org", "ann.smith"])
async def test_a_sub_that_is_not_an_account_id_is_not_named_and_alone_makes_no_call(sub):
    fake = identity(a1="Ann")
    alone = await named_principals(fake, DEFAULT_IRIS, [principal(sub)])
    assert alone == ({}, True), "not named"
    assert fake.sent("display_names") == [], "no call"
    both = await named_principals(fake, DEFAULT_IRIS, [principal(sub), principal("a1")])
    assert both == ({principal("a1"): "Ann"}, True), "the other is named"
    assert fake.sent("display_names") == ["a1"], "one call, with the one id that is an account id"


class WithoutTheMethod:
    """A consumer's older identity: no display_names."""


class SubclassWithoutTheMethod(Identity):
    """An older adapter that explicitly subclasses the port and inherits its empty display_names."""


@pytest.mark.parametrize("kind", ["unwired", "unavailable", "no-method", "inherited-stub"])
@pytest.mark.spec(
    "rp-workflow",
    "A tenant lists the principals who may be assigned",
    "the identity provider is down",
)
async def test_a_port_that_cannot_answer_gives_nothing_and_one_warning(kind, caplog):
    if kind == "unwired":
        port = NoIdentity()
    elif kind == "unavailable":
        port = identity(a1="Ann")
        port.on("display_names", IdentityUnavailable("down"))
    elif kind == "inherited-stub":
        port = SubclassWithoutTheMethod()
    else:
        port = WithoutTheMethod()
    with caplog.at_level(logging.WARNING):
        named = await named_principals(port, DEFAULT_IRIS, [principal("a1")])
    assert named == ({}, False), "no names, and they were not read"
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1, "one warning"
    assert "error.type" in warnings[0].__dict__, "the warning carries error.type"
    assert "Ann" not in caplog.text, "no name in the log"
    assert "a1" not in warnings[0].getMessage(), "no id in the message"
