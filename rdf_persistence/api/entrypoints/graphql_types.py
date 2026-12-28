"""The GraphQL types of a model's classes: objects, and the interfaces of parent classes (graphql-read-write D-2).

A concrete class is an object type. A class that is served, that an owned slot ranges over, or that
a write answers, and has a concrete class below it, is an interface too, which every concrete class
of its family implements. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import Awaitable, Iterable
from typing import Any

from graphql import (
    GraphQLBoolean,
    GraphQLField,
    GraphQLFloat,
    GraphQLID,
    GraphQLInterfaceType,
    GraphQLList,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLOutputType,
    GraphQLResolveInfo,
    GraphQLScalarType,
    GraphQLString,
)
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import XSD

from rdf_persistence.api.entrypoints.graphql_names import (
    ALLOWED_ACTIONS,
    CLASS_KEY,
    CONTENT_KEY,
    CONTENT_URL,
    FOLLOWS,
    HELD_ROLES,
    ID,
    JSON_KEY,
    TYPE_KEY,
    VERSION,
    VERSION_KEY,
    Names,
    owner_of,
    slot_fields,
    type_name,
)
from rdf_persistence.api.entrypoints.route_checks import FILES
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_families import concrete_members, family
from rdf_persistence.schema.services.schema_roots import is_stored_file
from rdf_persistence.schema.services.schema_slots import (
    datatype_of,
    holds_owned_part,
    is_lang_range,
)
from rdf_persistence.schema.services.specificity import family_root, most_specific

# A language string is served as a value object, ``@value`` and ``@language``, which are no
# GraphQL names: a scalar carries it as it stands.
LANG_STRING = GraphQLScalarType("LangString", description="A JSON-LD value object.")
# GraphQL's own Int has 32 bits; an integer slot has no such bound (#1252).
BIG_INT = GraphQLScalarType("BigInt", description="An integer of any size, a plain JSON number.")
_RESERVED = (
    *("Query", "Mutation", "Subscription", "String", "Int", "Float", "Boolean", "ID"),
    LANG_STRING.name,
    BIG_INT.name,
)
_BASES = {"int": BIG_INT, "Bool": GraphQLBoolean}

_ClassType = GraphQLObjectType | GraphQLInterfaceType


def scalar(view: SchemaView, range_: str | None) -> GraphQLScalarType:
    """The scalar of the JSON a value of the type ``range_`` is served as; an enum is a string."""
    if range_ is None or range_ not in view.all_types():
        return GraphQLString
    if is_lang_range(view, range_):
        return LANG_STRING
    if datatype_of(view, range_) == XSD.double:  # float and decimal are served as text
        return GraphQLFloat
    types = view.all_types()
    bases = (types[name].base for name in view.type_ancestors(range_))
    return _BASES.get(next(filter(None, bases), ""), GraphQLString)


def _fits(kind: Any, of: Any) -> bool:
    """Whether a field of the type ``kind`` implements an interface's field of the type ``of``."""
    if isinstance(of, GraphQLNonNull):
        return isinstance(kind, GraphQLNonNull) and _fits(kind.of_type, of.of_type)
    if isinstance(kind, GraphQLNonNull):
        return _fits(kind.of_type, of)
    if isinstance(of, GraphQLList):
        return isinstance(kind, GraphQLList) and _fits(kind.of_type, of.of_type)
    return kind is of or of in getattr(kind, "interfaces", ())


Declined = tuple[frozenset[str], frozenset[str]]  # the route families, the file classes
NOTHING_DECLINED: Declined = (frozenset(), frozenset())


