"""The session's loaded graphs: loading one, reading one and the checks of a commit's list (split-the-session D-1).

``LoadedGraphs`` is built by ``Session`` with the scope and the ``AggregateReads``; the session's
public members for loaded graphs delegate to it, with their docstrings (D-6).
"""

from collections.abc import Sequence

from rdflib import Graph, URIRef

from rdf_persistence.core.domain.exceptions import InvalidIri, NotFound
from rdf_persistence.core.domain.generated.rp_core import PendingLoad, RegistryKind
from rdf_persistence.core.domain.sparql import fill, term, term_list, triples_block
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.persistence.services.aggregate_reads import READ_GRAPH, AggregateReads
from rdf_persistence.persistence.services.loading import parse_graph
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.persistence.services.stored_triples import marker_triples
from rdf_persistence.schema.services import vocabulary as v

# The marker of a load (PD-2): when the graph was put, so a sweep can tell it from work in flight.
MARK_LOAD = "INSERT DATA { GRAPH $registry { $marker } }"
# Does any aggregate other than $root own one of the loaded graphs $graphs (PD-7)?
OWNED_ELSEWHERE = """
ASK { GRAPH $registry { ?g $p_owned_by ?owner ; $p_kind $loaded . FILTER (?g IN ($graphs) && ?owner != $root) } }
"""
READ_LOADED = "SELECT ?lg WHERE { GRAPH $registry { ?lg $p_owned_by $root ; $p_kind $loaded } }"


class LoadedGraphs:
    """The graphs loaded for an aggregate, over one session scope."""

    def __init__(self, scope: SessionScope, reads: AggregateReads) -> None:
        self._scope = scope
        self._reads = reads

    async def check(self, iri: str, loaded_graphs: Sequence[URIRef]) -> None:
        """Refuse what could alias another graph: an IRI the policy does not mint for an aggregate, a
        loaded graph it does not mint for this aggregate, or one another aggregate owns (PD-7)."""
        outside = [
            str(g)
            for g in loaded_graphs
            if not self._scope.iris.is_loaded_graph(self._scope.tenant, str(g), root=iri)
        ]
        if outside:
            raise InvalidIri(f"not loaded graphs the policy mints for {iri!r}: {outside}")
        if loaded_graphs and await self._scope.ask(
            OWNED_ELSEWHERE,
            registry=term(self._scope.registry),
            p_owned_by=term(v.REGISTRY_OWNED_BY),
            p_kind=term(v.REGISTRY_KIND),
            loaded=term(v.REGISTRY_KIND_IRIS[RegistryKind.LOADED_GRAPH]),
            root=term(URIRef(iri)),
            graphs=term_list(loaded_graphs),
        ):
            raise InvalidIri(
                f"a loaded graph in {list(map(str, loaded_graphs))} is owned by another aggregate"
            )

    async def registered(self, iri: str) -> list[URIRef]:
        """The loaded graphs the aggregate ``iri`` has registered."""
        text = fill(
            READ_LOADED,
            registry=term(self._scope.registry),
            p_owned_by=term(v.REGISTRY_OWNED_BY),
            p_kind=term(v.REGISTRY_KIND),
            loaded=term(v.REGISTRY_KIND_IRIS[RegistryKind.LOADED_GRAPH]),
            root=term(URIRef(iri)),
        )
        rows = await self._scope.rows(text)
        return sorted(URIRef(r.lg) for r in rows)

    async def load_graph(self, iri: str, data: bytes, *, rdf_format: RdfFormat) -> URIRef:
        """See ``Session.load_graph``."""
        self._scope.graph(iri)
        parsed = await parse_graph(data, rdf_format)
        loaded = self._scope.iris.mint_loaded_graph(self._scope.tenant, iri)
        marker = PendingLoad(id=str(loaded), loaded_at=self._scope.clock())
        # first: a crash between the two leaves a marker with no graph, never a graph without one
        await self._scope.update(
            fill(
                MARK_LOAD,
                registry=term(self._scope.registry),
                marker=triples_block(marker_triples(marker)),
            ),
        )
        await self._scope.put_graph(loaded, parsed)
        return loaded

    async def loaded_graph(self, iri: str, graph_iri: str) -> Graph:
        """See ``Session.loaded_graph``."""
        self._scope.graph(iri)
        loaded = URIRef(graph_iri)
        if loaded not in await self.registered(iri):
            raise NotFound(f"{graph_iri} is not a graph loaded for {iri}")
        result = await self._scope.query(fill(READ_GRAPH, graph=term(loaded)))
        return result.graph or Graph()

    async def loaded_graphs(self, iri: str) -> list[URIRef]:
        """See ``Session.loaded_graphs``."""
        await self._reads.stored(self._scope.graph(iri), iri)
        return await self.registered(iri)
