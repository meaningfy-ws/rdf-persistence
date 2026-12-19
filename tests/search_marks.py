"""The conformance cases of the search grouped by the scenario each proves (search, ``rp-catalogue``).

The scenario map takes one marker set per test function, so a test runs one group.
"""

import pytest

from rdf_persistence.testkit import search_conformance as c

REQUIREMENT = "Search finds aggregates by the words in their text"
EVERY_WORD = pytest.mark.spec("rp-catalogue", REQUIREMENT, "every word is required")
ORDERED = "Search reads by language, orders and pages"
LABELS_FIRST = pytest.mark.spec("rp-catalogue", ORDERED, "labels holding every word come first")
LANGUAGE = pytest.mark.spec("rp-catalogue", ORDERED, "a language narrows the values read")
PAGED = pytest.mark.spec("rp-catalogue", ORDERED, "paged within the window")
HIDDEN = pytest.mark.spec(
    "rp-catalogue", "Search leaves out what the caller may not read", "a hidden book in the search"
)

EVERY_WORD_CASES = (
    c.every_word_is_required,
    c.words_may_sit_in_one_value,
    c.case_is_ignored,
    c.accented_case_is_ignored,
    c.a_word_is_no_pattern,
    c.a_word_is_only_text,
    c.a_type_out_of_scope_is_left_out,
    c.no_rows_answers_nothing,
)
LABELS_FIRST_CASES = (
    c.labels_holding_every_word_come_first,
    c.marked_rows_alone_order_by_iri,
    c.a_label_in_another_language_does_not_rank_first,
)
LANGUAGE_CASES = (c.a_language_narrows_the_values, c.a_language_takes_its_sub_tags)
PAGED_CASES = (c.the_window_pages_and_says_more,)
HIDDEN_CASES = (c.a_hidden_graph_is_left_out,)

assert {f.__name__ for f in c.CASES} == {
    f.__name__
    for group in (EVERY_WORD_CASES, LABELS_FIRST_CASES, LANGUAGE_CASES, PAGED_CASES, HIDDEN_CASES)
    for f in group
}, "every case of the suite has a scenario"


def name_of(case: c.SearchCase) -> str:
    """A test id for ``case``."""
    return case.__name__
