"""What a listing asks for and how it is read: the query string, the slots it may name, the typed values (PD-15)."""

import pytest
from linkml_runtime.linkml_model.meta import SlotDefinition, TypeDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, XSD, Literal, URIRef

from rdf_persistence.api.services.summaries import checked_sort
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.cursor import next_cursor, position_after
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListPlan,
    ListRequest,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.list_request import list_request, sort_keys
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.listing_query import items_of, total_of
from rdf_persistence.persistence.services.typed_values import typed_value
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_families import RESERVED, listable_slots
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    BOOK_CLASS,
    TENANT,
    TOY_SCHEMA,
    book_iri,
    dune,
    shelf_iri,
    toy_mapper,
)

pytestmark = pytest.mark.spec("rp-service-api", "Listings are filtered and paged")

SCHEMA_ORG = "http://schema.org/"
DCTERMS = "http://purl.org/dc/terms/"


@pytest.fixture(scope="module")
def view() -> SchemaView:
    return load_schema(TOY_SCHEMA)


@pytest.fixture(scope="module")
def listings(view) -> Listings:
    return Listings(view)


def test_no_parameters_ask_for_the_first_fifty_by_iri():
    assert list_request([]) == ListRequest(limit=50, offset=0, sort=None, filters=None), (
        "no parameters ask for the first fifty by IRI"
    )


def test_limit_offset_sort_and_filters_are_read_from_the_query_string():
    request = list_request(
        [("limit", "2"), ("offset", "4"), ("sort", "-label"), ("genre", "fiction"), ("isbn", "1")]
    )
    assert (request.limit, request.offset, request.sort) == (2, 4, "-label"), "the page and the key"
    assert request.filters == [
        Filter(slot="genre", value="fiction"),
        Filter(slot="isbn", value="1"),
    ], "everything else is a filter, in the order sent"


# TC-01: a name ending in "~" is a contains filter on the name without that last "~"
@pytest.mark.spec("rp-service-api", "Listings filter by a case-insensitive substring")
@pytest.mark.parametrize(
    ("param", "expected"),
    [
        (("label~", "dune"), Filter(slot="label", value="dune", contains=True)),
        (("label", "dune"), Filter(slot="label", value="dune", contains=False)),
        (("label~", "a=b"), Filter(slot="label", value="a=b", contains=True)),
        (("sort~", "x"), Filter(slot="sort", value="x", contains=True)),
        (("label~~", "x"), Filter(slot="label~", value="x", contains=True)),
    ],
    ids=[
        "contains",
        "equality",
        "value-with-equals",
        "reserved-name-after-strip",
        "only-last-tilde",
    ],
)
def test_a_name_ending_in_a_tilde_is_a_contains_filter(param, expected):
    assert list_request([param]).filters == [expected], (
        "the last ~ makes a contains filter; reserved names are compared before it is stripped"
    )


# Class: a limit that is not digits (abc); 0 and 201 are the range's boundaries
@pytest.mark.parametrize(
    "params",
    [
        [("limit", "0")],
        [("limit", "201")],
        [("limit", "abc")],
        [("limit", "2"), ("limit", "3")],
        [("offset", "-1")],
        [("offset", "x")],
        [("offset", "")],
        [("offset", "1"), ("offset", "2")],
        [("offset", "9007199254740992")],
        [("offset", "9223372036854775758")],
        [("sort", "label"), ("sort", "isbn")],
    ],
    ids=lambda p: "&".join(f"{k}={v}" for k, v in p),
)
def test_a_limit_offset_or_sort_that_is_not_one_valid_value_is_a_bad_query(params):
    with pytest.raises(BadQuery):
        list_request(params)


@pytest.mark.parametrize(
    "params",
    [[("limit", "1")], [("limit", "200")], [("offset", "0")], [("offset", "9007199254740991")]],
)
def test_the_bounds_of_limit_and_offset_are_allowed(params):
    list_request(params)


def test_the_slots_a_listing_may_name_are_those_of_the_type_that_are_not_bookkeeping_or_owned(view):
    names = set(listable_slots(view, view.get_class("Book")))
    assert {"label", "description", "isbn", "authors", "published", "genre"} <= names, (
        "the nameable slots include the plain ones of the type"
    )
    assert not names & {"id", "chapters", "creator", "contributor", "created", "modified"}, (
        "the identifier, the owned parts and the bookkeeping cannot be filtered on"
    )


@pytest.mark.parametrize(
    ("slot", "text", "expected"),
    [
        ("isbn", "978-0", Literal("978-0")),
        ("isbn", '"} ; DROP ALL ; #', Literal('"} ; DROP ALL ; #')),
        ("published", "2020-01-31", Literal("2020-01-31", datatype=XSD.date)),
        ("number", "12", Literal(12)),
        ("genre", "fiction", URIRef(f"{SCHEMA_ORG}Fiction")),
        ("scan_of", "https://example.org/a/b", URIRef("https://example.org/a/b")),
    ],
)
def test_a_value_is_typed_by_the_range_of_its_slot(view, slot, text, expected):
    assert typed_value(view, view.get_slot(slot), text) == expected, (
        "the value is typed by the range of its slot"
    )


