"""What a comment must satisfy before it is stored: its target, anchor, audience and joined transaction (PD-12, D-2, D-14)."""

from collections.abc import Callable, Iterable, Sequence

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    PostComment,
    TextPositionSelector,
    TextQuoteSelector,
)
from rdf_persistence.core.domain.exceptions import InvalidBody, InvalidIri, NotFound, UnknownRole
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import graph_iri, is_skolem_of
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_roots import is_toolkit_written


def collected_in(transaction: Transaction | None, iri: str) -> tuple[Triple, ...] | None:
    """The triples ``transaction`` collected for ``iri``, none without one or when it collected none.

    Raises:
        NotFound: The transaction removes ``iri``: a comment would outlive its target.
    """
    if transaction is None:
        return None
    if transaction.removes(iri):
        raise NotFound(f"{iri} is removed in this transaction; it takes no comment")
    return transaction.collected_triples(iri)


def graph_of(triples: Iterable[Triple]) -> Graph:
    """The triples a transaction collected for an aggregate, as a graph to read."""
    graph = Graph()
    for triple in triples:
        graph.add(triple)
    return graph


class CommentChecks:
    """The checks of a comment, before the caller's session stores or joins it."""

    def __init__(
        self,
        session: Session,
        *,
        view: SchemaView,
        policy: AccessPolicy,
        decode: Callable[[str, Graph], Comment | None],
    ) -> None:
        self._session = session
        self._policy = policy
        self._decode = decode
        # the classes the toolkit writes, other than the web annotation an application may write too
        self._written = {
            view.get_uri(c, expand=True)
            for c in view.all_classes().values()
            if is_toolkit_written(c)
        } - {str(v.ANNOTATION)}

    def require_joinable(
        self, transaction: Transaction | None, command: PostComment | None
    ) -> None:
        """A transaction given is open and of this session, and takes no ``command`` of its own."""
        if transaction is None:
            return
        transaction._require_open_of(self._session)
        if command is not None:
            raise ValueError("a comment in a transaction is served by the transaction's command")

    async def require_commentable(self, iri: str, collected: Sequence[Triple] | None) -> None:
        """The aggregate exists and is not a comment or another toolkit-written aggregate (a transition
        record): an annotation the application wrote takes one. ``collected`` are the triples the
        caller's transaction holds for it, read instead of the store (D-14)."""
        if collected is not None:
            graph = graph_of(collected)
        else:
            graph, _, _ = await self._session.stored_graph(iri)
        if self._decode(iri, graph) is not None or self.toolkit_written(iri, graph):
            raise InvalidIri(f"{iri} is written by the toolkit; it takes no comment")

    async def require_anchor(
        self,
        iri: str,
        anchor: Anchor,
        reply_to: str | None,
        collected: Sequence[Triple] | None = None,
    ) -> None:
        """The anchor is one the toolkit takes (D-2): refusals in the order of the design, each naming its field.

        Without a transaction the graph read is the caller's view, so the answer never tells whether
        a slot the caller may not read holds text. With one (``collected``), it reads the triples the
        caller collected, not the caller's view. The quote and the positions are not compared with that text (DEC-3).
        """
        if reply_to is not None:
            raise InvalidBody("a reply is anchored by the comment it answers")
        if collected is not None:  # written in the caller's transaction: what it holds is the graph
            graph = graph_of(collected)
        else:
            graph, _, _ = await self._session.get_graph(iri)
        source = URIRef(anchor.has_source)
        self.require_source(iri, source, graph)
        selector, prop = anchor.has_selector, anchor.anchored_property
        if selector is not None and prop is None:
            raise InvalidBody("a selector needs the anchored property")
        if prop is not None and not any(
            isinstance(o, Literal) for o in graph.objects(source, URIRef(prop))
        ):
            raise InvalidBody(f"{prop} holds no text on {source}")
        self.require_selector(selector)

    @staticmethod
    def require_source(iri: str, source: URIRef, graph: Graph) -> None:
        """The source is ``iri`` or an IRI subject of its graph, never a blank node, its skolem IRI
        or the graph's own IRI (the tracking statements are about it)."""
        known = str(source) == iri or (
            source != graph_iri(iri)
            and any(True for _ in graph.triples((source, None, None)))
            and not is_skolem_of(graph_iri(iri), source)
        )
        if not known:
            raise InvalidBody(f"anchor source {source} is not {iri} or one of its parts")

    @staticmethod
    def require_selector(selector: TextPositionSelector | TextQuoteSelector | None) -> None:
        """A position selector does not start after its end, and a quote is not blank."""
        if (
            isinstance(selector, TextPositionSelector)
            and selector.start_position > selector.end_position
        ):
            raise InvalidBody("the position selector has its start after end")
        if isinstance(selector, TextQuoteSelector) and not selector.exact_text.strip():
            raise InvalidBody("the quoted text is blank")

    def toolkit_written(self, iri: str, graph: Graph) -> bool:
        """True when the root is typed with a toolkit-written class other than the web annotation."""
        return any(str(t) in self._written for t in graph.objects(URIRef(iri), RDF.type))

    def require_valid(self, text: str, audience: Sequence[str], references: Sequence[str]) -> None:
        if not text.strip():
            raise InvalidBody("a comment needs text")
        if undefined := [r for r in audience if not self._policy.grantable(r)]:
            raise UnknownRole(f"no tenant or aggregate role is defined as {undefined}")
        if foreign := self._session.not_aggregates(references):
            raise InvalidIri(f"not aggregates of the tenant: {foreign}")
