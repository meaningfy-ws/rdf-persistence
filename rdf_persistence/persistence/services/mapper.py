"""The mapper between generated objects and the graph of an aggregate, and the object-level unit of
work (PD-7a, PD-8a, PD-10, PD-12 D-2).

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
IRI; CURIEs are not expanded.

The value path: ``value_to_graph`` and ``value_from_graph`` write and read a value, a class with no
identifier, at a root IRI the caller names and keeps (never a blank node: nothing would name it).
A nested class with no identifier is a blank node, followed from the root whatever its label. On
reading, a multivalued slot with no statement is an empty list, and nested values come back sorted
by their JSON, so the order does not depend on the graph. The aggregate path is unchanged.
"""

import asyncio
import importlib
import pkgutil
from collections.abc import Iterable
from dataclasses import dataclass
from types import ModuleType
from typing import Any, cast

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.formatutils import camelcase
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.term import Node

from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.core.domain.exceptions import (
    CommitTooLarge,
    NotFound,
    PersistenceError,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import unskolemised
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.part_class import PartClasses
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.stored_triples import without_bookkeeping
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
from rdf_persistence.schema.services.served_structure import rdf_term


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
    """

    def __init__(
        self, view: SchemaView, models: GeneratedModels, *, limits: LimitSettings | None = None
    ) -> None:
        self.view = view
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


class UnitOfWork:
    """Object-level access to one session: ``get`` roots, ``add`` new or changed ones, ``commit``.

    A root read twice is the same object, so edits cannot race with themselves. ``commit`` writes
    every added root, with the version it read (``replace_graph``) or as new (``add_graph``), and
    removes every root passed to ``remove``, in one session transaction: all or nothing. On a
    ``Conflict`` nothing is stored and nothing in the unit of work changes, so the caller can read
    ``Conflict.iris``, ``get`` again from a new unit of work for the fresh values, and retry.
    The held objects keep the tracking they were read with. A commit of more than ``max_roots``
    roots is refused (``CommitTooLarge``); ``commit(batches=True)`` takes it in several transactions.
    ``max_roots`` is the mapper's.
    """

    def __init__(
        self,
        session: Session,
        mapper: Mapper,
        *,
        served: Served | None = None,
    ) -> None:
        self._served = served  # the command this unit of work commits for (message-bus PD-16)
        self._session = session
        self._mapper = mapper
        self._max_roots = mapper.max_roots
        self._objects: dict[str, BaseModel] = {}
        self._versions: dict[str, str] = {}  # of the roots that are stored
        self._dirty: set[str] = set()
        self._removed: set[str] = set()

    async def get[M: BaseModel](self, cls: type[M], iri: str) -> M:
        """The root ``iri`` as an object of ``cls``.

        Raises:
            NotFound: The aggregate has no graph.
            TypeError: The root was already read as another class.
        """
        iri = str(iri)  # a URIRef never equals a str, so the held roots are keyed by str (PD-12)
        if iri not in self._objects:
            graph, graph_iri, version = await self._session.get_graph(iri)
            self._objects[iri] = self._mapper.from_graph(cls, iri, graph, graph_iri)
            self._versions[iri] = version
        obj = self._objects[iri]
        if not isinstance(obj, cls):
            raise TypeError(f"{iri} was read as {type(obj).__name__}, not {cls.__name__}")
        return obj

    def add(self, obj: BaseModel) -> None:
        """Take a new root, or a changed one read here, to be written by the next ``commit``.

        Raises:
            ValueError: ``obj`` is not an aggregate root or the tenant root, or it was removed here.
        """
        iri = self._root_iri(obj)
        if iri in self._removed:
            raise ValueError(f"{iri} was removed in this unit of work")
        self._objects[iri] = obj
        self._dirty.add(iri)

    def remove(self, obj: BaseModel) -> None:
        """Take a root read here to be removed by the next ``commit``; it leaves the added ones.

        Raises:
            ValueError: ``obj`` is not an aggregate root, or was not read by this unit of work.
        """
        iri = self._root_iri(obj)
        if iri not in self._versions:
            raise ValueError(f"{iri} was not read by this unit of work; read it to remove it")
        self._dirty.discard(iri)
        self._removed.add(iri)

    def discard(self, iri: str) -> None:
        """Take the root ``iri`` out of the pending changes: the next ``commit`` neither writes nor
        removes it. A new root is forgotten; a root read here stays held at the version read.

        Use it after a ``Conflict`` to leave the roots in ``Conflict.iris`` out and commit the rest.

        Raises:
            LookupError: The root is not held by this unit of work.
        """
        key = str(iri)
        if key not in self._objects:
            raise LookupError(key)
        self._dirty.discard(key)
        self._removed.discard(key)
        if key not in self._versions:
            del self._objects[key]

    def version(self, iri: str) -> str:
        """The version token of the stored root ``iri``, as read or as last committed here.

        Raises:
            LookupError: The root was not read or committed by this unit of work.
        """
        key = str(iri)
        if key not in self._versions:
            raise LookupError(iri)
        return self._versions[key]

    def _root_iri(self, obj: BaseModel) -> str:
        if not self._mapper.is_root(type(obj)):
            raise ValueError(f"{type(obj).__name__} is not an aggregate root")
        return str(getattr(obj, "id"))  # noqa: B009

    async def commit(self, *, batches: bool = False) -> None:
        """Write every added root and remove every removed one, in one transaction, in the order
        of the first ``get`` or ``add`` of each root.

        With ``batches=True`` the same list is cut into batches of ``max_roots``, each its own
        transaction, committed in order: the way to store more roots than one request holds. This is
        **not atomic overall**: a failure leaves the earlier batches stored. The batch that fails
        raises its own exception, same type and fields, its message extended with how many batches
        were committed; the unit of work keeps the rest, so ``commit(batches=True)`` again (or a new
        unit of work given the same roots) carries on.

        A re-run converges for **adds** only: before a batch, a root to add whose stored graph already
        equals what this commit would write is taken as committed and left out. Equal means the same
        triples, with the stored skolem IRIs read as blank nodes, so it holds when the parts get the
        same IRIs on the re-run: anonymous parts, or IRIs derived from the source. A part made with
        ``new_part`` has a random IRI, so such a root conflicts on the re-run (safe: nothing is
        duplicated). Replaces and removes are not idempotent; read the roots again.

        Raises:
            ValueError: ``batches`` is set on a unit of work that serves a command (``served``): one
                command is one commit; nothing was read or written.
            CommitTooLarge: More than ``max_roots`` roots were added, changed or removed, and
                ``batches`` is not set; nothing was read or written.
            Conflict: A new root already exists, or a read one changed since it was read; nothing
                was written (in batch mode: nothing of that batch) and the unit of work keeps the
                roots not yet committed.
        """
        if batches and self._served is not None:
            raise ValueError(
                "a unit of work that serves a command commits once: batches is not allowed"
            )
        order = [i for i in self._objects if i in self._dirty or i in self._removed]
        if not batches:
            if len(order) > self._max_roots:
                raise CommitTooLarge(
                    f"{len(order)} roots to commit, more than the limit of {self._max_roots}"
                )
            await self._write(order)
            return
        await self._write_batches(order)

    async def _write_batches(self, order: list[str]) -> None:
        """Commit ``order`` in batches of ``max_roots``; a failing batch says how many went before."""
        slices = [order[n : n + self._max_roots] for n in range(0, len(order), self._max_roots)]
        for done, batch in enumerate(slices):
            try:
                await self._write_batch(batch)
            except Exception as error:
                _add_count(error, f"{done} of {len(slices)} batches committed before it")
                raise

    async def _write_batch(self, batch: list[str]) -> None:
        stored = await asyncio.gather(*(self._stored_version_if_equal(iri) for iri in batch))
        taken: dict[str, str] = {}
        for iri, version in zip(batch, stored, strict=True):
            if version is not None:
                taken[iri] = version
        self._versions.update(taken)
        self._dirty.difference_update(taken)  # before the write, so a retry never rewrites them
        await self._write([iri for iri in batch if iri not in taken])

    async def _stored_version_if_equal(self, iri: str) -> str | None:
        """The stored version of the root ``iri`` if it is to be added and already stored as it
        would be written (PD-9); else None."""
        if iri in self._removed or iri in self._versions:
            return None
        try:
            stored, graph_iri, version = await self._session.get_graph(iri)
        except NotFound:
            return None
        written = self._mapper.to_graph(self._objects[iri])
        return version if _same_triples(graph_iri, stored, written) else None

    async def _write(self, order: list[str]) -> None:
        written: dict[str, str] = {}
        async with self._session.transaction(served=self._served) as transaction:
            for iri in order:
                if iri in self._removed:
                    await transaction.remove(iri, self._versions[iri])
                    continue
                triples = self._mapper.to_triples(self._objects[iri])
                if iri in self._versions:
                    written[iri] = await transaction.replace_graph(
                        iri, triples, self._versions[iri]
                    )
                else:
                    written[iri] = await transaction.add_graph(iri, triples)
        self._versions.update(written)
        for iri in self._removed & self._objects.keys() & set(order):  # stays in _removed
            del self._objects[iri], self._versions[iri]
        self._dirty.difference_update(order)


def _add_count(error: Exception, count: str) -> None:
    """Say ``count`` on ``error`` and keep its type, fields and arguments (PD-20d): a toolkit error
    gets it appended to its first argument; any other error gets it as a note."""
    if isinstance(error, PersistenceError) and error.args:
        error.args = (f"{error.args[0]}; {count}", *error.args[1:])
    elif isinstance(error, PersistenceError):
        error.args = (count,)
    else:
        error.add_note(count)


def _same_triples(graph_iri: URIRef, stored: Graph, written: Graph) -> bool:
    """Whether ``stored`` holds what ``written`` says: the statements about the graph IRI that the
    session adds are left out, and the skolem IRIs of the graph read as blank nodes."""

    def comparable(graph: Graph) -> Graph:
        copy = Graph()
        for s, p, o in without_bookkeeping(graph_iri, cast(Iterable[Triple], graph)):
            copy.add((unskolemised(graph_iri, s), p, unskolemised(graph_iri, o)))
        return copy

    return isomorphic(comparable(stored), comparable(written))