# Classes: an IRI with no scheme ("relative/path"), one with a character IRIs forbid ("<")
@pytest.mark.parametrize(
    ("slot", "text"),
    [
        ("published", "yesterday"),
        ("published", "2020-13-01"),
        ("number", "twelve"),
        ("number", "1.5"),
        ("genre", "horror"),
        ("genre", "Fiction"),
        ("genre", f"{SCHEMA_ORG}Fiction"),
        ("scan_of", "relative/path"),
        ("scan_of", "urn:x:a<b"),
    ],
)
def test_a_value_the_range_cannot_hold_is_a_bad_query(view, slot, text):
    with pytest.raises(BadQuery):
        typed_value(view, view.get_slot(slot), text)


@pytest.mark.spec(
    "rp-service-api", "A listing filter reads a compact IRI as a body does", confidence="medium"
)
@pytest.mark.parametrize(
    ("text", "queried"),
    [
        ("https://example.org/a b", True),  # RFC 3987 ucschar: a Unicode space is allowed
        ("https://example.org/a b", False),  # an ASCII space is not
    ],
)
def test_a_filter_iri_with_a_unicode_space_is_queried_and_an_ascii_space_is_refused(
    view, text, queried
):  # T14
    slot = view.get_slot("scan_of")
    if queried:
        assert typed_value(view, slot, text) == URIRef(text), (
            "a filter IRI with a non-ASCII space is queried as it is"
        )
    else:
        with pytest.raises(BadQuery):
            typed_value(view, slot, text)


def plan_of(listings, view, *params, hidden=()):
    return listings.plan(view.get_class("Book"), list_request(list(params)), hidden)


def test_the_plan_of_a_listing_carries_the_typed_filters_the_sort_and_the_page(listings, view):
    plan = plan_of(listings, view, ("genre", "poetry"), ("sort", "-published"), ("limit", "3"))
    assert [(c.predicate, c.value, c.reference) for c in plan.conditions or []] == [
        (f"{SCHEMA_ORG}genre", f"{SCHEMA_ORG}Poetry", True)
    ], "the plan carries the typed filter with its reference"
    assert plan.sort_by == "http://purl.org/dc/terms/issued", "the predicate of the slot"
    assert plan.descending, "a minus sign sorts downwards"
    assert plan.limit == 3, "the plan carries the page size"
    assert plan.offset == 0, "the plan carries the page offset"


def test_without_a_sort_key_the_listing_is_by_iri_ascending(listings, view):
    plan = plan_of(listings, view)
    assert plan.sort_by is None, "the plan sorts by the identifier"
    assert plan.descending is False, "the plan sorts ascending"


def test_the_identifier_sorts_by_iri_in_the_direction_asked(listings, view):
    plan = plan_of(listings, view, ("sort", "-id"))
    assert plan.sort_by is None, "the plan sorts by the identifier"
    assert plan.descending is True, "the plan sorts descending"


STAMP_SORT = "A listing sorts by an aggregate's creation and modification times"


@pytest.mark.spec("rp-service-api", STAMP_SORT)
@pytest.mark.parametrize(
    ("key", "predicate", "descending"),
    [
        ("created", f"{DCTERMS}created", False),
        ("-created", f"{DCTERMS}created", True),
        ("modified", f"{DCTERMS}modified", False),
        ("-modified", f"{DCTERMS}modified", True),
    ],
)
def test_a_stamp_is_a_sort_key_read_on_the_graph(listings, view, key, predicate, descending):
    plan = plan_of(listings, view, ("sort", key))
    assert plan.sort_by == predicate, "the plan sorts by the stamp's predicate"
    assert plan.descending is descending, "a minus sign sorts downwards"
    assert plan.sort_on_graph is True, "the stamp is read on the aggregate's graph"


@pytest.mark.spec("rp-service-api", STAMP_SORT)
def test_a_listable_slot_named_like_a_stamp_is_sorted_as_a_slot():
    named = load_schema(TOY_SCHEMA)
    named.add_slot(SlotDefinition(name="created", range="string", slot_uri="urn:ex:created"))
    named.get_class("Book").slots.append("created")
    named.set_modified()
    plan = plan_of(Listings(named), named, ("sort", "-created"))
    assert plan.sort_by == "urn:ex:created", "the slot wins over the stamp"
    assert plan.sort_on_graph is None, "a slot is read on the aggregate, not its graph"


@pytest.mark.spec("rp-service-api", STAMP_SORT)
def test_a_slot_sort_and_the_identifier_leave_sort_on_graph_unset(listings, view):
    assert plan_of(listings, view, ("sort", "label")).sort_on_graph is None, "a slot"
    assert plan_of(listings, view, ("sort", "id")).sort_on_graph is None, "the identifier"


@pytest.mark.spec("rp-service-api", STAMP_SORT)
@pytest.mark.parametrize("key", ["created", "modified"])
def test_a_filter_on_a_stamp_is_still_refused(listings, view, key):
    with pytest.raises(BadQuery):
        plan_of(listings, view, (key, "2026-01-01"))


@pytest.mark.spec("rp-service-api", STAMP_SORT)
def test_checked_sort_passes_the_stamps(view):
    for key in ("created", "-modified"):
        checked_sort(view, view.get_class("Book"), key, frozenset())


@pytest.mark.spec("rp-service-api", STAMP_SORT)
def test_the_sort_keys_name_the_stamps_up_and_down_unless_a_slot_has_the_name(view):
    keys = sort_keys(view, view.get_class("Book"))
    assert {"created", "-created", "modified", "-modified"} <= set(keys), "the stamps are keys"
    named = load_schema(TOY_SCHEMA)
    named.add_slot(SlotDefinition(name="created", range="string"))
    named.get_class("Book").slots.append("created")
    named.set_modified()
    assert sort_keys(named, named.get_class("Book")).count("created") == 1, "the slot's key, once"


