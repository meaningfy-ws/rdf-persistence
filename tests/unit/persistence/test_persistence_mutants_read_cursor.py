"""The list cursor and the keyset page: the wire text, the fingerprint and the positions (assurance-retrofit 5.5)."""

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery, StoreUnavailable
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.cursor import (
    cursor_page,
    decode,
    encode,
    fingerprint,
    next_cursor,
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    KeysetPosition,
    ListCursor,
    ListPlan,
    ListProjection,
    Page,
)
from rdf_persistence.persistence.services.keyset_query import keyset_split, position

pytestmark = pytest.mark.spec("rp-service-api", "A listing pages by cursor")

BOOK = "https://example.org/ns/library#Book"
TITLE = "https://example.org/ns/library#title"
ROOT = "https://example.org/t1/book/3c9"
NOT_THIS_SERVICE = "cursor is not one"


def plan_of(**changes: object) -> ListPlan:
    return ListPlan(**({"target": BOOK, "limit": 2, "offset": 0} | changes))


def full_plan() -> ListPlan:
    """A plan that sets every key a fingerprint holds."""
    contains = Condition(predicate=TITLE, value="du", contains=True)
    exact = Condition(predicate=TITLE, value="1", datatype="http://www.w3.org/2001/XMLSchema#int")
    return plan_of(
        targets=[BOOK],
        conditions=[exact],
        any_of=[Condition(predicate=TITLE, value="a", any_of=["b", "a"])],
        match_any=[contains],
        iris=[ROOT],
        sort_by=TITLE,
        descending=True,
        sort_on_graph=True,
        projection=ListProjection.SUMMARY,
        summary_predicates=[TITLE],
        summary_stamps=[TITLE],
        held_by="urn:held",
        not_held_by="urn:left",
        held_deep=True,
    )


def test_a_cursor_text_is_the_compact_json_without_unset_fields() -> None:
    cursor = ListCursor(version=1, fingerprint="f", position=KeysetPosition(after_root=ROOT))
    assert encode(cursor) == (
        "eyJ2ZXJzaW9uIjoxLCJmaW5nZXJwcmludCI6ImYiLCJwb3NpdGlvbiI6eyJhZnRlcl9rZXlfYWJzZW50"
        "IjpmYWxzZSwiYWZ0ZXJfcm9vdCI6Imh0dHBzOi8vZXhhbXBsZS5vcmcvdDEvYm9vay8zYzkifX0"
    ), "the wire text clients hold"


# Clients keep cursors across releases: a changed fingerprint refuses every one of them.
@pytest.mark.parametrize(
    ("plan", "digits"),
    [(plan_of(projection=None), "21a8c255102d221f"), (full_plan(), "89a48a66de5344a2")],
    ids=["nothing-set", "everything-set"],
)
def test_a_fingerprint_stays_the_same_across_releases(plan: ListPlan, digits: str) -> None:
    assert fingerprint(plan) == digits, "the canonical form of a listing is kept"


def test_an_untyped_condition_comes_before_the_typed_one_of_the_same_value() -> None:
    typed = Condition(predicate=TITLE, value="1", datatype="URN:int")  # sorts before most text
    plan = plan_of(conditions=[typed, Condition(predicate=TITLE, value="1")])

    assert fingerprint(plan) == "60b242dd4bb0a012", "the canonical order is kept across releases"


@pytest.mark.parametrize(
    "change",
    [
        {"contains": True},
        {"datatype": "http://www.w3.org/2001/XMLSchema#int"},
    ],
    ids=["flags", "datatype"],
)
def test_conditions_that_differ_in_one_field_fingerprint_in_any_order(change) -> None:
    first = Condition(predicate=TITLE, value="1")
    second = first.model_copy(update=change)
    assert fingerprint(plan_of(conditions=[first, second])) == fingerprint(
        plan_of(conditions=[second, first])
    ), "the order the conditions were given in does not count"


def test_a_key_that_is_turtle_but_not_n_triples_is_refused() -> None:
    cursor = ListCursor(
        version=1, fingerprint="f", position=KeysetPosition(after_key="1", after_root=ROOT)
    )
    with pytest.raises(BadQuery, match=NOT_THIS_SERVICE):
        decode(encode(cursor))


async def test_a_cursor_page_reads_past_the_cursor_and_gives_the_next_one() -> None:
    plan = plan_of()
    before = KeysetPosition(after_root=ROOT)
    after = KeysetPosition(after_root=ROOT + "x")
    asked: list[ListPlan] = []
    shown: list[CataloguePage] = []
    answer = CataloguePage([], offset=4, total=9, next_after=after)

    async def read(given: ListPlan) -> CataloguePage:
        asked.append(given)
        return answer

    async def items(given: CataloguePage) -> list:
        shown.append(given)
        return ["item"]

    page = await cursor_page(plan, next_cursor(plan, before), read, items)

    assert asked == [plan.replaced(after=before)], "the plan is read from the cursor's position"
    assert shown == [answer], "the items are made of what was read"
    assert page == Page(
        items=["item"], total=9, limit=2, offset=4, next_cursor=next_cursor(plan, after)
    ), "the page carries the answer"


async def test_the_last_cursor_page_has_no_next_cursor() -> None:
    async def read(_plan: ListPlan) -> CataloguePage:
        return CataloguePage([], offset=0, total=0)

    async def items(_page: CataloguePage) -> list:
        return []

    page = await cursor_page(plan_of(), None, read, items)

    assert page.next_cursor is None, "nothing follows"


def test_a_keyset_answer_without_its_count_is_refused() -> None:
    with pytest.raises(StoreUnavailable):
        keyset_split([], {}, plan_of())


@pytest.mark.parametrize(
    ("by_slot", "key", "expected"),
    [
        (True, None, KeysetPosition(after_key_absent=True, after_root=ROOT)),
        (False, None, KeysetPosition(after_key_absent=False, after_root=ROOT)),
        (True, Literal("a"), KeysetPosition(after_key='"a"', after_root=ROOT)),
    ],
    ids=["no-value-of-the-sort-slot", "by-iri", "keyed"],
)
def test_a_position_says_whether_the_root_has_a_key(by_slot, key, expected) -> None:
    assert position(URIRef(ROOT), key, by_slot=by_slot) == expected, "the position after the root"


@pytest.mark.parametrize(("sort_by", "absent"), [(TITLE, True), (None, False)], ids=["slot", "iri"])
def test_a_page_with_more_to_follow_positions_by_how_it_is_sorted(sort_by, absent) -> None:
    class Row:
        total = Literal(3)
        before = None

    roots = {URIRef(ROOT): None, URIRef(ROOT + "1"): None, URIRef(ROOT + "2"): None}

    *_, after = keyset_split([Row()], roots, plan_of(sort_by=sort_by))  # type: ignore[list-item]

    assert after.after_key_absent is absent, "the next page knows how the last one was sorted"
