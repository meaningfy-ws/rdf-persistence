"""The generated settings and request contract of the SPARQL and GraphQL surfaces (gated-sparql-graphql D-1)."""

from typing import Any

import pytest
from pydantic import ValidationError

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    SparqlSettings,
    ToolkitSettings,
)

pytestmark = pytest.mark.spec(none="tooling; the generated models of the query surfaces")


def test_the_default_settings_leave_both_surfaces_off() -> None:
    settings = ToolkitSettings()
    sparql, graphql = settings.sparql, settings.graphql
    assert sparql.enabled is False, "SPARQL is off by default"
    assert sparql.timeout_seconds == 10, "a query runs 10 s at most"
    assert sparql.max_result_bytes == 10485760, "an answer is 10 MiB at most"
    assert sparql.max_query_bytes == 16384, "a query text is 16 KiB at most"
    assert sparql.max_graphs == 5000, "a dataset names 5000 graphs at most"
    assert sparql.max_concurrent == 4, "four gated queries run at once"
    assert graphql.enabled is False, "GraphQL is off by default"
    assert graphql.max_depth == 4, "a query nests 4 deep at most"
    assert graphql.max_aggregates == 1000, "a request reads 1000 aggregates at most"
    assert graphql.max_root_fields == 10, "a query asks 10 root fields at most"
    assert graphql.max_query_bytes == 16384, "a request body is 16 KiB at most"
    assert graphql.max_result_bytes == 10485760, "an answer is 10 MiB at most"


@pytest.mark.parametrize(
    ("model", "field", "value"),
    [
        (SparqlSettings, "timeout_seconds", 0),
        (SparqlSettings, "timeout_seconds", 301),
        (SparqlSettings, "max_concurrent", 65),
        (GraphqlSettings, "max_depth", 11),
    ],
)
def test_a_limit_outside_its_range_is_refused(model: type, field: str, value: int) -> None:
    with pytest.raises(ValidationError):
        model(**{field: value})


def test_the_operation_name_is_read_from_its_json_key() -> None:
    request = GraphqlRequest.model_validate({"query": "{ x }", "operationName": "Op"})
    assert request.operationName == "Op", "the JSON key operationName fills the operation name"


@pytest.mark.parametrize("body", [{}, [{"query": "{ x }"}]])
def test_a_request_without_a_query_object_is_refused(body: Any) -> None:
    with pytest.raises(ValidationError) as refused:
        GraphqlRequest.model_validate(body)
    if isinstance(body, dict):
        assert "query" in str(refused.value), "the refusal names the missing query"
