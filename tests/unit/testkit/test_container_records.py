"""The endpoint records of the test containers are generated, and their secrets stay out of repr."""

import pytest

from rdf_persistence.testkit.generated.rp_testkit import (
    ExecResult,
    FusekiServer,
    GarageServer,
    ZitadelServer,
)

pytestmark = pytest.mark.spec("rp-testkit", confidence="medium")

SECRET = "s3cr3t-value"


@pytest.mark.parametrize(
    "record",
    [
        FusekiServer(url="http://h", user="u", password=SECRET),
        GarageServer(endpoint="http://h", key_id="k", secret=SECRET, region="r"),
        ZitadelServer(url="http://h", admin_pat=SECRET),
    ],
    ids=lambda r: type(r).__name__,
)
def test_a_secret_field_does_not_appear_in_repr_or_str(record: object) -> None:
    assert SECRET not in repr(record), "a secret leaked into repr"
    assert SECRET not in str(record), "a secret leaked into str"


def test_the_public_fields_of_a_record_do_appear_in_repr() -> None:
    assert "http://h" in repr(ZitadelServer(url="http://h", admin_pat=SECRET)), (
        "a public field shows in the record's text"
    )


def test_a_command_result_keeps_its_output_and_exit_code() -> None:
    result = ExecResult(stdout="o", stderr="e", exit_code=3)
    assert result.stdout == "o", "the result keeps its standard output"
    assert result.stderr == "e", "the result keeps its standard error"
    assert result.exit_code == 3, "the result keeps its exit code"