@pytest.mark.parametrize(
    "params",
    [
        [("colour", "red")],
        [("creator", "https://example.org/people/ada")],
        [("chapters", "x")],
        [("id", "https://example.org/x")],
        [("genre", "horror")],
        [("sort", "colour")],
        [("sort", "-creator")],
        [("sort", "chapters")],
        [("sort", "")],
        [("sort", "-")],
        [("sort", "--label")],
        [("authors", "a"), ("shade", "x")],
    ],
    ids=lambda p: "&".join(f"{k}={v}" for k, v in p),
)
def test_a_slot_the_type_does_not_offer_is_a_bad_query(listings, view, params):
    with pytest.raises(BadQuery):
        plan_of(listings, view, *params)


# TC-03: a contains filter on a slot that is no string slot, on no slot, or with no text
@pytest.mark.spec("rp-service-api", "Listings filter by a case-insensitive substring")
@pytest.mark.parametrize(
    "params",
    [
        [("published~", "19")],
        [("genre~", "fic")],
        [("shelf~", "x")],
        [("workflow_status~", "x")],
        [("nope~", "x")],
        [("~", "x")],
        [("label~~", "x")],
        [("label~", "")],
    ],
    ids=lambda p: "&".join(f"{k}={v}" for k, v in p),
)
def test_a_contains_filter_that_cannot_be_planned_is_a_bad_query(listings, view, params):
    with pytest.raises(BadQuery):
        plan_of(listings, view, *params)


# PD-16: a language string cannot be filtered on, by "=" or "~"; a string slot still can
@pytest.mark.spec(
    "rp-service-api",
    "A language tag is never dropped",
    "a listing filter on a language-string slot",
    part=True,
)
@pytest.mark.parametrize(
    ("param", "refused"),
    [
        (("titles", "Dune"), True),
        (("titles~", "dun"), True),
        (("label", "Dune"), False),
        (("label~", "dun"), False),
    ],
    ids=["equals-on-lang", "contains-on-lang", "equals-on-string", "contains-on-string"],
)
def test_a_filter_on_a_language_string_slot_is_a_bad_query_naming_the_slot(
    listings, view, param, refused
):
    if not refused:
        assert plan_of(listings, view, param).conditions, "a string slot is filtered on as before"
        return
    with pytest.raises(BadQuery) as raised:
        plan_of(listings, view, param)
    assert "titles" in str(raised.value), "the message names the slot"
    assert "language string" in str(raised.value), "the message says why"


@pytest.fixture(scope="module")
def derived_view() -> SchemaView:
    """The toy schema with a type derived from ``lang_string`` and a ``subtitles`` slot of it on ``Book``."""
    derived = load_schema(TOY_SCHEMA)
    derived.add_type(TypeDefinition(name="Subtitle", typeof="lang_string"))
    derived.add_slot(SlotDefinition(name="subtitles", range="Subtitle", multivalued=True))
    derived.get_class("Book").slots.append("subtitles")
    derived.set_modified()
    return derived


# PD-16, W2: a type derived from lang_string is refused as lang_string itself is
@pytest.mark.spec("rp-service-api", "A language tag is never dropped")
@pytest.mark.parametrize("param", [("subtitles", "Dune"), ("subtitles~", "dun")], ids=["=", "~"])
def test_a_filter_on_a_slot_of_a_type_derived_from_lang_string_is_a_bad_query_naming_the_slot(
    derived_view, param
):
    with pytest.raises(BadQuery) as raised:
        plan_of(Listings(derived_view), derived_view, param)
    assert "subtitles" in str(raised.value), "the message names the slot"
    assert "language string" in str(raised.value), "the message says why"


@pytest.mark.spec("rp-service-api", "Listings filter by a case-insensitive substring")
def test_a_contains_filter_keeps_its_text_as_sent_in_the_plan(listings, view):
    plan = plan_of(listings, view, ("label~", "DUNE"), ("genre", "fiction"))
    assert [(c.value, c.contains, c.reference, c.datatype) for c in plan.conditions or []] == [
        ("DUNE", True, False, None),
        (f"{SCHEMA_ORG}Fiction", False, True, None),
    ], "the text is not typed or folded; the equality filter is unchanged"


MATCH = "A listing matches a text in any of several string slots"


def matching(listings, view, slots, text="dun", *params):
    request = list_request(list(params)).model_copy(
        update={"match_text": text, "match_slots": slots}
    )
    return listings.plan(view.get_class("Book"), request, [])


@pytest.mark.spec("rp-service-api", MATCH)
def test_the_plan_of_a_text_match_holds_one_contains_condition_per_slot_apart_from_the_conditions(
    listings, view
):
    plan = matching(listings, view, ["label", "description"], "DUN", ("genre", "fiction"))
    assert [(c.value, c.contains, c.via) for c in plan.match_any or []] == [
        ("DUN", True, None),
        ("DUN", True, None),
    ], "one contains condition per slot, the text as sent"
    assert len({c.predicate for c in plan.match_any or []}) == 2, "two slots, two predicates"
    assert [c.reference for c in plan.conditions or []] == [True], "the filters are left alone"


