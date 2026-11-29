"""The batch models refuse what a transaction cannot hold and read the JSON names (PD-10, DEC-8)."""

import pytest
from pydantic import ValidationError

from rdf_persistence import WriteBatch, WriteOperation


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
