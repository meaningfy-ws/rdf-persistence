"""Iris.account_of: the account id a principal IRI names, the inverse of Iris.principal."""

import pytest

from rdf_persistence.iris.services.iris import DEFAULT_IRIS

pytestmark = pytest.mark.spec(
    "rp-workflow", "A tenant lists the principals who may be assigned", confidence="medium"
)

ISSUER = "https://id.example.org"


@pytest.mark.parametrize(
    ("issuer", "sub"),
    [
        (ISSUER, "266282190439636991"),
        (ISSUER + "/", "acct-1_x"),
        ("https://other.example.com/realm/a", "u1"),
        (ISSUER, "a@b.org"),
        (ISSUER, "a/b c"),
    ],
    ids=["id", "trailing-slash-issuer", "other-issuer-with-path", "at-sign", "slash-and-space"],
)
def test_account_of_is_the_inverse_of_principal(issuer, sub):
    assert DEFAULT_IRIS.account_of(DEFAULT_IRIS.principal(issuer, sub)) == sub, (
        "the sub, unquoted, comes back"
    )


def test_a_percent_quoted_sub_is_unquoted():
    assert DEFAULT_IRIS.account_of(f"{ISSUER}/users/a%40b.org") == "a@b.org", "unquoted"


@pytest.mark.parametrize(
    "iri",
    [
        "https://example.org/some/aggregate",
        f"{ISSUER}/users/",
        f"{ISSUER}/users/a/b",
        "urn:uuid:3f2b8a9e-1c4d-4e6f-9a0b-2c3d4e5f6a7b",
        "",
    ],
    ids=["aggregate-like", "empty-sub", "two-segments", "urn", "empty"],
)
def test_an_iri_the_principal_template_does_not_match_gives_none(iri):
    assert DEFAULT_IRIS.account_of(iri) is None, "no account"