@pytest.mark.spec("rp-service-api", MATCH, "a slot that cannot be searched", part=True)
@pytest.mark.parametrize("slot", ["nope", "published", "titles", "sequel_of.label"])
def test_a_slot_that_cannot_be_searched_is_a_bad_query_naming_it_and_q_in(listings, view, slot):
    with pytest.raises(BadQuery) as raised:
        matching(listings, view, ["label", slot])
    assert slot in str(raised.value), "the message names the slot"
    assert "q_in" in str(raised.value), "and the parameter"


def test_a_slot_name_is_matched_exactly_not_as_a_pattern(listings, view):
    for name in ("Label", "label ", "la.el", "label}"):
        with pytest.raises(BadQuery):
            plan_of(listings, view, (name, "x"))


def test_a_literal_filter_keeps_its_datatype_in_the_plan(listings, view):
    plan = plan_of(listings, view, ("published", "2020-01-31"), ("isbn", "978"))
    assert [(c.value, c.datatype, c.reference) for c in plan.conditions or []] == [
        ("2020-01-31", str(XSD.date), False),
        ("978", None, False),
    ], "the literal filters keep their datatypes"


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", confidence="medium")
def test_the_graphs_hidden_from_the_caller_are_in_the_plan(listings, view):
    plan = plan_of(listings, view, hidden=["https://example.org/g"])
    assert plan.hidden_graphs == ["https://example.org/g"], (
        "the plan carries the graphs hidden from the caller"
    )


@pytest.mark.spec("rp-service-api", "A listing filters by the collections that hold its aggregates")
def test_the_plan_carries_the_membership_asked_and_leaves_its_resolution_to_the_caller(
    listings, view
):
    shelf = "https://example.org/t1/shelf/a1"
    request = ListRequest(held_by=shelf, not_held_by=shelf + "x", held_deep=True)
    plan = listings.plan(view.get_class("Book"), request)
    assert (plan.held_by, plan.not_held_by, plan.held_deep) == (shelf, shelf + "x", True), (
        "the plan carries the membership as asked"
    )
    assert (plan.held_iris, plan.excluded_iris) == (None, None), "resolving it is not the plan's"


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", confidence="medium")
def test_the_mapper_and_the_listing_hold_a_value_as_the_same_term(view):
    """One rule makes the term of a value: what the mapper writes, a filter on it matches."""
    mapped = toy_mapper().to_graph(dune("https://example.org/library/books/1"))
    stored = {o for _, _, o in mapped}
    book = view.get_class("Book")
    slots = listable_slots(view, book)
    for name, text in [("genre", "fiction"), ("authors", "Herbert")]:
        assert typed_value(view, slots[name], text) in stored, f"a filter on {name} matches"


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged")
def test_a_request_and_a_plan_carry_the_text_match():
    """search-in-list-screens D-1: one text, the slots it is sought in, one contains condition per slot."""
    request = ListRequest(match_text="f", match_slots=["label"])
    assert (request.match_text, request.match_slots) == ("f", ["label"]), (
        "the request carries q and q_in"
    )
    condition = Condition(predicate=f"{SCHEMA_ORG}name", value="f", contains=True)
    plan = ListPlan(
        target=f"{SCHEMA_ORG}Book",
        targets=[f"{SCHEMA_ORG}Book"],
        limit=50,
        offset=0,
        match_any=[condition],
    )
    assert plan.match_any == [condition], "the plan carries one contains condition per slot"


def test_the_sort_keys_are_the_identifier_and_the_listable_slots_up_and_down(view):
    keys = sort_keys(view, view.get_class("Book"))
    assert keys[0] == "id", "the identifier orders by IRI"
    assert "-id" in keys, "the identifier orders by IRI"
    assert {"label", "published", "-label", "-published"} <= set(keys), (
        "the sort keys include the listable slots in both directions"
    )
    assert not {"chapters", "-chapters"} & set(keys), "no owned part"
    # the stamps are keys since listing-queries 1.3: two names, each up and down
    assert (
        len(keys) == len(set(keys)) == 2 * (len(listable_slots(view, view.get_class("Book"))) + 3)
    ), (
        "the sort keys are unique and cover every listable slot both ways, the identifier and the stamps"
    )


# DEC-5, D-3: absent=<slot> asks for the aggregates with no value for the slot
@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot")
def test_each_absent_parameter_is_an_absence_filter_on_the_slot_it_names():
    request = list_request([("absent", "published"), ("absent", "authors"), ("label", "x")])
    assert request.filters == [
        Filter(slot="label", value="x"),
        Filter(slot="published", value="", absent=True),
        Filter(slot="authors", value="", absent=True),
    ], "absent is reserved: each value names a slot; the other parameters stay filters, first"


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot")
def test_absent_is_a_reserved_name_so_a_slot_called_absent_is_not_listable(view):
    assert {"absent"} <= RESERVED, "absent is reserved like sort"
    assert "absent" not in listable_slots(view, view.get_class("Book")), "no slot named absent"


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot")
def test_an_absence_filter_becomes_an_absent_condition_that_is_never_typed(listings, view):
    plan = plan_of(listings, view, ("absent", "published"), ("absent", "genre"))
    published = str(view.get_uri(view.get_slot("published"), expand=True))
    assert [(c.predicate, c.value, c.absent, c.contains, c.reference) for c in plan.conditions] == [
        (published, "", True, False, False),
        (f"{SCHEMA_ORG}genre", "", True, False, False),
    ], "the empty value is not typed (an enum would refuse it); the condition is absent"


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot", "an unknown slot")
@pytest.mark.parametrize(
    "params",
    [
        [("absent", "nosuch")],  # E11
        [("absent", "")],  # E13
        [("absent~", "label")],  # E16: a contains filter on the reserved name
        [("absent", "id")],
        [("absent", "chapters")],
    ],
    ids=lambda p: "&".join(f"{k}={v}" for k, v in p),
)
def test_an_absence_filter_on_a_slot_the_type_does_not_offer_is_a_bad_query(listings, view, params):
    with pytest.raises(BadQuery, match="has no slot"):
        plan_of(listings, view, *params)


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot")
def test_a_filter_that_is_both_contains_and_absent_is_a_bad_query(listings, view):  # E17
    request = ListRequest(filters=[Filter(slot="label", value="", contains=True, absent=True)])
    with pytest.raises(BadQuery):
        listings.plan(view.get_class("Book"), request)


