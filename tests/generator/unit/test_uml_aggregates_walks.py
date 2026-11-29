"""Task 2.2: the oracles of the two walks of the composition tree (PD-6, S7, D-13).

``walk`` and ``cycle_through`` of ``_Pass`` are recursive today. The oracles below are those
recursive versions over a plain ``dict[int, list[int]]`` of successors; task 2.4 adds the iterative
module functions of the same names, and the comparison tests (marked strict xfail until then) hold
them to the oracles.
"""

from collections.abc import Callable

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

Successors = dict[int, list[int]]

UNTIL_2_4 = pytest.mark.xfail(
    strict=True, reason="until 2.4 adds the module functions", raises=ImportError
)


def oracle_walk(top: int, successors: Successors) -> list[int]:
    """Today's ``_Pass.walk``: recursive preorder, each class once; a cycle back to the top appends it."""
    seen: list[int] = []

    def enter(whole: int) -> None:
        for reached in successors.get(whole, []):
            if reached not in seen:
                seen.append(reached)
                enter(reached)

    enter(top)
    return seen


def oracle_cycle_through(
    start: int,
    allowed: set[int],
    successors: Successors,
    key: Callable[[int], object],
) -> list[int] | None:
    """Today's ``_Pass.cycle_through``: the first path back to ``start`` through ``allowed``."""

    def go(node: int, path: list[int]) -> list[int] | None:
        for following in sorted(successors.get(node, []), key=key):
            if following == start:
                return path
            if following in allowed and following not in path:
                found = go(following, [*path, following])
                if found is not None:
                    return found
        return None

    return go(start, [start])


A, B, C, D = 0, 1, 2, 3
NAMES = {A: "A", B: "B", C: "C", D: "D"}


def test_the_oracles_follow_pd_6_example_2() -> None:
    edges = {A: [B, C], B: [D], C: [D], D: [B]}
    assert oracle_cycle_through(A, {B, C, D}, edges, NAMES.__getitem__) is None, (
        "B, D, B (in path), no return: D and B dead; C then D (dead): no cycle"
    )
    assert oracle_cycle_through(B, {B, C, D}, edges, NAMES.__getitem__) == [B, D], (
        "a cycle back to the start is the path of classes"
    )
    assert oracle_walk(A, edges) == [B, D, C], "recursive preorder, each class once"
    assert oracle_walk(B, edges) == [D, B], "a cycle back to the top appends the top"


@st.composite
def graphs(draw: st.DrawFn) -> Successors:
    size = draw(st.integers(min_value=1, max_value=8))
    nodes = st.integers(min_value=0, max_value=size - 1)
    return {node: draw(st.lists(nodes, max_size=5)) for node in range(size)}


@UNTIL_2_4
@settings(max_examples=200, deadline=None)
@given(graph=graphs(), data=st.data())
def test_walk_matches_its_oracle(graph: Successors, data: st.DataObject) -> None:
    from rdf_persistence_generation.uml.aggregates import walk

    top = data.draw(st.sampled_from(sorted(graph)))
    assert walk(top, graph.__getitem__) == oracle_walk(top, graph), "same order as the recursion"


@UNTIL_2_4
@settings(max_examples=200, deadline=None)
@given(graph=graphs(), data=st.data())
def test_cycle_through_matches_its_oracle(graph: Successors, data: st.DataObject) -> None:
    from rdf_persistence_generation.uml.aggregates import cycle_through

    start = data.draw(st.sampled_from(sorted(graph)))
    allowed = data.draw(st.sets(st.sampled_from(sorted(graph))))
    ranking = data.draw(st.permutations(sorted(graph)))
    key = ranking.index
    assert cycle_through(start, allowed, graph.__getitem__, key) == oracle_cycle_through(
        start, allowed, graph, key
    ), "same path as the recursion"


DEEP = 3000


@UNTIL_2_4
def test_a_chain_of_3000_classes_needs_no_recursion() -> None:
    from rdf_persistence_generation.uml.aggregates import (
        cycle_through,
        walk,
    )

    chain = {node: [node + 1] for node in range(DEEP - 1)} | {DEEP - 1: [0]}
    assert walk(0, chain.__getitem__) == [*range(1, DEEP), 0], "the whole chain, then the top"
    assert cycle_through(0, set(chain), chain.__getitem__, int) == list(range(DEEP)), (
        "the cycle through every class"
    )
