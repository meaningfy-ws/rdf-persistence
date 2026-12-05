"""The rules of form of a prefix declaration (tenant-prefix-registry D-1, plan-detail §3, T1)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.collaboration.domain.generated.rp_prefixes import PrefixDeclaration

pytestmark = pytest.mark.spec(
    "rp-prefix-registry", "A declaration is checked on write", "a namespace without its separator"
)

EPO = "http://data.europa.eu/a4g/ontology#"
DECLARATION = "https://ex.org/t1/rp-prefixes/p1"


def _declare(prefix_name: str, namespace_iri: str) -> PrefixDeclaration:
    return PrefixDeclaration(id=DECLARATION, prefix_name=prefix_name, namespace_iri=namespace_iri)


@pytest.mark.spec(
    "rp-prefix-registry", "A declaration is checked on write", "a prefix of the wrong form"
)
@pytest.mark.parametrize(
    ("prefix_name", "accepted"),
    [
        *(
            (value, True)
            for value in ("epo", "epo-not", "dct", "a.b", "a_b", "cccev", "x1", "é", "Ωmega", "EPO")
        ),
        *(
            (value, False)
            for value in ("", "1a", "-a", "_a", ".a", "a.", "a b", "a:b", "a/b", " epo")
        ),
    ],
)
def test_prefix_name_follows_pn_prefix(prefix_name: str, accepted: bool) -> None:
    if accepted:
        assert _declare(prefix_name, EPO).prefix_name == prefix_name, (
            f"{prefix_name!r} is a PN_PREFIX"
        )
        return
    with pytest.raises(ValidationError) as refused:
        _declare(prefix_name, EPO)
    assert refused.value.errors()[0]["loc"][0] == "prefix_name", (
        f"{prefix_name!r} is refused on its field"
    )


@pytest.mark.parametrize(
    ("namespace_iri", "accepted"),
    [
        *((value, True) for value in (EPO, "http://data.europa.eu/m8g/", "urn:x:y/")),
        *(
            (value, False)
            for value in (
                "data.europa.eu/m8g/",
                "http://ex.org/a",
                "http://ex.org/a b/",
                "http://ex.org/<a>/",
                "",
            )
        ),
    ],
)
def test_namespace_is_absolute_and_ends_in_hash_or_slash(
    namespace_iri: str, accepted: bool
) -> None:
    if accepted:
        assert _declare("epo", namespace_iri).namespace_iri == namespace_iri, (
            f"{namespace_iri!r} is a namespace"
        )
        return
    with pytest.raises(ValidationError) as refused:
        _declare("epo", namespace_iri)
    assert refused.value.errors()[0]["loc"][0] == "namespace_iri", (
        f"{namespace_iri!r} is refused on its field"
    )