# reference-filters D-4: a dotted filter resolves hop by hop; the Condition carries the hops as `via`
LIB = "https://example.org/ns/library#"
SKOS_LABEL = "http://www.w3.org/2004/02/skos/core#prefLabel"


def conditions_of(listings, view, *params, cls="Book"):
    plan = listings.plan(view.get_class(cls), list_request(list(params)))
    assert plan.conditions is not None, "the filters became conditions"
    assert len(plan.conditions) == len(params), "one condition per filter"
    return plan.conditions


@pytest.mark.spec("rp-service-api", "A listing filters through references", "two references")
def test_a_path_filter_resolves_to_a_condition_on_its_last_slot_with_the_hops_as_via(
    listings, view
):
    [one] = conditions_of(listings, view, ("written_by.label", "Frank Herbert"))  # S1
    assert (one.predicate, one.value, one.contains, one.reference, one.via) == (
        SKOS_LABEL,
        "Frank Herbert",
        False,
        False,
        [f"{LIB}writtenBy"],
    ), "S1: the last segment's predicate and value, the hop's predicate in via"
    [sequel] = conditions_of(listings, view, ("sequel_of.written_by", "https://example.org/a/1"))
    assert (sequel.predicate, sequel.reference, sequel.via) == (
        f"{LIB}writtenBy",
        True,
        [f"{LIB}sequelOf"],
    ), "S3: the last segment is a reference equality, one hop"
    [contains] = conditions_of(listings, view, ("written_by.label~", "herb"))
    assert (contains.contains, contains.value, contains.via) == (
        True,
        "herb",
        [f"{LIB}writtenBy"],
    ), "S6: contains on the last hop"
    [two] = conditions_of(listings, view, ("sequel_of.written_by.label", "x"))
    assert two.via == [f"{LIB}sequelOf", f"{LIB}writtenBy"], "S3b: two hops, in order"
    [three] = conditions_of(listings, view, ("sequel_of.sequel_of.written_by.label", "x"))
    assert len(three.via or []) == 3, "S3b: three hops is the cap and is accepted"
    [plain] = conditions_of(listings, view, ("label", "Dune"))
    assert not plain.via, "a filter without a dot has no via"


@pytest.mark.spec(
    "rp-service-api", "A listing filters through references", "a path that is not one"
)
def test_a_filter_through_an_abstract_range_sees_only_the_slots_the_range_declares(listings, view):
    with pytest.raises(BadQuery, match="LendingItem has no slot 'label'"):  # S2b
        listings.plan(view.get_class("Loan"), list_request([("lends.label", "X")]))


@pytest.mark.spec("rp-service-api", "A listing filters through references")
def test_two_filters_on_the_same_path_are_two_independent_path_conditions(listings, view):
    conditions = conditions_of(listings, view, ("written_by.label", "x"), ("written_by.label", "y"))
    assert [(c.value, c.via) for c in conditions] == [
        ("x", [f"{LIB}writtenBy"]),
        ("y", [f"{LIB}writtenBy"]),
    ], "E13: two path conditions; each is rendered with its own variables (DEC-4)"


def _path_params(params):
    return "&".join(f"{k}={x}" for k, x in params)


@pytest.mark.spec(
    "rp-service-api", "A listing filters through references", "a path that is not one"
)
@pytest.mark.parametrize(
    ("params", "message"),
    [
        ([("nosuch.label", "x")], "Book has no slot 'nosuch'"),  # E2
        ([("isbn.x", "1")], "Book slot 'isbn' is not a reference to an aggregate"),  # E3
        ([("chapters.number", "1")], "Book has no slot 'chapters'"),  # E4
        (
            [("sequel_of.sequel_of.sequel_of.sequel_of.isbn", "1")],
            "a filter crosses at most 3 references",
        ),  # E5
        ([("written_by..label", "x")], "has an empty segment"),  # E6
        ([("written_by.", "x")], "has an empty segment"),  # E6
        ([(".label", "x")], "has an empty segment"),  # E6
        ([("written_by.id", "https://example.org/a/1")], "Author has no slot 'id'"),  # E7
        ([("written_by.label~", "")], "needs at least one character"),  # E8
        ([("absent", "written_by.label")], "absent takes a slot of Book, not a path"),  # E9
        ([("absent", "nosuch.label")], "absent takes a slot of Book, not a path"),  # E9: first
        ([("sort", "written_by.label")], "has no slot 'written_by.label'"),  # E10
        ([("written_by.published", "2020-01-01")], "Author has no slot 'published'"),  # E12
    ],
    ids=lambda v: _path_params(v) if isinstance(v, list) else None,
)
def test_a_path_filter_that_cannot_be_resolved_is_a_bad_query_that_says_why(
    listings, view, params, message
):
    with pytest.raises(BadQuery, match=message):
        plan_of(listings, view, *params)


