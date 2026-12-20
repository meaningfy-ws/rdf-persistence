"""The list cursor (catalogue-port D-11, D-16): its encoding, its fingerprint and what it refuses."""

import base64
import json

import pytest

from rdf_persistence.core.domain.exceptions import BadQuery, StoreUnavailable
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.cursor import (
    cursor_page,
    decode,
    encode,
    fingerprint,
    next_cursor,
    position_after,
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    KeysetPosition,
    ListCursor,
    ListPlan,
    ListProjection,
)
from rdf_persistence.schema.services import vocabulary as v

pytestmark = pytest.mark.spec("rp-service-api", "A listing pages by cursor")

BOOK = "https://example.org/ns/library#Book"
MAGAZINE = "https://example.org/ns/library#Magazine"
GENRE = "http://schema.org/genre"
ISBN = "http://schema.org/isbn"
TITLE = "https://example.org/ns/library#title"
ROOT = "https://example.org/t1/book/3c9"
FICTION = Condition(predicate=GENRE, value="http://schema.org/Fiction", reference=True)
POETRY = Condition(predicate=GENRE, value="http://schema.org/Poetry", reference=True)
EXACT = Condition(predicate=ISBN, value="1")


def plan_of(**changes: object) -> ListPlan:
    base: dict[str, object] = {
        "target": BOOK,
        "targets": [BOOK, MAGAZINE],
        "conditions": [FICTION, EXACT],
        "iris": [ROOT, ROOT + "x"],
        "sort_by": TITLE,
        "descending": False,
        "limit": 3,
        "offset": 0,
        "projection": ListProjection.SUMMARY,
        "summary_predicates": [TITLE, ISBN],
    }
    return ListPlan(**(base | changes))


def raw(payload: object) -> str:
    """A cursor text made by hand: base64url of the JSON of ``payload``."""
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


def cursor_of(**position: object) -> ListCursor:
    return ListCursor(
        version=1,
        fingerprint=fingerprint(plan_of()),
        position=KeysetPosition(**({"after_root": ROOT} | position)),
    )


@pytest.mark.parametrize(
    "position",
    [
        {"after_key": '"history"'},
        {"after_key": '"7"^^<http://www.w3.org/2001/XMLSchema#integer>'},
        {"after_key_absent": True},
        {},
    ],
    ids=["string-key", "typed-key", "no-key", "iri-order"],
)
def test_a_cursor_decodes_to_the_one_that_was_encoded(position) -> None:
    cursor = cursor_of(**position)
    text = encode(cursor)
    assert decode(text) == cursor, "the cursor comes back whole"
    assert not set(text) & set("+/= "), "the text is base64url, safe in a query string"


def test_the_fingerprint_is_sixteen_hex_digits_and_ignores_the_order_of_what_it_sorts() -> None:
    shuffled = plan_of(
        targets=[MAGAZINE, BOOK],
        conditions=[EXACT, FICTION],
        iris=[ROOT + "x", ROOT],
        summary_predicates=[ISBN, TITLE],
    )
    assert len(fingerprint(plan_of())) == 16, "sixteen digits"
    assert int(fingerprint(plan_of()), 16) >= 0, "all of them hexadecimal"
    assert fingerprint(shuffled) == fingerprint(plan_of()), "query order does not matter"


@pytest.mark.parametrize(
    "changes",
    [
        {"limit": 50, "offset": 4},
        {"hidden_graphs": ["https://example.org/t1/book/3c9/graph"]},
        {"after": KeysetPosition(after_root=ROOT)},
    ],
    ids=["the-page", "what-the-caller-may-not-read", "the-position"],
)
def test_the_fingerprint_does_not_hold_the_page_the_caller_or_the_position(changes) -> None:
    assert fingerprint(plan_of(**changes)) == fingerprint(plan_of()), "the same listing"


@pytest.mark.spec(
    "rp-service-api", "A listing pages by cursor", "a cursor after the schema changed"
)
@pytest.mark.parametrize(
    "changes",
    [
        {"target": MAGAZINE},
        {"targets": [BOOK]},
        {"conditions": [POETRY, EXACT]},
        {"conditions": [FICTION]},
        {"iris": [ROOT]},
        {"sort_by": ISBN},
        {"descending": True},
        {"projection": ListProjection.BODY},
        {"summary_predicates": [TITLE]},
    ],
    ids=[
        "class",
        "family",
        "a-filter-value",
        "a-filter-less",
        "iris",
        "sort",
        "direction",
        "projection",
        "summary-predicate",
    ],
)
def test_the_fingerprint_changes_with_each_part_of_the_listing(changes) -> None:
    assert fingerprint(plan_of(**changes)) != fingerprint(plan_of()), "another listing"


