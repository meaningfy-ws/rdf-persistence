"""The documents of the generic API: bodies in, the shapes, representations out (PD-14, PD-12).

A body is JSON, which the generated context turns into RDF, or JSON-LD, which is used as it comes.
Either way the router gets the triples of one node rooted at the IRI of the path, validated against
the generated shapes. No generated class is used here (D-2): the schema, the context, the frames and
the shapes, read from the folder the generator wrote them to, say everything.

A representation is built from the stored graph: JSON and JSON-LD by framing it with the type's
frame, Turtle by serialising it. The statements the session makes about a graph (its version and
tracking) are bookkeeping, not content, and are left out.
"""

from collections.abc import Iterable, Sequence
from functools import cached_property
from pathlib import Path
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, URIRef

from rdf_persistence.api.services.body_parsing import BodyParser
from rdf_persistence.api.services.document_classes import DocumentClasses
from rdf_persistence.api.services.document_render import Renderer
from rdf_persistence.api.services.document_scope import DocumentScope, slot_iri
from rdf_persistence.api.services.part_settling import PartSettler
from rdf_persistence.api.services.plain_bodies import PlainBodies
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import Reference
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.schema.services.shacl import require_conforms


class Documents:
    """The schema's context, frames and shapes, and what turns a body into triples and triples into a body."""

    def __init__(
        self,
        view: SchemaView,
        folder: Path,
        iris: Iris = DEFAULT_IRIS,
        *,
        limits: LimitSettings | None = None,
    ) -> None:
        """Read the artefacts the generator wrote to ``folder`` for the schema ``view``; new parts get
        their IRIs from ``iris`` (default: the default policy). A body holds at most
        ``limits.max_document_nodes`` objects and list values (a fresh ``LimitSettings`` unless
        given); with the byte bound, that keeps one request from costing a minute."""
        self._scope = DocumentScope.of(view, folder, iris, limits=limits)
        self._classes = DocumentClasses(self._scope)
        self._plain = PlainBodies(self._scope, self._classes)
        self._settler = PartSettler(self._scope, self._classes)
        self._renderer = Renderer(self._scope, self._classes)
        self._parser = BodyParser(
            self._scope, self._classes, self._plain, self._settler, self._renderer
        )
        # public attributes, as before: the face test reads the class, where a property would show
        self.context: dict[str, Any] = self._scope.context
        self.shapes = self._scope.shapes

    @cached_property
    def tenant_root(self) -> ClassDefinition:
        """The class of the tenant's root object."""
        return self._classes.tenant_root

    def family(self, cls: ClassDefinition) -> set[URIRef]:
        """The IRIs of ``cls`` and of the classes derived from it."""
        return self._classes.family(cls)

    def serves(self, cls: ClassDefinition, types: Iterable[str]) -> bool:
        """Whether ``cls``, or a class derived from it, is among the class IRIs ``types``."""
        return self._classes.serves(cls, types)

    @cached_property
    def aggregates(self) -> dict[str, ClassDefinition]:
        """The aggregate types the generic router serves, by the path they are served at."""
        return self._classes.aggregates

    def served_class(self, types: Iterable[str]) -> ClassDefinition:
        """The served class a stored member is of, from the IRIs of its ``types`` (PD-5)."""
        return self._classes.served_class(types)

    def stored_class(self, cls: ClassDefinition, types: Iterable[str]) -> ClassDefinition:
        """The class a stored node is of: the most specific of ``cls``'s family among ``types``."""
        return self._classes.stored_class(cls, types)

    def rendered_class(
        self, types: Iterable[str], cls: ClassDefinition | None = None
    ) -> ClassDefinition:
        """The class a stored member of the route of ``cls`` is rendered as, from its class IRIs ``types``."""
        return self._classes.rendered_class(types, cls)

    def require_frames(self) -> None:
        """Read the frame of every type the service serves, so a folder without one stops start-up."""
        self._classes.require_frames()

    # -- reading a body ------------------------------------------------------------------------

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
        at ``iri``, with its parts."""
        return await self._parser.parse(
            data, media_type, cls, iri, creating=creating, tenant=tenant
        )

    def references_in(self, graph: Graph) -> list[Reference]:
        """The distinct values of the slots of ``graph`` that refer to a tenant aggregate, with their slot (#932)."""
        return self._parser.references_in(graph)

    async def framed_body(
        self,
        data: bytes,
        cls: ClassDefinition,
        iri: str,
        *,
        creating: bool,
        tenant: str,
    ) -> dict[str, Any]:
        """The plain JSON body that the JSON-LD body ``data`` stands for (DEC-7)."""
        return await self._parser.framed_body(data, cls, iri, creating=creating, tenant=tenant)

    def body_class(self, body: dict[str, Any], cls: ClassDefinition) -> ClassDefinition:
        """The class ``body`` says it is, ``cls`` or a subclass of it; ``cls`` when it names none."""
        return self._plain.body_class(body, cls)

    def field_names(self, cls: ClassDefinition) -> frozenset[str]:
        """The JSON names of the slots of ``cls`` a client writes: all but the ``internal`` and ``toolkit_filled`` ones."""
        return self._plain.field_names(cls)

    def plain_body(self, data: bytes) -> dict[str, Any]:
        """The JSON object ``data`` holds, within the bound on objects and values."""
        return self._plain.plain_body(data)

    def typed_document(self, body: dict[str, Any], cls: ClassDefinition) -> dict[str, Any]:
        """A plain JSON ``body``, partial or whole, as the JSON-LD document a JSON request is read as."""
        return self._plain.typed_document(body, cls)

    def slot_predicates(self, cls: ClassDefinition, names: Iterable[str]) -> list[URIRef]:
        """The predicates of the slots of ``cls`` among the JSON names ``names``; other names give none."""
        slots = self._scope.slots[cls.name]
        return [slot_iri(self._scope.view, slots[name]) for name in names if name in slots]

    def expand(self, body: dict[str, Any], cls: ClassDefinition) -> Graph:
        """The triples of a plain JSON ``body`` of class ``cls``, as the router reads a JSON request."""
        return self._plain.expand(body, cls)

    def internal_values(self, stored: Graph, replacement: Iterable[Triple]) -> list[Triple]:
        """The statements of ``stored`` that give an ``internal`` slot a value, of the nodes ``replacement`` still describes."""
        return self._settler.internal_values(stored, replacement)

    # -- the shapes ----------------------------------------------------------------------------

    async def validate(self, graph: Graph) -> None:
        """Check ``graph`` against the generated shapes.

        Raises:
            InvalidBody: A shape is violated; the message names the slots.
        """
        await require_conforms(
            graph, self._scope.shapes
        )  # the shapes were warmed up when this was built

    # -- the representations -------------------------------------------------------------------

    async def render(
        self, stored: Graph, graph_iri: URIRef, cls: ClassDefinition, media_type: str
    ) -> str:
        """``stored``, the graph read for an aggregate of class ``cls``, as ``media_type`` text."""
        return await self._renderer.render(stored, graph_iri, cls, media_type)

    def plain(self, framed: dict[str, Any], cls: ClassDefinition) -> dict[str, Any]:
        """The plain JSON of ``framed``, the JSON-LD ``render`` gives for ``cls``, its parts not checked."""
        return self._renderer.plain(framed, cls)

    @staticmethod
    def require_form(triples: Iterable[Triple], media_type: str) -> None:
        """Raise unless the aggregate ``triples`` can be served as ``media_type``; a write calls it before it stores."""
        Renderer.require_form(triples, media_type)

    def frame(self, graph: Graph, cls: ClassDefinition) -> dict[str, Any]:
        """The aggregate of class ``cls`` in ``graph``, framed with the generated frame and compacted with the generated context."""
        return self._renderer.frame(graph, cls)

    def summary_predicates(
        self,
        cls: ClassDefinition,
        fields: Iterable[str] | None = None,
        readable: frozenset[str] | None = None,
    ) -> list[str]:
        """The predicates a summary page of ``cls`` reads (``ListPlan.summary_predicates``); ``fields`` and ``readable`` as ``summaries`` takes them."""
        return self._renderer.summary_predicates(cls, fields, readable)

    async def summaries(
        self,
        items: Sequence[tuple[URIRef, Graph]],
        cls: ClassDefinition,
        *,
        fields: Iterable[str] | None = None,
        readable: frozenset[str] | None = None,
    ) -> list[dict[str, Any]]:
        """The plain JSON summary of each of ``items`` (a ``CataloguePage``'s, listed as ``cls``), in their order (D-6, D-7)."""
        return await self._renderer.summaries(items, cls, fields=fields, readable=readable)

    def expand_iri(self, text: str) -> str:
        """``text`` as the generated context expands an IRI value: ``prefix:local`` becomes the full IRI."""
        return self._classes.expand_iri(text)
