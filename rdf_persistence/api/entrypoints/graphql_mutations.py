"""The ``Mutation`` type: the shared writes of ``surface_writes`` as fields (graphql-read-write D-9).

Each field carries its write under ``WRITE`` in its ``extensions``; the calls module runs it and
renders what it left. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import Awaitable, Callable, Iterator
from functools import partial
from typing import Any

from graphql import (
    GraphQLArgument,
    GraphQLField,
    GraphQLID,
    GraphQLInputType,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLOutputType,
    GraphQLString,
)
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.graphql_inputs import Inputs, body_of
from rdf_persistence.api.entrypoints.graphql_names import ID, TYPE_KEY, VERSION, type_name
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.surface_writes import (
    Written,
    create_aggregate,
    delete_aggregate,
    move_aggregate,
    update_aggregate,
)
from rdf_persistence.schema.services.schema_families import concrete_members
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class

# The key of a field's ``extensions`` that holds its write.
WRITE = "write"
# The arguments that name a stored aggregate and the version the caller read.
_STORED: dict[str, Any] = {ID: GraphQLID, VERSION: GraphQLString}
# A write answers what it left, or the IRI of what it deleted.
Write = Callable[[ServiceKit, VerifiedCaller, str, dict[str, Any]], Awaitable[Written | str]]


def mutation_type(kit: ServiceKit, types: Types) -> GraphQLObjectType | None:
    """The mutations the settings switch on, a class the service writes having its move only; none: no type."""
    settings = kit.toolkit.graphql
    if not (settings.allow_writes or settings.allow_deletes):
        return None
    inputs = Inputs(kit.view, types.names)
    deleted = None
    if settings.allow_deletes:
        deleted = GraphQLObjectType(
            types.names.claim("RpDeleted", "a type of the toolkit"),
            {ID: GraphQLField(GraphQLNonNull(GraphQLID))},
        )
    fields: dict[str, GraphQLField] = {}
    for cls, served, by_service in _written_classes(kit):
        if settings.allow_writes:
            sent = None if by_service else inputs
            fields.update(_writes_of(kit, types.of_class(cls), sent, cls, served))
        if deleted and not by_service:
            delete = partial(_delete, cls)
            fields[f"delete{type_name(cls)}"] = _field(deleted, delete, **_STORED)
    return GraphQLObjectType("Mutation", fields) if fields else None


def _writes_of(
    kit: ServiceKit,
    of: GraphQLOutputType,
    inputs: Inputs | None,
    cls: ClassDefinition,
    served: str,
) -> Iterator[tuple[str, GraphQLField]]:
    """The create, update and move of ``cls``, each answering ``of``; no ``inputs``: the move only."""
    name, kind = type_name(cls), str(cls.name)
    if inputs and inputs.has_fields(cls):  # with nothing to send there is no create and no update
        yield f"create{name}", _field(of, _create(served, kind), input=inputs.input_of(cls))
        update = partial(_update, cls)
        yield f"update{name}", _field(of, update, **_STORED, set=inputs.patch_of(cls))
    if kit.workflows.for_class(kind) and served not in kit.declined_moves:
        move = partial(_move, cls)
        yield (
            f"move{name}",
            _field(of, move, {"comment": GraphQLString}, **_STORED, to=GraphQLString),
        )


def _written_classes(kit: ServiceKit) -> Iterator[tuple[ClassDefinition, str, bool]]:
    """Each concrete class, the served class a read names it by and writes it through, and whether the service writes it."""
    view, stored_file = kit.view, stored_file_class(kit.view)
    served = [str(cls.name) for cls in kit.documents.aggregates.values()]
    members = dict.fromkeys(m for name in served for m in concrete_members(view, name))
    for member in members:
        above = kit.documents.served_class([view.get_uri(member, expand=True)])
        classes = [view.get_class(member), above]
        by_service = any(is_service_written(view, c, stored_file=stored_file) for c in classes)
        yield classes[0], str(above.name), by_service


def _field(
    of: GraphQLOutputType,
    write: Write,
    optional: dict[str, GraphQLInputType] | None = None,
    **required: Any,
) -> GraphQLField:
    """A nullable result, so a refused mutation is null beside the others' answers."""
    args = {name: GraphQLArgument(GraphQLNonNull(kind)) for name, kind in required.items()}
    args.update((name, GraphQLArgument(kind)) for name, kind in (optional or {}).items())
    return GraphQLField(of, args=args, extensions={WRITE: write})


def _create(served: str, kind: str) -> Write:
    """The create of the class ``kind`` through the path of ``served``."""

    async def create(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> Written:
        body = body_of(args["input"])
        if kind != served:  # a class without a path, as REST takes it
            body[TYPE_KEY] = kind
        return await create_aggregate(kit, caller, tenant, served, body)

    return create


async def _update(
    cls: ClassDefinition,
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    args: dict[str, Any],
) -> Written:
    iri, body = kit.documents.expand_iri(args[ID]), body_of(args["set"])
    return await update_aggregate(kit, caller, tenant, iri, args[VERSION], body, expected=cls)


async def _move(
    cls: ClassDefinition,
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    args: dict[str, Any],
) -> Written:
    iri = kit.documents.expand_iri(args[ID])
    return await move_aggregate(
        kit, caller, tenant, iri, args[VERSION], args["to"], args.get("comment"), expected=cls
    )


async def _delete(
    cls: ClassDefinition,
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    args: dict[str, Any],
) -> str:
    iri = kit.documents.expand_iri(args[ID])
    return await delete_aggregate(kit, caller, tenant, iri, args[VERSION], expected=cls)