@pytest.mark.spec(
    "rp-service-api", "A listing sorts by an aggregate's creation and modification times"
)
def test_the_fingerprint_tells_a_stamp_sort_from_a_slot_sort_of_the_same_predicate() -> None:
    slot, stamp = plan_of(sort_by=ISBN), plan_of(sort_by=ISBN, sort_on_graph=True)
    assert fingerprint(stamp) != fingerprint(slot), "a stamp sort is another listing"
    # the values develop gave before this stage: a cursor already given stays valid
    assert fingerprint(plan_of()) == "b47b4b39756494b9", "no sort is as before"
    assert fingerprint(slot) == "1300d6567581f05d", "a slot sort is as before"
    assert fingerprint(plan_of(sort_by=ISBN, sort_on_graph=False)) == "1300d6567581f05d", (
        "false is as unset"
    )


@pytest.mark.spec(
    "rp-service-api", "A listing sorts by an aggregate's creation and modification times"
)
def test_the_fingerprint_holds_the_stamps_a_summary_shows_only_when_it_shows_some() -> None:
    created, modified = str(v.CREATED), str(v.MODIFIED)
    none, one, both = (
        plan_of(),
        plan_of(summary_stamps=[created]),
        plan_of(summary_stamps=[modified, created]),
    )
    assert fingerprint(one) != fingerprint(none), "another fields is another listing"
    assert fingerprint(both) != fingerprint(one), "two stamps are not one"
    assert fingerprint(both) == fingerprint(plan_of(summary_stamps=[created, modified])), (
        "the order of the stamps does not matter"
    )
    assert fingerprint(none) == "b47b4b39756494b9", (
        "no stamp is as before: a given cursor stays valid"
    )
    assert fingerprint(plan_of(summary_stamps=[])) == fingerprint(none), "empty is as unset"
    with pytest.raises(BadQuery, match="another listing"):
        position_after(next_cursor(one, KeysetPosition(after_root=ROOT)), none)


def any_of_condition(*values: str) -> Condition:
    return Condition(predicate=GENRE, value=min(values), reference=True, any_of=list(values))


@pytest.mark.spec("rp-service-api", "A listing filter takes any of several values of one slot")
def test_the_fingerprint_of_any_of_conditions_ignores_their_order_and_holds_their_values() -> None:
    fiction, poetry = any_of_condition("a", "b"), any_of_condition("a", "c")
    one = plan_of(any_of=[fiction, poetry])
    assert fingerprint(plan_of(any_of=[poetry, fiction])) == fingerprint(one), (
        "conditions equal but for their values keep no query order"
    )
    assert fingerprint(plan_of(any_of=[any_of_condition("b", "a"), poetry])) == fingerprint(one), (
        "the values of one condition are a set"
    )
    assert fingerprint(plan_of(any_of=[fiction, any_of_condition("a", "d")])) != fingerprint(one), (
        "a different value set is another listing"
    )
    assert fingerprint(one) != fingerprint(plan_of()), "a listing with any_of is not one without"


def has(predicate: str, text: str) -> Condition:
    return Condition(predicate=predicate, value=text, contains=True)


@pytest.mark.spec(
    "rp-service-api",
    "A listing matches a text in any of several string slots",
    "a cursor of another search",
)
def test_the_fingerprint_of_a_text_match_holds_its_text_and_its_slot_set_not_their_order() -> None:
    one = plan_of(match_any=[has(TITLE, "dun"), has(ISBN, "dun")])
    assert fingerprint(plan_of(match_any=[has(ISBN, "dun"), has(TITLE, "dun")])) == fingerprint(
        one
    ), "the slots of a search are a set"
    assert fingerprint(plan_of(match_any=[has(TITLE, "emma"), has(ISBN, "emma")])) != fingerprint(
        one
    ), "another text is another listing"
    assert fingerprint(plan_of(match_any=[has(TITLE, "dun")])) != fingerprint(one), (
        "another slot set is another listing"
    )
    assert fingerprint(one) != fingerprint(plan_of()), "a search is not a listing without one"


