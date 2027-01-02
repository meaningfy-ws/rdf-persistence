"""The ``Mutation`` type: the shared writes of ``surface_writes`` as fields (graphql-read-write D-9).

Each field carries its write under ``WRITE`` in its ``extensions``; the calls module runs it and
renders what it left. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import Awaitable, Callable, Collection, Iterator
from functools import partial
from typing import Any

from graphql import (
    GraphQLArgument,
    GraphQLBoolean,
    GraphQLField,
    GraphQLID,
    GraphQLInputObjectType,
    GraphQLInputType,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLOutputType,
    GraphQLString,
)
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.graphql_collaboration import Item, collaboration_writes
from rdf_persistence.api.entrypoints.graphql_inputs import Inputs, body_of
from rdf_persistence.api.entrypoints.graphql_names import ID, TYPE_KEY, VERSION, type_name
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.route_checks import (
    follows_workflow,
    is_collection,
    mounts_file_routes,
)
from rdf_persistence.api.entrypoints.surface_files import change_file_document, remove_file
from rdf_persistence.api.entrypoints.surface_writes import (
    Written,
    create_aggregate,
    delete_aggregate,
    move_aggregate,
    update_aggregate,
)
from rdf_persistence.api.services.multipart_upload import SERVICE_SLOTS
from rdf_persistence.schema.services.schema_families import concrete_members
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class

# The key of a field's ``extensions`` that holds its write.
WRITE = "write"
# The arguments that name a stored aggregate and the version the caller read.
_STORED: dict[str, Any] = {ID: GraphQLID, VERSION: GraphQLString}
# A write answers what it left, the IRI of what it deleted, or an item that is no aggregate.
Write = Callable[[ServiceKit, VerifiedCaller, str, dict[str, Any]], Awaitable[Written | str | Item]]


def mutation_type(kit: ServiceKit, types: Types, rest: RestTypes) -> GraphQLObjectType | None:
    """The mutations the settings switch on; none: no type.

    A class the service writes has its move only, and a file class the change and the delete of its document.
    The toolkit's own are typed by the schema's one ``rest``.
    """
    settings = kit.toolkit.graphql
    if not (settings.allow_writes or settings.allow_deletes):
        return None
    inputs = Inputs(kit.view, types.names) if settings.allow_writes else None
    deleted = None
    if settings.allow_deletes:
        deleted = GraphQLObjectType(
            types.names.claim("RpDeleted", "a type of the toolkit"),
            {ID: GraphQLField(GraphQLNonNull(GraphQLID))},
        )
    fields: dict[str, GraphQLField] = {}
    for written in _written_classes(kit):
        fields.update(_fields_of(kit, types, inputs, deleted, written))
    if settings.allow_writes:
        for name, of, write, required in collaboration_writes(kit, types, rest):
            fields[name] = _field(of, write, **required)
    return GraphQLObjectType("Mutation", fields) if fields else None


def _fields_of(
    kit: ServiceKit,
    types: Types,
    inputs: Inputs | None,
    deleted: GraphQLObjectType | None,
    written: tuple[ClassDefinition, str, bool],
) -> Iterator[tuple[str, GraphQLField]]:
    """The mutations of one of ``_written_classes``; no ``inputs``: no writes, no ``deleted``: no delete."""
    cls, served, by_service = written
    if inputs:
        sent = None if by_service else inputs
        yield from _writes_of(kit, types.of_class(cls), sent, cls, served)
    view = kit.view
    above = view.get_class(served)
    if by_service and mounts_file_routes(view, above, types.declined, stored_file_class(view)):
        filled = kit.file_hooks.filled(str(cls.name))
        yield from _file_writes_of(types, inputs, deleted, cls, filled)
    elif deleted and not by_service:
        # as REST: the served class says whether the delete takes the members (D-4)
        cascades = is_collection(kit, above)
        members: dict[str, GraphQLInputType] = {"cascade": GraphQLBoolean} if cascades else {}
        delete = partial(_delete, cls)
        yield f"delete{type_name(cls)}", _field(deleted, delete, members, **_STORED)


def _file_writes_of(
    types: Types,
    inputs: Inputs | None,
    deleted: GraphQLObjectType | None,
    cls: ClassDefinition,
    filled: Collection[str],
) -> Iterator[tuple[str, GraphQLField]]:
    """The update of the file class ``cls`` with ``inputs``, without its ``filled`` slots, and its delete with the type ``deleted``."""
    name, declined = type_name(cls), types.declined.file_classes
    if inputs and (patch := _file_patch(inputs, cls, filled)):
        change = partial(_change_file, cls, declined)
        yield f"update{name}", _field(types.of_class(cls), change, **_STORED, set=patch)
    if deleted:
        yield f"delete{name}", _field(deleted, partial(_delete_file, cls, declined), **_STORED)


def _file_patch(
    inputs: Inputs, cls: ClassDefinition, filled: Collection[str]
) -> GraphQLInputObjectType | None:
    """The patch of the file class ``cls`` without the slots the service sets and the ``filled`` ones; none: nothing to send."""
    patch, unsent = inputs.patch_of(cls), {*SERVICE_SLOTS, *filled}
    sent = {name: f for name, f in patch.fields.items() if f.out_name not in unsent}
    return GraphQLInputObjectType(patch.name, sent) if sent else None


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
    # as REST: the served class says whether there is a move (D-55)
    if follows_workflow(kit, kit.view.get_class(served)) and served not in kit.declined_moves:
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
    return await delete_aggregate(
        kit, caller, tenant, iri, args[VERSION], expected=cls, cascade=bool(args.get("cascade"))
    )


async def _change_file(  # noqa: PLR0913 -- the class and the declined ones, bound before a write's four
    cls: ClassDefinition,
    declined: frozenset[str],
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    args: dict[str, Any],
) -> Written:
    iri, body = kit.documents.expand_iri(args[ID]), body_of(args["set"])
    return await change_file_document(
        kit, caller, tenant, iri, args[VERSION], body, expected=cls, declined=declined
    )


async def _delete_file(  # noqa: PLR0913 -- as ``_change_file``
    cls: ClassDefinition,
    declined: frozenset[str],
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    args: dict[str, Any],
) -> str:
    iri = kit.documents.expand_iri(args[ID])
    return await remove_file(
        kit, caller, tenant, iri, args[VERSION], expected=cls, declined=declined
    )
