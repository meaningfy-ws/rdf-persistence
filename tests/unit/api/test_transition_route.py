"""The move of an aggregate along its workflow over HTTP (toy-service-without-workarounds, D-1, D-2)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    TransitionPage,
    TransitionRequest,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import Transition

BOOK = "https://example.org/books/b1"
REVIEW = "https://example.org/workflows/review"


@pytest.mark.parametrize(
    "body",
    [{}, {"target_state": "in_review", "extra": 1}, {"target_state": "Accepted!"}],
    ids=["no-target-state", "unknown-key", "off-pattern"],
)
def test_a_transition_request_refuses_a_body_off_its_model(body):  # D-1
    with pytest.raises(ValidationError):
        TransitionRequest.model_validate(body)


@pytest.mark.parametrize(
    "body",
    [{"target_state": "in_review"}, {"target_state": "draft", "comment": "chapter 3 is missing"}],
    ids=["no-comment", "with-comment"],
)
def test_a_transition_request_takes_a_state_name_and_an_optional_comment(body):  # D-1
    assert TransitionRequest.model_validate(body).model_dump(exclude_none=True) == body, (
        "the body round-trips"
    )


def test_a_transition_page_dumps_the_stored_records():  # D-1, DEC-10
    move = Transition(
        id="urn:uuid:5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c04e",
        used_resource=BOOK,
        from_state_iri=f"{REVIEW}/draft",
        to_state_iri=f"{REVIEW}/in_review",
    )
    page = TransitionPage(transitions=[move], total=1, limit=1, offset=0)
    dumped = page.model_dump(mode="json", exclude_none=True)
    assert dumped["transitions"][0]["to_state_iri"] == f"{REVIEW}/in_review", "the record's slots"
    assert (dumped["total"], dumped["limit"], dumped["offset"]) == (1, 1, 0), "the paging"
