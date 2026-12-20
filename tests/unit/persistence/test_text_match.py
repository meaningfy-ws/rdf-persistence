"""The pattern of a text match over several string slots (search-in-list-screens D-2)."""

import pytest
from rdflib.plugins.sparql import prepareQuery

from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition
from rdf_persistence.persistence.services.text_match import match_patterns

pytestmark = pytest.mark.spec(
    "rp-service-api", "A listing matches a text in any of several string slots"
)

LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
DESCRIPTION = "http://purl.org/dc/terms/description"


def conditions(text: str) -> list[Condition]:
    return [Condition(predicate=p, value=text, contains=True) for p in (LABEL, DESCRIPTION)]


def test_the_match_is_one_filter_exists_over_the_predicates_and_the_text() -> None:
    text = str(match_patterns("root", conditions("dune")))
    assert text.count("FILTER EXISTS") == 1, "one pattern, so one row per root"
    assert f"VALUES ?root_qp {{ <{LABEL}> <{DESCRIPTION}> }}" in text, "the slots are one VALUES"
    assert text.count('"dune"') == 1, "the text is one literal"
    prepareQuery("SELECT * WHERE { ?root a ?t . " + text + " }")


def test_a_hostile_text_is_one_escaped_literal() -> None:
    text = str(match_patterns("root", conditions('x" } DROP ALL #')))
    assert text.count("DROP ALL") == 1, "the text is written once"
    assert 'x\\" } DROP ALL #' in text, "inside one escaped literal"
    prepareQuery("SELECT * WHERE { ?root a ?t . " + text + " }")