def _book_with_slot(name: str, range_: str) -> tuple[SchemaView, Listings]:
    view = load_schema(TOY_SCHEMA)
    view.add_slot(SlotDefinition(name, range=range_))
    view.get_class("Book").slots.append(name)
    view.set_modified()
    return view, Listings(view)


@pytest.mark.spec(
    "rp-service-api", "A listing filters through references", "a path that is not one"
)
def test_a_filter_through_a_reference_in_another_database_is_a_bad_query():  # E11
    view, listings = _book_with_slot("template", "Template")
    with pytest.raises(BadQuery, match="Book slot 'template' refers to the application database"):
        plan_of(listings, view, ("template.label", "x"))


@pytest.mark.spec(
    "rp-service-api", "A listing filters through references", "a path that is not one"
)
@pytest.mark.parametrize(
    ("range_", "slot_name"),
    [("Library", "home_library"), ("Chapter", "chapter_ref")],
    ids=["tenant-root", "not-an-aggregate-root"],
)
def test_a_hop_whose_range_is_the_tenant_root_or_no_aggregate_is_a_bad_query(range_, slot_name):
    view, listings = _book_with_slot(slot_name, range_)  # E16
    with pytest.raises(
        BadQuery, match=f"Book slot '{slot_name}' is not a reference to an aggregate"
    ):
        plan_of(listings, view, (f"{slot_name}.label", "x"))


# listing-curie-filter PD-2 / TC-2: `plan` expands the value of an IRI equality filter, given an expander
FULL = "https://example.org/a/1"


class RecordingExpander:
    """A fake expander: maps the one compact value it knows to a full IRI and records what it was given."""

    def __init__(self) -> None:
        self.given: list[str] = []

    def __call__(self, text: str) -> str:
        self.given.append(text)
        return FULL if text == "ex:1" else text


@pytest.mark.spec("rp-service-api", "A listing filter reads a compact IRI as a body does")
@pytest.mark.parametrize(
    ("filter_", "value", "given"),
    [
        (Filter(slot="workflow_status", value="ex:1"), FULL, ["ex:1"]),
        (Filter(slot="sequel_of", value="ex:1"), FULL, ["ex:1"]),
        (Filter(slot="written_by", value="ex:1"), FULL, ["ex:1"]),
        (Filter(slot="sequel_of.workflow_status", value="ex:1"), FULL, ["ex:1"]),
        (Filter(slot="sequel_of.written_by", value="ex:1"), FULL, ["ex:1"]),
        (Filter(slot="label", value="ex:1"), "ex:1", []),
        (Filter(slot="genre", value="fiction"), f"{SCHEMA_ORG}Fiction", []),
        (Filter(slot="label", value="ex:1", contains=True), "ex:1", []),
        (Filter(slot="workflow_status", value="", absent=True), "", []),
    ],
    ids=[
        "uri",
        "reference",
        "reference-written-by",
        "path-end-uri",
        "path-end-reference",
        "string",
        "enum",
        "contains",
        "absent",
    ],
)
def test_plan_expands_only_the_value_of_an_iri_equality_filter(
    listings, view, filter_, value, given
):
    expander = RecordingExpander()
    request = ListRequest(limit=50, offset=0, filters=[filter_])
    plan = listings.plan(view.get_class("Book"), request, expand_iri=expander)
    assert plan.conditions is not None, "the filter became a condition"
    assert plan.conditions[0].value == value, (
        "the value is expanded only for an IRI equality filter"
    )
    assert expander.given == given, "the expander is asked only for the value it may expand"
    bare = listings.plan(view.get_class("Book"), request)
    assert bare.conditions is not None, "the filter became a condition without an expander"
    expected = "ex:1" if value == FULL else value
    assert bare.conditions[0].value == expected, "without an expander nothing is expanded"


@pytest.mark.spec("rp-service-api", "A listing filter reads a compact IRI as a body does")
def test_each_value_of_a_repeated_iri_filter_is_expanded_alone(listings, view):
    expander = RecordingExpander()
    request = ListRequest(
        limit=50,
        offset=0,
        filters=[
            Filter(slot="workflow_status", value="ex:1"),
            Filter(slot="workflow_status", value="urn:x:2"),
        ],
    )
    plan = listings.plan(view.get_class("Book"), request, expand_iri=expander)
    assert [c.value for c in plan.conditions or []] == [FULL, "urn:x:2"], "each value is expanded"
    assert expander.given == ["ex:1", "urn:x:2"], "the expander is asked once per value"


@pytest.mark.spec("rp-service-api", "A collection filter is joined inside the listing query")
def test_a_plan_takes_a_member_join_for_each_collection_filter():
    bare = ListPlan(target=SCHEMA_ORG + "Book", limit=50, offset=0)
    assert (bare.held_join, bare.excluded_join) == (None, None), "both joins default to none"
    source = MemberSource(source_collection="urn:x:shelf", source_graph="urn:x:shelf/graph")
    join = MemberJoin(join_sources=[source])
    plan = ListPlan(
        target=SCHEMA_ORG + "Book", limit=50, offset=0, held_join=join, excluded_join=join
    )
    assert (plan.held_join, plan.excluded_join) == (join, join), "the plan takes both joins"
    assert join.join_sources == [source], "a join holds its sources"


