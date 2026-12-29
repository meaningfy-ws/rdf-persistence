"""The toolkit's ``rp…`` root fields of ``Query`` but ``graphql_search``'s (graphql-rest-coverage D-8).

Each field carries its shared call under ``AROUND`` in its ``extensions``, as a mutation carries its
write; the calls module makes it, counted in the request's budget. Imports ``graphql``, so it is
imported only when GraphQL is on.
"""

from collections.abc import Awaitable, Callable, Mapping
from functools import partial
from typing import Any

from graphql import (
    GraphQLArgument,
    GraphQLBoolean,
    GraphQLField,
    GraphQLID,
    GraphQLInt,
    GraphQLList,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLResolveInfo,
)

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    AssignmentPage,
    CollectionPage,
    CollectionRef,
    HistoryPage,
    LookupItem,
    MemberPage,
    ReferrerPage,
    ThreadPage,
    TransitionPage,
)
from rdf_persistence.api.entrypoints.graphql_names import CLASS_KEY, ID
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_subscription import activity_value
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.graphql_where import pairs_of
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.route_checks import (
    ASSIGNEES,
    follows_workflow,
    is_collection,
    mounts_assignees,
    mounts_comments,
    some_served,
)
from rdf_persistence.api.entrypoints.route_doc_constants import DEEP, WITH, WITH_LABEL
from rdf_persistence.api.entrypoints.surface_around import (
    assignable_in,
    assignments_of,
    collections_of,
    history_of,
    members_of,
    referrers_of,
    transitions_of,
)
from rdf_persistence.api.entrypoints.surface_collaboration import thread_of
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import Referrer
from rdf_persistence.collaboration.services.referrer_naming import classes_by_iri
from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.schema.services.schema_families import LIMIT, OFFSET

# The key of a field's ``extensions`` that holds its call.
AROUND = "around"
# A shared read, of the caller, the tenant's id in a path and the field's arguments. It is not given
# the request's scope: it runs under the scope's lock, which a method of the scope would wait for.
Read = Callable[[ServiceKit, VerifiedCaller, str, dict[str, Any]], Awaitable[RpModel]]
# How a field is built for a service; ``None`` when REST does not mount its route there.
Row = Callable[[ServiceKit, Types, RestTypes], GraphQLField | None]

_PAGE = {LIMIT: GraphQLArgument(GraphQLInt), OFFSET: GraphQLArgument(GraphQLInt)}
# The arguments of a page of what hangs on one aggregate.
_PAGE_OF_ONE = {ID: GraphQLArgument(GraphQLNonNull(GraphQLID)), **_PAGE}
_LABELLED = "with_label"  # REST's ``with=label``