class Types:
    """The types of the classes of one schema, and the names its types take."""

    def __init__(
        self,
        view: SchemaView,
        served: Iterable[ClassDefinition],
        declined: Declined = NOTHING_DECLINED,
    ) -> None:
        self.declined = declined  # what REST does not mount (graphql-rest-coverage D-1)
        self._view = view
        self._served = {str(cls.name): cls for cls in served}
        self._aggregates = {m for name in self._served for m in concrete_members(view, name)}
        self._aggregates.update(self._served)
        self.names = Names(dict.fromkeys(_RESERVED, "a type of GraphQL or the toolkit"))
        # what a change of a subscription carries: every aggregate's object implements it (D-12)
        self.aggregate = GraphQLInterfaceType(
            self.names.claim("RpAggregate", "a type of the toolkit"),
            {
                ID: GraphQLField(GraphQLNonNull(GraphQLID)),
                VERSION: GraphQLField(GraphQLString),
                **_rights(),
            },
            resolve_type=lambda value, *_: self._objects[value[CLASS_KEY]].name,
        )
        self._objects: dict[str, GraphQLObjectType] = {}
        self._interfaces: dict[str, GraphQLInterfaceType] = {}
        self._fields: dict[str, dict[str, GraphQLField]] = {}  # of each class with a type
        for cls in self._served.values():
            self.of_class(cls)
        self._fill()

    @property
    def objects(self) -> list[GraphQLObjectType]:
        """Every object type: a schema finds those behind an interface only when it is given them."""
        return list(self._objects.values())

    def of_class(self, cls: ClassDefinition) -> _ClassType:
        """The type of a value of ``cls``: its interface when it has one, else its object."""
        name = str(cls.name)
        members = concrete_members(self._view, name)
        if all(member == name for member in members):
            return self._object(cls)
        if name not in self._interfaces:
            self._interfaces[name] = self._interface(cls, members)
            self._fields.setdefault(name, {})
            for member in members:
                self._object(self._view.get_class(member))
        return self._interfaces[name]

    def _interface(self, cls: ClassDefinition, members: list[str]) -> GraphQLInterfaceType:
        name, mapped = str(cls.name), type_name(cls)
        claimed = self.names.claim(
            f"{mapped}Interface" if name in members else mapped,
            f"the interface of {owner_of(cls)}",
        )
        return GraphQLInterfaceType(
            claimed,
            lambda: self._shared(name),
            interfaces=lambda: [i for i in self._above(name) if i.name != claimed],
            resolve_type=lambda value, *_: self._kind(name, members, value),
        )

    def _object(self, cls: ClassDefinition) -> GraphQLObjectType:
        name = str(cls.name)
        if name not in self._objects:
            fields = self._fields.setdefault(name, {})
            common = [self.aggregate] if name in self._aggregates else []
            self._objects[name] = GraphQLObjectType(
                self.names.claim(type_name(cls), owner_of(cls)),
                lambda: fields,
                interfaces=lambda: [*self._above(name), *common],
            )
        return self._objects[name]

    def _family(self, name: str) -> set[str]:
        return {str(kind.name) for kind in family(self._view, name)}

    def _above(self, name: str) -> list[GraphQLInterfaceType]:
        """The interfaces whose family holds the class ``name``, its own included."""
        return [i for parent, i in self._interfaces.items() if name in self._family(parent)]

    def _shared(self, name: str) -> dict[str, GraphQLField]:
        """The fields of the class ``name`` that each type below its interface has, with a type that fits."""
        kinds = self._family(name)
        below: list[_ClassType] = [self._objects[m] for m in concrete_members(self._view, name)]
        below += [i for kind, i in self._interfaces.items() if kind in kinds and kind != name]
        return {
            field: of
            for field, of in self._fields[name].items()
            if all(field in t.fields and _fits(t.fields[field].type, of.type) for t in below)
        }

    def _kind(self, name: str, members: list[str], value: dict[str, Any]) -> str | None:
        """The object type of a value of the class ``name``: that of the one of ``members`` it says it is."""
        said = value.get(CLASS_KEY) or value.get(TYPE_KEY) or []
        known = [kind for kind in ([said] if isinstance(said, str) else said) if kind in members]
        # a value that names no class of the family is read as the parent class, as it was typed
        kind = most_specific(self._view, known) if known else name
        return self._objects[kind].name if kind in self._objects else None

    def _fill(self) -> None:
        """Give every class its fields, and a type to the parts they lead to."""
        pending = list(self._fields)
        for name in pending:  # grows while parts are met
            fields = self._fields[name]
            aggregate = name in self._aggregates
            if aggregate:
                fields[ID] = _field(GraphQLNonNull(GraphQLID), ID)
                fields[VERSION] = _field(GraphQLNonNull(GraphQLString), VERSION_KEY)
                fields.update(_rights())
                fields.update(self._content(name))
            cls = self._view.get_class(name)
            for field, slot in slot_fields(self._view, cls, aggregate=aggregate).items():
                fields[field] = self._slot_field(slot)
            pending.extend(found for found in self._fields if found not in pending)

    def _content(self, name: str) -> dict[str, GraphQLField]:
        """The address of the content of the class ``name``, when REST mounts its file routes (D-6)."""
        families, classes = self.declined
        root = family_root(self._view, name)  # the class whose routes serve it
        if root is None or FILES in families or root.name in classes:
            return {}
        if not is_stored_file(self._view, root):
            return {}
        return {CONTENT_URL: GraphQLField(GraphQLNonNull(GraphQLString), resolve=_content_url)}

    def _slot_field(self, slot: SlotDefinition) -> GraphQLField:
        view, range_ = self._view, str(slot.range)
        owned = holds_owned_part(view, slot)
        followed = self._served.get(range_)
        of: _ClassType | GraphQLScalarType
        if owned or followed:
            of = self.of_class(view.get_class(range_))
        elif range_ in view.all_classes():
            of = GraphQLString  # its IRI
        else:
            of = scalar(view, slot.range)
        kind: GraphQLOutputType = of
        if slot.multivalued:
            # A hidden reference answers null for its own item, never for the whole list.
            kind = GraphQLList(of if followed and not owned else GraphQLNonNull(of))
        return _field(kind, json_name(slot), followed)


def _rights() -> dict[str, GraphQLField]:
    """What the caller may do on an aggregate, nullable: a refusal of the budget leaves the rest (D-5)."""
    names = GraphQLList(GraphQLNonNull(GraphQLString))
    return {field: GraphQLField(names, resolve=_held) for field in (ALLOWED_ACTIONS, HELD_ROLES)}


def _held(found: dict[str, Any], info: GraphQLResolveInfo[Any]) -> Awaitable[list[str]] | None:
    """The rights the request's scope answers; a dry run has no scope and may await nothing."""
    return None if info.context is None else _held_by(info.context, found, info.field_name)


async def _held_by(scope: Any, found: dict[str, Any], field: str) -> list[str]:
    held: dict[str, list[str]] = await scope.held(found)
    return held[field]


def _content_url(found: dict[str, Any], info: GraphQLResolveInfo[Any]) -> str:
    """The address the request's scope builds; in a dry run, which has no scope, the one the mutation left."""
    url: str = found[CONTENT_KEY] if info.context is None else info.context.content_url(found)
    return url


def _field(of: GraphQLOutputType, key: str, follows: ClassDefinition | None = None) -> GraphQLField:
    """A field whose value is under ``key`` in the JSON served; an IRI there is of the class ``follows``."""
    return GraphQLField(of, extensions={JSON_KEY: key, FOLLOWS: follows})
