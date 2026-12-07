"""The HTTP-only parameters of a listing: ``id`` and ``fields`` parsed, ``cursor`` reserved (D-8, D-9, D-19, RISK-7)."""

import pytest
from linkml_runtime.linkml_model.meta import SlotDefinition

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    ListPlan,
)
from rdf_persistence.persistence.services.list_parameters import MAX_IRIS, http_list_request
from rdf_persistence.persistence.services.list_request import MAX_VALUES, list_request
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import TOY_SCHEMA

pytestmark = pytest.mark.spec("rp-service-api", "A listing takes any of several IRIs")

BASE = "https://example.org/books/"
PREFIX = "ex:"


def expand(text: str) -> str:
    """A stand-in for ``Documents.expand_iri``: one prefix, anything else as it is."""
    return BASE + text.removeprefix(PREFIX) if text.startswith(PREFIX) else text


@pytest.mark.spec("rp-service-api", "A listing filter takes any of several values of one slot")
def test_the_bound_of_distinct_values_is_one_for_ids_and_for_a_parameter():
    assert MAX_IRIS == MAX_VALUES == 50, "the id bound is the alias of the values bound"


@pytest.mark.spec("rp-service-api", "A listing filter takes any of several values of one slot")
@pytest.mark.parametrize(
    ("any_of", "dumped"),
    [
        pytest.param(None, False, id="without-any-of-no-key"),
        pytest.param(["a", "b"], True, id="with-any-of-held"),
    ],
)
def test_a_condition_dumps_any_of_only_when_set(any_of, dumped):
    condition = Condition(predicate="https://example.org/p", value="a", any_of=any_of)

    dump = condition.model_dump(mode="json", exclude_none=True)

    assert ("any_of" in dump) is dumped, "any_of is dumped only when set"
    assert dump.get("any_of") == any_of or not dumped, "the values are held in order"


@pytest.mark.spec("rp-service-api", "A listing filter takes any of several values of one slot")
def test_a_plan_dumps_any_of_only_when_set():
    condition = Condition(predicate="https://example.org/p", value="a", any_of=["a", "b"])
    plan = {"target": "https://example.org/T", "limit": 10, "offset": 0}

    without = ListPlan(**plan).model_dump(mode="json", exclude_none=True)
    held = ListPlan(**plan, any_of=[condition]).model_dump(mode="json", exclude_none=True)

    assert "any_of" not in without, "a plan without any_of dumps without the key"
    assert held["any_of"][0]["any_of"] == ["a", "b"], "a plan holds its any-of conditions"


def ids(*values: str) -> list[tuple[str, str]]:
    return [("id", value) for value in values]


@pytest.mark.parametrize(
    ("params", "iris"),
    [
        pytest.param([], None, id="no-id-asks-no-restriction"),
        pytest.param(ids(f"{BASE}3", f"{BASE}1"), [f"{BASE}3", f"{BASE}1"], id="in-order-sent"),
        pytest.param(ids(f"{BASE}1", f"{BASE}1"), [f"{BASE}1"], id="deduplicated"),
        pytest.param(ids("ex:2"), [f"{BASE}2"], id="compact-iri-expanded"),
        pytest.param(
            ids(*(f"{BASE}{n}" for n in range(MAX_IRIS)), f"{BASE}0"),
            [f"{BASE}{n}" for n in range(MAX_IRIS)],
            id="fifty-distinct-and-a-repeat",
        ),
    ],
)
def test_id_is_read_as_the_iris_asked_for(params, iris) -> None:
    assert http_list_request(params, expand).iris == iris, "the distinct absolute IRIs, as sent"


@pytest.mark.spec("rp-service-api", "A listing takes any of several IRIs", confidence="medium")
def test_id_and_the_reserved_names_are_not_filters() -> None:
    request = http_list_request([*ids(f"{BASE}1"), ("genre", "fiction"), ("limit", "2")], expand)
    assert [f.slot for f in request.filters or []] == ["genre"], "only genre is a filter"
    assert request.limit == 2, "the rest is read as any listing is"


@pytest.mark.parametrize(
    ("params", "reason"),
    [
        pytest.param(ids("dune"), "is not one", id="not-an-iri"),
        pytest.param(ids(""), "is not one", id="empty"),
        pytest.param(
            ids(*(f"{BASE}{n}" for n in range(MAX_IRIS + 1))), "at most", id="fifty-one-distinct"
        ),
        pytest.param([("id~", BASE)], "is the identifier", id="contains"),
        pytest.param([("absent", "id")], "is the identifier", id="absent"),
        pytest.param([("fields", "isbn"), ("fields", "genre")], "give it once", id="fields-twice"),
        pytest.param(
            [("fields", ""), ("cursor", "x"), ("cursor", "y")], "given once", id="cursor-twice"
        ),
        pytest.param(
            [("fields", ""), ("cursor", "x"), ("offset", "2")], "offset", id="cursor-with-offset"
        ),
        pytest.param([("cursor", "x"), ("cursor", "y")], "given once", id="full-body-cursor-twice"),
        pytest.param(
            [("cursor", "abc"), ("offset", "2")], "offset", id="full-body-cursor-with-offset"
        ),
    ],
)
def test_what_id_cannot_mean_fields_twice_and_a_cursor_given_twice_or_with_an_offset_are_bad_queries(
    params, reason
) -> None:
    with pytest.raises(BadQuery, match=reason):
        http_list_request(params, expand)


@pytest.mark.spec("rp-service-api", "A listing pages by cursor")
def test_a_cursor_is_read_on_any_listing() -> None:
    assert http_list_request([("fields", ""), ("cursor", "abc")], expand).cursor == "abc", (
        "a summary listing keeps the cursor as sent"
    )
    assert http_list_request([("cursor", "abc")], expand).cursor == "abc", (
        "a full-body listing keeps it too"
    )
    assert http_list_request([("fields", "")], expand).cursor is None, "none sent, none read"


@pytest.mark.spec("rp-service-api", "A listing answers summaries on request")
@pytest.mark.parametrize(
    ("params", "fields"),
    [
        pytest.param([], None, id="absent-is-full-bodies"),
        pytest.param([("fields", "")], [], id="empty-is-the-default-summary"),
        pytest.param([("fields", "isbn,written_by")], ["isbn", "written_by"], id="names-in-order"),
        pytest.param([("fields", " isbn , genre ")], ["isbn", "genre"], id="spaces-trimmed"),
        pytest.param([("fields", "isbn,isbn")], ["isbn"], id="a-name-given-twice-is-one"),
    ],
)
def test_fields_is_read_as_the_slots_asked_for(params, fields) -> None:  # D-8
    assert http_list_request(params, expand).fields == fields, (
        "none for full bodies, an empty list for the default summary, else the names"
    )


@pytest.mark.spec(
    "rp-service-api", "Reserved listing parameters bind HTTP listings only", "a slot named cursor"
)
def test_a_slot_named_cursor_is_still_filtered_by_a_find() -> None:  # RISK-7
    view = load_schema(TOY_SCHEMA)
    view.add_slot(SlotDefinition(name="cursor", range="string"))
    view.get_class("Book").slots.append("cursor")
    view.set_modified()
    plan = Listings(view).plan(view.get_class("Book"), list_request([("cursor", "x")]))
    assert [c.value for c in plan.conditions or []] == ["x"], (
        "the plan of a find filters on the slot: the parameter names bind HTTP listings only"
    )