SHELF = "https://example.org/t1/shelf/a1"
OTHER_SHELF = "https://example.org/t1/shelf/b2"
HELD_BY = "A listing filters by the collections that hold its aggregates"


@pytest.mark.spec("rp-service-api", HELD_BY)
@pytest.mark.parametrize(
    ("changes", "differs"),
    [
        ({"held_by": SHELF}, True),
        ({"held_by": OTHER_SHELF}, True),
        ({"not_held_by": SHELF}, True),
        ({"held_deep": True}, True),
        ({"held_deep": False}, False),
        ({"held_iris": [ROOT]}, False),
        ({"excluded_iris": [ROOT]}, False),
        ({"held_by": SHELF, "held_iris": [ROOT], "excluded_iris": [ROOT + "x"]}, True),
    ],
    ids=[
        "held-by",
        "another-collection",
        "not-held-by",
        "deep",
        "deep-false",
        "held-iris",
        "excluded-iris",
        "held-by-with-its-resolution",
    ],
)
def test_the_fingerprint_holds_the_membership_the_caller_asked_for_not_its_resolution(
    changes, differs
) -> None:
    same = fingerprint(plan_of(**changes)) == fingerprint(plan_of())
    assert same is not differs, (
        "the asked membership is part of the listing; its resolved IRIs are not"
    )


@pytest.mark.spec("rp-service-api", HELD_BY)
def test_the_fingerprint_of_a_membership_listing_tells_each_asked_part_apart() -> None:
    held = plan_of(held_by=SHELF)
    assert fingerprint(plan_of(held_by=OTHER_SHELF)) != fingerprint(held), "another collection"
    assert fingerprint(plan_of(not_held_by=SHELF)) != fingerprint(held), "held is not not-held"
    assert fingerprint(plan_of(held_by=SHELF, held_deep=True)) != fingerprint(held), "deep"
    assert fingerprint(plan_of(held_by=SHELF, held_iris=[ROOT])) == fingerprint(held), "resolution"
    assert fingerprint(plan_of(held_deep=False)) == "b47b4b39756494b9", "none set is as before"


def test_a_cursor_given_back_to_its_own_listing_resumes_after_its_position() -> None:
    position = KeysetPosition(after_key='"history"', after_root=ROOT)
    text = next_cursor(plan_of(), position)
    assert position_after(text, plan_of(limit=50)) == position, (
        "the listing may change its page size"
    )


@pytest.mark.spec("rp-service-api", "A listing pages by cursor", "a made-up cursor")
@pytest.mark.parametrize(
    "text",
    [
        "abc",
        "!!!!",
        base64.urlsafe_b64encode(b"not json").decode(),
        raw([1, 2]),
        raw({"version": 1}),
        raw({"version": 2, "fingerprint": "f" * 16, "position": {"after_root": ROOT}}),
        raw({"version": 1, "fingerprint": "f" * 16, "position": {"after_root": "not an iri"}}),
        raw(
            {
                "version": 1,
                "fingerprint": "f" * 16,
                "position": {"after_root": ROOT, "after_key": "<https://example.org/x>"},
            }
        ),
        raw(
            {
                "version": 1,
                "fingerprint": "f" * 16,
                "position": {"after_root": ROOT, "after_key": "no term"},
            }
        ),
    ],
    ids=[
        "too-short",
        "not-base64",
        "not-json",
        "not-an-object",
        "missing-parts",
        "unknown-version",
        "root-not-an-iri",
        "key-not-a-literal",
        "key-not-a-term",
    ],
)
def test_a_text_that_is_no_cursor_the_service_gave_is_refused(text) -> None:
    with pytest.raises(BadQuery):
        decode(text)


@pytest.mark.spec("rp-service-api", "A listing pages by cursor", "a cursor from another query")
def test_a_cursor_of_another_listing_is_refused_naming_it() -> None:
    text = next_cursor(plan_of(), KeysetPosition(after_root=ROOT))
    with pytest.raises(BadQuery, match="belongs to another listing"):
        position_after(text, plan_of(conditions=[POETRY]))


async def test_a_page_answered_without_its_count_is_a_store_failure() -> None:
    """Stage 2b R2b-2: a named error, not an assertion, when the store gives no count."""

    async def read(plan: ListPlan) -> CataloguePage:
        return CataloguePage([], 0)

    async def items(answer: CataloguePage) -> list[object]:
        return []

    with pytest.raises(StoreUnavailable, match="without its count"):
        await cursor_page(plan_of(), None, read, items)
