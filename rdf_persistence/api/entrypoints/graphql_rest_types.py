"""The GraphQL types of what REST answers and takes, built from REST's own models (graphql-rest-coverage D-10).

The value of a type is the JSON REST sends: the model dumped as each nested model's own class, with
no key for an absent value. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import Callable, Iterator, Mapping
from datetime import date
from enum import Enum
from types import NoneType, UnionType
from typing import Any, Union, get_args, get_origin

from graphql import (
    GraphQLBoolean,
    GraphQLField,
    GraphQLInputField,
    GraphQLInputObjectType,
    GraphQLInt,
    GraphQLList,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLResolveInfo,
    GraphQLScalarType,
    GraphQLString,
)

from rdf_persistence.api.entrypoints.graphql_names import Names
from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment

RP_JSON = GraphQLScalarType("RpJson", description="A JSON value whose shape the model leaves open.")
_OWNER = "a type of the toolkit"
# ``bool`` before ``int``, which it is a subclass of
_SCALARS = (
    ((str, Enum, date), GraphQLString),
    (bool, GraphQLBoolean),
    (int, GraphQLInt),
)

_Model = type[RpModel]


class RestTypes:
    """The types of REST's models in one schema, each made once; ``names`` is the schema's own table.

    ``made`` holds the types of models made elsewhere, their names already claimed.
    """

    def __init__(self, names: Names, made: Mapping[_Model, GraphQLObjectType] = {}) -> None:
        names.claim(RP_JSON.name, _OWNER)
        self._names = names
        self._objects = dict(made)
        self._inputs: dict[str, GraphQLInputObjectType] = {}

    def object_of(self, model: _Model, given: Mapping[str, GraphQLField] = {}) -> GraphQLObjectType:
        """``Rp<Model>``: the JSON keys of ``model``; a comment has its extension's under ``fields`` too.

        ``given`` fields replace the model's own or are added. They are stated once, before the type
        of any model that holds this one is asked for.

        Raises:
            ValueError: A class of the schema has the name, or ``given`` comes after the type is made.
        """
        if given or model not in self._objects:
            fields: dict[str, GraphQLField] = {}
            name = self._names.claim(f"Rp{model.__name__}", _OWNER)
            # before its fields, which may lead back to it
            self._objects[model] = GraphQLObjectType(name, lambda: fields)
            for key, kind in _typed(model, self.object_of):
                fields[key] = GraphQLField(kind)
            if model is Comment:
                fields["fields"] = GraphQLField(RP_JSON, resolve=_extension_slots)
            fields.update(given)
        return self._objects[model]

    def input_of(self, model: _Model) -> GraphQLInputObjectType:
        """``Rp<Model>``, and ``Rp<Part>Input`` for a part, whose model may be an answer's too (D-52).

        Raises:
            ValueError: A class of the schema, or an answer's type, has the name.
        """
        return self._input(model, f"Rp{model.__name__}")

    def _part(self, model: _Model) -> GraphQLInputObjectType:
        return self._input(model, f"Rp{model.__name__}Input")

    def _input(self, model: _Model, name: str) -> GraphQLInputObjectType:
        if name not in self._inputs:
            fields: dict[str, GraphQLInputField] = {}
            made = GraphQLInputObjectType(self._names.claim(name, _OWNER), lambda: fields)
            self._inputs[name] = made
            for key, kind in _typed(model, self._part):
                fields[key] = GraphQLInputField(kind)
        return self._inputs[name]


def _typed(model: _Model, nested: Callable[[_Model], Any]) -> Iterator[tuple[str, Any]]:
    """The JSON key and the type of each field of ``model``; ``nested`` gives the type of a model it holds."""
    for name, field in model.model_fields.items():
        kind = _type_of(field.annotation, nested)
        yield field.alias or name, GraphQLNonNull(kind) if field.is_required() else kind


def _type_of(annotation: Any, nested: Callable[[_Model], Any]) -> Any:
    """The type of a value of ``annotation``: ``RpJson`` for one no row of D-10's table fits."""
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (Union, UnionType):
        kinds = [arg for arg in args if arg is not NoneType]
        return _type_of(kinds[0], nested) if len(kinds) == 1 else RP_JSON
    if origin is list:
        return GraphQLList(GraphQLNonNull(_type_of(args[0], nested)))
    if not isinstance(annotation, type):
        return RP_JSON
    if issubclass(annotation, RpModel):
        return nested(annotation)
    return next((of for bases, of in _SCALARS if issubclass(annotation, bases)), RP_JSON)


def _extension_slots(
    comment: dict[str, Any], _info: GraphQLResolveInfo[Any]
) -> dict[str, Any] | None:
    """The slots a declared extension adds to the comment: the keys ``Comment`` has not."""
    return {k: v for k, v in comment.items() if k not in Comment.model_fields} or None
