"""The reading of a body into triples (split-the-api-kit D-1).

``BodyParser`` turns the bytes of a request into the settled graph of one node and its parts, or the
JSON-LD body into the plain JSON it stands for. It sits above ``PartSettler`` and ``Renderer`` and
below ``Documents``.
"""

from typing import Any, cast

import anyio.to_thread
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, Graph, URIRef

from rdf_persistence.api.services.document_classes import DocumentClasses
from rdf_persistence.api.services.document_render import Renderer
from rdf_persistence.api.services.document_scope import PLAIN_ID, DocumentScope
from rdf_persistence.api.services.part_settling import PartSettler
from rdf_persistence.api.services.plain_bodies import PlainBodies
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.core.services.artifacts import (
    CONTEXT_KEY,
)
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import Reference
from rdf_persistence.schema.services.served_structure import (
    refuse_internal,
    refuse_toolkit_filled,
    toolkit_filled_predicates,
)


class BodyParser:
    """A request body as the settled graph of its node, or the refusal."""

    def __init__(
        self,
        scope: DocumentScope,
        classes: DocumentClasses,
        plain: PlainBodies,
        settler: PartSettler,
        renderer: Renderer,
    ) -> None:
        self._scope = scope
        self._filled = toolkit_filled_predicates(scope.view)
        self._classes = classes
        self._plain = plain
        self._settler = settler
        self._renderer = renderer

    async def parse(
        self,
        data: bytes,
        media_type: str,
        cls: ClassDefinition,
        iri: str,
        *,
        creating: bool,
        tenant: str,
    ) -> tuple[Graph, set[URIRef]]:
        """The triples of the body ``data`` and the subjects it names: one node of class ``cls`` rooted
        at ``iri``, with its parts.

        A JSON body is expanded with the generated context, its nodes typed by the schema; a JSON-LD
        body is used as it is. The root has the IRI of the path; on a create that IRI is minted, so a
        body naming one is refused, and on a replace a body naming another is refused. A part without
        an IRI gets one from the IRI policy, by its class (PD-7a); ``tenant`` is the tenant of ``iri``.

        Parts are nested under the root when the policy's part template says so, and a subject outside
        the root is refused. Otherwise (PD-7) only the root and the parts minted now are accepted
        here, and every other subject IRI of the body is returned as ``named``, for the caller to
        check against what the aggregate stores; ``named`` is empty for nested parts.

        Raises:
            InvalidBody: The body is not a JSON object, is not valid JSON-LD, uses a remote context, or
                describes anything but the one node and its parts; or a part needs a ``{type}`` in
                its IRI and has no ``rdf:type`` that is an owned class of the schema.
        """
        graph, named, _ = await self._parsed(data, media_type, cls, iri, creating, tenant)
        self._require_own_references(graph, tenant)
        return graph, named

    def _require_own_references(self, graph: Graph, tenant: str) -> None:
        """Every value of a slot that refers to a tenant aggregate names an aggregate of ``tenant`` (#884)."""
        for reference in self.references_in(graph):
            if not self._scope.iris.is_aggregate(tenant, reference.value):
                raise InvalidBody(
                    f"{reference.key} names {reference.value}, which is no aggregate of this tenant"
                )

    def references_in(self, graph: Graph) -> list[Reference]:
        """The distinct values the slots of ``graph`` that refer to a tenant aggregate hold, with their slot (#932).

        The caller checks them against what the commit leaves (``reference_check``): the shape is
        checked by ``parse``, which is why a value of another tenant never gets that far.
        """
        references = self._scope.references
        found = {
            (slot.key, str(value), slot.range_name): Reference(
                key=slot.key, value=str(value), slot=slot
            )
            for subject, kind in graph.subject_objects(RDF.type)
            for predicate, slot in references.get(kind, {}).items()
            for value in graph.objects(subject, predicate)
        }
        return list(found.values())

    async def _parsed(
        self,
        data: bytes,
        media_type: str,
        cls: ClassDefinition,
        iri: str,
        creating: bool,
        tenant: str,
    ) -> tuple[Graph, set[URIRef], set[URIRef]]:
        """What ``parse`` answers, and the IRIs it minted for the parts."""
        document = self._plain._document(data, media_type, cls)
        graph = await anyio.to_thread.run_sync(self._plain._triples, document)
        refuse_internal(graph, self._scope.internal)
        refuse_toolkit_filled(graph, self._filled)
        return self._settler._settle(graph, cls, URIRef(iri), creating, tenant)

    async def framed_body(
        self,
        data: bytes,
        cls: ClassDefinition,
        iri: str,
        *,
        creating: bool,
        tenant: str,
    ) -> dict[str, Any]:
        """The plain JSON body that the JSON-LD body ``data`` stands for (DEC-7).

        The body is parsed as JSON-LD first, so it is refused as ``parse`` refuses it; the settled
        graph is then framed as a JSON read frames it. The ``id`` of every node the parse minted (the
        parts, and the root of a create) is left out, so that parsing the result as JSON mints them
        again and a create does not name its parts.

        Raises:
            InvalidBody: As ``parse`` for a JSON-LD body.
            PayloadTooLarge: As ``parse``.
        """
        graph, _, minted = await self._parsed(data, JSON_LD, cls, iri, creating, tenant)
        if creating:
            minted = {*minted, URIRef(iri)}
        kind = self._classes.stored_class(
            cls, (str(t) for t in graph.objects(URIRef(iri), RDF.type))
        )
        framed = await anyio.to_thread.run_sync(self._renderer.frame, graph, kind)
        framed.pop(CONTEXT_KEY, None)
        plain = self._renderer._without_languages(framed, kind.name)
        return cast(dict[str, Any], self._without_ids(plain, {str(m) for m in minted}))

    def _without_ids(self, value: Any, minted: set[str]) -> Any:
        """``value`` without the ``id`` of each node whose IRI is in ``minted``, at any depth."""
        if isinstance(value, list):
            return [self._without_ids(item, minted) for item in value]
        if not isinstance(value, dict):
            return value
        given = value.get(PLAIN_ID)
        drop = isinstance(given, str) and self._classes.expand_iri(given) in minted
        return {
            k: self._without_ids(item, minted)
            for k, item in value.items()
            if k != PLAIN_ID or not drop
        }
