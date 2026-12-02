"""Compare two snapshots of a database, graph by graph (not a test file: tests import it)."""

from rdflib import Graph
from rdflib.compare import isomorphic


def same(before: dict[str, Graph], after: dict[str, Graph]) -> bool:
    """Whether both snapshots name the same graphs and each pair is isomorphic."""
    return before.keys() == after.keys() and all(isomorphic(before[n], after[n]) for n in before)
