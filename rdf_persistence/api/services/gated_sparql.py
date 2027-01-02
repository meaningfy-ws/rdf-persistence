"""The gated call of a client's SPARQL query (gated-sparql-graphql D-4).

``admit`` applies the access policy's answers, ``dataset`` names the graphs the caller may read, and
``answer`` checks the query, bounds how many run at once and runs the checked text within that dataset. The
dataset is the whole of what a query can reach: a graph not in it cannot be named by any text.
"""

from collections.abc import Iterable
from functools import partial
from typing import Protocol

import anyio
import anyio.to_thread
import mimeparse
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Literal, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
    Visibility,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.client_query import ASK, CONSTRUCT, SELECT, check_client_query
from rdf_persistence.core.domain.client_query_text import EXTENSION_NAMESPACES
from rdf_persistence.core.domain.exceptions import (
    Forbidden,
    NotAcceptable,
    QueryRefused,
    StoreUnavailable,
)
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.media import TURTLE
from rdf_persistence.core.domain.sparql import count, fill_terms, join, term, term_list
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX, comment_activities
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.provenance.services.provenance import DELEGATION_PREDICATES
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_annotations import ACTIVITY
from rdf_persistence.schema.services.served_structure import (
    internal_predicates,
    stored_predicates,
)
from rdf_persistence.tenancy.services.tenancy import Tenancy

EMPTY_GRAPH = "urn:rp:gated-sparql:no-graph"  # a graph no store holds: an empty dataset, never the whole database
RESULTS_JSON = "application/sparql-results+json"
_MEDIA = {SELECT: RESULTS_JSON, ASK: RESULTS_JSON, CONSTRUCT: TURTLE}
# The registered aggregates whose root is of a served class, in the graphs the caller may read: the type
# join keeps out the roots the toolkit writes (comments, threads), which REST shows only to their audience.
# Only the graph that is its root's own (`layout.graph_iri`) is offered, whatever else the registry lists.
_DATASET = """
SELECT DISTINCT ?graph WHERE {
  GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
  GRAPH ?graph { ?root a ?type . VALUES ?type { $targets } }
  FILTER (?graph = IRI(CONCAT(STR(?root), $suffix)) && ?graph != $comments
    && ?graph NOT IN ($hidden)) }
ORDER BY ?graph LIMIT $cap
"""
_BUSY = "gated SPARQL is answering its most queries at once; retry"


def served_predicates(view: SchemaView, classes: Iterable[ClassDefinition]) -> frozenset[str]:
    """The predicates a query may name (D-31): those the graphs of a dataset state, but for what REST never shows.

    The slots of the served ``classes`` and of the activities, a graph's bookkeeping, a service agent's
    delegation, ``rdf:type`` and a list's two; not an ``internal`` slot, the relay's plumbing, or one the
    store answers by code.
    """
    slots = stored_predicates(view, [*(str(cls.name) for cls in classes), ACTIVITY])
    plain = (RDF.type, RDF.first, RDF.rest)
    beside = map(str, (*plain, *v.BOOKKEEPING_PREDICATES, *DELEGATION_PREDICATES))
    hidden = map(str, (*internal_predicates(view), *v.RELAY_PLUMBING))
    return frozenset(
        iri
        for iri in slots.union(beside).difference(hidden)
        if not iri.startswith(EXTENSION_NAMESPACES)
    )


class SparqlBounds(Protocol):
    """The bounds of a query: the generated ``SparqlSettings`` (an entrypoints model, which a service cannot import) has them."""

    timeout_seconds: int
    max_result_bytes: int
    max_graphs: int
    max_concurrent: int


