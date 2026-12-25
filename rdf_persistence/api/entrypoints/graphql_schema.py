"""The GraphQL schema of a service, built from its model at start-up (gated-sparql-graphql D-7).

No field has a resolver: graphql-core's default reads the rendered JSON by field name, and the
calls module attaches the rest at execution (``root_value``, ``field_resolver``). There is no
mutation and no subscription type. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

import re
from typing import TYPE_CHECKING

from graphql import (
    GraphQLArgument,
    GraphQLBoolean,
    GraphQLField,
    GraphQLFloat,
    GraphQLID,
    GraphQLInputField,
    GraphQLInputObjectType,
    GraphQLInt,
    GraphQLList,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLOutputType,
    GraphQLScalarType,
    GraphQLSchema,
    GraphQLString,
)
from linkml_runtime.linkml_model.meta import ClassDefinition, ClassDefinitionName, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import XSD

from rdf_persistence.schema.services.schema_annotations import is_internal, json_name
from rdf_persistence.schema.services.schema_slots import (
    datatype_of,
    holds_owned_part,
    is_lang_range,
)

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.kit import ServiceKit

_NAME = re.compile(r"(?!__)[_A-Za-z][_0-9A-Za-z]*")
# A language string is served as a value object, ``@value`` and ``@language``, which are no
# GraphQL names: a scalar carries it as it stands.
_LANG_STRING = GraphQLScalarType("LangString", description="A JSON-LD value object.")
# GraphQL's own Int has 32 bits; an integer slot has no such bound (#1252).
_BIG_INT = GraphQLScalarType("BigInt", description="An integer of any size, a plain JSON number.")
_RESERVED = (
    *("Query", "Filter", "String", "Int", "Float", "Boolean", "ID"),
    _LANG_STRING.name,
    _BIG_INT.name,
)
_BASES = {"int": _BIG_INT, "Bool": GraphQLBoolean}


def _checked(name: str, what: str) -> str:
    if not _NAME.fullmatch(name):
        raise ValueError(f"GraphQL cannot carry the name of {what}")
    return name


def _scalar(view: SchemaView, range_: str | None) -> GraphQLScalarType:
    """The scalar of the JSON a value of the type ``range_`` is served as; an enum is a string."""
    if range_ is None or range_ not in view.all_types():
        return GraphQLString
    if is_lang_range(view, range_):
        return _LANG_STRING
    if datatype_of(view, range_) == XSD.double:  # float and decimal are served as text
        return GraphQLFloat
    types = view.all_types()
    bases = (types[name].base for name in view.type_ancestors(range_))
    return _BASES.get(next(filter(None, bases), ""), GraphQLString)


class _Types:
    """The object types of one schema: one per served class and per owned part class."""

    def __init__(self, view: SchemaView) -> None:
        self._view = view
        self._taken = set(_RESERVED)
        self._classes: dict[str, GraphQLObjectType] = {}
        self._pending: list[tuple[ClassDefinition, dict[str, GraphQLField]]] = []

    def claim(self, name: str) -> str:
        """Take the type name ``name``; two types cannot share one."""
        if name in self._taken:
            raise ValueError(f"GraphQL cannot carry the class {name}: the type name is taken")
        self._taken.add(name)
        return _checked(name, f"the class {name}")

    def of_class(self, cls: ClassDefinition, **fixed: GraphQLField) -> GraphQLObjectType:
        """The type of ``cls``, made once; its slot fields are added by ``fill``."""
        name = str(cls.name)
        if name not in self._classes:
            fields = dict(fixed)
            self._classes[name] = GraphQLObjectType(self.claim(name), lambda: fields)
            self._pending.append((cls, fields))
        return self._classes[name]

    def fill(self, served: set[str]) -> None:
        """Add the slot fields of every type, and of the parts they lead to."""
        for cls, fields in self._pending:  # grows while parts are met
            for slot in self._view.class_induced_slots(cls.name):
                if is_internal(slot):
                    continue
                name = _checked(json_name(slot), f"the slot {cls.name}.{json_name(slot)}")
                fields.setdefault(name, GraphQLField(self._slot_type(slot, served)))

    def _slot_type(self, slot: SlotDefinition, served: set[str]) -> GraphQLOutputType:
        view, range_ = self._view, slot.range
        of: GraphQLObjectType | GraphQLScalarType
        if holds_owned_part(view, slot):
            of = self.of_class(view.all_classes()[ClassDefinitionName(str(range_))])
        elif range_ in served:
            of = self._classes[str(range_)]
        elif range_ in view.all_classes():
            of = GraphQLString  # its IRI
        else:
            of = _scalar(view, range_)
        if not slot.multivalued:
            return of
        # A hidden reference answers null for its own item, never for the whole list.
        referenced = range_ in served and not holds_owned_part(view, slot)
        return GraphQLList(of if referenced else GraphQLNonNull(of))


def _page_type(name: str, item: GraphQLObjectType) -> GraphQLObjectType:
    count = GraphQLField(GraphQLNonNull(GraphQLInt))
    items = GraphQLField(GraphQLNonNull(GraphQLList(GraphQLNonNull(item))))
    return GraphQLObjectType(
        name, {"items": items, "total": count, "limit": count, "offset": count}
    )


def query_fields(served: list[ClassDefinition]) -> dict[str, tuple[ClassDefinition, bool]]:
    """Each query field's class, and whether it answers a page: what the schema and resolver share.

    Raises:
        ValueError: Two classes would share one query field.
    """
    found: dict[str, tuple[ClassDefinition, bool]] = {}
    for cls in served:
        name = cls.name[0].lower() + cls.name[1:]
        fields = {name: (cls, False), f"{name}Page": (cls, True)}
        if taken := found.keys() & fields.keys():
            raise ValueError(f"GraphQL cannot carry the class {cls.name}: two query fields {taken}")
        found.update(fields)
    return found


def build_schema(kit: "ServiceKit") -> GraphQLSchema:
    """The read-only schema of the classes ``kit`` serves, field names those of the plain JSON.

    Raises:
        ValueError: A class or slot name GraphQL cannot carry, or two that would share one name.
    """
    served = list(kit.documents.aggregates.values())
    types = _Types(kit.view)
    text = GraphQLNonNull(GraphQLString)
    objects = [
        types.of_class(c, id=GraphQLField(GraphQLNonNull(GraphQLID)), version=GraphQLField(text))
        for c in served
    ]
    pages = [types.claim(f"{c.name}Page") for c in served]
    types.fill({str(c.name) for c in served})
    pair = {"name": GraphQLInputField(text), "value": GraphQLInputField(text)}
    filters = GraphQLArgument(GraphQLList(GraphQLNonNull(GraphQLInputObjectType("Filter", pair))))
    by_iri = {"id": GraphQLArgument(GraphQLNonNull(GraphQLID))}
    listing = {
        "filter": filters,
        "limit": GraphQLArgument(GraphQLInt),
        "offset": GraphQLArgument(GraphQLInt),
    }
    named = {
        str(c.name): (object_type, page)
        for c, object_type, page in zip(served, objects, pages, strict=True)
    }
    query: dict[str, GraphQLField] = {}
    for field, (cls, is_page) in query_fields(served).items():
        object_type, page = named[str(cls.name)]
        # nullable: a refused page is null beside the other root fields' answers
        query[field] = (
            GraphQLField(_page_type(page, object_type), args=listing)
            if is_page
            else GraphQLField(object_type, args=by_iri)
        )
    return GraphQLSchema(query=GraphQLObjectType("Query", query))
