"""The search query's text (search D-4): the same plan gives the same text, and no word changes the query."""

import pytest
from rdflib import Literal
from rdflib.plugins.sparql import prepareQuery

from rdf_persistence.core.domain.sparql import term
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    LookupKind,
    SearchPlan,
)
from rdf_persistence.persistence.services.search_query import search_query
from rdf_persistence.testkit.search_seed import (
    BOOK,
    BOOK_ROWS,
    DESCRIPTION,
    REGISTRY,
    lookup_rows,
    plan,
)

pytestmark = pytest.mark.spec(
    "rp-catalogue", "Search finds aggregates by the words in their text", "every word is required"
)

MARKED_ONLY = lookup_rows((BOOK, DESCRIPTION, LookupKind.MARKED))
HIDDEN = "http://example.org/g"


def test_the_same_plan_gives_the_same_text() -> None:
    first = search_query(REGISTRY, plan("desert", "planet", hidden=[HIDDEN]))
    again = search_query(REGISTRY, plan("desert", "planet", hidden=[HIDDEN]))
    assert first == again, "the text is a function of the plan"


@pytest.mark.parametrize("word", ['x") } DROP ALL #', 'a"b', "a\\u0041", "line\nbreak", "\\"])
def test_a_word_stays_inside_its_literal(word: str) -> None:
    text = search_query(REGISTRY, plan(word, "second"))
    prepareQuery(text)  # parses: no word ends its string
    assert str(term(Literal(word))) in text, "the word is there only as an escaped literal"


@pytest.mark.parametrize("tag", ['en") } #', "en\\", "en$limit", "en\nx"])
def test_a_language_stays_inside_its_literal(tag: str) -> None:
    text = search_query(REGISTRY, plan("desert", lang=tag))
    prepareQuery(text)  # parses: no tag ends its string
    assert str(term(Literal(tag))) in text, "the tag is there only as an escaped literal"


@pytest.mark.parametrize(
    ("search", "present", "absent"),
    [
        (plan("a"), ["NOT IN ()", "LIMIT 21", "OFFSET 0", "OPTIONAL"], ["LANGMATCHES"]),
        (plan("a", limit=5, offset=10), ["LIMIT 6", "OFFSET 10"], []),
        (plan("a", hidden=[HIDDEN]), [f"NOT IN (<{HIDDEN}>)"], []),
        (plan("a", lang="en"), ['LANGMATCHES(LANG(?v), "en")'], []),
        (plan("a", rows=MARKED_ONLY), ["BIND (2 AS ?group)"], ["OPTIONAL"]),
        (plan("a", rows=BOOK_ROWS), ["BIND (IF("], ["BIND (2 AS ?group)"]),
    ],
    ids=["defaults", "window", "hidden", "language", "marked-only", "with-labels"],
)
def test_the_text_holds_what_the_plan_asks(
    search: SearchPlan, present: list[str], absent: list[str]
) -> None:
    text = search_query(REGISTRY, search)
    for part in present:
        assert part in text, f"{part!r} in the query"
    for part in absent:
        assert part not in text, f"{part!r} not in the query"
    prepareQuery(text)


def test_each_word_and_each_label_read_has_its_language_filter() -> None:
    text = search_query(REGISTRY, plan("a", "b", lang="de"))
    assert text.count("LANGMATCHES") == 4, "two words, and two label tests"