def _transitions(kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpTransitions``: the moves made of an aggregate, when a served class follows a workflow."""
    if not some_served(kit, follows_workflow):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> TransitionPage:
        return await transitions_of(kit, caller, tenant, args[ID], _paging(args))

    return page_field(rest, TransitionPage, read, _PAGE_OF_ONE)


def _assignments(kit: ServiceKit, types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpAssignments``: the changes of an aggregate's assignees, unless the family is declined."""
    if ASSIGNEES in types.declined.families or not some_served(kit, follows_workflow):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> AssignmentPage:
        return await assignments_of(kit, caller, tenant, args[ID], _paging(args))

    return page_field(rest, AssignmentPage, read, _PAGE_OF_ONE)


def _history(kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField:
    """``rpHistory``: the activities that changed an aggregate, each the subscription's ``RpActivity`` (D-12)."""
    classes = classes_by_iri(kit.view)

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> HistoryPage:
        found, paging = await history_of(kit, caller, tenant, args[ID], _paging(args))
        return HistoryPage(
            items=[activity_value(classes, activity) for activity in found.history_activities],
            limit=paging.limit,
            offset=paging.offset,
            next_offset=found.history_next_offset,
        )

    return page_field(rest, HistoryPage, read, _PAGE_OF_ONE)


def _referrers(_kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField:
    """``rpReferrers``: the aggregates that refer to one, with their labels when ``with_label`` is true."""

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> ReferrerPage:
        label = [(WITH, WITH_LABEL)] if args.get(_LABELLED) else []
        return await referrers_of(kit, caller, tenant, args[ID], [*label, *_paging(args)])

    args = {**_PAGE_OF_ONE, _LABELLED: GraphQLArgument(GraphQLBoolean)}
    return page_field(rest, ReferrerPage, read, args)


def _collections(kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpCollections``: the collections that hold an aggregate, when a served class is a collection."""
    if not some_served(kit, is_collection):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> CollectionPage:
        return await collections_of(kit, caller, tenant, args[ID], _paging(args))

    return page_field(rest, CollectionPage, read, _PAGE_OF_ONE)


def _members(kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpMembers``: the members of a collection, each read as a followed reference is (D-11)."""
    if not some_served(kit, is_collection):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> MemberPage:
        deep = pairs_of({DEEP: args.get(DEEP)})
        page = await members_of(kit, caller, tenant, args[ID], [*deep, *_paging(args)])
        named = kit.documents.rendered_class  # refuses, as REST does, a member of no served class
        items = [{ID: h.head_iri, CLASS_KEY: str(named(h.head_types).name)} for h in page.items]
        return page.model_copy(update={"items": items})

    args = {**_PAGE_OF_ONE, DEEP: GraphQLArgument(GraphQLBoolean)}
    return page_field(rest, MemberPage, read, args)


def _comments(kit: ServiceKit, types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpComments``: the comments on an aggregate the caller sees, unless the model has none or they are declined."""
    if not mounts_comments(kit, types.declined):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> ThreadPage:
        return await thread_of(kit, caller, tenant, args[ID], _paging(args))

    return page_field(rest, ThreadPage, read, _PAGE_OF_ONE)


def _assignable(kit: ServiceKit, types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpAssignable``: who can be assigned in the tenant, when a served class has an assignable workflow and the family is not declined."""
    if not mounts_assignees(kit, types.declined.families):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> AssignablePage:
        return await assignable_in(kit, caller, tenant, _paging(args))

    return page_field(rest, AssignablePage, read, _PAGE)


# This module's fields by name; ``graphql_schema.TOOLKIT_FIELDS`` is the whole table.
FIELDS: Mapping[str, Row] = {
    "rpTransitions": _transitions,
    "rpAssignments": _assignments,
    "rpHistory": _history,
    "rpReferrers": _referrers,
    "rpCollections": _collections,
    "rpMembers": _members,
    "rpComments": _comments,
    "rpAssignable": _assignable,
}


def added_fields(
    types: Types, activity: GraphQLObjectType
) -> dict[type[RpModel], dict[str, GraphQLField]]:
    """The fields the pages and their items have beside REST's keys, or in place of them, by model.

    ``activity`` is the schema's ``RpActivity``.
    """

    def aggregates(page: dict[str, Any], info: GraphQLResolveInfo[Any]) -> list[Any]:
        return [info.context.aggregate_at(item[ID], item[CLASS_KEY]) for item in page["items"]]

    activities = GraphQLField(GraphQLNonNull(GraphQLList(GraphQLNonNull(activity))))
    # an item is null when it is past the budget, so the list holds nullable ones
    members = GraphQLField(GraphQLNonNull(GraphQLList(types.aggregate)), resolve=aggregates)
    return {
        HistoryPage: {"items": activities},
        Referrer: _leads_to(types, "referrer", "referrer_class"),
        CollectionRef: _leads_to(types, "collection", "collection_class"),
        MemberPage: {"items": members},
        LookupItem: _leads_to(types, "iri", "type"),
    }


def around_fields(
    kit: ServiceKit, types: Types, rest: RestTypes, table: Mapping[str, Row]
) -> dict[str, GraphQLField]:
    """The fields of ``table`` that the service of ``kit`` has, typed by the schema's one ``rest``.

    Raises:
        ValueError: A class of the schema has the name of a type of the toolkit.
    """
    built = ((name, row(kit, types, rest)) for name, row in table.items())
    return {name: field for name, field in built if field is not None}


def page_field(
    rest: RestTypes, model: type[RpModel], read: Read, args: dict[str, GraphQLArgument]
) -> GraphQLField:
    """A nullable field that answers the ``model`` of ``read`` as REST dumps it."""
    return GraphQLField(
        rest.object_of(model), args=args, extensions={AROUND: partial(_dumped, read)}
    )


def _leads_to(types: Types, iri: str, class_name: str) -> dict[str, GraphQLField]:
    """The field ``aggregate`` of an item that names an aggregate under ``iri`` and its class under ``class_name`` (D-11)."""

    def aggregate(item: dict[str, Any], info: GraphQLResolveInfo[Any]) -> Any:
        return info.context.aggregate_at(item[iri], item[class_name])

    return {"aggregate": GraphQLField(types.aggregate, resolve=aggregate)}


def _paging(args: Mapping[str, Any]) -> list[tuple[str, str]]:
    """REST's query string for the ``limit`` and ``offset`` of a field."""
    return pairs_of({name: args.get(name) for name in (LIMIT, OFFSET)})


async def _dumped(
    read: Read, kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
) -> dict[str, Any]:
    if ID in args:
        # a document's own id may be compact, and every field that takes an id takes it (D-61)
        args = {**args, ID: kit.documents.expand_iri(args[ID])}
    page = await read(kit, caller, tenant, args)
    # each nested model by its own class, so an extension's slots stay
    return page.model_dump(mode="json", serialize_as_any=True, exclude_none=True)