@pytest.mark.spec("rp-service-api", "A collection filter is joined inside the listing query")
def test_a_member_join_takes_the_rule_and_the_structure():
    bare = MemberSource(source_collection="urn:x:shelf", source_graph="urn:x:shelf/graph")
    assert (bare.source_names, bare.rule_targets, bare.rule_conditions) == (None, None, None), (
        "a source defaults to no names flag and no rule"
    )
    assert MemberJoin(join_sources=[bare]).join_structure is None, "no structure by default"
    condition = Condition(predicate=SCHEMA_ORG + "genre", value="poetry")
    source = bare.replaced(
        source_names=True, rule_targets=[SCHEMA_ORG + "Book"], rule_conditions=[condition]
    )
    assert (source.source_names, source.rule_conditions) == (True, [condition]), "the rule is held"
    assert [str(t) for t in source.rule_targets or []] == [SCHEMA_ORG + "Book"], "the targets"
    join = MemberJoin(join_sources=[source], join_structure=["urn:x:sub"])
    assert [str(s) for s in join.join_structure or []] == ["urn:x:sub"], "the structure is held"


JOINED = "A collection filter is joined inside the listing query"


@pytest.fixture
async def shelved():
    """Books 1 to 5 and a shelf naming books 1, 2 and 3: the store and a session on it."""
    store = FakeStore()
    listed = Listings(load_schema(TOY_SCHEMA))
    async with fake_session(store, tenant_iri=TENANT, listings=listed) as session:
        for n in range(1, 6):
            await session.add_graph(book_iri(n), [(URIRef(book_iri(n)), RDF.type, BOOK_CLASS)])
        named = ", ".join(term(URIRef(book_iri(n))) for n in (1, 2, 3))
        await store.update(
            FAKE_DATABASE,
            f"INSERT DATA {{ GRAPH {term(graph_iri(shelf_iri(1)))} "
            f"{{ {term(URIRef(shelf_iri(1)))} {term(v.HAS_PART)} {named} }} }}",
        )
        yield store, session


def joined_plan(listings, view, side: str, hidden=(), limit=10) -> ListPlan:
    source = MemberSource(source_collection=shelf_iri(1), source_graph=str(graph_iri(shelf_iri(1))))
    plan = plan_of(listings, view, ("limit", str(limit)), hidden=hidden)
    return plan.model_copy(update={side: MemberJoin(join_sources=[source])})


async def walked(session, plan: ListPlan) -> tuple[list[list[str]], set[int]]:
    """The roots of each keyset page to the last one, and the totals the pages state."""
    pages, totals, after = [], set(), None
    while True:
        page = await session.catalogue.page(plan.replaced(after=after))
        pages.append([str(root) for root, _ in page.items])
        totals.add(page.total)
        if page.next_after is None:
            return pages, totals
        after = position_after(next_cursor(plan, page.next_after), plan)


@pytest.mark.spec("rp-service-api", JOINED, "a plain shelf is joined")
@pytest.mark.parametrize(
    ("side", "pages", "total"),
    [("held_join", [[1, 2], [3]], 3), ("excluded_join", [[4], [5]], 2)],
    ids=["held", "excluded"],
)
async def test_a_joined_listing_pages_and_counts(shelved, listings, view, side, pages, total):
    _, session = shelved
    plan = joined_plan(listings, view, side, limit=len(pages[0]))
    expected = [[book_iri(n) for n in page] for page in pages]
    assert await walked(session, plan) == (expected, {total}), "the pages by cursor and the total"
    answer = await session.page(plan)
    assert [str(root) for root, _ in items_of(answer, plan)] == expected[0], "the CONSTRUCT page"
    assert total_of(answer, plan) == total, "the CONSTRUCT total"


@pytest.mark.spec("rp-service-api", JOINED, "the join answers as the member list")
@pytest.mark.parametrize(
    ("side", "numbers"),
    [("held_join", [2, 3]), ("excluded_join", [1, 4, 5])],
    ids=["held", "excluded"],
)
async def test_a_member_whose_own_graph_is_hidden_is_neither_held_nor_left_out(
    shelved, listings, view, side, numbers
):
    store, session = shelved
    root, extra = URIRef(book_iri(1)), URIRef("https://example.org/second-graph")
    await store.update(
        FAKE_DATABASE,
        f"INSERT DATA {{ GRAPH {term(extra)} {{ {term(root)} {term(RDF.type)} "
        f"{term(BOOK_CLASS)} }} "
        f"GRAPH {term(DEFAULT_IRIS.registry(TENANT))} {{ {term(extra)} {term(v.REGISTRY_KIND)} "
        f"{term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ; "
        f"{term(v.REGISTRY_OWNED_BY)} {term(root)} }} }}",
    )
    plan = joined_plan(listings, view, side, hidden=[str(graph_iri(str(root)))])
    expected = ([[book_iri(n) for n in numbers]], {len(numbers)})
    assert await walked(session, plan) == expected, "book 1 is listed, and counts as no member"


GENRE = URIRef(f"{SCHEMA_ORG}genre")
POETRY = Condition(predicate=str(GENRE), value="poetry")


