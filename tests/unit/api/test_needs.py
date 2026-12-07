"""Each operation of the served OpenAPI document opens with the ``Needs:`` sentence of its gate's ``Need`` (rp-service-api)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute, iter_route_contexts

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.need import Need, Scope
from rdf_persistence.api.entrypoints.route_doc_constants import PATH_FILTER_DESCRIPTION
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec(
    "rp-service-api", "Each operation of the OpenAPI document states what the caller needs"
)

TENANT = "/libraries/{t}"
METHODS = {"get", "put", "post", "delete", "patch"}


@pytest.fixture(scope="module")
def toy_service() -> ToyService:
    return ToyService()


@pytest.fixture(scope="module")
def document(toy_service: ToyService) -> dict[str, Any]:
    return toy_service.app.openapi()


def descriptions(document: dict[str, Any]) -> dict[tuple[str, str], str]:
    return {
        (path, method): operation.get("description", "")
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in METHODS
    }


def needs_of(dependant: Dependant) -> Iterator[Need]:
    """The ``Need`` of each gate dependency of a route, however deep it sits."""
    for dependency in dependant.dependencies:
        if (need := getattr(dependency.call, "need", None)) is not None:
            yield need
        yield from needs_of(dependency)


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "reading one aggregate",
)
def test_every_operation_opens_with_a_needs_sentence(document) -> None:  # TC-2.1a
    opening = descriptions(document)
    assert len(opening) > 100, "the toy serves many operations"
    missing = [key for key, text in opening.items() if not text.startswith("Needs: ")]
    assert not missing, f"operations whose description does not open with Needs: {missing}"
    book = opening[(f"{TENANT}/books/{{aggregate_id}}", "get")]
    assert book.startswith("Needs: read on it."), "a book's read needs read on it"


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "a route on some roots only",
)
def test_the_members_route_says_where_it_is_served(document) -> None:  # TC-2.1b
    text = descriptions(document)[(f"{TENANT}/shelves/{{aggregate_id}}/members", "get")]
    assert text == ("Needs: read on it. Served on the classes that mix in ReferenceCollection."), (
        "the members route names its roots after its need"
    )


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "a listing keeps its filter text",
)
def test_a_listing_keeps_its_filter_text_after_the_need(document) -> None:  # TC-2.1c
    text = descriptions(document)[(f"{TENANT}/books", "get")]
    assert text == f"Needs: read on the tenant. {PATH_FILTER_DESCRIPTION}", (
        "the need, then the filter text as before"
    )


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "the stated need is the checked need",
)
def test_each_operation_states_the_need_its_gate_was_built_from(  # TC-2.1e
    toy_service: ToyService, document
) -> None:
    opening = descriptions(document)
    checked = 0
    for context in iter_route_contexts(toy_service.app.routes):
        route = context.original_route
        if not isinstance(route, APIRoute) or not route.include_in_schema:
            continue
        needs = list(needs_of(route.dependant)) or [Need(Scope.NOTHING)]
        assert len(needs) == 1, f"{context.path} is gated by one need, found {needs}"
        for method in (context.methods or set()) & {m.upper() for m in METHODS}:
            text = opening[(context.path, method.lower())]
            assert text.startswith(needs[0].sentence()), (
                f"{method} {context.path} says {text!r}, its gate needs {needs[0].sentence()!r}"
            )
            checked += 1
    assert checked == len(opening), "every operation of the document was compared"


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "the stated need is the checked need",
)
def test_a_public_route_needs_nothing(document) -> None:  # TC-2.1f
    assert descriptions(document)[("/context.jsonld", "get")] == "Needs: nothing."


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "the stated need is the checked need",
)
def test_a_need_with_an_extra_reads_on_in_the_transactions_operation(document) -> None:  # TC-2.1g
    need = Need(Scope.TENANT, Action.READ, extra=", and each operation's own permission")
    assert need.sentence() == "Needs: read on the tenant, and each operation's own permission."
    text = descriptions(document)[(f"{TENANT}/rp-transactions", "post")]
    assert text.startswith(need.sentence()), "the transactions operation opens with it"


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "the stated need is the checked need",
)
def test_the_transition_operation_says_the_edge_decides(document) -> None:  # TC-2.1h
    text = descriptions(document)[(f"{TENANT}/books/{{aggregate_id}}/transitions", "post")]
    assert text.startswith("Needs: read on it; the transition's roles decide."), (
        "the edge's roles decide, after read"
    )


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "the stated need is the checked need",
)
@pytest.mark.parametrize(
    ("need", "sentence"),
    [
        (Need(Scope.NOTHING), "Needs: nothing."),
        (Need(Scope.TOKEN), "Needs: a token."),
        (
            Need(Scope.TENANT_CREATION),
            "Needs: a global role of the service's tenant_creator_roles.",
        ),
        (
            Need(Scope.TENANT_RESTORE, extra=", checked before the body is read"),
            "Needs: a global role of the service's tenant_restorer_roles, checked before the body is read.",
        ),
        (Need(Scope.TENANT, Action.ADMINISTER), "Needs: administer on the tenant."),
        (Need(Scope.AGGREGATE, Action.ANNOTATE), "Needs: annotate on it."),
    ],
)
def test_a_need_makes_its_sentence(need: Need, sentence: str) -> None:
    assert need.sentence() == sentence, "the sentence follows the scope, the action and the extra"


@pytest.mark.spec(
    "rp-service-api",
    "Each operation of the OpenAPI document states what the caller needs",
    "the stated need is the checked need",
)
@pytest.mark.parametrize("scope", [Scope.TENANT, Scope.AGGREGATE])
def test_a_scope_on_a_target_needs_an_action(scope: Scope) -> None:
    with pytest.raises(ValueError, match="action"):
        Need(scope)
