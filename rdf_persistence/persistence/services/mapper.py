"""The mapper between generated objects and the graph of an aggregate.

Domain services work on the generated classes; the router works on whole graphs and frames. The
mapper serves the first: ``to_graph`` writes an aggregate root and its owned parts as triples,
``from_graph`` builds the object back, nesting owned parts whether their nodes are IRIs or skolem
IRIs. It is driven by ``SchemaView`` and writes rdflib terms directly, not through linkml's
``rdflib_dumper``/``rdflib_loader``. Both accept pydantic classes (checked against linkml-runtime
1.12.1), so that is not the reason. The reasons are three. The loader reads ``class_class_uri`` from
the class, which the generated classes do not carry (they keep no ``linkml_meta``). The dumper
writes every slot that holds a value, the tracking slots (``bookkeeping``) too, where the session
writes them as statements about the graph IRI. And the dumper fails on a slot that ranges over a
class but holds an IRI string (``Grant.assignee``). Predicates and types are those of the generated
context, which a test checks.

The mapper is a face over three collaborators, one per concern: ``GraphWriter`` (what a value
becomes as a triple), ``GraphReader`` (an owned part is read as the most specific of its stored
types; any other part is refused with ``StoredDataInvalid``, class-hierarchy-parts D-4, DEC-3) and
``SchemaLookup`` (what both ask of the schema). The tracking slots are never written: the session
writes them as statements about the graph IRI, and ``from_graph`` reads them from there.

A ``uri`` value is taken as an absolute IRI; CURIEs are not expanded on reading or by
``to_graph``. A mapper given ``expand_iri`` (the service kit's, from the generated context) expands
them in ``expanded``, which a unit of work calls on each root at commit (model-extension D-5): the
string arguments of the toolkit's verbs and anything written through ``add_graph`` are not expanded.

The value path: ``value_to_graph`` and ``value_from_graph`` write and read a value, a class with no
identifier, at a root IRI the caller names and keeps (never a blank node: nothing would name it).
A nested class with no identifier is a blank node, followed from the root whatever its label. On
reading, a multivalued slot with no statement is an empty list, and nested values come back sorted
by their JSON, so the order does not depend on the graph. The aggregate path is unchanged.

``GeneratedModels`` lives in ``generated_models`` and stays importable from here, with its two
factories, ``generated_models`` and ``generated_models_of``, defined here.
"""

import importlib
import pkgutil
from collections.abc import Callable, Iterable
from types import ModuleType
from typing import Any, cast

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.generated_models import GeneratedModels
from rdf_persistence.persistence.services.graph_reader import GraphReader
from rdf_persistence.persistence.services.graph_writer import GraphWriter
from rdf_persistence.persistence.services.schema_lookup import SchemaLookup
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import Served
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_annotations import (
    flag,
    is_bookkeeping,
    is_tenant_root,
    slot_field,
)
from rdf_persistence.schema.services.schema_roots import aggregate_roots, kebab_case
from rdf_persistence.schema.services.schema_slots import holds_owned_part
from rdf_persistence.schema.services.served_structure import holds_iri_value

__all__ = ["GeneratedModels", "Mapper", "generated_models", "generated_models_of", "new_part"]


def generated_models(*modules: ModuleType) -> GeneratedModels:
    """The generated classes of ``modules``, for ``Mapper``."""
    return GeneratedModels(modules)


def generated_models_of(package: ModuleType, *modules: ModuleType) -> GeneratedModels:
    """The generated classes of every module of ``package``, and of ``modules``, for ``Mapper``."""
    found = [
        importlib.import_module(f"{package.__name__}.{info.name}")
        for info in pkgutil.iter_modules(package.__path__)
    ]
    return GeneratedModels([*found, *modules])