async def give_poetry(store, graph: URIRef, root: URIRef) -> None:
    await store.update(
        FAKE_DATABASE,
        f"INSERT DATA {{ GRAPH {term(graph)} {{ {term(root)} {term(GENRE)} "
        f"{term(Literal('poetry'))} }} }}",
    )


def ruled_plan(listings, view, side: str, *shelves: int, hidden=(), limit=10) -> ListPlan:
    """A plan whose join reads the ``shelves``, each ruled: books of genre poetry."""
    sources = [
        MemberSource(
            source_collection=shelf_iri(n),
            source_graph=str(graph_iri(shelf_iri(n))),
            rule_targets=[str(BOOK_CLASS)],
            rule_conditions=[POETRY],
        )
        for n in shelves
    ]
    plan = plan_of(listings, view, ("limit", str(limit)), hidden=hidden)
    return plan.model_copy(update={side: MemberJoin(join_sources=sources)})


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
@pytest.mark.parametrize(
    ("side", "pages", "total"),
    [("held_join", [[1, 4], [5]], 3), ("excluded_join", [[2, 3]], 2)],
    ids=["held", "excluded"],
)
async def test_a_ruled_source_holds_its_matches_once_each(
    shelved, listings, view, side, pages, total
):
    store, session = shelved
    for n in (1, 4, 5):
        await give_poetry(store, graph_iri(book_iri(n)), URIRef(book_iri(n)))
    # Two ruled sources that match the same books; neither shelf names one (shelf 1 is left out).
    plan = ruled_plan(listings, view, side, 2, 3, limit=len(pages[0]))
    expected = [[book_iri(n) for n in page] for page in pages]
    assert await walked(session, plan) == (expected, {total}), "the pages by cursor and the total"
    answer = await session.page(plan)
    assert [str(root) for root, _ in items_of(answer, plan)] == expected[0], "the CONSTRUCT page"
    assert total_of(answer, plan) == total, "the CONSTRUCT total"


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
@pytest.mark.parametrize(
    ("side", "hide", "numbers"),
    [
        ("held_join", True, []),
        ("held_join", False, [2]),
        ("excluded_join", True, [1, 2, 3, 4, 5]),
        ("excluded_join", False, [1, 3, 4, 5]),
    ],
    ids=["held-hidden", "held-shown", "excluded-hidden", "excluded-shown"],
)
async def test_a_rule_met_only_in_a_hidden_second_graph_holds_nothing(
    shelved, listings, view, side, hide, numbers
):
    store, session = shelved
    root, extra = URIRef(book_iri(2)), URIRef("https://example.org/second-graph")
    await store.update(
        FAKE_DATABASE,
        f"INSERT DATA {{ GRAPH {term(extra)} {{ {term(root)} {term(RDF.type)} "
        f"{term(BOOK_CLASS)} }} "
        f"GRAPH {term(DEFAULT_IRIS.registry(TENANT))} {{ {term(extra)} {term(v.REGISTRY_KIND)} "
        f"{term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ; "
        f"{term(v.REGISTRY_OWNED_BY)} {term(root)} }} }}",
    )
    await give_poetry(store, extra, root)
    plan = ruled_plan(listings, view, side, 2, hidden=[str(extra)] if hide else [])
    expected = ([[book_iri(n) for n in numbers]], {len(numbers)})
    assert await walked(session, plan) == expected, "only a shown graph can meet the rule"


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
@pytest.mark.parametrize(
    ("side", "numbers"),
    [("held_join", [1, 2, 3, 4]), ("excluded_join", [5])],
    ids=["held", "excluded"],
)
async def test_a_member_named_and_ruled_is_listed_once(shelved, listings, view, side, numbers):
    store, session = shelved
    for n in (1, 4):
        await give_poetry(store, graph_iri(book_iri(n)), URIRef(book_iri(n)))
    plan = ruled_plan(listings, view, side, 1)
    expected = ([[book_iri(n) for n in numbers]], {len(numbers)})
    assert await walked(session, plan) == expected, "book 1, named and ruled, counts once"


@pytest.mark.spec("rp-service-api", JOINED, "a deep listing of collections")
@pytest.mark.parametrize(
    ("side", "numbers"),
    [("held_join", [3]), ("excluded_join", [2, 4])],
    ids=["held", "excluded"],
)
async def test_the_structure_is_neither_held_nor_left_out(shelved, listings, view, side, numbers):
    store, session = shelved
    plan = listings.plan(view.get_class("Shelf"), list_request([]))
    for n in (2, 3, 4):
        await session.add_graph(
            shelf_iri(n), [(URIRef(shelf_iri(n)), RDF.type, URIRef(plan.target))]
        )
    named = ", ".join(term(URIRef(shelf_iri(n))) for n in (2, 3))
    await store.update(
        FAKE_DATABASE,
        f"INSERT DATA {{ GRAPH {term(graph_iri(shelf_iri(1)))} "
        f"{{ {term(URIRef(shelf_iri(1)))} {term(v.HAS_PART)} {named} }} }}",
    )
    source = MemberSource(source_collection=shelf_iri(1), source_graph=str(graph_iri(shelf_iri(1))))
    join = MemberJoin(join_sources=[source], join_structure=[shelf_iri(2)])
    expected = ([[shelf_iri(n) for n in numbers]], {len(numbers)})
    assert await walked(session, plan.model_copy(update={side: join})) == expected, (
        "shelf 2 is the structure: not a member, and not left out"
    )