class GatedSparql:
    """Runs a client's SPARQL read within the graphs its caller may read (D-4).

    ``targets`` are the class IRIs of every served class and its descendants, the types a readable
    aggregate's root has; ``served_predicates`` the only predicates a query may name (D-31).
    """

    def __init__(
        self,
        tenancy: Tenancy,
        iris: Iris,
        settings: SparqlBounds,
        served_predicates: frozenset[str],
        targets: frozenset[str],
    ) -> None:
        self._tenancy = tenancy
        self._iris = iris
        self._settings = settings
        self.served_predicates = served_predicates
        self.targets = targets
        self._running = anyio.Semaphore(settings.max_concurrent)

    def admit(
        self,
        policy: AccessPolicy,
        caller: VerifiedCaller,
        access: CallerAccess,
        classes: Iterable[ClassDefinition],
    ) -> Visibility:
        """What the policy lets ``caller`` read, once it may read the whole tenant with every slot.

        Raises:
            Forbidden: The caller may not read the whole tenant, or a slot rule applies to it.
        """
        visibility = policy.visible_graphs(caller, access)
        if not visibility.tenant_readable:
            raise Forbidden("gated SPARQL needs read on the whole tenant")
        if any(policy.readable_slots(caller, access, cls) is not None for cls in classes):
            raise Forbidden(
                "per-property access applies to this caller; gated SPARQL cannot honour it"
            )
        return visibility

    async def answer(
        self, access: CallerAccess, visibility: Visibility, text: str, accept: str | None
    ) -> tuple[bytes, str]:
        """The store's answer to ``text`` within the dataset ``visibility`` allows, and its media type.

        Raises:
            StoreUnavailable: The most queries at once are running, or the store failed.
            QueryRefused: ``text`` is outside the served subset, the dataset is too wide, or the
                query ran past its time or its answer past its size.
            NotAcceptable: ``accept`` admits neither the answer's type nor ``*/*``.
            BadQuery: The store refused the text.
        """
        try:
            self._running.acquire_nowait()
        except anyio.WouldBlock:
            raise StoreUnavailable(_BUSY) from None
        try:
            form, written = await anyio.to_thread.run_sync(
                partial(check_client_query, text, served_predicates=self.served_predicates)
            )
            media = _MEDIA[form]
            _accepted(accept, media)
            tenant = access.tenant
            graphs = await self.dataset(tenant, visibility)
            store = await self._tenancy.store_of(tenant)
            return await store.query_within(
                self._tenancy.database_of(tenant),
                written,  # never the client's text (D-30)
                graphs=graphs,
                accept=media,
                timeout_seconds=self._settings.timeout_seconds,
                max_bytes=self._settings.max_result_bytes,
            )
        finally:
            self._running.release()

    async def dataset(self, tenant: str, visibility: Visibility) -> list[str]:
        """The graph IRIs ``visibility`` lets a query reach, sorted; ``[EMPTY_GRAPH]`` when none.

        The aggregates' own graphs, then the provenance graph when nothing is hidden (DEC-3); never the
        comment activity graph.

        Raises:
            QueryRefused: The tenant holds more readable aggregates than ``max_graphs``.
        """
        cap, hidden = self._settings.max_graphs, visibility.hidden or []
        text = fill_terms(
            _DATASET,
            template_terms.registry_terms(self._iris.registry(tenant)),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            targets=join(term(URIRef(iri)) for iri in sorted(self.targets)),
            hidden=term_list(map(URIRef, hidden)),
            suffix=term(Literal(GRAPH_SUFFIX)),
            comments=term(comment_activities(self._iris.provenance(tenant))),
            cap=count(cap + 1),
        )
        store = await self._tenancy.store_of(tenant)
        rows = await store.query(self._tenancy.database_of(tenant), text)
        graphs = [str(row.graph) for row in rows]  # type: ignore[union-attr]  # -- a SELECT answers rows, not bool or tuple
        if len(graphs) > cap:
            raise QueryRefused(
                f"the tenant holds more than {cap} readable aggregates, the most gated SPARQL serves"
            )
        if not graphs:
            return [EMPTY_GRAPH]
        if not hidden:
            graphs.append(str(self._iris.provenance(tenant)))
        return sorted(graphs)


def _accepted(accept: str | None, media: str) -> None:
    """Pass when ``accept`` (none: anything) admits ``media``.

    Raises:
        NotAcceptable: ``accept`` is no list of media ranges or admits ``media`` at no quality.
    """
    if accept is None or not accept.strip():
        return
    try:
        quality = mimeparse.quality(media, accept)
    except mimeparse.MimeTypeParseException:
        quality = 0
    if quality <= 0:
        raise NotAcceptable(f"gated SPARQL answers {media}")
