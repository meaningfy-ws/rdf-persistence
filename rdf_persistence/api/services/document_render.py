"""The representations of a stored graph: framed JSON and JSON-LD, serialised RDF, summaries (split-the-api-kit D-1).

``Renderer`` builds a representation from the stored graph: JSON and JSON-LD by framing it with the
type's frame, Turtle by serialising it. The statements the session makes about a graph (its version
and tracking) are bookkeeping, not content, and are left out. It sits above ``PlainBodies`` and below
``PartSettler`` and ``BodyParser``.
"""

import json
from collections.abc import Iterable, Sequence
from typing import Any

import anyio.to_thread
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, Dataset, Graph, Literal, URIRef

from rdf_persistence.api.services import summaries as summary_items
from rdf_persistence.api.services.document_classes import DocumentClasses
from rdf_persistence.api.services.document_scope import (
    GRAPH_KEY,
    LANGUAGE_KEY,
    NATIVE,
    PLAIN_ID,
    VALUE_KEY,
    XML_FORBIDDEN,
    DocumentScope,
)
from rdf_persistence.core.domain.exceptions import (
    NotAcceptable,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.core.domain.media import DATASET_REPRESENTATIONS, JSON, JSON_LD, RDF_XML
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.core.services.artifacts import (
    CONTEXT_KEY,
)
from rdf_persistence.iris.domain.layout import unskolemised
from rdf_persistence.persistence.services import jsonld
from rdf_persistence.persistence.services.jsonld import (
    LOADER,
    JsonLdError,
    dataset_of,
)
from rdf_persistence.schema.services.schema_annotations import annotation_text


class Renderer:
    """A stored graph as the text of a media type, as a framed node, or as summaries."""

    def __init__(self, scope: DocumentScope, classes: DocumentClasses) -> None:
        self._scope = scope
        self._classes = classes

    async def render(
        self, stored: Graph, graph_iri: URIRef, cls: ClassDefinition, media_type: str
    ) -> str:
        """``stored``, the graph read for an aggregate of class ``cls``, as ``media_type`` text.

        ``graph_iri`` is the graph the session read it from: the statements about it are left out, and
        so are the values of the ``internal`` slots, which no representation shows. JSON and JSON-LD
        come from framing; JSON loses the language tag of a value (it keeps the published ``string``
        schema), JSON-LD and the RDF serialisations keep it. N-Quads and TriG hold the aggregate in the
        graph ``graph_iri``; the other RDF serialisations hold its triples.

        Raises:
            NotAcceptable: The aggregate has no form in ``media_type``; RDF/XML cannot write a
                predicate that ends where no XML name can start.
        """
        whole = Dataset() if media_type in DATASET_REPRESENTATIONS else Graph()
        shown = whole.graph(graph_iri) if isinstance(whole, Dataset) else whole
        framing = media_type in (JSON, JSON_LD)
        for s, p, o in stored:
            if s != graph_iri and p not in self._scope.internal:
                if framing:  # a part with no identifier is framed inline, with no id (#729)
                    s, o = unskolemised(graph_iri, s), unskolemised(graph_iri, o)
                shown.add((s, p, o))
        if not framing:
            return await anyio.to_thread.run_sync(_serialised, whole, media_type)
        if media_type == JSON:
            self._scope.stored.refuse_invalid(shown, cls.name)  # DD-21
        framed = await anyio.to_thread.run_sync(self.frame, shown, cls)
        if media_type == JSON:
            framed.pop(CONTEXT_KEY, None)
            return json.dumps(self._without_languages(framed, cls.name), ensure_ascii=False)
        return json.dumps(framed, ensure_ascii=False)

    def plain(self, framed: dict[str, Any], cls: ClassDefinition) -> dict[str, Any]:
        """The plain JSON of ``framed``, the JSON-LD ``render`` gives for ``cls``; an ill-typed part is no refusal here."""
        content = {key: value for key, value in framed.items() if key != CONTEXT_KEY}
        plain: dict[str, Any] = self._without_languages(content, cls.name)
        return plain

    def _without_languages(self, value: Any, class_name: str) -> Any:
        """``value``, a framed node of class ``class_name``, with each value object ``{"@value": v, "@language": l}`` replaced by ``v``, at any depth.

        A language-string slot keeps its value objects (PD-15); a node is read as the class it says it
        is, so the slots of a part or a subclass are looked up in their own class.
        """
        if isinstance(value, list):
            return [self._without_languages(item, class_name) for item in value]
        if not isinstance(value, dict):
            return value
        if value.keys() == {VALUE_KEY, LANGUAGE_KEY}:
            return value[VALUE_KEY]
        class_name = self._classes._named_class(value, class_name, everywhere=True)
        kept = self._scope.lang_slots[class_name]
        return {
            key: item if key in kept else self._without_languages(item, class_name)
            for key, item in value.items()
        }

    @staticmethod
    def require_form(triples: Iterable[Triple], media_type: str) -> None:
        """Raise unless the aggregate ``triples`` can be served as ``media_type``; a write calls it before it stores.

        Only RDF/XML can fail (see ``render``): the others write any graph, so the check costs a
        serialisation for RDF/XML alone.

        Raises:
            NotAcceptable: ``triples`` have no form in ``media_type``.
        """
        if media_type == RDF_XML:
            graph = Graph()
            for triple in triples:
                graph.add(triple)
            _serialised(graph, media_type)

    def frame(self, graph: Graph, cls: ClassDefinition) -> dict[str, Any]:
        """The aggregate of class ``cls`` in ``graph``, framed with the generated frame and compacted with the generated context."""
        frame = {**self._classes._frame_of(cls.name), CONTEXT_KEY: self._scope.context}
        expanded = _expanded(graph)
        framed: dict[str, Any] = jsonld.frame(expanded, frame, LOADER)
        return framed

    def summary_predicates(
        self,
        cls: ClassDefinition,
        fields: Iterable[str] | None = None,
        readable: frozenset[str] | None = None,
    ) -> list[str]:
        """The predicates a summary page of ``cls`` reads (``ListPlan.summary_predicates``); ``fields`` and ``readable`` as ``summaries`` takes them."""
        return summary_items.predicates(self._scope.view, cls, fields, readable)

    async def summaries(
        self,
        items: Sequence[tuple[URIRef, Graph]],
        cls: ClassDefinition,
        *,
        fields: Iterable[str] | None = None,
        readable: frozenset[str] | None = None,
    ) -> list[dict[str, Any]]:
        """The plain JSON summary of each of ``items`` (a ``CataloguePage``'s, listed as ``cls``), in their order (D-6, D-7).

        The page is framed once, with the generated context, so a value is the body's. ``fields``
        names the slots to show (``None``: the class's default); ``readable`` is the seam's answer
        for the caller (``AccessPolicy.readable_slots``, ``None`` for all).
        """
        page = Graph()
        for _, graph in items:
            page += graph
        nodes = await anyio.to_thread.run_sync(self._summary_nodes, page, cls)
        keys = summary_items.item_keys(
            summary_items.label_slot(self._scope.view, cls, readable),
            summary_items.shown_slots(self._scope.view, cls, fields, readable),
        )
        asked = summary_items.stamps_asked(self._scope.view, cls, fields)
        result = []
        for root, graph in items:
            types = [str(t) for t in graph.objects(root, RDF.type)]
            item = summary_items.item_of(
                root,
                nodes.get(str(root)),
                self._classes.rendered_class(types).name,
                str(annotation_text(self._classes.served_class(types), RpAnnotation.RP_PATH)),
                keys,
            )
            result.append({**item, **summary_items.stamp_values(graph, root, asked)})
        return result

    def _summary_nodes(self, page: Graph, cls: ClassDefinition) -> dict[str, Any]:
        """The nodes of ``page`` framed once as the summary of ``cls`` and shown as plain JSON, by IRI."""
        if cls.name not in self._scope.summary_frames:
            self._scope.summary_frames[cls.name] = summary_items.summary_frame(
                self._classes._frame_of(cls.name)
            )
        frame = {**self._scope.summary_frames[cls.name], CONTEXT_KEY: self._scope.context}
        expanded = _expanded(page)
        framed = jsonld.frame(expanded, frame, {**LOADER, **summary_items.FRAME_OPTIONS})
        return {
            self._classes.expand_iri(node[PLAIN_ID]): self._without_languages(node, cls.name)
            for node in framed.get(GRAPH_KEY, [])
        }


def _expanded(stored: Graph) -> Any:
    """``stored`` as an expanded JSON-LD document.

    Raises:
        StoredDataInvalid: A stored literal does not parse as its datatype; the text does not quote it.
    """
    try:
        return jsonld.from_rdf(dataset_of(stored), NATIVE)
    except JsonLdError as error:
        raise StoredDataInvalid("a stored literal does not parse as its datatype") from error


def _serialised(rdf: Graph, media_type: str) -> str:
    """``rdf`` as the RDF serialisation ``media_type``; a dataset type takes a ``Dataset`` holding the named graph."""
    if media_type != RDF_XML:
        return str(rdf.serialize(format=media_type))
    if any(isinstance(o, Literal) and XML_FORBIDDEN.search(str(o)) for o in rdf.objects()):
        raise NotAcceptable(f"this aggregate has no {media_type} form: a value XML cannot hold")
    try:
        return str(rdf.serialize(format=media_type))
    except ValueError as refusal:  # rdflib's RDF/XML writer: "Can't split <predicate>"
        raise NotAcceptable(f"this aggregate has no {media_type} form") from refusal
