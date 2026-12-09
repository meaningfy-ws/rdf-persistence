"""The classes of the aggregates a commit leaves: stored ones overlaid with what it writes (#1034, #932).

A target counts when it is stored or written by the same commit, in any order within the commit;
a target the same commit removes does not count. One rule for the two guards that check a name
against a class: the members of a collection and the references of a request body.
"""

from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence

from rdflib import RDF, URIRef

from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead

HeadsReader = Callable[[Sequence[str]], Awaitable[Sequence[AggregateHead]]]


def pending_types(iri: str, triples: Collection[Triple]) -> frozenset[str]:
    """The classes a commit gives the root ``iri`` by ``triples``: the objects of its ``rdf:type``."""
    root = URIRef(iri)
    return frozenset(str(o) for s, p, o in triples if s == root and p == RDF.type)


async def types_as_left(
    iris: Sequence[str],
    collected: Mapping[str, tuple[Triple, ...]],
    removed: Collection[str],
    read_heads: HeadsReader,
    on_stored: Callable[[str], None] = lambda iri: None,
) -> dict[str, frozenset[str]]:
    """``iri -> classes`` of each of ``iris`` the commit leaves as an aggregate; the others are absent.

    A root the commit writes has the classes it writes, and is not read; a root it removes is absent;
    the rest are read in one batched read of ``read_heads`` (none when there is nothing to read).
    ``on_stored(iri)`` is called for each root the commit relies on from the store, so the caller can
    guard the commit on it still being there: a delete between this read and the commit is refused.
    """
    found: dict[str, frozenset[str]] = {}
    to_read: list[str] = []
    for iri in dict.fromkeys(iris):
        if iri in collected:
            found[iri] = pending_types(iri, collected[iri])
        elif iri not in removed:
            to_read.append(iri)
    if to_read:
        for head in await read_heads(to_read):
            found[str(head.head_iri)] = frozenset(head.head_types)
            on_stored(str(head.head_iri))
    return found
