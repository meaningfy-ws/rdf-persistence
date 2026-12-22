"""The batch models refuse what a transaction cannot hold and read the JSON names (PD-10, DEC-8)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.api import WriteBatch, WriteOperation

pytestmark = pytest.mark.spec("rp-service-api", "Several aggregates are written in one transaction")


def test_an_empty_batch_is_refused() -> None:
    with pytest.raises(ValidationError):
        WriteBatch.model_validate({"operations": []})


def test_a_method_other_than_post_put_delete_is_refused() -> None:
    with pytest.raises(ValidationError):
        WriteOperation.model_validate({"method": "PATCH", "rp_path": "books"})


@pytest.mark.parametrize("name", ["method", "rp_path", "id", "if_match", "body"])
def test_an_operation_reads_its_json_names(name: str) -> None:
    data = {"method": "PUT", "rp_path": "books", "id": "b1", "if_match": '"v1"', "body": {"a": 1}}

    operation = WriteOperation.model_validate(data)

    assert str(getattr(operation, name)).endswith(str(data[name])), f"{name} is read as {name}"


@pytest.mark.spec("rp-service-api", "A batch operation carries a JSON-LD body")
def test_an_operation_without_content_type_reads_it_as_none() -> None:
    operation = WriteOperation.model_validate(
        {"method": "POST", "rp_path": "books", "body": {"a": 1}}
    )

    assert operation.content_type is None, "an absent content_type stays None (DEC-11)"


@pytest.mark.spec("rp-service-api", "A batch operation carries a JSON-LD body")
@pytest.mark.parametrize(
    ("media_type", "taken"),
    [
        ("application/json", True),
        ("application/ld+json", True),
        ("text/turtle", False),
    ],
)
def test_an_operation_takes_only_json_and_json_ld_content_types(
    media_type: str, taken: bool
) -> None:
    data = {"method": "POST", "rp_path": "books", "body": {"a": 1}, "content_type": media_type}

    if not taken:
        with pytest.raises(ValidationError):
            WriteOperation.model_validate(data)
        return

    operation = WriteOperation.model_validate(data)
    assert operation.content_type == media_type, (
        f"{media_type} is read from the JSON name content_type"
    )
