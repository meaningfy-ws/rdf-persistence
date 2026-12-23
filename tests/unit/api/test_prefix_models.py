"""The served models and problem kinds of the prefix registry (tenant-prefix-registry D-2, D-4, 2.1)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    PrefixDeclarationBody,
    PrefixProblem,
)

pytestmark = pytest.mark.spec("rp-service-api", "The router serves a tenant's prefix declarations")

PROBLEM = {"type": "https://ex.org/problems/prefix-taken", "title": "Prefix taken", "status": 409}


def test_the_body_takes_any_text_so_a_rule_of_form_is_the_services_422() -> None:
    body = PrefixDeclarationBody(prefix_name="a.", namespace_iri="ex")
    assert body.prefix_name == "a.", (
        "the body has no pattern: the service refuses it, naming the field"
    )


@pytest.mark.spec(
    "rp-service-api", "The router serves a tenant's prefix declarations", "a refused field"
)
def test_a_prefix_problem_carries_its_field_under_the_key_field() -> None:
    problem = PrefixProblem.model_validate({**PROBLEM, "field": "prefix_name"})
    assert problem.model_dump(by_alias=True, exclude_none=True)["field"] == "prefix_name", (
        "the JSON key is field"
    )


@pytest.mark.spec(
    "rp-service-api", "The router serves a tenant's prefix declarations", confidence="medium"
)
def test_a_prefix_problem_without_its_field_is_refused() -> None:
    with pytest.raises(ValidationError):
        PrefixProblem.model_validate(PROBLEM)


@pytest.mark.parametrize(
    ("kind", "slug", "status"),
    [
        (problem_kinds.INVALID_PREFIX_DECLARATION, "invalid-prefix-declaration", 422),
        (problem_kinds.PREFIX_TAKEN, "prefix-taken", 409),
    ],
)
def test_the_two_kinds_have_their_slug_and_status(
    kind: problem_kinds.ProblemKind, slug: str, status: int
) -> None:
    assert (kind.slug, kind.status) == (slug, status), f"{slug} answers {status}"
