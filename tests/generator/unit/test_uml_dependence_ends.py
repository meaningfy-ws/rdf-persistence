"""Task 2.5: which end of a dependent part's link is its pointer and which is left out (PD-7, PD-13).

``pairs`` maps a dependent part's id to the id of its whole. The end held by the part and pointing at
its whole is the pointer; the end held by the whole and pointing at the part is the role left out.
"""

import pytest

from rdf_persistence_generation.generated.rp_generation import UmlLinkEnd
from rdf_persistence_generation.uml.services.links.dependent_parts import is_part_end, is_whole_end

pytestmark = pytest.mark.spec(
    "rp-uml-import",
    "An «own graph» composition to a generated part converts to a dependent root",
    confidence="medium",
)

PART, WHOLE, OTHER = 1, 2, 3
PAIRS = {PART: WHOLE}

ROWS = [
    # holder, other, is the pointer, is the role left out
    pytest.param(PART, WHOLE, True, False, id="the part's end towards its whole"),
    pytest.param(WHOLE, PART, False, True, id="the whole's end towards its part"),
    pytest.param(PART, OTHER, False, False, id="the part's end towards another class"),
    pytest.param(OTHER, WHOLE, False, False, id="another class's end towards the whole"),
]


@pytest.mark.parametrize(("holder", "other", "whole_end", "part_end"), ROWS)
def test_the_ends_of_a_dependent_part(holder: int, other: int, whole_end: bool, part_end: bool):
    end = UmlLinkEnd(holder_id=holder, other_id=other, end_role="r", end_card="1")

    assert is_whole_end(end, PAIRS) is whole_end, "the pointer is the part's end at its whole"
    assert is_part_end(end, PAIRS) is part_end, "the role left out is the whole's end at the part"
