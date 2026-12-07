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

What a value becomes: an owned part, a node; a class-ranged slot that is not owned, or a ``uri``
slot, the IRI; an enum value, its meaning IRI when it has one; anything else, a literal. Internal
slots are written (the toolkit persists them). The tracking slots (``bookkeeping``) are never
written: the session writes them as statements about the graph IRI, and ``from_graph`` reads them
from there.

An owned part is read as the most specific of its stored types among the members of the slot's
range (the range, when concrete, and its concrete descendants); any other part is refused with
``StoredDataInvalid`` (class-hierarchy-parts D-4, DEC-3). A ``uri`` value is taken as an absolute
IRI; CURIEs are not expanded on reading or by ``to_graph``. A mapper given ``expand_iri`` (the
service kit's, from the generated context) expands them in ``expanded``, which a unit of work calls
on each root at commit (model-extension D-5): the string arguments of the toolkit's verbs and
anything written through ``add_graph`` are not expanded.

The value path: ``value_to_graph`` and ``value_from_graph`` write and read a value, a class with no
identifier, at a root IRI the caller names and keeps (never a blank node: nothing would name it).
A nested class with no identifier is a blank node, followed from the root whatever its label. On
reading, a multivalued slot with no statement is an empty list, and nested values come back sorted
by their JSON, so the order does not depend on the graph. The aggregate path is unchanged.
"""

import importlib
import pkgutil
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from types import ModuleType
from typing import Any, cast

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.formatutils import camelcase
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.part_class import PartClasses
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import Served
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_structure import (
    aggregate_roots,
    flag,
    holds_iri,
    holds_lang_string,
    holds_owned_part,
    is_bookkeeping,
    is_tenant_root,
    kebab_case,
    slot_field,
)
from rdf_persistence.schema.services.served_structure import holds_iri_value, rdf_term


class GeneratedModels:
    """The generated classes of some modules, found by the name of the schema class they come from."""

    def __init__(self, modules: Iterable[ModuleType]) -> None:
        self._by_name = {
            name: member
            for module in modules
            for name, member in vars(module).items()
            if isinstance(member, type)
            and issubclass(member, RpModel)
            and member.__module__ == module.__name__
        }

    def classes(self) -> dict[str, type[RpModel]]:
        """Every class, by its name in the generated module."""
        return dict(self._by_name)

    def named(self, schema_name: str) -> type[RpModel]:
        """The generated class of the schema class ``schema_name``; ``LookupError`` if there is none."""
        try:
            return self._by_name[camelcase(schema_name)]
        except KeyError:
            raise LookupError(f"no generated class for {schema_name}") from None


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


@dataclass(frozen=True, slots=True)
class _Walk:
    """What a read carries down the graph: the graph, the nodes on the path (a cycle guard) and
    whether it is the value path (DEC-6)."""

    graph: Graph
    path: frozenset
    values: bool

    def into(self, node: Node) -> "_Walk":
        """The walk one node deeper."""
        return _Walk(self.graph, self.path | {node}, self.values)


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
        self._models = models
        self._schema_names = {camelcase(name): name for name in view.all_classes()}
        self._slots: dict[str, list[tuple[SlotDefinition, URIRef]]] = {}
        self._parts = PartClasses(view)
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
        return self._schema_names.get(cls.__name__) in self._roots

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
        name = self._schema_names[type(obj).__name__]
        changes: dict[str, Any] = {}
        for slot, _ in self._slots_of(name):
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
        self._write(obj, URIRef(getattr(obj, "id")), graph)  # noqa: B009 - a root always has an id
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
        if (name := self._schema_names.get(type(command).__name__)) is None:
            raise ValueError(f"{type(command).__name__} is not a class of the schema")
        payload = {
            slot_field(s): None for s, _ in self._slots_of(name) if flag(s, RpAnnotation.PAYLOAD)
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
        self._check_value(type(obj), root, "write it with to_graph")
        graph = Graph()
        self._write(obj, root, graph, values=True)
        return graph

    def _check_value(self, cls: type[BaseModel], root: object, advice: str) -> None:
        name = self._schema_names.get(cls.__name__)
        if name is None:
            raise ValueError(f"{cls.__name__} is not a class of the schema")
        if self._identifier(name):
            raise ValueError(f"{cls.__name__} has an identifier: {advice}")
        if type(root) is not URIRef:  # a BNode is a str too, and so is a URIRef's parent
            raise TypeError("root must be an IRI (URIRef)")

    def _write(self, obj: BaseModel, subject: Node, graph: Graph, *, values: bool = False) -> None:
        name = self._schema_names[type(obj).__name__]
        graph.add((subject, RDF.type, URIRef(self.view.get_uri(name, expand=True))))
        for slot, predicate in self._slots_of(name):
            if is_bookkeeping(slot):
                continue
            for value in _listed(getattr(obj, slot_field(slot))):
                graph.add((subject, predicate, self._term(slot, value, graph, values=values)))

    def _term(
        self, slot: SlotDefinition, value: Any, graph: Graph, *, values: bool = False
    ) -> Node:
        if self._nests(slot, values):
            return self._write_part(value, graph, values=values)
        if isinstance(value, BaseModel):
            raise ValueError(f"slot {slot.name} holds an object but is not owned: give its IRI")
        return rdf_term(self.view, slot, value)

    def _write_part(self, part: BaseModel, graph: Graph, *, values: bool = False) -> Node:
        identifier = self._identifier(self._schema_names[type(part).__name__])
        node = URIRef(getattr(part, identifier)) if identifier else BNode()
        self._write(part, node, graph, values=values)
        return node

    def _nests(self, slot: SlotDefinition, values: bool) -> bool:
        """True when the slot's value is a node written and read with its owner: an owned part, or
        on the value path a class with no identifier."""
        return holds_owned_part(self.view, slot) or bool(
            values
            and slot.range in self.view.all_classes()
            and self._identifier(slot.range) is None
        )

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
        root = URIRef(iri)
        if (root, None, None) not in graph:
            raise ValueError(f"the graph has no statements about {iri}")
        return self._read(cls, root, graph_iri, _Walk(graph, frozenset(), False))

    def value_from_graph[M: BaseModel](self, cls: type[M], graph: Graph, root: URIRef) -> M:
        """The value of class ``cls`` (no identifier) rooted at the named ``root``.

        Nested values are followed from the root, whatever their blank-node labels.

        Raises:
            ValueError: ``cls`` is not in the schema or has an identifier, or ``graph`` has no
                statement about ``root``.
            TypeError: ``root`` is not a ``URIRef``.
        """
        self._check_value(cls, root, "read it with from_graph")
        if (root, None, None) not in graph:
            raise ValueError(f"the graph has no statements about {root}")
        return self._read(cls, root, None, _Walk(graph, frozenset(), True))

    def _read[M: BaseModel](
        self,
        cls: type[M],
        node: Node,
        tracked_by: URIRef | None,
        walk: _Walk,
    ) -> M:
        walk = self._enter(node, walk)
        name = self._schema_names[cls.__name__]
        data = self._identity(cls, name, node)
        for slot, predicate in self._slots_of(name):
            subject = tracked_by if is_bookkeeping(slot) else node
            if subject is None:
                continue
            found = self._in_order(
                slot,
                [
                    self._value(name, slot, o, walk)
                    for o in sorted(walk.graph.objects(subject, predicate), key=_by_text_and_tag)
                ],
                walk.values,
            )
            self._keep(data, slot, found, walk.values)
        return cls.model_validate(data)

    @staticmethod
    def _enter(node: Node, walk: _Walk) -> _Walk:
        """``walk`` one node further down; a node already on the path is a cycle."""
        if node in walk.path:
            raise ValueError(f"the owned parts of the graph form a cycle at {node}")
        return walk.into(node)

    def _identity(self, cls: type[BaseModel], name: str, node: Node) -> dict[str, Any]:
        """The identifier entry of the model's data: the node's IRI, or nothing for a class with none."""
        data: dict[str, Any] = {}
        if identifier := self._identifier(name):
            if isinstance(node, BNode):
                raise ValueError(f"a {cls.__name__} needs an IRI, found a blank node")
            data[identifier] = str(node)
        return data

    @staticmethod
    def _keep(data: dict[str, Any], slot: SlotDefinition, found: list[Any], values: bool) -> None:
        """Put what was read for ``slot`` in ``data``; on the value path a multivalued slot keeps ``[]`` (DEC-4)."""
        if found:
            data[slot_field(slot)] = found if slot.multivalued else found[0]
        elif values and slot.multivalued:
            data[slot_field(slot)] = []

    def _in_order(self, slot: SlotDefinition, found: list[Any], values: bool) -> list[Any]:
        """On the value path, nested values sorted by their JSON (DEC-5); otherwise as read."""
        if values and self._nests(slot, values):
            return sorted(found, key=lambda part: part.model_dump_json())
        return found

    def _value(
        self,
        owner: str,
        slot: SlotDefinition,
        term: Node,
        walk: _Walk,
    ) -> Any:
        """The Python value of ``term`` in ``slot`` of the class ``owner``; a language string keeps its literal.

        Raises:
            StoredDataInvalid: ``term`` is not a language-tagged literal in a ``lang_string`` slot, or
                it is a language-tagged literal in any other slot (PD-14); the tag is never dropped.
                Or ``term`` is an IRI in a slot that holds no IRI (#656).
        """
        if self._nests(slot, walk.values):
            self._enter(term, walk)  # a cycle is named as one, whatever its nodes are typed
            part = self._parts.of(owner, slot, term, walk.graph)
            return self._read(self._model(part), term, None, walk)
        if self._is_enum(slot):
            return self._enum_text(slot.range, term)
        tag = term.language if isinstance(term, Literal) else None
        if holds_lang_string(self.view, slot):
            if not tag:
                raise StoredDataInvalid(
                    f"{owner}.{slot.name} is a lang_string but holds {term.n3()}, which has no "
                    "language tag; give it a tag with a SPARQL migration"
                )
            return term
        if tag:
            raise StoredDataInvalid(
                f"{owner}.{slot.name} holds a language-tagged literal (@{tag}); "
                "range the slot lang_string"
            )
        if holds_iri(self.view, slot):
            return str(term)
        if isinstance(term, URIRef):
            raise StoredDataInvalid(
                f"{owner}.{slot.name} holds the IRI {term.n3()}; its range {slot.range} holds no "
                "IRI: fix the data with a SPARQL migration"
            )
        return term.toPython() if isinstance(term, Literal) else str(term)

    # -- the schema --------------------------------------------------------------------------

    def _model(self, schema_name: str) -> type[RpModel]:
        return self._models.named(schema_name)

    def _identifier(self, name: str) -> str | None:
        slot = self.view.get_identifier_slot(name, use_key=False)
        return slot_field(slot) if slot else None

    def _slots_of(self, name: str) -> list[tuple[SlotDefinition, URIRef]]:
        """The induced slots of a class other than its identifier, each with its predicate."""
        if name not in self._slots:
            self._slots[name] = [
                (slot, URIRef(self.view.get_uri(slot, expand=True)))
                for slot in self.view.class_induced_slots(name)
                if not slot.identifier
            ]
        return self._slots[name]

    def _is_enum(self, slot: SlotDefinition) -> bool:
        return slot.range in self.view.all_enums()

    def _meaning(self, enum: str, text: str) -> URIRef | None:
        meaning = self.view.get_enum(enum).permissible_values[text].meaning
        return URIRef(self.view.expand_curie(meaning)) if meaning else None

    def _enum_text(self, enum: str, term: Node) -> str:
        for text in self.view.get_enum(enum).permissible_values:
            if self._meaning(enum, text) == term:
                return str(text)
        return str(term)


def _by_text_and_tag(term: Node) -> tuple[str, str]:
    """The order of the objects of a slot: by text, then by language tag (an IRI or blank node has none)."""
    return str(term), getattr(term, "language", None) or ""


def _listed(value: Any) -> Iterable[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]