def new_part[M: BaseModel](
    cls: type[M], root_iri: str, *, iris: Iris = DEFAULT_IRIS, tenant: str = "", **fields: Any
) -> M:
    """A part of the aggregate rooted at ``root_iri``, with an IRI minted by ``iris`` (default
    policy: ``{root}/parts/{uuid4}``); ``tenant`` is the tenant the aggregate is in (PD-3).

    Shortcut: the ``{type}`` is the kebab-case name of ``cls``; the generated class does not carry an
    ``rp_iri_type``. A policy that needs ``{type}`` refuses a class whose type differs (``InvalidIri``).

    A part whose class is ``Described`` has a required ``id``, so it cannot be built without one;
    domain code builds it here, and the IRI is kept across commits because it is the node's IRI in
    the graph. (Minting inside ``add`` is impossible: the object does not exist before it has an id.)
    """
    minted = iris.mint_part(tenant, root_iri, kebab_case(cls.__name__))
    return cls(id=str(minted), **fields)


class Mapper:
    """Maps the generated classes of a schema to and from the triples of an aggregate.

    It keeps no model of its own (PD-24): it reads each class and slot from ``SchemaView`` as it
    goes, remembering only the induced slots of a class and their predicates. It holds the limit on
    the roots of one commit, ``max_roots`` of its ``limits`` (a fresh ``LimitSettings`` unless
    given), which every ``UnitOfWork`` over it and the reference collections' cascade share.

    ``expand_iri``, when given (the service kit passes the generated context's expansion), turns a
    compact IRI such as ``ex:b1`` into the full IRI; ``expanded`` applies it to the IRI slots of a
    root. Without it every value is kept as given.
    """

    def __init__(
        self,
        view: SchemaView,
        models: GeneratedModels,
        *,
        limits: LimitSettings | None = None,
        expand_iri: Callable[[str], str] | None = None,
    ) -> None:
        self.view = view
        self._expand_iri = expand_iri
        self._max_roots = (limits or LimitSettings()).max_roots
        self._schema = SchemaLookup(view, models)
        self._writer = GraphWriter(self._schema)
        self._reader = GraphReader(self._schema)
        classes = list(view.all_classes().values())
        self._roots = {c.name for c in aggregate_roots(view, classes)} | {
            c.name for c in classes if is_tenant_root(c)
        }

    @property
    def max_roots(self) -> int:
        """The most roots one commit may hold (``CommitTooLarge`` beyond it)."""
        return self._max_roots

    def is_root(self, cls: type[BaseModel]) -> bool:
        """True for an aggregate root or the tenant root: what a session stores as a graph."""
        return self._schema.names.get(cls.__name__) in self._roots

    # -- writing -----------------------------------------------------------------------------

    def expanded(self, obj: BaseModel) -> BaseModel:
        """``obj`` with each compact IRI in an IRI slot expanded, as the generated context expands it.

        Without ``expand_iri`` it is ``obj`` itself. Otherwise it is a copy in which every value of a
        slot that holds an IRI (and is no enum) passes through ``expand_iri``, on ``obj`` and on its
        owned parts, single or multivalued. The ``id`` of ``obj`` and of its parts is never changed,
        nor a tracking slot; a value no declared prefix expands is kept as given.
        """
        if self._expand_iri is None:
            return obj
        name = self._schema.names[type(obj).__name__]
        changes: dict[str, Any] = {}
        for slot, _ in self._schema.slots_of(name):
            if is_bookkeeping(slot):
                continue
            field = slot_field(slot)
            value = getattr(obj, field)
            if value is None:
                continue
            if holds_owned_part(self.view, slot):
                changes[field] = self._each(value, self.expanded)
            elif holds_iri_value(self.view, slot):
                changes[field] = self._each(value, self._expand_text)
        return obj.model_copy(update=changes)

    def _expand_text(self, value: Any) -> Any:
        """``value`` expanded when it is text; an object in an IRI slot is left to its own check."""
        return self._expand_iri(value) if self._expand_iri and isinstance(value, str) else value

    @staticmethod
    def _each(value: Any, change: Callable[[Any], Any]) -> Any:
        return [change(item) for item in value] if isinstance(value, list) else change(value)

    def to_triples(self, obj: BaseModel) -> Iterable[Triple]:
        """The triples of ``obj`` and its owned parts: what ``Session`` takes, without tracking."""
        # rdflib types a graph's terms as Node; the mapper writes only URIs, literals and blank nodes
        return cast(Iterable[Triple], self.to_graph(obj))

    def to_graph(self, obj: BaseModel) -> Graph:
        """The triples of ``obj`` and its owned parts, without the tracking statements."""
        graph = Graph()
        self._writer.write(obj, URIRef(getattr(obj, "id")), graph)  # noqa: B009 -- a root has an id
        return graph

    def served(self, command: Activity) -> Served:
        """``command`` as a ``Served`` for the transaction that commits it (message-bus PD-8).

        Its ``activity`` is the command without its payload slots (``payload: true`` on the induced
        slot of its class); its ``triples`` are its own statements without ``rdf:type``, the payload
        slots and the slots the session fills; its ``types`` are its class and every ancestor up to
        ``prov:Activity``.

        Raises:
            ValueError: ``command`` is no activity, or its id is not the provisional ``urn:uuid:``
                IRI that ``command()`` gives (an id already placed under a policy is refused).
        """
        if (name := self._schema.names.get(type(command).__name__)) is None:
            raise ValueError(f"{type(command).__name__} is not a class of the schema")
        payload = {
            slot_field(s): None
            for s, _ in self._schema.slots_of(name)
            if flag(s, RpAnnotation.PAYLOAD)
        }
        types = v.activity_types(name, self.view)  # the mapper's view knows a consumer's classes
        own = command.model_copy(update={**payload, **dict.fromkeys(v.SESSION_FILLED)})
        graph = self.to_graph(own)
        graph.remove((URIRef(command.id), RDF.type, None))
        return Served(command.model_copy(update=payload), list(self._triples(graph)), types)

    @staticmethod
    def _triples(graph: Graph) -> Iterable[Triple]:
        # rdflib types a graph's terms as Node; the mapper writes only URIs, literals and blank nodes
        return cast(Iterable[Triple], graph)

    def value_to_graph(self, obj: BaseModel, root: URIRef) -> Graph:
        """The triples of a value ``obj`` (a class with no identifier) at the named ``root``.

        Nested values with no identifier are blank nodes.

        Raises:
            ValueError: the class of ``obj`` is not in the schema, or has an identifier.
            TypeError: ``root`` is not a ``URIRef``.
        """
        self._schema.check_value(type(obj), root, "write it with to_graph")
        graph = Graph()
        self._writer.write(obj, root, graph, values=True)
        return graph

    # -- reading -----------------------------------------------------------------------------

    def from_graph[M: BaseModel](
        self, cls: type[M], iri: str, graph: Graph, graph_iri: URIRef | None
    ) -> M:
        """The object of class ``cls`` rooted at ``iri``, owned parts nested.

        The tracking slots are read from the statements about ``graph_iri`` (PD-7): the graph IRI
        ``Session.get_graph`` returns with the aggregate. None (an activity has no tracking graph)
        leaves them unset.

        Raises:
            ValueError: ``graph`` has no statement about ``iri``, or its owned parts form a cycle.
        """
        return self._reader.read_root(cls, iri, graph, graph_iri)

    def value_from_graph[M: BaseModel](self, cls: type[M], graph: Graph, root: URIRef) -> M:
        """The value of class ``cls`` (no identifier) rooted at the named ``root``.

        Nested values are followed from the root, whatever their blank-node labels.

        Raises:
            ValueError: ``cls`` is not in the schema or has an identifier, or ``graph`` has no
                statement about ``root``.
            TypeError: ``root`` is not a ``URIRef``.
        """
        return self._reader.read_value(cls, graph, root)
