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
from rdf_persistence.api.services.document_scope import DocumentScope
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
        self.context: dict = self._scope.context
        self.shapes = self._scope.shapes

    @cached_property
    def tenant_root(self) -> ClassDefinition:
        """The class of the tenant's root object.

        Raises:
            LookupError: The schema has none or several.
        """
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
        """The served class a stored member is of, from the IRIs of its ``types`` (PD-5).

        Of the served classes whose family meets the types (a member typed only as a subclass with
        no path of its own answers its served root, never the subclass), the most specific one
        (none of the others descends from it); of two unrelated ones, the first by schema name, so
        every read answers the same.

        Raises:
            StoredDataInvalid: None of the types is a class the service serves.
        """
        return self._classes.served_class(types)

    def stored_class(self, cls: ClassDefinition, types: Iterable[str]) -> ClassDefinition:
        """The class a stored node is of: the most specific of ``cls``'s family among ``types``.

        A descendant beats its ancestor; of two unrelated classes, the first by schema name, so
        every read answers the same.

        Raises:
            NotFound: None of the types is ``cls`` or a class derived from it.
        """
        return self._classes.stored_class(cls, types)

    def rendered_class(
        self, types: Iterable[str], cls: ClassDefinition | None = None
    ) -> ClassDefinition:
        """The class a stored member of the route of ``cls`` is rendered as, from its class IRIs ``types``.

        ``cls`` is the route's class; none for a member of a collection, whose route is the served
        class its types name (``served_class``).

        Raises:
            NotFound: None of the types is ``cls`` or a class derived from it.
            StoredDataInvalid: ``cls`` is none and no type is a class the service serves.
        """
        return self._classes.rendered_class(types, cls)

    def require_frames(self) -> None:
        """Read the frame of every type the service serves, so a folder without one stops start-up.

        Raises:
            OSError: A frame is missing.
            LookupError: The schema has no tenant root class.
        """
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
    ) -> dict:
        """The plain JSON body that the JSON-LD body ``data`` stands for (DEC-7).

        The body is parsed as JSON-LD first, so it is refused as ``parse`` refuses it; the settled
        graph is then framed as a JSON read frames it. The ``id`` of every node the parse minted (the
        parts, and the root of a create) is left out, so that parsing the result as JSON mints them
        again and a create does not name its parts.

        Raises:
            InvalidBody: As ``parse`` for a JSON-LD body.
            PayloadTooLarge: As ``parse``.
        """
        return await self._parser.framed_body(data, cls, iri, creating=creating, tenant=tenant)

    def body_class(self, body: dict, cls: ClassDefinition) -> ClassDefinition:
        """The class ``body`` says it is, ``cls`` or a subclass of it; ``cls`` when it names none.

        Raises:
            InvalidBody: The ``type`` names a class that is not ``cls`` or below it.
        """
        return self._plain.body_class(body, cls)

    def field_names(self, cls: ClassDefinition) -> frozenset[str]:
        """The JSON names of the slots of ``cls`` a client writes: all but the ``internal`` and ``toolkit_filled`` ones."""
        return self._plain.field_names(cls)

    def plain_body(self, data: bytes) -> dict:
        """The JSON object ``data`` holds, within the bound on objects and values.

        Raises:
            InvalidBody: ``data`` is not valid JSON, or not an object.
            PayloadTooLarge: The body holds more objects and list values than the limit.
        """
        return self._plain.plain_body(data)

    def expand(self, body: dict, cls: ClassDefinition) -> Graph:
        """The triples of a plain JSON ``body`` of class ``cls``, as the router reads a JSON request.

        The keys are the JSON names of the class's slots; the types of the body and its owned parts
        come from the schema, and the generated context alone decides how the values read.

        Raises:
            InvalidBody: A key is no slot of the class, or names an ``internal`` one, or the body is
                not valid JSON-LD once typed.
        """
        return self._plain.expand(body, cls)

    def internal_values(self, stored: Graph, replacement: Iterable[Triple]) -> list[Triple]:
        """The statements of ``stored`` that give an ``internal`` slot a value, of the nodes ``replacement`` still describes.

        No body can set an internal slot, so a replacement is made without them; adding these keeps
        what the service stored for the root and the parts that persist, which a replace must not erase.
        """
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
        return await self._renderer.render(stored, graph_iri, cls, media_type)

    @staticmethod
    def require_form(triples: Iterable[Triple], media_type: str) -> None:
        """Raise unless the aggregate ``triples`` can be served as ``media_type``; a write calls it before it stores.

        Only RDF/XML can fail (see ``render``): the others write any graph, so the check costs a
        serialisation for RDF/XML alone.

        Raises:
            NotAcceptable: ``triples`` have no form in ``media_type``.
        """
        Renderer.require_form(triples, media_type)

    def frame(self, graph: Graph, cls: ClassDefinition) -> dict:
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
        """The plain JSON summary of each of ``items`` (a ``CataloguePage``'s, listed as ``cls``), in their order (D-6, D-7).

        The page is framed once, with the generated context, so a value is the body's. ``fields``
        names the slots to show (``None``: the class's default); ``readable`` is the seam's answer
        for the caller (``AccessPolicy.readable_slots``, ``None`` for all).
        """
        return await self._renderer.summaries(items, cls, fields=fields, readable=readable)

    def expand_iri(self, text: str) -> str:
        """``text`` as the generated context expands an IRI value: ``prefix:local`` becomes the full IRI.

        It is the inverse of the compaction ``frame`` does and of the expansion a write does
        (``"@type": "@id"`` terms), so a filter value reads as a body value does. Anything the
        context does not expand (a full IRI, an undeclared prefix, a bare word) returns ``text``
        unchanged; the caller's checks then decide. It reads the term map built at construction:
        no pyld call, so nothing waits on the lock.
        """
        return self._classes.expand_iri(text)
