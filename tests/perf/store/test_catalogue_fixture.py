"""The catalogue fixture's shape: its scale and the words the search guard looks for (search D-8).

No store is asked for: these run without a container.
"""

import pytest
from rdflib import Literal

from tests.perf.store import catalogue_fixture as fx

pytestmark = pytest.mark.spec("rp-catalogue", "Search meets its budget")

SEARCHED = "desert planet"


def english(entry: fx.Entry) -> str:
    """The entry's English description."""
    return next(
        str(o)
        for o in entry.graph.objects(entry.root, fx.DESCRIPTION)
        if isinstance(o, Literal) and o.language == "en"
    )


def test_a_scale_of_ten_holds_ten_times_each_class_with_distinct_iris():
    scaled = fx.entries(scale=10)
    roots = {str(entry.root) for entry in scaled}
    assert len(scaled) == 10 * fx.TOTAL, "ten times 1,226 aggregates"
    assert len(roots) == len(scaled), "every IRI is distinct"


def test_a_quarter_of_the_descriptions_hold_the_searched_words():
    catalogue = fx.entries()
    holding = [entry for entry in catalogue if SEARCHED in english(entry)]
    assert abs(len(holding) - len(catalogue) / 4) <= 1, "a quarter of the English descriptions"
    assert all(fx.DESCRIBE in english(entry) for entry in catalogue), "DESCRIBE is in every one"
